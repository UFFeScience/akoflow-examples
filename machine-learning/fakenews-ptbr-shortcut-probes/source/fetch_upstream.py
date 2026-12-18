"""Download pinned inputs (by commit/revision) and verify size + SHA-256.
Code: guimesi/fake-news-ptbr-generalization @51b834e (MIT). Data: recogna-nlp/fakerecogna2-abstrativa @0247b2ef (MIT).
NLTK Portuguese stopword list: nltk_data stopwords.zip (verified by SHA-256)."""
import hashlib, urllib.request, zipfile, io
from pathlib import Path

C = "51b834e27b1a0d8adaaa78d96390b17a338a9259"
GH = f"https://raw.githubusercontent.com/guimesi/fake-news-ptbr-generalization/{C}/"
HF = "https://huggingface.co/datasets/recogna-nlp/fakerecogna2-abstrativa/resolve/0247b2ef7133d77d2dcceecbd4f8e26f40a1a713/"
FILES = {
    "LICENSE": (GH + "LICENSE", 1084, "461580242fb87919316dc115f8fb53455a2d05c68c6efaeb4163f9797792b12a"),
    "freeze/split_indices_official.csv": (GH + "outputs/freeze/split_indices_official.csv", 648542, "6ecd437e9d13db8dcbd1966fcfd68d1e994bf823f1c3d20ca81d544f1c95c778"),
    "freeze/23_shortcut_probes.csv": (GH + "outputs/freeze/metrics/23_shortcut_probes.csv", 347, "5f5e92a32bde63a7819c14834da19a1bb1bcaad87adcb3e512b3481ef5c2ebf0"),
    "freeze/16_final_results.csv": (GH + "outputs/freeze/metrics/16_final_results.csv", 2102, "06a3846e561333d5e06432bf3796b0a84d5b30667fbcc8ab5d3fce3c0d935117"),
    "freeze/13_bootstrap_ci.csv": (GH + "outputs/freeze/metrics/13_bootstrap_ci.csv", 1046, "536b8e9753ac17975a72b12e4c5c3bfc0a5b2d47bbc3614b7bff442400b789de"),
    "freeze/13_calibration.csv": (GH + "outputs/freeze/metrics/13_calibration.csv", 531, "71fc40dd629e549b6ec2ceb4fae58d8f777ed08ac9f2b716d40a19973c69994e"),
    "freeze/23_test_support_by_year.csv": (GH + "outputs/freeze/metrics/23_test_support_by_year.csv", 204, "754cb317f94d0bc40033a2927e5613d9759b6e73e5e2da8e209d5cf4c69ce89a"),
    "freeze/partition_distribution.csv": (GH + "outputs/freeze/partition_distribution.csv", 312, "d23145ff9e8126ada4dcbbcb6a7cae4023ee38632b4c78d70f7ff39e98d9c76d"),
    "src/shortcut_probes.py": (GH + "src/fakerecogna2/models/shortcut_probes.py", 6855, "2fff708a185304bc8fc3b18490e9dc7b09784914ca0ca95c812ee3a4654d3e36"),
    "src/baselines.py": (GH + "src/fakerecogna2/models/baselines.py", 5530, "268548bc2c8de1089026f972e25f1b408ae6ad9a03e38f778dd48fe4fce0fac7"),
    "data/fakerecogna_abstrativo.csv": (HF + "fakerecogna_abstrativo.csv", 42340001, "8abe40758203c96d11f9096e3f091383904e405a3ff4dfdb339452febf0a55f5"),
    "nltk/stopwords.zip": ("https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/packages/corpora/stopwords.zip", 37733, "48c0e52d8b52546e827f53761fb30300c0ab94f70660d28bd65ba0a86270946b"),
}
dst = Path("/app/upstream")
for name, (url, size, sha) in FILES.items():
    data = urllib.request.urlopen(url, timeout=300).read()
    assert len(data) == size, f"{name}: size {len(data)} != {size}"
    assert hashlib.sha256(data).hexdigest() == sha, f"{name}: sha256 mismatch"
    p = dst / name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
corp = Path("/usr/share/nltk_data/corpora"); corp.mkdir(parents=True, exist_ok=True)
zipfile.ZipFile(dst / "nltk/stopwords.zip").extractall(corp)
print("pinned inputs verified", len(FILES))
