"""Measure the JPEG or WebP Kodak rate–distortion curve."""

import argparse
import csv
import io
import math
import time
from pathlib import Path

from PIL import Image, ImageChops


def measure(original, codec, quality):
    buffer = io.BytesIO()
    start = time.perf_counter()
    original.save(buffer, format=codec, quality=quality)
    encoded_at = time.perf_counter()
    length = buffer.tell()
    buffer.seek(0)
    with Image.open(buffer) as image:
        decoded = image.convert("RGB")
    decoded_at = time.perf_counter()
    if decoded.size != original.size:
        raise ValueError("Codec changed native dimensions")
    pixels = original.width * original.height
    histogram = ImageChops.difference(original, decoded).histogram()
    squared_error = sum((i % 256) ** 2 * count for i, count in enumerate(histogram))
    mse = squared_error / (3 * pixels)
    psnr = 10 * math.log10(255 ** 2 / mse) if mse else math.inf
    return (length, pixels, squared_error, 8 * length / pixels, psnr,
            encoded_at - start, decoded_at - encoded_at)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("codec", choices=["JPEG", "WEBP"])
    args = parser.parse_args()
    out = Path("outputs")
    out.mkdir(exist_ok=True)
    names = [f"kodim{i:02d}.png" for i in range(1, 25)]
    with (out / f"{args.codec.lower()}.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["image", "quality", "bytes", "pixels", "rgb_squared_error",
                         "bpp", "psnr_db", "encode_seconds", "decode_seconds"])
        for name in names:
            with Image.open(Path("outputs/kodak") / name) as image:
                original = image.convert("RGB")
            for quality in range(5, 96, 5):
                writer.writerow([name, quality, *measure(original, args.codec, quality)])
    print(f"{args.codec}: {len(names) * 19} encoded and decoded image-quality cases")


if __name__ == "__main__":
    main()
