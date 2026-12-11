//! The HTTP client for the ATLAS core engine.
//!
//! The client is deliberately narrow:
//!
//! * the base URL must be a loopback address (checked by
//!   [`crate::settings::ensure_loopback`]);
//! * every request path must be on the route allow-list below, so no part of
//!   the webview can steer the client at an arbitrary endpoint;
//! * the API key is attached by the client itself and never leaves Rust;
//! * failures are converted into the ATLAS error envelope shape so the
//!   webview has a single error branch.

use std::time::Duration;

use reqwest::{Method, StatusCode};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use url::Url;

use crate::credentials::SecretString;
use crate::error::DesktopError;

/// The health endpoint.
pub const ROUTE_HEALTH: &str = "/api/v1/health";

/// The read-only "what is installed / what is out of date" endpoint.
pub const ROUTE_PACK_STATUS: &str = "/api/v1/content-packs/status";

/// The cuisine preference endpoint.
pub const ROUTE_PACK_CUISINES: &str = "/api/v1/content-packs/cuisines";

/// The start-up integrity sweep endpoint.
pub const ROUTE_STARTUP_VERIFICATION: &str = "/api/v1/content-packs/startup-verification";

/// The complete set of routes the desktop client is allowed to request.
///
/// Anything outside this list is rejected before a connection is made, so a
/// bug (or a compromised webview) cannot reach an administrative endpoint.
pub const ALLOWED_ROUTES: [&str; 4] = [
    ROUTE_HEALTH,
    ROUTE_PACK_STATUS,
    ROUTE_PACK_CUISINES,
    ROUTE_STARTUP_VERIFICATION,
];

/// The health payload returned by the core engine.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CoreHealth {
    /// The service status, normally `ok`.
    pub status: String,
    /// The service name, normally `atlas-core`.
    pub service: String,
    /// The database status, normally `connected`.
    pub database: String,
}

/// A read-only summary of an installed content pack.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct InstalledPack {
    /// The stable pack identifier.
    pub pack_id: String,
    /// The human-readable pack name.
    pub name: String,
    /// The version currently installed.
    pub installed_version: String,
    /// The version currently on offer.
    pub offered_version: String,
    /// The lifecycle state of the pack.
    pub state: String,
    /// Whether the pack is enabled.
    pub enabled: bool,
    /// Where the pack is installed, when it is.
    pub install_path: Option<String>,
    /// When the pack was last installed.
    pub installed_at: Option<String>,
    /// The installed size in bytes.
    pub size_actual: Option<i64>,
}

/// A pack whose offered version is newer than the installed one.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct UpdateCandidate {
    /// The stable pack identifier.
    pub pack_id: String,
    /// The human-readable pack name.
    pub name: String,
    /// The version currently installed.
    pub current_version: String,
    /// The version on offer.
    pub target_version: String,
    /// The estimated download size in bytes.
    pub size_estimate: i64,
    /// The cuisines the pack covers.
    pub cuisines: Vec<String>,
    /// The packs this pack depends on.
    pub dependencies: Vec<String>,
    /// The SPDX licence identifier.
    pub license: String,
}

/// The read-only pack status surface.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ContentPackStatus {
    /// The number of packs known to the engine.
    pub total: i64,
    /// The number of installed packs.
    pub installed: i64,
    /// The number of packs with a newer version on offer.
    pub out_of_date: i64,
    /// The installed packs.
    pub installed_packs: Vec<InstalledPack>,
    /// The packs with a newer version on offer.
    pub update_candidates: Vec<UpdateCandidate>,
}

/// The enable state of one cuisine.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Cuisine {
    /// The normalised cuisine name.
    pub cuisine: String,
    /// Whether the cuisine is enabled.
    pub enabled: bool,
    /// The number of packs covering the cuisine.
    pub pack_count: i64,
}

/// Every known cuisine with its enable state.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CuisineList {
    /// The number of known cuisines.
    pub total: i64,
    /// The cuisines.
    pub cuisines: Vec<Cuisine>,
}

