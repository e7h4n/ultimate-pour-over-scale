# SPDX-License-Identifier: Apache-2.0
"""Exercise the board's actual request order without opening a serial device."""
import csv
from pathlib import Path
import struct

from feed import bank, stream


class Replay:
    baudrate = 115200

    def __init__(self, indices):
        self.requests = iter(["ART READY", *(f"ART GET {i}" for i in indices), "ART BANK mask=fff"])
        self.sent = []

    def readline(self, limit):
        return next(self.requests).encode()

    def write(self, packet):
        assert self.baudrate == 921600
        self.sent.append(struct.unpack_from("<I", packet)[0])
        return len(packet)

    def flush(self):
        pass


def check():
    packets = bank()
    order = list(range(9, 12)) + list(range(9))
    port = Replay(order)
    stream(port, packets, log=lambda line: None)
    assert port.sent == order

    # An out-of-order request must not send the wrong scene.
    port = Replay([9, 11])
    try:
        stream(port, packets, log=lambda line: None)
    except RuntimeError as error:
        assert str(error) == "out of order request" and port.sent == [9]
    else:
        raise AssertionError("unexpected card request accepted")

    # Tie the recorded board run to the frames produced from the committed assets.
    with Path("../board.csv").open() as src:
        rows = list(csv.DictReader(src))
    checks = [line.split()[1:] for line in Path("actual.txt").read_text().splitlines()]
    assert len(rows) == 2 * len(order) + 1
    for i, row in enumerate(rows):
        card = order[(i // 2) % len(order)]
        assert int(row["card_index"]) == card
        assert row["stage"] == ("IN", "OUT")[i % 2]
        assert row["visible_crc32"] == checks[card][i % 2]
        assert int(row["host_flags"]) == 0


if __name__ == "__main__":
    check()
