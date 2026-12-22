"""Public constants match the documented STV050 register map."""

from __future__ import annotations

from systemevar_hertz_modbus_library import Command, FaultCode, OperationStatus, const


def test_register_addresses_match_device_map() -> None:
    """The code uses the D0, control, F0, Fd, F7 and F9 addresses from the facts."""
    expected = {
        "D0_FREQUENCY": 0x7000,
        "D0_TARGET_FREQUENCY": 0x7001,
        "D0_DC_VOLTAGE": 0x7002,
        "D0_OUTPUT_VOLTAGE": 0x7003,
        "D0_OUTPUT_CURRENT": 0x7004,
        "D0_OUTPUT_POWER": 0x7005,
        "D0_TORQUE": 0x7006,
        "D0_MOTOR_SPEED": 0x7013,
        "D0_BUS_SETPOINT": 0x701C,
        "SETPOINT": 0x1000,
        "CONTROL_WORD": 0x2000,
        "STATUS_WORD": 0x3000,
        "FAULT_CODE": 0x8000,
        "F0_LOAD_TYPE": 0xF000,
        "F0_COMMAND_SOURCE": 0xF002,
        "F0_FREQUENCY_SOURCE": 0xF003,
        "F0_FREQUENCY_SELECT": 0xF007,
        "F0_MAX_FREQUENCY": 0xF00A,
        "F0_UPPER_FREQUENCY": 0xF00C,
        "FD_CURRENT_RESOLUTION": 0xFD06,
        "F7_RUN_HOURS": 0xF709,
        "F7_SOFTWARE_VERSION": 0xF70B,
        "F7_POWERED_HOURS": 0xF70D,
        "F7_ENERGY": 0xF70E,
        "F9_BUILD": 0xF935,
    }
    assert {name: getattr(const, name) for name in expected} == expected


def test_register_scales_match_the_manual() -> None:
    """All decoded units use the same scales as the public data model."""
    assert const.FREQUENCY_SCALE == 0.1
    assert const.DC_VOLTAGE_SCALE == 0.1
    assert const.POWER_SCALE == 0.1
    assert const.TORQUE_SCALE == 0.1
    assert const.DEFAULT_CURRENT_RESOLUTION == 0.01
    assert const.FINE_CURRENT_RESOLUTION == 0.1


def test_commands_and_states_match_the_manual() -> None:
    """The command and state enums contain exactly the documented values."""
    assert {member.name: int(member) for member in Command} == {
        "FORWARD": 1,
        "REVERSE": 2,
        "JOG_FORWARD": 3,
        "JOG_REVERSE": 4,
        "COAST": 5,
        "RAMP_STOP": 6,
        "RESET_FAULT": 7,
    }
    assert {member.name: int(member) for member in OperationStatus} == {
        "FORWARD": 1,
        "REVERSE": 2,
        "STOP": 3,
    }


def test_fault_codes_match_the_documented_table() -> None:
    """The fault enum keeps every documented code and does not invent reserved ones."""
    assert {member.name: int(member) for member in FaultCode} == {
        "NO_FAULT": 0x0000,
        "OVERCURRENT_ACCELERATION": 0x0002,
        "OVERCURRENT_DECELERATION": 0x0003,
        "OVERCURRENT_STEADY": 0x0004,
        "OVERVOLTAGE_ACCELERATION": 0x0005,
        "OVERVOLTAGE_DECELERATION": 0x0006,
        "OVERVOLTAGE_STEADY": 0x0007,
        "CONTROL_POWER_FAILURE": 0x0008,
        "UNDERVOLTAGE": 0x0009,
        "DRIVE_OVERLOAD": 0x000A,
        "MOTOR_OVERLOAD": 0x000B,
        "OUTPUT_PHASE_LOSS": 0x000D,
        "MODULE_OVERHEAT": 0x000E,
        "EXTERNAL_FAULT": 0x000F,
        "COMMUNICATION_ERROR": 0x0010,
        "CONTACTOR_FAULT": 0x0011,
        "CURRENT_SENSOR_FAULT": 0x0012,
        "AUTOTUNE_FAULT": 0x0013,
        "EEPROM_FAULT": 0x0015,
        "INVERTER_FAULT": 0x0016,
        "GROUND_FAULT": 0x0017,
        "MOTOR_HOURS_REACHED": 0x001A,
        "POWERED_HOURS_REACHED": 0x001D,
        "LOAD_SHEDDING": 0x001E,
        "PID_FEEDBACK_OPEN": 0x001F,
        "FAST_CURRENT_LIMIT_TIMEOUT": 0x0028,
    }
