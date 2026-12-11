//! Management of the core engine process that the desktop may own.
//!
//! When the desktop client starts the core engine itself it does so with
//! [`std::process::Command`]:
//!
//! * the program is a Python interpreter named by configuration — never a
//!   shell;
//! * the arguments are assembled from a fixed template, one argument per
//!   call, so no string is ever handed to a command interpreter;
//! * the child environment is cleared and repopulated from an explicit
//!   allow-list, so nothing from the desktop's own environment leaks into the
//!   core engine by accident.
//!
//! The Tauri shell plugin is deliberately **not** a dependency of this crate:
//! the webview has no way to ask for a process to be run.

use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::Duration;

use serde::Serialize;

use crate::core_client::CoreClient;
use crate::error::DesktopError;
use crate::settings::CoreSpawnSettings;

/// Environment variables inherited from the desktop process.
///
/// These are the variables the Windows loader and the Python runtime need in
/// order to start at all. Nothing else is inherited.
const INHERITED_ENV: [&str; 12] = [
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "WINDIR",
    "TEMP",
    "TMP",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "HOMEDRIVE",
    "HOMEPATH",
    "PROCESSOR_ARCHITECTURE",
];

/// Environment variables that configure the core engine.
///
/// `ATLAS_SECRET_KEY` is forwarded to the child process and nowhere else; it
/// is never logged, never returned to the webview and never written to disk.
const CORE_ENV: [&str; 8] = [
    "ATLAS_ENV",
    "ATLAS_DATABASE_URL",
    "ATLAS_SECRET_KEY",
    "ATLAS_CONTENT_ROOT",
    "ATLAS_CONTENT_PACK_SOURCE",
    "ATLAS_CORS_ORIGINS",
    "ATLAS_LOG_LEVEL",
    "ATLAS_JWT_ALGORITHM",
];

/// The fixed argument template used to start the core engine.
///
/// The placeholders are the loopback host and the validated port; every other
/// argument is a literal.
const CORE_ARGS: [&str; 5] = ["-m", "uvicorn", "atlas.core.app:app", "--host", "--port"];

/// The loopback host the core engine is bound to.
const CORE_HOST: &str = "127.0.0.1";

/// How long to wait for a freshly spawned core engine to answer.
const READINESS_TIMEOUT: Duration = Duration::from_secs(30);

/// How long to wait between readiness probes.
const READINESS_POLL_INTERVAL: Duration = Duration::from_millis(250);

/// The state of the core engine as seen by the desktop client.
#[derive(Debug, Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct CoreEngineStatus {
    /// One of `ready`, `starting` or `stopped`.
    pub state: String,
    /// The base URL the desktop client talks to.
    pub base_url: String,
    /// Whether this desktop process owns the core engine process.
    pub managed: bool,
    /// A short human-readable explanation.
    pub detail: String,
}

impl CoreEngineStatus {
    /// Build a status value.
    pub fn new(state: &str, base_url: &str, managed: bool, detail: &str) -> Self {
        Self {
            state: state.to_string(),
            base_url: base_url.to_string(),
            managed,
            detail: detail.to_string(),
        }
    }
}

/// Owns the core engine process, when the desktop started it.
#[derive(Debug, Default)]
pub struct CoreEngineManager {
    /// The running child process, if this desktop started one.
    child: Mutex<Option<Child>>,
}

impl CoreEngineManager {
    /// Create an empty manager.
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Whether this desktop process owns a core engine process.
    #[must_use]
    pub fn is_managed(&self) -> bool {
        self.child
            .lock()
            .map(|guard| guard.is_some())
            .unwrap_or(false)
    }

