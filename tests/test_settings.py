"""Reading F0 settings, Fd.06 resolution and F7/F9 information."""

from __future__ import annotations

from modbus_connection import IllegalDataAddressError
from modbus_connection.mock import MockModbusUnit

from systemevar_hertz_modbus_library import SystemeVarHertzDevice


def _fill_settings(unit: MockModbusUnit) -> None:
    """Fill F0.00..F0.12 and Fd.06."""
    unit.holding[0xF000] = [1, 0, 2, 9, 0, 0, 100, 0, 500, 0, 500, 0, 500]
    unit.holding[0xFD06] = [0]


async def test_reads_control_sources_and_limits(mock_modbus_unit: MockModbusUnit) -> None:
    """Each F0 field decodes with its own scale, including F0.12."""
    _fill_settings(mock_modbus_unit)
    device = SystemeVarHertzDevice(mock_modbus_unit)

    report = await device.async_update_settings()

    assert report.updated == {"settings", "current_resolution"}
    assert device.settings.load_type == 1
    assert device.settings.command_source == 2
    assert device.settings.frequency_source == 9
    assert device.settings.frequency_select == 0
    assert device.settings.max_frequency == 50.0
    assert device.settings.upper_frequency == 50.0
    assert device.current_resolution.code == 0


async def test_upper_speed_and_maximum_are_separate(mock_modbus_unit: MockModbusUnit) -> None:
    """The drive can publish a maximum above its active upper speed."""
    _fill_settings(mock_modbus_unit)
    mock_modbus_unit.holding[0xF00A] = [1000]
    mock_modbus_unit.holding[0xF00C] = [500]
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_settings()

    assert device.settings.max_frequency == 100.0
    assert device.settings.upper_frequency == 50.0


async def test_fd06_failure_does_not_cancel_f0(mock_modbus_unit: MockModbusUnit) -> None:
    """An unsupported current-resolution register is isolated from F0."""
    _fill_settings(mock_modbus_unit)
    mock_modbus_unit.fail_read(0xFD06, IllegalDataAddressError("no Fd.06"))
    device = SystemeVarHertzDevice(mock_modbus_unit)

    report = await device.async_update_settings()

    assert report.updated == {"settings"}
    assert "current_resolution" in report.failed
    assert device.settings.max_frequency == 50.0
    assert device.current_resolution.code is None


async def test_current_resolution_scales_current(mock_modbus_unit: MockModbusUnit) -> None:
    """Fd.06 changes the ampere value without changing the raw D0.04 word."""
    _fill_settings(mock_modbus_unit)
    mock_modbus_unit.holding[0x7000] = [0] * 7
    mock_modbus_unit.holding[0x7004] = [100]
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_readings()

    assert device.readings.output_current == 1.0

    mock_modbus_unit.holding[0xFD06] = [1]
    await device.async_update_settings()

    assert device.readings.output_current == 10.0


async def test_unknown_current_resolution_falls_back_to_factory_scale(
    mock_modbus_unit: MockModbusUnit,
) -> None:
    """Only the documented fine range changes the scale; anything else is 0,01 A."""
    mock_modbus_unit.holding[0x7000] = [0] * 7
    mock_modbus_unit.holding[0x7004] = [100]
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_readings()
    assert device.readings.output_current == 1.0

    mock_modbus_unit.holding[0xFD06] = [2]
    await device.async_update_settings()
    assert device.readings.output_current == 1.0


async def test_reads_counters_and_build(mock_modbus_unit: MockModbusUnit) -> None:
    """F7 counters and the separate F9.53 build decode independently."""
    mock_modbus_unit.holding[0xF709] = [120, 3, 1120, 1, 150, 42]
    mock_modbus_unit.holding[0xF935] = [2]
    device = SystemeVarHertzDevice(mock_modbus_unit)

    report = await device.async_update_info()

    assert report.updated == {"counters", "firmware_build"}
    assert device.counters.run_hours == 120
    assert device.counters.software_version_raw == 1120
    assert device.counters.powered_hours == 150
    assert device.counters.energy == 42
    assert device.firmware_build.build == 2


async def test_firmware_build_failure_does_not_cancel_counters(
    mock_modbus_unit: MockModbusUnit,
) -> None:
    """A missing F9.53 leaves F7 available and reports the failed component."""
    mock_modbus_unit.holding[0xF709] = [120, 3, 1120, 1, 150, 42]
    mock_modbus_unit.fail_read(0xF935, IllegalDataAddressError("no build"))
    device = SystemeVarHertzDevice(mock_modbus_unit)

    report = await device.async_update_info()

    assert report.updated == {"counters"}
    assert "firmware_build" in report.failed
    assert device.counters.run_hours == 120
    assert device.firmware_build.build is None


async def test_settings_plan_is_one_13_word_block(mock_modbus_unit: MockModbusUnit) -> None:
    """F0.00..F0.12 is a single 13-word request; Fd.06 is a separate one-word request."""
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_settings()

    events = mock_modbus_unit.read_events
    assert [(event.register_type, event.address, event.count) for event in events] == [
        ("holding", 0xF000, 13),
        ("holding", 0xFD06, 1),
    ]


async def test_info_plan_keeps_counters_and_build_apart(mock_modbus_unit: MockModbusUnit) -> None:
    """The F7 block and F9.53 are independent requests."""
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_info()

    events = mock_modbus_unit.read_events
    assert [(event.address, event.count) for event in events] == [
        (0xF709, 6),
        (0xF935, 1),
    ]
