"""Decode the filter reply described by BRISE Android 2.28.5."""
from __future__ import annotations

import json
from dataclasses import dataclass

from .const import C200_IID, C200_VID


@dataclass(frozen=True)
class C200FilterLife:
    pre_filter: int | None
    main_filter: int | None


def parse_c200_filter_life(response: dict) -> C200FilterLife:
    """Validate the F092 reply before reading percentages from handleData."""
    unavailable = C200FilterLife(None, None)
    reply = response.get("cmdRep")
    if not isinstance(reply, dict):
        return unavailable
    if str(reply.get("VID")) != C200_VID or str(reply.get("IID")) != C200_IID:
        return unavailable
    cw = reply.get("CW")
    if not isinstance(cw, str):
        return unavailable
    try:
        frame = bytes.fromhex(cw)
    except ValueError:
        return unavailable
    if frame[1:7] != bytes.fromhex("F00109F09200"):
        return unavailable

    data = response.get("handleData")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except (ValueError, RecursionError):
            return unavailable
    if not isinstance(data, dict):
        return unavailable

    pre_filter = _filter_percentage(data, 1)
    first_part = _filter_percentage(data, 2)
    second_part = _filter_percentage(data, 3)
    main_filter = (
        min(first_part, second_part)
        if first_part is not None and second_part is not None
        else None
    )
    return C200FilterLife(pre_filter, main_filter)


def _filter_percentage(data: dict, index: int) -> int | None:
    remaining = data.get(f"filter{index}Life")
    default = data.get(f"filter{index}LifeDefault")
    if type(remaining) is not int or type(default) is not int:
        return None
    if remaining < 0 or default <= 0:
        return None
    # The app rounds up and caps at 100%. Use integer arithmetic.
    return min(100, (100 * remaining + default - 1) // default)
