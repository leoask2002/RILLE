"""Cross-check the submitted Figure 2 against the sealed traverse and detached score."""

import argparse
import json
from hashlib import file_digest, sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image

ATTEMPT = "rille1-200m-full-drive-20261208-001/launch-002"
OBSERVATIONS_SHA = "272b8ca0d4db21332310a2fab78bc662a2e8df0859d34ccef07d1051c134001d"
FIGURE_INPUTS_SHA = "18fbf305512bd3a05c53452d3e8b1cce15d658d3e7f453f73fa0c437c5028cba"
SCORE_SHA = "06469fbf72cae0464903afd51f89946a14c8a557d8d13977550d2938623dde05"
SUBMITTED_RGB_SHA = "d1784d5747c59b1367ef50fd78f511986925ee72217011a40213600a86b0519a"
CAMERA_CROPS = ((22, 596, 586, 913), (616, 596, 1179, 913), (1224, 596, 1788, 913))
CAMERA_INDICES = (0, 105, 210)


def require(condition, detail):
    if not condition:
        raise SystemExit(detail)


def digest(data):
    return sha256(data).hexdigest()


def thumbnail(image):
    reduced = image.convert("L").resize((80, 45), Image.Resampling.BOX)
    return np.asarray(reduced, dtype=np.int16)[2:-2, 2:-2]


def compare_cameras(plate, geometry, trace, archive):
    targets = [thumbnail(plate.crop(bounds)) for bounds in CAMERA_CROPS]
    candidates = [[] for _ in targets]
    for index, (point, packet) in enumerate(zip(geometry["points"], trace, strict=True)):
        media = packet["media"]
        require(
            (point["packet"], point["media"], point["clock_s"])
            == (packet["packet_id"], media["path"], packet["delivery_ns"] / 1e9),
            f"Trace identity or delivery clock differs at packet {index}",
        )
        raw = archive.read(f"{ATTEMPT}/actor-input/{media['path']}")
        require(
            len(raw) == media["bytes"] and digest(raw) == media["sha256"],
            f"Camera array hash differs at packet {index}",
        )
        with np.load(BytesIO(raw), allow_pickle=False) as packet_arrays:
            stereo = packet_arrays["stereo_gray"]
            require(
                stereo.shape == (2, 180, 320) and stereo.dtype == np.uint8,
                "Stereo shape or type differs",
            )
            for eye_index, eye in enumerate(stereo):
                candidate = thumbnail(Image.fromarray(eye))
                for target, ranking in zip(targets, candidates, strict=True):
                    error = float(np.mean(np.abs(target - candidate)))
                    ranking.append((error, index, eye_index))

    result = []
    for index, ranking in zip(CAMERA_INDICES, candidates, strict=True):
        best, second = sorted(ranking)[:2]
        error, best_index, eye = best
        gap = second[0] - error
        require(
            (best_index, eye) == (index, 0) and error < 0.50 and gap > 0.15,
            f"Camera panel did not identify left-eye packet {index}",
        )
        result.append(
            {
                "trace_index_zero_based": index,
                "eye": "left",
                "stereo_acquisition_ns": trace[index]["stereo_t_acq_ns"],
                "delivery_ns": trace[index]["delivery_ns"],
                "thumbnail_mae_8bit": error,
                "next_best_mae_8bit": second[0],
            }
        )
    return result


def ink_distance(pixels, x, y, color):
    near = 13
    column, row = round(x), round(y)
    patch = pixels[row - near : row + near + 1, column - near : column + near + 1]
    matching = np.max(np.abs(patch - np.asarray(color)), axis=-1) <= 22
    yy, xx = np.where(matching)
    require(len(xx) > 0, "Expected colored figure ink is absent")
    return float(np.min(np.hypot(column + xx - near - x, row + yy - near - y)))


def compare_plots(plate, geometry, score):
    # Axis calibration from the submitted raster grid, in source pixel coordinates.
    pixels = np.asarray(plate, dtype=np.int16)

    def route_pixel(east, north):
        return 650.5 + 3.122 * east, 412.4 - 3.124 * north

    route = [row["relative_en_m"] for row in geometry["points"]]
    path_evidence = {}
    for label, points, color in (
        ("simulator_path", route, (5, 77, 115)),
        ("propagated_belief", geometry["belief"], (166, 182, 200)),
    ):
        distances = [ink_distance(pixels, *route_pixel(*point), color) for point in points]
        require(max(distances) <= 3, f"Plot path differs: {label}")
        path_evidence[label] = {"samples": len(points), "max_nearest_ink_px": max(distances)}
    goal = ink_distance(pixels, *route_pixel(*geometry["relative_goal_en_m"]), (193, 81, 32))
    require(6 <= goal <= 12, "Goal ring is absent or off-center")
    path_evidence["goal_center_to_nearest_ring_px"] = goal

    proposal_evidence = {}
    for field, color in (
        ("censible_error_m", (193, 81, 32)),
        ("ab_error_m", (0, 127, 112)),
        ("prior_error_m", (80, 100, 123)),
    ):
        distances = []
        for query in score["raw_queries"]:
            x = 887 + 826 * query["travel_m"] / 200
            y = 425 - 389 * query[field] / 60
            distances.append(ink_distance(pixels, x, y, color))
        require(max(distances) <= 4, f"Plot proposal series differs: {field}")
        proposal_evidence[field] = {"samples": len(distances), "max_nearest_ink_px": max(distances)}
    return path_evidence, proposal_evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--plate", type=Path, required=True, help="Exact plate extracted from V18 PDF"
    )
    parser.add_argument("--detached-attempt", type=Path, required=True)
    parser.add_argument("--observations", type=Path, required=True)
    args = parser.parse_args()
    with Image.open(args.plate) as image:
        plate = image.convert("RGB")
    require(
        plate.size == (1800, 927) and digest(plate.tobytes()) == SUBMITTED_RGB_SHA,
        "Figure RGB hash differs",
    )
    route_data = (args.detached_attempt / "route-figure-data.json").read_bytes()
    require(digest(route_data) == FIGURE_INPUTS_SHA, "Detached route figure data differs")
    geometry = json.loads(route_data)
    score = json.loads((args.detached_attempt / "scorecard.json").read_bytes())
    del score["scorer_pid"]
    require(
        digest(json.dumps(score, sort_keys=True, separators=(",", ":")).encode()) == SCORE_SHA,
        "Detached score canonical hash differs",
    )
    require(
        len(geometry["points"]) == 211 and len(score["raw_queries"]) == 20, "Population differs"
    )
    with args.observations.open("rb") as stream:
        require(
            file_digest(stream, "sha256").hexdigest() == OBSERVATIONS_SHA,
            "Sealed observation archive differs",
        )
        stream.seek(0)
        with ZipFile(stream) as archive:
            trace = archive.read(f"{ATTEMPT}/actor-trace.json")
            seal = json.loads(archive.read(f"{ATTEMPT}/trace-seal.json"))
            require(
                digest(trace) == seal["trace_sha256"] == score["source_trace_sha256"],
                "Actor trace seal differs",
            )
            cameras = compare_cameras(plate, geometry, json.loads(trace)["observations"], archive)
    paths, proposals = compare_plots(plate, geometry, score)
    print(
        json.dumps(
            {
                "attempt": ATTEMPT,
                "scope": "Source and geometry checks on the exact extracted plate; does not recreate its raster layout.",
                "candidate_stereo_eyes": 422,
                "camera_panels": cameras,
                "route_panel": paths,
                "proposal_panel": proposals,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
