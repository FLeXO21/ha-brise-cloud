# BRISE Cloud

[![Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=FLeXO21&repository=ha-brise-cloud&category=integration)

An unofficial Home Assistant integration for the **BRISE C200 AirCleaner**, featuring cloud-based control, air-quality monitoring and a built-in dashboard card.

> This is an independent project, not affiliated with or endorsed by BRISE or Aether Services. It uses an undocumented cloud API, which may change without notice.

## Features

- One BRISE account can manage multiple C200 AirCleaner devices.
- Shared cloud authentication session per account.
- Power control and four presets: **Auto**, **Eco**, **Turbo** and **BRISE**.
- PM2.5, temperature, humidity, VOC level and BRISE air-quality level sensors.
- Automatic polling (every 60 seconds), session renewal and recovery from short interruptions.
- A built-in Lovelace card, with no additional custom-card dependency.

## Dashboard card

![BRISE C200 AirCleaner dashboard card](docs/images/brise-c200-card.png)

*Example card. The device name is taken from Home Assistant and can be customized.*

Add the card using **Edit dashboard → Add card → Manual**.

Display **all** connected BRISE C200 devices:

```yaml
type: custom:brise-c200-card
```

Or display a **single** AirCleaner:

```yaml
type: custom:brise-c200-card
entity: fan.brise_c200_aircleaner
```

Replace the example entity ID with the actual fan entity ID from your Home Assistant instance. The card automatically associates PM2.5, temperature and humidity sensors by device registration, including when entity names are customized.

## Installation

### Home Assistant Marketplace / HACS

1. Open **HACS / Marketplace** in Home Assistant.
2. Add `FLeXO21/ha-brise-cloud` as a custom **Integration** repository, if it is not yet listed.
3. Install **BRISE Cloud** and restart Home Assistant.
4. Navigate to **Settings → Devices & services → Add integration**, find **BRISE Cloud** and log in with your BRISE account.
5. The integration discovers your linked C200 devices automatically.

### Manual installation

Copy `custom_components/brise_cloud/` to `/config/custom_components/brise_cloud/`, restart Home Assistant and add **BRISE Cloud** under **Devices & services**.

## Entities

For each linked C200, the integration creates a `fan` entity named **AirCleaner** by default, plus air-quality sensor entities. Exact entity IDs depend on device names and Home Assistant's entity registry; they are not fixed.

The `fan` supports turning the unit on or off and choosing Auto, Eco, Turbo or BRISE presets. The dashboard card provides the same controls and shows the main sensor measurements.

## Known limitation: power and mode readback

The current release uses an **assumed power and preset state**, based on the last successfully accepted Home Assistant command. After Home Assistant restarts, the fan initially assumes **Off**, even if the physical C200 is still running. Changes made from the official BRISE app may not be reflected in the displayed fan mode.

The original app may receive additional status information, but the exact power and preset fields have **not yet been reliably identified and validated** in the cloud protocol. Device online status is not proof that the fan motor is running. Air-quality measurements are read from the cloud status response.

BRISE VOC and air-quality levels are vendor-relative classifications, not standardized AQI or physical concentration measurements.

## Support

Only the **BRISE C200** has been validated. Other models may use different data and control commands.

Report issues in [GitHub Issues](https://github.com/FLeXO21/ha-brise-cloud/issues), without including passwords, access tokens, full captured requests or Home Assistant `.storage` contents.

## License

[MIT License](LICENSE)
