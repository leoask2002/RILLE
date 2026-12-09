"""Rebuild the reported scalar estimates and the drive-balanced error CDF."""
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

root = Path(__file__).resolve().parent
fields = ("cnnb_m", "local_m", "prior_m")
names = ("CNN-B", "Local Censible reproduction", "Propagated prior")
groups = defaultdict(lambda: defaultdict(list))
with (root / "proposal-errors-m.csv").open(newline="", encoding="utf-8") as stream:
    for row in csv.DictReader(stream):
        groups[row["cohort"]][int(row["drive"])].append([float(row[k]) for k in fields])


def curve(values, weights):
    order = np.argsort(values, kind="stable")
    return values[order], np.cumsum(weights[order])


def summarize(group):
    drives = [np.asarray(x) for x in group.values()]
    points = np.concatenate(drives)
    n = len(drives)
    weight = np.concatenate([np.full(len(x), 1 / (n * len(x))) for x in drives])
    tail = []
    for j in range(points.shape[1]):
        value, accum = curve(points[:, j], weight)
        tail.append(float(value[np.searchsorted(accum, .95)]))
    means = np.mean([x.mean(axis=0) for x in drives], axis=0)
    return {
        "drives": n, "queries": len(points), "means_m": means.tolist(),
        "percent_lower_mean_local": 100 * (1 - means[0]/means[1]),
        "drive_balanced_empirical_p95_m": tail,
        "pooled_counts_at_5m": (points <= 5).sum(axis=0).tolist(),
        "drive_balanced_fraction_at_5m": np.sum(weight[:, None] * (points <= 5), axis=0).tolist(),
        "cnn_b_closer_queries": int((points[:, 0] < points[:, 1]).sum()),
        "cnn_b_lower_drive_means": int(sum(x[:, 0].mean() < x[:, 1].mean() for x in drives)),
    }


result = {cohort: summarize(group) for cohort, group in groups.items()}
primary, centered = result["offset"], result["centered"]
assert primary["queries"] == 336 and primary["cnn_b_closer_queries"] == 326
assert primary["cnn_b_lower_drive_means"] == 8
assert primary["pooled_counts_at_5m"] == [58, 6, 70]
assert [round(t, 2) for t in primary["drive_balanced_empirical_p95_m"]] == [13.50, 52.11, 12.36]
assert centered["queries"] == 138 and centered["cnn_b_closer_queries"] == 136
assert [round(t, 2) for t in centered["means_m"]] == [4.05, 33.50, 2.99]

with (root / "repeatability-per-drive.csv").open(newline="", encoding="utf-8") as stream:
    signs = {i: int(row["east_offset_m"]) for i, row in enumerate(csv.DictReader(stream), 1)}
strata = defaultdict(list)
for i, arr in groups["offset"].items():
    strata[signs[i]].append(np.mean(arr, axis=0))
rng = np.random.default_rng(20261208)
boot = []
for rows in strata.values():
    v = np.asarray(rows)
    boot.append(v[rng.integers(len(v), size=(20000, len(v)))])
means = np.concatenate(boot, axis=1).mean(axis=1)
interval = np.percentile(means[:, 1] - means[:, 0], [2.5, 97.5])
assert [round(t, 2) for t in interval] == [24.54, 28.59]
primary["stratified_whole_drive_95_m"] = interval.tolist()
print(json.dumps(dict(order=names, results=result), indent=2))
