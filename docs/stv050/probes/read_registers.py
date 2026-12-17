"""Read-only Modbus RTU probe for the SystemeVar Hertz STV050 drive.

The script sends standard read requests (functions 0x03 or 0x04) only. It never
writes registers, changes the bus address or starts the drive. Raw frames go to
stdout and, when requested, to a log file so a finding can be replayed.
"""

from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

import serial

LOGGER = logging.getLogger("stv050.probe")
PARITY = {"N": serial.PARITY_NONE, "E": serial.PARITY_EVEN, "O": serial.PARITY_ODD}
STOPBITS = {1: serial.STOPBITS_ONE, 2: serial.STOPBITS_TWO}
INTER_FRAME_PAUSE = 0.012


def crc16(data: bytes) -> int:
    """Return the Modbus RTU CRC16 (polynomial 0xA001, initial value 0xFFFF)."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def build_request(address: int, function: int, start: int, count: int) -> bytes:
    """Build one read request."""
    body = bytes([address, function]) + start.to_bytes(2, "big") + count.to_bytes(2, "big")
    crc = crc16(body)
    return body + bytes([crc & 0xFF, crc >> 8])


def crc_ok(frame: bytes) -> bool:
    """Whether the frame carries a valid CRC."""
    if len(frame) < 4:
        return False
    crc = crc16(frame[:-2])
    return frame[-2] == crc & 0xFF and frame[-1] == crc >> 8


def describe(answer: bytes, function: int, count: int) -> str:
    """Turn a response into a readable line, or say why it is not one."""
    if len(answer) < 5:
        return "short/no response"
    if not crc_ok(answer):
        return "bad CRC"
    if answer[1] == function | 0x80:
        return f"Modbus exception 0x{answer[2]:02X}"
    if answer[1] != function:
        return f"unexpected function 0x{answer[1]:02X}"
    if answer[2] != count * 2 or len(answer) != 5 + count * 2:
        return f"unexpected length: byte count {answer[2]}, frame {len(answer)}"
    values = [
        int.from_bytes(answer[3 + index * 2 : 5 + index * 2], "big")
        for index in range(count)
    ]
    return " ".join(f"0x{value:04X} ({value})" for value in values)


def run(args: argparse.Namespace) -> int:
    """Read one block and print the frames."""
    request = build_request(args.address, args.function, args.start, args.count)
    expected = 5 + args.count * 2
    log_path = Path(args.log) if args.log else None
    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []

    def record(text: str) -> None:
        print(text)
        lines.append(text)

    with serial.Serial(
        args.port,
        args.baud,
        bytesize=8,
        parity=PARITY[args.parity],
        stopbits=STOPBITS[args.stopbits],
        timeout=args.timeout,
    ) as line:
        record(
            f"port={args.port} baud={args.baud} parity={args.parity} "
            f"stopbits={args.stopbits} address={args.address} "
            f"function=0x{args.function:02X} start=0x{args.start:04X} count={args.count}"
        )
        time.sleep(INTER_FRAME_PAUSE)
        line.reset_input_buffer()
        line.write(request)
        line.flush()
        started = time.monotonic()
        answer = line.read(expected)
        elapsed_ms = (time.monotonic() - started) * 1000.0
        record(f"tx: {request.hex(' ')}")
        record(f"rx ({elapsed_ms:.1f} ms): {answer.hex(' ') if answer else '-'}")
        record(f"result: {describe(answer, args.function, args.count)}")
        time.sleep(INTER_FRAME_PAUSE)
        # Late bytes after a short answer are worth seeing; do not lose them.
        extra = line.read(64)
        if extra:
            record(f"late: {extra.hex(' ')}")

    if log_path is not None:
        with log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines) + "\n")
    return 0


def main() -> int:
    """Parse arguments and run one read."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM6", help="serial port, default COM6")
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--parity", choices=sorted(PARITY), default="N")
    parser.add_argument("--stopbits", type=int, choices=sorted(STOPBITS), default=1)
    parser.add_argument("--address", type=int, default=1)
    parser.add_argument("--function", type=int, choices=(3, 4), default=3)
    parser.add_argument("--start", type=lambda value: int(value, 0), default=0x3000)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=0.5)
    parser.add_argument("--log", default="")
    args = parser.parse_args()
    if not 1 <= args.address <= 247:
        parser.error("address must be 1..247")
    if not 1 <= args.count <= 125:
        parser.error("count must be 1..125 (Modbus maximum for function 0x03)")
    LOGGER.debug("read request start=0x%04X count=%d", args.start, args.count)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
