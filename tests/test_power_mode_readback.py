"""BRISE C200 power/mode decoder regression tests.

Frame sourced from the owner's previously captured, anonymized C200 sensor
reply, as used in integration v0.7; no account data or device ID present.
"""
import importlib.util
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
FILE=ROOT/'custom_components/brise_cloud/air_quality.py'
spec=importlib.util.spec_from_file_location('brise_power_mode_tests', FILE)
mod=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=mod
spec.loader.exec_module(mod)

CAPTURE='0AF00125F0F20000069B489969000015300000000000000200080D1217061A00010E0E0E0E00041814'

def status(cw=CAPTURE, vid='1011', iid='00'):
    return {'status':'000.000','cmdRep':{'VID':vid,'IID':iid,'CW':cw}}


def test_original_frame_reports_eco():
    assert mod.parse_c200_power_mode(status()) == 'Eco'
    assert mod.parse_c200_air_quality(status()).pm25 == 6


def test_all_five_power_modes():
    modes=['Uit','Auto','Eco','Turbo','BRISE']
    for byte,mode in enumerate(modes):
        frame=bytearray.fromhex(CAPTURE)
        frame[23]=byte
        assert mod.parse_c200_power_mode(status(frame.hex())) == mode


def test_bad_status_never_claims_off():
    frame=bytearray.fromhex(CAPTURE)
    frame[23]=0x99
    assert mod.parse_c200_power_mode(status(frame.hex())) is None
    assert mod.parse_c200_power_mode(status('08F1200104')) is None
    assert mod.parse_c200_power_mode(status(CAPTURE,vid='1009')) is None
    assert mod.parse_c200_power_mode(status(CAPTURE,iid='01')) is None
    assert mod.parse_c200_power_mode(status(CAPTURE[:45])) is None
    assert mod.parse_c200_power_mode({'cmdRep':{'CW':CAPTURE}}) is None
    assert mod.parse_c200_power_mode(None) is None


def test_settings_decode_capture_and_independent_flags():
    assert mod.parse_c200_settings(status()) == mod.C200Settings(False, False, 20, True)
    frame = bytearray.fromhex(CAPTURE)
    frame[39:41] = bytes((0x02, 0))
    assert mod.parse_c200_settings(status(frame.hex())) == mod.C200Settings(True, False, 0, True)
    frame[39:41] = bytes((0x04, 255))
    assert mod.parse_c200_settings(status(frame.hex())) == mod.C200Settings(False, True, None, True)


def test_led_off_and_unknown_are_independent_of_saved_brightness():
    frame = bytearray.fromhex(CAPTURE)
    frame[39] = 0x20
    assert mod.parse_c200_settings(status(frame.hex())) == mod.C200Settings(False, False, 20, False)
    frame[39] = 0x30
    assert mod.parse_c200_settings(status(frame.hex())) == mod.C200Settings(False, False, 20, None)


def test_settings_require_complete_c200_reply():
    assert mod.parse_c200_settings(status(CAPTURE[:-2])) is None
    assert mod.parse_c200_settings(status(iid="01")) is None
    assert mod.parse_c200_settings(status("08F1010100")) is None
