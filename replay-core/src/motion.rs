//! Offline 30 fps replay export. No GPU work runs on the capture thread.
use std::{
    io::{Read, Write},
    path::{Path, PathBuf},
    process::Stdio,
};
use wgpu::*;
const SIZE: usize = 1280 * 720 * 4;
struct Motion {
    device: Device,
    queue: Queue,
    pipeline: ComputePipeline,
    group: BindGroup,
    a: Buffer,
    b: Buffer,
    out: Buffer,
    readback: Buffer,
    name: String,
}
impl Motion {
    fn new() -> Result<Self, String> {
        for backend in [Backends::METAL, Backends::DX12, Backends::VULKAN] {
            if !Instance::enabled_backend_features().contains(backend) {
                continue;
            }
            if let Ok(Ok(gpu)) = std::panic::catch_unwind(|| Self::open(backend)) {
                return Ok(gpu);
            }
        }
        Err("GPU indisponível. Use a exportação original.".into())
    }
    fn open(backends: Backends) -> Result<Self, String> {
        let instance = Instance::new(&InstanceDescriptor {
            backends,
            ..Default::default()
        });
        let adapter = pollster::block_on(instance.request_adapter(&RequestAdapterOptions {
            power_preference: PowerPreference::HighPerformance,
            ..Default::default()
        }))
        .map_err(|e| e.to_string())?;
        let info = adapter.get_info();
        if info.device_type == DeviceType::Cpu {
            return Err("Adaptador de software".into());
        }
        let (device, queue) =
            pollster::block_on(adapter.request_device(&DeviceDescriptor::default()))
                .map_err(|e| e.to_string())?;
        device.push_error_scope(ErrorFilter::Validation);
        let module = device.create_shader_module(include_wgsl!("motion.wgsl"));
        let pipeline = device.create_compute_pipeline(&ComputePipelineDescriptor {
            label: None,
            layout: None,
            module: &module,
            entry_point: Some("warp"),
            compilation_options: Default::default(),
            cache: None,
        });
        if let Some(e) = pollster::block_on(device.pop_error_scope()) {
            eprintln!("{e}");
            return Err(e.to_string());
        }
        let buffer = |usage| {
            device.create_buffer(&BufferDescriptor {
                label: None,
                size: SIZE as u64,
                usage,
                mapped_at_creation: false,
            })
        };
        let a = buffer(BufferUsages::STORAGE | BufferUsages::COPY_DST);
        let b = buffer(BufferUsages::STORAGE | BufferUsages::COPY_DST);
        let out = buffer(BufferUsages::STORAGE | BufferUsages::COPY_SRC);
        let readback = buffer(BufferUsages::MAP_READ | BufferUsages::COPY_DST);
        let group = device.create_bind_group(&BindGroupDescriptor {
            label: None,
            layout: &pipeline.get_bind_group_layout(0),
            entries: &[
                BindGroupEntry {
                    binding: 0,
                    resource: a.as_entire_binding(),
                },
                BindGroupEntry {
                    binding: 1,
                    resource: b.as_entire_binding(),
                },
                BindGroupEntry {
                    binding: 2,
                    resource: out.as_entire_binding(),
                },
            ],
        });
        Ok(Self {
            device,
            queue,
            pipeline,
            group,
            a,
            b,
            out,
            readback,
            name: format!("{:?} · {}", info.backend, info.name),
        })
    }
    fn midpoint(&self, a: &[u8], b: &[u8], dst: &mut [u8]) -> Result<(), String> {
        self.queue.write_buffer(&self.a, 0, a);
        self.queue.write_buffer(&self.b, 0, b);
        let mut encoder = self.device.create_command_encoder(&Default::default());
        {
            let mut pass = encoder.begin_compute_pass(&Default::default());
            pass.set_pipeline(&self.pipeline);
            pass.set_bind_group(0, &self.group, &[]);
            pass.dispatch_workgroups(40, 23, 1);
        }
        encoder.copy_buffer_to_buffer(&self.out, 0, &self.readback, 0, SIZE as u64);
        self.queue.submit([encoder.finish()]);
        let (tx, rx) = std::sync::mpsc::channel();
        self.readback.map_async(MapMode::Read, .., move |r| {
            let _ = tx.send(r);
        });
        self.device
            .poll(PollType::Wait)
            .map_err(|e| e.to_string())?;
        rx.recv()
            .map_err(|e| e.to_string())?
            .map_err(|e| e.to_string())?;
        dst.copy_from_slice(&self.readback.get_mapped_range(..));
        self.readback.unmap();
        Ok(())
    }
}

