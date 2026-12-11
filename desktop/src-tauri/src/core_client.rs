//! The HTTP client for the ATLAS core engine.
//!
//! The client is deliberately narrow:
//!
//! * the base URL must be a loopback address (checked by
//!   [`crate::settings::ensure_loopback`]);
//! * every request must match an entry in the route allow-list below, so no
//!   part of the webview can steer the client at an arbitrary endpoint;
//! * the path and query values the webview supplies are validated here, in
//!   Rust, before they are used to build a URL;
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

/// The content-pack catalogue endpoint.
pub const ROUTE_PACK_CATALOGUE: &str = "/api/v1/content-packs";

/// The content-pack detail endpoint.
pub const ROUTE_PACK_ITEM: &str = "/api/v1/content-packs/{pack_id}";

/// The explicit download confirmation endpoint.
pub const ROUTE_PACK_CONFIRM: &str = "/api/v1/content-packs/{pack_id}/confirm";

/// The "postpone the decision" endpoint.
pub const ROUTE_PACK_DEFER: &str = "/api/v1/content-packs/{pack_id}/defer";

/// The download, verify and install endpoint.
pub const ROUTE_PACK_INSTALL: &str = "/api/v1/content-packs/{pack_id}/install";

/// The single-cuisine preference endpoint.
pub const ROUTE_PACK_CUISINE: &str = "/api/v1/content-packs/cuisines/{cuisine}";

/// The placeholder replaced by a validated pack identifier.
const PACK_ID_PLACEHOLDER: &str = "{pack_id}";

/// The placeholder replaced by a validated cuisine name.
const CUISINE_PLACEHOLDER: &str = "{cuisine}";

/// The HTTP methods the desktop client uses.
const METHOD_GET: &str = "GET";
const METHOD_POST: &str = "POST";
const METHOD_PUT: &str = "PUT";
const METHOD_DELETE: &str = "DELETE";

/// The complete set of requests the desktop client is allowed to make.
///
/// Anything outside this list is rejected before a connection is made, so a
/// bug (or a compromised webview) cannot reach an administrative endpoint.
/// The entries are `(method, path template)` pairs: a path may only be
/// reached through the method listed beside it, and a path template may only
/// be used with a placeholder value that has been validated first.
pub const ALLOWED_ROUTES: [(&str, &str); 11] = [
    (METHOD_GET, ROUTE_HEALTH),
    (METHOD_GET, ROUTE_PACK_STATUS),
    (METHOD_GET, ROUTE_PACK_CUISINES),
    (METHOD_POST, ROUTE_STARTUP_VERIFICATION),
    (METHOD_GET, ROUTE_PACK_CATALOGUE),
    (METHOD_GET, ROUTE_PACK_ITEM),
    (METHOD_POST, ROUTE_PACK_CONFIRM),
    (METHOD_POST, ROUTE_PACK_DEFER),
    (METHOD_POST, ROUTE_PACK_INSTALL),
    (METHOD_DELETE, ROUTE_PACK_ITEM),
    (METHOD_PUT, ROUTE_PACK_CUISINE),
];

/// The fields the catalogue listing may be sorted by.
pub const SORTABLE_FIELDS: [&str; 7] = [
    "pack_id",
    "name",
    "version",
    "size_estimate",
    "state",
    "created_at",
    "updated_at",
];

/// The accepted sort directions.
pub const SORT_ORDERS: [&str; 2] = ["asc", "desc"];

/// The lifecycle states a catalogue listing may be filtered by.
pub const PACK_STATES: [&str; 11] = [
    "discovered",
    "deferred",
    "confirmed",
    "downloading",
    "paused",
    "verifying",
    "installed",
    "failed",
    "corrupted",
    "cancelled",
    "removed",
];

/// The number of records the catalogue listing asks for by default.
pub const DEFAULT_PAGE_SIZE: u32 = 20;

/// The largest page the catalogue listing may ask for.
pub const MAX_PAGE_SIZE: u32 = 100;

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

