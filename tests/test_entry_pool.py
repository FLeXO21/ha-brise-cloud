"""Exercise account/session pooling and config-entry compatibility without HA runtime."""
import asyncio
import importlib.util
from pathlib import Path
import sys
import types
from unittest.mock import AsyncMock

import pytest

SRC = Path(__file__).resolve().parents[1] / "custom_components" / "brise_cloud"


def mod(name, **attrs):
    value = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(value, k, v)
    sys.modules[name] = value
    return value


class FakeEntry:
    def __init__(self, entry_id, data, *, version=3, title="C200"):
        self.entry_id, self.data, self.version, self.title = entry_id, data, version, title
        self.runtime_data = None


class FakeConfigEntries:
    def __init__(self):
        self.forwarded = []
        self.updated = []
    def async_update_entry(self, entry, *, data=None, version=None):
        self.updated.append((entry.entry_id, data, version))
        if data is not None: entry.data = data
        if version is not None: entry.version = version
    async def async_forward_entry_setups(self, entry, platforms):
        self.forwarded.append(entry.entry_id)
    async def async_unload_platforms(self, entry, platforms):
        return True


class FakeHass:
    def __init__(self):
        self.data = {}
        self.config = types.SimpleNamespace(language="nl", time_zone="Europe/Amsterdam")
        self.config_entries = FakeConfigEntries()


class FakeCoordinator:
    def __init__(self, hass, client, entry, *, device_id, device_name, identity_prefix):
        self.client = client
        self.entry = entry
        self.device_id = device_id
        self.identity_prefix = identity_prefix
        self.device_name = device_name
    async def async_config_entry_first_refresh(self):
        await self.client.get_detail_status()


class Platform:
    SENSOR = "sensor"
    FAN = "fan"
    BINARY_SENSOR = "binary_sensor"
    BUTTON = "button"
    SWITCH = "switch"


def load_main():
    import importlib.util
    pkg = mod("test_brise_pkg")
    pkg.__path__ = [str(SRC)]
    for name in ("const", "api"):
        spec = importlib.util.spec_from_file_location(f"test_brise_pkg.{name}", SRC / f"{name}.py")
        obj = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = obj
        spec.loader.exec_module(obj)
    mod("homeassistant")
    mod("homeassistant.config_entries", ConfigEntry=FakeEntry)
    mod("homeassistant.const", Platform=Platform)
    mod("homeassistant.core", HomeAssistant=FakeHass)
    mod("homeassistant.exceptions", ConfigEntryAuthFailed=type("ConfigEntryAuthFailed", (Exception,), {}), ConfigEntryNotReady=type("ConfigEntryNotReady", (Exception,), {}))
    mod("homeassistant.helpers")
    mod("homeassistant.helpers.aiohttp_client", async_get_clientsession=lambda hass: object())
    mod("test_brise_pkg.coordinator", BriseCoordinator=FakeCoordinator)
    module = types.ModuleType("test_brise_pkg.main")
    module.__package__ = "test_brise_pkg"
    sys.modules[module.__name__] = module
    exec(compile((SRC / "__init__.py").read_text(), str(SRC / "__init__.py"), "exec"), module.__dict__)
    return module, sys.modules["test_brise_pkg.api"]


@pytest.mark.asyncio
async def test_three_legacy_entries_share_single_login_and_device_ids():
    module, api = load_main()
    hass = FakeHass()
    entries = [FakeEntry(f"entry{i}", {
        "account_id": "MyEmail@Example.com", "password": "dummy",
        "base_url": "https://rsu-12.aethersi.com", "device_key": f"key{i}",
        "device_id": f"record{i}", "client_token": f"uuid{i}",
    }) for i in range(3)]
    received = []
    logins = []
    async def fake_request(self, method, path, params):
        if path.endswith('/login'):
            logins.append(params['deviceToken'])
            return {'accessToken': 'shared-token', 'status': '000.000'}
        received.append(params['deviceKey'])
        return {'status': '000.000', 'deviceInfo': {
            'id': params['deviceKey'].replace('key','record'),
            'deviceKey': params['deviceKey'],
            'deviceId': 'actual-' + params['deviceKey'],
        }}
    api.BriseClient._request = fake_request
    module._remove_legacy_controls = lambda *args: None
    await asyncio.gather(*(module.async_setup_entry(hass, e) for e in entries))
    assert logins == ['uuid0']
    assert sorted(received) == ['key0','key1','key2']
    assert len(hass.data['brise_cloud']['accounts']) == 1
    assert [e.runtime_data.coordinators[0].identity_prefix for e in entries] == [e.entry_id for e in entries]
    for e in entries:
        assert await module.async_unload_entry(hass, e)
    assert len(hass.data['brise_cloud']['accounts']) == 0


@pytest.mark.asyncio
async def test_one_account_entry_installs_three_devices():
    module, api = load_main()
    hass = FakeHass()
    entry = FakeEntry('account-entry', {
        'account_id': 'example@example.com', 'password': 'dummy',
        'base_url': 'https://rsu-12.aethersi.com', 'client_token': 'token',
        'devices': [
            {'id': f'unit{i}', 'deviceKey': f'key{i}', 'nickName': f'Unit {i}'}
            for i in range(3)
        ],
    }, version=4)
    api.BriseClient.get_devices = AsyncMock(side_effect=api.BriseError('temporary'))
    async def fake_request(self, method, path, params):
        if path.endswith('/login'): return {'status':'000.000','accessToken':'access'}
        return {'status':'000.000','deviceInfo': {
            'id': params['deviceKey'].replace('key','unit'),
            'deviceKey': params['deviceKey'], 'deviceId':'actual',
        }}
    api.BriseClient._request = fake_request
    module._remove_legacy_controls = lambda *args: None
    await module.async_setup_entry(hass, entry)
    assert len(entry.runtime_data.coordinators) == 3
    assert [c.device_name for c in entry.runtime_data.coordinators] == ['Unit 0','Unit 1','Unit 2']
    assert len({c.identity_prefix for c in entry.runtime_data.coordinators}) == 3
    assert hass.config_entries.forwarded == ['account-entry']


@pytest.mark.asyncio
async def test_migrating_old_entry_does_not_change_device_data():
    module, _ = load_main()
    hass = FakeHass()
    data = {'account_id':'x','device_id':'a','device_key':'b'}
    entry = FakeEntry('old-entry', dict(data), version=3)
    assert await module.async_migrate_entry(hass, entry)
    assert entry.version == 4
    assert entry.data == data

@pytest.mark.asyncio
async def test_frontend_card_registered_once_during_integration_setup():
    """The BRISE card ships with the integration, independent of account entries."""
    module, _ = load_main()
    called = []
    async def fake_register(hass):
        called.append(hass)
    mod("test_brise_pkg.frontend", async_register_brise_card=fake_register)
    hass = FakeHass()
    assert await module.async_setup(hass, {}) is True
    assert called == [hass]
