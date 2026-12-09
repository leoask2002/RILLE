"""Compare exact media and clocks between two completed guarded Figure 10 replays."""

import argparse
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re

import numpy as np
from PIL import Image


CROP = (244, 80, 1920, 974)
FIGURE_RGB = "ad6f33a15072c8d789c17929657d3f4381e6bc92419be504f1863ed79489ff3d"


def sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def image_path(root, values):
    images = root / "frames"
    path = (images / values["rgb"]).resolve()
    assert path.is_relative_to(images.resolve()), values["rgb"]
    assert sha(path) == values["sha256"], values["rgb"]
    return path


def pixel_metrics(a, b, crop=None):
    with Image.open(a) as x, Image.open(b) as y:
        first, second = x.convert("RGB"), y.convert("RGB")
        assert first.size == second.size
        if crop is not None:
            first, second = first.crop(crop), second.crop(crop)
        first_hash = sha256(first.tobytes()).hexdigest()
        second_hash = sha256(second.tobytes()).hexdigest()
        delta = np.abs(np.asarray(first, dtype=np.int16) - np.asarray(second, dtype=np.int16))
        pixel_max = delta.max(axis=2)
        return {
            "size_px": list(first.size),
            "archived_rgb_sha256": first_hash,
            "fresh_rgb_sha256": second_hash,
            "same_rgb": first_hash == second_hash,
            "pixels_changed": int(np.count_nonzero(pixel_max)),
            "mean_absolute_channel_error": float(delta.mean()),
            "p95_pixel_max_error": float(np.quantile(pixel_max, 0.95)),
            "max_channel_error": int(delta.max()),
        }


def drivers(folder):
    log = (folder / "kit.log").read_text(encoding="utf-8", errors="replace")
    return sorted(set(re.findall(r"driver version\s*:\s*([\d.]+)", log, flags=re.I)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("original", "fresh", "owner", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expect-submitted-crop", action="store_true",
                        help="Require the reference crop to match the submitted Figure 10 pixels")
    args = parser.parse_args()
    old, new = read(args.original / "replay.json"), read(args.fresh / "replay.json")
    owner = read(args.owner / "owner.json")
    assert owner["exit_code"] == owner["child_exit_code"] == 0
    assert owner["guard_reason"] is None and old["state"] == new["state"] == "PASS"
    keys = (
        "state", "source_trace_sha256", "scene", "isaac_version", "smoke",
        "render_resolution_px", "rendered_frames", "onboard_images", "onboard_resolution_px",
        "fixed_sun", "renderer", "front_facing_opening", "clean_shutdown", "experience_sha256",
    )
    checks = {key: old[key] == new[key] for key in keys}
    assert all(checks.values()), checks
    original_manifest = args.original / "frames.private.jsonl"
    fresh_manifest = args.fresh / "frames.private.jsonl"
    assert sha(original_manifest) == old["manifest_sha256"] and sha(fresh_manifest) == new["manifest_sha256"]
    original_rows, fresh_rows = rows(original_manifest), rows(fresh_manifest)
    assert len(original_rows) == len(fresh_rows) == 432
    timeline_fields = (
        "sequence", "source_index", "solver_tick", "delivery_ns", "imu_acquisition_ns",
        "eye_enu_m", "target_enu_m", "camera_matrix_max_error",
    )
    exact_fields = {key: 0 for key in timeline_fields}
    exterior_bytes = []
    stereo_bytes = []
    sampled_exterior = {}
    for a, b in zip(original_rows, fresh_rows, strict=True):
        for key in timeline_fields:
            exact_fields[key] += a[key] == b[key]
        paths = image_path(args.original, a), image_path(args.fresh, b)
        exact_png = a["sha256"] == b["sha256"]
        exterior_bytes.append(exact_png)
        if a["sequence"] == 14:
            figure = {
                "sequence": a["sequence"], "solver_tick": a["solver_tick"],
                "delivery_ns": a["delivery_ns"],
                "source_png_sha256_archived": a["sha256"], "source_png_sha256_fresh": b["sha256"],
                "same_png_bytes": exact_png, "full_frame": pixel_metrics(*paths),
                "crop": pixel_metrics(*paths, CROP),
            }
        if (a["sequence"] - 1) % 24 == 0 or a["sequence"] == 432:
            sampled_exterior[str(a["sequence"])] = pixel_metrics(*paths)
        for x, y in zip(a["onboard"], b["onboard"], strict=True):
            for key in ("rover", "eye", "delivery_ns", "solver_tick"):
                assert x[key] == y[key], (a["sequence"], key)
            paths = image_path(args.original, x), image_path(args.fresh, y)
            stereo_bytes.append({
                "sequence": a["sequence"], "rover": x["rover"], "eye": x["eye"],
                "same_png": x["sha256"] == y["sha256"], "metrics": pixel_metrics(*paths),
            })
    assert all(exact_fields[key] == 432 for key in timeline_fields[:-1]), exact_fields
    if args.expect_submitted_crop:
        assert figure["crop"]["archived_rgb_sha256"] == FIGURE_RGB
    assert len(stereo_bytes) == 12
    resources = rows(args.owner / "resources.jsonl")
    result = {
        "schema": "rille.scitech-paper3.figure10-fresh-rtx-replay/1",
        "matched_configuration": list(checks),
        "source_trace_sha256": old["source_trace_sha256"], "scene_sha256": old["scene"]["scene_sha256"],
        "archived_manifest_sha256": old["manifest_sha256"],
        "fresh_manifest_sha256": new["manifest_sha256"], "timeline_exact_rows": exact_fields,
        "exterior_frames": len(exterior_bytes), "exact_exterior_pngs": sum(exterior_bytes),
        "onboard_images": len(stereo_bytes), "exact_onboard_pngs": sum(row["same_png"] for row in stereo_bytes),
        "figure10_exterior": figure, "sampled_exterior_metrics": sampled_exterior, "onboard_metrics": stereo_bytes,
        "driver_versions": {"reference": drivers(args.original), "fresh": drivers(args.fresh)},
        "guard": {
            "exit_code": owner["exit_code"], "elapsed_s": owner["wall_s"], "admission_mode": owner["admission_mode"],
            "initial_gpu": owner["initial_gpu"],
            "peak_sampled_vram_mib": max(row["vram_mib"] for row in resources),
            "peak_sampled_temperature_c": max(row["gpu_temp_c"] for row in resources),
        },
    }
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "exterior_frames", "exact_exterior_pngs", "onboard_images", "exact_onboard_pngs",
        "figure10_exterior", "guard",
    )}, indent=2))


if __name__ == "__main__":
    main()
