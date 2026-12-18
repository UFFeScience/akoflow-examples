"""Download the pinned upstream commit (MIT) of CristhianKapelinski/ocr-ptbr-benchmark and extract it."""
import io, sys, tarfile, urllib.request, shutil, pathlib
sha, dest = sys.argv[1], pathlib.Path(sys.argv[2])
url = f"https://codeload.github.com/CristhianKapelinski/ocr-ptbr-benchmark/tar.gz/{sha}"
data = urllib.request.urlopen(url, timeout=300).read()
tmp = pathlib.Path("/tmp/x"); tarfile.open(fileobj=io.BytesIO(data)).extractall(tmp)
src = next(tmp.iterdir()); shutil.move(str(src), dest); (dest / "UPSTREAM_COMMIT").write_text(sha + "\n")
print("fetched", sha, len(data))
