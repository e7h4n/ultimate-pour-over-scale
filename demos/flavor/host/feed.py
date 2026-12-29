# SPDX-License-Identifier: Apache-2.0
"""Feed host-prepared layers on an existing UART after a RAM-only boot."""
from pathlib import Path
import struct
import time
import zlib

BANK = Path(__file__).resolve().parents[1] / "build-host" / "layers.dat"


def bank(path=BANK):
    src = path.read_bytes()
    packets = []
    for index in range(12):
        number, size, raw_size, crc = struct.unpack_from("<IIII", src)
        if number != index or not 0 < size < 720896 or not 0 < raw_size < 1900000:
            raise ValueError("bad card header")
        block, src = src[:16 + size], src[16 + size:]
        raw = zlib.decompress(block[16:])
        if len(raw) != raw_size or zlib.crc32(raw) != crc:
            raise ValueError("layer checksum failed")
        packets.append(block)
    if src:
        raise ValueError("unexpected data after card 12")
    return packets


def stream(port, packets, log=print):
    """Use a verified board's already-open 115200 port immediately after MEM_END."""
    ready = False
    sent = 0
    deadline = time.monotonic() + 150
    port.timeout, port.write_timeout = 0.3, 14
    while time.monotonic() < deadline:
        line = port.readline(1024).decode("ascii", "replace").strip()
        if not line:
            continue
        log(line)
        if line == "ART READY":
            if ready:
                raise RuntimeError("board restarted")
            ready = True
            port.baudrate = 921600
        elif line.startswith("ART GET "):
            idx = int(line.split()[-1])
            if not ready or sent >= 12 or idx != (9 + sent) % 12:
                raise RuntimeError("out of order request")
            if port.write(packets[idx]) != len(packets[idx]):
                raise IOError("incomplete UART write")
            port.flush()
            sent += 1
        elif line.startswith("ART BANK "):
            if sent != 12 or "mask=fff" not in line:
                raise RuntimeError("incomplete bank")
            return
        elif any(m in line for m in ("ART FAIL", "ART EXIT", "CPU halted", "Guru Meditation")):
            raise RuntimeError(line)
    raise TimeoutError("RAM preview did not finish loading")
