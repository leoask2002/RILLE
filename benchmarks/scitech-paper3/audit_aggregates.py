"""Recompute the scalar evidence included in the Paper 3 review package."""
import csv
import json
from pathlib import Path
from statistics import mean

data = Path(__file__).resolve().parent / "figure-data"

def rows(name):
    with (data / name).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))

shadow = rows("shadow-proposal-results.csv")
results = {}
for name in ("native", "common"):
    selected = [r for r in shadow if r["mode"] == name]
    n = len(selected)
    assert n == 26
    expected = {"native": (5.27, 25), "common": (4.58, 26)}[name]
    model = [float(r["b_error_m"]) for r in selected]
    local = [float(r["census_error_m"]) for r in selected]
    prior = [float(r["prior_error_m"]) for r in selected]
    wins = sum(b < c for b, c in zip(model, local))
    assert (round(mean(model), 2), wins) == expected
    assert round(mean(local), 2) == 33.57 and round(mean(prior), 2) == 3.44
    routes = sorted({r["route"] for r in selected})
    assert len(routes) == 4
    without_route = []
    for route in routes:
        kept = [r for r in selected if r["route"] != route]
        without_route.append(100 * (1 - mean(float(r["b_error_m"]) for r in kept)
                                    / mean(float(r["census_error_m"]) for r in kept)))
    results[name] = {
        "exposures": n, "routes": len(routes),
        "cnn_b_mean_m": mean(model), "local_mean_m": mean(local),
        "prior_mean_m": mean(prior), "cnn_b_closer_than_local": wins,
        "prior_closer_than_b": sum(p < b for p, b in zip(prior, model)),
        "leave_one_route_out_reduction_pct": [min(without_route), max(without_route)],
    }

paid = rows("paid-stop-common-support.csv")
b = [float(r["ab_raw_error_m"]) for r in paid]
c = [float(r["censible_raw_error_m"]) for r in paid]
assert len(paid) == 16 and all(float(r["scan_and_turn_s"]) == 10.5 for r in paid)
assert (round(mean(b), 2), round(mean(c), 2)) == (4.49, 37.51)
assert (sum(x <= 5 for x in b), sum(x <= 5 for x in c)) == (6, 0)
results["paid_common_support"] = {"cases": len(paid), "cnn_b_mean_m": mean(b),
                                  "local_mean_m": mean(c), "reduction_pct": 100 * (1 - mean(b) / mean(c))}
routes = rows("common-planner-pairs.csv")
assert len(routes) == 4
assert sum(int(r["identical_raw_packets"]) for r in routes) == 279
assert all(r["cnn_b_arrived"] == r["comparison_arrived"] == "True"
           and r["cnn_b_applied_fixes"] == r["comparison_applied_fixes"] == "0" for r in routes)
results["common_planner"] = {"routes": 4, "paired_packets": 279,
                             "longest_distance_m": max(float(r["distance_m"]) for r in routes)}
scan = {r["method"]: (int(r["attempted"]), int(r["successes"]), int(r["scans"]))
        for r in rows("held-scan-controls.csv")}
assert scan["fixed_uncertainty"] == (384, 320, 192)
assert scan["always_scan"] == (384, 320, 384)
assert scan["never_scan"] == (384, 288, 0)
results["held_sensing"] = scan
print(json.dumps(results, indent=2))