fn pump(gpu: &Motion, mut input: impl Read, mut output: impl Write) -> Result<(), String> {
    let mut a = vec![0; SIZE];
    let mut b = vec![0; SIZE];
    let mut mid = vec![0; SIZE];
    input
        .read_exact(&mut a)
        .map_err(|_| "Sem vídeo decodificável")?;
    let write = |pipe: &mut dyn Write, data: &[u8]| {
        pipe.write_all(data).map_err(|_| "Falha ao codificar vídeo")
    };
    loop {
        write(&mut output, &a)?;
        if input.read(&mut b[..1]).map_err(|_| "Falha na leitura")? == 0 {
            write(&mut output, &a)?;
            break;
        }
        input
            .read_exact(&mut b[1..])
            .map_err(|_| "Quadro incompleto")?;
        gpu.midpoint(&a, &b, &mut mid)?;
        write(&mut output, &mid)?;
        std::mem::swap(&mut a, &mut b);
    }
    Ok(())
}

pub fn export(source: &Path) -> Result<(PathBuf, String), String> {
    let source = source.canonicalize().map_err(|_| "Arquivo indisponível")?;
    if !source.is_file() {
        return Err("Escolha um vídeo local".into());
    }
    let out = super::output(&source)?;
    let gpu = Motion::new()?;
    let tmp = out.with_extension(format!("{}.gpu.part.mp4", std::process::id()));
    let file = std::fs::File::create_new(&tmp).map_err(|_| "Destino indisponível")?;
    // Own the temporary file before starting either process.
    let run = || -> Result<(), String> {
        let mut enc = super::ffmpeg()?
            .args([
                "-v",
                "error",
                "-nostdin",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgba",
                "-s",
                "1280x720",
                "-r",
                "30",
                "-i",
                "pipe:0",
                "-an",
                "-c:v",
                "libx264",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-bf",
                "0",
                "-movflags",
                "frag_keyframe+empty_moov+default_base_moof",
                "-f",
                "mp4",
                "pipe:1",
            ])
            .stdin(Stdio::piped())
            .stdout(file)
            .spawn()
            .map_err(|_| "Falha ao iniciar codificador")?;
        let result = (|| {
            let filter = concat!(
                "setpts=PTS-STARTPTS,fps=30,",
                "scale=1280:720:force_original_aspect_ratio=decrease:reset_sar=1,",
                "pad=1280:720:(ow-iw)/2:(oh-ih)/2"
            );
            let mut dec = super::ffmpeg()?
                .args([
                    "-v",
                    "error",
                    "-xerror",
                    "-nostdin",
                    "-protocol_whitelist",
                    "file",
                    "-sseof",
                    "-5",
                    "-i",
                ])
                .arg(&source)
                .args([
                    "-map",
                    "0:V:0",
                    "-an",
                    "-vf",
                    filter,
                    "-frames:v",
                    "150",
                    "-pix_fmt",
                    "rgba",
                    "-f",
                    "rawvideo",
                    "pipe:1",
                ])
                .stdout(Stdio::piped())
                .spawn()
                .map_err(|_| "Falha ao iniciar decodificador")?;
            let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                pump(&gpu, dec.stdout.take().unwrap(), enc.stdin.take().unwrap())
            }))
            .unwrap_or_else(|_| Err("Erro na GPU. Use a exportação original.".into()));
            if result.is_err() {
                let _ = dec.kill();
            }
            let status = dec.wait().map_err(|_| "Falha no decodificador")?;
            result?;
            if !status.success() {
                return Err("Falha ao ler vídeo".into());
            }
            Ok::<(), String>(())
        })();
        if result.is_err() {
            let _ = enc.kill();
        }
        let status = enc.wait().map_err(|_| "Falha no codificador")?;
        result?;
        if !status.success() {
            return Err("Falha ao salvar vídeo".into());
        }
        std::fs::hard_link(&tmp, &out).map_err(|_| "Destino ocupado ou incompatível".into())
    };
    let result = run();
    let _ = std::fs::remove_file(tmp);
    result.map(|_| (out, gpu.name))
}

#[test]
#[ignore = "requires a hardware GPU"]
fn translation() {
    let gpu = Motion::new().unwrap();
    println!("{}", gpu.name);
    let mut seed = 19u32;
    let a: Vec<u8> = (0..SIZE)
        .map(|_| {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            (seed >> 24) as u8
        })
        .collect();
    let mut b = a.clone();
    for row in b.chunks_exact_mut(5120) {
        row.copy_within(..5104, 16);
    }
    let mut out = vec![0; SIZE];
    gpu.midpoint(&a, &b, &mut out).unwrap();
    for y in 0..720 {
        let start = y * 5120 + 128;
        let end = (y + 1) * 5120 - 128;
        assert!(out[start..end] == a[start - 8..end - 8], "row {y}");
    }
    gpu.midpoint(&a, &a, &mut out).unwrap();
    assert!(out == a);
}
