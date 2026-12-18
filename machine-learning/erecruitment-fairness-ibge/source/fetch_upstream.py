"""Download the pinned upstream archive, verify size and SHA-256, unpack to /app/upstream."""
import hashlib, io, shutil, tarfile, urllib.request
from pathlib import Path

COMMIT = "7d2ebe25df9a11204a356ab5de3381254a908393"
URL = f"https://codeload.github.com/luizelemesmo/synthetic-erecruitment-datasets/tar.gz/{COMMIT}"
SHA256 = "49af281ba86d6ac31a82287108e368c0bfa64f6ef8b02233246e141f3cb67c1b"
SIZE = 5221004

data = urllib.request.urlopen(URL, timeout=120).read()
assert len(data) == SIZE, f"size {len(data)} != {SIZE}"
assert hashlib.sha256(data).hexdigest() == SHA256, "sha256 mismatch"
tmp = Path("/tmp/up"); tmp.mkdir(exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
    t.extractall(tmp, filter="data")
src = tmp / f"synthetic-erecruitment-datasets-{COMMIT}"
dst = Path("/app/upstream"); dst.mkdir()
for name in ["src", "configs", "LICENSE", "generate_dataset.py", "reports/comparative/master_fairness_table.md",
             "reports/comparative/statistical_tests_mannwhitney.md"]:
    p = src / name; q = dst / name; q.parent.mkdir(parents=True, exist_ok=True)
    (shutil.copytree if p.is_dir() else shutil.copy2)(p, q)
shutil.rmtree(tmp)
print("upstream", COMMIT, "verified")
