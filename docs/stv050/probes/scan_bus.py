"""Read-only address scan for a SystemeVar Hertz STV050 on a Modbus RTU line.

Only function 0x03 (read holding registers) is sent. No writes, no broadcast
requests and no address changes. A response is reported with the raw frame and
the CRC checked, so an answer from another device is visible.
"""

from __future__ import annotations

import argparse
import time

import serial

from read_registers import PARITY, STOPBITS, build_request, crc_ok, describe

INTER_FRAME_PAUSE = 0.012


def main() -> int:
    """Parse arguments and scan the requested addresses."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM6")
    parser.add_argument("--baud", type=int, default=9600)
    parser.add_argument("--parity", choices=sorted(PARITY), default="N")
    parser.add_argument("--stopbits", type=int, choices=sorted(STOPBITS), default=1)
    parser.add_argument("--first", type=int, default=1)
    parser.add_argument("--last", type=int, default=32)
    parser.add_argument("--start", type=lambda value: int(value, 0), default=0x3000)
    parser.add_argument("--count", type=int, default=1)
    parser.add_argument("--timeout", type=float, default=0.2)
    parser.add_argument("--log", default="")
    args = parser.parse_args()
    if not 1 <= args.first <= args.last <= 247:
        parser.error("addresses must be within 1..247")
    if not 1 <= args.count <= 12:
        parser.error("count must be 1..12")

    expected = 5 + args.count * 2
    lines: list[str] = []

    def record(text: str) -> None:
        print(text)
        lines.append(text)

    record(
        f"port={args.port} baud={args.baud} parity={args.parity} "
        f"stopbits={args.stopbits} addresses={args.first}..{args.last} "
        f"start=0x{args.start:04X} count={args.count}"
    )
    with serial.Serial(
        args.port,
        args.baud,
        bytesize=8,
        parity=PARITY[args.parity],
        stopbits=STOPBITS[args.stopbits],
        timeout=args.timeout,
    ) as line:
        for address in range(args.first, args.last + 1):
            request = build_request(address, 0x03, args.start, args.count)
            time.sleep(INTER_FRAME_PAUSE)
            line.reset_input_buffer()
            line.write(request)
            line.flush()
            answer = line.read(expected)
            if answer:
                record(
                    f"addr={address} tx={request.hex(' ')} "
                    f"rx={answer.hex(' ')} result={describe(answer, 0x03, args.count)} "
                    f"crc={'ok' if crc_ok(answer) else 'bad'}"
                )
        time.sleep(INTER_FRAME_PAUSE)

    if args.log:
        with open(args.log, "a", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(lines) + "\n")
    no_answer = not any("rx=" in line for line in lines)
    record("scan complete: no answer from any address" if no_answer else "scan complete")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
