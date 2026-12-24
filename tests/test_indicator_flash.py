"""Tests for indicator LED flash on button press/release."""

from typing import Iterator

import pytest

from tests.client import StubProc
from tests.conftest import Device
from tests.zcl_consts import (
    ZCL_ATTR_ONOFF,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_RELAY_INDEX,
    ZCL_ATTR_ONOFF_INDICATOR_MODE,
    ZCL_ATTR_ONOFF_INDICATOR_STATE,
    ZCL_CLUSTER_ON_OFF,
    ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
    ZCL_CMD_ONOFF_TOGGLE,
    ZCL_ONOFF_CONFIGURATION_BINDED_MODE_RISE,
    ZCL_ONOFF_INDICATOR_MODE_FOLLOW_BOUND,
    ZCL_ONOFF_INDICATOR_MODE_MANUAL,
    ZCL_ONOFF_INDICATOR_MODE_MANUAL_NO_FLASH,
    ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED,
    ZCL_ONOFF_INDICATOR_MODE_SAME,
)


@pytest.fixture()
def indicator_device() -> Iterator[Device]:
    # One switch, one relay, indicator LED on A1
    cfg = "X;Y;SA0u;RB0;IA1;"
    with StubProc(device_config=cfg) as proc:
        yield Device(proc)


def test_no_flash_when_relay_attached(indicator_device: Device) -> None:
    """Indicator must follow relay state without spurious blink when relay is attached."""
    relay_ep = 2

    indicator_device.write_zigbee_attr(
        relay_ep, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_MODE,
        ZCL_ONOFF_INDICATOR_MODE_SAME,
    )
    # Turn relay ON via button press (toggle mode: press=ON, release=OFF)
    indicator_device.press_button("A0")
    # Indicator should be ON (following relay)
    assert indicator_device.get_gpio("A1", refresh=True)

    # Wait long enough for a blink cycle to finish (if one were started)
    indicator_device.step_time(200)
    # Indicator must still follow relay (ON), not be turned off by a stale blink
    assert indicator_device.get_gpio("A1", refresh=True)
    assert indicator_device.read_zigbee_attr(relay_ep, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF) == "1"

    indicator_device.release_button("A0")


def test_flash_in_detached_mode(indicator_device: Device) -> None:
    """Indicator should briefly flash on button press when relay is detached."""
    relay_ep = 2

    indicator_device.write_zigbee_attr(
        relay_ep, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_MODE,
        ZCL_ONOFF_INDICATOR_MODE_SAME,
    )
    # Detach relay from button
    indicator_device.zcl_switch_relay_mode_set(1, ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED)

    # Relay is OFF, indicator is OFF
    assert not indicator_device.get_gpio("A1", refresh=True)

    # Press button — should start a flash (LED momentarily ON)
    indicator_device.press_button("A0")
    assert indicator_device.get_gpio("A1", refresh=True)

    # After blink finishes, LED should be back OFF
    indicator_device.step_time(200)
    assert not indicator_device.get_gpio("A1", refresh=True)

    indicator_device.release_button("A0")


@pytest.mark.parametrize("led_on", [0, 1])
@pytest.mark.parametrize("relay_index", [2, 1])
def test_ds112_middle_led_manual_no_flash(led_on: int, relay_index: int) -> None:
    # DS-112, middle button B7, relay B4, active-low indicator D2.
    cfg = "ouwfc1qj;TS0003-DS112;LA0i;SC3u;RC2;ID7i;SB7u;RB4;ID2i;SB5u;RC0;IB1i;M;"
    with StubProc(device_config=cfg) as proc:
        dev = Device(proc)
        dev.zcl_switch_relay_mode_set(2, ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED)
        dev.zcl_switch_binding_mode_set(2, ZCL_ONOFF_CONFIGURATION_BINDED_MODE_RISE)
        dev.write_zigbee_attr(
            2, ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
            ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_RELAY_INDEX, relay_index,
        )
        dev.write_zigbee_attr(
            5, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_MODE,
            ZCL_ONOFF_INDICATOR_MODE_MANUAL_NO_FLASH,
        )
        dev.write_zigbee_attr(5, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_STATE, led_on)

        def check_outputs() -> None:
            assert dev.get_gpio("D2", refresh=True) == (not led_on)
            assert dev.read_zigbee_attr(5, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_STATE) == str(led_on)
            assert not dev.get_gpio("B4", refresh=True)
            assert not dev.get_gpio("C2", refresh=True)

        check_outputs()
        dev.clear_events()
        dev.press_button("B7")
        check_outputs()
        dev.wait_for_cmd_send(2, ZCL_CLUSTER_ON_OFF, ZCL_CMD_ONOFF_TOGGLE)
        dev.step_time(200)
        check_outputs()
        dev.release_button("B7")
        dev.step_time(200)
        check_outputs()
        assert len(dev.zcl_list_cmds(2, ZCL_CLUSTER_ON_OFF)) == 1

        # A later state update from the hood can still control just the LED.
        dev.write_zigbee_attr(5, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_STATE, 1 - led_on)
        assert dev.get_gpio("D2", refresh=True) == bool(led_on)
        assert not dev.get_gpio("B4", refresh=True)


