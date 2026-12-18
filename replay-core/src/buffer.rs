//! One-second TS segments. The next file is the close marker.
use serde::{Deserialize, Serialize};
use std::{
    collections::HashMap,
    fs,
    io::Write,
    path::{Path, PathBuf},
};
const PREFIX: [&str; 4] = ["", "B", "C", "D"];
#[derive(Deserialize)]
pub struct Take {
    fight: Option<u32>,
    sync: Option<Vec<i32>>,
    #[serde(default)]
    simulated: bool,
    cameras: Option<usize>,
    fps: Option<u32>,
    #[serde(default)]
    dual: bool,
    #[serde(default)]
    lost: Vec<usize>,
    #[serde(default)]
    gaps: Vec<(u32, u32)>,
    #[serde(default)]
    breaks: HashMap<String, Vec<(u32, u32)>>,
    rounds: Vec<(u32, u32)>,
}
#[derive(Serialize, Debug)]
pub struct Plan {
    pub start: u32,
    pub end: u32,
    pub round: u32,
    pub labels: Vec<String>,
}
fn segment(dir: &Path, p: &str, n: u32) -> bool {
    dir.join(format!("{p}{n:08}.ts"))
        .symlink_metadata()
        .is_ok_and(|m| m.is_file() && m.len() > 0)
}
impl Take {
    fn count(&self) -> Result<usize, String> {
        let count = self.cameras.unwrap_or(if self.dual { 2 } else { 1 });
        if !(1..=4).contains(&count) {
            return Err("Número de câmeras inválido".into());
        }
        Ok(count)
    }
    pub fn plan(&self, dir: &Path, end: u32, size: u32) -> Result<Plan, String> {
        if !matches!(size, 3 | 5 | 10 | 15) || end < size || end > 99999999 {
            return Err("Intervalo inválido".into());
        }
        let start = end - size;
        let overlap = |(lo, hi): &(u32, u32)| start < *hi && end > *lo;
        if self.gaps.iter().any(overlap) {
            return Err("Janela cruza lacuna de reconexão".into());
        }
        let round = self
            .rounds
            .iter()
            .rev()
            .find(|(at, _)| *at < end)
            .ok_or("Round indisponível")?
            .1;
        let mut labels = Vec::new();
        for (i, p) in PREFIX.iter().take(self.count()?).enumerate() {
            if self
                .breaks
                .get(&i.to_string())
                .is_some_and(|v| v.iter().any(overlap))
            {
                continue;
            }
            // The next file can still be empty while FFmpeg starts writing it.
            if dir
                .join(format!("{p}{end:08}.ts"))
                .symlink_metadata()
                .is_ok_and(|m| m.is_file())
                && (start..end).all(|n| segment(dir, p, n))
            {
                labels.push(p.to_string())
            }
        }
        if labels.is_empty() {
            return Err("Aguarde um trecho contínuo após a reconexão".into());
        }
        Ok(Plan {
            start,
            end,
            round,
            labels,
        })
    }
    fn latest(&self, dir: &Path) -> Result<u32, String> {
        let mut last = [0; 4];
        let count = self.count()?;
        for entry in fs::read_dir(dir)
            .map_err(|_| "Pasta indisponível")?
            .flatten()
        {
            let name = entry.file_name();
            let Some(name) = name.to_str().and_then(|s| s.strip_suffix(".ts")) else {
                continue;
            };
            for (i, p) in PREFIX.iter().take(count).enumerate() {
                if let Some(n) = name
                    .strip_prefix(p)
                    .filter(|s| s.len() == 8 && s.bytes().all(|b| b.is_ascii_digit()))
                    .and_then(|s| s.parse::<u32>().ok())
                {
                    last[i] = last[i].max(n)
                }
            }
        }
        (0..count)
            .filter(|i| !self.lost.contains(i))
            .map(|i| last[i])
            .min()
            .ok_or("Sem fonte ativa".into())
    }
}
pub fn request(dir: &Path, end: u32, size: u32) -> Result<Plan, String> {
    let take: Take =
        serde_json::from_reader(std::io::stdin().lock()).map_err(|_| "Metadados inválidos")?;
    take.plan(dir, end, size)
}
// Keep source frame deltas even if the reference camera is missing.
// Never infer calibration from a pending measurement.
fn catalog(take: &Take, plan: &Plan, fps: u32) -> Result<Vec<u8>, String> {
    let count = take.count()?;
    if let Some(sync) = &take.sync {
        if sync.len() != count
            || sync[0] != 0
            || sync
                .iter()
                .any(|v| v.unsigned_abs() >= fps * (plan.end - plan.start))
        {
            return Err("Calibração incompatível com o trecho".into());
        }
    }
    let mut angles = Vec::new();
    for label in &plan.labels {
        let i = PREFIX
            .iter()
            .position(|p| p == label)
            .ok_or("Ângulo inválido")?;
        let name = ["A", "B", "C", "D"][i];
        let delta = take
            .sync
            .as_ref()
            .map(|v| v[i])
            .or_else(|| (take.simulated || i == 0).then_some(0));
        angles.push(crate::catalog::Angle {
            camera: name.into(),
            file: format!("{name}.mp4"),
            delta_frames: delta,
        });
    }
    serde_json::to_vec_pretty(&crate::catalog::Catalog {
        schema: 1,
        fight: take.fight,
        round: plan.round,
        fps,
        start_frame: u64::from(plan.start) * u64::from(fps),
        end_frame_exclusive: u64::from(plan.end) * u64::from(fps),
        reference: "A".into(),
        angles,
    })
    .map_err(|_| "Erro ao gerar catálogo".into())
}
pub fn export(path: &Path) -> Result<PathBuf, String> {
    let dir = path.parent().ok_or("Pasta inválida")?;
    let take: Take =
        serde_json::from_reader(fs::File::open(path).map_err(|_| "Tomada indisponível")?)
            .map_err(|_| "Metadados inválidos")?;
    let plan = take.plan(dir, take.latest(dir)?, 5)?;
    let fps = take
        .fps
        .filter(|v| matches!(v, 30 | 60))
        .ok_or("Taxa de quadros inválida")?;
    let metadata = catalog(&take, &plan, fps)?;
    let folder = dir.join(format!(
        "RWND-R{}-{}-{}",
        plan.round,
        plan.end,
        plan.labels
            .iter()
            .map(|s| if s.is_empty() { "A" } else { s })
            .collect::<String>()
    ));
    fs::create_dir(&folder).map_err(|_| "Pasta de saída existente ou sem permissão")?;
    let result = (|| {
        for p in &plan.labels {
            let label = if p.is_empty() { "A" } else { p };
            let mut child = crate::ffmpeg()?
                .current_dir(dir)
                .args([
                    "-v",
                    "error",
                    "-nostdin",
                    "-xerror",
                    "-progress",
                    "pipe:1",
                    "-n",
                    "-protocol_whitelist",
                    "file,pipe",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    "pipe:0",
                    "-map",
                    "0:v:0",
                    "-an",
                    "-c:v",
                    "copy",
                    "-movflags",
                    "+faststart",
                ])
                .arg(folder.join(format!("{label}.mp4")))
                .stdout(std::process::Stdio::piped())
                .stdin(std::process::Stdio::piped())
                .spawn()
                .map_err(|_| "Falha ao abrir FFmpeg")?;
            let mut input = child.stdin.take().ok_or("Falha no canal")?;
            let written = (plan.start..plan.end)
                .try_for_each(|n| writeln!(input, "file 'file:{p}{n:08}.ts'\nduration 1"));
            drop(input);
            let output = child.wait_with_output().map_err(|_| "Erro de leitura")?;
            let frames = String::from_utf8_lossy(&output.stdout)
                .lines()
                .filter_map(|l| l.strip_prefix("frame=")?.trim().parse::<u32>().ok())
                .next_back();
            if !output.status.success() || frames != Some(5 * fps) || written.is_err() {
                return Err("Falha na extração de segmentos".into());
            }
        }
        let path = folder.join("replay.json");
        let mut file = fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&path)
            .map_err(|_| "Falha ao criar catálogo")?;
        if file
            .write_all(&metadata)
            .and_then(|_| file.sync_all())
            .is_err()
        {
            drop(file);
            let _ = fs::remove_file(path);
            return Err("Falha ao gravar catálogo".into());
        }
        Ok(folder.clone())
    })();
    if result.is_err() {
        for p in &plan.labels {
            let label = if p.is_empty() { "A" } else { p };
            let _ = fs::remove_file(folder.join(format!("{label}.mp4")));
        }
        let _ = fs::remove_dir(folder);
    }
    result
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn barrier() {
        let dir = std::env::temp_dir().join(format!("rwnd-test-{}", std::process::id()));
        fs::create_dir(&dir).unwrap();
        let mut t: Take =
            serde_json::from_str(r#"{"dual":true,"rounds":[[0,1],[5,2]],"breaks":{"1":[[1,3]]}}"#)
                .unwrap();
        for p in ["", "B"] {
            for n in 0..=8 {
                fs::write(dir.join(format!("{p}{n:08}.ts")), [1]).unwrap()
            }
        }
        assert_eq!(t.plan(&dir, 5, 3).unwrap().labels, [""]);
        assert_eq!(t.plan(&dir, 5, 3).unwrap().round, 1);
        assert_eq!(t.plan(&dir, 6, 3).unwrap().labels, ["", "B"]);
        assert_eq!(t.plan(&dir, 6, 3).unwrap().round, 2);
        assert!(t.plan(&dir, 9, 3).is_err());
        assert!(t.plan(&dir, 2, 3).is_err());
        t.gaps.push((6, 7));
        assert!(t.plan(&dir, 8, 3).is_err());
        fs::write(dir.join("00000004.ts"), []).unwrap();
        assert_eq!(t.plan(&dir, 6, 3).unwrap().labels, ["B"]);
        fs::remove_dir_all(dir).unwrap()
    }
}

