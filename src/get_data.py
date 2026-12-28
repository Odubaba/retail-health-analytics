"""Download source files from a pinned commit and record their SHA-256 fingerprints."""
import hashlib, pathlib, urllib.request
COMMIT = "5b5d06192b9856edd04e4d405787af2f2e4a1fef"
BASE = f"https://raw.githubusercontent.com/bradleyboehmke/completejourney/{COMMIT}/"
FILES = ["data/transactions.rds", "data/products.rda", "data-raw/prep-data.R"]
raw = pathlib.Path("data/raw"); raw.mkdir(parents=True, exist_ok=True)
for f in FILES:
    dest = raw / pathlib.Path(f).name
    if not dest.exists():
        urllib.request.urlretrieve(BASE + f, dest)
    print(hashlib.sha256(dest.read_bytes()).hexdigest(), dest.name)
