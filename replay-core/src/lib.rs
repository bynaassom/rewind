pub mod motion;
pub mod buffer;
pub mod catalog;
use std::{
    fs,
    path::{Path, PathBuf},
    process::Command,
};

pub fn output(source: &Path) -> Result<PathBuf, String> {
    let mut stem = source.file_stem().ok_or("Nome inválido")?.to_owned();
    stem.push("-RWND.mp4");
    let out = source.with_file_name(stem);
    if out.exists() {
        return Err("O arquivo -RWND.mp4 já existe. Mova-o antes de repetir.".into());
    }
    Ok(out)
}

pub fn replay(source: &Path) -> Result<PathBuf, String> {
    let source = source.canonicalize().map_err(|_| "Arquivo indisponível")?;
    if !source.is_file() {
        return Err("Escolha um vídeo local".into());
    }
    let out = output(&source)?;
    let mut cmd = ffmpeg()?;
    let tmp = out.with_extension(format!("{}.part.mp4", std::process::id()));
    if tmp.exists() {
        return Err("Arquivo temporário ocupado".into());
    }
    let status=cmd.args(["-v","error","-nostdin","-n","-protocol_whitelist","file","-sseof","-5","-i"]).arg(&source)
 .args(["-map","0:v:0","-an","-t","10","-vf","scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,settb=AVTB,setpts=2*(PTS-STARTPTS),fps=60,tpad=stop_mode=clone:stop_duration=0.05","-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart"]).arg(&tmp).status().map_err(|_|"Falha ao iniciar FFmpeg")?;
    let result = if status.success() {
        fs::hard_link(&tmp, &out)
            .map(|_| out)
            .map_err(|_| "Não foi possível salvar. Use disco local APFS ou NTFS.".to_string())
    } else {
        Err("Falha na conversão. Confira o vídeo e o FFmpeg com libx264.".into())
    };
    let _ = fs::remove_file(tmp);
    result
}
#[test]
fn suffix() {
    assert_eq!(
        output(Path::new("round.1.mov")).unwrap(),
        Path::new("round.1-RWND.mp4")
    )
}

fn ffmpeg() -> Result<Command, String> {
    let ff = std::env::current_exe()
        .map_err(|_| "Aplicativo indisponível")?
        .with_file_name(if cfg!(windows) {
            "ffmpeg.exe"
        } else {
            "ffmpeg"
        });
    if cfg!(windows) && !ff.is_file() {
        return Err("Coloque ffmpeg.exe ao lado de RWND.exe".into());
    }
    #[allow(unused_mut)]
    let mut cmd = if ff.is_file() {
        Command::new(ff)
    } else {
        Command::new("ffmpeg")
    };
    #[cfg(windows)]
    {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x08000000);
    }
    Ok(cmd)
}
pub mod live;
pub mod montage;
