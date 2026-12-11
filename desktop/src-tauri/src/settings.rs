//! Desktop configuration read from the process environment.
//!
//! The desktop client is deliberately configured through environment
//! variables rather than a configuration file: the values that matter are
//! deployment-specific, and a file would be one more artefact that could
//! accidentally be committed.
//!
//! Nothing in this module reads or writes a secret. The API key is resolved
//! separately in [`crate::credentials`].

use std::env;
use std::path::PathBuf;

use url::Url;

use crate::error::DesktopError;

/// The default loopback address of the core engine.
pub const DEFAULT_CORE_URL: &str = "http://127.0.0.1:8765";

/// The default TCP port used when the desktop spawns the core engine.
pub const DEFAULT_CORE_PORT: u16 = 8765;

/// Environment variable overriding the core engine base URL.
pub const ENV_CORE_URL: &str = "ATLAS_CORE_URL";

/// Environment variable naming the Python interpreter used to spawn the core.
pub const ENV_CORE_PYTHON: &str = "ATLAS_CORE_PYTHON";

/// Environment variable naming the working directory of the spawned core.
pub const ENV_CORE_ROOT: &str = "ATLAS_CORE_ROOT";

/// Environment variable overriding the port of the spawned core engine.
pub const ENV_CORE_PORT: &str = "ATLAS_CORE_PORT";

/// The lowest TCP port the desktop is willing to spawn a core engine on.
const MIN_SPAWN_PORT: u16 = 1024;

/// The highest TCP port the desktop is willing to spawn a core engine on.
const MAX_SPAWN_PORT: u16 = 65535;

/// How the desktop should reach the core engine.
#[derive(Debug, Clone)]
pub struct DesktopSettings {
    /// The base URL of the core engine. Always a loopback HTTP address.
    pub core_url: Url,
    /// How to spawn the core engine, when the desktop owns the process.
    pub spawn: Option<CoreSpawnSettings>,
}

/// The fixed configuration used when the desktop spawns the core engine.
#[derive(Debug, Clone)]
pub struct CoreSpawnSettings {
    /// The Python interpreter to run.
    pub program: PathBuf,
    /// The directory the core engine runs in; it must contain the `atlas`
    /// package so that `atlas.core.app` is importable.
    pub working_dir: PathBuf,
    /// The loopback port the core engine listens on.
    pub port: u16,
}

impl DesktopSettings {
    /// Read the configuration from the environment.
    ///
    /// # Errors
    ///
    /// Returns [`DesktopError::Configuration`] when an environment variable is
    /// malformed and [`DesktopError::NonLoopbackUrl`] when the configured core
    /// address is not a loopback address.
    pub fn from_env() -> Result<Self, DesktopError> {
        let port = read_port()?;
        let raw_url = match env::var(ENV_CORE_URL) {
            Ok(value) if !value.trim().is_empty() => value.trim().to_string(),
            _ if port == DEFAULT_CORE_PORT => DEFAULT_CORE_URL.to_string(),
            _ => format!("http://127.0.0.1:{port}"),
        };

        let mut core_url = Url::parse(&raw_url).map_err(|error| {
            DesktopError::Configuration(format!("{ENV_CORE_URL} is not a valid URL: {error}"))
        })?;
        ensure_loopback(&core_url)?;

        // `Url::join` resolves relative to the last path segment, so the base
        // must end in a separator for the route allow-list to compose
        // correctly.
        if !core_url.path().ends_with('/') {
            let path = format!("{}/", core_url.path());
            core_url.set_path(&path);
        }

        let spawn = match env::var(ENV_CORE_PYTHON) {
            Ok(program) if !program.trim().is_empty() => {
                let working_dir = match env::var(ENV_CORE_ROOT) {
                    Ok(root) if !root.trim().is_empty() => PathBuf::from(root.trim()),
                    _ => env::current_dir().map_err(|error| {
                        DesktopError::Configuration(format!(
                            "the working directory of the desktop client could not be determined: {error}"
                        ))
                    })?,
                };
                Some(CoreSpawnSettings {
                    program: PathBuf::from(program.trim()),
                    working_dir,
                    port: port_of(&core_url).unwrap_or(port),
                })
            }
            _ => None,
        };

        Ok(Self { core_url, spawn })
    }
}

/// Ensure the URL points at a loopback address served over plain HTTP.
///
/// The desktop client never talks to a remote host: the core engine holds the
/// content packs and the API key, and neither may leave the machine.
///
/// # Errors
///
/// Returns [`DesktopError::NonLoopbackUrl`] for any other host or scheme.
pub fn ensure_loopback(url: &Url) -> Result<(), DesktopError> {
    if url.scheme() != "http" {
        return Err(DesktopError::NonLoopbackUrl);
    }
    if !url.username().is_empty() || url.password().is_some() {
        return Err(DesktopError::NonLoopbackUrl);
    }
    if url.query().is_some() || url.fragment().is_some() {
        return Err(DesktopError::NonLoopbackUrl);
    }
    match url.host_str() {
        Some("127.0.0.1") | Some("::1") | Some("[::1]") | Some("localhost") => Ok(()),
        _ => Err(DesktopError::NonLoopbackUrl),
    }
}

/// The port of a URL, when it carries an explicit one.
fn port_of(url: &Url) -> Option<u16> {
    url.port_or_known_default()
}

/// Read and validate the configured port.
fn read_port() -> Result<u16, DesktopError> {
    match env::var(ENV_CORE_PORT) {
        Ok(raw) if !raw.trim().is_empty() => {
            let port = raw.trim().parse::<u16>().map_err(|_| {
                DesktopError::Configuration(format!("{ENV_CORE_PORT} is not a valid port"))
            })?;
            if !(MIN_SPAWN_PORT..=MAX_SPAWN_PORT).contains(&port) {
                return Err(DesktopError::Configuration(format!(
                    "{ENV_CORE_PORT} must be between {MIN_SPAWN_PORT} and {MAX_SPAWN_PORT}"
                )));
            }
            Ok(port)
        }
        _ => Ok(DEFAULT_CORE_PORT),
    }
}

#[cfg(test)]
mod tests {
    use super::{ensure_loopback, DesktopError};
    use url::Url;

    #[test]
    fn accepts_loopback_addresses() {
        for raw in [
            "http://127.0.0.1:8765",
            "http://localhost:8765",
            "http://[::1]:8765",
        ] {
            let url = Url::parse(raw).expect("valid URL");
            assert!(ensure_loopback(&url).is_ok(), "{raw} should be accepted");
        }
    }

    #[test]
    fn rejects_non_loopback_addresses() {
        for raw in [
            "http://example.com",
            "http://10.0.0.5:8765",
            "https://127.0.0.1:8765",
            "http://user:pass@127.0.0.1:8765",
            "http://127.0.0.1:8765?x=1",
        ] {
            let url = Url::parse(raw).expect("valid URL");
            assert!(
                matches!(ensure_loopback(&url), Err(DesktopError::NonLoopbackUrl)),
                "{raw} should be rejected"
            );
        }
    }
}
