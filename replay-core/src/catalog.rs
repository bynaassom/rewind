//! Portable schema 1. Resolve a zero-based reference frame without decoding media.
use serde::{Deserialize, Serialize};
use std::{collections::HashSet, fs, path::Path};

#[derive(Serialize, Deserialize)]
pub(crate) struct Catalog {
    pub schema: u32,
    pub fight: Option<u32>,
    pub round: u32,
    pub fps: u32,
    pub start_frame: u64,
    pub end_frame_exclusive: u64,
    pub reference: String,
    pub angles: Vec<Angle>,
}

#[derive(Serialize, Deserialize)]
pub(crate) struct Angle {
    pub camera: String,
    pub file: String,
    pub delta_frames: Option<i32>,
}

impl Catalog {
    fn relative(&self, frame: u64) -> Result<u32, String> {
        frame
            .checked_sub(self.start_frame)
            .and_then(|n| u32::try_from(n).ok())
            .ok_or_else(|| "Quadro da tomada fora do replay".into())
    }

    fn validate(&self) -> Result<u32, String> {
        let len = 5 * u64::from(self.fps);
        if self.schema != 1
            || self.reference != "A"
            || !matches!(self.fps, 30 | 60)
            || self.end_frame_exclusive.checked_sub(self.start_frame) != Some(len)
            || !(1..=4).contains(&self.angles.len())
        {
            return Err("Catálogo incompatível".into());
        }
        let mut seen = HashSet::new();
        for a in &self.angles {
            if !matches!(a.camera.as_str(), "A" | "B" | "C" | "D")
                || !seen.insert(&a.camera)
                || a.file != format!("{}.mp4", a.camera)
                || (a.camera == "A" && a.delta_frames != Some(0))
                || a.delta_frames
                    .is_some_and(|d| u64::from(d.unsigned_abs()) >= len)
            {
                return Err("Ângulo ou calibração inválida".into());
            }
        }
        Ok(len as u32)
    }
}

fn load(path: &Path) -> Result<(Catalog, u32), String> {
    let meta = path
        .symlink_metadata()
        .map_err(|_| "Catálogo indisponível")?;
    if !meta.is_file() || meta.len() > 65536 {
        return Err("Arquivo de catálogo inválido".into());
    }
    let catalog: Catalog =
        serde_json::from_reader(fs::File::open(path).map_err(|_| "Erro de leitura")?)
            .map_err(|_| "Catálogo inválido")?;
    let len = catalog.validate()?;
    Ok((catalog, len))
}

fn available(path: &Path, angle: &Angle) -> bool {
    path.with_file_name(&angle.file)
        .symlink_metadata()
        .is_ok_and(|m| m.is_file() && m.len() > 0)
}

/// Longest half-open interval on A's timeline valid for every requested clip.
pub fn sync_window(path: &Path, cameras: &str) -> Result<serde_json::Value, String> {
    plan_range(path, cameras, None)
}

/// Require an exact half-open cut on A's timeline. Never silently shorten it.
pub fn sync_cut(
    path: &Path,
    cameras: &str,
    start: u32,
    end: u32,
) -> Result<serde_json::Value, String> {
    plan_range(path, cameras, Some(Cut::Local(start, end)))
}

/// Use absolute frame numbers from the original take.
pub fn source_cut(
    path: &Path,
    cameras: &str,
    start: u64,
    end: u64,
) -> Result<serde_json::Value, String> {
    plan_range(path, cameras, Some(Cut::Source(start, end)))
}

enum Cut {
    Local(u32, u32),
    Source(u64, u64),
}