// Only advance when every active camera has opened its next segment.
// Reconnection boundaries may jump over holes intentionally left on disk.
impl Take {
    pub fn advance(&self, dir: &Path, mut n: u32) -> Result<u32, String> {
        let active: Vec<_> = PREFIX
            .iter()
            .take(self.count()?)
            .enumerate()
            .filter(|(i, _)| !self.lost.contains(i))
            .map(|(_, p)| p)
            .collect();
        if active.is_empty() {
            return Ok(n);
        }
        let ready = |index: u32| {
            active.iter().all(|p| {
                dir.join(format!("{p}{index:08}.ts"))
                    .symlink_metadata()
                    .is_ok_and(|m| m.is_file())
            })
        };
        let mut jumps: Vec<_> = self.breaks.values().flatten().map(|&(_, hi)| hi).collect();
        jumps.sort_unstable();
        for hi in jumps {
            if hi > n && ready(hi) {
                n = hi
            }
        }
        for &(lo, hi) in &self.gaps {
            if lo <= n && n < hi && ready(hi) {
                n = hi - 1
            }
        }
        while n < 99_999_999 && ready(n + 1) {
            n += 1
        }
        Ok(n)
    }
}

/// Read-only bridge for the Mac recorder.
///
/// # Safety
/// Both pointers must refer to valid NUL-terminated UTF-8 strings for the duration of the call.
#[cfg(target_os = "macos")]
#[no_mangle]
pub unsafe extern "C" fn rwnd_seconds(
    folder: *const std::ffi::c_char,
    metadata: *const std::ffi::c_char,
    start: u32,
) -> i64 {
    if folder.is_null() || metadata.is_null() {
        return -1;
    }
    std::panic::catch_unwind(|| {
        let dir = unsafe { std::ffi::CStr::from_ptr(folder) }.to_str().ok()?;
        let raw = unsafe { std::ffi::CStr::from_ptr(metadata) }.to_bytes();
        let take: Take = serde_json::from_slice(raw).ok()?;
        take.advance(Path::new(dir), start).ok().map(i64::from)
    })
    .ok()
    .flatten()
    .unwrap_or(-1)
}