/// One content pack as the core engine reports it.
///
/// The engine omits the fields it has not set, so every field is optional
/// and a missing field is never an error.
#[derive(Debug, Clone, Default, Serialize, Deserialize)]
#[serde(default)]
pub struct ContentPack {
    /// The stable pack identifier.
    pub pack_id: Option<String>,
    /// The human-readable pack name.
    pub name: Option<String>,
    /// The version currently on offer.
    pub version: Option<String>,
    /// The version currently installed.
    pub installed_version: Option<String>,
    /// The lifecycle state of the pack.
    pub state: Option<String>,
    /// The estimated download size in bytes.
    pub size_estimate: Option<i64>,
    /// The installed size in bytes, measured after installation.
    pub size_actual: Option<i64>,
    /// The number of bytes actually downloaded.
    pub download_size: Option<i64>,
    /// The canonical SPDX licence identifier.
    pub license: Option<String>,
    /// The licence assessment category.
    pub license_category: Option<String>,
    /// The attribution text that must be displayed for the pack.
    pub attribution: Option<String>,
    /// Whether the licence requires the attribution to be shown.
    pub attribution_required: Option<bool>,
    /// The pack description.
    pub description: Option<String>,
    /// The cuisines the pack covers.
    pub cuisines: Option<Vec<String>>,
    /// The packs this pack depends on.
    pub dependencies: Option<Vec<String>>,
    /// The declared release date.
    pub release_date: Option<String>,
    /// When the pack record was created.
    pub created_at: Option<String>,
    /// When the pack record last changed.
    pub updated_at: Option<String>,
    /// When the current download was confirmed.
    pub confirmed_at: Option<String>,
    /// When the pack was last installed.
    pub installed_at: Option<String>,
    /// The digest the manifest declares.
    pub expected_hash: Option<String>,
    /// The digest observed during the last verification.
    pub actual_hash: Option<String>,
    /// Where the pack is installed, when it is.
    pub install_path: Option<String>,
    /// The most recent failure, when there was one.
    pub last_error: Option<String>,
}

/// One page of the content-pack catalogue.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ContentPackPage {
    /// The 1-based page number.
    pub page: i64,
    /// The number of records per page.
    pub per_page: i64,
    /// The number of matching records in total.
    pub total: i64,
    /// The records on this page.
    pub items: Vec<ContentPack>,
}

/// The filter and sort options of a catalogue listing.
///
/// The webview may only supply the fields below; every value is checked
/// against the same allow-lists the core engine uses before the request is
/// built.
#[derive(Debug, Clone, Default, Deserialize)]
#[serde(default, rename_all = "camelCase", deny_unknown_fields)]
pub struct PackQuery {
    /// The 1-based page number.
    pub page: Option<u32>,
    /// The number of records per page.
    pub per_page: Option<u32>,
    /// The field to sort by.
    pub sort: Option<String>,
    /// The sort direction.
    pub order: Option<String>,
    /// The lifecycle state to filter by.
    pub state: Option<String>,
    /// The cuisine to filter by.
    pub cuisine: Option<String>,
    /// Whether to leave out the packs the user has disabled.
    pub enabled_only: Option<bool>,
}

