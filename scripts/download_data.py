"""Download the free public dataset used for the cross-dataset check.

NSL-KDD is distributed by the Canadian Institute for Cybersecurity (UNB) at
https://www.unb.ca/cic/datasets/nsl.html. This script pulls the two standard
files from a public mirror, verifies their SHA-256 digests and writes them to
data/nslkdd/.

Usage:
    python scripts/download_data.py            # download and verify
    python scripts/download_data.py --check    # verify files already present
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

MIRROR = "https://raw.githubusercontent.com/defcom17/NSL_KDD/master"
FILES = {
    "KDDTrain+.txt": "1b86d2f957b33082081bba410fe129b475efebcc13c9014c3f447c8271aadf95",
    "KDDTest+.txt": "fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84",
}
TARGET = Path(__file__).resolve().parents[1] / "data" / "nslkdd"


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="only verify files already on disk")
    args = parser.parse_args()
    TARGET.mkdir(parents=True, exist_ok=True)

    for name, expected in FILES.items():
        path = TARGET / name
        if not path.exists() and not args.check:
            url = f"{MIRROR}/{name}"
            print(f"downloading {url}")
            urllib.request.urlretrieve(url, path)
        if not path.exists():
            print(f"missing {path}")
            return 1
        actual = digest(path)
        status = "ok" if actual == expected else "MISMATCH"
        print(f"{name}: {path.stat().st_size:,} bytes, sha256 {actual[:16]}... {status}")
        if actual != expected:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
