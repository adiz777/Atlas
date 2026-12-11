//! The ATLAS desktop client.
//!
//! The crate is a library so that integration tests can link against it
//! without pulling in the Windows subsystem entry point; [`run`] is called
//! from `main.rs`.
//!
//! The desktop client is a thin, secure shell around the ATLAS core engine:
//! it owns the credential, it talks to the engine over the versioned
//! loopback API, and it never lets the web view decide where a request goes.

mod commands;
mod core_client;
mod core_process;
mod credentials;
mod error;
mod settings;

use tauri::Manager;

pub use commands::AppState;
pub use core_client::{ContentPack, ContentPackPage, CoreClient, PackQuery};
pub use core_process::CoreEngineManager;
pub use error::DesktopError;
pub use settings::DesktopSettings;

/// Start the desktop application.
///
/// A configuration error is reported on the standard error stream and ends
/// the process with a non-zero exit code: the desktop client refuses to run
/// against a core engine address that is not a loopback address, rather than
/// degrading quietly.
pub fn run() {
    let settings = match DesktopSettings::from_env() {
        Ok(settings) => settings,
        Err(error) => {
            eprintln!("ATLAS desktop: {error}");
            std::process::exit(2);
        }
    };

    let api_key = match credentials::resolve_api_key() {
        Ok(key) => key,
        Err(error) => {
            eprintln!("ATLAS desktop: {error}");
            std::process::exit(2);
        }
    };

    let client = match CoreClient::new(
        settings.core_url.clone(),
        api_key.map(|k| k.expose().to_string()),
    ) {
        Ok(client) => client,
        Err(error) => {
            eprintln!("ATLAS desktop: {error}");
            std::process::exit(2);
        }
    };

    let engine = CoreEngineManager::new();
    let spawn = settings.spawn.clone();

    tauri::Builder::default()
        .setup(move |app| {
            app.manage(AppState {
                client,
                engine,
                spawn,
            });
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            commands::core_engine_start,
            commands::core_engine_stop,
            commands::core_health,
            commands::pack_status,
            commands::pack_cuisines,
            commands::startup_verification,
            commands::core_base_url,
            commands::pack_catalogue,
            commands::pack_detail,
            commands::pack_confirm,
            commands::pack_defer,
            commands::pack_install,
            commands::pack_remove,
            commands::pack_set_cuisine,
        ])
        .run(tauri::generate_context!())
        .expect("the ATLAS desktop application could not be started");
}
