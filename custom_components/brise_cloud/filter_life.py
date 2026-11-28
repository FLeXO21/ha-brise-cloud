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
    """Read filter percentages from a validated F092 reply."""
    data = _filter_data(response)
    if data is None:
        return C200FilterLife(None, None)
    pre_filter = _filter_percentage(data, 1)
    first_part = _filter_percentage(data, 2)
    second_part = _filter_percentage(data, 3)
    main_filter = (
        min(first_part, second_part)
        if first_part is not None and second_part is not None
        else None
    )
    return C200FilterLife(pre_filter, main_filter)


def filter_reset_parameters(response: dict, *, pre_filter: bool) -> dict[str, int] | None:
    """Match the Android reset request using the currently installed filter."""
    data = _filter_data(response)
    if data is None:
        return None
    type_key = "preFilterType" if pre_filter else "filterType"
    filter_type = data.get(type_key)
    if type(filter_type) is not int or not 0 <= filter_type <= (1 if pre_filter else 2):
        return None
    if pre_filter:
        percent = _filter_percentage(data, 1)
        return {"filterType": filter_type, "filterPercent": percent} if percent is not None else None

    part_a = _filter_life(data, 2)
    part_b = _filter_life(data, 3)
    if part_a is None or part_b is None:
        return None
    remaining_a, default_a = part_a
    remaining_b, default_b = part_b
    # The APK selects the lower unrounded fraction, preferring part 2 on a tie.
    kind = 2 if remaining_a * default_b <= remaining_b * default_a else 3
    remaining, default = part_a if kind == 2 else part_b
    return {
        "filterType": filter_type,
        "filterKind": kind,
        "filterPercent": _percentage(remaining, default),
    }


def _filter_data(response: dict) -> dict | None:
    reply = response.get("cmdRep")
    if not isinstance(reply, dict):
        return None
    if str(reply.get("VID")) != C200_VID or str(reply.get("IID")) != C200_IID:
        return None
    cw = reply.get("CW")
    if not isinstance(cw, str):
        return None
    try:
        frame = bytes.fromhex(cw)
    except ValueError:
        return None
    if frame[1:7] != bytes.fromhex("F00109F09200"):
        return None

    data = response.get("handleData")
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except (ValueError, RecursionError):
            return None
    return data if isinstance(data, dict) else None


def _filter_percentage(data: dict, index: int) -> int | None:
    life = _filter_life(data, index)
    return _percentage(*life) if life is not None else None


def _filter_life(data: dict, index: int) -> tuple[int, int] | None:
    remaining = data.get(f"filter{index}Life")
    default = data.get(f"filter{index}LifeDefault")
    if type(remaining) is not int or type(default) is not int:
        return None
    if remaining < 0 or default <= 0:
        return None
    return remaining, default


def _percentage(remaining: int, default: int) -> int:
    # The app rounds up and caps at 100%. Use integer arithmetic.
    return min(100, (100 * remaining + default - 1) // default)