/// The result of re-verifying one installed pack.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VerificationResult {
    /// The stable pack identifier.
    pub pack_id: String,
    /// Either `verified` or `failed`.
    pub status: String,
    /// When the check ran.
    pub checked_at: String,
    /// The observed digest.
    pub actual_hash: Option<String>,
    /// The expected digest.
    pub expected_hash: Option<String>,
    /// Why the check failed.
    pub error: Option<String>,
}

/// The outcome of the start-up integrity sweep.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StartupVerification {
    /// When the sweep ran.
    pub checked_at: String,
    /// The number of packs that passed.
    pub verified: i64,
    /// The number of packs that failed.
    pub failed: i64,
    /// One entry per installed pack.
    pub results: Vec<VerificationResult>,
}

/// The ATLAS error envelope returned by the core engine.
#[derive(Debug, Deserialize)]
struct ErrorEnvelope {
    /// The error body.
    error: ErrorBody,
}

/// The body of the ATLAS error envelope.
#[derive(Debug, Deserialize)]
struct ErrorBody {
    /// The machine-readable error code.
    code: String,
    /// The human-readable message.
    message: String,
}

/// A client for the local ATLAS core engine.
#[derive(Clone)]
pub struct CoreClient {
    /// The underlying HTTP client.
    http: reqwest::Client,
    /// The validated loopback base URL.
    base: Url,
    /// The API key, when one is available.
    api_key: Option<SecretString>,
}

impl CoreClient {
    /// Build a client for the given base URL.
    ///
    /// # Errors
    ///
    /// Returns [`DesktopError::NonLoopbackUrl`] when the base URL is not a
    /// loopback HTTP address and [`DesktopError::Transport`] when the HTTP
    /// client itself cannot be constructed.
    pub fn new(base: Url, api_key: Option<String>) -> Result<Self, DesktopError> {
        crate::settings::ensure_loopback(&base)?;

        let http = reqwest::Client::builder()
            .connect_timeout(Duration::from_secs(5))
            .timeout(Duration::from_secs(30))
            .build()
            .map_err(|error| DesktopError::Transport(error.to_string()))?;

        Ok(Self {
            http,
            base,
            api_key: api_key.map(SecretString::new),
        })
    }

    /// The base URL the client talks to.
    #[must_use]
    pub fn base_url(&self) -> &Url {
        &self.base
    }

    /// Whether the client holds an API key.
    #[must_use]
    pub fn has_credential(&self) -> bool {
        self.api_key.as_ref().is_some_and(|key| !key.is_empty())
    }

    /// Fetch the health payload.
    ///
    /// # Errors
    ///
    /// Returns an error when the core engine cannot be reached or answers
    /// with an error status.
    pub async fn health(&self) -> Result<CoreHealth, DesktopError> {
        self.send(ROUTE_HEALTH, Method::GET, None::<&Value>).await
    }

    /// Fetch the installed / out-of-date pack surface.
    ///
    /// # Errors
    ///
    /// Returns an error when the core engine cannot be reached, when no
    /// credential is available, or when the core engine answers with an error
    /// status.
    pub async fn pack_status(&self) -> Result<ContentPackStatus, DesktopError> {
        self.send(ROUTE_PACK_STATUS, Method::GET, None::<&Value>)
            .await
    }

    /// Fetch the cuisine preferences.
    ///
    /// # Errors
    ///
    /// Returns an error when the core engine cannot be reached, when no
    /// credential is available, or when the core engine answers with an error
    /// status.
    pub async fn pack_cuisines(&self) -> Result<CuisineList, DesktopError> {
        self.send(ROUTE_PACK_CUISINES, Method::GET, None::<&Value>)
            .await
    }

    /// Run the start-up integrity sweep.
    ///
    /// # Errors
    ///
    /// Returns an error when the core engine cannot be reached, when no
    /// credential is available, or when the core engine answers with an error
    /// status.
    pub async fn startup_verification(&self) -> Result<StartupVerification, DesktopError> {
        self.send(ROUTE_STARTUP_VERIFICATION, Method::POST, Some(&Value::Null))
            .await
    }

