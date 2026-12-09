"""Original frozen scoring functions used by the detached audit."""

import csv
import json
import math
from collections import defaultdict
from statistics import mean

import numpy as np

METHODS = ("fitted_count", "fixed_uncertainty", "always_scan", "never_scan")
REGIONAL_METHODS = ("frozen_four", "expanded", "camera", "lidar", "blind", "permuted_frozen")
ROLE = "apollo-transfer-north"
TARGETS = {
    "heading_mode",
    "anchor_group",
    "geographic_group",
    "query_sun",
    "passive_condition",
    "scan_condition",
    "success",
    "error_m",
    "travel_m",
    "terminal_ns",
    "physical_turn",
    "endpoint",
}
PRE_FIELDS = {
    "goal_side",
    "cue_deltas",
    "cue_valid",
    "common_range_support",
    "sensor_available",
    "prior_probabilities",
    "decision_ns",
    "acquisition_end_ns",
    "delivered_ns",
    "scan_charge_ns",
}
POST_FIELDS = {
    "cue_deltas",
    "cue_valid",
    "common_range_support",
    "sensor_available",
    "acquisition_start_ns",
    "delivered_ns",
}


def geometric_replay(anchor, opposite, goal, command):
    x, y, _ = anchor["position_en_z_m"]
    fork = [x, y]
    yaw = math.radians(anchor["yaw_deg_ccw_east"])
    start = anchor["prefix"]["start_en_m"]
    predicted_fork = [start[0] + 200 * math.cos(yaw), start[1] + 200 * math.sin(yaw)]
    require(
        anchor["prefix"]["forward_1m_steps"] == 200 and math.dist(fork, predicted_fork) < 1e-6,
        "Original scripted approach does not reach the registered fork",
    )
    if command is None:
        endpoint, travel, tail_ns = fork, 200, 1_300_000_000
    else:
        require(
            command in ("turn_left_90", "turn_right_90"),
            "Command outside the admitted turn protocol",
        )
        actual_yaw = yaw + (math.pi if opposite else 0)
        actual_yaw += math.pi / 2 if command == "turn_left_90" else -math.pi / 2
        endpoint = [x + 20 * math.cos(actual_yaw), y + 20 * math.sin(actual_yaw)]
        require(
            any(math.dist(endpoint, target) < 1e-6 for target in anchor["goals_en_m"].values()),
            "Tail leaves both checked arms",
        )
        travel, tail_ns = 220, 94_600_000_000
    miss = math.dist(endpoint, anchor["goals_en_m"][goal])
    return miss <= 5 and travel <= 228 and tail_ns <= 145_000_000_000, miss, travel, tail_ns


def terminal(geometry, actual, inferred, goal):
    phi = math.radians(geometry["yaw_deg_ccw_east"] + 180 * actual)
    steer_left = (goal == "left") == (inferred == 0)
    commanded_angle = phi + (math.pi / 2 if steer_left else -math.pi / 2)
    point = np.asarray(geometry["position_en_z_m"][:2]) + 20 * np.array(
        [math.cos(commanded_angle), math.sin(commanded_angle)]
    )
    ends = geometry["goals_en_m"]
    reached = min(ends, key=lambda key: float(np.linalg.norm(point - ends[key])))
    if np.linalg.norm(point - ends[reached]) > 1e-8:
        raise ValueError("Body command does not follow a reserved swept branch")
    goal_error = float(np.linalg.norm(point - ends[goal]))
    return reached, goal_error, "turn_left_90" if steer_left else "turn_right_90"


def require(test, message):
    if not test:
        raise ValueError(message)


def clock(value):
    return type(value) is int and value >= 0


