## v0.10.4 – Live C200 power/mode readback

- Decode the actual C200 operating mode (Off, Auto, Eco, Turbo, BRISE)
  from byte 23 of the existing `get_detail_status` `cmdRep.CW` response.
- Reuse the Android 2.28.5 mapping (`MyApp$c.Z()` and `MyApp$c.C()`):
  byte values 0–4 correspond to Off/Auto/Eco/Turbo/BRISE.
- Reflect external changes and physical status after restarts on the next poll.
- Preserve the last known mode for invalid/short replies and use accepted
  HA commands as a temporary fallback.
- Dynamic `assumed_state`: false for fresh readback, true for fallback or
  a temporarily stale cloud response.
- No new endpoints, credentials, or change to C200 control commands.

# Changelog

## 0.10.3 — First public release

- BRISE C200 AirCleaner controls: on/off and Auto, Eco, Turbo, BRISE modes.
- Cloud sensor readings for PM2.5, temperature, humidity, VOC and BRISE air quality.
- Multi-device account support with shared authentication, polling and session recovery.
- Bundled responsive dashboard card with automatic sensor association.
- Changed default fan name to **AirCleaner**, without changing existing unique IDs.
- Added a dashboard screenshot and simplified first-release documentation.
- Fixed Home Assistant hassfest manifest key ordering.
- Power and mode remain explicitly marked as assumed until cloud readback is validated.