    /// Compose the absolute URL of an allow-listed route.
    fn route_url(&self, route: &str) -> Result<Url, DesktopError> {
        if !ALLOWED_ROUTES.contains(&route) {
            return Err(DesktopError::RouteNotAllowed(route.to_string()));
        }
        self.base
            .join(route.trim_start_matches('/'))
            .map_err(|error| DesktopError::Configuration(format!("invalid route URL: {error}")))
    }

    /// Execute a request against an allow-listed route.
    async fn send<T>(
        &self,
        route: &str,
        method: Method,
        body: Option<&Value>,
    ) -> Result<T, DesktopError>
    where
        T: for<'de> Deserialize<'de>,
    {
        let url = self.route_url(route)?;
        let mut request = self.http.request(method, url);

        if let Some(key) = &self.api_key {
            request = request.header("X-API-Key", key.expose());
        }
        if let Some(payload) = body {
            request = request.json(payload);
        }

        let response = request
            .send()
            .await
            .map_err(|error| DesktopError::Transport(error.to_string()))?;
        let status = response.status();
        let bytes = response
            .bytes()
            .await
            .map_err(|error| DesktopError::Transport(error.to_string()))?;

        if !status.is_success() {
            return Err(core_error(status, &bytes));
        }

        serde_json::from_slice(&bytes).map_err(|error| DesktopError::Decode(error.to_string()))
    }
}

/// Turn an error response into a [`DesktopError`].
///
/// The ATLAS envelope is preferred; FastAPI's `{"detail": ...}` shape is
/// accepted as a fallback for the endpoints that keep it.
fn core_error(status: StatusCode, body: &[u8]) -> DesktopError {
    if let Ok(envelope) = serde_json::from_slice::<ErrorEnvelope>(body) {
        return DesktopError::Core {
            status: status.as_u16(),
            code: envelope.error.code,
            message: envelope.error.message,
        };
    }

    let message = serde_json::from_slice::<Value>(body)
        .ok()
        .and_then(|value| {
            value
                .get("detail")
                .and_then(Value::as_str)
                .map(ToString::to_string)
        })
        .unwrap_or_else(|| format!("HTTP {}", status.as_u16()));

    DesktopError::Core {
        status: status.as_u16(),
        code: "CORE_ERROR".to_string(),
        message,
    }
}

#[cfg(test)]
mod tests {
    use super::{core_error, ALLOWED_ROUTES};
    use crate::error::DesktopError;
    use reqwest::StatusCode;

    #[test]
    fn the_route_allow_list_only_contains_versioned_v1_routes() {
        for route in ALLOWED_ROUTES {
            assert!(route.starts_with("/api/v1/"), "{route} must be versioned");
        }
        assert_eq!(ALLOWED_ROUTES.len(), 4);
    }

    #[test]
    fn the_atlas_envelope_is_preferred() {
        let body = br#"{"error":{"code":"ERR_PACK_NOT_FOUND","message":"pack not found"}}"#;
        match core_error(StatusCode::NOT_FOUND, body) {
            DesktopError::Core {
                status,
                code,
                message,
            } => {
                assert_eq!(status, 404);
                assert_eq!(code, "ERR_PACK_NOT_FOUND");
                assert_eq!(message, "pack not found");
            }
            other => panic!("unexpected error: {other}"),
        }
    }

    #[test]
    fn the_fastapi_detail_shape_is_accepted_as_a_fallback() {
        let body = br#"{"detail":"Not authenticated"}"#;
        match core_error(StatusCode::UNAUTHORIZED, body) {
            DesktopError::Core { code, message, .. } => {
                assert_eq!(code, "CORE_ERROR");
                assert_eq!(message, "Not authenticated");
            }
            other => panic!("unexpected error: {other}"),
        }
    }

    #[test]
    fn an_unparsable_body_does_not_leak_into_the_message() {
        let body = b"<html>not json</html>";
        match core_error(StatusCode::BAD_GATEWAY, body) {
            DesktopError::Core {
                status, message, ..
            } => {
                assert_eq!(status, 502);
                assert_eq!(message, "HTTP 502");
            }
            other => panic!("unexpected error: {other}"),
        }
    }
}
