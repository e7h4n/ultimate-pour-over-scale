"""Render all 80 seconds or a range of frames. Run from the film directory."""

import argparse
import subprocess
import time
from pathlib import Path

FPS = 24
TOTAL = 80 * FPS


def frames(start, end, require_gpu):
    from edit import frame
    from studio import Studio

    studio = None
    for index in range(start, end):
        # The pour uses a different linked shader pair and vertex arrays.
        pour = 1194 <= index < 1242
        if studio is None or studio.pour != pour:
            if studio is not None:
                studio.c.release()
            studio = Studio(pour=pour)
            renderer = studio.c.info["GL_RENDERER"]
            print("OpenGL renderer:", renderer, flush=True)
            if require_gpu and any(
                key in renderer.lower()
                for key in ("llvmpipe", "softpipe", "swrast", "software", "swiftshader")
            ):
                raise RuntimeError("Software renderer detected")
        yield frame(studio, index / FPS)


def encode(args):
    out = args.output
    temp = out.with_suffix(".part.mp4")
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1080x1440",
        "-r",
        str(FPS),
        "-i",
        "-",
    ]
    if args.audio:
        cmd += [
            "-i",
            str(args.audio),
            "-map",
            "0:v",
            "-map",
            "1:a:0",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-b:a",
            "256k",
            "-t",
            "80",
        ]
    cmd += [
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_primaries",
        "bt709",
        "-threads",
        "4",
        "-c:v",
        "libx264",
        "-crf",
        "15",
        "-preset",
        "veryfast",
        "-g",
        "48",
        "-movflags",
        "+faststart",
        str(temp),
    ]
    tick = time.monotonic()
    count = args.end - args.start
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for n, image in enumerate(frames(args.start, args.end, args.require_gpu), 1):
            proc.stdin.write(image.tobytes())
            if n == 1 or n % 48 == 0 or n == count:
                print(
                    f"{n}/{count} frames in {time.monotonic() - tick:.2f}s", flush=True
                )
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg encoding failed")
    temp.replace(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=int, default=0, help="first frame, zero-based")
    parser.add_argument("--end", type=int, default=TOTAL, help="exclusive last frame")
    parser.add_argument("--output", type=Path, default=Path("Float-35.mp4"))
    parser.add_argument("--audio", type=Path, help="optional full-length mix")
    parser.add_argument(
        "--still", type=Path, help="render only the start frame as a PNG"
    )
    parser.add_argument(
        "--require-gpu", action="store_true", help="reject common software rasterizers"
    )
    args = parser.parse_args()
    if not 0 <= args.start < args.end <= TOTAL:
        parser.error(f"Expected 0 <= start < end <= {TOTAL}")
    if args.audio and (args.start or args.end != TOTAL or args.still):
        parser.error("Audio requires a full-length render")
    if not all(Path(p).is_file() for p in ("ui.rgb", "fl.bgr", "volume.dat")):
        parser.error("Run python prepare.py first")
    if args.still:
        next(frames(args.start, args.start + 1, args.require_gpu)).save(
            args.still, format="PNG"
        )
    else:
        encode(args)


if __name__ == "__main__":
    main()
