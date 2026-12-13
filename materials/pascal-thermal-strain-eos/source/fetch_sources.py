"""Fetch PASCal at the commit pinned by the issue (MJCliffe/PASCal, branch Live, MIT)."""
import io
import sys
import tarfile
import urllib.request
from pathlib import Path

REPO = "MJCliffe/PASCal"
COMMIT = "cc3916e39dd6be24e89ca544211eca3b0820a24f"


def main(target):
    dest = Path(target)
    dest.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(f"https://codeload.github.com/{REPO}/tar.gz/{COMMIT}", timeout=120) as response:
        data = response.read()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        top = archive.getmembers()[0].name.split("/")[0]
        if not top.endswith(COMMIT):
            raise SystemExit(f"Unexpected archive root {top}")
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
    print("fetched", REPO, COMMIT, "->", dest)


if __name__ == "__main__":
    main(sys.argv[1])
