"""Image-preparation download: SDWPF public 245-day CSV (CC BY 4.0, Figshare v2), verified by size and MD5."""
import hashlib, json, sys, urllib.request
from pathlib import Path

URL = "https://ndownloader.figshare.com/files/46005813"
MD5, SIZE = "8f0cc58c4b0d0fb809824035d05b4e76", 334304460
dest = Path(sys.argv[1]); dest.mkdir(parents=True, exist_ok=True)
target = dest / "sdwpf_245days_v1.csv"
digest = hashlib.md5()
with urllib.request.urlopen(URL, timeout=300) as response, open(target, "wb") as out:
    while True:
        block = response.read(1 << 20)
        if not block:
            break
        out.write(block); digest.update(block)
if target.stat().st_size != SIZE or digest.hexdigest() != MD5:
    raise SystemExit("SDWPF download failed size or MD5 verification")
(dest / "source.json").write_text(json.dumps({"doi": "10.6084/m9.figshare.24798654.v2", "file": "sdwpf_245days_v1.csv",
    "md5": MD5, "bytes": SIZE, "license": "CC BY 4.0", "url": URL}, indent=2, sort_keys=True) + "\n")
print("verified", MD5)
