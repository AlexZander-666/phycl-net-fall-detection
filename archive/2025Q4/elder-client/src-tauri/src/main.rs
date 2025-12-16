#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use tauri::{AppHandle, Manager};

fn main() {
    tauri::Builder::default()
        .setup(|app| {
            let handle: AppHandle = app.handle();
            handle.emit_all(
                "session-ready",
                serde_json::json!({
                    "session_id": "demo",
                    "planner": "Care Routine"
                }),
            )?;
            Ok(())
        })
        .run(tauri::generate_context!())
        .expect("failed to run tauri application");
}
