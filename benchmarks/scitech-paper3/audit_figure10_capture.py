"""Trace the five submitted Figure 10 images to their separate capture archives."""

import argparse
import csv
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import numpy as np
from PIL import Image
from pypdf import PdfReader


HERE = Path(__file__).resolve().parent
NATIVE_SHA = "c93aaa0d95d4fd8141e64248e3249a46de63d7d3e753b44a267427c489a41f31"
PLATE_SHA = "540dad4ecb96efd0d561f7e46af114ed35bc2356beb6b7e09c19131876f01598"
SUPPORTING_SHA = "9780c85d6a16a50f3d03a5761cb39cc666c4881a3d88de6691cacd798937c960"
EXTERIOR_CROP = (244, 80, 1920, 974)
PAIRS = (
    ("fork-left", "left-fork", "349b6acc6803195ffbd125bf"),
    ("diagonal-200", "diagonal", "6d5dace75ac376c64a5967fc"),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pinned(path, expected):
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == expected,
                f"Unexpected SHA-256 for {path.name}")
    return path


def unique_member(archive, name):
    matches = [key for key in archive.namelist() if key.rsplit("/", 1)[-1] == name]
    require(len(matches) == 1, f"Expected exactly one {name}")
    return matches[0]


def read_leaf(archive, name):
    return archive.read(unique_member(archive, name))


def rgb(data):
    with Image.open(BytesIO(data)) as image:
        return image.convert("RGB")


