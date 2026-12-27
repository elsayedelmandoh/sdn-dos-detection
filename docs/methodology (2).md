# Methodology

## Features

Two feature sets are defined in `sdn_dos/data.py`.

**Flow statistics (17 features).** The default, and the one used for every headline result:

`pktcount`, `bytecount`, `dur`, `dur_nsec`, `tot_dur`, `flows`, `packetins`, `pktperflow`, `byteperflow`, `pktrate`, `Protocol`, `port_no`, `tx_bytes`, `rx_bytes`, `tx_kbps`, `rx_kbps`, `tot_kbps`

**All features (22).** The 17 above plus the five identifier columns `dt`, `switch`, `src`, `dst`, `Pairflow`. This set is kept only as a control: it answers whether knowing which host and switch produced a flow changes the score. It does not.

`A1` and `A2` are excluded from both sets because they are constant across the dataset.

Preprocessing is a `ColumnTransformer`: numeric columns pass through unchanged, except for logistic regression where they are standardised; categorical columns (only NSL-KDD has any: `protocol_type`, `service`, `flag`) are one-hot encoded with `handle_unknown="ignore"` so a value unseen in training does not crash scoring.

## Models

Defined in `sdn_dos/models.py`, all from scikit-learn:

| Model | Settings |
| --- | --- |
| Logistic regression | `max_iter=3000`, `class_weight="balanced"`, standardised inputs |
| Decision tree | `max_depth=14`, `min_samples_leaf=5`, `class_weight="balanced"` |
| Random forest | `n_estimators=200`, `min_samples_leaf=2`, `class_weight="balanced_subsample"` |
| Histogram gradient boosting | `max_iter=250`, `learning_rate=0.1` |

Seed 42 everywhere. The linear model exists to show what a model that can only draw straight lines gets, which is 0.7564 accuracy on the SDN random split; the tree ensembles show the ceiling of this feature set.

## Training protocol

- Each experiment loads the data, builds the split, fits every model on the training half and scores the test half.
- Nothing is fitted on the test half: preprocessing lives inside the pipeline, so encoders and scalers see training data only.
- The five-fold run refits the pipeline per fold for the same reason.
- Scores are `predict_proba(...)[:, 1]`, the probability of the DoS class. The default decision threshold is 0.5.
- Fit and scoring times are recorded per model.

## Metrics

Defined in `sdn_dos/evaluate.py` and computed from the scored test set:

- **Accuracy**, **precision**, **recall**, **F1** at the decision threshold.
- **ROC-AUC** and **average precision** over all thresholds, which do not depend on the operating point.
- **Matthews correlation coefficient**, which stays informative when the classes are unbalanced.
- **Confusion-matrix counts** (`true_negatives`, `false_positives`, `false_negatives`, `true_positives`) and the derived false-positive and false-negative rates.

For an intrusion detector the cost of the two error types is not symmetric: a false negative is an attack that goes through, a false positive is an operator chasing a benign flow. That is why the counts are reported rather than accuracy alone, and why the operating-point table exists.

## Leakage controls

1. **Identifiers are removed** from the default feature set. A model that learns "traffic from 167772161 is an attack" scores well on a random split and fails the moment the topology changes.
2. **The unseen-host split** makes that failure measurable: the four test hosts never appear in training.
3. **The time-ordered split** removes the other leak: flows from the same minute are not allowed on both sides of the boundary.
4. **NSL-KDD's official split** is used unchanged, so the test file keeps the attack types the training file never shows.
5. **No resampling of the test set.** Class weights are applied to the training data inside the model; nothing is synthesised, so the test distribution stays the one in the file.
6. **Nothing is tuned on the test half.** Hyperparameters are fixed values chosen before the runs, not selected by looking at test scores.

## Operating point

The 0.5 threshold is a default, not a recommendation. `python -m sdn_dos.train --experiment thresholds` writes `docs/results/threshold_sweep.csv` with precision, recall, F1 and the false-positive rate from 0.05 to 0.95 in steps of 0.05, for the random forest on both datasets. A deployment picks the row that matches its tolerance for false alarms.

## Reproducing

```bash
pip install -r requirements.txt
python scripts/download_data.py
PYTHONPATH=src python -m sdn_dos.train --experiment all
PYTHONPATH=src python -m sdn_dos.report
```

Recorded with Python 3.10.12, scikit-learn 1.7.2, pandas 2.3.3, numpy 2.2.6 on Linux x86_64. Every run appends to `docs/results/metrics.json`, so re-running an experiment replaces its entry with the new measurement rather than mixing the two.