def observation(packet):
    require(
        all(
            isinstance(packet[field], list) and len(packet[field]) == 2
            for field in ("cue_deltas", "cue_valid", "common_range_support", "sensor_available")
        ),
        "Unexpected camera/range dimensions",
    )
    deltas, masks = packet["cue_deltas"], packet["cue_valid"]
    require(
        all(
            type(valid) is bool
            and (type(cue) in (int, float) and math.isfinite(cue) if valid else cue is None)
            for cue, valid in zip(deltas, masks, strict=True)
        )
        and all(clock(count) for count in packet["common_range_support"])
        and all(type(flag) is bool for flag in packet["sensor_available"]),
        "Invalid camera/range values or masks",
    )


class ScanExchange:
    """Keep held packets in the trusted process and consume one branch once."""

    def __init__(self, before, scan):
        require(set(before) == PRE_FIELDS and set(scan) == POST_FIELDS, "Unknown actor fields")
        observation(before)
        observation(scan)
        now, charge = before["decision_ns"], before["scan_charge_ns"]
        require(
            before["goal_side"] in ("left", "right")
            and clock(now)
            and clock(charge)
            and charge > 0
            and before["prior_probabilities"] == [0.5, 0.5]
            and all(
                type(acquisition) is int
                and type(delivery) is int
                and ((acquisition == delivery == -1) or 0 <= acquisition <= delivery <= now)
                and available == (delivery >= 0)
                for acquisition, delivery, available in zip(
                    before["acquisition_end_ns"],
                    before["delivered_ns"],
                    before["sensor_available"],
                    strict=True,
                )
            )
            and clock(scan["acquisition_start_ns"])
            and clock(scan["delivered_ns"])
            and now < scan["acquisition_start_ns"] <= scan["delivered_ns"] == now + charge,
            "Pre-scan observation or paired release has invalid clocks",
        )
        self.before = before
        self._scan = scan
        self._choice = None
        self._released = False

    def commit(self, decision):
        require(self._choice is None, "The gate already committed to one branch")
        require(
            set(decision) == {"action", "decision_ns"}
            and decision["decision_ns"] == self.before["decision_ns"]
            and decision["action"] in {"scan", "skip"},
            "A branch requires a valid action at the common decision clock",
        )
        self._choice = decision["action"]

    def release(self, now):
        require(self._choice is not None and not self._released, "No pending committed branch")
        if self._choice == "skip":
            require(now == self.before["decision_ns"], "Skip must preserve the decision clock")
            self._released = True
            return None
        require(now == self._scan["delivered_ns"], "Scan contents have not reached delivery")
        self._released = True
        return self._scan


def load_arrays(path, fields):
    with np.load(path, allow_pickle=False) as obj:
        require(set(obj.files) == fields, f"Unexpected array schema in {path.name}")
        return {field: obj[field] for field in fields}


def jsonify(value):
    if isinstance(value, list):
        return [jsonify(item) for item in value]
    return None if isinstance(value, float) and not math.isfinite(value) else value


def packet(arrays, index):
    return {name: jsonify(values[index].tolist()) for name, values in arrays.items()}


def validated_pairs(folder, count):
    before = load_arrays(folder / "pre.actor.npz", PRE_FIELDS)
    after = load_arrays(folder / "post-scan.private.npz", POST_FIELDS)
    truth = load_arrays(folder / "outcomes.targets.private.npz", TARGETS)
    require(
        all(len(values) == count for source in (before, after, truth) for values in source.values())
        and np.all(truth["travel_m"] == 220)
        and np.all(
            truth["terminal_ns"][:, 1] - truth["terminal_ns"][:, 0] == before["scan_charge_ns"]
        ),
        "Held branch pair counts or shared costs changed",
    )
    same = defaultdict(list)
    for i in range(count):
        key = tuple(
            truth[name][i]
            for name in ("anchor_group", "heading_mode", "query_sun", "passive_condition")
        )
        same[key + (before["goal_side"][i],)].append(i)
    for indices in same.values():
        require(
            len({truth["scan_condition"][i] for i in indices}) == len(indices)
            and all(
                arr[i].tobytes() == arr[indices[0]].tobytes()
                for arr in before.values()
                for i in indices
            ),
            "Different future regimes leak into a matched pre-scan history",
        )
    return before, after, truth


