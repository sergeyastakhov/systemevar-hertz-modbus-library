"""Decoding of the STV050 monitor group and operating state."""

from __future__ import annotations

import pytest
from modbus_connection import IllegalDataAddressError
from modbus_connection.mock import MockModbusUnit

from systemevar_hertz_modbus_library import (
    FaultCode,
    OperationStatus,
    SystemeVarHertzDevice,
)


def _fill_readings(unit: MockModbusUnit) -> None:
    """Populate a representative D0 monitor block and the two remote fields."""
    unit.holding[0x7000] = [250, 125, 3100, 220, 100, 5, 125]
    unit.holding[0x7013] = [1450]
    unit.holding[0x701C] = [5000]
    unit.holding[0x3000] = [1]
    unit.holding[0x8000] = [0x0010]


async def test_reads_measurements_state_and_fault(mock_modbus_unit: MockModbusUnit) -> None:
    """One readings poll decodes all D0 fields, status and fault code."""
    _fill_readings(mock_modbus_unit)
    device = SystemeVarHertzDevice(mock_modbus_unit)

    report = await device.async_update_readings()

    assert report.complete
    assert report.updated == {"readings", "operation", "fault"}
    assert device.readings.frequency == 25.0
    assert device.readings.target_frequency == 12.5
    assert device.readings.dc_voltage == 310.0
    assert device.readings.output_voltage == 220
    assert device.readings.output_current == 1.0
    assert device.readings.output_power == 0.5
    assert device.readings.torque == 12.5
    assert device.readings.motor_speed == 1450
    assert device.readings.bus_setpoint == 5000
    assert device.operation.status is OperationStatus.FORWARD
    assert device.operation.status_word == 1
    assert device.fault.code is FaultCode.COMMUNICATION_ERROR
    assert device.fault.fault_code == 0x0010


async def test_values_are_none_before_the_first_read(mock_modbus_unit: MockModbusUnit) -> None:
    """Nothing is invented before the drive has answered once."""
    device = SystemeVarHertzDevice(mock_modbus_unit)

    assert device.readings.frequency is None
    assert device.readings.output_current is None
    assert device.operation.status is None
    assert device.fault.code is None


async def test_zero_values_remain_numbers(mock_modbus_unit: MockModbusUnit) -> None:
    """A stopped drive reports zero, not an absent value."""
    _fill_readings(mock_modbus_unit)
    mock_modbus_unit.holding[0x7000] = [0, 0, 3256, 0, 0, 0, 0]
    mock_modbus_unit.holding[0x3000] = [3]
    mock_modbus_unit.holding[0x8000] = [0]

    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_readings()

    assert device.readings.frequency == 0.0
    assert device.readings.output_current == 0.0
    assert device.readings.output_power == 0.0
    assert device.operation.status is OperationStatus.STOP
    assert device.fault.code is FaultCode.NO_FAULT


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        pytest.param(1, OperationStatus.FORWARD, id="forward"),
        pytest.param(2, OperationStatus.REVERSE, id="reverse"),
        pytest.param(3, OperationStatus.STOP, id="stop"),
        pytest.param(0, None, id="unknown-zero"),
        pytest.param(4, None, id="unknown-four"),
        pytest.param(0xFFFF, None, id="unknown-max"),
    ],
)
async def test_status_decoding(
    mock_modbus_unit: MockModbusUnit,
    word: int,
    expected: OperationStatus | None,
) -> None:
    """Every documented state maps; an unknown word is kept but not guessed."""
    mock_modbus_unit.holding[0x3000] = [word]
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_readings()

    assert device.operation.status is expected
    assert device.operation.status_word == word


@pytest.mark.parametrize(
    ("word", "expected"),
    [
        pytest.param(0, FaultCode.NO_FAULT, id="none"),
        pytest.param(0x0010, FaultCode.COMMUNICATION_ERROR, id="communication"),
        pytest.param(0x001F, FaultCode.PID_FEEDBACK_OPEN, id="pid-feedback"),
        pytest.param(0x0001, None, id="unknown-reserved-one"),
        pytest.param(0x000C, None, id="unknown-reserved-twelve"),
        pytest.param(0x1234, None, id="unknown-random"),
        pytest.param(0xFFFF, None, id="unknown-max"),
    ],
)
async def test_fault_decoding(
    mock_modbus_unit: MockModbusUnit,
    word: int,
    expected: FaultCode | None,
) -> None:
    """Known fault codes map; an unknown code keeps its raw value."""
    mock_modbus_unit.holding[0x8000] = [word]
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_readings()

    assert device.fault.code is expected
    assert device.fault.fault_code == word


@pytest.mark.parametrize("code", list(FaultCode), ids=lambda code: code.name)
async def test_every_documented_fault_code_decodes(
    mock_modbus_unit: MockModbusUnit,
    code: FaultCode,
) -> None:
    """Every code in the documented fault table is decoded without a fallback."""
    mock_modbus_unit.holding[0x8000] = [int(code)]
    device = SystemeVarHertzDevice(mock_modbus_unit)

    await device.async_update_readings()

    assert device.fault.code is code
    assert device.fault.fault_code == int(code)


async def test_reading_plan_respects_the_16_word_limit(mock_modbus_unit: MockModbusUnit) -> None:
    """The D0 block is read in three bounded requests, not one over-long block."""
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_readings()

    events = [event for event in mock_modbus_unit.read_events if event.register_type == "holding"]
    assert [(event.address, event.count) for event in events] == [
        (0x7000, 7),
        (0x7013, 1),
        (0x701C, 1),
        (0x3000, 1),
        (0x8000, 1),
    ]
    assert all(event.count <= 16 for event in events)


async def test_a_failed_component_does_not_hide_the_others(
    mock_modbus_unit: MockModbusUnit,
) -> None:
    """An operation-word failure is reported while measurements still refresh."""
    _fill_readings(mock_modbus_unit)
    mock_modbus_unit.fail_read(0x3000, IllegalDataAddressError("no status"))
    device = SystemeVarHertzDevice(mock_modbus_unit)

    report = await device.async_update_readings()

    assert report.updated == {"readings", "fault"}
    assert "operation" in report.failed
    assert device.readings.frequency == 25.0
    assert device.operation.status is None


async def test_raw_dump_keeps_reserved_and_addressable_words(
    mock_modbus_unit: MockModbusUnit,
) -> None:
    """Reserved words are preserved in the raw dump instead of being zeroed."""
    _fill_readings(mock_modbus_unit)
    mock_modbus_unit.holding[0xF00B] = [0x2A30]
    device = SystemeVarHertzDevice(mock_modbus_unit)
    raw = await device.async_read_raw()

    assert raw["holding"][0xF00B] == 0x2A30
    assert raw["holding"][0x7000] == 250
    assert "holding" in raw


async def test_readings_do_not_write(mock_modbus_unit: MockModbusUnit) -> None:
    """A readings poll sends only reads."""
    seen: list[object] = []
    mock_modbus_unit.on_write(seen.append)
    device = SystemeVarHertzDevice(mock_modbus_unit)
    await device.async_update_readings()
    assert seen == []
