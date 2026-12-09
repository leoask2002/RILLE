"""Independently summarize the archived portable trajectory behind Figure 10."""

import argparse
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import numpy as np


HERE = Path(__file__).resolve().parent
PLANT_NAME = "SciTech-Paper3-v18-plant-route-and-mesh.private.zip"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(path, expected):
    with path.open("rb") as handle:
        require(file_digest(handle, "sha256").hexdigest() == expected,
                f"Unexpected SHA-256 for {path.name}")
    return path


def member(archive, suffix):
    paths = [p for p in archive.namelist() if p.rsplit("/", 1)[-1] == suffix]
    require(len(paths) == 1, f"Expected exactly one {suffix}")
    return archive.read(paths[0])


def audit_dwell(trace, windows_per_stop, expected_stops, clock):
    results = []
    for rover in range(2):
        completed = trace["completed_waypoints"][:, rover]
        dwell = trace["stationary_dwell_counter"][:, rover]
        speed = trace["speed_m_s"][:, rover]
        commands = trace["commanded_speed_m_s"][:, rover]
        steps = np.diff(completed, prepend=0)
        indices = np.flatnonzero(steps == 1)
        require(len(indices) == expected_stops and np.isin(steps, (0, 1)).all(),
                f"Waypoint completion sequence differs for rover {rover}")
        times, highest_speed = [], 0.0
        for index in indices:
            start = index - windows_per_stop + 1
            require(start > 0 and np.array_equal(dwell[start:index], np.arange(1, windows_per_stop))
                    and dwell[index] == 0, f"Dwell sequence differs for rover {rover}")
            require(np.max(commands[start:index + 1]) < 1e-4,
                    f"Rover {rover} still commanded drive during stationary dwell")
            times.append(int(clock[index] - clock[start - 1]))
            highest_speed = max(highest_speed, float(speed[start:index + 1].max()))
        require(highest_speed <= 0.012, f"Recorded dwell speed exceeded 0.012 m/s for rover {rover}")
        results.append({
            "waypoints": len(indices),
            "shortest_dwell_ns": min(times),
            "longest_dwell_ns": max(times),
            "peak_sampled_dwell_speed_m_s": highest_speed,
        })
    return results


def audit_trace(trace, original, route):
    hz, rate = original["physics_hz"], original["control_and_telemetry_hz"]
    n = original["windows"]
    keys = (
        "enu_m", "quaternion_wxyz", "imu_mount", "wheel_angle_rad", "wheel_normal_up_N",
        "speed_m_s", "progress_m", "cross_track_m", "brake", "up_cos",
        "steer_angle_rad", "suspension_travel_m", "completed_waypoints",
        "stationary_dwell_counter", "commanded_speed_m_s",
    )
    require(all(trace[k].shape[:2] == (n, 2) and np.isfinite(trace[k]).all() for k in keys),
            "Expected finite data for two rovers at every delivery window")
    require(hz == 200 and rate == 10, "Unexpected physics or delivery rate")
    clock = trace["delivery_ns"]
    require(np.array_equal(clock, np.arange(1, n + 1) * (10**9 // rate))
            and np.array_equal(trace["imu_acquisition_ns"], clock - 10**9 // hz),
            "Physics, IMU acquisition and delivery clocks do not align")
    require(n * (hz // rate) == original["physics_steps_per_rover"], "Physics step count differs")
    position = trace["enu_m"]
    tangent = np.array(route["tangent_en"])
    relative = position[:, :, :2] - np.array(route["lane_starts_en_m"])
    along, cross = relative @ tangent, relative @ (tangent[::-1] * [-1, 1])
    along_error = float(np.max(np.abs(along - trace["progress_m"])))
    cross_error = float(np.max(np.abs(cross - trace["cross_track_m"])))
    require(max(along_error, cross_error) <= 1e-10, "Archived progress was not recovered from positions")
    speed = trace["speed_m_s"]
    final_positions = trace["progress_m"][-1]
    stop_windows = round(rate * original["minimum_stationary_dwell_s"])
    stops = audit_dwell(trace, stop_windows, 45, clock)
    require(original["passed"] and not any(original["solver_overflow_bits"])
            and not any(original["chassis_contact_flags"]), "Archived solver gates did not pass")
    require(np.max(np.abs(cross)) <= 1.8 and np.min(trace["up_cos"]) >= np.cos(np.deg2rad(35))
            and np.all(final_positions >= original["target_m"])
            and np.all(trace["brake"][-10:] == 1) and np.max(speed[-10:]) <= 0.025,
            "Recorded route, tilt or final stop gate failed")
    metrics = {
        "net_progress_m": final_positions,
        "terminal_speed_m_s": speed[-1],
        "peak_progress_m": trace["progress_m"].max(axis=0),
        "cross_track_p95_m": np.percentile(np.abs(trace["cross_track_m"]), 95, axis=0),
        "max_tilt_deg": np.rad2deg(np.arccos(np.clip(trace["up_cos"].min(axis=0), -1, 1))),
        "wheel_upward_normal_force_p95_N": np.percentile(trace["wheel_normal_up_N"].sum(axis=2), 95, axis=0),
        "max_measured_speed_m_s": speed.max(axis=0),
    }
    require(all(np.allclose(value, original[key], rtol=0, atol=1e-9) for key, value in metrics.items()),
            "A quantity reconstructed from the trace differs from the original receipt")
    return {
        "windows": n,
        "rover_steps_per_world": original["physics_steps_per_rover"],
        "imu_sample_leads_delivery_ns": 10**9 // hz,
        "progress_projection_max_delta_m": along_error,
        "cross_track_projection_max_delta_m": cross_error,
        "completed_dwell_by_rover": stops,
        "recomputed_receipt_metrics": {key: value.tolist() for key, value in metrics.items()},
        "contacts_and_overflows_from_original_receipt": {
            key: original[key] for key in ("solver_overflow_bits", "peak_contacts_both_worlds",
                                           "peak_constraints_by_world", "chassis_contact_flags")
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native-custody", type=Path, required=True)
    parser.add_argument("--plant-intake", type=Path, required=True)
    args = parser.parse_args()
    figure = json.loads((HERE / "figure10-capture-validation.json").read_bytes())
    spec = json.loads((HERE / "closed-loop-source-pins.json").read_bytes())
    try:
        with (
            ZipFile(pinned(args.native_custody, figure["native_custody_sha256"])) as native,
            ZipFile(pinned(args.plant_intake, spec["controlled_inputs"][PLANT_NAME])) as plant,
        ):
            original = json.loads(native.read("physics-receipt.json"))
            trajectory = native.read("trajectory.private.npz")
            route = member(plant, "route.json")
            ground = member(plant, "atlas-diagonal-ground.private.npz")
            require(sha256(trajectory).hexdigest() == original["trajectory_sha256"]
                    == figure["exterior"]["trajectory_sha256"], "Unexpected archived trajectory")
            require(sha256(route).hexdigest() == original["route_sha256"]
                    and sha256(ground).hexdigest() == original["ground_sha256"],
                    "Plant map or route differs from the physics input")
            with np.load(BytesIO(trajectory), allow_pickle=False) as trace:
                result = audit_trace({key: trace[key] for key in trace.files}, original, json.loads(route))
    except (OSError, ValueError, BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps({"trajectory_sha256": original["trajectory_sha256"],
                      "route_sha256": original["route_sha256"],
                      "ground_sha256": original["ground_sha256"], **result}, indent=2))


if __name__ == "__main__":
    main()
