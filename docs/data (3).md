# Data

Two datasets are used. The main experiments run on the SDN flow dataset that ships with the repository; the cross-dataset check runs on NSL-KDD, downloaded from a public mirror.

## SDN flow dataset

`dataset/combined_dataset.csv`, 12.8 MB, one row per flow.

| Property | Value |
| --- | --- |
| Rows read | 104,345 |
| Columns read | 25 (24 flow features plus `label`) |
| Cells with missing values | 1,012 |
| Rows with at least one missing cell | 506 |
| Rows analysed | 103,839 |
| Benign (`label = 0`) | 63,335 |
| DoS (`label = 1`) | 40,504 (39.0%) |
| Switches | 10 |
| Source hosts | 19 |
| Destination hosts | 18 |
| Constant columns | `A1`, `A2` |
| SHA-256 | `73c5284cb1f0406e5b4f54badb219bf44052dee2709ea8d4493dd2708ae8228e` |

Columns: `dt`, `switch`, `src`, `dst`, `pktcount`, `bytecount`, `dur`, `dur_nsec`, `tot_dur`, `flows`, `packetins`, `pktperflow`, `byteperflow`, `pktrate`, `Pairflow`, `Protocol`, `port_no`, `tx_bytes`, `rx_bytes`, `tx_kbps`, `rx_kbps`, `A1`, `A2`, `tot_kbps`, `label`.

The records come from an OpenFlow testbed: the counters are the ones a switch reports per flow, the addresses are the testbed's 19 hosts, and `dt` is a capture timestamp. The file is the artefact the original study used, and its digest is written into `docs/results/metrics.json` so every score can be tied to this exact file.

### Cleaning

`load_sdn` reads the CSV, records the row and null counts, drops every row with a missing cell (506 rows, 0.48%) and drops nothing else. `A1` and `A2` are constant across all rows and are excluded from the feature matrix; they stay in the file untouched. No rows are removed for being outliers: a flood is an outlier by definition, and removing it would remove the thing being detected.

## NSL-KDD

Downloaded by `scripts/download_data.py` into `data/nslkdd/`:

| File | Bytes | SHA-256 |
| --- | --- | --- |
| `KDDTrain+.txt` | 19,109,424 | `1b86d2f957b33082081bba410fe129b475efebcc13c9014c3f447c8271aadf95` |
| `KDDTest+.txt` | 3,441,513 | `fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84` |

The script verifies both digests and refuses to continue on a mismatch, so a run cannot silently pick up a different copy. NSL-KDD is a cleaned derivative of the KDD Cup 1999 data, distributed for research by the Canadian Institute for Cybersecurity at the University of New Brunswick.

### From multi-class to binary

The label column holds 22 attack types plus `normal`. For binary DoS detection:

- **Kept as DoS (label 1):** `back`, `land`, `neptune`, `pod`, `smurf`, `teardrop`, `mailbomb`, `apache2`, `processtable`, `udpstorm`, `worm`.
- **Kept as benign (label 0):** `normal`.
- **Dropped:** probe, R2L and U2R records, because they are attacks of a different kind and would blur a binary DoS decision.

| Split | Rows read | Non-DoS attacks dropped | Rows kept | Benign | DoS |
| --- | --- | --- | --- | --- | --- |
| `KDDTrain+` | 125,973 | 12,703 | 113,270 | 67,343 | 45,927 |
| `KDDTest+` | 22,544 | 5,373 | 17,171 | 9,711 | 7,460 |

The largest dropped groups are the probe scans (`satan`, `ipsweep`, `portsweep`, `nmap` in the training file; `mscan`, `satan`, `saint` in the test file).

## The four SDN splits

| Split | Train | Test | Test benign / DoS | Definition |
| --- | --- | --- | --- | --- |
| Random 80/20 | 83,071 | 20,768 | 12,667 / 8,101 | `train_test_split` with `stratify=y`, seed 42 |
| Unseen source host | 76,381 | 27,458 | 20,700 / 6,758 | `GroupShuffleSplit` on `src`; 15 hosts train, 4 hosts test |
| Time-ordered | 83,071 | 20,768 | 15,633 / 5,135 | Sort by `dt`; first 80% trains, last 20% tests |
| Five-fold CV | 83,071 per fold | 20,768 per fold | follows the fold | `StratifiedKFold`, shuffle, seed 42 |

Hosts held out of training in the unseen-host split: 167772161, 167772162, 167772166, 167772172.
Timestamp ranges in the time-ordered split: training 2,488 to 35,662, test 35,676 to 42,935.

The NSL-KDD split is the official one: train on `KDDTrain+`, test on `KDDTest+`, no re-splitting.

## Fingerprints

`docs/results/metrics.json` records, for every experiment: the data path relative to the repository root, the SHA-256 of the file, the row counts before and after cleaning, the label counts, the feature list, and the split definition including held-out hosts or timestamp ranges. That is enough to tell two runs apart even if the CSV is later replaced.
