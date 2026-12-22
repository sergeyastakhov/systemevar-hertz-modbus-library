"""Register components of the STV050 drive."""

from __future__ import annotations

from typing import TYPE_CHECKING

from modbus_connection.model import (
    Component,
    RegisterSpace,
    gauge,
    integer,
    raw_register,
)

from .const import (
    D0_BUS_SETPOINT,
    D0_DC_VOLTAGE,
    D0_FREQUENCY,
    D0_MOTOR_SPEED,
    D0_OUTPUT_CURRENT,
    D0_OUTPUT_POWER,
    D0_OUTPUT_VOLTAGE,
    D0_TARGET_FREQUENCY,
    D0_TORQUE,
    DC_VOLTAGE_SCALE,
    DEFAULT_CURRENT_RESOLUTION,
    F0_COMMAND_SOURCE,
    F0_FREQUENCY_SELECT,
    F0_FREQUENCY_SOURCE,
    F0_LOAD_TYPE,
    F0_MAX_FREQUENCY,
    F0_UPPER_FREQUENCY,
    F7_ENERGY,
    F7_POWERED_HOURS,
    F7_RUN_HOURS,
    F7_SOFTWARE_VERSION,
    F9_BUILD,
    FAULT_CODE,
    FD_CURRENT_RESOLUTION,
    FINE_CURRENT_RESOLUTION,
    FREQUENCY_SCALE,
    POWER_SCALE,
    STATUS_WORD,
    TORQUE_SCALE,
    FaultCode,
    OperationStatus,
)

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit


class _Stv050Component(Component):
    """Common read-plan limits for one STV050 component."""

    register_space: RegisterSpace = "holding"
    max_span: int = 16


class CurrentResolution(_Stv050Component):
    """The current scaling selected by ``Fd.06``."""

    register_ranges = ((FD_CURRENT_RESOLUTION, FD_CURRENT_RESOLUTION),)

    code = integer(FD_CURRENT_RESOLUTION, signed=False)
    """0 — 0,01 A per count; 1 — 0,1 A per count."""


class Readings(_Stv050Component):
    """The D0 monitor group, with current split by ``Fd.06``."""

    register_ranges = (
        (D0_FREQUENCY, D0_TORQUE),
        (D0_MOTOR_SPEED, D0_MOTOR_SPEED),
        (D0_BUS_SETPOINT, D0_BUS_SETPOINT),
    )

    frequency = gauge(D0_FREQUENCY, FREQUENCY_SCALE, signed=False, unit="Hz")
    """Output frequency."""

    target_frequency = gauge(D0_TARGET_FREQUENCY, FREQUENCY_SCALE, signed=False, unit="Hz")
    """Frequency requested by the active source."""

    dc_voltage = gauge(D0_DC_VOLTAGE, DC_VOLTAGE_SCALE, signed=False, unit="V")
    """DC-link voltage."""

    output_voltage = integer(D0_OUTPUT_VOLTAGE, signed=False, unit="V")
    """The drive's reported output voltage (not a calibrated true-RMS value)."""

    current_raw = raw_register(D0_OUTPUT_CURRENT)
    """Raw D0.04 current word; use :attr:`output_current` for an ampere value."""

    output_power = gauge(D0_OUTPUT_POWER, POWER_SCALE, signed=False, unit="kW")
    """Output power."""

    torque = gauge(D0_TORQUE, TORQUE_SCALE, signed=False, unit="%")
    """Motor torque."""

    motor_speed = integer(D0_MOTOR_SPEED, signed=False, unit="rpm")
    """Motor speed."""

    bus_setpoint = integer(D0_BUS_SETPOINT, signed=True)
    """Raw signed bus setpoint; 10000 is 100 % of ``F0.10``."""

    def __init__(
        self,
        unit: ModbusUnit,
        index: int = 1,
        *,
        current_resolution: CurrentResolution | None = None,
    ) -> None:
        """Create the component over the caller's unit."""
        super().__init__(unit, index)
        self._current_resolution = current_resolution

    @property
    def output_current(self) -> float | None:
        """Output current in amperes, using the last known ``Fd.06`` resolution."""
        raw = self.current_raw
        if raw is None:
            return None
        code = self._current_resolution.code if self._current_resolution is not None else None
        resolution = FINE_CURRENT_RESOLUTION if code == 1 else DEFAULT_CURRENT_RESOLUTION
        return raw * resolution


class Operation(_Stv050Component):
    """The operating-state word and its enum."""

    register_ranges = ((STATUS_WORD, STATUS_WORD),)

    status_word = integer(STATUS_WORD, signed=False)
    """Raw word from ``0x3000``."""

    @property
    def status(self) -> OperationStatus | None:
        """Operating state, or ``None`` before the first read or for an unknown code."""
        raw = self.status_word
        if raw is None:
            return None
        try:
            return OperationStatus(raw)
        except ValueError:
            return None


class Fault(_Stv050Component):
    """The drive fault code and its enum."""

    register_ranges = ((FAULT_CODE, FAULT_CODE),)

    fault_code = integer(FAULT_CODE, signed=False)
    """Raw word from ``0x8000``."""

    @property
    def code(self) -> FaultCode | None:
        """Known fault code, or ``None`` before the first read or for an unknown code."""
        raw = self.fault_code
        if raw is None:
            return None
        try:
            return FaultCode(raw)
        except ValueError:
            return None


class Settings(_Stv050Component):
    """The F0 control-source settings and their frequency limits."""

    register_ranges = ((F0_LOAD_TYPE, F0_UPPER_FREQUENCY),)

    load_type = integer(F0_LOAD_TYPE, signed=False)
    """1 — G type; 2 — P type."""

    command_source = integer(F0_COMMAND_SOURCE, signed=False)
    """0 — panel; 1 — terminals; 2 — Modbus."""

    frequency_source = integer(F0_FREQUENCY_SOURCE, signed=False)
    """Frequency source code; 9 is the bus setpoint."""

    frequency_select = integer(F0_FREQUENCY_SELECT, signed=False)
    """Source-selection code from F0.07."""

    max_frequency = gauge(F0_MAX_FREQUENCY, FREQUENCY_SCALE, signed=False, unit="Hz")
    """Maximum frequency F0.10; also the denominator for the setpoint percentage."""

    upper_frequency = gauge(F0_UPPER_FREQUENCY, FREQUENCY_SCALE, signed=False, unit="Hz")
    """Upper speed F0.12; it limits the actual output."""


class Counters(_Stv050Component):
    """F7 counters and the raw software-version register."""

    register_ranges = ((F7_RUN_HOURS, F7_ENERGY),)

    run_hours = integer(F7_RUN_HOURS, signed=False, unit="h")
    """Motor run hours."""

    software_version_raw = integer(F7_SOFTWARE_VERSION, signed=False)
    """Raw F7.11 version word."""

    powered_hours = integer(F7_POWERED_HOURS, signed=False, unit="h")
    """Hours under power."""

    energy = integer(F7_ENERGY, signed=False, unit="kWh")
    """Total energy."""


class FirmwareBuild(_Stv050Component):
    """The second half of the firmware version (F9.53)."""

    register_ranges = ((F9_BUILD, F9_BUILD),)

    build = integer(F9_BUILD, signed=False)
    """Raw F9.53 build value."""
