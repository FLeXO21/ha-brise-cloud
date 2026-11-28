# BRISE C200 — engineering handoff for Codex

**Project:** `https://github.com/FLeXO21/ha-brise-cloud` · **Baseline:** v0.10.4 (November 2026) · **Hardware tested by owner:** BRISE C200 AirCleaner, three units connected to one BRISE account.

This is a technical summary of previous ChatGPT-assisted development. It is *not* a substitute for the original APK or network captures. Source provenance and security handling: `docs/CODEX_EVIDENCE_GUIDE.md`. **Do not publish or derive personal account identifiers from raw evidence.**

## Current application layout

| File | Purpose |
|---|---|
| `custom_components/brise_cloud/gsu.py` | Region/account-specific server discovery, restricted to trusted `aethersi.com` HTTPS hosts |
| `custom_components/brise_cloud/api.py` | HTTP transport, Android-compatible login, session renewal, device list/status, commands |
| `custom_components/brise_cloud/__init__.py` | Config entries, one pooled authenticated client per account, multi-device setup, legacy entries |
| `custom_components/brise_cloud/coordinator.py` | Approx. 60-second polling, recovery from transient cloud failures, command serialization, mode readback |
| `custom_components/brise_cloud/air_quality.py` | C200 sensor payload + actual power/preset mode decoder |
| `custom_components/brise_cloud/fan.py` | Home Assistant fan entity, four presets, reported vs fallback state |
| `custom_components/brise_cloud/sensor.py` | PM2.5, temperature, humidity, VOC and BRISE-relative quality sensors |
| `custom_components/brise_cloud/frontend/` | Bundled `custom:brise-c200-card`, auto-discovers multiple devices and related sensors |
| `tests/` | Python protocol/regression tests and Node frontend interaction tests |

## Sources and evidence grades

- **APK static analysis:** Owner-supplied Android BRISE **2.28.5** APKS bundle. Sources included `LoginActivity`, `com.axn.android.common.MyApp$c` (`Z()`, `l()`, `C()`), `DeviceListFragment.initPowerModeCmdMap()` and `com.axn.android.common.e`. Extracted route names, command maps, packet field positions, and login parameter construction.
- **Live decrypted app traffic:** PCAPdroid MITM on **22 November 2026**; documented in earlier `CAPTURE_VERGELIJKING.md` and `CORRECTIE_DEVICE_ID.md` analyses. Confirmed login HTTP envelope, token response, device list, detail status, and different record/command device IDs. Multiple C200 sensor replies were examined. These are historical owner-generated captures and are **not in the public Git repository**.
- **Offline implementation tests:** Verify frame decoders, request format, session concurrency, error recovery and frontend behavior; synthetic mode-byte mutations are **not** independent physical-device observations.
- **Owner's live HA feedback:** Earlier versions had multi-login instability and frontend click issues; v0.10.2 improved usability. v0.10.4 newly adds real status readback; modes other than Eco should still be exercised on physical hardware.

## Discovery and authentication

