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

## Tests before a PR or release

```bash
python -m pip install aiohttp yarl pytest pytest-asyncio
python -m pytest -q tests
node --check custom_components/brise_cloud/frontend/brise-c200-card.js
node tests/test_frontend_card.cjs
node tests/test_frontend_interaction.cjs
```

Keep CI green (`Offline protocol tests`, `HACS validation`, `hassfest validation`). Add regression tests for changes in protocol, token reuse, device identity, startup recovery, real mode readback, or UI events.

## HACS release workflow

A completed user-facing feature includes a stable GitHub release by default. Work in progress, documentation-only changes, and requests for a draft or local-only changes do not trigger a release. The user's instructions for the current task take precedence.

1. Check the latest stable GitHub release, existing version tags, and the integration manifest. Use the next unused patch version by default, for example `0.10.5` → `0.10.6`. Use a different version when the user specifies one.
2. Update `custom_components/brise_cloud/manifest.json` and add a matching entry to `CHANGELOG.md`. Include user-visible changes and any limitations established during testing.
3. Run the checks above. Commit the feature and release changes to `main` using the repository's normal review and push process. Verify that the release commit is on GitHub `main` and its required checks have passed.
4. Create and push the matching `vX.Y.Z` tag on that commit. Publish a stable GitHub release from that tag using the changelog entry as the release notes: `gh release create vX.Y.Z --verify-tag --title "BRISE Cloud vX.Y.Z" --notes-file <file> --latest`. When retrying, check whether the tag or release already exists and reuse it if it matches. Keep existing release tags intact.
5. Confirm through GitHub that the release is public and is the latest stable release. Report the version, release link, and test results. If publication is blocked, report the specific blocker and whether the tag was pushed.

Use the configured GitHub connection. Publishing through `gh` requires the cloud environment to reach `api.github.com` and the GitHub identity to have repository Contents write permission. Keep credentials out of commands, logs, and repository files.
