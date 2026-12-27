# Results

Every number here was produced by `python -m sdn_dos.train` on the data and splits described in [data.md](data.md), and is stored in `docs/results/metrics.json`. Threshold is 0.5 unless stated.

## SDN dataset, random split, all 22 features

83,071 train / 20,768 test, stratified.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | AP | MCC | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Histogram gradient boosting | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 | 0 |
| Random forest | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 | 0 |
| Decision tree | 0.9999 | 0.9996 | 1.0000 | 0.9998 | 1.0000 | 1.0000 | 0.9997 | 3 | 0 |
| Logistic regression | 0.7739 | 0.6849 | 0.7787 | 0.7288 | 0.8446 | 0.7622 | 0.5396 | 2,902 | 1,793 |

## SDN dataset, random split, flow statistics (17 features)

Same split, identifiers removed.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | AP | MCC | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Histogram gradient boosting | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 | 0 |
| Random forest | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0 | 0 |
| Decision tree | 0.9995 | 0.9986 | 1.0000 | 0.9993 | 1.0000 | 1.0000 | 0.9989 | 11 | 0 |
| Logistic regression | 0.7564 | 0.6630 | 0.7634 | 0.7097 | 0.8306 | 0.7435 | 0.5053 | 3,143 | 1,917 |

Removing the identifiers costs the random forest nothing and the logistic regression 0.02 accuracy. On this split the topology columns carry no information the flow counters do not already carry.

## Five-fold cross-validation, flow statistics

Stratified, shuffled, seed 42, five folds over all 103,839 flows.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | FPR |
| --- | --- | --- | --- | --- | --- | --- |
| Random forest | 0.9999 ± 0.0001 | 0.9998 ± 0.0002 | 1.0000 ± 0.0000 | 0.9999 ± 0.0001 | 1.0000 ± 0.0000 | 0.00016 ± 0.00011 |
| Decision tree | 0.9995 ± 0.0002 | 0.9989 ± 0.0004 | 0.9998 ± 0.0001 | 0.9994 ± 0.0002 | 0.99997 ± 0.00003 | 0.00071 ± 0.00023 |

Per fold, random forest F1: 0.9999, 0.9999, 1.0000, 0.9998, 0.9998.

## Splits that test generalisation

Random forest, flow-statistics features.

| Split | Train / test | Accuracy | Precision | Recall | F1 | ROC-AUC | AP | MCC | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Unseen source host | 76,381 / 27,458 | 0.9876 | 0.9714 | 0.9784 | 0.9749 | 0.9993 | 0.9981 | 0.9666 | 195 | 146 |
| Time-ordered | 83,071 / 20,768 | 0.9386 | 0.8852 | 0.8635 | 0.8742 | 0.9874 | 0.9674 | 0.8337 | 575 | 701 |

![Random forest across the four SDN splits](images/split-comparison-random-forest.png)

What the drop says: the same model that separates the random split perfectly loses 1.2 points of accuracy on hosts it has never seen and 6.1 points when it is tested on the later part of the capture. The time-ordered split is the harder one because the class mix shifts as well: 42.6% DoS in training against 24.7% in the test window.

## NSL-KDD, official split

113,270 train / 17,171 test. Attack types in the test file that never appear in training: `apache2`, `mailbomb`, `processtable`, `udpstorm`, `worm` among the DoS types, plus every probe, R2L and U2R record that was dropped from the binary task.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | AP | MCC | FP | FN |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Histogram gradient boosting | 0.9253 | 0.9807 | 0.8448 | 0.9077 | 0.9550 | 0.9581 | 0.8522 | 124 | 1,158 |
| Decision tree | 0.9221 | 0.9813 | 0.8367 | 0.9033 | 0.9116 | 0.8921 | 0.8463 | 119 | 1,218 |
| Random forest | 0.8946 | 0.9818 | 0.7719 | 0.8642 | 0.9851 | 0.9812 | 0.7952 | 107 | 1,702 |
| Logistic regression | 0.8859 | 0.9292 | 0.7983 | 0.8588 | 0.9019 | 0.9027 | 0.7702 | 454 | 1,505 |

The random forest has the best ranking quality of the four (AUC 0.9851, average precision 0.9812) and the worst F1 at threshold 0.5, because its class-balanced probabilities sit below 0.5 for a large block of attacks. The ranking is what matters when the threshold is a policy choice:

| Threshold | Precision | Recall | F1 | False-positive rate |
| --- | --- | --- | --- | --- |
| 0.10 | 0.8952 | 0.8957 | 0.8955 | 0.0805 |
| 0.20 | 0.9650 | 0.8621 | 0.9106 | 0.0240 |
| 0.30 | 0.9705 | 0.8504 | 0.9065 | 0.0199 |
| 0.50 | 0.9818 | 0.7718 | 0.8642 | 0.0110 |

The best F1 in the sweep is 0.9134 at threshold 0.15 (precision 0.9555, recall 0.8749, false-positive rate 0.0313). `docs/results/threshold_sweep.csv` holds the full 0.05 to 0.95 table for both datasets.

## SDN operating point

The random forest on the SDN random split stays at 1.0000 precision and recall from 0.40 to 0.60, and only starts losing recall above 0.65. Lower thresholds buy nothing and cost false positives: at 0.05 the same model flags 1.54% of benign flows.

| Threshold | Precision | Recall | F1 | False-positive rate |
| --- | --- | --- | --- | --- |
| 0.05 | 0.9765 | 1.0000 | 0.9881 | 0.0154 |
| 0.20 | 0.9980 | 1.0000 | 0.9990 | 0.0013 |
| 0.40 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| 0.80 | 1.0000 | 0.9995 | 0.9998 | 0.0000 |
| 0.95 | 1.0000 | 0.9841 | 0.9920 | 0.0000 |

![Operating point](images/threshold-sweep-sdn-flow-statistics.png)

## Figures

![Feature importance](images/feature-importance-sdn-random-forest.png)

![Confusion matrix, SDN flow statistics](images/confusion-sdn-flow-statistics.png)

![ROC and PR, SDN](images/roc-pr-sdn-flow-statistics.png)

![Confusion matrix, NSL-KDD](images/confusion-nslkdd.png)

![ROC and PR, NSL-KDD](images/roc-pr-nslkdd.png)

![Class balance](images/class-balance.png)

![Operating point, NSL-KDD](images/threshold-sweep-nslkdd.png)

## Cost

| Measurement | Value |
| --- | --- |
| Random forest fit, 83,071 flows, 17 features | 11.9 s |
| Random forest fit, 83,071 flows, 22 features | 11.9 s |
| Histogram gradient boosting fit, same data | 1.7 s |
| Scoring 104,345 flows with the trained random forest | 0.638 s (163,593 flows/s, 6.1 µs per flow) |
| Random forest model size | 9.0 MB on disk (`models/sdn-random-stats__random_forest.joblib`) |

Scoring cost is measured around the `predict_proba` call in `sdn_dos.predict`; the fit times are recorded per model in `metrics.json`.

## Caveats

- The SDN dataset is close to separable on flow counters, so a random split cannot distinguish a good model from an excellent one. The unseen-host and time-ordered numbers are the honest ones.
- 19 hosts and one capture are a small topology. A production detector would be retrained on its own network.
- NSL-KDD is 1999 traffic with known labelling problems; it is used as a second, independent check, not as evidence about a modern network.
- Nothing here covers low-rate or application-layer attacks that keep per-flow volume normal.
