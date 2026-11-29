"""Offline tests for shared BRISE session, concurrent auth and device isolation."""
import asyncio
import importlib.util
import json
from pathlib import Path
import sys
import types
from unittest.mock import AsyncMock

import pytest

SRC = Path(__file__).resolve().parents[1] / "custom_components" / "brise_cloud"


def load_isolated():
    pkg = types.ModuleType("isolated_brise")
    pkg.__path__ = [str(SRC)]
    sys.modules[pkg.__name__] = pkg
    for name in ("const", "api"):
        spec = importlib.util.spec_from_file_location(f"isolated_brise.{name}", SRC / (name + ".py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
    return sys.modules["isolated_brise.api"]


@pytest.mark.asyncio
async def test_concurrent_device_polls_only_login_once():
    api = load_isolated()
    account = api.BriseClient(
        object(), base_url="https://rsu-12.aethersi.com", account_id="test@example.com",
        password="dummy", client_token="stable-uuid",
    )
    login_count = 0
    tokens = []

    async def simulate(method, path, params):
        nonlocal login_count
        if path.endswith("/login"):
            login_count += 1
            await asyncio.sleep(0.02)
            assert params["deviceToken"] == "stable-uuid"
            return {"status": "000.000", "accessToken": "one_token"}
        if path.endswith("/get_detail_status"):
            tokens.append(params["accessToken"])
            return {"status": "000.000", "deviceInfo": {
                "id": params["deviceKey"], "deviceKey": params["deviceKey"],
                "deviceId": "hardware-" + params["deviceKey"],
            }}
        assert False, path

    account._request = simulate
    clients = [api.BriseDeviceClient(account, str(n), str(n)) for n in range(3)]
    await asyncio.gather(*(c.get_detail_status() for c in clients))
    assert login_count == 1
    assert len(tokens) == 3 and set(tokens) == {"one_token"}
    for n, client in enumerate(clients):
        assert client.command_device_id == f"hardware-{n}"
    assert account._task_id == 3


@pytest.mark.asyncio
async def test_concurrent_revoked_token_refreshes_once():
    api = load_isolated()
    account = api.BriseClient(
        object(), base_url="https://rsu-12.aethersi.com", account_id="a",
        password="secret", client_token="uuid",
    )
    account.access_token = "expired"
    logins = 0

    async def simulate(method, path, params):
        nonlocal logins
        if path.endswith("/login"):
            logins += 1
            await asyncio.sleep(0.01)
            return {"accessToken": "fresh", "status": "000.000"}
        if params["accessToken"] == "expired":
            raise api.BriseAuthError("expired")
        return {"status": "000.000", "data": []}

    account._request = simulate
    await asyncio.gather(*(account.get_devices() for _ in range(6)))
    assert logins == 1
    assert account.access_token == "fresh"


@pytest.mark.asyncio
async def test_device_id_from_verified_status_not_record_id():
    api = load_isolated()
    account = api.BriseClient(
        object(), base_url="https://rsu-12.aethersi.com", account_id="a",
        password="secret", client_token="uuid",
    )
    account.get_detail_status = AsyncMock(return_value={"deviceInfo": {
        "id": "record", "deviceKey": "key", "deviceId": "actual-machine"},
    })
    account.set_mode = AsyncMock(return_value={"status": "000.000"})
    dev = api.BriseDeviceClient(account, "record", "key")
    await dev.get_detail_status()
    await dev.set_mode("Turbo", reported_vid="1011")
    assert account.set_mode.await_args.kwargs["command_device_id"] == "actual-machine"
    assert account.get_detail_status.await_args.args == ("key",)


@pytest.mark.asyncio
async def test_mismatch_device_id_rejected():
    api = load_isolated()
    account = api.BriseClient(
        object(), base_url="https://rsu-12.aethersi.com", account_id="a",
        password="secret", client_token="uuid",
    )
    account.get_detail_status = AsyncMock(return_value={"deviceInfo": {
        "id": "wrong", "deviceKey": "key", "deviceId": "actual-machine"},
    })
    dev = api.BriseDeviceClient(account, "record", "key")
    with pytest.raises(api.BriseError, match="komt niet overeen"):
        await dev.get_detail_status()
    assert dev.command_device_id is None


def test_login_query_order_and_encoding():
    api = load_isolated()
    encoded = api.android_query_parameters({"accountId": "name@example.com", "password": "a b&c"})
    assert encoded == "accountId=name%40example.com&password=a%20b%26c"


def test_only_vendor_https_servers():
    api = load_isolated()
    assert api.validate_base_url("https://rsu-12.aethersi.com") == "https://rsu-12.aethersi.com"
    with pytest.raises(ValueError):
        api.validate_base_url("https://example.com")


@pytest.mark.asyncio
async def test_filter_reads_use_verified_target_and_shared_account():
    api = load_isolated()
    account = api.BriseClient(
        object(), base_url="https://rsu-12.aethersi.com", account_id="a",
        password="secret", client_token="uuid",
    )
    account.access_token = "existing-session"
    account._request = AsyncMock()
    account.get_detail_status = AsyncMock(return_value={"deviceInfo": {
        "id": "record", "deviceKey": "key", "deviceId": "actual-machine",
    }})
    device = api.BriseDeviceClient(account, "record", "key")
    with pytest.raises(api.BriseError):
        await device.get_filter_status()
    account._request.assert_not_awaited()

    await device.get_detail_status()
    await device.get_filter_status()
    method, path, params = account._request.await_args.args
    assert (method, path) == ("POST", "/spu2/ws/app/machine/command")
    assert json.loads(params["cmd"]) == {"VID": "1011", "IID": "00", "CW": "01F00002F092"}
    assert {key: value for key, value in params.items() if key != "cmd"} == {
        "waitRsp": "1", "accessToken": "existing-session",
        "deviceId": "actual-machine", "handle": "1",
    }
    await device.set_mode("Eco", reported_vid="1011")
    method, path, params = account._request.await_args.args
    assert (method, path) == ("POST", "/spu2/ws/app/machine/command")
    assert json.loads(params["cmd"]) == {"VID": "1011", "IID": "00", "CW": "02F1200102"}
    assert list(params) == ["waitRsp", "cmd", "accessToken", "deviceId"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("pre_filter", "endpoint", "expected"),
    [
        (True, "reset_pre_filter_life", {"filterType": 1, "filterPercent": 67}),
        (False, "reset_main_filter_life", {"filterType": 2, "filterKind": 3, "filterPercent": 51}),
    ],
)
async def test_filter_reset_uses_installed_filter_and_current_life(pre_filter, endpoint, expected):
    api = load_isolated()
    account = api.BriseClient(
        object(), base_url="https://rsu-12.aethersi.com", account_id="a", password="dummy",
    )
    account.access_token = "fixture"
    status = {
        "status": "000.000",
        "cmdRep": {"VID": "1011", "IID": "00", "CW": "01F00109F09200000000000000"},
        "handleData": json.dumps({
            "preFilterType": 1, "filterType": 2,
            "filter1Life": 2, "filter1LifeDefault": 3,
            "filter2Life": 509, "filter2LifeDefault": 1000,
            "filter3Life": 501, "filter3LifeDefault": 1000,
        }),
    }
    accepted = {"status": "000.000", "result": "fixture"}
    account._request = AsyncMock(side_effect=[status, accepted, status, {"status": "000.000"}, {}])
    account.get_detail_status = AsyncMock(return_value={
        "deviceInfo": {"id": "record", "deviceKey": "key", "deviceId": "hardware"},
    })
    device = api.BriseDeviceClient(account, "record", "key")
    with pytest.raises(api.BriseError, match="deviceId"):
        await device.reset_filter(pre_filter=pre_filter)
    account._request.assert_not_awaited()
    await device.get_detail_status()

    await device.reset_filter(pre_filter=pre_filter)
    read, reset = account._request.await_args_list
    assert read.args[1] == "/spu2/ws/app/machine/command"
    assert read.args[2]["deviceId"] == "hardware"
    assert reset.args == (
        "POST", f"/spu2/ws/app/machine/{endpoint}",
        {"accessToken": "fixture", "deviceId": "hardware", **expected},
    )

    with pytest.raises(api.BriseError, match="niet bevestigd"):
        await device.reset_filter(pre_filter=pre_filter)
    with pytest.raises(api.BriseError, match="filtertype"):
        await device.reset_filter(pre_filter=pre_filter)
    assert account._request.await_args.args[1] == "/spu2/ws/app/machine/command"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("setting", "enabled", "suffix"),
    [
        ("beep", False, "F1720100"),
        ("beep", True, "F1720101"),
        ("led", False, "F1750100"),
        ("led", True, "F1750101"),
    ],
)
async def test_setting_commands_require_verified_device_and_success_ack(setting, enabled, suffix):
    api = load_isolated()
    account = api.BriseClient(
        object(), base_url="https://rsu-12.aethersi.com", account_id="a", password="dummy",
    )
    account.access_token = "fixture"
    accepted = {"status": "000.000", "cmdRep": {"VID": "1011", "IID": "00", "CW": "01F1010100"}}
    refused = {**accepted, "cmdRep": {**accepted["cmdRep"], "CW": "02F10101FE"}}
    account._request = AsyncMock(side_effect=[accepted, refused, {"status": "000.000"}])
    account.get_detail_status = AsyncMock(return_value={
        "deviceInfo": {"id": "record", "deviceKey": "key", "deviceId": "hardware"},
    })
    device = api.BriseDeviceClient(account, "record", "key")
    with pytest.raises(api.BriseError, match="deviceId"):
        await device.set_setting(setting, enabled)
    account._request.assert_not_awaited()
    await device.get_detail_status()

    await device.set_setting(setting, enabled)
    method, path, parameters = account._request.await_args.args
    assert (method, path) == ("POST", "/spu2/ws/app/machine/command")
    assert json.loads(parameters["cmd"]) == {"VID": "1011", "IID": "00", "CW": "01" + suffix}
    assert {key: value for key, value in parameters.items() if key != "cmd"} == {
        "waitRsp": "1", "accessToken": "fixture", "deviceId": "hardware",
    }
    with pytest.raises(api.BriseError, match="niet bevestigd"):
        await device.set_setting(setting, enabled)
    with pytest.raises(api.BriseError, match="niet bevestigd"):
        await device.set_setting(setting, enabled)
