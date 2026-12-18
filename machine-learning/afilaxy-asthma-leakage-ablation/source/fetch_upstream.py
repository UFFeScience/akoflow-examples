"""Download the pinned afilaxy-ml archive, verify size and SHA-256, keep code, data and reference tables."""
import hashlib, io, shutil, tarfile, urllib.request
from pathlib import Path

COMMIT = "9a72061d65dc5d8dea41346b83ab2d8f5278d41b"  # tag eniac2026-versao-final
URL = f"https://codeload.github.com/herb-sin/afilaxy-ml/tar.gz/{COMMIT}"
SHA256 = "a05c8dac49d356b93d04edaff30c6b142a2082fd1928550bedd937439f6d3da6"
SIZE = 1332853

data = urllib.request.urlopen(URL, timeout=120).read()
assert len(data) == SIZE, f"size {len(data)} != {SIZE}"
assert hashlib.sha256(data).hexdigest() == SHA256, "sha256 mismatch"
tmp = Path("/tmp/up"); tmp.mkdir(exist_ok=True)
with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
    t.extractall(tmp, filter="data")
src = tmp / f"afilaxy-ml-{COMMIT}"
dst = Path("/app/upstream"); dst.mkdir()
for name in ["LICENSE", "asthma_disease_data.csv", "ablacao.py", "eniac_experiment.py", "tabela3_resultados.csv",
             "ablacao_resultados.csv", "ablacao_limiar_treino.csv", "ablacao_decomposicao.csv", "ERRATA.md"]:
    shutil.copy2(src / name, dst / name)
shutil.rmtree(tmp)
print("upstream", COMMIT, "verified")
