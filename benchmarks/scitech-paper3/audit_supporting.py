"""Check the manuscript's supporting controls from redacted receipt rows."""

import json
from pathlib import Path


def expect(actual, reported):
    if actual != reported:
        raise SystemExit(f"Expected {reported!r}; reconstructed {actual!r}")


def main():
    data = json.loads(Path(__file__).with_name("supporting-controls.json").read_text(encoding="utf-8"))
    heads = data["learned_head"]
    expect(len({(r["case"], r["seed"]) for r in heads}), 6)
    expect(sum(r["arrival"] for r in heads), 6)
    expect(sum(r["feature_coverage"]["b_delivered"] for r in heads), 78)
    expect(sum(r["changed_commands_masked"] + r["changed_commands_fixed"] for r in heads), 0)
    endpoints = [r["endpoint_error_m"] for r in heads]
    expect([round(min(endpoints), 2), round(max(endpoints), 2)], [4.25, 4.28])

    native = data["native_shadow"]
    expect(len(native), 2)
    counts = [sum(r[k] for r in native) for k in ("scheduled", "ready", "cnn_b_within5", "deterministic_within5")]
    expect(counts, [504, 492, 492, 148])

    branches = data["held_branch"]
    expect({(r["attempted"], r["heading_queries"], r["scheduled_scans"]) for r in branches}, {(36, 18, 36)})
    expect({r["method"]: r["successes"] for r in branches}, {
        "frozen_four": 36, "expanded": 36, "camera": 30, "lidar": 36, "blind": 18, "permuted_frozen": 0,
    })
    pairings = {r["baseline"]: r for r in data["held_scan_pairing"] if r["candidate"] == "fixed_uncertainty"}
    for mode, expected in {"always_scan": [384, 0, 0, -192], "never_scan": [384, 32, 0, 192]}.items():
        expect([pairings[mode][k] for k in ("pairs", "selected_only_success", "baseline_only_success", "scan_delta")], expected)

    print("Table 9 PASS: 6 short-route arrivals, 78 feature deliveries, 504 scheduled native camera windows, and held control counts.")


if __name__ == "__main__":
    main()
