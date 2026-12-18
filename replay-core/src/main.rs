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
    let interactive = input.is_none();
    #[cfg(windows)]
    let input = if input.is_none() {
        use windows_sys::Win32::UI::WindowsAndMessaging::*;
        match unsafe {
            MessageBoxW(std::ptr::null_mut(),windows_sys::w!("Sim: abrir vídeo ou tomada.\nNão: captura de bancada (até 60 s, sem áudio).\nCancelar: sair."),windows_sys::w!("RWND 0.6.2 RC1"),MB_YESNOCANCEL)
        } {
            IDYES => pick(),
            IDNO => {
                if let Err(e) = bench() {
                    let text: Vec<_> = e.encode_utf16().chain([0]).collect();
                    unsafe {
                        MessageBoxW(
                            std::ptr::null_mut(),
                            text.as_ptr(),
                            windows_sys::w!("REWIND"),
                            MB_ICONERROR,
                        );
                    }
                }
                return;
            }
            _ => return,
        }
    } else {
        input
    };
    let Some(input) = input else { return };
    if matches!(
        input.to_str(),
        Some("--resolve" | "--resolve-source" | "--sync-window" | "--sync-cut" | "--source-cut")
    ) {
        let args: Vec<_> = std::env::args_os().skip(2).collect();
        let [path, value, extra @ ..] = args.as_slice() else {
            std::process::exit(2)
        };
        let path = std::path::Path::new(path);
        let Some(value) = value.to_str() else {
            std::process::exit(2)
        };
        let frame = |arg: &std::ffi::OsStr| {
            arg.to_str()
                .and_then(|s| s.parse::<u32>().ok())
                .unwrap_or_else(|| std::process::exit(2))
        };
        let absolute = |arg: &std::ffi::OsStr| {
            arg.to_str()
                .and_then(|s| s.parse::<u64>().ok())
                .unwrap_or_else(|| std::process::exit(2))
        };
        let result = match (input.to_str(), extra) {
            (Some("--resolve-source"), []) => {
                rwnd::catalog::resolve_source(path, absolute(value.as_ref()))
            }
            (Some("--resolve"), []) => rwnd::catalog::resolve(path, frame(value.as_ref())),
            (Some("--sync-window"), []) => rwnd::catalog::sync_window(path, value),
            (Some("--source-cut"), [first, limit]) => {
                rwnd::catalog::source_cut(path, value, absolute(first), absolute(limit))
            }
            (Some("--sync-cut"), [first, limit]) => {
                rwnd::catalog::sync_cut(path, value, frame(first), frame(limit))
            }
            _ => std::process::exit(2),
        };
        match result {
            Ok(result) => println!("{result}"),
            Err(e) => {
                eprintln!("{e}");
                std::process::exit(1)
            }
        }
        return;
    }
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
    let hd = input.as_os_str() == "--gpu-hd";
    let mark=input.as_os_str()=="--gpu-at";
    let end_ms=if mark {
        Some(std::env::args_os().nth(3).and_then(|v|v.to_str()?.parse::<u64>().ok()).unwrap_or_else(||std::process::exit(2)))
    } else {None};
    let gpu = hd || mark || input.as_os_str() == "--gpu";
    let input = if gpu {
        std::env::args_os()
            .nth(2)
            .map(std::path::PathBuf::from)
            .unwrap_or_else(|| std::process::exit(2))
    } else {
        input
    };
    #[cfg(windows)]
    let gpu = if interactive && !input.file_name().is_some_and(|n| n == "fight.json") {
        use windows_sys::Win32::UI::WindowsAndMessaging::*;
        match unsafe {
            MessageBoxW(std::ptr::null_mut(),windows_sys::w!("Sim: interpolar na GPU (experimental, fontes de 30 fps). Gera imagens sintéticas.\nNão: exportar sem interpolar (recomendado para análise)."),windows_sys::w!("REWIND • 50%"),MB_YESNOCANCEL | MB_DEFBUTTON2)
        } {
            IDYES => true,
            IDNO => false,
            _ => return,
        }
    } else {
        gpu
    };
    let mut mode = String::new();
    let batch = input.as_os_str()=="--montagem-cli";
    let result = if batch || input.as_os_str()=="--montagem" {
        mode = " · montagem sem áudio".into();
        rwnd::montage::export(&std::env::args_os().skip(2).collect::<Vec<_>>())
    } else if gpu {
        rwnd::motion::export_profile(&input,hd,end_ms).map(|(path, adapter)| {
            mode = format!(" · GPU {adapter}");
            path
        })
    } else if input.file_name().is_some_and(|n| n == "fight.json") {
        input
            .canonicalize()
            .map_err(|_| "Arquivo indisponível".to_string())
            .and_then(|path| rwnd::buffer::export(&path))
    } else {
        rwnd::replay(&input)
    };
    let msg = match &result {
        Ok(p) => format!("Replay salvo em {}{mode}", p.display()),
        Err(e) => e.clone(),
    };
    if batch {
        println!("{msg}");
        std::process::exit(if result.is_ok(){0}else{1});
    }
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

#[cfg(windows)]
fn bench() -> Result<(), String> {
    use windows_sys::Win32::UI::WindowsAndMessaging::*;
    fn ask(msg: &str) -> i32 {
        let text: Vec<_> = msg.encode_utf16().chain([0]).collect();
        unsafe {
            MessageBoxW(
                std::ptr::null_mut(),
                text.as_ptr(),
                windows_sys::w!("REWIND • captura de bancada"),
                MB_YESNOCANCEL | MB_DEFBUTTON3,
            )
        }
    }
    let device = match ask("Sim: escolher uma câmera.\nNão: usar simulação.\nCancelar: sair.") {
        IDYES => {
            let mut selected = None;
            for name in rwnd::live::devices()? {
                match ask(&format!("Gravar {name} por até 60 s, sem áudio?\nSim: iniciar. Não: próxima câmera. Cancelar: sair.")){
 IDYES=>{selected=Some(name);break}, IDNO=>continue,_=>return Ok(())
 }
            }
            if selected.is_none() {
                return Ok(());
            }
            selected
        }
        IDNO => None,
        _ => return Ok(()),
    };
    let base = std::env::current_exe()
        .map_err(|_| "Caminho inválido")?
        .parent()
        .ok_or("Pasta inválida")?
        .to_owned();
    let mut s = rwnd::live::Session::start(&base, device.as_deref())?;
    s.wait_ready()?;
    let mut note = String::new();
    loop {
        let seconds = s.seconds()?;
        let state = s.status_message();
        let msg=format!("{state} • último controle: {seconds} s completos.\nLimite de 60 s. A janela não atualiza sozinha.\n{}\n{note}\nSim: salvar últimos 5 s. Não: atualizar. Cancelar: parar e sair.",s.folder.display());
        match ask(&msg) {
            IDYES => {
                note = match s.mark() {
                    Ok(p) => format!("Salvo: {}", p.display()),
                    Err(e) => e,
                }
            }
            IDNO => continue,
            _ => return Ok(()),
        }
    }
}
