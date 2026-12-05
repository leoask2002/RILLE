"""Install the pinned CPU runtime and drive the included rover in one command."""

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROVER = "byor-survey-proxy"


def run(command, label):
    print(f"RILLE: {label}", flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def verified_imu(receipt):
    samples = {}
    for phase in ("settled", "stopped"):
        rows = receipt["sensor_mount_readback"][phase]
        sample = next((row for row in rows if row["kind"] == "imu"), None)
        if sample is None:
            raise ValueError(f"{phase} IMU sample is missing")
        if not sample["passed"] or not math.isfinite(sample["sample_time_s"]):
            raise ValueError(f"{phase} IMU sample did not pass")
        for field in ("accelerometer_m_s2", "gyro_rad_s"):
            values = sample[field]
            if len(values) != 3 or not all(map(math.isfinite, values)):
                raise ValueError(f"{phase} IMU has an invalid {field} vector")
        samples[phase] = sample
    if samples["settled"]["sample_time_s"] >= samples["stopped"]["sample_time_s"]:
        raise ValueError("IMU samples do not follow simulation time")
    return samples


def drive(output, installer):
    output.mkdir(parents=True, exist_ok=False)
    environment = output / ".venv"
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    run(
        [
            sys.executable, str(ROOT / "scripts" / "bootstrap.py"), "drive",
            "--venv", str(environment), "--installer", installer,
        ],
        "installing the locked CPU physics runtime",
    )
    profiles = output / "guest-rover.json"
    scene = output / "scene"
    receipt_file = output / "drive.json"
    command = [str(python), "-m", "rille.scene_cli"]
    run([*command, "profiles", "--custom", "--output", str(profiles)], "copying the editable rover")
    run([*command, "export", str(scene), "--profiles", str(profiles)], "building the two-tile scene")
    run(
        [*command, "run", str(scene), "--rover", ROVER, "--output", str(receipt_file)],
        "driving across the seam and braking",
    )

    receipt_bytes = receipt_file.read_bytes()
    receipt = json.loads(receipt_bytes)
    checks = receipt["checks"]
    if receipt["device"] != "CPU" or not receipt["passed"] or not all(
        checks[key] for key in ("seam_crossed", "braked", "chassis_clear", "bound_sensor_mounts")
    ):
        raise ValueError("CPU drive did not meet the motion and contact checks")
    samples = verified_imu(receipt)
    report = {
        "schema": "rille.first-drive/1.0",
        "passed": True,
        "backend": "mujoco-cpu",
        "mujoco_version": receipt["engine_version"],
        "rover": ROVER,
        "scene_manifest_sha256": receipt["bundle_sha256"],
        "drive_receipt": receipt_file.name,
        "drive_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
        "seam_crossed": checks["seam_crossed"],
        "stop_speed_m_s": receipt["stop_speed_m_s"],
        "imu": samples,
    }
    (output / "first-run.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("out/first-drive"))
    parser.add_argument("--installer", choices=("auto", "pip", "uv"), default="auto")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error(f"Output already exists. Choose a new --output path: {output}")
    try:
        drive(output, args.installer)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"RILLE first drive failed: {exc}\nSee above and use a fresh --output path to retry.\n")
    print(f"RILLE FIRST DRIVE PASS ({output / 'first-run.json'})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
