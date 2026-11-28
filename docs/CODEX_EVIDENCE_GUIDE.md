# BRISE research evidence: provenance and safe private access

This repository deliberately contains **sanitized descriptions and tests**, **not** the owner's original proprietary Android APK or raw Wireshark/PCAPdroid data.

## Original evidence found in the previous research workspace

- `BRISE_2.28.5_apkcube.apks` — supplied original multi-split BRISE Android package (APK **2.28.5**), ~199 MB. Decompiled/Dalvik analysis yielded endpoint names, command constants and the C200 decoder. Preserve as private reference material; do not commit or redistribute in this public integration repo.
- `PCAPdroid_22_nov_08_45_25.pcapng`, `PCAPdroid_22_nov_08_59_29.pcapng`, `PCAPdroid_22_nov_09_06_02.pcapng`, `PCAPdroid_22_nov_09_29_15.pcapng`, `PCAPdroid_22_nov_09_33_22.pcapng`, `PCAPdroid_22_nov_09_37_30.pcapng` — November 22, 2026 PCAPdroid captures, some recorded with the test MITM APK and decrypted Android HTTPS traffic.
- `brise_android.pcap`, `brise_android_v2.pcap`, `brise_homeassistant.pcap`, `brise_homeassistant_v2.pcap` — additional Android/HA comparison packet captures.
- Historical working notes from the earlier local analysis: `BRISE_C200_protocolanalyse.md` (initial **static** APK findings), `APK_LOGIN_AUDIT.md`, `CAPTURE_VERGELIJKING.md` (actual decrypted HTTP login comparison), `CORRECTIE_DEVICE_ID.md` (distinguishes `id` vs `deviceId`). Note that early reports contain superseded hypotheses: the code and **later live-capture evidence** correct them.
- Original mode evidence and a sanitized C200 sample frame are summarized in the public repository at `docs/C200_MODE_READBACK.md` and `tests/test_power_mode_readback.py`.

These file names refer to original owner-provided material in the earlier ChatGPT workspace. **They are not automatically present in Codex's cloud workspace**, and the GitHub repository does not contain them.

## Best practice to get them into Codex

1. **Default: no raw packet files required.** Start with `AGENTS.md`, `docs/CODEX_HANDOFF.md`, current code and regression tests; they contain sufficient information for most features and bug fixes.
2. **When reverse engineering again:** Use a private workspace or one task's private file attachments to provide the exact APK/PCAP files to Codex, if the selected Codex interface supports file attachment. Otherwise use a private local working folder in Codex CLI/desktop; keep it outside the public repository.
3. **For sharing protocol examples:** Extract only the relevant `cmdRep.CW` bytes (without `accessToken`, password, account ID, `deviceKey`, `deviceId`, hosts, MAC addresses, IP addresses or personal metadata); test the sanitized example for equivalent decoder output before sharing.
4. **Never commit raw captures, sessions, account-specific URLs or decoded JSON responses** without reviewing and redacting them. Redact HTTP headers such as `Authorization`, `Cookie`, `Set-Cookie`; login credentials may be embedded in the **query string**, not merely in headers/body.
5. Avoid exposing the test/re-signed APK and MITM certificate material as public repo assets. Keep any TLS interception limited to devices/accounts you own and control.

## What Codex should do when evidence is unavailable

- Read the project docs and current source. Identify the precise unresolved protocol question.
- Mark conclusions as **APK-derived**, **live-capture confirmed**, **synthetic regression tested**, or **not yet verified**. Never fabricate a packet capture or claim to have inspected the proprietary APK when it was not provided to that Codex task.
- Request only the minimally relevant, sanitized request/response or test fixture, never the entire sensitive capture by default.
