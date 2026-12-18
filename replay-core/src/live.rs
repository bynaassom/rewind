//! Short, operator-initiated recording for the Windows bench.
use crate::buffer::Take;
use std::{
    fs,
    io::Write,
    path::{Path, PathBuf},
    process::{Child, Stdio},
    time::{Duration, Instant, SystemTime, UNIX_EPOCH},
};

pub fn device_names(log: &str) -> Vec<String> {
    let all: Vec<_> = log
        .lines()
        .filter_map(|line| {
            let line = line.trim().strip_suffix(" (video)")?;
            let (_, quoted) = line.split_once('"')?;
            let name = quoted.strip_suffix('"')?;
            (!name.is_empty() && !name.contains([':', '"'])).then_some(name)
        })
        .collect();
    all.iter()
        .filter(|name| all.iter().filter(|n| n == name).count() == 1)
        .map(|s| s.to_string())
        .collect()
}

pub fn devices() -> Result<Vec<String>, String> {
    let out = crate::ffmpeg()?
        .args([
            "-hide_banner",
            "-list_devices",
            "true",
            "-f",
            "dshow",
            "-i",
            "dummy",
        ])
        .stdin(Stdio::null())
        .output()
        .map_err(|_| "Falha ao listar câmeras")?;
    let names = device_names(&String::from_utf8_lossy(&out.stderr));
    if names.is_empty() {
        return Err("Sem câmera com nome único. Confira o suporte DirectShow do FFmpeg.".into());
    }
    Ok(names)
}

fn capture_message(status: std::io::Result<Option<std::process::ExitStatus>>) -> String {
    match status {
        Ok(None) => "Captura iniciada".into(),
        Ok(Some(exit)) if exit.success() => "Captura encerrada".into(),
        Ok(Some(exit)) => format!("Falha na captura ({exit}). Confira capture.log"),
        Err(error) => format!("Não foi possível consultar a captura ({error})"),
    }
}

pub struct Session {
    pub folder: PathBuf,
    child: Child,
    take: Take,
    seconds: u32,
}
impl Session {
    pub fn start(base: &Path, device: Option<&str>) -> Result<Self, String> {
        let mut cmd = crate::ffmpeg()?;
        let stamp = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|_| "Relógio inválido")?
            .as_millis();
        let folder = base.join(format!("RWND-{stamp}"));
        fs::create_dir(&folder).map_err(|_| "Use uma pasta local com permissão de gravação")?;
        let data = serde_json::json!({"fps":30,"cameras":1,"fight":1,"rounds":[[0,1]],"marks":[],"expires":null,"started":stamp/1000,"simulated":device.is_none()});
        fs::write(folder.join("fight.json"), data.to_string())
            .map_err(|_| "Falha ao criar tomada")?;
        cmd.current_dir(&folder)
            .args(["-hide_banner", "-v", "error", "-n"]);
        if let Some(name) = device {
            cmd.args(["-f", "dshow", "-i", &format!("video={name}")]);
        } else {
            cmd.args(["-re", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=30"]);
        }
        let log = fs::File::create(folder.join("capture.log")).map_err(|_| "Falha ao abrir log")?;
        let child=cmd.args(["-t","60","-map","0:v:0","-an","-vf","fps=30,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p","-c:v","libx264","-preset","veryfast","-b:v","4M","-maxrate","5M","-bufsize","8M","-g","30","-bf","0","-sc_threshold","0","-f","segment","-segment_time","1","-reset_timestamps","1","%08d.ts"])
 .stdin(Stdio::piped()).stderr(log).stdout(Stdio::null()).spawn().map_err(|_|"Falha ao iniciar FFmpeg")?;
        Ok(Self {
            folder,
            child,
            take: serde_json::from_value(data).expect("static take schema"),
            seconds: 0,
        })
    }
    pub fn seconds(&mut self) -> Result<u32, String> {
        self.seconds = self.take.advance(&self.folder, self.seconds)?;
        Ok(self.seconds)
    }
    pub fn status_message(&mut self) -> String {
        capture_message(self.child.try_wait())
    }
    pub fn running(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }
    pub fn wait_ready(&mut self) -> Result<(), String> {
        let start = Instant::now();
        while self.seconds()? < 5 {
            if !self.running() || start.elapsed() > Duration::from_secs(16) {
                return Err(format!(
                    "Sem 5 s de vídeo. Confira {}",
                    self.folder.join("capture.log").display()
                ));
            }
            std::thread::sleep(Duration::from_millis(100));
        }
        Ok(())
    }
    pub fn mark(&self) -> Result<PathBuf, String> {
        crate::buffer::export(&self.folder.join("fight.json"))
    }
}
impl Drop for Session {
    fn drop(&mut self) {
        if let Some(mut input) = self.child.stdin.take() {
            let _ = input.write_all(b"q\n");
        }
        let start = Instant::now();
        while self.running() && start.elapsed() < Duration::from_secs(2) {
            std::thread::sleep(Duration::from_millis(50));
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[test]
fn parse_devices() {
    assert_eq!(device_names("[dshow] \"Cam\" (video)\n[dshow] \"Mic\" (audio)\n[dshow] \"USB\" (video)\n[dshow] \"USB\" (video)"),["Cam"]);
}
#[test]
#[ignore = "requires FFmpeg with libx264"]
fn record_demo() {
    let mut s = Session::start(&std::env::temp_dir(), None).unwrap();
    s.wait_ready().unwrap();
    let before = s.seconds().unwrap();
    let out = s.mark().unwrap();
    assert!(out.join("A.mp4").is_file());
    std::thread::sleep(Duration::from_secs(2));
    assert!(s.seconds().unwrap() > before);
    let dir = s.folder.clone();
    drop(s);
    fs::remove_dir_all(dir).unwrap();
}

#[cfg(all(test, unix))]
#[test]
fn capture_status_distinguishes_failure_from_completion() {
    use std::os::unix::process::ExitStatusExt;
    use std::process::ExitStatus;
    assert_eq!(capture_message(Ok(None)), "Captura iniciada");
    assert_eq!(
        capture_message(Ok(Some(ExitStatus::from_raw(0)))),
        "Captura encerrada"
    );
    let failed = capture_message(Ok(Some(ExitStatus::from_raw(7 << 8))));
    assert!(failed.contains("capture.log") && failed.contains('7'));
    let unknown = capture_message(Err(std::io::Error::other("consulta indisponível")));
    assert!(unknown.contains("consulta indisponível"));
}
