//! Resolution of the core engine API key.
//!
//! The API key never leaves the Rust side of the desktop client: it is read
//! from the operating system's credential store (or, for development, from an
//! environment variable), attached to the outgoing HTTP request, and then
//! forgotten. It is never returned to the webview, never serialised into a
//! command response and never written to a log.
//!
//! Sources are tried in this order:
//!
//! 1. the `ATLAS_DESKTOP_API_KEY` environment variable, which is the
//!    development-friendly path and the only one a CI job can use;
//! 2. the OS-native credential store, which is what a packaged desktop
//!    application uses.

use std::fmt;

use crate::error::DesktopError;

/// The service name used for the OS credential store entry.
pub const KEYRING_SERVICE: &str = "org.atlas.desktop";

/// The account name used for the OS credential store entry.
pub const KEYRING_ACCOUNT: &str = "atlas-core-api-key";

/// Environment variable holding the core engine API key.
pub const ENV_API_KEY: &str = "ATLAS_DESKTOP_API_KEY";

/// A string that refuses to print itself.
///
/// The `Debug` and `Display` implementations are deliberately opaque so that
/// an accidental `{:?}` in a log statement cannot leak the key.
#[derive(Clone, PartialEq, Eq)]
pub struct SecretString(String);

impl SecretString {
    /// Wrap a secret value.
    #[must_use]
    pub fn new(value: String) -> Self {
        Self(value)
    }

    /// Borrow the secret for use in a request header.
    #[must_use]
    pub fn expose(&self) -> &str {
        &self.0
    }

    /// Whether the secret is empty.
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.0.trim().is_empty()
    }
}

impl fmt::Debug for SecretString {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("SecretString(<redacted>)")
    }
}

impl fmt::Display for SecretString {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str("<redacted>")
    }
}

/// Resolve the core engine API key.
///
/// # Errors
///
/// Returns [`DesktopError::CredentialStore`] when the OS credential store
/// exists but cannot be read for a reason other than "no entry stored".
/// A missing key is not an error here: the health endpoint works without
/// one, and the authenticated endpoints report the missing credential
/// themselves.
pub fn resolve_api_key() -> Result<Option<SecretString>, DesktopError> {
    if let Ok(raw) = std::env::var(ENV_API_KEY) {
        let trimmed = raw.trim();
        if !trimmed.is_empty() {
            return Ok(Some(SecretString::new(trimmed.to_string())));
        }
    }

    let entry = keyring::Entry::new(KEYRING_SERVICE, KEYRING_ACCOUNT)
        .map_err(|error| DesktopError::CredentialStore(error.to_string()))?;

    match entry.get_password() {
        Ok(secret) if !secret.trim().is_empty() => Ok(Some(SecretString::new(secret))),
        Ok(_) => Ok(None),
        Err(keyring::Error::NoEntry) => Ok(None),
        Err(error) => Err(DesktopError::CredentialStore(error.to_string())),
    }
}

#[cfg(test)]
mod tests {
    use super::{resolve_api_key, SecretString};

    #[test]
    fn the_debug_output_never_contains_the_secret() {
        let secret = SecretString::new("atlas_deadbeef_super-secret".to_string());
        let rendered = format!("{secret:?} {secret}");
        assert!(!rendered.contains("super-secret"));
        assert!(rendered.contains("redacted"));
    }

    #[test]
    fn the_secret_is_still_readable_when_asked_explicitly() {
        let secret = SecretString::new("atlas_deadbeef_super-secret".to_string());
        assert_eq!(secret.expose(), "atlas_deadbeef_super-secret");
    }

    #[test]
    fn the_environment_variable_takes_precedence_over_the_credential_store() {
        // The environment variable is read first, so the result must not
        // depend on whether an OS credential store is available.
        std::env::set_var(super::ENV_API_KEY, "atlas_env_key");
        let resolved = resolve_api_key().expect("the environment key is readable");
        std::env::remove_var(super::ENV_API_KEY);

        let resolved = resolved.expect("a key was resolved");
        assert_eq!(resolved.expose(), "atlas_env_key");
    }
}
