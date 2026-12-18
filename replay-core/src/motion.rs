//! Shared interpolation for live composition and offline export. No GPU work runs on the capture thread.
use std::{
    io::{Read, Write},
    path::{Path, PathBuf},
    process::Stdio,
};
use wgpu::*;
#[cfg(test)]
const SIZE: usize = 1280 * 720 * 4;
struct Motion {
    device: Device,
    queue: Queue,
    pipeline: ComputePipeline,
    group: BindGroup,
    reverse: BindGroup,
    a: Buffer,
    b: Buffer,
    out: Buffer,
    readback: Option<Buffer>,
    params: Buffer,
    width: u32,
    height: u32,
    name: String,
}
impl Motion {
    fn new() -> Result<Self, String> {
        Self::sized(1280, 720)
    }
    fn sized(width: u32, height: u32) -> Result<Self, String> {
        if !matches!((width, height), (1280, 720) | (1920, 1080)) {
            return Err("Formato inválido".into());
        }
        for backend in [Backends::METAL, Backends::DX12, Backends::VULKAN] {
            if !Instance::enabled_backend_features().contains(backend) {
                continue;
            }
            if let Ok(Ok(gpu)) = std::panic::catch_unwind(|| Self::open(backend, width, height)) {
                return Ok(gpu);
            }
        }
        Err("GPU indisponível. Use a exportação original.".into())
    }
    fn open(backends: Backends, width: u32, height: u32) -> Result<Self, String> {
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
        // Apple Silicon shares memory with Metal. Keep staging on discrete GPUs.
        let direct = cfg!(all(target_os = "macos", target_arch = "aarch64"))
            && info.backend == Backend::Metal
            && adapter
                .features()
                .contains(Features::MAPPABLE_PRIMARY_BUFFERS)
            && std::env::var_os("RW_STAGED_GPU").is_none();
        let request = |required_features| {
            pollster::block_on(adapter.request_device(&DeviceDescriptor {
                required_features,
                ..Default::default()
            }))
        };
        let (device, queue) = if direct {
            request(Features::MAPPABLE_PRIMARY_BUFFERS).or_else(|_| request(Features::empty()))
        } else {
            request(Features::empty())
        }
        .map_err(|e| e.to_string())?;
        let direct = direct
            && device
                .features()
                .contains(Features::MAPPABLE_PRIMARY_BUFFERS);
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
                size: (width * height * 4) as u64,
                usage,
                mapped_at_creation: false,
            })
        };
        let a = buffer(BufferUsages::STORAGE | BufferUsages::COPY_DST);
        let b = buffer(BufferUsages::STORAGE | BufferUsages::COPY_DST);
        let out = buffer(
            BufferUsages::STORAGE
                | if direct {
                    BufferUsages::MAP_READ
                } else {
                    BufferUsages::COPY_SRC
                },
        );
        let readback = (!direct).then(|| buffer(BufferUsages::MAP_READ | BufferUsages::COPY_DST));
        let params = device.create_buffer(&BufferDescriptor {
            label: None,
            size: 16,
            usage: BufferUsages::UNIFORM | BufferUsages::COPY_DST,
            mapped_at_creation: false,
        });
        let bind = |a: &Buffer, b: &Buffer| {
            device.create_bind_group(&BindGroupDescriptor {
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
                    BindGroupEntry {
                        binding: 3,
                        resource: params.as_entire_binding(),
                    },
                ],
            })
        };
        let group = bind(&a, &b);
        let reverse = bind(&b, &a);
        Ok(Self {
            device,
            params,
            width,
            height,
            queue,
            pipeline,
            group,
            reverse,
            a,
            b,
            out,
            readback,
            name: format!("{:?} · {}", info.backend, info.name),
        })
    }
    #[cfg(test)]
    fn midpoint(&self, a: &[u8], b: &[u8], dst: &mut [u8]) -> Result<(), String> {
        self.frame(a, b, dst, 0.5, false)
    }
    fn frame(&self, a: &[u8], b: &[u8], dst: &mut [u8], t: f32, bgra: bool) -> Result<(), String> {
        self.dispatch(a, b, dst, t, bgra, None)
    }
    // Sequential export keeps the previous second frame resident for the next pair.
    fn dispatch(
        &self,
        a: &[u8],
        b: &[u8],
        dst: &mut [u8],
        t: f32,
        bgra: bool,
        reuse: Option<bool>,
    ) -> Result<(), String> {
        let len = (self.width * self.height * 4) as usize;
        if [a.len(), b.len(), dst.len()] != [len; 3] || !(0.0..=1.0).contains(&t) {
            return Err("Quadro inválido".into());
        }
        if t <= 0.001 || t >= 0.999 {
            dst.copy_from_slice(if t <= 0.001 { a } else { b });
            return Ok(());
        }
        let params = [
            self.width as f32,
            self.height as f32,
            t,
            if bgra { 1.0 } else { 0.0 },
        ]
        .map(f32::to_le_bytes);
        self.queue
            .write_buffer(&self.params, 0, params.as_flattened());
        if reuse.is_none() {
            self.queue.write_buffer(&self.a, 0, a);
        }
        let reversed = reuse == Some(true);
        self.queue
            .write_buffer(if reversed { &self.a } else { &self.b }, 0, b);
        let mut encoder = self.device.create_command_encoder(&Default::default());
        {
            let mut pass = encoder.begin_compute_pass(&Default::default());
            pass.set_pipeline(&self.pipeline);
            pass.set_bind_group(0, if reversed { &self.reverse } else { &self.group }, &[]);
            pass.dispatch_workgroups(self.width.div_ceil(32), self.height.div_ceil(32), 1);
        }
        let result = if let Some(staging) = &self.readback {
            encoder.copy_buffer_to_buffer(&self.out, 0, staging, 0, len as u64);
            staging
        } else {
            &self.out
        };
        self.queue.submit([encoder.finish()]);
        let (tx, rx) = std::sync::mpsc::channel();
        result.map_async(MapMode::Read, .., move |r| {
            let _ = tx.send(r);
        });
        self.device
            .poll(PollType::Wait)
            .map_err(|e| e.to_string())?;
        rx.recv()
            .map_err(|e| e.to_string())?
            .map_err(|e| e.to_string())?;
        dst.copy_from_slice(&result.get_mapped_range(..));
        result.unmap();
        Ok(())
    }
}