// A partial file is occupied too. Reserve one empty second across all angles.
pub fn restart_index(dir: &Path, current: u32) -> std::io::Result<u32> {
    let mut last = current;
    for entry in fs::read_dir(dir)? {
        let name = entry?.file_name();
        let Some(stem) = name.to_str().and_then(|s| s.strip_suffix(".ts")) else {
            continue;
        };
        let digits = stem.strip_prefix(['B', 'C', 'D']).unwrap_or(stem);
        if digits.len() == 8 && digits.bytes().all(|b| b.is_ascii_digit()) {
            last = last.max(digits.parse().unwrap());
        }
    }
    if last > 99_999_996 {
        return Err(std::io::Error::other("Índice esgotado"));
    }
    Ok(last + 2)
}

/// # Safety
/// folder must point to a NUL-terminated UTF-8 path for the duration of this call.
#[cfg(target_os = "macos")]
#[no_mangle]
pub unsafe extern "C" fn rwnd_restart_index(folder: *const std::ffi::c_char, current: u32) -> i64 {
    if folder.is_null() {
        return -1;
    }
    std::panic::catch_unwind(|| {
        let dir = unsafe { std::ffi::CStr::from_ptr(folder) }.to_str().ok()?;
        restart_index(Path::new(dir), current).ok().map(i64::from)
    })
    .ok()
    .flatten()
    .unwrap_or(-1)
}

#[test]
fn safe_restart() {
    let dir = std::env::temp_dir().join(format!(
        "rwnd-restart-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    fs::create_dir(&dir).unwrap();
    for name in [
        "00000001.ts",
        "D00000009.ts",
        "B00000007.ts",
        "CD99999999.ts",
        "preview.jpg",
    ] {
        fs::write(dir.join(name), []).unwrap();
    }
    assert_eq!(restart_index(&dir, 4).unwrap(), 11);
    assert_eq!(restart_index(&dir, 20).unwrap(), 22);
    assert!(restart_index(&dir, 99_999_997).is_err());
    fs::remove_dir_all(&dir).unwrap();
    assert!(restart_index(&dir, 1).is_err());
}
