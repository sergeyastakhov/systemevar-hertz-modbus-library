# systemevar-hertz-modbus-library

Async Modbus RTU library for the **SystemeVar Hertz** variable frequency drives (series
**STV050**) from Systeme Electric. The family has 15 models from 0.4 to 30 kW, single-phase
220 V and three-phase 380 V; the instance available for verification is the single-phase
**STV050U22M2** (2.2 kW).

![SystemeVar Hertz STV050 family](https://raw.githubusercontent.com/sergeyastakhov/systemevar-hertz-modbus-library/main/docs/stv050/images/systemevar-hertz-stv050-family.png)

*The STV050 family; manufacturer illustration.*

Built on [`modbus-connection`](https://home-assistant-libs.github.io/modbus-connection/): the
caller owns the connection and hands over a `ModbusUnit`. The library never opens a socket or a
serial port and has no dependency on Home Assistant.

The protocol facts, register map, live-session results and open questions are in
[`docs/stv050/DEVICE-FACTS.md`](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/DEVICE-FACTS.md);
the bench programme is in [`BENCH-PLAN.md`](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/BENCH-PLAN.md),
and the experiment history is in [`RESEARCH-LOG.md`](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/RESEARCH-LOG.md).

## Install

```bash
pip install systemevar-hertz-modbus-library
```

## Use

Read telemetry, then control the drive through explicit calls:

```python
import asyncio

from modbus_connection import ModbusSerialParams
from modbus_connection.tmodbus import ModbusConnection
from systemevar_hertz_modbus_library import Command, SystemeVarHertzDevice


async def main() -> None:
    params = ModbusSerialParams(device="/dev/ttyUSB0", baudrate=9600)
    connection = ModbusConnection(params)
    try:
        device = SystemeVarHertzDevice(connection.for_unit(1))

        await device.async_update_readings()
        print(device.readings.frequency, device.fault.code)

        await device.async_update_settings()
        print(device.settings.max_frequency, device.settings.upper_frequency)

        await device.async_set_frequency(25.0)
        await device.async_command(Command.RESET_FAULT)
    finally:
        await connection.close()


asyncio.run(main())
```

`async_set_frequency()` needs both `F0.10` and `F0.12` to have been read: `F0.10` is the
maximum frequency and the percentage base, while `F0.12` is an independent upper speed that
can limit the real output. Reversing is a separate command, not a negative frequency. Negative
values read from `D0.28` preserve their sign and mean reverse on the tested drive.

`async_update_info()` reads the counters and the firmware build separately; `F7.07` is
intentionally not exposed because the tested 220 V drive returns 0 for it.

## What it exposes

| Attribute | Meaning |
|---|---|
| `readings.frequency`, `.target_frequency` | output and requested frequency, Hz |
| `readings.dc_voltage`, `.output_voltage` | DC-link and drive-reported output voltage, V |
| `readings.output_current` | output current, A, scaled by `Fd.06` |
| `readings.output_power`, `.torque`, `.motor_speed` | power in kW, torque in %, speed in rpm |
| `readings.bus_setpoint` | raw signed bus setpoint (10000 = 100 % of `F0.10`) |
| `operation.status`, `.status_word` | enum `OperationStatus` and raw `0x3000` |
| `fault.code`, `.fault_code` | enum `FaultCode` and raw `0x8000` |
| `settings.load_type`, `.command_source`, `.frequency_source`, `.frequency_select` | raw F0 codes |
| `settings.max_frequency`, `.upper_frequency` | `F0.10` and `F0.12`, Hz |
| `current_resolution.code` | raw `Fd.06` value |
| `counters.run_hours`, `.powered_hours`, `.energy` | F7 counters |
| `counters.software_version_raw`, `firmware_build.build` | raw `F7.11` and `F9.53` |
| `bus_setpoint_frequency` | signed D0.28 setpoint converted with `F0.10`, Hz |
| `firmware_version` | e.g. `V1.120-2`, built from `F7.11` and `F9.53` |

Every value is `None` until its subsystem has been read successfully. Zero is a real value.
`async_update_readings()`, `async_update_settings()` and `async_update_info()` return an
`UpdateReport`; an unsupported optional register is reported without hiding the other
components.

The tested drive supports functions `0x03` and `0x06` (one-word writes) and accepts reads up
to 16 words, although the manual states 12. Writes are limited to the control word `0x2000`
and the frequency setpoint `0x1000`; the library never changes `F0/Fd/F7/F9` settings or the
bus address.

## Safety

The library only sends the requested command; it does not decide whether the drive is safe to
command. Clearing a fault can be followed by the drive starting on the tested unit because
`F8.18 = 0` responds to an active START. Check the drive and mechanism before resetting a
fault. The library does not read or change `F8.18` or `FA.38`.

## Limitations

- Only the single-phase STV050U22M2 with firmware `V1.120-2` has been verified. Other STV050
  models and firmware versions are not tested; optional registers such as `Fd.06` and `F9.53`
  may be unavailable. Such failures are reported per component and are not replaced with guessed
  measurements.
- The verified drive has no readable serial number. An integration must build device identity
  from the bus link and unit address instead.
- The confirmed write functions are `0x06` for the setpoint and control word only. Reads are
  limited to 16 words per request. No configuration register or bus address is writable through
  this library.
- Some measurement, counter and protection questions remain open; they are listed in
  [`DEVICE-FACTS.md`](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/DEVICE-FACTS.md)
  and the evidence is recorded in
  [`RESEARCH-LOG.md`](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/RESEARCH-LOG.md).

## Tests

Tests run against the in-memory backend of `modbus-connection`; no hardware or Home Assistant
is needed:

```bash
pip install -e ".[test]"
pytest
```

The project is MIT licensed. Source and issues:
<https://github.com/sergeyastakhov/systemevar-hertz-modbus-library>.
Release history: [CHANGELOG.md](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/CHANGELOG.md).
