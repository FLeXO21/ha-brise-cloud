"""Tests transient cloud failures and command-state consistency."""
import importlib.util
import json
from pathlib import Path
import sys
import types
from unittest.mock import AsyncMock

import pytest

SRC = Path(__file__).resolve().parents[1] / "custom_components" / "brise_cloud"


class UpdateFailed(Exception):
    pass

class ConfigEntryAuthFailed(Exception):
    pass

class HomeAssistantError(Exception):
    pass


class FakeDataUpdateCoordinator:
    @classmethod
    def __class_getitem__(cls, item):
        return cls
    def __init__(self, hass, logger, name, update_interval, config_entry):
        self.data = None
        self.last_update_success = True
        self.notifications = 0
    def async_update_listeners(self):
        self.notifications += 1
    async def async_request_refresh(self):
        pass


def load_coordinator():
    pkg = types.ModuleType("coordinator_isolated")
    pkg.__path__ = [str(SRC)]
    sys.modules[pkg.__name__] = pkg
    for name in ("const", "api"):
        spec = importlib.util.spec_from_file_location(f"coordinator_isolated.{name}", SRC / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    sys.modules['homeassistant'] = types.ModuleType('homeassistant')
    for name, values in {
        'homeassistant.config_entries': {'ConfigEntry': object},
        'homeassistant.core': {'HomeAssistant': object},
        'homeassistant.exceptions': {'ConfigEntryAuthFailed': ConfigEntryAuthFailed, 'HomeAssistantError': HomeAssistantError},
        'homeassistant.helpers': {},
        'homeassistant.helpers.update_coordinator': {'DataUpdateCoordinator': FakeDataUpdateCoordinator, 'UpdateFailed': UpdateFailed},
    }.items():
        module = types.ModuleType(name)
        for k, v in values.items():
            setattr(module, k, v)
        sys.modules[name] = module
    spec = importlib.util.spec_from_file_location('coordinator_isolated.coordinator', SRC / 'coordinator.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, sys.modules['coordinator_isolated.api']


@pytest.mark.asyncio
async def test_two_temporary_cloud_errors_keep_recent_status_but_third_marks_unavailable():
    mod, api = load_coordinator()
    result = {'status': '000.000', 'cmdRep': {'VID': '1011', 'IID': '00'}}
    client = types.SimpleNamespace(get_detail_status=AsyncMock(side_effect=[
        result, api.BriseError('offline'), api.BriseError('offline'), api.BriseError('offline')
    ]))
    entry = types.SimpleNamespace(entry_id='e1', data={'device_id':'id'})
    coordinator = mod.BriseCoordinator(object(), client, entry)
    coordinator.data = await coordinator._async_update_data()
    assert coordinator.stale is False
    for _ in range(2):
        assert await coordinator._async_update_data() == result
        assert coordinator.stale
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    assert coordinator.stale is False


@pytest.mark.asyncio
async def test_auth_failure_is_never_hidden_by_stale_data():
    mod, api = load_coordinator()
    client = types.SimpleNamespace(get_detail_status=AsyncMock(side_effect=api.BriseAuthError('revoked')))
    entry = types.SimpleNamespace(entry_id='e1', data={'device_id':'id'})
    coordinator = mod.BriseCoordinator(object(), client, entry)
    coordinator.data = {'status':'000.000','cmdRep': {'VID':'1011'}}
    coordinator._last_good_time = __import__('time').monotonic()
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


@pytest.mark.asyncio
async def test_rejected_mode_command_does_not_change_assumed_state():
    mod, api = load_coordinator()
    client = types.SimpleNamespace(set_mode=AsyncMock(side_effect=api.BriseError('rejected')))
    entry = types.SimpleNamespace(entry_id='e1',data={'device_id':'id'})
    coordinator = mod.BriseCoordinator(object(), client, entry)
    coordinator.confirmed_vid = '1011'
    with pytest.raises(HomeAssistantError):
        await coordinator.async_set_mode('Turbo')
    assert coordinator.last_command_mode is None
    assert coordinator.last_on_mode == 'Auto'


@pytest.mark.asyncio
async def test_device_readback_recovers_mode_after_restart_and_external_change():
    mod, api = load_coordinator()
    base=bytes.fromhex('0AF00125F0F20000069B489969000015300000000000000200080D1217061A00010E0E0E0E00041814')
    def frame(mode):
        b=bytearray(base)
        b[23]=mode
        return {'status':'000.000','cmdRep':{'VID':'1011','IID':'00','CW':b.hex()}}
    client=types.SimpleNamespace(get_detail_status=AsyncMock(side_effect=[frame(2),frame(0),frame(4)]))
    entry=types.SimpleNamespace(entry_id='e1',data={'device_id':'id'})
    coord=mod.BriseCoordinator(object(),client,entry)
    assert coord.reported_mode is None
    assert coord.mode_readback_stale is True
    coord.data=await coord._async_update_data()
    assert coord.reported_mode=='Eco'
    assert coord.mode_readback_stale is False
    assert coord.last_on_mode=='Eco'
    coord.data=await coord._async_update_data()
    assert coord.reported_mode=='Uit'
    coord.data=await coord._async_update_data()
    assert coord.reported_mode=='BRISE'
    assert coord.last_on_mode=='BRISE'


@pytest.mark.asyncio
async def test_accepted_command_is_fallback_until_fresh_readback():
    mod, api=load_coordinator()
    client=types.SimpleNamespace(set_mode=AsyncMock(return_value={}))
    entry=types.SimpleNamespace(entry_id='e1',data={'device_id':'id'})
    coord=mod.BriseCoordinator(object(),client,entry)
    coord.confirmed_vid='1011'
    coord.reported_mode='Eco'
    await coord.async_set_mode('Turbo')
    assert coord.last_command_mode=='Turbo'
    assert coord.reported_mode is None
    assert coord.mode_readback_stale is True


@pytest.mark.asyncio
async def test_short_successful_reply_retains_last_mode_but_marks_readback_stale():
    mod, api=load_coordinator()
    raw=bytes.fromhex('0AF00125F0F20000069B489969000015300000000000000200080D1217061A00010E0E0E0E00041814')
    status={'status':'000.000','cmdRep':{'VID':'1011','IID':'00','CW':raw.hex()}}
    ack={'status':'000.000','cmdRep':{'VID':'1011','IID':'00','CW':'08F1200104'}}
    client=types.SimpleNamespace(get_detail_status=AsyncMock(side_effect=[status,ack]))
    entry=types.SimpleNamespace(entry_id='e1',data={'device_id':'id'})
    coord=mod.BriseCoordinator(object(),client,entry)
    coord.data=await coord._async_update_data()
    assert coord.reported_mode=='Eco'
    assert coord.mode_readback_stale is False
    coord.data=await coord._async_update_data()
    assert coord.reported_mode=='Eco'
    assert coord.mode_readback_stale is True


@pytest.mark.asyncio
async def test_filter_poll_is_independent_and_skips_unconfirmed_or_stale_devices():
    mod, api = load_coordinator()
    handle_data = {
        "filter1Life": 2, "filter1LifeDefault": 3,
        "filter2Life": 200, "filter2LifeDefault": 100,
        "filter3Life": 10, "filter3LifeDefault": 100,
    }
    reply = {
        "cmdRep": {"VID": "1011", "IID": "00", "CW": "01F00109F09200000000000000"},
        "handleData": json.dumps(handle_data),
    }
    read_filters = AsyncMock(side_effect=[
        reply,
        api.BriseError("offline"),
        {**reply, "handleData": {**handle_data, "filter3Life": 0}},
        {**reply, "handleData": {**handle_data, "filter3Life": -1}},
        {**reply, "cmdRep": {**reply["cmdRep"], "CW": "01F1010100"}},
    ])
    client = types.SimpleNamespace(get_filter_status=read_filters)
    entry = types.SimpleNamespace(entry_id="e1", data={"device_id": "id"})
    device = mod.BriseCoordinator(object(), client, entry)
    filters = mod.BriseFilterCoordinator(object(), device)
    assert await filters._async_update_data() == mod.C200FilterLife(None, None)

    read_filters.assert_not_awaited()

    device.confirmed_vid = "1011"
    device.stale = True
    assert await filters._async_update_data() == mod.C200FilterLife(None, None)
    read_filters.assert_not_awaited()
    device.stale = False
    assert await filters._async_update_data() == mod.C200FilterLife(67, 10)
    with pytest.raises(UpdateFailed):
        await filters._async_update_data()
    assert device.c200_available
    assert await filters._async_update_data() == mod.C200FilterLife(67, 0)
    assert await filters._async_update_data() == mod.C200FilterLife(67, None)
    assert await filters._async_update_data() == mod.C200FilterLife(None, None)


@pytest.mark.asyncio
async def test_filter_reset_refreshes_only_after_acceptance():
    mod, api = load_coordinator()
    reset = AsyncMock(side_effect=[api.BriseError("offline"), None])
    entry = types.SimpleNamespace(entry_id="e1", data={"device_id": "id"})
    device = mod.BriseCoordinator(object(), types.SimpleNamespace(reset_filter=reset), entry)
    device.filters.async_request_refresh = AsyncMock()
    with pytest.raises(HomeAssistantError, match="C200-status"):
        await device.async_reset_filter(pre_filter=True)
    reset.assert_not_awaited()

    device.confirmed_vid = "1011"
    with pytest.raises(HomeAssistantError, match="mislukt"):
        await device.async_reset_filter(pre_filter=True)
    device.filters.async_request_refresh.assert_not_awaited()
    await device.async_reset_filter(pre_filter=False)
    reset.assert_awaited_with(pre_filter=False)
    device.filters.async_request_refresh.assert_awaited_once()


@pytest.mark.asyncio
async def test_setting_write_requires_fresh_readback_and_refreshes_after_ack():
    mod, api = load_coordinator()
    set_setting = AsyncMock(side_effect=[api.BriseError("refused"), None])
    entry = types.SimpleNamespace(entry_id="e1", data={"device_id": "id"})
    device = mod.BriseCoordinator(object(), types.SimpleNamespace(set_setting=set_setting), entry)
    device.async_request_refresh = AsyncMock()
    device.confirmed_vid = "1011"
    with pytest.raises(HomeAssistantError, match="uitgelezen"):
        await device.async_set_setting("led", False)
    device.data = {
        "cmdRep": {"VID": "1011", "IID": "00", "CW":
                   "0AF00125F0F20000069B489969000015300000000000000200080D1217061A00010E0E0E0E00041814"},
    }
    device.stale = True
    with pytest.raises(HomeAssistantError, match="uitgelezen"):
        await device.async_set_setting("led", False)
    set_setting.assert_not_awaited()
    device.stale = False
    with pytest.raises(HomeAssistantError, match="mislukt"):
        await device.async_set_setting("led", False)
    device.async_request_refresh.assert_not_awaited()
    await device.async_set_setting("led", False)
    set_setting.assert_awaited_with("led", False)
    device.async_request_refresh.assert_awaited_once()
