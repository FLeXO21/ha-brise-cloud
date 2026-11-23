# BRISE Cloud – Home Assistant

Unofficial custom integration for **BRISE C200** air purifiers using the BRISE cloud. Compatible with HACS / Home Assistant Marketplace custom repositories.


<!-- ha-marketplace:exclude-start -->
[![Open BRISE Cloud in the Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=FLeXO21&repository=ha-brise-cloud&category=integration)
<!-- ha-marketplace:exclude-end -->

> Not affiliated with BRISE or Aether Services. This uses an undocumented cloud API, so its availability and behavior can change without notice.

## Features

- **One BRISE account → all linked C200 units** on a new installation (one Home Assistant config entry).
- **One cloud authentication session per account**, shared between all C200 units, including pre-existing per-device config entries.
- Automatic account-specific BRISE cloud server discovery.
- Per-device `fan` entity with on/off and **Auto, Eco, Turbo, BRISE** modes.
- Bundled **BRISE C200 dashboard card** with app-like controls and per-device automatic sensor discovery.
- PM2.5, temperature, humidity, VOC level and BRISE-defined air-quality level.
- Polling every **60 seconds per C200**, with automatic token renewal on the recognized session-expiry codes.
- Short-term resilience: up to two failed polls can show the last successful sensor reading as **stale** (no longer than 180 seconds). A prolonged outage correctly marks devices unavailable.
- Device inventory refresh on restart for an account-level config entry. A transient partial device list does not delete already configured units.

**Limitations:** No verified power/mode field has yet been decoded from C200 cloud telemetry. After a Home Assistant restart, the fan **assumes Off** until Home Assistant successfully sends a command; this is **not a measured device state**, and a unit already running may temporarily appear Off. The fan is marked as `assumed_state`; during normal operation its display follows the last accepted Home Assistant command. BRISE VOC and air-quality levels are vendor categories, not AQI or physical concentration units.

## Installation

### HACS / Marketplace

Add this GitHub repository as a custom **Integration**, install BRISE Cloud, then restart Home Assistant. Under **Settings → Devices & services → Add integration**, select **BRISE Cloud**, sign in once, and all linked C200 devices are added.

### Manual

Copy only the `custom_components/brise_cloud` directory into `/config/custom_components/brise_cloud` and restart Home Assistant. Do not copy `tests` into Home Assistant.

## Upgrading an existing v0.8.x installation with multiple entries

**Do not delete your three existing BRISE integrations.** Upgrade the code, restart Home Assistant and keep the existing entries. In v0.9.0 they continue to use their previously assigned entity IDs and names, while transparently **sharing one account session**. This is the safest first step and directly addresses the repeated-login issue.

The UI will still show **three legacy configuration entries** after this upgrade. They are not silently merged, because removing two entries without migrating their entity/device registry records could break dashboards, automations and custom names.

For an optional switch to one visible account entry, read [docs/MIGRATION_NL.md](docs/MIGRATION_NL.md) before changing anything. An automatic registry-preserving merge is **not included** in v0.9.0.

## Troubleshooting

If an individual C200 briefly shows unavailable, check **Settings → System → Logs** for `brise_cloud`. Initial cloud failures are retried automatically by Home Assistant. A `BRISE cloud-API` diagnostic value of `stale` means the last sensor values have been retained temporarily, not freshly received.

Never post raw `pcapng`, URLs containing `accountId`, `password` or `accessToken`, or the complete `.storage/core.config_entries` file publicly.

## Bundled BRISE dashboard card (v0.10.2)

BRISE Cloud now includes its **own Lovelace card**. No `custom:button-card` or other frontend plugin is required. Home Assistant serves and registers the JavaScript resource when the integration starts.

In **Dashboard → Edit → Add card → Manual**, paste:

```yaml
type: custom:brise-c200-card
```

The card automatically finds **every BRISE C200** registered in Home Assistant and creates a separate fan-control surface for each. There are no hard-coded sensor names or IDs, so custom entity names and renamed sensors are supported.

To display **one specific C200** instead:

```yaml
type: custom:brise-c200-card
entity: fan.brise_c200_luchtreiniger
```

Replace the entity ID with the actual fan. In Home Assistant 2026.6 and later, you can also select a BRISE fan from the card picker; the bundled card is suggested for that entity. Each device has the power toggle, Auto/Eco/Turbo/BRISE controls and PM2.5 / temperature / humidity readings.

**Important limitation:** Home Assistant doesn't allow an integration to insert arbitrary cards into existing dashboards or replace the default device details screen. The card is automatically *available* and discovers the devices, but you must place it on your chosen dashboard at least once. The no-entity example needs to be added only once for all your C200s. When a new C200 is registered, that card finds it automatically.

**After upgrading:** Restart Home Assistant and reload your browser (Ctrl+F5). If the frontend reports `Custom element doesn't exist: brise-c200-card`, check that `frontend/brise-c200-card.js` exists under `/config/custom_components/brise_cloud/`. On installations where automatic registration is unavailable, add `/brise_cloud/brise-c200-card.js?v=0.10.2` as a Lovelace JavaScript module in **Settings → Dashboards → Resources**. Avoid registering the same resource twice.

The existing dashboard YAML in [docs/dashboard.yaml](docs/dashboard.yaml) remains an alternative, using the built-in tile and buttons.

## Support and verification

- Tested offline: concurrent single login, token renewal, multi-device request isolation, legacy entry preservation and transient error behavior.
- **Not yet live-tested** with three real C200 units under one Home Assistant account entry. Verify your devices after installation and report anonymized logs if needed.
- GitHub workflows: HACS, hassfest and offline protocol tests.

MIT License. Other BRISE models are not verified and are not enabled automatically if the model is identifiable as non-C200.
