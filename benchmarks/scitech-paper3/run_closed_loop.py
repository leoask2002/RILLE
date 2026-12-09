"""Restore, run and verify the frozen SciTech V18 kinematic navigation workload."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest, sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
MISSION = Path("reports/local/paper3-mission-graph-001")
BASE = Path("reports/local/paper3-plan-a-rille-001")
DEMO = Path("reports/local/rille1-200m-full-drive-20261208-001/fly.py")
COHORT = Path("reports/local/rille1-200m-scale-20261208-001/fly.py")
PACK = "SciTech-Paper3-v18-"


def read(path):
    return json.loads(path.read_bytes())


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def verified(path, *pins):
    if sha(path) not in pins:
        raise SystemExit(f"Frozen input does not match: {path.name}")
    return path


def unpack(archive, root):
    with ZipFile(archive) as source:
        for name in source.namelist():
            output = (root / name).resolve()
            if not output.is_relative_to(root.resolve()):
                raise SystemExit(f"Unsafe archive member in {archive.name}")
            if output.is_file():
                if output.read_bytes() != source.read(name):
                    raise SystemExit(f"Source overlays disagree: {name}")
            else:
                source.extract(name, root)


def setup(args, spec):
    stage = args.stage
    if stage.exists():
        raise SystemExit("Choose a new stage directory.")
    kit = verified(args.receiver, spec["receiver_sha256"], spec["public_receiver_sha256"])
    renderer = verified(HERE / "paper3-v18-kinematic-renderer-source.zip", spec["renderer_source_sha256"])
    supplement = verified(HERE / "paper3-v18-controller-supplement.zip", spec["controller_supplement_sha256"])
    inputs = {name: verified(args.downloads / name, pin) for name, pin in spec["controlled_inputs"].items()}
    with TemporaryDirectory(prefix="v18-setup-", dir=stage.parent) as temp:
        scratch = Path(temp)
        unpack(kit, scratch / "receiver")
        downloads = scratch / "downloads"
        downloads.mkdir()
        for name, path in inputs.items():
            shutil.copyfile(path, downloads / name)
        sys.path.insert(0, str(scratch / "receiver"))
        from run_handoff import prepare

        prepare(scratch / "receiver", downloads, stage)
    unpack(renderer, stage)
    unpack(supplement, stage)
    work = stage / "workstation"
    mission, base = work / MISSION, work / BASE
    immutable = stage / "queries/immutable"
    unpack(inputs[f"{PACK}plant-route-and-mesh.private.zip"], mission / "inputs")
    paths = {
        "renderer": mission / "fit-transition-staging-001/on_demand_transition.py",
        "menu": mission / "adapter-role-fit/action-menu.json",
        "live_b": immutable / "live-b.json",
        "dem": immutable / "dem.npz",
        "registration": immutable / "registration.json",
        "rig": immutable / "rig.json",
        "terrain": mission / "inputs/atlas-diagonal-ground.private.npz",
        "spawn": mission / "inputs/route.json",
    }
    for key, pin in spec["files"].items():
        verified(paths[key], pin)
    write(base / "joint-gpu-profile-001/rollout-config.json", {"inputs": {k: {"path": str(p)} for k, p in paths.items()}})
    write(base / "joint-dev-short-001/config.json", {"inputs": {k: {"sha256": h} for k, h in spec["files"].items()}})
    write(base / "rille1-censible-planner-comparison-001/parity/terminal.json", {
        "project_source_pins": {"frozen_weights": spec["frozen_weights"]},
    })
    print("Verified sources and immutable inputs. No archived observations were staged.")


def roster(spec, arm):
    if arm == "demo":
        return [[("launch-002", 42822, 5)]]
    return [spec["offset_assignments"], spec["centered_assignments"]]


def render(args, spec):
    work = args.stage / "workstation"
    runner = work / (DEMO if args.arm == "demo" else COHORT)
    paths = [work / BASE / "joint-gpu-profile-001/shim", work, work / "src", work / "scripts",
             work / "reports/local/atlas039-version-b-scaling-001/source", args.stage / "ce4", args.stage / "ce4/src"]
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(map(str, paths)), "PYTHONNOUSERSITE": "1",
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    groups = roster(spec, args.arm)
    attempts = [name for group in groups for name, _, _ in group]
    if any((runner.parent / name).exists() or (runner.parent / f"{name}.render.log").exists() for name in attempts):
        raise SystemExit("This stage already contains an assigned run. Use a fresh stage.")

    def run(assignment):
        case, seed, offset = assignment
        cmd = [sys.executable, "-s", "-Bu", str(runner), "cuda", case]
        if args.arm == "cohort":
            cmd += ["--seed", str(seed), "--east-offset", str(offset)]
        with (runner.parent / f"{case}.render.log").open("xb") as log:
            result = subprocess.run(cmd, cwd=args.stage, env=env, stdout=log, stderr=subprocess.STDOUT)
        print(f"{case}: renderer exit {result.returncode}", flush=True)
        return result.returncode

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [status for group in groups for status in pool.map(run, group)]
    if any(results):
        raise SystemExit(1)


def except_fields(row, fields):
    return {k: v for k, v in row.items() if k not in fields}


def normalize_beliefs(rows):
    normalized = []
    for row in rows:
        value = except_fields(row, {"compute_ns"})
        if value["raw_query"] is not None:
            value["raw_query"] = except_fields(value["raw_query"], {"ab_wall_ns", "censible_wall_ns"})
        normalized.append(value)
    return normalized


def fingerprint(attempt):
    trace = read(attempt / "actor-trace.json")
    score = read(attempt / "scorecard.json")
    scientific = except_fields(score, {"scorer_pid", "source_trace_sha256", "charged_s", "wall_s", "opening_pivot_charge_s"})
    scientific["raw_queries"] = [except_fields(row, {"ab_wall_ms", "censible_wall_ms"}) for row in score["raw_queries"]]
    return {
        "plan": sha(attempt / "actor-input/plan.json"),
        "packets": digest([except_fields(row, {"wall_seconds"}) for row in trace["observations"]]),
        "commands": digest([except_fields(row, {"charged_ns", "elapsed_ns"}) for row in trace["action_trace"]]),
        "beliefs": digest(normalize_beliefs(trace["belief_trace"])),
        "scientific_score": digest(scientific),
        "figure_inputs": sha(attempt / "route-figure-data.json"),
        "sensor_packets": len(trace["observations"]),
        "proposal_rows": sum(row["raw_query"] is not None for row in trace["belief_trace"]),
        "inference_ns": sum(row["compute_ns"] for row in trace["belief_trace"]),
        "charged_ns": round(score["charged_s"] * 1e9),
    }


def evaluate(args, spec):
    root = args.evaluator
    if root.exists():
        raise SystemExit("Choose a new detached evaluator directory.")
    unpack(verified(args.score_kit, spec["score_kit_sha256"], spec["public_score_kit_sha256"]), root)
    local = args.stage / "workstation/reports/local"
    route = Path("paper3-mission-graph-001/inputs/route.json")
    (root / route).parent.mkdir(parents=True)
    shutil.copyfile(local / route, root / route)
    expected = read(HERE / "closed-loop-expected-digests.json")
    names = {name for group in roster(spec, args.arm) for name, _, _ in group}
    results = []
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "-1", "PYTHONPATH": ""}
    for row in read(root / "expected.json")["runs"]:
        name = Path(row["attempt"]).name
        if name not in names:
            continue
        source, dest = local / row["attempt"], root / row["attempt"]
        (dest / "plant/owner").mkdir(parents=True)
        for file in ("actor-trace.json", "trace-seal.json", "plant/owner/transitions.jsonl"):
            shutil.copyfile(source / file, dest / file)
        shutil.copytree(source / "actor-input", dest / "actor-input")
        subprocess.run([sys.executable, "-E", "-s", "-B", str(root / row["runner"]), str(dest)],
                       cwd=root, env=env, check=True, stdout=subprocess.DEVNULL)
        actual = fingerprint(dest)
        want = expected[name]
        differences = [k for k in actual if k not in {"inference_ns", "charged_ns"} and actual[k] != want[k]]
        charge_delta = actual["charged_ns"] - want["charged_ns"]
        if differences or charge_delta != actual["inference_ns"] - want["inference_ns"]:
            raise SystemExit(f"{name}: frozen evidence disagrees ({', '.join(differences) or 'time accounting'}).")
        results.append({"attempt":name, "packets":actual["sensor_packets"], "proposals":actual["proposal_rows"],
                        "charged_and_inference_delta_ns":charge_delta})
        print(f"{name}: matched {actual['sensor_packets']} packets and detached scientific outputs", flush=True)
    if len(results) != len(names):
        raise SystemExit("The scorer kit did not cover the selected roster.")
    write(root / "closed-loop-verification.json", {"attempts":results})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "render", "evaluate"):
        cmd = commands.add_parser(name)
        cmd.add_argument("--stage", type=lambda p: Path(p).resolve(), required=True)
        if name == "prepare":
            cmd.add_argument("--receiver", type=Path, required=True)
            cmd.add_argument("--downloads", type=Path, required=True)
        else:
            cmd.add_argument("--arm", choices=("demo", "cohort"), required=True)
        if name == "evaluate":
            cmd.add_argument("--score-kit", type=Path, required=True)
            cmd.add_argument("--evaluator", type=lambda p: Path(p).resolve(), required=True)
    args = parser.parse_args()
    spec = read(HERE / "closed-loop-source-pins.json")
    {"prepare":setup, "render":render, "evaluate":evaluate}[args.command](args, spec)


if __name__ == "__main__":
    main()
