#![cfg_attr(windows, windows_subsystem = "windows")]
#[cfg(windows)]
fn pick() -> Option<std::path::PathBuf> {
    use std::os::windows::ffi::OsStringExt;
    use windows_sys::Win32::UI::Controls::Dialogs::*;
    let mut buf = vec![0u16; 32768];
    let title: Vec<_> = "RWND | Últimos 5 s a 50% • salvar ao lado do vídeo\0"
        .encode_utf16()
        .collect();
    let filter: Vec<_> = "Vídeo\0*.mp4;*.mov;*.mkv;*.m4v\0\0"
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
    let result = rwnd::replay(&input);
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
