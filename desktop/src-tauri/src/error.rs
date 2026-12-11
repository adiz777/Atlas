//! The single error type used across the desktop crate.
//!
//! Every failure that can reach the webview is funnelled through
//! [`DesktopError`], which serialises to the same `{ code, message }` shape
//! the ATLAS core engine uses for its own error envelope. Keeping one shape
//! means the React layer has exactly one error branch to render.
//!
//! Two rules hold for every variant:
//!
//! * the message never contains a credential, a token or a secret key, and
//! * the message never contains a raw response body that might echo one back.

use serde::ser::{Serialize, SerializeStruct, Serializer};

/// Every way a desktop operation can fail.
#[derive(Debug, thiserror::Error)]
pub enum DesktopError {
    /// The desktop configuration is missing or contradictory.
    #[error("desktop configuration is invalid: {0}")]
    Configuration(String),

    /// The configured core engine address is not a loopback address.
    #[error("the core engine address must be a loopback HTTP address")]
    NonLoopbackUrl,

    /// No API key is available for the authenticated core endpoints.
    #[error("no core engine credential is available")]
    MissingCredential,

    /// The OS credential store could not be read.
    #[error("the operating system credential store is unavailable: {0}")]
    CredentialStore(String),

    /// The core engine could not be reached at all.
    #[error("the core engine could not be reached: {0}")]
    Transport(String),

    /// The core engine answered, but with an error status.
    #[error("the core engine returned {status}: {message}")]
    Core {
        /// The HTTP status code returned by the core engine.
        status: u16,
        /// The machine-readable error code from the ATLAS error envelope.
        code: String,
        /// The human-readable message from the ATLAS error envelope.
        message: String,
    },

    /// The core engine answered with a body that could not be parsed.
    #[error("the core engine returned an unreadable response: {0}")]
    Decode(String),

    /// A route outside the allow-list was requested.
    #[error("the route is not permitted: {0}")]
    RouteNotAllowed(String),

    /// A value supplied by the webview is not valid for the operation.
    ///
    /// The message never repeats the offending value: it says what was wrong
    /// with it, not what it was.
    #[error("the requested value is not valid: {0}")]
    InvalidArgument(String),

    /// The managed core engine process could not be started or stopped.
    #[error("the core engine process could not be managed: {0}")]
    Process(String),
}

impl DesktopError {
    /// The stable machine-readable code for this error.
    ///
    /// The webview switches on this value; the message is for humans only.
    #[must_use]
    pub fn code(&self) -> &str {
        match self {
            Self::Configuration(_) => "DESKTOP_CONFIG_INVALID",
            Self::NonLoopbackUrl => "DESKTOP_NON_LOOPBACK_URL",
            Self::MissingCredential => "DESKTOP_MISSING_CREDENTIAL",
            Self::CredentialStore(_) => "DESKTOP_CREDENTIAL_STORE_UNAVAILABLE",
            Self::Transport(_) => "DESKTOP_CORE_UNREACHABLE",
            Self::Core { code, .. } => code,
            Self::Decode(_) => "DESKTOP_BAD_RESPONSE",
            Self::RouteNotAllowed(_) => "DESKTOP_ROUTE_NOT_ALLOWED",
            Self::InvalidArgument(_) => "DESKTOP_INVALID_ARGUMENT",
            Self::Process(_) => "DESKTOP_PROCESS_ERROR",
        }
    }

    /// The human-readable message for this error.
    #[must_use]
    pub fn message(&self) -> String {
        self.to_string()
    }
}

impl Serialize for DesktopError {
    fn serialize<S>(&self, serializer: S) -> Result<S::Ok, S::Error>
    where
        S: Serializer,
    {
        let mut state = serializer.serialize_struct("DesktopError", 2)?;
        state.serialize_field("code", self.code())?;
        state.serialize_field("message", &self.message())?;
        state.end()
    }
}

#[cfg(test)]
mod tests {
    use super::DesktopError;

    #[test]
    fn serialises_to_the_atlas_error_shape() {
        let error = DesktopError::RouteNotAllowed("/api/v1/admin".to_string());
        let json = serde_json::to_value(&error).expect("serialisable");
        assert_eq!(json["code"], "DESKTOP_ROUTE_NOT_ALLOWED");
        assert!(json["message"].as_str().unwrap().contains("/api/v1/admin"));
    }

    #[test]
    fn core_errors_keep_the_engine_error_code() {
        let error = DesktopError::Core {
            status: 401,
            code: "ERR_NOT_AUTHENTICATED".to_string(),
            message: "Not authenticated".to_string(),
        };
        assert_eq!(error.code(), "ERR_NOT_AUTHENTICATED");
    }

    #[test]
    fn an_invalid_argument_reports_a_stable_code_without_the_value() {
        let error = DesktopError::InvalidArgument("the cuisine name is not valid".to_string());
        assert_eq!(error.code(), "DESKTOP_INVALID_ARGUMENT");
        assert!(!error.message().contains("atlas.italian"));
    }
}
