# Changelog

## v0.10.7 — C200 beeper and LED switches

- Turn the beeper and LED lights on or off from the C200 device page.
- Read the switch state from the normal C200 status poll and refresh it after
  the device acknowledges a command. Existing sensor entities retain their IDs.
- The commands are based on the Android app and tested with simulated
  responses. Physical-device confirmation is pending.

## v0.10.6 — C200 filter reset buttons

- Add separate pre-filter and main-filter reset buttons on the C200 device page.
- Read the installed filter data before a reset and refresh the reported filter
  life after the cloud confirms it.
- The Android app's integrated reset endpoints have offline test coverage.
  Physical-device confirmation is pending. Firmware that requires the legacy
  reset flow still needs the Android app.

## v0.10.5 — C200 settings, filter life and dashboard VOC

- Add read-only C200 entities for child lock, beeper and LED brightness.
- Add remaining pre-filter and main-filter life sensors. Filter data is polled
  separately, so a failed filter request leaves fan and air-quality updates
  available. The filter query has been tested with simulated responses and
  still needs confirmation on a physical C200.
- Show the BRISE VOC level (0–3) next to PM2.5, temperature and humidity on
  the bundled dashboard card.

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

## 0.10.3 — First public release

- BRISE C200 AirCleaner controls: on/off and Auto, Eco, Turbo, BRISE modes.
- Cloud sensor readings for PM2.5, temperature, humidity, VOC and BRISE air quality.
- Multi-device account support with shared authentication, polling and session recovery.
- Bundled responsive dashboard card with automatic sensor association.
- Changed default fan name to **AirCleaner**, without changing existing unique IDs.
- Added a dashboard screenshot and simplified first-release documentation.
- Fixed Home Assistant hassfest manifest key ordering.
- Power and mode remain explicitly marked as assumed until cloud readback is validated.
