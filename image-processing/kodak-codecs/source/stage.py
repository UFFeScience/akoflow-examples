import urllib.request
from pathlib import Path

from PIL import Image

out = Path("outputs/kodak")
out.mkdir(parents=True, exist_ok=True)
for i in range(1, 25):
    name = f"kodim{i:02d}.png"
    path = out / name
    with urllib.request.urlopen(f"https://r0k.us/graphics/kodak/kodak/{name}", timeout=40) as source:
        path.write_bytes(source.read())
    with Image.open(path) as image:
        image.load()
        if image.size not in {(512, 768), (768, 512)}:
            raise ValueError(f"Unexpected dimensions for {name}: {image.size}")
print("Staged 24 Kodak images")