fn pump(gpu: &Motion, mut input: impl Read, mut output: impl Write) -> Result<usize, String> {
    let mut count = 1;
    let size = (gpu.width * gpu.height * 4) as usize;
    let mut reuse = None;
    let mut a = vec![0; size];
    let mut b = vec![0; size];
    let mut mid = vec![0; size];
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
        gpu.dispatch(&a, &b, &mut mid, 0.5, false, reuse)?;
        count += 1;
        reuse = Some(!reuse.unwrap_or(false));
        write(&mut output, &mid)?;
        std::mem::swap(&mut a, &mut b);
    }
    Ok(count)
}

pub fn export(source: &Path) -> Result<(PathBuf, String), String> {
    export_profile(source, false, None)
}
pub fn export_profile(
    source: &Path,
    hd: bool,
    end_ms: Option<u64>,
) -> Result<(PathBuf, String), String> {
    let source = source.canonicalize().map_err(|_| "Arquivo indisponível")?;
    if !source.is_file() {
        return Err("Escolha um vídeo local".into());
    }
    let out;
    if let Some(ms) = end_ms {
        if ms < 5000 {
            return Err("Avance até pelo menos 5 segundos".into());
        }
        let mut name = source.file_stem().ok_or("Nome inválido")?.to_owned();
        name.push(format!("-RWND-{ms}ms.mp4"));
        out = source.with_file_name(name);
        if out.exists() {
            return Err("Este lance já foi salvo".into());
        }
    } else {
        out = super::output(&source)?;
    }
    let gpu = if hd {
        Motion::sized(1920, 1080)?
    } else {
        Motion::new()?
    };
    let hardware = hardware_encoder();
    let mut codec = hardware.unwrap_or("libx264");
    if let Err(error) = encode(&source, &out, &gpu, codec, end_ms) {
        if hardware.is_none() || error != "Falha ao salvar vídeo" {
            return Err(error);
        }
        codec = "libx264";
        encode(&source, &out, &gpu, codec, end_ms)?;
    }
    Ok((out, format!("{} · {codec}", gpu.name)))
}

