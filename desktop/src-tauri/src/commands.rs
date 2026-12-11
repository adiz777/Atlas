//! The Tauri commands exposed to the React front end.
//!
//! Every command is deliberately narrow:
//!
//! * no command accepts a URL, a path, a route or a shell fragment — the web
//!   view can only ask for the operations below;
//! * no command returns a credential — the API key stays in Rust;
//! * no command can reach a route outside the allow-list in
//!   [`crate::core_client`].

use tauri::State;

use crate::core_client::{
    ContentPack, ContentPackPage, ContentPackStatus, CoreClient, CoreHealth, Cuisine, CuisineList,
    PackQuery, StartupVerification,
};
use crate::core_process::{ensure_running, CoreEngineManager, CoreEngineStatus};
use crate::error::DesktopError;
use crate::settings::CoreSpawnSettings;

/// The state shared by every Tauri command.
pub struct AppState {
    /// The client for the local core engine.
    pub client: CoreClient,
    /// The manager for a core engine process owned by this desktop client.
    pub engine: CoreEngineManager,
    /// How to start the core engine, when this desktop client owns it.
    pub spawn: Option<CoreSpawnSettings>,
}

/// Make sure the core engine is reachable, starting it when configured to.
///
/// # Errors
///
/// Returns an error when the core engine cannot be reached and cannot be
/// started.
#[tauri::command]
pub async fn core_engine_start(
    state: State<'_, AppState>,
) -> Result<CoreEngineStatus, DesktopError> {
    ensure_running(&state.engine, &state.client, state.spawn.as_ref()).await
}

/// Stop the core engine process owned by this desktop client.
///
/// # Errors
///
/// Returns an error when the process cannot be stopped.
#[tauri::command]
pub async fn core_engine_stop(
    state: State<'_, AppState>,
) -> Result<CoreEngineStatus, DesktopError> {
    let stopped = state.engine.stop()?;
    let base_url = state.client.base_url().to_string();
    Ok(CoreEngineStatus::new(
        "stopped",
        &base_url,
        false,
        if stopped {
            "the core engine was stopped"
        } else {
            "no core engine process was managed by this desktop client"
        },
    ))
}

/// Fetch the health payload from the core engine.
///
/// # Errors
///
/// Returns an error when the core engine cannot be reached.
#[tauri::command]
pub async fn core_health(state: State<'_, AppState>) -> Result<CoreHealth, DesktopError> {
    state.client.health().await
}

/// Fetch the installed / out-of-date content pack surface.
///
/// # Errors
///
/// Returns an error when no credential is available, when the core engine
/// cannot be reached, or when it answers with an error status.
#[tauri::command]
pub async fn pack_status(state: State<'_, AppState>) -> Result<ContentPackStatus, DesktopError> {
    require_credential(&state.client)?;
    state.client.pack_status().await
}

/// Fetch the cuisine preferences.
///
/// # Errors
///
/// Returns an error when no credential is available, when the core engine
/// cannot be reached, or when it answers with an error status.
#[tauri::command]
pub async fn pack_cuisines(state: State<'_, AppState>) -> Result<CuisineList, DesktopError> {
    require_credential(&state.client)?;
    state.client.pack_cuisines().await
}

/// Run the start-up integrity sweep over the installed content packs.
///
/// This is the launch-time hook required by the desktop client: the core
/// engine deliberately does not verify packs on import, so the desktop
/// client is what turns the sweep on.
///
/// # Errors
///
/// Returns an error when no credential is available, when the core engine
/// cannot be reached, or when it answers with an error status.
#[tauri::command]
pub async fn startup_verification(
    state: State<'_, AppState>,
) -> Result<StartupVerification, DesktopError> {
    require_credential(&state.client)?;
    state.client.startup_verification().await
}

/// The base URL of the core engine the desktop client talks to.
///
/// # Errors
///
/// This command never fails.
#[tauri::command]
pub async fn core_base_url(state: State<'_, AppState>) -> Result<String, DesktopError> {
    Ok(state.client.base_url().to_string())
}

