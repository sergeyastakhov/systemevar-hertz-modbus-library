"""Device composition, grouping and isolation from Home Assistant."""

from __future__ import annotations

import subprocess
import sys

import pytest
from modbus_connection import ModbusTimeoutError
from modbus_connection.mock import MockModbusUnit

from systemevar_hertz_modbus_library import (
    ALL,
    INFO,
    READINGS,
    SETTINGS,
    Counters,
    CurrentResolution,
    Fault,
    FirmwareBuild,
    Operation,
    Readings,
    Settings,
    SystemeVarHertzDevice,
)


def test_device_exposes_all_subsystems(mock_modbus_unit: MockModbusUnit) -> None:
    """The object is assembled without touching the bus."""
    device = SystemeVarHertzDevice(mock_modbus_unit)
    assert isinstance(device.readings, Readings)
    assert isinstance(device.operation, Operation)
    assert isinstance(device.fault, Fault)
    assert isinstance(device.settings, Settings)
    assert isinstance(device.current_resolution, CurrentResolution)
    assert isinstance(device.counters, Counters)
    assert isinstance(device.firmware_build, FirmwareBuild)
    assert set(ALL) == {
        "readings",
        "operation",
        "fault",
        "settings",
        "current_resolution",
        "counters",
        "firmware_build",
    }
    assert READINGS == ("readings", "operation", "fault")
    assert SETTINGS == ("settings", "current_resolution")
    assert INFO == ("counters", "firmware_build")


def test_constructing_does_not_read(mock_modbus_unit: MockModbusUnit) -> None:
    """Construction itself sends no request."""
    SystemeVarHertzDevice(mock_modbus_unit)
    assert mock_modbus_unit.read_events == []


async def test_a_dead_link_raises_on_first_read(mock_modbus_unit: MockModbusUnit) -> None:
    """When nothing answers at all, the timeout is not swallowed into a report."""
    mock_modbus_unit.fail_requests(ModbusTimeoutError("no answer"))
    device = SystemeVarHertzDevice(mock_modbus_unit)
    try:
        await device.async_update_readings()
    except ModbusTimeoutError:
        pass
    else:
        raise AssertionError("a dead link must raise the transport timeout")


async def test_raw_dump_failure_is_not_hidden(mock_modbus_unit: MockModbusUnit) -> None:
    """A failing raw dump raises instead of returning a partial mapping."""
    mock_modbus_unit.fail_read(0xF935, ModbusTimeoutError("no answer"))
    device = SystemeVarHertzDevice(mock_modbus_unit)

    with pytest.raises(ModbusTimeoutError):
        await device.async_read_raw(INFO)


async def test_all_update_groups_are_read_only(mock_modbus_unit: MockModbusUnit) -> None:
    """Settings and information polls, like measurements, never write."""
    writes: list[object] = []
    mock_modbus_unit.on_write(writes.append)
    device = SystemeVarHertzDevice(mock_modbus_unit)

    await device.async_update_readings()
    await device.async_update_settings()
    await device.async_update_info()

    assert writes == []


def test_import_does_not_pull_home_assistant() -> None:
    """The library can be imported without installing Home Assistant."""
    code = "import systemevar_hertz_modbus_library, sys; print('homeassistant' in sys.modules)"
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "False"
