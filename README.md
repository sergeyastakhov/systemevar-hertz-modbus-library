# systemevar-hertz-modbus-library

Async Modbus RTU library for the **SystemeVar Hertz** variable frequency drives (series
**STV050**) from Systeme Electric. The family has 15 models from 0.4 to 30 kW, single-phase
220 V and three-phase 380 V; the instance available for verification is the single-phase
**STV050U22M2** (2.2 kW).

![SystemeVar Hertz STV050 family](https://raw.githubusercontent.com/sergeyastakhov/systemevar-hertz-modbus-library/main/docs/stv050/images/systemevar-hertz-stv050-family.png)

*The STV050 family; manufacturer illustration.*

The library is being prepared. The protocol facts, the register map and the open questions are
collected in [`docs/stv050/DEVICE-FACTS.md`](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/DEVICE-FACTS.md); the live verification
programme is in [`docs/stv050/BENCH-PLAN.md`](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/BENCH-PLAN.md). No public API exists
until the OpenSpec change is approved. The first live session on the STV050U22M2, without a motor,
is recorded in [`docs/stv050/RESEARCH-LOG.md`](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/RESEARCH-LOG.md) §5.

## Intended contract

- The caller owns the [`ModbusUnit`](https://home-assistant-libs.github.io/modbus-connection/)
  from `modbus-connection`; the library never opens or closes a connection and never imports Home
  Assistant.
- The drive is modelled with separated components: measurements from the `D0` monitor group,
  operation word and fault code, the `F0` control-source settings, the `Fd.06` current
  resolution, the `F7` counters and the `F9.53` firmware build. Each component refreshes on its
  own, so an unsupported register does not hide the rest of the drive.
- The drive answers functions `0x03` and `0x06` (one word write). The manual states a 12-word
  read limit, but the tested STV050U22M2 accepted blocks of 16 words and rejected 17.
  Reads are planned within that limit; writes are limited to the control word `0x2000` and the
  frequency setpoint `0x1000`.
- Missing or unsupported values are returned as `None`; values that the drive does not report
  never turn into a plausible-looking zero. Transport errors come from `modbus-connection`
  without wrapping.
- The frequency setpoint is accepted in hertz and converted to the drive's percentage of
  `F0.10`. Commands are written by explicit calls only; the library never changes the control
  sources, schedules commands, or repeats a start.
- The library only sends a command; it does not decide whether the drive is safe to command.
  On the tested drive a fault reset was followed by the drive starting without a new start
  command; the drive's `F8.18 = 0` allows a response to an active START at that moment. The
  library does not read or change `F8.18` or `FA.38`; callers must treat a reset as a physical
  action that can start the motor.

The drive does not report its model or serial number over Modbus. The library describes the
STV050 register map, not a specific model; all 15 models share the documented protocol.

## Dependencies and tests

The planned dependency is `modbus-connection>=4.12.4,<5`; the floor is the version pinned by
the `modbus` integration of Home Assistant 2026.10.4. The backend (tmodbus or pymodbus) is
chosen by the caller. The library is typed (`py.typed`); tests are planned on the mock backend
of `modbus-connection`, without hardware and without Home Assistant. Python 3.14.

## Documentation

- [Device facts and register map](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/DEVICE-FACTS.md)
- [Bench plan](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/BENCH-PLAN.md)
- [Connecting the bench](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/CONNECTION.md)
- [Research log](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/RESEARCH-LOG.md)
- [Manufacturer materials](https://github.com/sergeyastakhov/systemevar-hertz-modbus-library/blob/main/docs/stv050/sources/README.md)

## License

MIT.
