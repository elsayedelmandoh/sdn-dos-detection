"""Optional encryption for alert logs, using the Fernet scheme.

The original coursework encrypted the dataset with Fernet before analysis. Here
the same primitive protects the alert log the detector writes, so a log can sit
on a shared host without exposing which flows were flagged.

    python -m sdn_dos.secure --mode encrypt --key models/alert.key --source alerts.csv --target alerts.csv.enc
    python -m sdn_dos.secure --mode decrypt --key models/alert.key --source alerts.csv.enc --target alerts.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

from cryptography.fernet import Fernet


def generate_key(path: str | Path) -> Path:
    """Write a new Fernet key to ``path`` and return it."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(Fernet.generate_key())
    return target


def load_key(path: str | Path) -> bytes:
    return Path(path).read_bytes().strip()


def encrypt_file(source: str | Path, target: str | Path, key_path: str | Path) -> int:
    payload = Path(source).read_bytes()
    Path(target).write_bytes(Fernet(load_key(key_path)).encrypt(payload))
    return len(payload)


def decrypt_file(source: str | Path, target: str | Path, key_path: str | Path) -> int:
    payload = Fernet(load_key(key_path)).decrypt(Path(source).read_bytes())
    Path(target).write_bytes(payload)
    return len(payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", required=True, choices=["keygen", "encrypt", "decrypt"])
    parser.add_argument("--key", required=True)
    parser.add_argument("--source")
    parser.add_argument("--target")
    args = parser.parse_args()

    if args.mode == "keygen":
        print(f"key written to {generate_key(args.key)}")
        return
    if not args.source or not args.target:
        raise SystemExit("--source and --target are required for encrypt and decrypt")
    if args.mode == "encrypt":
        size = encrypt_file(args.source, args.target, args.key)
        print(f"encrypted {size:,} bytes of {args.source} into {args.target}")
    else:
        size = decrypt_file(args.source, args.target, args.key)
        print(f"decrypted {size:,} bytes of {args.source} into {args.target}")


if __name__ == "__main__":
    main()
