# SPDX-License-Identifier: Apache-2.0
"""Load the demo via a selected P4 ROM UART, keeping the port open for the artwork."""
import argparse
from pathlib import Path

from esptool.bin_image import LoadFirmwareImage
from esptool.targets.esp32p4 import ESP32P4ROM
import serial

from feed import bank, stream


IMAGE = Path(__file__).resolve().parents[1] / "build-ram" / "flavor_motion.bin"
# Stay below the P4 ROM downloader's own data in internal RAM and LP RAM.
RAM = ((0x30100000, 0x30102000), (0x4FF00000, 0x4FFA9000), (0x50108000, 0x5010FA80))


def checked_image():
    image = LoadFirmwareImage("esp32p4", str(IMAGE))
    if image.chip_id != ESP32P4ROM.IMAGE_CHIP_ID or not 300 <= image.min_rev_full <= image.max_rev_full <= 399:
        raise ValueError("expected ESP32-P4 v3.x firmware")
    if image.checksum != image.calculate_checksum() or not image.append_digest or image.stored_digest != image.calc_digest:
        raise ValueError("firmware integrity check failed")
    for segment in image.segments:
        end = segment.addr + len(segment.data)
        if not any(low <= segment.addr < end <= high for low, high in RAM):
            raise ValueError(f"segment outside usable RAM at {segment.addr:#x}")
    if not any(seg.addr <= image.entrypoint < seg.addr + len(seg.data) for seg in image.segments):
        raise ValueError("entry point outside the image")
    return image


def start(rom, image):
    rom.connect()
    if rom.sync_stub_detected or rom.get_chip_id() != ESP32P4ROM.IMAGE_CHIP_ID:
        raise RuntimeError("expected the ESP32-P4 ROM downloader")
    revision = rom.get_chip_revision()
    if not image.min_rev_full <= revision <= image.max_rev_full or rom.get_crystal_freq() != 40:
        raise RuntimeError("board revision or crystal frequency mismatch")
    chunk = rom.ESP_RAM_BLOCK
    for segment in image.segments:
        data = segment.data
        rom.mem_begin(len(data), (len(data) + chunk - 1) // chunk, chunk, segment.addr)
        for offset in range(0, len(data), chunk):
            rom.mem_block(data[offset:offset + chunk], offset // chunk)
    rom.mem_finish(image.entrypoint)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="validate local files without opening a port")
    group.add_argument("--port", help="reset the chosen P4-NANO with P4 Link R1 and run this demo")
    args = parser.parse_args()
    packets = bank()
    image = checked_image()
    print(f"{len(image.segments)} RAM segments, {len(packets)} cards")
    if args.check:
        return
    with serial.Serial(args.port, 115200, exclusive=True, timeout=0.3) as port:
        start(ESP32P4ROM(port), image)
        stream(port, packets)


if __name__ == "__main__":
    main()
