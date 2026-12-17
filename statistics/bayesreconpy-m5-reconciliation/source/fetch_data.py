import hashlib, urllib.request, pathlib
URL="https://raw.githubusercontent.com/supsi-dacd-isaac/BayesReconPy/4dc89792c8ef5c230ff7905c16974dcad98a6149/data/M5_CA1_basefc.pkl"
SHA="b9ee320c531e1efadf46facac7a3dc5aa7dee547116f132cb5bfe19e372b3975"
p=pathlib.Path("/data/M5_CA1_basefc.pkl"); p.parent.mkdir(parents=True, exist_ok=True)
urllib.request.urlretrieve(URL, p)
d=p.read_bytes(); h=hashlib.sha256(d).hexdigest()
assert len(d)==76377329 and h==SHA, (len(d), h)
print("ok", len(d), h)