// Probe actual initialization, not just the FFmpeg list of compiled codecs.
fn hardware_encoder() -> Option<&'static str> {
    #[cfg(target_os = "macos")]
    let candidates = &["h264_videotoolbox"][..];
    #[cfg(windows)]
    let candidates = &["h264_nvenc", "h264_qsv", "h264_amf"][..];
    #[cfg(not(any(target_os = "macos", windows)))]
    let candidates: &[&str] = &[];
    candidates.iter().copied().find(|name| {
        let Ok(mut cmd) = super::ffmpeg() else {
            return false;
        };
        cmd.args([
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            "color=s=1280x720:r=30",
            "-frames:v",
            "3",
        ]);
        configure_encoder(&mut cmd, name);
        let Ok(mut child) = cmd
            .args(["-f", "null", "-"])
            .stderr(Stdio::null())
            .stdout(Stdio::null())
            .spawn()
        else {
            return false;
        };
        let start = std::time::Instant::now();
        while start.elapsed() < std::time::Duration::from_secs(3) {
            match child.try_wait() {
                Ok(Some(status)) => return status.success(),
                Ok(None) => std::thread::sleep(std::time::Duration::from_millis(20)),
                Err(_) => break,
            }
        }
        let _ = child.kill();
        let _ = child.wait();
        false
    })
}

fn configure_encoder(cmd: &mut std::process::Command, codec: &str) {
    cmd.args(["-an", "-c:v", codec]);
    if codec == "libx264" {
        cmd.args(["-preset", "veryfast"]);
    } else {
        cmd.args(["-b:v", "8M"]);
    }
    if codec == "h264_videotoolbox" {
        cmd.args(["-allow_sw", "0"]);
    }
    cmd.args([
        "-pix_fmt",
        if matches!(codec, "h264_qsv" | "h264_amf") {
            "nv12"
        } else {
            "yuv420p"
        },
        "-bf",
        "0",
    ]);
}

fn encode(
    source: &Path,
    out: &Path,
    gpu: &Motion,
    codec: &str,
    end_ms: Option<u64>,
) -> Result<(), String> {
    let tmp = out.with_extension(format!("{}.gpu.part.mp4", std::process::id()));
    let file = std::fs::File::create_new(&tmp).map_err(|_| "Destino indisponível")?;
    // Own the temporary file before starting either process.
    let run = || -> Result<(), String> {
        let mut encoder = super::ffmpeg()?;
        let hd = gpu.width == 1920;
        let fps = if hd { "60" } else { "30" };
        encoder.args([
            "-v",
            "error",
            "-nostdin",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            if hd { "1920x1080" } else { "1280x720" },
            "-r",
            fps,
            "-i",
            "pipe:0",
        ]);
        configure_encoder(&mut encoder, codec);
        let mut enc = encoder
            .args([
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
            let w = gpu.width;
            let h = gpu.height;
            let filter=format!("setpts=PTS-STARTPTS,fps={fps},scale={w}:{h}:force_original_aspect_ratio=decrease:reset_sar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2");
            let seek = end_ms.map(|ms| format!("{}.{:03}", ms / 1000 - 5, ms % 1000));
            let mut dec = super::ffmpeg()?
                .args([
                    "-v",
                    "error",
                    "-xerror",
                    "-nostdin",
                    "-protocol_whitelist",
                    "file",
                    if seek.is_some() { "-ss" } else { "-sseof" },
                    seek.as_deref().unwrap_or("-5"),
                    "-i",
                ])
                .arg(&source)
                .args([
                    "-map",
                    "0:V:0",
                    "-an",
                    "-vf",
                    &filter,
                    "-frames:v",
                    if hd { "300" } else { "150" },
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
                pump(gpu, dec.stdout.take().unwrap(), enc.stdin.take().unwrap())
            }))
            .unwrap_or_else(|_| Err("Erro na GPU. Use a exportação original.".into()));
            if result.is_err() {
                let _ = dec.kill();
            }
            let status = dec.wait().map_err(|_| "Falha no decodificador")?;
            let frames = result?;
            if end_ms.is_some() && frames != if hd { 300 } else { 150 } {
                return Err("Lance incompleto. Confira a posição no vídeo.".into());
            }
            if !status.success() {
                return Err("Falha ao ler vídeo".into());
            }
            Ok::<(), String>(())
        })();
        if result.is_err() {
            let _ = enc.kill();
        }
        let status = enc.wait().map_err(|_| "Falha no codificador")?;
        if !status.success()
            && (result.is_ok()
                || result.as_ref().err().map(String::as_str) == Some("Falha ao codificar vídeo"))
        {
            return Err("Falha ao salvar vídeo".into());
        }
        result?;
        std::fs::hard_link(&tmp, &out).map_err(|_| "Destino ocupado ou incompatível".into())
    };
    let result = run();
    let _ = std::fs::remove_file(tmp);
    result
}