/// List one page of the content-pack catalogue.
///
/// The query only carries the filter and sort fields the core engine
/// publishes; the Rust side checks every value against the engine's own
/// allow-lists before the request is built.
///
/// # Errors
///
/// Returns an error when no credential is available, when a query value is
/// not allowed, when the core engine cannot be reached, or when it answers
/// with an error status.
#[tauri::command]
pub async fn pack_catalogue(
    state: State<'_, AppState>,
    query: PackQuery,
) -> Result<ContentPackPage, DesktopError> {
    require_credential(&state.client)?;
    state.client.list_packs(&query).await
}

/// Fetch one content pack.
///
/// # Errors
///
/// Returns an error when no credential is available, when the identifier is
/// not valid, when the core engine cannot be reached, or when it answers
/// with an error status.
#[tauri::command]
pub async fn pack_detail(
    state: State<'_, AppState>,
    pack_id: String,
) -> Result<ContentPack, DesktopError> {
    require_credential(&state.client)?;
    state.client.get_pack(&pack_id).await
}

/// Record the explicit user confirmation that authorises a download.
///
/// This is the gate: the core engine refuses to install a pack that the
/// requesting user has not confirmed.
///
/// # Errors
///
/// Returns an error when no credential is available, when the identifier is
/// not valid, when the core engine cannot be reached, or when it answers
/// with an error status.
#[tauri::command]
pub async fn pack_confirm(
    state: State<'_, AppState>,
    pack_id: String,
) -> Result<ContentPack, DesktopError> {
    require_credential(&state.client)?;
    state.client.confirm_pack(&pack_id).await
}

/// Postpone the decision to download a content pack.
///
/// # Errors
///
/// Returns an error when no credential is available, when the identifier is
/// not valid, when the core engine cannot be reached, or when it answers
/// with an error status.
#[tauri::command]
pub async fn pack_defer(
    state: State<'_, AppState>,
    pack_id: String,
) -> Result<ContentPack, DesktopError> {
    require_credential(&state.client)?;
    state.client.defer_pack(&pack_id).await
}

/// Download, verify and install a confirmed content pack.
///
/// The core engine refuses this call unless the requesting user confirmed
/// the pack first, so the confirmation gate cannot be skipped.
///
/// # Errors
///
/// Returns an error when no credential is available, when the identifier is
/// not valid, when the core engine cannot be reached, or when it answers
/// with an error status.
#[tauri::command]
pub async fn pack_install(
    state: State<'_, AppState>,
    pack_id: String,
) -> Result<ContentPack, DesktopError> {
    require_credential(&state.client)?;
    state.client.install_pack(&pack_id).await
}

/// Remove an installed content pack.
///
/// # Errors
///
/// Returns an error when no credential is available, when the identifier is
/// not valid, when the core engine cannot be reached, or when it answers
/// with an error status.
#[tauri::command]
pub async fn pack_remove(
    state: State<'_, AppState>,
    pack_id: String,
) -> Result<ContentPack, DesktopError> {
    require_credential(&state.client)?;
    state.client.remove_pack(&pack_id).await
}

/// Enable or disable every pack of a cuisine.
///
/// # Errors
///
/// Returns an error when no credential is available, when the cuisine name
/// is not valid, when the core engine cannot be reached, or when it answers
/// with an error status.
#[tauri::command]
pub async fn pack_set_cuisine(
    state: State<'_, AppState>,
    cuisine: String,
    enabled: bool,
) -> Result<Cuisine, DesktopError> {
    require_credential(&state.client)?;
    state.client.set_cuisine(&cuisine, enabled).await
}

/// Fail safely when the authenticated endpoints have no credential.
fn require_credential(client: &CoreClient) -> Result<(), DesktopError> {
    if client.has_credential() {
        Ok(())
    } else {
        Err(DesktopError::MissingCredential)
    }
}
