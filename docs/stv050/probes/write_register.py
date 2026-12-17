"""Safe single-word writes to the STV050 control and setpoint registers.

The script sends function 0x06 and accepts the two documented write registers
used by the first library version: 0x1000 (frequency setpoint) and 0x2000
(control word). With --allow-ram-settings it also accepts the RAM copies of
F0.02, F0.03, F0.07, F0.10, F0.15, F0.16, F8.18, Fd.04 and C5.00..C5.03
(0x0002, 0x0003, 0x0007, 0x000A, 0x000F, 0x0010, 0x0812, 0x0D04,
0x4500..0x4503); the values revert after a power cycle. It never sends a
start/reverse command unless --allow-start is given. Without --confirm the
script only prints the frame that would be sent.

With --allow-eeprom-settings it also permits persistent EEPROM writes to
F0.02, F0.03, F0.07, F0.10, F0.15, F8.18, FA.38 and Fd.02/Fd.04 using their
normal parameter addresses. EEPROM writes survive a power cycle.
"""

from __future__ import annotations

import argparse
import time

import serial

from read_registers import PARITY, STOPBITS, crc_ok, crc16

INTER_FRAME_PAUSE = 0.012
CONTROL_REGISTER = 0x2000
SETPOINT_REGISTER = 0x1000
START_COMMANDS = {1, 2, 3, 4}
ALLOWED_REGISTERS = {SETPOINT_REGISTER, CONTROL_REGISTER}
RAM_SETTINGS = {
    0x0002: (0, 2),
    0x0003: (0, 9),
    0x0007: (0, 0xFFFF),
    0x000A: (500, 60000),
    0x000F: (0, 0xFFFF),
    0x0010: (0, 1),
    0x0812: (0, 1),
    0x0D04: (0, 600),
    0x4500: (0, 5990),
    0x4501: (0, 1),
    0x4502: (0, 2),
    0x4503: (0, 10),
}
EEPROM_SETTINGS = {
    0xF002: (0, 2),
    0xF003: (0, 9),
    0xF007: (0, 0xFFFF),
    0xF00A: (500, 60000),
    0xF00F: (0, 0xFFFF),
    0xF812: (0, 1),
    0xFA26: (0, 1),
    0xFD00: (0, 0xFFFF),
    0xFD01: (0, 0xFFFF),
    0xFD02: (0, 0xFFFF),
    0xFD03: (0, 0xFFFF),
    0xFD04: (0, 0xFFFF),
    0xFD05: (0, 0xFFFF),
    0xFD06: (0, 0xFFFF),
}


def build_write(address: int, register: int, value: int) -> bytes:
    """Build one function-0x06 request."""
    body = bytes([address, 0x06]) + register.to_bytes(2, "big") + value.to_bytes(2, "big")
    crc = crc16(body)
    return body + bytes([crc & 0xFF, crc >> 8])


def main() -> int:
    """Validate the request, optionally send it, and print the echo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM6")
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--parity", choices=sorted(PARITY), default="N")
    parser.add_argument("--stopbits", type=int, choices=sorted(STOPBITS), default=1)
    parser.add_argument("--address", type=int, default=1)
    parser.add_argument("--register", type=lambda value: int(value, 0), required=True)
    parser.add_argument("--value", type=lambda value: int(value, 0), required=True)
    parser.add_argument("--timeout", type=float, default=0.5)
    parser.add_argument("--confirm", action="store_true", help="actually send the write")
    parser.add_argument("--allow-start", action="store_true", help="allow commands 1..4")
    parser.add_argument(
        "--allow-ram-settings",
        action="store_true",
        help="allow RAM writes to F0/F8/Fd/C5 settings used by the bench",
    )
    parser.add_argument(
        "--allow-eeprom-settings",
        action="store_true",
        help="allow persistent EEPROM writes to F0/F8/FA/Fd settings used by the bench",
    )
    parser.add_argument("--log", default="")
    args = parser.parse_args()
    if not 1 <= args.address <= 247:
        parser.error("address must be 1..247")
    allowed = set(ALLOWED_REGISTERS)
    if args.allow_ram_settings:
        allowed.update(RAM_SETTINGS)
    if args.allow_eeprom_settings:
        allowed.update(EEPROM_SETTINGS)
    if args.register not in allowed:
        parser.error("register is not in the allowed set for this probe")
    if not 0 <= args.value <= 0xFFFF:
        parser.error("value must fit one 16-bit register")
    if args.register in RAM_SETTINGS:
        minimum, maximum = RAM_SETTINGS[args.register]
        if not minimum <= args.value <= maximum:
            parser.error(f"value for 0x{args.register:04X} must be {minimum}..{maximum}")
    if args.register in EEPROM_SETTINGS:
        minimum, maximum = EEPROM_SETTINGS[args.register]
        if not minimum <= args.value <= maximum:
            parser.error(f"value for 0x{args.register:04X} must be {minimum}..{maximum}")
    if args.register == CONTROL_REGISTER and args.value in START_COMMANDS and not args.allow_start:
        parser.error("start/reverse commands require --allow-start")
    if args.register == CONTROL_REGISTER and args.value not in {5, 6, 7, *START_COMMANDS}:
        parser.error("control word must be 1..7")

    request = build_write(args.address, args.register, args.value)
    line = (
        f"port={args.port} baud={args.baud} parity={args.parity} "
        f"stopbits={args.stopbits} address={args.address} "
        f"register=0x{args.register:04X} value={args.value} (0x{args.value:04X})"
    )
    print(line)
    print(f"tx: {request.hex(' ')}")
    log_lines = [line, f"tx: {request.hex(' ')}"]
    if not args.confirm:
        print("dry run: nothing sent; add --confirm")
        return 0

    with serial.Serial(
        args.port,
        args.baud,
        bytesize=8,
        parity=PARITY[args.parity],
        stopbits=STOPBITS[args.stopbits],
        timeout=args.timeout,
    ) as link:
        time.sleep(INTER_FRAME_PAUSE)
        link.reset_input_buffer()
        link.write(request)
        link.flush()
        started = time.monotonic()
        answer = link.read(8)
        elapsed_ms = (time.monotonic() - started) * 1000.0
        answer_text = answer.hex(" ") if answer else "-"
        print(f"rx ({elapsed_ms:.1f} ms): {answer_text}")
        log_lines.append(f"rx ({elapsed_ms:.1f} ms): {answer_text}")
        if not answer:
            result = "no response"
        elif answer == request and crc_ok(answer):
            result = "echoed"
        elif not crc_ok(answer):
            result = "bad CRC"
        else:
            result = "unexpected frame"
        print(f"result: {result}")
        log_lines.append(f"result: {result}")
        time.sleep(INTER_FRAME_PAUSE)
        extra = link.read(64)
        if extra:
            print(f"late: {extra.hex(' ')}")
            log_lines.append(f"late: {extra.hex(' ')}")
    if args.log:
        with open(args.log, "a", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(log_lines) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
