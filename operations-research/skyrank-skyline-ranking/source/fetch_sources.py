"""Fetch SkyRank and its submodules at the commits pinned by the upstream repository."""
import io
import shutil
import sys
import tarfile
import urllib.request
from pathlib import Path

PINS = [
    ("Turlure-Nael-23018992/SkyRank", "45c50e88f907984b8a87874bab3ad3419d91e2d9", ""),
    ("Turlure-Nael-23018992/BBS-Python-3.x-", "ba2199e6db3af4879a9a0954db44197d11f73827", "external/BBS"),
    ("Turlure-Nael-23018992/R-Tree-Python-3.x-", "91c6bfaf887265e84e0b6227f52b3e9fdfe19163", "external/BBS/RTree"),
]


def main(target):
    root = Path(target)
    for repo, commit, sub in PINS:
        url = f"https://codeload.github.com/{repo}/tar.gz/{commit}"
        with urllib.request.urlopen(url, timeout=120) as response:
            data = response.read()
        dest = root / sub
        if dest.exists():
            shutil.rmtree(dest)
        dest.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
            top = archive.getmembers()[0].name.split("/")[0]
            if not top.endswith(commit):
                raise SystemExit(f"Unexpected archive root {top} for {commit}")
            for member in archive.getmembers():
                rel = member.name.split("/", 1)
                if len(rel) < 2 or not rel[1]:
                    continue
                member.name = rel[1]
                if member.isdir():
                    (dest / member.name).mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    path = dest / member.name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(archive.extractfile(member).read())
        print("fetched", repo, commit, "->", dest)


if __name__ == "__main__":
    main(sys.argv[1])
