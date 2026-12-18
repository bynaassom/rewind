// Standalone ABI consumer. Links the packaged shared library, not a Rust rlib.
use std::{ffi::c_void, io::Write, time::Instant};
#[link(name = "rwnd", kind = "dylib")]
extern "C" {
    fn rwnd_motion_create(w: u32, h: u32) -> *mut c_void;
    fn rwnd_motion_free(ctx: *mut c_void);
    fn rwnd_motion_adapter(ctx: *const c_void, dst: *mut u8, len: usize) -> usize;
    fn rwnd_motion_frame(
        ctx: *mut c_void,
        a: *const u8,
        b: *const u8,
        out: *mut u8,
        len: usize,
        t: f32,
    ) -> i32;
}
struct Context(*mut c_void);
impl Drop for Context {
    fn drop(&mut self) {
        unsafe { rwnd_motion_free(self.0) }
    }
}
fn check(w: usize, h: usize) -> Result<String, String> {
    let ctx = Context(unsafe { rwnd_motion_create(w as u32, h as u32) });
    if ctx.0.is_null() {
        return Err("GPU indisponível ou falha ao iniciar o motor".into());
    }
    let mut name = [0u8; 1024];
    let n = unsafe { rwnd_motion_adapter(ctx.0, name.as_mut_ptr(), name.len()) };
    if n < 2 || n > name.len() {
        return Err("Adaptador desconhecido".into());
    }
    let gpu = String::from_utf8_lossy(&name[..n - 1]);
    let mut a = vec![0u32; w * h];
    let mut b = a.clone();
    let mut out = a.clone();
    let mut seed = 19u32;
    for i in 0..w * h {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        a[i] = seed | 0xff000000;
        b[i] = a[if i % w < 4 { i } else { i - 4 }];
    }
    let render = |out: &mut [u32], k: usize| -> Result<(), String> {
        let status = unsafe {
            rwnd_motion_frame(
                ctx.0,
                a.as_ptr().cast(),
                b.as_ptr().cast(),
                out.as_mut_ptr().cast(),
                out.len() * 4,
                k as f32 / 4.,
            )
        };
        if status != 1 {
            return Err(format!("{gpu}: falha no quadro {k}/4"));
        }
        Ok(())
    };
    for k in 0..=4 {
        render(&mut out, k)?;
        let valid = match k {
            0 => out == a,
            4 => out == b,
            _ => (0..h).all(|y| {
                let l = y * w + 32;
                let r = (y + 1) * w - 32;
                out[l..r] == a[l - k..r - k]
            }),
        };
        if !valid {
            return Err(format!("{gpu}: pixels divergentes em {k}/4"));
        }
    }
    let mut ms = [0.; 120];
    for (i, v) in ms.iter_mut().enumerate() {
        let start = Instant::now();
        render(&mut out, i % 3 + 1)?;
        *v = start.elapsed().as_secs_f64() * 1000.;
    }
    ms.sort_by(f64::total_cmp);
    Ok(format!(
        "{gpu} | pixels OK | média {:.2} ms | p95 {:.2} ms | acima de 16,67 ms: {}/120",
        ms.iter().sum::<f64>() / 120.,
        ms[113],
        ms.iter().filter(|&&t| t > 1000. / 60.).count()
    ))
}
fn main() {
    let mut report = String::from(
        "REWIND | interpolação sintética BGRA com transferência. Sem captura ou codificação.\n",
    );
    let mut failed = false;
    for (w, h) in [(1280, 720), (1920, 1080)] {
        let result = check(w, h).unwrap_or_else(|e| {
            failed = true;
            format!("FALHA: {e}")
        });
        report.push_str(&format!("{w}x{h} | {result}\n"));
    }
    print!("{report}");
    let path = format!("RWND-GPU-{}.txt", std::process::id());
    match std::fs::File::create_new(&path).and_then(|mut f| f.write_all(report.as_bytes())) {
        Ok(()) => println!("Relatório local: {path}"),
        Err(e) => eprintln!("Não foi possível salvar: {e}"),
    }
    if failed {
        std::process::exit(1)
    }
}