impl PackQuery {
    /// Build the query parameters, rejecting every value that is not allowed.
    ///
    /// # Errors
    ///
    /// Returns [`DesktopError::InvalidArgument`] when a page number, page
    /// size, sort field, sort order or lifecycle state is out of range, or
    /// when a cuisine name is not valid.
    pub fn to_params(&self) -> Result<Vec<(&'static str, String)>, DesktopError> {
        let mut params: Vec<(&'static str, String)> = Vec::new();

        let page = self.page.unwrap_or(1);
        if page < 1 {
            return Err(DesktopError::InvalidArgument(
                "the page number must be 1 or greater".to_string(),
            ));
        }
        params.push(("page", page.to_string()));

        let per_page = self.per_page.unwrap_or(DEFAULT_PAGE_SIZE);
        if !(1..=MAX_PAGE_SIZE).contains(&per_page) {
            return Err(DesktopError::InvalidArgument(format!(
                "the page size must be between 1 and {MAX_PAGE_SIZE}"
            )));
        }
        params.push(("per_page", per_page.to_string()));

        if let Some(sort) = &self.sort {
            if !SORTABLE_FIELDS.contains(&sort.as_str()) {
                return Err(DesktopError::InvalidArgument(format!(
                    "the sort field must be one of: {}",
                    SORTABLE_FIELDS.join(", ")
                )));
            }
            params.push(("sort", sort.clone()));
        }

        if let Some(order) = &self.order {
            let order = order.trim().to_lowercase();
            if !SORT_ORDERS.contains(&order.as_str()) {
                return Err(DesktopError::InvalidArgument(
                    "the sort order must be asc or desc".to_string(),
                ));
            }
            params.push(("order", order));
        }

        if let Some(state) = &self.state {
            if !PACK_STATES.contains(&state.as_str()) {
                return Err(DesktopError::InvalidArgument(format!(
                    "the pack state must be one of: {}",
                    PACK_STATES.join(", ")
                )));
            }
            params.push(("state", state.clone()));
        }

        if let Some(cuisine) = &self.cuisine {
            params.push(("cuisine", normalise_cuisine(cuisine)?));
        }

        if let Some(enabled_only) = self.enabled_only {
            params.push(("enabled_only", enabled_only.to_string()));
        }

        Ok(params)
    }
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

/// A request the client is allowed to make.
///
/// The template is the allow-list entry; the path is the concrete URL path
/// once the validated placeholders have been substituted.
#[derive(Debug, Clone)]
struct Target {
    /// The HTTP method.
    method: Method,
    /// The allow-list entry this request belongs to.
    template: &'static str,
    /// The concrete URL path.
    path: String,
}

impl Target {
    /// A request against a route that has no placeholder.
    fn fixed(method: Method, template: &'static str) -> Self {
        Self {
            method,
            template,
            path: template.to_string(),
        }
    }

    /// A request against a route whose only placeholder is the pack identifier.
    ///
    /// # Errors
    ///
    /// Returns [`DesktopError::InvalidArgument`] when the identifier is not
    /// valid.
    fn pack(method: Method, template: &'static str, pack_id: &str) -> Result<Self, DesktopError> {
        let pack_id = validate_pack_id(pack_id)?;
        Ok(Self {
            method,
            template,
            path: template.replace(PACK_ID_PLACEHOLDER, pack_id),
        })
    }

    /// A request against a route whose only placeholder is the cuisine name.
    ///
    /// # Errors
    ///
    /// Returns [`DesktopError::InvalidArgument`] when the name is not valid.
    fn cuisine(
        method: Method,
        template: &'static str,
        cuisine: &str,
    ) -> Result<Self, DesktopError> {
        let cuisine = normalise_cuisine(cuisine)?;
        Ok(Self {
            method,
            template,
            path: template.replace(CUISINE_PLACEHOLDER, &encode_spaces(&cuisine)),
        })
    }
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
        let target = Target::fixed(Method::GET, ROUTE_HEALTH);
        self.send(&target, None::<&Value>, &[]).await
    }

    /// Fetch the installed / out-of-date pack surface.
    ///
    /// # Errors
    ///
    /// Returns an error when the core engine cannot be reached, when no
    /// credential is available, or when the core engine answers with an error
    /// status.
    pub async fn pack_status(&self) -> Result<ContentPackStatus, DesktopError> {
        let target = Target::fixed(Method::GET, ROUTE_PACK_STATUS);
        self.send(&target, None::<&Value>, &[]).await
    }

    /// Fetch the cuisine preferences.
    ///
    /// # Errors
    ///
    /// Returns an error when the core engine cannot be reached, when no
    /// credential is available, or when the core engine answers with an error
    /// status.
    pub async fn pack_cuisines(&self) -> Result<CuisineList, DesktopError> {
        let target = Target::fixed(Method::GET, ROUTE_PACK_CUISINES);
        self.send(&target, None::<&Value>, &[]).await
    }

    /// Run the start-up integrity sweep.
    ///
    /// # Errors
    ///
    /// Returns an error when the core engine cannot be reached, when no
    /// credential is available, or when the core engine answers with an error
    /// status.
    pub async fn startup_verification(&self) -> Result<StartupVerification, DesktopError> {
        let target = Target::fixed(Method::POST, ROUTE_STARTUP_VERIFICATION);
        self.send(&target, Some(&Value::Null), &[]).await
    }

    /// Fetch one page of the content-pack catalogue.
    ///
    /// # Errors
    ///
    /// Returns an error when a query value is not allowed, when the core
    /// engine cannot be reached, or when it answers with an error status.
    pub async fn list_packs(&self, query: &PackQuery) -> Result<ContentPackPage, DesktopError> {
        let params = query.to_params()?;
        let target = Target::fixed(Method::GET, ROUTE_PACK_CATALOGUE);
        self.send(&target, None::<&Value>, &params).await
    }

    /// Fetch one content pack.
    ///
    /// # Errors
    ///
    /// Returns an error when the identifier is not valid, when the core
    /// engine cannot be reached, or when it answers with an error status.
    pub async fn get_pack(&self, pack_id: &str) -> Result<ContentPack, DesktopError> {
        let target = Target::pack(Method::GET, ROUTE_PACK_ITEM, pack_id)?;
        self.send(&target, None::<&Value>, &[]).await
    }

    /// Record the explicit user confirmation that authorises a download.
    ///
    /// # Errors
    ///
    /// Returns an error when the identifier is not valid, when the core
    /// engine cannot be reached, or when it answers with an error status.
    pub async fn confirm_pack(&self, pack_id: &str) -> Result<ContentPack, DesktopError> {
        let target = Target::pack(Method::POST, ROUTE_PACK_CONFIRM, pack_id)?;
        self.send(&target, Some(&Value::Null), &[]).await
    }

    /// Postpone the decision to download a content pack.
    ///
    /// # Errors
    ///
    /// Returns an error when the identifier is not valid, when the core
    /// engine cannot be reached, or when it answers with an error status.
    pub async fn defer_pack(&self, pack_id: &str) -> Result<ContentPack, DesktopError> {
        let target = Target::pack(Method::POST, ROUTE_PACK_DEFER, pack_id)?;
        self.send(&target, Some(&Value::Null), &[]).await
    }

    /// Download, verify and install a confirmed content pack.
    ///
    /// # Errors
    ///
    /// Returns an error when the identifier is not valid, when the core
    /// engine cannot be reached, or when it answers with an error status.
    pub async fn install_pack(&self, pack_id: &str) -> Result<ContentPack, DesktopError> {
        let target = Target::pack(Method::POST, ROUTE_PACK_INSTALL, pack_id)?;
        self.send(&target, Some(&Value::Null), &[]).await
    }

    /// Remove an installed content pack.
    ///
    /// # Errors
    ///
    /// Returns an error when the identifier is not valid, when the core
    /// engine cannot be reached, or when it answers with an error status.
    pub async fn remove_pack(&self, pack_id: &str) -> Result<ContentPack, DesktopError> {
        let target = Target::pack(Method::DELETE, ROUTE_PACK_ITEM, pack_id)?;
        self.send(&target, None::<&Value>, &[]).await
    }

    /// Enable or disable every pack of a cuisine.
    ///
    /// # Errors
    ///
    /// Returns an error when the cuisine name is not valid, when the core
    /// engine cannot be reached, or when it answers with an error status.
    pub async fn set_cuisine(&self, cuisine: &str, enabled: bool) -> Result<Cuisine, DesktopError> {
        let target = Target::cuisine(Method::PUT, ROUTE_PACK_CUISINE, cuisine)?;
        let body = serde_json::json!({ "enabled": enabled });
        self.send(&target, Some(&body), &[]).await
    }

    /// Compose the absolute URL of an allow-listed request.
    fn route_url(&self, target: &Target) -> Result<Url, DesktopError> {
        if !is_allowed(target.method.as_str(), target.template) {
            return Err(DesktopError::RouteNotAllowed(target.template.to_string()));
        }
        if target.path.contains('{') {
            return Err(DesktopError::RouteNotAllowed(target.template.to_string()));
        }
        self.base
            .join(target.path.trim_start_matches('/'))
            .map_err(|error| DesktopError::Configuration(format!("invalid route URL: {error}")))
    }

    /// Execute a request against an allow-listed route.
    async fn send<T>(
        &self,
        target: &Target,
        body: Option<&Value>,
        query: &[(&str, String)],
    ) -> Result<T, DesktopError>
    where
        T: for<'de> Deserialize<'de>,
    {
        let url = self.route_url(target)?;
        let mut request = self.http.request(target.method.clone(), url);

        if let Some(key) = &self.api_key {
            request = request.header("X-API-Key", key.expose());
        }
        if !query.is_empty() {
            request = request.query(query);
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

/// Whether the method and the path template are on the allow-list.
fn is_allowed(method: &str, template: &str) -> bool {
    ALLOWED_ROUTES
        .iter()
        .any(|(allowed_method, allowed_template)| {
            *allowed_method == method && *allowed_template == template
        })
}

/// Validate a pack identifier before it is placed in a URL path.
///
/// The identifier must look like the identifiers the core engine registers:
/// lower-case letters, digits, dots, dashes and underscores. Everything else
/// — a slash, a query separator, a percent sign, a space — is refused, so
/// the identifier can never escape its path segment.
///
/// # Errors
///
/// Returns [`DesktopError::InvalidArgument`] when the identifier is not valid.
fn validate_pack_id(pack_id: &str) -> Result<&str, DesktopError> {
    let invalid =
        || DesktopError::InvalidArgument("the content pack identifier is not valid".to_string());

    if pack_id.is_empty() || pack_id.len() > 128 {
        return Err(invalid());
    }
    if !pack_id.chars().all(|character| {
        character.is_ascii_lowercase()
            || character.is_ascii_digit()
            || matches!(character, '.' | '-' | '_')
    }) {
        return Err(invalid());
    }
    if pack_id.contains("..") {
        return Err(invalid());
    }
    Ok(pack_id)
}

/// Normalise a cuisine name the way the core engine does.
///
/// The name is lower-cased and its whitespace is collapsed, so the value the
/// desktop sends is the value the engine stores.
///
/// # Errors
///
/// Returns [`DesktopError::InvalidArgument`] when the name is empty, too long
/// or holds a character that has no place in a URL path segment.
fn normalise_cuisine(cuisine: &str) -> Result<String, DesktopError> {
    let invalid = || DesktopError::InvalidArgument("the cuisine name is not valid".to_string());

    let normalised = cuisine
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
        .to_lowercase();
    if normalised.is_empty() || normalised.len() > 64 {
        return Err(invalid());
    }
    if !normalised.chars().all(|character| {
        character.is_ascii_lowercase()
            || character.is_ascii_digit()
            || matches!(character, ' ' | '-')
    }) {
        return Err(invalid());
    }
    Ok(normalised)
}

/// Percent-encode the spaces of a path segment.
///
/// The validated character set leaves the space as the only character that
/// has to be escaped, and `%20` is the encoding every HTTP server reads as a
/// space.
fn encode_spaces(value: &str) -> String {
    value.replace(' ', "%20")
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
    use super::{
        core_error, is_allowed, normalise_cuisine, validate_pack_id, PackQuery, ALLOWED_ROUTES,
        ROUTE_PACK_CATALOGUE, ROUTE_PACK_CONFIRM, ROUTE_PACK_CUISINE, ROUTE_PACK_DEFER,
        ROUTE_PACK_INSTALL, ROUTE_PACK_ITEM,
    };
    use crate::error::DesktopError;
    use reqwest::StatusCode;

    #[test]
    fn the_route_allow_list_only_contains_versioned_v1_routes() {
        for (_, route) in ALLOWED_ROUTES {
            assert!(route.starts_with("/api/v1/"), "{route} must be versioned");
        }
        assert_eq!(ALLOWED_ROUTES.len(), 11);
    }

    #[test]
    fn the_route_allow_list_has_no_duplicate_entries() {
        let mut seen: Vec<(&str, &str)> = Vec::new();
        for entry in ALLOWED_ROUTES {
            assert!(
                !seen.contains(&entry),
                "duplicate allow-list entry: {entry:?}"
            );
            seen.push(entry);
        }
    }

    #[test]
    fn a_route_is_only_reachable_through_its_own_method() {
        assert!(is_allowed("GET", ROUTE_PACK_ITEM));
        assert!(is_allowed("DELETE", ROUTE_PACK_ITEM));
        assert!(!is_allowed("PUT", ROUTE_PACK_ITEM));
        assert!(!is_allowed("POST", ROUTE_PACK_CATALOGUE));
        assert!(!is_allowed("GET", "/api/v1/admin/users"));
    }

    #[test]
    fn the_content_pack_routes_are_all_allow_listed() {
        assert!(is_allowed("GET", ROUTE_PACK_CATALOGUE));
        assert!(is_allowed("POST", ROUTE_PACK_CONFIRM));
        assert!(is_allowed("POST", ROUTE_PACK_DEFER));
        assert!(is_allowed("POST", ROUTE_PACK_INSTALL));
        assert!(is_allowed("PUT", ROUTE_PACK_CUISINE));
    }

    #[test]
    fn pack_identifiers_that_could_escape_their_path_segment_are_refused() {
        for hostile in [
            "",
            "../admin",
            "atlas.italian.v1/../../admin",
            "atlas.italian.v1?admin=1",
            "atlas.italian.v1#fragment",
            "atlas.italian.v1%2f..",
            "atlas italian v1",
            "ATLAS.ITALIAN.V1",
        ] {
            assert!(
                validate_pack_id(hostile).is_err(),
                "{hostile} must be refused"
            );
        }
        assert!(validate_pack_id("atlas.italian.v1").is_ok());
    }

    #[test]
    fn cuisine_names_are_normalised_the_way_the_engine_normalises_them() {
        assert_eq!(normalise_cuisine("  Italian  ").unwrap(), "italian");
        assert_eq!(
            normalise_cuisine("Haute\tCuisine").unwrap(),
            "haute cuisine"
        );
        assert!(normalise_cuisine("   ").is_err());
        assert!(normalise_cuisine("italian/../admin").is_err());
    }

    #[test]
    fn the_catalogue_query_rejects_every_value_the_engine_would_reject() {
        let bad_sort = PackQuery {
            sort: Some("install_path; DROP TABLE".to_string()),
            ..PackQuery::default()
        };
        assert!(matches!(
            bad_sort.to_params(),
            Err(DesktopError::InvalidArgument(_))
        ));

        let bad_order = PackQuery {
            order: Some("sideways".to_string()),
            ..PackQuery::default()
        };
        assert!(matches!(
            bad_order.to_params(),
            Err(DesktopError::InvalidArgument(_))
        ));

        let bad_state = PackQuery {
            state: Some("not-a-state".to_string()),
            ..PackQuery::default()
        };
        assert!(matches!(
            bad_state.to_params(),
            Err(DesktopError::InvalidArgument(_))
        ));

        let bad_page = PackQuery {
            page: Some(0),
            ..PackQuery::default()
        };
        assert!(matches!(
            bad_page.to_params(),
            Err(DesktopError::InvalidArgument(_))
        ));

        let bad_size = PackQuery {
            per_page: Some(500),
            ..PackQuery::default()
        };
        assert!(matches!(
            bad_size.to_params(),
            Err(DesktopError::InvalidArgument(_))
        ));
    }

    #[test]
    fn the_catalogue_query_accepts_the_values_the_engine_accepts() {
        let query = PackQuery {
            page: Some(2),
            per_page: Some(50),
            sort: Some("name".to_string()),
            order: Some("DESC".to_string()),
            state: Some("installed".to_string()),
            cuisine: Some("Italian".to_string()),
            enabled_only: Some(true),
        };
        let params = query.to_params().expect("valid query");
        let pairs: Vec<(&str, &str)> = params
            .iter()
            .map(|(key, value)| (*key, value.as_str()))
            .collect();
        assert_eq!(
            pairs,
            vec![
                ("page", "2"),
                ("per_page", "50"),
                ("sort", "name"),
                ("order", "desc"),
                ("state", "installed"),
                ("cuisine", "italian"),
                ("enabled_only", "true"),
            ]
        );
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
