"""Reconstruct the frozen 200 m controller's belief from issued commands and accepted motion fragments."""

import argparse
import json
import math
from hashlib import file_digest, sha256
from pathlib import Path
from struct import pack
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent


def require(condition, detail):
    if not condition:
        raise SystemExit(detail)


def load(path):
    return json.loads(path.read_bytes())


def digest(raw):
    return sha256(raw).hexdigest()


def checked_file(path, expected):
    with path.open("rb") as stream:
        require(
            file_digest(stream, "sha256").hexdigest() == expected, f"File pin differs: {path.name}"
        )
    return path


def compose(pose, nominal_step):
    forward, left, turn = nominal_step
    east, north, heading = pose
    c, s = math.cos(-heading), math.sin(-heading)
    return (
        east + (c * forward + s * left),
        north + (-s * forward + c * left),
        math.remainder(heading + turn, math.tau),
    )


def pose_bytes(pose):
    return pack("!3d", *pose)


def exact_pose(restored, recorded, detail):
    require(pose_bytes(restored) == pose_bytes(recorded), detail)


def planned_fragments(nominal, fragment):
    yaw = fragment["action"]["yaw_ccw_deg"]
    if nominal[2] == 0:
        require(yaw == 0, "Non-turn fragment has an unexpected yaw")
        return 1
    require(yaw * nominal[2] > 0, "Turn changed direction")
    # The sensitivity profile issues a nominal 90-degree turn with up to
    # two degrees of jitter and splits it into fragments of at most 45 degrees.
    pieces = round(abs(math.degrees(nominal[2]) / yaw))
    require(
        pieces in (2, 3) and abs(pieces * yaw - math.degrees(nominal[2])) <= 2.0000000001,
        "Unexpected turn fragmentation",
    )
    return pieces


def audit_attempt(workspace, spec, menu, *, compose_step=compose, compare_pose=exact_pose):
    relative = spec["attempt"]
    run = workspace / relative
    trace_bytes = (run / "actor-trace.json").read_bytes()
    plan_bytes = (run / "actor-input/plan.json").read_bytes()
    seal = load(run / "trace-seal.json")
    score = load(run / "scorecard.json")
    del score["scorer_pid"]
    canonical = json.dumps(score, sort_keys=True, separators=(",", ":")).encode()
    require(
        digest(canonical) == spec["score_values_sha256"], f"Detached score hash differs: {relative}"
    )
    require(
        digest(trace_bytes) == seal["trace_sha256"] == score["source_trace_sha256"],
        f"Actor trace hash differs: {relative}",
    )
    require(digest(plan_bytes) == seal["plan_sha256"], f"Plan hash differs: {relative}")
    plan = json.loads(plan_bytes)
    trace = json.loads(trace_bytes)
    obs = trace["observations"]
    beliefs = trace["belief_trace"]
    actions = trace["action_trace"]
    require(plan["position_updates_enabled"] is False, f"Plan enables position updates: {relative}")
    require(
        len(obs) == spec["observation_count"] and len(beliefs) == len(actions) + 1,
        f"Unexpected trace roster: {relative}",
    )
    require(
        obs[0]["action"] is None and obs[0]["packet_id"] == beliefs[0]["packet"],
        f"Reset identity differs: {relative}",
    )
    prior = tuple(plan["prior_pose"])
    compare_pose(prior, beliefs[0]["prior"], f"Reset belief differs: {relative}")
    positions = {row["packet_id"]: k for k, row in enumerate(obs)}
    require(len(positions) == len(obs), f"Duplicate packet in {relative}")
    refused_commands = 0
    next_packet = 1
    for action, belief in zip(actions, beliefs[1:], strict=True):
        require(
            action["packet"] == belief["packet"], f"Action and belief packet differ: {relative}"
        )
        end = positions[action["packet"]] + 1
        pieces = obs[next_packet:end]
        require(bool(pieces), f"A command has no motion receipt: {relative}")
        nominal = menu[action["action"]]
        expected_count = planned_fragments(nominal, pieces[0])
        accepted = [receipt["accepted"] for receipt in pieces]
        refused = action["refused"]
        if refused:
            refused_commands += 1
        require(
            type(refused) is bool
            and all(value is True for value in accepted[:-1])
            and accepted[-1] is (not refused)
            and (len(pieces) <= expected_count if refused else len(pieces) == expected_count),
            f"Command acceptance or fragment count differs: {relative}",
        )
        nominal_step = tuple(value / expected_count for value in nominal)
        for receipt in pieces:
            require(
                receipt["action"] == pieces[0]["action"], f"Fragment command changed: {relative}"
            )
            if receipt["accepted"]:
                prior = compose_step(prior, nominal_step)
        compare_pose(
            prior,
            belief["prior"],
            f"Command-only prior differs at {relative}/{action['packet']}",
        )
        next_packet = end
    require(next_packet == len(obs), f"Extra motion receipts after final command: {relative}")
    return {
        "attempt": relative,
        "matched_beliefs": len(beliefs),
        "command_boundaries": len(actions),
        "refused_commands": refused_commands,
        "renderer_packets": len(obs),
    }


def verified_sources():
    pins = load(HERE / "closed-loop-source-pins.json")
    score_source = checked_file(
        HERE / "paper3-v18-score-source.zip", pins["public_score_kit_sha256"]
    )
    controller = checked_file(
        HERE / "paper3-v18-controller-supplement.zip", pins["controller_supplement_sha256"]
    )
    with ZipFile(score_source) as score_kit:
        runs = json.loads(score_kit.read("expected.json"))["runs"]
    with ZipFile(controller) as source:
        raw = source.read(
            "workstation/reports/local/paper3-mission-graph-001/adapter-role-fit/action-menu.json"
        )
    require(
        digest(raw.replace(b"\r\n", b"\n")) == pins["files"]["menu"], "Command menu pin differs"
    )
    menu = {row["action"]: row["body_forward_left_yaw"] for row in json.loads(raw)}
    return runs, menu


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detached-workspace", required=True, type=Path)
    args = parser.parse_args()
    runs, menu = verified_sources()
    receipts = [audit_attempt(args.detached_workspace, spec, menu) for spec in runs]
    print(
        json.dumps(
            {
                "scope": "Exact command-only belief at recorded boundaries with the logged action sequence",
                "verified_attempts": len(receipts),
                "matched_beliefs": sum(run["matched_beliefs"] for run in receipts),
                "command_boundaries": sum(run["command_boundaries"] for run in receipts),
                "renderer_packets": sum(run["renderer_packets"] for run in receipts),
                "refused_commands": sum(run["refused_commands"] for run in receipts),
                "per_attempt": receipts,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
