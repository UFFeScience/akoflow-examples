"""Download the pinned ProMCDA sdist, verify its SHA-256 and unpack it to /opt (setup.py omits the subpackages)."""
import hashlib
import io
import json
import tarfile
import urllib.request

SHA = "dec1ae0dc32f96b9954bc91405d927abd5699d6f5f8c4493cc7be591905e5750"
meta = json.load(urllib.request.urlopen("https://pypi.org/pypi/ProMCDA/1.0.8/json", timeout=60))
url = next(f["url"] for f in meta["urls"] if f["packagetype"] == "sdist")
data = urllib.request.urlopen(url, timeout=60).read()
assert hashlib.sha256(data).hexdigest() == SHA, "checksum mismatch"
tarfile.open(fileobj=io.BytesIO(data)).extractall("/opt", filter="data")
