#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]
use std::io::{BufRead, BufReader};
use std::process::{Command, Stdio};
use std::sync::Mutex;

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let filename = if cfg!(windows) { "nexus-server.exe" } else { "nexus-server" };
            let binary = std::env::current_exe()?.with_file_name(filename);
            let mut command = Command::new(binary);
            #[cfg(windows)]
            {
                use std::os::windows::process::CommandExt;
                command.creation_flags(0x08000000);
            }
            let mut server = command.arg("--desktop").stdin(Stdio::piped())
                .stdout(Stdio::piped()).stderr(Stdio::null()).spawn()?;
            let mut line = String::new();
            BufReader::new(server.stdout.take().unwrap()).read_line(&mut line)?;
            let url:tauri::Url = line.trim().parse()?;
            if url.scheme() != "http" || url.host_str() != Some("127.0.0.1") {
                return Err("Server startup failed".into());
            }
            let origin = url.origin();
            let window = tauri::WebviewWindowBuilder::new(app, "main", tauri::WebviewUrl::External(url))
                .title("Nexus Agent").inner_size(1320., 860.).min_inner_size(760., 540.)
                .on_navigation(move |target| target.origin()==origin)
                .build()?;
            let child=Mutex::new(server);
            window.on_window_event(move |event| {
                if matches!(event,tauri::WindowEvent::Destroyed) {
                    if let Ok(mut proc)=child.lock() {
                        drop(proc.stdin.take());
                        let _ = proc.wait();
                    }
                }
            });
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("Could not start the desktop workspace");
}
