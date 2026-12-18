"""Download pinned bias2fair-synth files (raw, by commit) and verify size + SHA-256. Code MIT."""
import hashlib, urllib.request
from pathlib import Path

COMMIT = "4287ad8f0a89cbb5f51ad6729d741b495392fab5"
FILES = {
    "LICENSE": (1071, "13fa994c8c8ebf584eac0ed3595c85210c0faaf462073344492c93a6d18c9bce"),
    "data/compas-scores-two-years.csv": (2546489, "c451db85908b2f7fef1d83203bedf6b71ecda0d5af468d82ae62178f91d0cc7d"),
    "utils/data_loader_compas.py": (1729, "5f1be3fef07465d77edd3f7e24e122ba9efb589d547eea11bd8b9ac2bc68be6c"),
    "utils/metrics.py": (3119, "d253495a6d81be578e104433823d51783e7c228a9c17dbb9ba9d52beff576102"),
    "scripts/run_experiment.py": (23983, "cc7df2edd1dd093d72f8af829cadaa4a73096332036c7c096a4ecace1aceea04"),
    "scripts/seed_manager.py": (408, "95f5d523c3b955db95ea5f6e1d80fd4608d6f477840c2c2c8ef0d2fbb7f19564"),
    "outputs/compas_results.csv": (194204, "8cc8eae5b79cb4a2797b856a403c254b97faf57e928a89b74eaac785ad837ea9"),
}
dst = Path("/app/upstream")
for name, (size, sha) in FILES.items():
    url = f"https://raw.githubusercontent.com/mlab-inf-ufrgs/bias2fair-synth/{COMMIT}/{name}"
    data = urllib.request.urlopen(url, timeout=120).read()
    assert len(data) == size, f"{name}: size {len(data)} != {size}"
    assert hashlib.sha256(data).hexdigest() == sha, f"{name}: sha256 mismatch"
    p = dst / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
(dst / "utils" / "__init__.py").write_text("")
print("upstream", COMMIT, "verified", len(FILES), "files")
