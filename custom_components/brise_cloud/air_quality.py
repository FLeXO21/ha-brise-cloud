"""Decode a BRISE C200 purifier state response.

Source: BRISE Android 2.28.5, MyApp$c.Z() and MyApp$c.l(index, length),
validated against three owner-provided, TLS-decrypted C200 responses.

Only the field locations are taken from the app. Do not treat the sensor's
raw VOC values as ppb, ppm, or an official indoor AQI.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class C200AirQuality:
    pm25: int
    temperature: int
    humidity: int
    voc_level: int
    air_quality_level: int
    pm25_level: int
    voc_raw: int
    voc_baseline: int


def parse_c200_air_quality(response: dict[str, Any] | None) -> C200AirQuality | None:
    """Return decoded measurements, or None if the response is not C200 state.

    Wire format: one-byte task sequence + F0 01 25 F0 F2 00 + sensor payload.
    Android's MyApp$c.l(start, count) reads hex beginning at character offset
    ``14 + (start - 1) * 2``. Equivalently: byte index ``7 + start - 1``.

    See MyApp$c.Z():
      l(1,2)=PM2.5, l(3,2)=VOC baseline, l(5,2)=VOC raw,
      l(7,1)=PM2.5/VOC/air-quality levels,
      l(9,1)=temperature, l(10,1)=relative humidity.
    """
    data = _c200_status_payload(response, 17)
    if data is None:
        return None

    def field(start: int, length: int) -> int:
        pos = start + 6
        return int.from_bytes(data[pos:pos + length], "big")

    pm25 = field(1, 2)
    voc_baseline = field(3, 2)
    voc_raw = field(5, 2)
    levels = field(7, 1)
    temperature = field(9, 1)
    humidity = field(10, 1)

    # These are validity checks, not attempts to reinterpret an undocumented
    # sensor error sentinel. Only publish plausible measurements.
    if pm25 == 65535 or temperature > 100 or humidity > 100:
        return None
    pm25_level = levels & 0x03
    voc_level = (levels & 0x0C) >> 2
    quality_level = levels >> 4
    # Android clamps quality level to 3 when PM2.5 exceeds 255.
    if pm25 > 255:
        pm25_level = 3
        quality_level = 3
    if quality_level > 3:
        return None

    return C200AirQuality(
        pm25=pm25,
        temperature=temperature,
        humidity=humidity,
        voc_level=voc_level,
        air_quality_level=quality_level,
        pm25_level=pm25_level,
        voc_raw=voc_raw,
        voc_baseline=voc_baseline,
    )


# BRISE Android 2.28.5: MyApp$c.Z() calls l(17, 1) to obtain the
# current power/operating mode. l() uses the one-based payload offset, so
# the field is at CW byte 7 + (17 - 1) = 23 (zero-based).
# MyApp$c.C() maps the C200 values to OFF/AUTO/ECO/TURBO/BRISE.
C200_POWER_MODES = {
    0: "Uit",
    1: "Auto",
    2: "Eco",
    3: "Turbo",
    4: "BRISE",
}


def parse_c200_power_mode(response: dict[str, Any] | None) -> str | None:
    """Decode *reported* C200 mode from the existing sensor-status poll.

    Return None for an ACK, other device/protocol, malformed packet, or
    unknown mode. Unknown values must not be mistaken for OFF.
    """
    payload = _c200_status_payload(response, 24)
    return C200_POWER_MODES.get(payload[23]) if payload is not None else None


@dataclass(frozen=True)
class C200Settings:
    child_lock: bool
    beep: bool
    led_brightness: int | None
    led: bool | None


def parse_c200_settings(response: dict[str, Any] | None) -> C200Settings | None:
    """Read C200 settings from MyApp$c.Z() payload fields 33 and 34."""
    payload = _c200_status_payload(response, 41)
    if payload is None:
        return None
    flags, brightness = payload[39:41]
    # MyApp$c.Z() maps bits 4–5 to Normal, Dark, Off, or Unknown.
    led_mode = (flags >> 4) & 0x03
    return C200Settings(
        child_lock=bool(flags & 0x02),
        beep=bool(flags & 0x04),
        led_brightness=brightness if brightness <= 100 else None,
        led=led_mode < 2 if led_mode < 3 else None,
    )


def _c200_status_payload(response: dict[str, Any] | None, min_length: int) -> bytes | None:
    if not isinstance(response, dict):
        return None
    rep = response.get("cmdRep")
    if not isinstance(rep, dict):
        return None
    if str(rep.get("VID", "")) != "1011" or str(rep.get("IID", "")) != "00":
        return None
    cw = rep.get("CW")
    if not isinstance(cw, str) or len(cw) % 2 or len(cw) < min_length * 2:
        return None
    try:
        payload = bytes.fromhex(cw)
    except ValueError:
        return None
    if len(payload) < min_length or payload[1:7] != bytes.fromhex("F00125F0F200"):
        return None
    return payload
