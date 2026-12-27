"""Score flow records with a trained detector.

    python -m sdn_dos.predict --input dataset/combined_dataset.csv --output docs/results/scored-flows.csv

The input needs the columns the model was trained on. The output keeps every
input column and adds ``dos_probability`` and ``prediction``. Add --threshold to
move the operating point, and --encrypt-key to write an encrypted copy of the
alert log next to the plain one.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import joblib
import pandas as pd

from .secure import encrypt_file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="models/sdn-random-stats__random_forest.joblib")
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--encrypt-key", help="Fernet key file; writes <output>.enc when given")
    args = parser.parse_args()

    bundle = joblib.load(args.model)
    pipeline, features = bundle["pipeline"], bundle["features"]

    frame = pd.read_csv(args.input)
    missing = [column for column in features if column not in frame.columns]
    if missing:
        raise SystemExit(f"input is missing model features: {missing}")

    started = time.perf_counter()
    probabilities = pipeline.predict_proba(frame[features])[:, 1]
    elapsed = time.perf_counter() - started

    scored = frame.copy()
    scored["dos_probability"] = probabilities.round(6)
    scored["prediction"] = (probabilities >= args.threshold).astype(int)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    scored.to_csv(args.output, index=False)

    alerts = int(scored["prediction"].sum())
    rate = len(scored) / elapsed
    print(f"scored {len(scored):,} flows in {elapsed:.3f}s ({rate:,.0f} flows/s, {1e6 / rate:.1f} us per flow)")
    print(f"threshold {args.threshold}: {alerts:,} flagged as DoS ({alerts / len(scored) * 100:.2f}%)")
    print(f"written to {args.output}")

    if args.encrypt_key:
        encrypted = f"{args.output}.enc"
        encrypt_file(args.output, encrypted, args.encrypt_key)
        print(f"encrypted copy written to {encrypted}")


if __name__ == "__main__":
    main()
