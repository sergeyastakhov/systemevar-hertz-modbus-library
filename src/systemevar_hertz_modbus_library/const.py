"""Constants and enums for the SystemeVar Hertz STV050 register map."""

from __future__ import annotations

from enum import IntEnum
from typing import Final

MANUFACTURER: Final = "Systeme Electric"
MODEL: Final = "STV050"

# Monitor group D0 (holding registers, read with function 0x03).
D0_FREQUENCY: Final = 0x7000
D0_TARGET_FREQUENCY: Final = 0x7001
D0_DC_VOLTAGE: Final = 0x7002
D0_OUTPUT_VOLTAGE: Final = 0x7003
D0_OUTPUT_CURRENT: Final = 0x7004
D0_OUTPUT_POWER: Final = 0x7005
D0_TORQUE: Final = 0x7006
D0_MOTOR_SPEED: Final = 0x7013
D0_BUS_SETPOINT: Final = 0x701C

# Control and status registers.
SETPOINT: Final = 0x1000
CONTROL_WORD: Final = 0x2000
STATUS_WORD: Final = 0x3000
FAULT_CODE: Final = 0x8000

# Control-source settings and limits in group F0.
F0_LOAD_TYPE: Final = 0xF000
F0_COMMAND_SOURCE: Final = 0xF002
F0_FREQUENCY_SOURCE: Final = 0xF003
F0_FREQUENCY_SELECT: Final = 0xF007
F0_MAX_FREQUENCY: Final = 0xF00A
F0_UPPER_FREQUENCY: Final = 0xF00C

# Current resolution in group Fd.
FD_CURRENT_RESOLUTION: Final = 0xFD06

# Counters and version registers.
F7_RUN_HOURS: Final = 0xF709
F7_SOFTWARE_VERSION: Final = 0xF70B
F7_POWERED_HOURS: Final = 0xF70D
F7_ENERGY: Final = 0xF70E
F9_BUILD: Final = 0xF935

FREQUENCY_SCALE: Final = 0.1
DC_VOLTAGE_SCALE: Final = 0.1
POWER_SCALE: Final = 0.1
TORQUE_SCALE: Final = 0.1

DEFAULT_CURRENT_RESOLUTION: Final = 0.01
FINE_CURRENT_RESOLUTION: Final = 0.1


class OperationStatus(IntEnum):
    """The drive's operating direction or stop state in ``0x3000``."""

    FORWARD = 1
    REVERSE = 2
    STOP = 3


class Command(IntEnum):
    """The seven documented commands in the control word ``0x2000``."""

    FORWARD = 1
    REVERSE = 2
    JOG_FORWARD = 3
    JOG_REVERSE = 4
    COAST = 5
    RAMP_STOP = 6
    RESET_FAULT = 7


class FaultCode(IntEnum):
    """Documented drive fault codes from ``0x8000``."""

    NO_FAULT = 0x0000
    OVERCURRENT_ACCELERATION = 0x0002
    OVERCURRENT_DECELERATION = 0x0003
    OVERCURRENT_STEADY = 0x0004
    OVERVOLTAGE_ACCELERATION = 0x0005
    OVERVOLTAGE_DECELERATION = 0x0006
    OVERVOLTAGE_STEADY = 0x0007
    CONTROL_POWER_FAILURE = 0x0008
    UNDERVOLTAGE = 0x0009
    DRIVE_OVERLOAD = 0x000A
    MOTOR_OVERLOAD = 0x000B
    OUTPUT_PHASE_LOSS = 0x000D
    MODULE_OVERHEAT = 0x000E
    EXTERNAL_FAULT = 0x000F
    COMMUNICATION_ERROR = 0x0010
    CONTACTOR_FAULT = 0x0011
    CURRENT_SENSOR_FAULT = 0x0012
    AUTOTUNE_FAULT = 0x0013
    EEPROM_FAULT = 0x0015
    INVERTER_FAULT = 0x0016
    GROUND_FAULT = 0x0017
    MOTOR_HOURS_REACHED = 0x001A
    POWERED_HOURS_REACHED = 0x001D
    LOAD_SHEDDING = 0x001E
    PID_FEEDBACK_OPEN = 0x001F
    FAST_CURRENT_LIMIT_TIMEOUT = 0x0028