def write_csv(path, rows):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(obj, stream, allow_nan=False, indent=2)
        stream.write("\n")


def aggregate_scan(rows, forks):
    out = []
    for method in METHODS:
        for fork in (None, *range(1, forks + 1)):
            cases = [
                r for r in rows if r["method"] == method and (fork is None or r["fork"] == fork)
            ]
            done = [r for r in cases if r["status"] == "completed"]
            scans = [r for r in cases if r["scanned"]]
            headings = [r for r in done if r["goal"] == "left"]
            scanned_headings = [r for r in headings if r["scanned"]]
            out.append(
                {
                    "method": method,
                    "block": cases[0]["block"],
                    "fork": fork,
                    "attempted": len(cases),
                    "successes": sum(r["success"] for r in cases),
                    "crashes": len(cases) - len(done),
                    "scans": len(scans),
                    "heading_queries": sum(r["goal"] == "left" for r in cases),
                    "headings_declared": len(headings),
                    "correct_headings": sum(r["heading_correct"] for r in headings),
                    "headings_given_scan": len(scanned_headings),
                    "correct_headings_given_scan": sum(
                        r["heading_correct"] for r in scanned_headings
                    ),
                    "success_given_scan": sum(r["success"] for r in scans),
                    "mean_endpoint_m": mean(r["endpoint_error_m"] for r in done) if done else None,
                    "mean_travel_m": mean(r["travel_m"] for r in done) if done else None,
                    "mean_elapsed_s": mean(r["terminal_ns"] for r in done) / 1e9 if done else None,
                }
            )
    return out


def aggregate_regional(rows):
    grouped = []
    for method in REGIONAL_METHODS:
        for fork in (None, *range(1, 10)):
            cases = [
                r for r in rows if r["method"] == method and (fork is None or r["fork"] == fork)
            ]
            headings = [r for r in cases if r["goal"] == "left"]
            other = {(r["fork"], r["pair"]): r for r in cases if r["goal"] == "right"}
            require(
                all(
                    other[r["fork"], r["pair"]]["heading_correct"] == r["heading_correct"]
                    and other[r["fork"], r["pair"]]["heading_declared"] == r["heading_declared"]
                    for r in headings
                ),
                "Heading result unexpectedly depends on matched goal nomination",
            )
            declared = sum(r["heading_declared"] for r in headings)
            correct = sum(r["heading_correct"] for r in headings)
            grouped.append(
                {
                    "method": method,
                    "geographic_block": ROLE,
                    "fork": fork,
                    "attempted": len(cases),
                    "successes": sum(r["success"] for r in cases),
                    "heading_queries": len(headings),
                    "headings_declared": declared,
                    "correct_declared_headings": correct,
                    "conditional_heading_accuracy": correct / declared if declared else None,
                    "scheduled_scans": sum(r["scan_count"] for r in cases),
                }
            )
    return grouped


def paired_scan(rows):
    reference = {
        method: {row["case"]: row for row in rows if row["method"] == method} for method in METHODS
    }
    paired = []
    comparisons = (
        ("fitted_count", "fixed_uncertainty"),
        ("fitted_count", "always_scan"),
        ("fitted_count", "never_scan"),
        ("fixed_uncertainty", "always_scan"),
        ("fixed_uncertainty", "never_scan"),
    )
    for candidate, method in comparisons:
        values = [(row, reference[method][key]) for key, row in reference[candidate].items()]
        paired.append(
            {
                "candidate": candidate,
                "baseline": method,
                "pairs": len(values),
                "selected_only_success": sum(a["success"] and not b["success"] for a, b in values),
                "baseline_only_success": sum(b["success"] and not a["success"] for a, b in values),
                "scan_delta": sum(int(a["scanned"]) - int(b["scanned"]) for a, b in values),
            }
        )
    return paired