#[test]
#[ignore = "requires a hardware GPU"]
fn translation() {
    let gpu = Motion::new().unwrap();
    println!("{} direct={}", gpu.name, gpu.readback.is_none());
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
    let input = [&a[..], &b[..], &a[..], &a[..]].concat();
    let mut output = Vec::new();
    pump(&gpu, &input[..], &mut output).unwrap();
    assert_eq!(output.len(), SIZE * 8);
    assert!(&output[SIZE..2 * SIZE] == &out[..]);
    gpu.midpoint(&b, &a, &mut out).unwrap();
    assert!(&output[3 * SIZE..4 * SIZE] == &out[..]);
    assert!(&output[5 * SIZE..6 * SIZE] == &a[..]);
    gpu.midpoint(&a, &a, &mut out).unwrap();
    assert!(out == a);
}

// The compositor holds one reusable context per renderer, under its own lock.
#[cfg(any(windows, target_os = "macos"))]
#[no_mangle]
pub extern "C" fn rwnd_motion_create(width: u32, height: u32) -> *mut std::ffi::c_void {
    std::panic::catch_unwind(|| {
        Motion::sized(width, height)
            .ok()
            .map(|m| Box::into_raw(Box::new(m)).cast())
    })
    .ok()
    .flatten()
    .unwrap_or(std::ptr::null_mut())
}
/// # Safety
/// Context must be live, exclusively held and returned by rwnd_motion_create.
/// Input buffers must be readable for len bytes, output writable and disjoint.
#[cfg(any(windows, target_os = "macos"))]
#[no_mangle]
pub unsafe extern "C" fn rwnd_motion_frame(
    ctx: *mut std::ffi::c_void,
    a: *const u8,
    b: *const u8,
    dst: *mut u8,
    len: usize,
    t: f32,
) -> i32 {
    if ctx.is_null() || a.is_null() || b.is_null() || dst.is_null() {
        return 0;
    }
    std::panic::catch_unwind(|| unsafe {
        let m = &*ctx.cast::<Motion>();
        if len != (m.width * m.height * 4) as usize {
            return 0;
        }
        m.frame(
            std::slice::from_raw_parts(a, len),
            std::slice::from_raw_parts(b, len),
            std::slice::from_raw_parts_mut(dst, len),
            t,
            true,
        )
        .is_ok() as i32
    })
    .unwrap_or(0)
}
/// # Safety
/// Release the matching live context exactly once after all calls finish.
#[cfg(any(windows, target_os = "macos"))]
#[no_mangle]
pub unsafe extern "C" fn rwnd_motion_free(ctx: *mut std::ffi::c_void) {
    if !ctx.is_null() {
        let _ = std::panic::catch_unwind(|| unsafe { drop(Box::from_raw(ctx.cast::<Motion>())) });
    }
}

/// # Safety
/// Live context and writable, disjoint output of capacity bytes.
/// Returns size including NUL, or zero on error.
#[cfg(any(windows, target_os = "macos"))]
#[no_mangle]
pub unsafe extern "C" fn rwnd_motion_adapter(
    ctx: *const std::ffi::c_void,
    output: *mut u8,
    capacity: usize,
) -> usize {
    if ctx.is_null() || output.is_null() {
        return 0;
    }
    let name = unsafe { &(*ctx.cast::<Motion>()).name };
    if name.len() >= capacity {
        return 0;
    }
    unsafe {
        std::ptr::copy_nonoverlapping(name.as_ptr(), output, name.len());
        *output.add(name.len()) = 0;
    }
    name.len() + 1
}
