"""Measure the platform's belief residuals against the archived values without relaxing the exact audit."""

import argparse
import json
import math
import sys
from decimal import Decimal, localcontext
from functools import lru_cache
from pathlib import Path
from runpy import run_path
from struct import pack


@lru_cache(maxsize=4096)
def sine_cosine(angle, precision):
    with localcontext(prec=precision):
        x = Decimal.from_float(angle)
        square = -x * x
        sine_term, cosine_term = x, Decimal(1)
        sine, cosine = sine_term, cosine_term
        for n in range(1, 160):
            sine_term = sine_term * square / ((2 * n) * (2 * n + 1))
            cosine_term = cosine_term * square / ((2 * n - 1) * (2 * n))
            sine += sine_term
            cosine += cosine_term
            if max(abs(sine_term), abs(cosine_term)) < Decimal(1).scaleb(-precision):
                return float(sine), float(cosine)
    raise ValueError("High-precision trigonometric evaluation failed to converge")


def reference_compose(pose, nominal_step):
    east, north, heading = pose
    forward, left, turn = nominal_step
    s, c = sine_cosine(-heading, 90)
    if pack("!2d", s, c) != pack("!2d", *sine_cosine(-heading, 130)):
        raise ValueError("Reference trig rounding is unstable")
    return (
        east + (c * forward + s * left),
        north + (-s * forward + c * left),
        math.remainder(heading + turn, math.tau),
    )


def measure(audit, workspace, runs, menu, compose):
    different = []
    checked = 0
    for spec in runs:
        attempt = spec["attempt"].split("/")[-1]

        def compare(restored, recorded, _detail):
            nonlocal checked
            checked += 1
            if audit["pose_bytes"](restored) != audit["pose_bytes"](recorded):
                different.append(
                    {
                        "attempt": attempt,
                        "component_deltas_e_n_yaw": [
                            a - b for a, b in zip(restored, recorded, strict=True)
                        ],
                    }
                )

        audit["audit_attempt"](workspace, spec, menu, compose_step=compose, compare_pose=compare)
    deltas = [row["component_deltas_e_n_yaw"] for row in different]
    return {
        "attempts": len(runs),
        "belief_boundaries": checked,
        "different_boundaries": len(different),
        "different_attempts": sorted({row["attempt"] for row in different}),
        "max_horizontal_delta_m": max((math.hypot(dx, dy) for dx, dy, _ in deltas), default=0),
        "max_heading_delta_rad": max((abs(da) for _, _, da in deltas), default=0),
        "first_difference": different[0] if different else None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--detached-workspace", required=True, type=Path)
    args = parser.parse_args()
    audit = run_path(str(Path(__file__).with_name("audit_command_belief.py")))
    runs, menu = audit["verified_sources"]()
    print(
        json.dumps(
            {
                "os": sys.platform,
                "python": ".".join(map(str, sys.version_info[:3])),
                "stock_math": measure(audit, args.detached_workspace, runs, menu, audit["compose"]),
                "decimal_reference_trig": measure(
                    audit, args.detached_workspace, runs, menu, reference_compose
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
