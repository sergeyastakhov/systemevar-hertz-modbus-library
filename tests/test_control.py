"""High-level setpoint, command and firmware-version API."""

from __future__ import annotations

import pytest
from modbus_connection import IllegalDataAddressError, ModbusTimeoutError
from modbus_connection.mock import MockModbusUnit

from systemevar_hertz_modbus_library import Command, SystemeVarHertzDevice


def _fill_limits(unit: MockModbusUnit, max_raw: int = 500, upper_raw: int = 500) -> None:
    """Set F0.10/F0.12 and Fd.06 for control tests."""
    unit.holding[0xF000] = [1, 0, 2, 9, 0, 0, 100, 0, 500, 0, max_raw, 0, upper_raw]
    unit.holding[0xFD06] = [0]


async def test_set_frequency_writes_percent_of_maximum(mock_modbus_unit: MockModbusUnit) -> None:
    """25 Hz of a 50 Hz maximum is 5000 in 0x1000."""
    _fill_limits(mock_modbus_unit)
    seen: list[object] = []
    mock_modbus_unit.on_write(seen.append)
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_settings()
    reads_before_write = len(mock_modbus_unit.read_events)

    await device.async_set_frequency(25.0)

    assert mock_modbus_unit.holding[0x1000] == 5000
    assert len(seen) == 1
    assert seen[0].address == 0x1000  # type: ignore[attr-defined]
    assert seen[0].values == [5000]  # type: ignore[attr-defined]
    assert seen[0].function_code == 0x06  # type: ignore[attr-defined]
    assert len(mock_modbus_unit.read_events) == reads_before_write


async def test_upper_speed_is_the_effective_ceiling(mock_modbus_unit: MockModbusUnit) -> None:
    """A 50 Hz upper speed rejects 50.01 Hz even when F0.10 is 100 Hz."""
    _fill_limits(mock_modbus_unit, max_raw=1000, upper_raw=500)
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_settings()

    await device.async_set_frequency(50.0)
    assert mock_modbus_unit.holding[0x1000] == 5000

    with pytest.raises(ValueError):
        await device.async_set_frequency(50.01)
    assert mock_modbus_unit.holding[0x1000] == 5000


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(-1.0, id="negative"),
        pytest.param(float("nan"), id="nan"),
        pytest.param(float("inf"), id="inf"),
        pytest.param(10**400, id="overflowing-integer"),
        pytest.param(True, id="bool"),
        pytest.param("25", id="string"),
    ],
)
async def test_invalid_frequency_is_rejected_before_write(
    mock_modbus_unit: MockModbusUnit, value: object
) -> None:
    """Bad frequency values raise before any frame is sent."""
    _fill_limits(mock_modbus_unit)
    seen: list[object] = []
    mock_modbus_unit.on_write(seen.append)
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_settings()

    with pytest.raises(ValueError):
        await device.async_set_frequency(value)  # type: ignore[arg-type]
    assert seen == []


async def test_limits_must_be_read(mock_modbus_unit: MockModbusUnit) -> None:
    """Without both frequency limits no setpoint write is attempted."""
    device = SystemeVarHertzDevice(mock_modbus_unit)
    with pytest.raises(ValueError):
        await device.async_set_frequency(25.0)


async def test_zero_frequency_is_allowed(mock_modbus_unit: MockModbusUnit) -> None:
    """Zero hertz is a valid setpoint."""
    _fill_limits(mock_modbus_unit)
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_settings()
    await device.async_set_frequency(0)
    assert mock_modbus_unit.holding[0x1000] == 0


async def test_zero_scale_is_not_usable(mock_modbus_unit: MockModbusUnit) -> None:
    """A zero maximum or upper speed makes the setpoint unusable."""
    _fill_limits(mock_modbus_unit, max_raw=0, upper_raw=500)
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_settings()
    with pytest.raises(ValueError):
        await device.async_set_frequency(1.0)

    _fill_limits(mock_modbus_unit, max_raw=500, upper_raw=0)
    await device.async_update_settings()
    with pytest.raises(ValueError):
        await device.async_set_frequency(1.0)


