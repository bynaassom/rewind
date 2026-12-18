#![cfg_attr(windows, windows_subsystem = "windows")]
#[cfg(windows)]
fn pick() -> Option<std::path::PathBuf> {
    use std::os::windows::ffi::OsStringExt;
    use windows_sys::Win32::UI::Controls::Dialogs::*;
    let mut buf = vec![0u16; 32768];
    let title: Vec<_> = "RWND | Vídeo a 50% ou fight.json multicâmera • 5 s\0"
        .encode_utf16()
        .collect();
    let filter: Vec<_> = "Vídeo ou tomada REWIND\0*.mp4;*.mov;*.mkv;*.m4v;fight.json\0\0"
        .encode_utf16()
        .collect();
    let mut dialog = OPENFILENAMEW {
        lStructSize: std::mem::size_of::<OPENFILENAMEW>() as u32,
        lpstrFile: buf.as_mut_ptr(),
        nMaxFile: buf.len() as u32,
        lpstrTitle: title.as_ptr(),
        lpstrFilter: filter.as_ptr(),
        Flags: OFN_FILEMUSTEXIST | OFN_NOCHANGEDIR,
        ..Default::default()
    };
    // All buffers remain alive until the modal call returns.
    if unsafe { GetOpenFileNameW(&mut dialog) } == 0 {
        return None;
    }
    Some(std::ffi::OsString::from_wide(&buf[..buf.iter().position(|x| *x == 0)?]).into())
}
fn main() {
    let input = std::env::args_os().nth(1).map(std::path::PathBuf::from);
    #[cfg(windows)]
    let input = input.or_else(pick);
    let Some(input) = input else { return };
    if input.as_os_str() == "--plan" {
        let args: Vec<_> = std::env::args_os().skip(2).collect();
        if args.len() != 3 {
            std::process::exit(2)
        }
        match rwnd::buffer::request(
            std::path::Path::new(&args[0]),
            args[1].to_string_lossy().parse().unwrap_or(0),
            args[2].to_string_lossy().parse().unwrap_or(0),
        ) {
            Ok(plan) => println!("{}", serde_json::to_string(&plan).unwrap()),
            Err(e) => {
                eprintln!("{e}");
                std::process::exit(1)
            }
        }
        return;
    }
    let result = if input.file_name().is_some_and(|n| n == "fight.json") {
        input
            .canonicalize()
            .map_err(|_| "Arquivo indisponível".to_string())
            .and_then(|path| rwnd::buffer::export(&path))
    } else {
        rwnd::replay(&input)
    };
    let msg = match &result {
        Ok(p) => format!("Replay salvo em {}", p.display()),
        Err(e) => e.clone(),
    };
    #[cfg(windows)]
    {
        use windows_sys::Win32::UI::WindowsAndMessaging::*;
        let text: Vec<_> = msg.encode_utf16().chain([0]).collect();
        unsafe {
            MessageBoxW(
                std::ptr::null_mut(),
                text.as_ptr(),
                windows_sys::w!("REWIND • experimental"),
                if result.is_ok() {
                    MB_ICONINFORMATION
                } else {
                    MB_ICONERROR
                },
            );
        }
    }
    #[cfg(not(windows))]
    println!("{msg}");
    if result.is_err() {
        std::process::exit(1)
    }
}
