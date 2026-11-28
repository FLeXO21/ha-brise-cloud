"""Regression tests: unknown fan must not disable the C200 after restart.

These test only the integration logic; no connection to BRISE cloud or a
running Home Assistant instance is needed.
"""
from __future__ import annotations

from enum import IntFlag
import importlib.util
from pathlib import Path
import sys
import types

import pytest


COMPONENT = Path(__file__).resolve().parents[1] / 'custom_components' / 'brise_cloud'


class Features(IntFlag):
    TURN_ON = 1
    TURN_OFF = 2
    PRESET_MODE = 4


class FakeCoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return True


class HAError(Exception):
    pass


def load_fan(monkeypatch):
    package_name = 'fan_assumed_isolated'
    package = types.ModuleType(package_name)
    package.__path__ = [str(COMPONENT)]
    monkeypatch.setitem(sys.modules, package_name, package)

    const = types.ModuleType(f'{package_name}.const')
    const.CONF_DEVICE_ID = 'device_id'
    const.DOMAIN = 'brise_cloud'
    monkeypatch.setitem(sys.modules, const.__name__, const)

    modules = {
        'homeassistant': {},
        'homeassistant.components': {},
        'homeassistant.components.fan': {'FanEntity': type('FanEntity', (), {}), 'FanEntityFeature': Features},
        'homeassistant.exceptions': {'HomeAssistantError': HAError},
        'homeassistant.helpers': {},
        'homeassistant.helpers.entity': {'DeviceInfo': dict},
        'homeassistant.helpers.update_coordinator': {'CoordinatorEntity': FakeCoordinatorEntity},
    }
    for name, values in modules.items():
        module = types.ModuleType(name)
        for key, value in values.items():
            setattr(module, key, value)
        monkeypatch.setitem(sys.modules, name, module)

    spec = importlib.util.spec_from_file_location(f'{package_name}.fan', COMPONENT / 'fan.py')
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


class Coordinator:
    def __init__(self):
        self.identity_prefix = 'id1'
        self.device_id = 'dev1'
        self.device_name = 'Luchtreiniger Niels'
        self.c200_available = True
        self.last_command_mode = None
        self.reported_mode = None
        self.stale = False
        self.last_on_mode = 'Auto'
        self.sent = []

    async def async_set_mode(self, mode):
        self.sent.append(mode)
        self.last_command_mode = mode
        if mode != 'Uit':
            self.last_on_mode = mode


def test_restart_assumes_off_and_still_works(monkeypatch):
    module = load_fan(monkeypatch)
    coord = Coordinator()
    entity = module.BriseC200Fan(coord)
    assert entity.is_on is False
    assert entity.preset_mode is None
    assert entity._attr_assumed_state is True
    assert entity.available is True
    assert entity.extra_state_attributes['modusbron'] == 'opstartaanname: uit'

    coord.last_command_mode = 'Turbo'
    assert entity.is_on is True
    assert entity.preset_mode == 'Turbo'
    assert entity.extra_state_attributes['modusbron'] == 'laatste geaccepteerde Home Assistant-commando'

    coord.last_command_mode = 'Uit'
    assert entity.is_on is False
    assert entity.preset_mode is None
    coord.c200_available = False
    assert entity.available is False


@pytest.mark.asyncio
async def test_turn_on_from_restart_assumption(monkeypatch):
    module = load_fan(monkeypatch)
    coord = Coordinator()
    entity = module.BriseC200Fan(coord)
    await entity.async_turn_on(preset_mode='Eco')
    assert coord.sent == ['Eco']
    assert entity.is_on is True
    assert entity.preset_mode == 'Eco'
    await entity.async_turn_off()
    assert entity.is_on is False
    await entity.async_turn_on()
    assert coord.sent == ['Eco', 'Uit', 'Eco']
    assert entity.is_on is True


def test_valid_cloud_readback_overrides_prior_command(monkeypatch):
    module=load_fan(monkeypatch)
    coord=Coordinator()
    coord.last_command_mode='Turbo'
    coord.reported_mode='Uit'
    entity=module.BriseC200Fan(coord)
    assert entity.is_on is False
    assert entity.preset_mode is None
    assert entity.assumed_state is False
    assert entity.extra_state_attributes['modusbron']=='C200 cloudstatus (cmdRep.CW)'
    coord.reported_mode='BRISE'
    assert entity.is_on is True
    assert entity.preset_mode=='BRISE'
    coord.stale=True
    assert entity.assumed_state is True
    coord.reported_mode=None
    coord.stale=False
    assert entity.is_on is True  # accepted HA Turbo fallback
    assert entity.preset_mode=='Turbo'
    assert entity.assumed_state is True
