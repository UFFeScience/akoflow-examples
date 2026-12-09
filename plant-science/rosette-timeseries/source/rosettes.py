"""Track PlantCV tutorial rosettes and summarize the label series."""
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image

DATA = Path("/data")
OUT = Path("outputs")
OUT.mkdir(exist_ok=True)
STAMP = re.compile(r"\d{4}-\d\d-\d\d-\d\d-\d\d")


def time_index(folder):
    index = {}
    for path in (DATA / folder).glob("*.png"):
        timestamp = STAMP.search(path.name).group()
        if timestamp in index:
            raise ValueError(f"Duplicate timestamp in {folder}: {timestamp}")
        index[timestamp] = path
    return index


def stage():
    images, masks = time_index("img"), time_index("mask")
    if len(images) != 54 or images.keys() != masks.keys():
        raise ValueError("Expected 54 matched frame and mask timestamps")
    manifest = [[stamp, str(images[stamp]), str(masks[stamp])] for stamp in sorted(images)]
    (OUT / "frames.json").write_text(json.dumps(manifest, indent=2))
    with Image.open(manifest[0][1]) as sample:
        sample.thumbnail((750, 750))
        sample.save(OUT / "tray.png")


def frames():
    return json.loads((OUT / "frames.json").read_text())


def segment():
    from plantcv import plantcv as pcv

    dates = frames()
    image_paths = [row[1] for row in dates]
    masks = [row[2] for row in dates]
    first, _, _ = pcv.readimage(filename=image_paths[0])
    rois = pcv.roi.multi(img=first, coord=(285, 70), radius=23, spacing=(145, 155), nrows=4, ncols=3)
    contours = rois.contours[1::2]
    labels = pcv.segment_image_series(image_paths, masks, rois=contours, save_labels=False, ksize=3)
    if labels.shape != (*first.shape[:2], 54) or labels.max() > len(contours):
        raise ValueError(f"Unexpected label array: {labels.shape}")
    np.save(OUT / "labels.npy", labels)
    print(f"Segmented {labels.shape[-1]} frames with {len(contours)} tutorial seed regions")


def measure():
    labels = np.load(OUT / "labels.npy", mmap_mode="r")
    dates = frames()
    start = datetime.strptime(dates[0][0], "%Y-%m-%d-%H-%M")
    with (OUT / "growth.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["timestamp", "hours_since_first_frame", "label", "area_px"])
        for i, (timestamp, _, _) in enumerate(dates):
            hours = (datetime.strptime(timestamp, "%Y-%m-%d-%H-%M") - start).total_seconds() / 3600
            counts = np.bincount(labels[:, :, i].ravel(), minlength=13)
            writer.writerows((timestamp, hours, label, int(counts[label])) for label in range(1, 13))


def animate():
    labels = np.load(OUT / "labels.npy", mmap_mode="r")
    colors = np.array([(0, 0, 0), (255, 85, 85), (72, 222, 175), (80, 170, 255),
                       (241, 202, 90), (210, 116, 255), (242, 130, 65), (82, 229, 235),
                       (197, 220, 63), (255, 105, 180), (159, 150, 255), (255, 224, 170),
                       (118, 229, 117)], dtype=np.uint8)
    images = []
    for i, (_, rgb, _) in enumerate(frames()):
        with Image.open(rgb) as image:
            raw = np.array(image.convert("RGB"))
        lab = labels[:, :, i]
        visible = lab != 0
        raw[visible] = 0.52 * raw[visible] + 0.48 * colors[lab[visible]]
        overlay = Image.fromarray(raw)
        overlay.thumbnail((480, 480))
        images.append(overlay)
    images[-1].save(OUT / "final-overlay.png")
    images[0].save(OUT / "rosettes.gif", save_all=True, append_images=images[1:], duration=150, loop=0)


if __name__ == "__main__":
    {"stage": stage, "segment": segment, "measure": measure, "animate": animate}[sys.argv[1]]()
