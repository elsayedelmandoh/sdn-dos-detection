# Overview

## The problem

A denial-of-service attack does not need to break into anything. It needs volume: enough requests or packets that the legitimate ones cannot get through. In a software-defined network the controller decides where traffic goes, so the detection point sits close to the data plane, and what the data plane reports is a stream of per-flow counters.

That is the signal this project uses. Every OpenFlow flow entry carries packet and byte counts, duration, packet-in counts and derived rates. A flood is visible in those numbers: a single flow that moves far more bytes and packets than any legitimate conversation, or a burst of short flows with a high packet rate.

## What the system does

1. **Reads flow records.** A CSV with one row per flow, either the SDN dataset in `dataset/` or NSL-KDD records mapped to the same binary task.
2. **Cleans and types them.** Rows with missing cells are dropped and the count is recorded; constant columns are dropped; categorical columns are one-hot encoded; numeric columns are passed through, or standardised for the linear model.
3. **Trains four classifiers.** Logistic regression as a baseline, a decision tree, a random forest and histogram gradient boosting.
4. **Evaluates on four splits.** Random 80/20, five-fold cross-validation, unseen source host, and time-ordered. Each split writes its definition, its label counts and the data fingerprint next to the scores.
5. **Stores the result.** `docs/results/metrics.json` holds every run; `docs/results/leaderboard.csv` and the figures are generated from it.
6. **Scores new traffic.** `sdn_dos.predict` scores a CSV of flows; `sdn_dos.serve` answers `/score` over HTTP; `sdn_dos.secure` encrypts the alert log with Fernet.

## Why four splits

The original coursework reported 0.9999 accuracy on a random 80/20 split. A random split draws the test flows from the same capture as the training flows, so a model that has learned "this testbed's DoS flows look like this" scores almost perfectly without learning anything that transfers.

The extra splits measure what that hides:

- **Unseen source host.** Test flows come from hosts that never appear in training, so the model cannot rely on a host's address or its habitual traffic shape.
- **Time-ordered.** Training uses the first 80% of the capture and testing the last 20%, which is the order a deployed detector meets traffic in.
- **NSL-KDD official split.** The test file contains attack types the training file never shows, which is the closest thing to an unknown attack in a public benchmark.

## Where it fits in a network

The detector is a flow-level classifier, not a packet inspector. It can run beside the controller: collect flow statistics through the OpenFlow statistics channel, score them in batches, and raise an alert or install a drop rule when the score crosses the operating threshold. `serve.py` is the seam for that integration; it is a plain HTTP service without authentication, meant to be placed behind the controller's own access control.

## What it does not do

- It does not reassemble packets or inspect payloads.
- It does not detect low-and-slow attacks that stay inside normal per-flow volume; those need longer windows or entropy features over aggregates.
- It does not adapt online. Retraining is a batch job.
- The threshold is a policy choice. `docs/results/threshold_sweep.csv` gives the trade-off curve; the default 0.5 is not a recommendation for production.