def test_no_flash_mode_change_during_blink(indicator_device: Device) -> None:
    dev = indicator_device
    dev.zcl_switch_relay_mode_set(1, ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED)

    def set_mode(mode: int) -> None:
        dev.write_zigbee_attr(2, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_MODE, mode)

    set_mode(ZCL_ONOFF_INDICATOR_MODE_MANUAL)
    dev.press_button("A0")
    assert dev.get_gpio("A1", refresh=True)
    set_mode(ZCL_ONOFF_INDICATOR_MODE_MANUAL_NO_FLASH)
    assert not dev.get_gpio("A1", refresh=True)
    dev.step_time(200)
    dev.release_button("A0")
    assert not dev.get_gpio("A1", refresh=True)
    dev.step_time(200)
    set_mode(ZCL_ONOFF_INDICATOR_MODE_MANUAL)
    dev.press_button("A0")
    assert dev.get_gpio("A1", refresh=True)
    dev.step_time(200)
    assert not dev.get_gpio("A1", refresh=True)


def test_no_flash_persists_per_indicator() -> None:
    cfg = "X;Y;LC0;SA0u;RB0;IA1;SA2u;RB2;IA3;M;"
    with StubProc(device_config=cfg) as proc:
        dev = Device(proc)
        for ep in (1, 2):
            dev.zcl_switch_relay_mode_set(ep, ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED)
        dev.write_zigbee_attr(
            4, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_MODE,
            ZCL_ONOFF_INDICATOR_MODE_MANUAL_NO_FLASH,
        )
        dev.write_zigbee_attr(4, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_STATE, 1)

    with StubProc(device_config=cfg) as proc:
        dev = Device(proc)
        assert dev.read_zigbee_attr(4, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_MODE) == str(
            ZCL_ONOFF_INDICATOR_MODE_MANUAL_NO_FLASH
        )
        assert dev.get_gpio("A3", refresh=True)
        dev.press_button("A0")
        assert dev.get_gpio("A1", refresh=True)
        dev.release_button("A0")
        dev.step_time(200)
        assert not dev.get_gpio("A1", refresh=True)
        dev.click_button("A2")
        dev.step_time(200)
        assert dev.get_gpio("A3", refresh=True)
        dev.zcl_relay_on(4)
        dev.zcl_relay_off(4)
        assert dev.get_gpio("A3", refresh=True)


def test_ds112_bound_reports_only_drive_the_selected_led() -> None:
    cfg = "ouwfc1qj;TS0003-DS112;LA0i;SC3u;RC2;ID7i;SB7u;RB4;ID2i;SB5u;RC0;IB1i;M;"
    with StubProc(device_config=cfg) as proc:
        dev = Device(proc)
        dev.zcl_switch_relay_mode_set(2, ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED)
        dev.zcl_switch_binding_mode_set(2, ZCL_ONOFF_CONFIGURATION_BINDED_MODE_RISE)

        def set_mode(mode: int) -> None:
            dev.write_zigbee_attr(5, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_MODE, mode)

        def result() -> int:
            return int(dev.read_zigbee_attr(2, ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG, 0xFF11))

        assert result() == 0
        assert dev.read_zigbee_attr(2, ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG, 0xFF10) == "0"

        def check_led(on: int) -> None:
            assert dev.get_gpio("D2", refresh=True) == (not on)
            assert dev.read_zigbee_attr(
                5, ZCL_CLUSTER_ON_OFF, ZCL_ATTR_ONOFF_INDICATOR_STATE
            ) == str(on)
            assert not dev.get_gpio("B4", refresh=True)
            assert dev.zcl_relay_get(5) == "0"

        set_mode(ZCL_ONOFF_INDICATOR_MODE_FOLLOW_BOUND)
        check_led(0)
        dev.clear_events()
        for ep, state in ((1, 1), (3, 1), (5, 1), (255, 1), (2, 255)):
            assert proc.exec(f"bound_onoff {ep} {state}").ok
            check_led(0)
        for state in (1, 1, 0, 1):
            assert proc.exec(f"bound_onoff 2 {state}").ok
            assert result() == 13 + state
            check_led(state)
        assert not dev.zcl_list_cmds()

        # The button sends one toggle, but only a new report changes the LED.
        dev.press_button("B7")
        check_led(1)
        dev.wait_for_cmd_send(2, ZCL_CLUSTER_ON_OFF, ZCL_CMD_ONOFF_TOGGLE)
        dev.step_time(200)
        dev.release_button("B7")
        check_led(1)
        assert proc.exec("bound_onoff 2 0").ok
        check_led(0)
        assert len(dev.zcl_list_cmds(2, ZCL_CLUSTER_ON_OFF)) == 1

        set_mode(ZCL_ONOFF_INDICATOR_MODE_MANUAL_NO_FLASH)
        assert proc.exec("bound_onoff 2 1").ok
        assert result() == 12
        check_led(0)
        dev.zcl_switch_relay_mode_set(2, 1)
        assert proc.exec("bound_onoff 2 1").ok
        assert result() == 10
        check_led(0)
