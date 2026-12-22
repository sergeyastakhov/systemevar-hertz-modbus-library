# Changelog

## 0.1.0 - 2026-12-23

First release of the typed Modbus library for SystemeVar Hertz STV050 variable frequency drives.
The library uses a caller-owned `modbus-connection` unit and was verified on the STV050U22M2 with
firmware `V1.120-2`.

- Typed access to measurements, operating state, faults, control settings, counters, and firmware
  version.
- Separate polling for telemetry, settings, and device information, plus a raw register dump.
- Commands and frequency setpoints with input validation. The library does not change drive
  configuration or open the connection.
- Packaging, README, CI, and a mock-backend test suite with 100% coverage.
