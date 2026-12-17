"""Build-time fetch with SHA-256 checks: pinned upstream scripts (MIT) and the WikiNoticias dump (CC BY 2.5)."""
import hashlib, os, sys, urllib.request
UA = {"User-Agent": "akoflow-community-explorer/1.0 (research workflow)"}
BASE = "https://raw.githubusercontent.com/Klaifer/PortugueseNewsDataset/ce7f1ed55afc7da163eb978118d2178f2f1f8868/"
UPSTREAM = {"extractor.py": "7c47da9433ae59edcad5c97a28ea27ace6843ada8d6731a4c793c36f69993c1e",
            "train_split.py": "db62ec1fa0139619e650ed3580a4dd06d82fea3ef3aa6ed9742d9108759214b2",
            "seletor.py": "f6d5f1ecbcc198db4828d297f07905f427cdff5197b6ca5309ddd77dba2c6608",
            "content/json/split_ids.csv": "455d95821295f9c90c6cd1ab613961834b2f98c3bc44fbabfba0e8c606f4d292",
            "LICENSE": "30530e53ce13d7c52be78898f7f0230440f9132ed583ea52e1bf7fba6c1f5569"}
DUMP = ("https://dumps.wikimedia.org/ptwikinews/20261201/ptwikinews-20261201-pages-articles.xml.bz2",
        "07872a9b50a00f231fcc4b2ab2b0f218622cdee8155940efc36e7d22f97c07c4")


def get(url, want, path):
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600).read()
    got = hashlib.sha256(data).hexdigest()
    assert got == want, (url, got)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, "wb").write(data)
    print(path, len(data), got)


if sys.argv[1] == "upstream":
    for name, want in UPSTREAM.items():
        get(BASE + name, want, "/app/upstream/" + name)
else:
    get(DUMP[0], DUMP[1], "/app/data/" + DUMP[0].rsplit("/", 1)[1])
