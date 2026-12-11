//! Live contract test against a running ATLAS core engine.
//!
//! The unit tests in the library cover the parsing and the policy; this test
//! proves that the desktop client and the core engine actually agree on the
//! wire format — including the `X-API-Key` header, the ATLAS error envelope
//! and the response shapes the React front end renders.
//!
//! The test is ignored by default because it needs a running core engine and
//! a provisioned API key. To run it:
//!
//! ```text
//! cargo test --manifest-path desktop/src-tauri/Cargo.toml --test core_client -- --ignored
//! ```
//!
//! with `ATLAS_CORE_URL` pointing at the engine and `ATLAS_DESKTOP_API_KEY`
//! holding a key minted by `desktop/scripts/provision_local_key.py`.

use atlas_desktop_lib::CoreClient;
use url::Url;

/// The environment variable holding the core engine base URL.
const ENV_CORE_URL: &str = "ATLAS_CORE_URL";

/// The environment variable holding the core engine API key.
const ENV_API_KEY: &str = "ATLAS_DESKTOP_API_KEY";

/// Build a client from the environment.
fn client_from_env() -> Option<CoreClient> {
    let base = std::env::var(ENV_CORE_URL).ok()?;
    let key = std::env::var(ENV_API_KEY).ok()?;
    let url = Url::parse(&base).expect("ATLAS_CORE_URL is a valid URL");
    Some(CoreClient::new(url, Some(key)).expect("the client accepts a loopback URL"))
}

#[test]
#[ignore = "requires a running core engine and a provisioned API key"]
fn the_desktop_client_reads_the_live_core_engine() {
    let Some(client) = client_from_env() else {
        panic!("{ENV_CORE_URL} and {ENV_API_KEY} must both be set");
    };

    tauri::async_runtime::block_on(async {
        let health = client.health().await.expect("the health endpoint answers");
        assert_eq!(health.status, "ok");
        assert_eq!(health.service, "atlas-core");

        // The start-up sweep must answer with the documented shape even when
        // no content pack is installed.
        let verification = client
            .startup_verification()
            .await
            .expect("the start-up sweep answers");
        assert!(verification.verified >= 0);
        assert!(verification.failed >= 0);
        assert_eq!(
            verification.results.len() as i64,
            verification.verified + verification.failed
        );

        let status = client
            .pack_status()
            .await
            .expect("the pack status endpoint answers");
        assert!(status.total >= status.installed);

        let cuisines = client
            .pack_cuisines()
            .await
            .expect("the cuisine endpoint answers");
        assert_eq!(cuisines.cuisines.len() as i64, cuisines.total);
    });
}

#[test]
#[ignore = "requires a running core engine"]
fn an_unauthenticated_client_is_rejected_by_the_core_engine() {
    let base = std::env::var(ENV_CORE_URL).expect("ATLAS_CORE_URL must be set");
    let url = Url::parse(&base).expect("ATLAS_CORE_URL is a valid URL");
    let client = CoreClient::new(url, None).expect("the client accepts a loopback URL");

    let error = tauri::async_runtime::block_on(async { client.pack_status().await })
        .expect_err("the core engine rejects an unauthenticated request");

    let message = error.message();
    assert!(
        message.contains("401") || message.contains("authenticated"),
        "unexpected error message: {message}"
    );
}
