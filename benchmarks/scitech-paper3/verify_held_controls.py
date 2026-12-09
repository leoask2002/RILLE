"""Re-score archived Apollo fork and paid-scan decisions without rerunning actors."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from held_control_geometry import (
    METHODS,
    REGIONAL_METHODS,
    ROLE,
    ScanExchange,
    aggregate_regional,
    aggregate_scan,
    geometric_replay,
    packet,
    paired_scan,
    require,
    terminal,
    validated_pairs,
    write_csv,
    write_json,
)

PINS = json.loads(Path(__file__).with_name("held-control-pins.json").read_bytes())


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def flag(value):
    if value not in ("True", "False"):
        raise ValueError(f"Expected a sealed boolean, got {value!r}")
    return value == "True"


def restore(archive, output):
    require(sha(archive) == PINS["transport"]["sha256"], "Wrong evaluator archive")
    with ZipFile(archive) as packet_zip:
        expected = PINS["inputs"]
        names = packet_zip.namelist()
        require(
            len(names) == len(expected) and set(names) == set(expected), "Wrong archive inventory"
        )
        for name, pin in expected.items():
            with packet_zip.open(name) as stream:
                require(
                    hashlib.file_digest(stream, "sha256").hexdigest() == pin,
                    f"Wrong member: {name}",
                )
        output.mkdir()
        packet_zip.extractall(output / "evaluator-inputs")
    return output / "evaluator-inputs"


def regional(inputs, output, fresh_tapes=None):
    archived = read_csv(inputs / "attempts.csv")
    anchors = sorted(
        load(inputs / "geometry.json")["roles"]["transfer"], key=lambda row: row["anchor_id"]
    )
    expected_cells = {
        (fork, heading, goal)
        for fork in range(1, 10)
        for heading in (0, 1)
        for goal in ("left", "right")
    }
    require(
        len(anchors) == 9 and all(anchor["block"] == ROLE for anchor in anchors),
        "Regional roster changed",
    )
    rows = []
    for method in REGIONAL_METHODS:
        cases = [row for row in archived if row["method"] == method]
        require(
            len(cases) == 36
            and {(int(r["fork"]), int(r["pair"]), r["goal"]) for r in cases} == expected_cells,
            "Regional denominator changed",
        )
        name = method + ".json"
        tape_path = inputs / name
        if fresh_tapes is not None:
            tape_path = fresh_tapes / name
            require(
                sha(tape_path) == PINS["inputs"]["regional/" + name],
                f"Fresh regional tape differs from frozen bytes: {method}",
            )
        tape = load(tape_path)
        for case, cue, reply in zip(cases, tape["public_packets"], tape["responses"], strict=True):
            fork, pair, goal = int(case["fork"]), int(case["pair"]), case["goal"]
            require(
                cue["goal"] == goal and cue["state_ns"] == cue["delivered_ns"],
                "Archived turn reply is outside its registered cue",
            )
            success, miss, travel, duration = geometric_replay(
                anchors[fork - 1], bool(pair), goal, reply["command"]
            )
            rows.append(
                {
                    "method": method,
                    "geographic_block": ROLE,
                    "fork": fork,
                    "pair": pair,
                    "goal": goal,
                    "attempts": 1,
                    "success": success,
                    "scan_count": 1,
                    "heading_declared": reply["heading"] is not None,
                    "heading_correct": reply["heading"] == pair,
                    "endpoint_error_m": miss,
                    "replayed_path_m": travel,
                    "modeled_tail_ns": duration,
                }
            )
    require(len(archived) == len(rows) == 216, "Regional attempt count changed")
    write_csv(output / "regional-attempts.csv", rows)
    write_csv(output / "regional-scorecard.csv", aggregate_regional(rows))


def held_scan(inputs, output, replies=None):
    archived = read_csv(inputs / "attempts.csv")
    anchors = {row["anchor_id"]: row for row in load(inputs / "geometry.json")["roles"]["transfer"]}
    require(
        len(anchors) == 8 and {row["block"] for row in anchors.values()} == {"apollo-v3-west"},
        "Paid scan roster changed",
    )
    fork_numbers = {anchor: index for index, anchor in enumerate(sorted(anchors), start=1)}
    folder = inputs / "pairs"
    before, after, truth = validated_pairs(folder, 384)
    links = load(folder / "raw-bindings.private.json")["rows"]
    rows = []
    for method in METHODS:
        cases = [row for row in archived if row["method"] == method]
        require(
            len(cases) == 384 and {int(row["case"]) for row in cases} == set(range(384)),
            "Paid scan denominator changed",
        )
        for case in cases:
            i = int(case["case"])
            pre, post = packet(before, i), packet(after, i)
            heading = int(truth["heading_mode"][i])
            scanned, correct = flag(case["scanned"]), flag(case["heading_correct"])
            require(case["status"] == "completed", "Archived scan attempt was incomplete")
            reply = None
            if replies is not None:
                reply = replies.pop((method, i))
                vote = reply["vote"]
                turn = reply["turn"]
                require(
                    set(vote) == {"action", "decision_ns"}
                    and vote["action"] in ("scan", "skip")
                    and vote["decision_ns"] == pre["decision_ns"]
                    and set(turn) == {"command", "heading"}
                    and type(turn["heading"]) is int
                    and turn["heading"] in (0, 1),
                    "Invalid fresh actor response",
                )
                scanned, correct = vote["action"] == "scan", turn["heading"] == heading
            require(
                method not in ("always_scan", "never_scan") or scanned == (method == "always_scan"),
                "Frozen baseline vote changed",
            )
            exchange = ScanExchange(pre, post)
            exchange.commit(
                {"action": "scan" if scanned else "skip", "decision_ns": pre["decision_ns"]}
            )
            tick = pre["decision_ns"] + (pre["scan_charge_ns"] if scanned else 0)
            released = exchange.release(tick)
            require(
                (released is not None) == scanned, "Scan release did not follow the sealed vote"
            )
            fork = str(truth["anchor_group"][i])
            goal = pre["goal_side"]
            # Correctness plus binary truth identifies the actor heading in the archived path.
            inferred = heading if correct else 1 - heading
            reached, miss, executed = terminal(anchors[fork], heading, inferred, goal)
            if reply is not None:
                require(
                    reply["turn"]["command"] == executed,
                    "New command disagrees with checked branch",
                )
            peer, axis = i ^ 1, int(scanned)
            require(
                links[peer]["query_packet"] == links[i]["query_packet"]
                and before["goal_side"][peer] != goal
                and truth["scan_condition"][peer] == truth["scan_condition"][i]
                and truth["terminal_ns"][peer, axis] == truth["terminal_ns"][i, axis],
                "Archived cases lack the counterbalanced goal support",
            )
            support = i if truth["physical_turn"][i, axis] == executed else peer
            require(
                truth["physical_turn"][support, axis] == executed
                and str(truth["endpoint"][support, axis]) == f"{fork}/{reached}",
                "Archived turn lacks a checked branch endpoint",
            )
            rows.append(
                {
                    "method": method,
                    "case": i,
                    "fork": fork_numbers[fork],
                    "block": anchors[fork]["block"],
                    "heading": heading,
                    "passive": str(truth["passive_condition"][i]),
                    "future": str(truth["scan_condition"][i]),
                    "goal": goal,
                    "sun": str(truth["query_sun"][i]),
                    "attempted": 1,
                    "status": "completed",
                    "success": miss <= 5,
                    "scanned": scanned,
                    "heading_correct": correct,
                    "endpoint_error_m": miss,
                    "travel_m": float(truth["travel_m"][i, axis]),
                    "terminal_ns": int(truth["terminal_ns"][i, axis]),
                }
            )
    require(len(archived) == len(rows) == 1536, "Paid scan attempt count changed")
    require(not replies, "The supplied actor tape contains extra cases")
    write_csv(output / "scan-attempts.csv", rows)
    write_csv(output / "scan-scorecard.csv", aggregate_scan(rows, len(anchors)))
    write_json(output / "scan-paired-controls.json", paired_scan(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fresh-actor-tape", type=Path)
    parser.add_argument("--fresh-regional-tapes", type=Path)
    args = parser.parse_args()
    inputs = restore(args.archive, args.output)
    regional(inputs / "regional", args.output, args.fresh_regional_tapes)
    replies = None
    if args.fresh_actor_tape is not None:
        tape = load(args.fresh_actor_tape)
        replies = {(row["method"], row["case"]): row for row in tape}
        require(len(tape) == len(replies) == 1536, "Expected 1,536 unique actor responses")
    held_scan(inputs / "scan", args.output, replies)
    for filename, digest in PINS["outputs"].items():
        require(sha(args.output / filename) == digest, f"Different re-scored output: {filename}")
    regional_source = "fresh" if args.fresh_regional_tapes is not None else "archived"
    scan_source = "fresh" if args.fresh_actor_tape is not None else "archived"
    print(f"Exact scores for 216 {regional_source} regional and 1,536 {scan_source} held scan-policy cases.")


if __name__ == "__main__":
    main()
