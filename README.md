# BRISE Cloud

[![Home Assistant Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=FLeXO21&repository=ha-brise-cloud&category=integration)

An unofficial Home Assistant integration for the **BRISE C200 AirCleaner**, featuring cloud-based control, air-quality monitoring and a built-in dashboard card.

> This is an independent project, not affiliated with or endorsed by BRISE or Aether Services. It uses an undocumented cloud API, which may change without notice.

## Features

- One BRISE account can manage multiple C200 AirCleaner devices.
- Shared cloud authentication session per account.
- Power control and four presets: **Auto**, **Eco**, **Turbo** and **BRISE**.
- PM2.5, temperature, humidity, VOC level and BRISE air-quality level sensors.
- Beeper and LED switches, child lock and brightness sensors, and filter life when the cloud supplies it.
- Real power and preset-mode readback from the C200 status response (every 60 seconds), including changes from the official app.
- Session renewal and recovery from short interruptions.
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

Replace the example entity ID with the actual fan entity ID from your Home Assistant instance. The card automatically associates PM2.5, temperature, humidity and VOC level sensors by device registration, including when entity names are customized. VOC is shown on the BRISE scale from 0 to 3.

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

Child lock, beeper and LED brightness are read from the regular C200 status poll. Filter life is read separately, at startup and every 30 minutes. The app-derived filter query has offline test coverage. If a filter reply or required value is missing, the affected filter sensor is unavailable.

Open the C200 device page in Home Assistant and use **Pieptoon** (beeper) and **Ledverlichting** (LEDs) under Configuration to turn them on or off. The switches refresh from the reported device state after a confirmed command. The existing brightness sensor continues to display the configured percentage.

After replacing a filter, open the C200 device page in Home Assistant and use **Voorfilter resetten** (pre-filter) or **Hoofdfilter resetten** (main filter) under Configuration. The integration reads the installed filter type before sending the reset and refreshes the filter sensors after cloud confirmation. Firmware that requires the Android app's legacy reset flow still needs the BRISE app.

## Power and preset-mode readback

The integration reads the **actual C200 power and mode** from the same
`get_detail_status` response used for air-quality measurements. The Android app
2.28.5 decodes the mode with `MyApp$c.Z()` / `l(17,1)` and the C200 mode map
in `MyApp$c.C()`. Modes are **Off, Auto, Eco, Turbo and BRISE**.

The current device mode is refreshed every 60 seconds, including changes from
the BRISE mobile app or the appliance itself. Immediately after sending a
Home Assistant command, the accepted command is used until the next valid
status reply. If a cloud reply is missing or malformed, the last known mode
is preserved; at startup without any valid status, the fan temporarily assumes
**Off**. Device online status alone is not considered evidence of power state.

BRISE VOC and air-quality levels are vendor-relative classifications, not standardized AQI or physical concentration measurements.

## Support

Only the **BRISE C200** has been validated. Other models may use different data and control commands.

Report issues in [GitHub Issues](https://github.com/FLeXO21/ha-brise-cloud/issues), without including passwords, access tokens, full captured requests or Home Assistant `.storage` contents.

## License

[MIT License](LICENSE)