- Discovery host: `https://gsu.aethersi.com`. GSU uses `/gsu/app/server/rsu/v3/0/{accountId}` (with the APK's public `appKey`) and the site-list fallback `/gsu/app/server/v3`. The selected account region can differ; do **not** hardcode a particular `rsu-*` host. Only allow HTTPS destinations under the vendor's `aethersi.com` domain.
- Login: `POST /spu2/ws/app/auth/login` with fields passed as **URL query parameters** and an **empty body** (not JSON). Captured ordering: `accountId,password,forceLogin,vpc,timeZone,language,version,email,appOs,deviceToken`.
- Normal password login omits `appId`, `oauthType`, `token`. `forceLogin=1`, `vpc=BRS`; `deviceToken` is a stable UUID for the client configuration. Captured headers included `Content-Type: application/x-www-form-urlencoded` and `Content-Length: 0`. Vendor response `status=000.000` with a root `accessToken` indicates success.
- Shared sessions are essential. Three separate Home Assistant entries for one account previously opened competing login sessions and could become unavailable after restarts. Maintain pooled `BriseClient`, token-refresh lock and shared request-sequence handling.
- Some session failures use BRISE statuses `100.002` or `100.005`; see the current client implementation for retry decisions. Never write credentials or full query strings into logs or exception text.

## Device discovery, polling and commands

- Device list: `GET /spu2/ws/app/device/get_list`, parameters `includeSubDomains=1`, `accessToken`; returns devices containing `id`, `deviceKey`, `deviceId`, `modelName`, `nickName`.
- Detail polling: `GET /spu2/ws/app/device/get_detail_status`, parameters `healthData=1`, `deviceKey`, `accessToken`, `cmdRep=1`, `deviceInfo=1`, `taskID` (query placement/order in `api.py`). Regular poll interval: 60 seconds.
- **Identity trap:** list `id` is *not* the command target ID. Verify `deviceInfo.id` and `deviceInfo.deviceKey` correspond to the selected C200 and use `deviceInfo.deviceId` when sending commands. `deviceInfo.isOnline` describes cloud connectivity, **not power**.
- Commands: `POST /spu2/ws/app/machine/command`, `waitRsp=1`, JSON string in the `cmd` **query parameter**, `deviceId` is the real command ID. C200 command frame: `{"VID":"1011","IID":"00","CW":"<one-byte sequence as two hex digits><mode command>"}`.

| Mode | Hex command suffix |
|---|---|
| Off / `Uit` | `F1200100` |
| Auto | `F1200101` |
| Eco | `F1200102` |
| Turbo | `F1200103` |
| BRISE | `F1200104` |

## C200 ordinary status payload (`cmdRep.CW`)

Only parse when `cmdRep.VID == "1011"`, `cmdRep.IID == "00"`, and the full data frame starts with **1-byte task sequence + `F0 01 25 F0 F2 00`**. Short command ACKs are different frames. Indices below are **zero-based bytes of the decoded complete CW**, including the leading sequence byte.

| Content | Byte(s) | Basis |
|---|---:|---|
| PM2.5 (`µg/m³`) | 7–8 | APK `MyApp$c.Z()` / `l(1,2)`; matching captures |
| VOC baseline | 9–10 | APK `l(3,2)` |
| VOC raw | 11–12 | APK `l(5,2)` |
| Packed PM2.5/VOC/quality levels | 13 | APK `l(7,1)` |
| Temperature (`°C`) | 15 | APK `l(9,1)` |
| Relative humidity (`%`) | 16 | APK `l(10,1)` |
| **Power / active preset mode** | **23** | APK `MyApp$c.Z()` / `l(17,1)` / `MyApp$c.C()` |

Mode byte: `00=Off`, `01=Auto`, `02=Eco`, `03=Turbo`, `04=BRISE`. The byte offset comes from the APK's `l(start,count)` helper: `7 + (17 - 1) = 23`. **Three earlier real C200 frames had `02` (Eco)**; the other four values are mapped from APK logic and exercised by synthetic fixtures, not claimed to be independently captured live.

A safe, anonymized regression fixture is already in `tests/test_power_mode_readback.py`. Use that instead of attaching original HTTP capture URLs. `parse_c200_power_mode()` must return `None` for unknown/malformed values rather than claiming Off. Do not treat vendor-relative VOC/air-quality classes as physical ppm/ppb or standardized AQI.

## State and recovery behavior

- On an accepted HA command, temporarily show that command until a fresh valid poll reports actual mode; other software or physical control should be visible after the next successful poll.
- On startup with valid mode data, expose reported state; without it, UI may temporarily assume Off, but **must indicate this is an assumption**.
- A transient poll failure should not freeze the fan/card. Coordinator retains recent sensor data for a limited recovery window (see `coordinator.py`), marks it stale, and retries; auth errors must not be hidden.
- Dashboard card is `type: custom:brise-c200-card`. Without `entity`, it displays all discovered C200s; with `entity: fan.some_id`, it displays one and resolves sensors by HA device registry.
- Critical frontend regression: replacing the button DOM on every HA state update caused lost mouse/touch click-release events. Preserve click targets, update only text/style, and do not disable controls on merely unknown state.

## Open follow-ups and research directions

1. **Validate all five reported C200 modes on physical hardware**, including Off after reboot, BRISE-app-initiated changes, and cloud polling lag; document captured *sanitized* CW bytes and timestamps.
2. Check multi-device behavior when one unit is offline and the other two are online; avoid removing a previously known device due to a partial cloud list.
3. Investigate other meaningful C200 status fields only with APK disassembly + packet evidence; avoid speculative entity semantics.
4. Keep per-account session management, UUID stability, CI, HACS compliance and non-destructive entity IDs.
5. New source captures/firmware revisions should be sanitized, documented and reflected in tests. No upload or commit of real credentials, proprietary APK binary, or raw user traces to the public repo.
