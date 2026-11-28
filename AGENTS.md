# BRISE Cloud — instructions for Codex

You are working on the unofficial Home Assistant BRISE C200 AirCleaner integration in `FLeXO21/ha-brise-cloud`.

## Read first

1. `docs/CODEX_HANDOFF.md` — validated cloud protocol, APK findings, implementation history, and outstanding tests.
2. `docs/C200_MODE_READBACK.md` — power/mode decoding from the standard sensor reply.
3. `docs/CODEX_EVIDENCE_GUIDE.md` — which research materials exist and how to handle raw APK/PCAP evidence safely.
4. Current implementation and tests in `custom_components/brise_cloud/` and `tests/`. **Working code and regression tests take precedence over historical notes** when describing current behavior.

## Non-negotiable working rules

- Limit verified support to **BRISE C200**. Other BRISE products in the Android app are *not* proven compatible.
- Preserve existing config-entry IDs, unique entity IDs, user-renamed entities, and three-device installations unless a migration is explicitly requested and tested.
- One BRISE account must share **one** authenticated `BriseClient`/device token/login lock across multiple C200s. Avoid competing `forceLogin=1` sessions.
- Never confuse `device/get_list.id` with `deviceInfo.deviceId` used for commands. Validate the corresponding `deviceKey`/record ID first.
- Never treat `deviceInfo.isOnline` as the power state. Use validated `cmdRep.CW` mode readback; unknown/malformed status is not Off.
- Never make a fan command look successful unless the server accepted it. Serialize commands and keep transient errors recoverable.
- Do not rebuild interactive dashboard controls on every state update; preserve DOM elements and update their values/styles.
- Follow Home Assistant's current integration APIs. Keep `manifest.json` sorted as required by `hassfest`, and keep HACS checks passing.
- Do not log or commit BRISE passwords, access tokens, device keys/IDs, account names, full captures, decompiled proprietary APK files, HA `.storage`, or real HTTP request URLs containing credentials.
- The vendor API is undocumented. Separate evidence derived from live decrypted captures, APK static analysis, synthetic tests, and speculation. Do not claim physical-device validation that has not happened.

## Tests before a PR

```bash
python -m pip install aiohttp yarl pytest pytest-asyncio
python -m pytest -q tests
node --check custom_components/brise_cloud/frontend/brise-c200-card.js
node tests/test_frontend_card.cjs
node tests/test_frontend_interaction.cjs
```

Keep CI green (`Offline protocol tests`, `HACS validation`, `hassfest validation`). Add regression tests for changes in protocol, token reuse, device identity, startup recovery, real mode readback, or UI events. Prefer small PRs reviewed before release; do not publish a release unless instructed.
