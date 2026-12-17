"""Build-time fetch of OpenML dataset 901 (fried) through opendataval; network is used only here."""
import hashlib, json, sys
from pathlib import Path
from opendataval.dataloader import DataFetcher

out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
f = DataFetcher("fried", random_state=42)
x, y = f.covar, f.labels
digest = hashlib.sha256(x.tobytes() + y.tobytes()).hexdigest()
meta = {"dataset": "fried", "openml_id": 901, "rows": int(x.shape[0]), "features": int(x.shape[1]),
        "array_sha256": digest, "source": "https://www.openml.org/d/901"}
(out / "fetch.json").write_text(json.dumps(meta, indent=1))
print(json.dumps(meta))