    /// Start the core engine process.
    ///
    /// # Errors
    ///
    /// Returns [`DesktopError::Process`] when the process cannot be started.
    /// A core engine that is already managed is left alone.
    pub fn spawn(&self, settings: &CoreSpawnSettings) -> Result<(), DesktopError> {
        let mut guard = self
            .child
            .lock()
            .map_err(|_| DesktopError::Process("the process lock was poisoned".to_string()))?;

        if guard.is_some() {
            return Ok(());
        }

        let mut command = Command::new(&settings.program);
        command.current_dir(&settings.working_dir);
        command.arg(CORE_ARGS[0]);
        command.arg(CORE_ARGS[1]);
        command.arg(CORE_ARGS[2]);
        command.arg(CORE_ARGS[3]);
        command.arg(CORE_HOST);
        command.arg(CORE_ARGS[4]);
        command.arg(settings.port.to_string());
        command.stdin(Stdio::null());
        command.stdout(Stdio::null());
        command.stderr(Stdio::null());

        command.env_clear();
        for name in INHERITED_ENV {
            if let Ok(value) = std::env::var(name) {
                command.env(name, value);
            }
        }
        for name in CORE_ENV {
            if let Ok(value) = std::env::var(name) {
                command.env(name, value);
            }
        }
        command.env("PYTHONPATH", &settings.working_dir);
        command.env("PYTHONIOENCODING", "utf-8");
        command.env("PYTHONUNBUFFERED", "1");

        let child = command.spawn().map_err(|error| {
            DesktopError::Process(format!("the core engine could not be started: {error}"))
        })?;

        *guard = Some(child);
        Ok(())
    }

    /// Stop the managed core engine process.
    ///
    /// # Errors
    ///
    /// Returns [`DesktopError::Process`] when the process cannot be stopped.
    pub fn stop(&self) -> Result<bool, DesktopError> {
        let mut guard = self
            .child
            .lock()
            .map_err(|_| DesktopError::Process("the process lock was poisoned".to_string()))?;

        let Some(mut child) = guard.take() else {
            return Ok(false);
        };

        child.kill().map_err(|error| {
            DesktopError::Process(format!("the core engine could not be stopped: {error}"))
        })?;
        let _ = child.wait();
        Ok(true)
    }
}

/// Make sure the core engine is reachable, starting it when configured to.
///
/// The order is deliberate:
///
/// 1. if this desktop already owns a core engine process, probe it;
/// 2. otherwise probe the configured address, which may be a core engine the
///    user started separately;
/// 3. only then spawn one, if a Python interpreter was configured.
///
/// # Errors
///
/// Returns an error when the core engine cannot be reached and cannot be
/// started.
pub async fn ensure_running(
    manager: &CoreEngineManager,
    client: &CoreClient,
    spawn: Option<&CoreSpawnSettings>,
) -> Result<CoreEngineStatus, DesktopError> {
    let base_url = client.base_url().to_string();

    if manager.is_managed() && client.health().await.is_ok() {
        return Ok(CoreEngineStatus::new(
            "ready",
            &base_url,
            true,
            "the core engine is running and managed by this desktop client",
        ));
    }

    if client.health().await.is_ok() {
        return Ok(CoreEngineStatus::new(
            "ready",
            &base_url,
            manager.is_managed(),
            "the core engine is running",
        ));
    }

    let Some(settings) = spawn else {
        return Err(DesktopError::Transport(
            "the core engine is not running and no interpreter was configured".to_string(),
        ));
    };

    manager.spawn(settings)?;

    let deadline = tokio::time::Instant::now() + READINESS_TIMEOUT;
    loop {
        if client.health().await.is_ok() {
            return Ok(CoreEngineStatus::new(
                "ready",
                &base_url,
                true,
                "the core engine was started by this desktop client",
            ));
        }
        if tokio::time::Instant::now() >= deadline {
            let _ = manager.stop();
            return Err(DesktopError::Transport(
                "the core engine did not become ready within 30 seconds".to_string(),
            ));
        }
        tokio::time::sleep(READINESS_POLL_INTERVAL).await;
    }
}

#[cfg(test)]
mod tests {
    use super::{CORE_ARGS, CORE_ENV, INHERITED_ENV};

    #[test]
    fn the_argument_template_starts_uvicorn_without_a_shell() {
        assert_eq!(CORE_ARGS[0], "-m");
        assert_eq!(CORE_ARGS[1], "uvicorn");
        assert_eq!(CORE_ARGS[2], "atlas.core.app:app");
    }

    #[test]
    fn the_environment_allow_lists_are_disjoint_and_bounded() {
        for name in CORE_ENV {
            assert!(!INHERITED_ENV.contains(&name), "{name} is listed twice");
        }
        assert_eq!(INHERITED_ENV.len() + CORE_ENV.len(), 20);
    }
}