fn plan_range(path: &Path, cameras: &str, cut: Option<Cut>) -> Result<serde_json::Value, String> {
    let (catalog, len) = load(path)?;
    let mut seen = HashSet::new();
    let mut offsets = Vec::new();
    if cameras.is_empty() {
        return Err("Selecione ao menos uma câmera".into());
    }
    for camera in cameras.chars() {
        if !seen.insert(camera) {
            return Err("Câmera repetida".into());
        }
        let a = catalog
            .angles
            .iter()
            .find(|a| a.camera == camera.to_string())
            .ok_or_else(|| format!("Câmera {camera} ausente"))?;
        if !available(path, a) {
            return Err(format!("Arquivo de {camera} indisponível"));
        }
        let delta = a
            .delta_frames
            .ok_or_else(|| format!("Câmera {camera} sem calibração"))?;
        offsets.push((a, delta));
    }
    // Validation bounds the length and absolute offsets to at most 300 frames.
    let (mut start, mut end) = (0, len as i32);
    for (_, d) in &offsets {
        start = start.max(-d);
        end = end.min(len as i32 - d);
    }
    if start >= end {
        return Err("Sem quadros em comum".into());
    }
    if let Some(cut) = cut {
        let (first, limit) = match cut {
            Cut::Local(a, b) => (a, b),
            Cut::Source(a, b) => (catalog.relative(a)?, catalog.relative(b)?),
        };
        if first >= limit || first < start as u32 || limit > end as u32 {
            return Err(format!(
                "Corte inválido para o intervalo comum [{start}, {end})"
            ));
        }
        start = first as i32;
        end = limit as i32;
    }
    let angles: Vec<_> = offsets.iter().map(|(a,d)| serde_json::json!({
        "camera": a.camera, "file": a.file, "start_frame": start+d, "end_frame_exclusive": end+d
    })).collect();
    Ok(serde_json::json!({
        "reference": catalog.reference, "fps": catalog.fps, "frame_count": end-start,
        "start_frame": start, "end_frame_exclusive": end,
        "source_start_frame": catalog.start_frame + start as u64,
        "source_end_frame_exclusive": catalog.start_frame + end as u64,
        "angles": angles
    }))
}

pub fn resolve(path: &Path, frame: u32) -> Result<serde_json::Value, String> {
    let (catalog, len) = load(path)?;
    resolve_frame(path, catalog, len, frame)
}

/// Resolve an absolute frame against the same manifest snapshot as the angles.
pub fn resolve_source(path: &Path, source: u64) -> Result<serde_json::Value, String> {
    let (catalog, len) = load(path)?;
    let frame = catalog.relative(source)?;
    resolve_frame(path, catalog, len, frame)
}

fn resolve_frame(
    path: &Path,
    catalog: Catalog,
    len: u32,
    frame: u32,
) -> Result<serde_json::Value, String> {
    if frame >= len {
        return Err("Quadro fora do replay".into());
    }
    let mut result = serde_json::to_value(&catalog).map_err(|_| "Erro ao gerar resposta")?;
    result["reference_frame"] = frame.into();
    result["source_frame"] = (catalog.start_frame + u64::from(frame)).into();
    for (i, a) in catalog.angles.iter().enumerate() {
        let available = available(path, a);
        let target = a
            .delta_frames
            .and_then(|d| frame.checked_add_signed(d))
            .filter(|f| *f < len);
        let status = match (available, a.delta_frames, target) {
            (false, _, _) => "unavailable",
            (_, None, _) => "uncalibrated",
            (_, _, None) => "out_of_range",
            _ => "ok",
        };
        result["angles"][i]["status"] = status.into();
        result["angles"][i]["frame"] = target.filter(|_| available).into();
    }
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn validate_schema_and_paths() {
        let mut c = Catalog {
            schema: 1,
            fight: None,
            round: 1,
            fps: 60,
            start_frame: 5_000_000_000,
            end_frame_exclusive: 5_000_000_300,
            reference: "A".into(),
            angles: vec![Angle {
                camera: "B".into(),
                file: "B.mp4".into(),
                delta_frames: Some(-299),
            }],
        };
        // Recuperação preserva B calibrada mesmo quando A foi perdida.
        assert_eq!(c.validate(), Ok(300));
        c.angles[0].delta_frames = Some(300);
        assert!(c.validate().is_err());
        c.angles[0].delta_frames = Some(-300);
        assert!(c.validate().is_err());
        c.angles[0].delta_frames = Some(i32::MIN);
        assert!(c.validate().is_err());
        c.angles[0].delta_frames = None;
        c.angles[0].file = "../B.mp4".into();
        assert!(c.validate().is_err());
        c.angles[0].file = "B.mp4".into();
        c.angles.push(Angle {
            camera: "B".into(),
            file: "B.mp4".into(),
            delta_frames: None,
        });
        assert!(c.validate().is_err());
        c.angles.pop();
        c.end_frame_exclusive = 0;
        assert!(c.validate().is_err());
    }
}
