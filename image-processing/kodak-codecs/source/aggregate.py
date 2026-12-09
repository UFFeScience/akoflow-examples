import csv
from pathlib import Path
from statistics import mean

from PIL import Image, ImageDraw

root = Path("outputs")
curves = {}
for codec in ("jpeg", "webp"):
    with (root / f"{codec}.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    expected = {(f"kodim{i:02d}.png", str(q)) for i in range(1, 25) for q in range(5, 96, 5)}
    keys = {(r["image"], r["quality"]) for r in rows}
    if len(rows) != len(expected) or keys != expected:
        raise ValueError(f"Incomplete or duplicate measurements: {codec}")
    curves[codec] = []
    for q in range(5, 96, 5):
        group = [r for r in rows if int(r["quality"]) == q]
        curves[codec].append((q, mean(float(r["bpp"]) for r in group),
                              mean(float(r["psnr_db"]) for r in group)))

with (root / "curves.csv").open("w", newline="") as stream:
    writer = csv.writer(stream)
    writer.writerow(["codec", "quality", "mean_bpp", "mean_psnr_db"])
    for codec, points in curves.items():
        writer.writerows((codec, *point) for point in points)

im = Image.new("RGB", (900, 510), "white")
draw = ImageDraw.Draw(im)
draw.text((65, 20), "Kodak benchmark: JPEG and WebP", fill="black", font_size=24)
all_points = [p for points in curves.values() for p in points]
xmax = max(p[1] for p in all_points)
bottom = int(min(p[2] for p in all_points))
top = int(max(p[2] for p in all_points)) + 1
draw.line((65, 65, 65, 445, 844, 445), fill="#333333", width=2)
for i in range(6):
    x = 65 + 779 * i / 5
    y = 445 - 380 * i / 5
    draw.text((x - 9, 452), f"{xmax*i/5:.2f}", fill="black")
    draw.text((30, y - 5), f"{bottom+(top-bottom)*i/5:.0f}", fill="black")
draw.text((365, 480), "Bits per pixel", fill="black", font_size=17)
draw.text((65, 48), "Mean RGB PSNR (dB)", fill="black")
for codec, points in curves.items():
    color = "#1e6eaa" if codec == "jpeg" else "#a14126"
    pixels = [(65 + 779*bpp/xmax, 445 - 380*(psnr-bottom)/(top-bottom)) for _, bpp, psnr in points]
    draw.line(pixels, fill=color, width=3)
    for x, y in pixels:
        draw.ellipse((x-3, y-3, x+3, y+3), fill=color)
    draw.text((700, 78 if codec == "jpeg" else 103), codec.upper(), fill=color, font_size=18)
im.save(root / "rate-distortion.png")
