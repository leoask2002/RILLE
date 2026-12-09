"""Check scalar results for the submitted SciTech navigation manuscript."""
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean, quantiles

ROOT = Path(__file__).resolve().parent
FIELDS = ("cnnb_m", "local_m", "prior_m")


def rows(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def check(actual, expected):
    if actual != expected:
        raise SystemExit(f"Audit failed: expected {expected!r}, got {actual!r}")


def proposal_columns(group, fields=FIELDS):
    return [[float(row[key]) for row in group] for key in fields]


def rounded(values):
    return [round(value, 2) for value in values]


def tails(columns):
    return {
        "p95_m": rounded([quantiles(col, n=100, method="inclusive")[94] for col in columns]),
        "within_5m": [sum(error <= 5 for error in col) for col in columns],
    }


def cohort_summary(drives):
    means = [mean(mean(col) for col in arm) for arm in zip(*drives)]
    return {
        "mean_m": rounded(means),
        "reduction_pct": round(100 * (1 - means[0] / means[1]), 1),
        "queries": sum(len(group[0]) for group in drives),
        "closer_queries": sum(b < c for group in drives for b, c in zip(*group[:2])),
        "closer_drives": sum(mean(b) < mean(c) for b, c, _ in drives),
    }


def matched_prior_summary(drives, arm_index=0):
    differences = [
        [proposal - prior for proposal, prior in zip(drive[arm_index], drive[2], strict=True)]
        for drive in drives
    ]
    drive_means = [mean(drive) for drive in differences]
    paired_errors = [error for drive in differences for error in drive]
    return {
        "paired_queries": len(paired_errors),
        "drives": len(drives),
        "arm_closer_queries": sum(error < 0 for error in paired_errors),
        "prior_closer_queries": sum(error > 0 for error in paired_errors),
        "tied_queries": sum(error == 0 for error in paired_errors),
        "lower_arm_drive_means": sum(value < 0 for value in drive_means),
        "equal_drive_mean_arm_minus_prior_m": round(mean(drive_means), 2),
    }


def check_matched_prior(offset, centered, demonstration, repeats):
    check([row["run"] for row in repeats], [f"rover-{index:02}" for index in range(1, 9)])
    check([int(row["paired_queries"]) for row in repeats], [len(drive[0]) for drive in offset])
    offsets = [int(row["east_offset_m"]) for row in repeats]
    check(offsets, [5, -5, 5, -5, 5, -5, 5, -5])
    groups = {
        "offset": offset,
        "minus_5m_east_offset": [drive for drive, sign in zip(offset, offsets, strict=True) if sign < 0],
        "plus_5m_east_offset": [drive for drive, sign in zip(offset, offsets, strict=True) if sign > 0],
        "centered": centered,
        "demonstration": [demonstration],
    }
    outcomes = {name: matched_prior_summary(group) for name, group in groups.items()}
    for name, expected in {
        "offset": (336, 8, 87, 249, 0, 4, 0.23),
        "minus_5m_east_offset": (135, 4, 84, 51, 0, 4, -1.09),
        "plus_5m_east_offset": (201, 4, 3, 198, 0, 0, 1.54),
        "centered": (138, 4, 14, 124, 0, 0, 1.06),
        "demonstration": (20, 1, 1, 19, 0, 0, 1.54),
    }.items():
        check(tuple(outcomes[name].values()), expected)
    local = matched_prior_summary(offset, arm_index=1)
    check(tuple(local.values()), (336, 8, 7, 326, 3, 0, 26.86))
    return {"cnn_b_versus_prior": outcomes, "local_censible_versus_prior_offset": local}


def balanced_distribution(drives):
    arms = []
    for arm in zip(*drives):
        pairs = sorted((error, 1 / (len(drives) * len(col))) for col in arm for error in col)
        cumulative = 0.0
        for error, weight in pairs:
            cumulative += weight
            if cumulative >= 0.95:
                break
        arms.append({
            "p95_m": round(error, 2),
            "at_5m_pct": round(100 * sum(w for e, w in pairs if e <= 5), 2),
            "at_5m_count": sum(e <= 5 for e, _ in pairs),
        })
    return arms


def arrivals(rows_, declared):
    false_count = sum(row["false_declaration"] == "True" for row in rows_)
    successes = sum(declared(row) and float(row["true_endpoint_m"]) <= 5 for row in rows_)
    return [successes, false_count, len(rows_) - successes - false_count]


def main():
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows("proposal-errors-m.csv"):
        grouped[row["cohort"]][int(row["drive"])].append(row)
    offset, centered = (
        [proposal_columns(group) for _, group in sorted(grouped[cohort].items())]
        for cohort in ("offset", "centered")
    )
    result = {"offset": cohort_summary(offset), "centered": cohort_summary(centered)}
    check(result["offset"], {"mean_m": [6.87, 33.51, 6.65], "reduction_pct": 79.5,
                            "queries": 336, "closer_queries": 326, "closer_drives": 8})
    check(result["centered"], {"mean_m": [4.05, 33.50, 2.99], "reduction_pct": 87.9,
                              "queries": 138, "closer_queries": 136, "closer_drives": 4})
    result["offset_distribution"] = balanced_distribution(offset)
    check(result["offset_distribution"], [
        {"p95_m": 13.50, "at_5m_pct": 31.50, "at_5m_count": 58},
        {"p95_m": 52.11, "at_5m_pct": 2.40, "at_5m_count": 6},
        {"p95_m": 12.36, "at_5m_pct": 30.64, "at_5m_count": 70},
    ])

    single = json.loads((ROOT / "full-drive-summary.json").read_text(encoding="utf-8"))
    single_proposals = proposal_columns(rows("full-drive-proposals.csv"))
    result["single"] = {
        **cohort_summary([single_proposals]),
        **tails(single_proposals),
        **single,
    }
    check(result["single"]["mean_m"], [5.91, 30.92, 4.37])
    check(result["single"]["p95_m"], [7.33, 45.57, 5.0])
    check(result["single"]["within_5m"], [5, 0, 20])
    check(result["single"]["queries"], 20)
    check(round(single["actual_travel_m"], 3), 200.013)
    check(round(single["true_goal_error_m"], 3), 1.363)
    check([single[key] for key in (
        "position_updates_applied", "interventions", "executed_decisions",
        "fresh_image_and_lidar", "wheel_and_imu", "native_contact_steps",
    )], [0, 0, 205, 211, 0, 0])

    earlier = [r for r in rows("figure-data/shadow-proposal-results.csv") if r["mode"] == "native"]
    result["earlier_replay_tail"] = tails(proposal_columns(
        earlier, ("b_error_m", "census_error_m", "prior_error_m"),
    ))
    check(result["earlier_replay_tail"], {"p95_m": [7.28, 52.15, 5.0], "within_5m": [8, 0, 26]})

    repeats = rows("repeatability-per-drive.csv")
    result["matched_prior"] = check_matched_prior(offset, centered, single_proposals, repeats)
    repeat_outcomes = arrivals(
        [{**row, "true_endpoint_m": row["true_goal_error_m"]} for row in repeats],
        lambda row: row["safe_arrival"] == "True",
    )
    centered_outcomes = arrivals(rows("centered-summary.csv"), lambda row: row["declared"] == "True")
    result["arrivals_false_budget"] = {"offset": repeat_outcomes, "centered": centered_outcomes}
    check(repeat_outcomes, [1, 4, 3])
    check(centered_outcomes, [0, 3, 1])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
