use std::{
    ffi::{OsStr, OsString},
    fs,
    path::PathBuf,
};

struct Cut {
    file: PathBuf,
    start_ms: u64,
    seconds: u64,
    factor: u64,
}
struct Plan {
    height: u64,
    dip: u64,
    cuts: Vec<Cut>,
}
fn number(s: &OsStr) -> Result<u64, String> {
    s.to_str()
        .and_then(|n| n.parse().ok())
        .ok_or_else(|| "Valor numérico inválido".into())
}
fn parse(args: &[OsString]) -> Result<Plan, String> {
    if !(6..=50).contains(&args.len()) || (args.len() - 2) % 4 != 0 {
        return Err("Escolha de 1 a 12 lances completos.".into());
    }
    let height = number(&args[0])?;
    let dip = number(&args[1])?;
    if !matches!(height, 720 | 1080) || !matches!(dip, 0 | 6 | 12) {
        return Err("Resolução ou transição inválida".into());
    }
    let mut cuts = vec![];
    for group in args[2..].chunks_exact(4) {
        let file = PathBuf::from(&group[0]);
        let end = number(&group[1])?;
        let seconds = number(&group[2])?;
        let speed = number(&group[3])?;
        if !file.is_absolute()
            || !matches!(seconds, 5 | 10 | 15)
            || !matches!(speed, 25 | 50 | 100)
            || end < seconds * 1000
            || end > i64::MAX as u64 / 1000
        {
            return Err("Confira o vídeo, a posição, a duração e a velocidade.".into());
        }
        cuts.push(Cut {
            file,
            start_ms: end - seconds * 1000,
            seconds,
            factor: 100 / speed,
        });
    }
    Ok(Plan { height, dip, cuts })
}
pub fn export(args: &[OsString]) -> Result<PathBuf, String> {
    let plan = parse(args)?;
    let mut cmd = crate::ffmpeg()?;
    cmd.args([
        "-v",
        "error",
        "-nostdin",
        "-n",
        "-xerror",
        "-filter_complex_threads",
        "2",
        "-progress",
        "pipe:1",
        "-nostats",
    ]);
    let mut filters = String::new();
    let mut labels = String::new();
    let mut total = 0;
    let h = plan.height;
    let w = h * 16 / 9;
    for (i, c) in plan.cuts.iter().enumerate() {
        if !c.file.is_file() {
            return Err(format!("Lance {} indisponível", i + 1));
        }
        let start = format!("{}.{:03}", c.start_ms / 1000, c.start_ms % 1000);
        cmd.args([
            "-protocol_whitelist",
            "file",
            "-threads",
            "1",
            "-ss",
            &start,
            "-t",
            &c.seconds.to_string(),
            "-i",
        ])
        .arg(&c.file);
        let frames = c.seconds * 60 * c.factor;
        total += frames;
        filters+=&format!("[{i}:v:0]setpts=PTS-STARTPTS,fps=60,trim=end_frame={},scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p,setpts=PTS*{},fps=60,trim=end_frame={frames}",c.seconds*60,c.factor);
        if plan.dip > 0 {
            if i > 0 {
                filters += &format!(",fade=t=in:s=0:n={}", plan.dip)
            }
            if i + 1 < plan.cuts.len() {
                filters += &format!(",fade=t=out:s={}:n={}", frames - plan.dip, plan.dip)
            }
        }
        filters += &format!("[v{i}];");
        labels += &format!("[v{i}]");
    }
    filters += &format!("{labels}concat=n={}:v=1:a=0[out]", plan.cuts.len());
    let first = &plan.cuts[0].file;
    let mut name = first.file_stem().ok_or("Nome inválido")?.to_owned();
    let stamp = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map_err(|_| "Relógio indisponível")?
        .as_millis();
    name.push(format!("-REWIND-{stamp}.mp4"));
    let out = first.with_file_name(name);
    let tmp = out.with_extension(format!("{}.part.mp4", std::process::id()));
    if tmp.exists() || out.exists() {
        return Err("Destino ocupado".into());
    }
    let result = cmd
        .args([
            "-filter_complex",
            &filters,
            "-map",
            "[out]",
            "-an",
            "-c:v",
            "libx264",
            "-threads",
            "2",
            "-preset",
            "veryfast",
            "-crf",
            "18",
            "-fps_mode",
            "cfr",
            "-r",
            "60",
            "-movflags",
            "+faststart",
        ])
        .arg(&tmp)
        .output()
        .map_err(|_| "Falha ao executar FFmpeg")?;
    let progress = String::from_utf8_lossy(&result.stdout);
    let count = progress
        .lines()
        .filter_map(|l| l.strip_prefix("frame=")?.trim().parse::<u64>().ok())
        .last();
    let saved = if result.status.success() && count == Some(total) {
        fs::hard_link(&tmp, &out)
            .map(|_| out)
            .map_err(|_| "Falha ao salvar. Confira a escrita em disco NTFS.".to_string())
    } else {
        Err(format!("Montagem incompleta ({}/{total} quadros). Confira a posição dos cortes e FFmpeg com libx264. {}",count.unwrap_or(0),String::from_utf8_lossy(&result.stderr).chars().take(300).collect::<String>()))
    };
    let _ = fs::remove_file(tmp);
    saved
}

#[test]
fn limits() {
    let mut a: Vec<OsString> = ["720", "6", "x", "5000", "5", "50"]
        .iter()
        .map(OsString::from)
        .collect();
    a[2] = std::env::current_exe().unwrap().into_os_string();
    assert_eq!(parse(&a).unwrap().cuts[0].start_ms, 0);
    for (i, val) in [
        (0, "540"),
        (1, "9"),
        (3, "4999"),
        (4, "0"),
        (5, "0"),
        (5, "75"),
    ] {
        let mut bad = a.clone();
        bad[i] = val.into();
        assert!(parse(&bad).is_err());
    }
    assert!(parse(&a[..5]).is_err());
    let cut = a[2..].to_vec();
    for _ in 1..12 {
        a.extend(cut.clone())
    }
    assert_eq!(parse(&a).unwrap().cuts.len(), 12);
    a.extend(cut);
    assert!(parse(&a).is_err());
}
