# C200 mode readback from the ordinary status poll

The C200 operating mode is available in the same `GET /spu2/ws/app/device/get_detail_status`
`cmdRep.CW` frame that provides PM2.5, temperature and humidity. A separate
HTTP query is not needed.

## Android app evidence

In the BRISE 2.28.5 Android app, the C200 decoder `com.axn.android.common.MyApp$c.Z()`
uses `l(17,1)` to read the mode byte, then calls `MyApp$c.C()` to map the
byte to the app's mode enum. The `l(start,count)` helper uses a seven-byte
prefix and one-based indices. Consequently the mode is at zero-based
byte index `7 + (17 - 1) = 23` of `cmdRep.CW`.

C200's `MyApp$c.C()` cases decode the values as:

| Hex | Mode |
| --- | --- |
| `00` | Off |
| `01` | Auto |
| `02` | Eco |
| `03` | Turbo |
| `04` | BRISE |

The existing air-quality decoder extracts PM2.5 from bytes 7-8,
temperature from byte 15 and humidity from byte 16. The protocol frame
starts with a per-request sequence byte followed by `F0 01 25 F0 F2 00`.

Three anonymized C200 status frames captured earlier contained `02` at
byte index 23. Their sensor values were consistent with the app decoder.
The other values are mapped based on the actual APK code, rather than
claimed to be separately captured live.

## Safety and state strategy

Only full C200 sensor-state replies with VID `1011`, IID `00` and the
expected header are parsed. A short ACK, an unrecognized byte or a malformed
frame does not imply that the purifier is off. The integration keeps the last
known mode and flags stale/assumed readback; on a fresh HA startup without
valid data the off state is only an assumption. A successful outgoing mode
command temporarily takes precedence until a valid fresh status reply.

No credentials, access tokens or device IDs are needed for the parser.