def audit_exterior(archive, plate):
    replay = json.loads(archive.read("replay.json"))
    physics = json.loads(archive.read("physics-receipt.json"))
    owner = json.loads(archive.read("render-owner.json"))
    require(owner["exit_code"] == owner["child_exit_code"] == 0 and owner["guard_reason"] is None,
            "Original RTX render lacked a successful owner receipt")
    require(physics["passed"] and replay["state"] == "PASS" and replay["clean_shutdown"]
            and not replay["smoke"],
            "Original physics or replay did not pass")
    log = archive.read("frames.private.jsonl")
    records = [json.loads(line) for line in log.splitlines()]
    require(len(records) == replay["rendered_frames"] and digest(log) == replay["manifest_sha256"],
            "Original frame manifest differs")
    still_index = round(0.03 * (len(records) - 1))
    frame = records[still_index]
    raw_render = archive.read("rendered-frame.png")
    require(frame["sequence"] == still_index + 1 and digest(raw_render) == frame["sha256"],
            "Exterior was not produced by the selected replay frame")
    trajectory = archive.read("trajectory.private.npz")
    require(digest(trajectory) == replay["source_trace_sha256"] == physics["trajectory_sha256"],
            "Portable solver source trajectory differs")
    window = frame["source_index"]
    with np.load(BytesIO(trajectory), allow_pickle=False) as trace:
        require(int(trace["delivery_ns"][window]) == frame["delivery_ns"]
                and int(trace["imu_acquisition_ns"][window]) == frame["imu_acquisition_ns"],
                "Exterior replay clocks differ from the solver window")
    rate, cadence = physics["physics_hz"], physics["control_and_telemetry_hz"]
    require(rate % cadence == 0 and frame["solver_tick"] == (window + 1) * (rate // cadence),
            "Exterior solver tick differs from its source window")
    timed = list(csv.DictReader(StringIO(archive.read("video-time-map.csv").decode("utf-8"))))
    presentations = timed[2 * still_index:2 * still_index + 2]
    for row in presentations:
        require(row["image_sha256"] == frame["sha256"]
                and all(int(row[key]) == frame[key] for key in
                        ("solver_tick", "delivery_ns", "imu_acquisition_ns"))
                and int(row["source_window"]) == window + 1,
                "Presentation clock table breaks the image-to-telemetry join")
    require(len(presentations) == 2, "Expected two presentation rows for the source image")
    still = rgb(archive.read("front-opening.png"))
    require(still.size == tuple(replay["render_resolution_px"])
            and still.tobytes() == rgb(raw_render).tobytes(),
            "Archived still differs from the raw rendered RGB")
    crop = still.crop(EXTERIOR_CROP)
    display = rgb(read_leaf(plate, "rover-hero-rtx.png"))
    require(crop.size == display.size and crop.tobytes() == display.tobytes(),
            "Exterior figure differs from the declared unaltered crop")
    return {
        "capture": "lunar-presentation-render",
        "physics": "independent MuJoCo Warp rover worlds",
        "mujoco_version": physics["mujoco"],
        "warp_version": physics["warp"],
        "render": f"Isaac Sim {replay['isaac_version']} RTX pose replay",
        "renderer": replay["renderer"],
        "source_resolution_px": list(still.size),
        "source_frame": frame["sequence"],
        "source_image_sha256": frame["sha256"],
        "solver_tick": frame["solver_tick"],
        "delivery_ns": frame["delivery_ns"],
        "imu_acquisition_ns": frame["imu_acquisition_ns"],
        "presentation_frames": [int(row["frame_number"]) for row in presentations],
        "physics_hz": rate,
        "telemetry_hz": cadence,
        "trajectory_sha256": physics["trajectory_sha256"],
        "crop_ltrb_px": list(EXTERIOR_CROP),
        "rgb_sha256": digest(crop.tobytes()),
    }


def audit_stereo(plate, supporting):
    scorer = json.loads(read_leaf(plate, "matcher-score-dem.json"))
    checked = {}
    for route, panel, packet in PAIRS:
        name = packet + ".npz"
        original = read_leaf(plate, name)
        require(original == read_leaf(supporting, name), f"Scored stereo media changed for {route}")
        media_sha = digest(original)
        name = packet + ".json"
        figure_meta = json.loads(read_leaf(plate, name))
        actor_path = unique_member(supporting, name)
        actor_meta = json.loads(supporting.read(actor_path))
        figure_meta.pop("wall_seconds", None)
        actor_meta.pop("wall_seconds", None)
        require(figure_meta == actor_meta and figure_meta["packet_id"] == packet
                and figure_meta["media"]["sha256"] == media_sha,
                f"Scientific packet metadata changed for {route}")
        calibration = figure_meta["calibration"]
        calibration_path = PurePosixPath(actor_path).parent.parent / calibration["path"]
        require(digest(supporting.read(calibration_path.as_posix())) == calibration["sha256"],
                f"Scored stereo calibration changed for {route}")
        rows = [row for row in scorer["rows"] if row["route"] == route and row["packet"] == packet]
        require(len(rows) == 2 and {row["mode"] for row in rows} == {"native", "common"}
                and all(row["media_sha256"] == media_sha for row in rows),
                f"Detached scores did not consume this media for {route}")
        with np.load(BytesIO(original), allow_pickle=False) as data:
            eyes = data["stereo_gray"]
        require(eyes.shape == (2, 180, 320) and eyes.dtype == np.uint8, f"Unexpected stereo for {route}")
        eye_hashes = {eye: digest(Image.fromarray(array).convert("RGB").tobytes())
                      for eye, array in zip(("left", "right"), eyes, strict=True)}
        checked[panel] = {
            "packet": packet,
            "route": route,
            "media_sha256": media_sha,
            "acquisition_ns": figure_meta["stereo_t_acq_ns"],
            "delivery_ns": figure_meta["delivery_ns"],
            "calibration_sha256": calibration["sha256"],
            "render_model": figure_meta["render_model"],
            "motion_model": figure_meta["motion_model"],
            "eye_rgb_sha256": eye_hashes,
        }
    return checked


def audit(pdf, native, plate_intake, supporting_intake):
    pins = json.loads((HERE / "figure-payload-validation.json").read_bytes())
    with (
        ZipFile(pinned(native, NATIVE_SHA)) as native_archive,
        ZipFile(pinned(plate_intake, PLATE_SHA)) as plate_archive,
        ZipFile(pinned(supporting_intake, SUPPORTING_SHA)) as supporting_archive,
    ):
        exterior = audit_exterior(native_archive, plate_archive)
        stereo = audit_stereo(plate_archive, supporting_archive)
    recovered = {"figure-10-native-rtx": exterior["rgb_sha256"]}
    for panel, row in stereo.items():
        recovered.update({f"figure-10-{panel}-{eye}": value for eye, value in row["eye_rgb_sha256"].items()})
    expected = {row["role"]: row["rgb_sha256"] for row in pins["embedded_pixels"]["13"]}
    require(recovered == expected, "Recovered images differ from the published Figure 10 pins")
    reader = PdfReader(pinned(pdf, pins["submitted_pdf_sha256"]), strict=True)
    embedded = sorted(digest(image.image.convert("RGB").tobytes()) for image in reader.pages[12].images)
    require(embedded == sorted(recovered.values()), "Recovered images differ from the submitted plate")
    return {
        "submitted_pdf_sha256": pins["submitted_pdf_sha256"],
        "native_custody_sha256": NATIVE_SHA,
        "plate_intake_sha256": PLATE_SHA,
        "supporting_intake_sha256": SUPPORTING_SHA,
        "exterior": exterior,
        "stereo": stereo,
        "exact_submitted_image_payloads": len(embedded),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("pdf", "native-custody", "plate-intake", "supporting-intake"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = audit(args.pdf, args.native_custody, args.plate_intake, args.supporting_intake)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