async def test_command_writes_the_control_word(mock_modbus_unit: MockModbusUnit) -> None:
    """Each enum command becomes exactly one function-0x06 write."""
    seen: list[object] = []
    mock_modbus_unit.on_write(seen.append)
    device = SystemeVarHertzDevice(mock_modbus_unit)
    reads_before = len(mock_modbus_unit.read_events)

    for command in Command:
        await device.async_command(command)
        event = seen[-1]
        assert event.address == 0x2000  # type: ignore[attr-defined]
        assert event.values == [int(command)]  # type: ignore[attr-defined]
        assert event.function_code == 0x06  # type: ignore[attr-defined]
    assert len(seen) == len(Command)
    assert len(mock_modbus_unit.read_events) == reads_before


async def test_unknown_command_is_rejected(mock_modbus_unit: MockModbusUnit) -> None:
    """An integer outside the seven commands is refused before the bus."""
    seen: list[object] = []
    mock_modbus_unit.on_write(seen.append)
    device = SystemeVarHertzDevice(mock_modbus_unit)
    with pytest.raises(ValueError):
        await device.async_command(8)  # type: ignore[arg-type]
    assert seen == []


async def test_write_timeout_reaches_the_caller(mock_modbus_unit: MockModbusUnit) -> None:
    """Transport errors are not wrapped or converted into success."""
    mock_modbus_unit.fail_write(0x2000, ModbusTimeoutError("no answer"))
    device = SystemeVarHertzDevice(mock_modbus_unit)
    with pytest.raises(ModbusTimeoutError):
        await device.async_command(Command.RESET_FAULT)


async def test_bus_setpoint_frequency_preserves_sign(mock_modbus_unit: MockModbusUnit) -> None:
    """The signed D0.28 word is converted by F0.10 without losing direction."""
    _fill_limits(mock_modbus_unit)
    mock_modbus_unit.holding[0x701C] = [0xD9F4]
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_settings()
    await device.async_update_readings()

    assert device.readings.bus_setpoint == -9740
    assert device.bus_setpoint_frequency == pytest.approx(-48.7)


async def test_bus_setpoint_frequency_needs_both_values(mock_modbus_unit: MockModbusUnit) -> None:
    """A missing setpoint or maximum yields None."""
    device = SystemeVarHertzDevice(mock_modbus_unit)
    assert device.bus_setpoint_frequency is None

    _fill_limits(mock_modbus_unit)
    await device.async_update_settings()
    assert device.bus_setpoint_frequency is None


@pytest.mark.parametrize(
    ("raw", "build", "expected"),
    [
        pytest.param(1120, 2, "V1.120-2", id="with-build"),
        pytest.param(1120, 0, "V1.120", id="without-build"),
        pytest.param(1130, 5, "V1.130-5", id="other-major"),
    ],
)
async def test_firmware_version(
    mock_modbus_unit: MockModbusUnit, raw: int, build: int, expected: str
) -> None:
    """The version string combines F7.11 and F9.53, omitting a zero build."""
    mock_modbus_unit.holding[0xF709] = [0, 0, raw, 0, 0, 0]
    mock_modbus_unit.holding[0xF935] = [build]
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_info()
    assert device.firmware_version == expected


async def test_firmware_version_missing_parts(mock_modbus_unit: MockModbusUnit) -> None:
    """A missing either version half yields None."""
    device = SystemeVarHertzDevice(mock_modbus_unit)
    assert device.firmware_version is None
    mock_modbus_unit.holding[0xF935] = [2]
    mock_modbus_unit.fail_read(0xF709, IllegalDataAddressError("no counters"))
    await device.async_update_info()
    assert device.firmware_version is None
