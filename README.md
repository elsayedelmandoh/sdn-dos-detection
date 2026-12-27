# SDN DoS Detection

Detection of denial-of-service floods in software-defined network traffic, built on OpenFlow flow statistics alone, with the detector measured on four different splits and on a second public benchmark.

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Datasets](#datasets)
- [Setup](#setup)
- [Usage](#usage)
- [Results](#results)
- [Project Structure](#project-structure)
- [Documentation](#documentation)
- [Contributing](#contributing)
- [Author](#author)

## Overview

A software-defined network keeps a counter for every flow that crosses its switches: packets, bytes, duration, packet-ins, per-flow rates. A denial-of-service flood distorts those counters long before it takes a service down, which makes the counters a usable signal for detection at the data plane.

This project turns that idea into a working detector. It trains four classifiers on flow records, evaluates them the way the original study did and then on three harder splits that a random train/test split hides, and repeats the pipeline on NSL-KDD so the result is not tied to a single dataset. Every number in this README comes from `docs/results/metrics.json`, written by the training run itself, together with the SHA-256 of the data file and the exact split it was measured on.

The repository started as coursework: a paper and a PyCaret notebook (`docs/paper/dos-detection-paper.docx` and `notebooks/sdn_dos_detection.ipynb`). The paper reported 0.9999 accuracy on a random 80/20 split. That number reproduces here, and the rest of the repository answers the question it leaves open: how much of it survives when the test traffic is not drawn from the same pool as the training traffic.

## Key Features

- **Flow-statistics model.** 17 features that a switch reports (packets, bytes, duration, per-flow rates, protocol, port), with host and switch identifiers removed so the model is not memorising the testbed.
- **Four classifiers.** Logistic regression, decision tree, random forest and histogram gradient boosting, trained through one pipeline.
- **Four evaluation splits.** Random 80/20, five-fold cross-validation, unseen source host, and time-ordered (the last 20% of the capture is the test set).
- **Second benchmark.** The same pipeline on NSL-KDD with its official `KDDTrain+` to `KDDTest+` split, which contains attack types the training file never shows.
- **Traceable results.** Each experiment appends to `docs/results/metrics.json` with its data fingerprint, split definition and label counts; figures are regenerated from the saved predictions.
- **Scoring CLI.** `sdn_dos.predict` scores a CSV of flows at about 163,000 flows per second (6.1 microseconds per flow) on the machine described in `docs/results/metrics.json`.
- **HTTP service.** `sdn_dos.serve` exposes `/health` and `/score` over the standard library for wiring the detector into a controller.
- **Encrypted alert log.** Optional Fernet encryption for the scored output, the encryption step carried over from the original coursework.
- **Test suite.** `pytest` covers the data loader, the feature sets, the metrics, a fitted pipeline and the encryption round trip.

## Datasets

### SDN flow dataset (`dataset/combined_dataset.csv`)

| Property | Value |
| --- | --- |
| Records read | 104,345 |
| Records analysed | 103,839 after dropping 506 rows with missing cells |
| Benign / DoS | 63,335 / 40,504 (DoS 39.0%) |
| Columns | 24 flow features plus the binary label |
| Constant columns | `A1`, `A2` (dropped) |
| Topology | 10 switches, 19 source hosts, 18 destinations |
| SHA-256 | `73c5284cb1f0406e5b4f54badb219bf44052dee2709ea8d4493dd2708ae8228e` |

The file ships with the repository, so no download is needed for the main experiments.

### NSL-KDD (`data/nslkdd/`)

Downloaded from a public mirror of the KDD Cup 1999 derivative distributed by the Canadian Institute for Cybersecurity, with digests verified by the script:

```bash
python scripts/download_data.py
```

| File | Records read | Records kept | Benign / DoS |
| --- | --- | --- | --- |
| `KDDTrain+.txt` | 125,973 | 113,270 | 67,343 / 45,927 |
| `KDDTest+.txt` | 22,544 | 17,171 | 9,711 / 7,460 |

Records kept are normal traffic and the eleven DoS attack types; probe, R2L and U2R records are dropped so the task is binary DoS detection in both datasets.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/download_data.py     # NSL-KDD, digest-checked
```

Python 3.10, scikit-learn 1.7.2, pandas 2.3.3 and numpy 2.2.6 were used for the recorded results.

## Usage

```bash
# Train and evaluate on the SDN dataset (writes docs/results/metrics.json)
PYTHONPATH=src python -m sdn_dos.train --experiment sdn-random-stats
PYTHONPATH=src python -m sdn_dos.train --experiment sdn-random-all
PYTHONPATH=src python -m sdn_dos.train --experiment sdn-unseen-host,sdn-time-ordered
PYTHONPATH=src python -m sdn_dos.train --experiment sdn-cv
PYTHONPATH=src python -m sdn_dos.train --experiment nslkdd
PYTHONPATH=src python -m sdn_dos.train --experiment thresholds

# Rebuild the tables and figures from the stored results
PYTHONPATH=src python -m sdn_dos.report

# Score a CSV of flows
PYTHONPATH=src python -m sdn_dos.predict --input dataset/combined_dataset.csv --output /tmp/scored-flows.csv

# Serve the detector
PYTHONPATH=src python -m sdn_dos.serve --port 8080
curl -s localhost:8080/health

# Tests
PYTHONPATH=src python -m pytest -q tests
```

`--experiment all` runs everything. Models are written to `models/` and are not committed; `python -m sdn_dos.train` recreates them.

## Results

All results use the flow-statistics feature set unless a row says otherwise. Thresholds are 0.5 throughout; the operating-point tables in `docs/results/threshold_sweep.csv` show the precision and recall at other thresholds.

### Random split, 80/20 (the original protocol)

83,071 training flows and 20,768 test flows, stratified: 12,667 benign and 8,101 DoS in the test half.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | False positives | False negatives |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Logistic regression | 0.7564 | 0.6630 | 0.7634 | 0.7097 | 0.8306 | 3,143 | 1,917 |
| Decision tree | 0.9995 | 0.9986 | 1.0000 | 0.9993 | 1.0000 | 11 | 0 |
| Random forest | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 | 0 |
| Histogram gradient boosting | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 | 0 |

Adding the five identifier columns back (source, destination, switch, timestamp, pair-flow) changes nothing: the random forest stays at 1.0000 and the decision tree reaches 0.9999.

### Five-fold cross-validation

Five stratified folds over all 103,839 flows, flow-statistics features.

| Model | Accuracy | F1 | ROC-AUC |
| --- | --- | --- | --- |
| Random forest | 0.9999 ± 0.0001 | 0.9999 ± 0.0001 | 1.0000 ± 0.0000 |
| Decision tree | 0.9995 ± 0.0002 | 0.9994 ± 0.0002 | 0.99997 ± 0.00003 |

### Splits that break the random-split optimism

Random forest, flow-statistics features.

| Split | Train / test | Accuracy | Precision | Recall | F1 | ROC-AUC | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Unseen source host | 76,381 / 27,458 | 0.9876 | 0.9714 | 0.9784 | 0.9749 | 0.9993 | 195 | 146 |
| Time-ordered | 83,071 / 20,768 | 0.9386 | 0.8852 | 0.8635 | 0.8742 | 0.9874 | 575 | 701 |

The unseen-host split trains on 15 hosts and tests on 4 hosts that never appear in training. The time-ordered split trains on the first 80% of the capture (flow timestamps 2,488 to 35,662) and tests on the last 20% (35,676 to 42,935).

![Random forest across the four SDN splits](docs/images/split-comparison-random-forest.png)

### NSL-KDD, official split

113,270 training records and 17,171 test records, with attack types in the test file that never appear in training.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | Average precision |
| --- | --- | --- | --- | --- | --- | --- |
| Histogram gradient boosting | 0.9253 | 0.9807 | 0.8448 | 0.9077 | 0.9550 | 0.9581 |
| Decision tree | 0.9221 | 0.9813 | 0.8367 | 0.9033 | 0.9116 | 0.8921 |
| Random forest | 0.8946 | 0.9818 | 0.7719 | 0.8642 | 0.9851 | 0.9812 |
| Logistic regression | 0.8859 | 0.9292 | 0.7983 | 0.8588 | 0.9019 | 0.9027 |

The random forest ranks best (AUC 0.9851) but its class-balanced probabilities sit below 0.5 for many attacks, so at the default threshold it trades recall for precision. Its best F1 on this test file is 0.9134 at threshold 0.15 (precision 0.9555, recall 0.8749); `docs/results/threshold_sweep.csv` holds the full table.

### What the detector looks at

![Feature importance](docs/images/feature-importance-sdn-random-forest.png)

Six counters carry almost all of the decision: bytes per flow, byte count, packets per flow, packet count, packet rate and packet-ins. That matches how a flood behaves, and it is why the random split saturates: the testbed's DoS flows differ from its benign flows by orders of magnitude in the same few counters.

![Confusion matrix, random split](docs/images/confusion-sdn-flow-statistics.png)

![ROC and precision-recall curves, SDN](docs/images/roc-pr-sdn-flow-statistics.png)

![ROC and precision-recall curves, NSL-KDD](docs/images/roc-pr-nslkdd.png)

![Class balance across datasets](docs/images/class-balance.png)

### Scoring cost

The trained random forest scored 104,345 flow records in 0.638 seconds on the recording machine, 163,593 flows per second or 6.1 microseconds per flow. That is model time only, measured in `sdn_dos.predict` around the `predict_proba` call.

## Project Structure

```
.
├── dataset/combined_dataset.csv     SDN flow records (main dataset)
├── data/nslkdd/                     NSL-KDD, downloaded by scripts/download_data.py
├── src/sdn_dos/
│   ├── data.py                      loading, validation, the four splits
│   ├── features.py                  column typing and preprocessing
│   ├── models.py                    the four classifiers
│   ├── evaluate.py                  metrics and figures
│   ├── train.py                     experiment runner
│   ├── report.py                    tables and figures from stored results
│   ├── predict.py                   score a CSV of flows
│   ├── serve.py                     HTTP scoring service
│   └── secure.py                    Fernet encryption for the alert log
├── scripts/download_data.py         NSL-KDD download with digest check
├── tests/test_pipeline.py           pytest suite
├── docs/
│   ├── overview.md                  what the system is and how it fits together
│   ├── data.md                      datasets, cleaning, splits, fingerprints
│   ├── methodology.md               features, models, evaluation protocol
│   ├── results.md                   every measured number and figure
│   ├── paper/                       the original paper (docx)
│   ├── results/                     metrics.json, leaderboard.csv, threshold_sweep.csv
│   └── images/                      figures used in this README
├── notebooks/sdn_dos_detection.ipynb  the original PyCaret notebook
├── notebook.ipynb                   the original working notebook
├── Detection of Denial of Service.docx, *.pkl, *.png, info/   the original coursework artifacts
├── requirements.txt
└── LICENSE
```

## Documentation

- [`docs/overview.md`](docs/overview.md): the detection problem, the pipeline, and where the model sits in an SDN controller.
- [`docs/data.md`](docs/data.md): both datasets, what cleaning removed, how each split is built, and the file fingerprints.
- [`docs/methodology.md`](docs/methodology.md): features, model settings, evaluation protocol and the leakage controls.
- [`docs/results.md`](docs/results.md): the full result set, including the operating-point tables.

## Contributing

Issues and pull requests are welcome. If you change the pipeline, rerun the experiments so `docs/results/metrics.json` and the figures stay in step with the code.

## Author

Developed by

* Elsayed Elmandoh - NLP/LLM Engineer - [elsayedelmandoh.github.io](https://elsayedelmandoh.github.io/)

Released under the MIT Licence.
