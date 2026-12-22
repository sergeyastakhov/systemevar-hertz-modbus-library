"""The STV050 device object over a caller-owned ``ModbusUnit``."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import TYPE_CHECKING

from modbus_connection.model import Device, Raw, UpdateReport

from .components import (
    Counters,
    CurrentResolution,
    Fault,
    FirmwareBuild,
    Operation,
    Readings,
    Settings,
)
from .const import CONTROL_WORD, SETPOINT, Command

if TYPE_CHECKING:
    from modbus_connection import ModbusUnit

READINGS = ("readings", "operation", "fault")
SETTINGS = ("settings", "current_resolution")
INFO = ("counters", "firmware_build")
ALL = (*READINGS, *SETTINGS, *INFO)


class SystemeVarHertzDevice(Device):
    """One STV050 drive reached through a ``ModbusUnit``.

    The caller owns the connection and passes the unit. Measurements, control
    settings and informational registers refresh separately: an unsupported
    optional register can fail without hiding the rest of the drive.
    """

    def __init__(self, unit: ModbusUnit) -> None:
        """Wrap one unit of a Modbus link."""
        super().__init__(unit)
        self.current_resolution = CurrentResolution(unit)
        self.readings = Readings(unit, current_resolution=self.current_resolution)
        self.operation = Operation(unit)
        self.fault = Fault(unit)
        self.settings = Settings(unit)
        self.counters = Counters(unit)
        self.firmware_build = FirmwareBuild(unit)

    async def async_update_readings(self) -> UpdateReport:
        """Refresh telemetry, the operation state and the fault code."""
        return await self.async_poll(READINGS)

    async def async_update_settings(self) -> UpdateReport:
        """Refresh control sources, frequency limits and current resolution."""
        return await self.async_poll(SETTINGS)

    async def async_update_info(self) -> UpdateReport:
        """Refresh counters, the software-version word and the build."""
        return await self.async_poll(INFO)

    async def async_read_raw(self, names: Iterable[str] = ALL) -> Raw:
        """Read the selected components without decoding, keeping all addresses."""
        return await super().async_read_raw(names)

    @property
    def bus_setpoint_frequency(self) -> float | None:
        """Raw bus setpoint converted to hertz by ``F0.10``, preserving its sign."""
        raw = self.readings.bus_setpoint
        max_frequency = self.settings.max_frequency
        if raw is None or max_frequency is None:
            return None
        return raw / 10000 * max_frequency

    @property
    def firmware_version(self) -> str | None:
        """Firmware version from F7.11 and F9.53, e.g. ``V1.120-2``."""
        raw = self.counters.software_version_raw
        build = self.firmware_build.build
        if raw is None or build is None:
            return None
        version = f"V{raw // 1000}.{raw % 1000:03d}"
        if build > 0:
            version += f"-{build}"
        return version

    async def async_set_frequency(self, frequency_hz: float) -> None:
        """Write a non-negative frequency setpoint as percent of ``F0.10``.

        ``F0.12`` is an additional upper limit: the drive can clamp output lower
        than ``F0.10``. Both values must be known before a write. Negative
        frequencies are deliberately rejected; use :meth:`async_command` with
        :attr:`Command.REVERSE` for a direction change.
        """
        if isinstance(frequency_hz, bool) or not isinstance(frequency_hz, int | float):
            raise ValueError(f"frequency must be a number, not {frequency_hz!r}")
        try:
            value = float(frequency_hz)
        except OverflowError as err:
            raise ValueError(f"frequency must be finite, not {frequency_hz!r}") from err
        if not math.isfinite(value):
            raise ValueError(f"frequency must be finite, not {frequency_hz!r}")
        max_frequency = self.settings.max_frequency
        upper_frequency = self.settings.upper_frequency
        if (
            max_frequency is None
            or upper_frequency is None
            or max_frequency <= 0
            or upper_frequency <= 0
        ):
            raise ValueError("frequency limits are not available")
        effective_max = min(max_frequency, upper_frequency)
        if not 0 <= value <= effective_max:
            raise ValueError(
                f"frequency must be between 0 and {effective_max} Hz, not {frequency_hz!r}"
            )
        raw = round(value / max_frequency * 10000)
        await self.modbus_unit.write_register(SETPOINT, raw)

    async def async_command(self, command: Command) -> None:
        """Write one of the seven documented control-word commands."""
        if not isinstance(command, Command):
            raise ValueError(f"unknown command: {command!r}")
        await self.modbus_unit.write_register(CONTROL_WORD, int(command))
