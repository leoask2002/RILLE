"""Check the submitted orbital panels and stereo support views against exact source exports."""

import argparse
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

SOURCE_HASHES = {
    "orbital-tracks.png": "4fcddf00e1bb7b46b598b304143ad607bad42cd415c4363553d8590764d4d86f",
    "notion-registered-comparison.png": "34d1757a5d875212903b6a0f7d4961f658c5a3a790b74eebee022b919cd4df2d",
    "notion-stereo-support.png": "c0f6adda35f6272cc7515e1c9419eb8bb3a1ac3d8a3b07cd8f0ee29d8ed8a935",
}
SUBMITTED_RGB_HASHES = {
    4: "fe12d51e28cfb8b05d09d8e5cdef6aae9b59b530b410a54c30f08d7492d266e2",
    5: "b504a3e09bbdfcc6da577b2dd79585822f15d25f9778fdd980bfd33c6bad6a3d",
    6: "4ce2a045012a506fe458b65e496e8450747821be9936cabaa31fe4c42f8c84c4",
}
PANELS = (
    ("figure_4_tracks", "orbital-tracks.png", (77, 145, 935, 810), 4, (18, 4, 1049, 800)),
    ("figure_4_inset", "orbital-tracks.png", (1026, 221, 1457, 652), 4, (1069, 9, 1843, 647)),
    ("figure_5_cnnb", "notion-registered-comparison.png", (43, 222, 717, 816), 5, (4, 4, 933, 800)),
    (
        "figure_5_local",
        "notion-registered-comparison.png",
        (762, 222, 1436, 816),
        5,
        (967, 4, 1894, 800),
    ),
)
ROVER_COLORS = (
    (46, 217, 237),
    (255, 196, 6),
    (156, 252, 219),
    (255, 147, 15),
    (169, 234, 255),
    (255, 113, 103),
    (123, 217, 165),
    (248, 163, 232),
)


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def load_image(path, expected_hash, *, png_bytes=False):
    png = path.read_bytes()
    with Image.open(BytesIO(png)) as source:
        rgb = source.convert("RGB")
    measured = sha256(png if png_bytes else rgb.tobytes()).hexdigest()
    require(measured == expected_hash, f"Image hash differs: {path.name}")
    return rgb


def align(source, submitted):
    a, b = [cv2.cvtColor(image, cv2.COLOR_RGB2GRAY) for image in (source, submitted)]
    sift = cv2.SIFT_create()
    a_keys, a_features = sift.detectAndCompute(a, None)
    b_keys, b_features = sift.detectAndCompute(b, None)
    pairs = cv2.BFMatcher().knnMatch(a_features, b_features, k=2)
    matches = [first for first, second in pairs if first.distance < 0.70 * second.distance]
    require(len(matches) >= 35, "Too few orbital image feature matches")
    x = np.array([a_keys[match.queryIdx].pt for match in matches], dtype=np.float32)
    y = np.array([b_keys[match.trainIdx].pt for match in matches], dtype=np.float32)
    held_out = np.arange(len(matches)) % 5 == 0
    transform, _ = cv2.estimateAffine2D(x[~held_out], y[~held_out], ransacReprojThreshold=2)
    require(transform is not None, "Orbital affine fit failed")
    held_error = np.linalg.norm(
        x[held_out] @ transform[:, :2].T + transform[:, 2] - y[held_out], axis=1
    )
    consistent = held_error < 2
    require(consistent.mean() >= 0.70, "Held-out orbital feature agreement is below 70 percent")
    size = b.shape[::-1]
    image_mask = np.full(a.shape, 255, dtype=np.uint8)
    overlap = cv2.warpAffine(image_mask, transform, size, flags=cv2.INTER_NEAREST) > 0
    warped_gray = cv2.warpAffine(a, transform, size, flags=cv2.INTER_LINEAR)
    correlation = float(np.corrcoef(warped_gray[overlap], b[overlap])[0, 1])
    require(correlation >= 0.98, "Orbital background correlation is below 0.98")
    exact_fractions = []
    for filter_mode in (cv2.INTER_NEAREST, cv2.INTER_LINEAR, cv2.INTER_CUBIC, cv2.INTER_LANCZOS4):
        candidate = cv2.warpAffine(source, transform, size, flags=filter_mode)
        exact_fractions.append(
            float(np.mean(np.all(candidate[overlap] == submitted[overlap], axis=1)))
        )
    return transform, {
        "held_out_matches": int(held_out.sum()),
        "held_out_within_2_px": int(consistent.sum()),
        "held_out_inlier_p95_px": float(np.quantile(held_error[consistent], 0.95)),
        "gray_correlation_in_overlap": correlation,
        "best_exact_rgb_fraction_in_overlap_across_four_resamplers": max(exact_fractions),
    }


def label_colors(panel):
    if panel.startswith("figure_4_"):
        return {f"R{i:02}": (color, color) for i, color in enumerate(ROVER_COLORS, 1)}
    if panel == "figure_5_cnnb":
        return {"CNN-B": ((73, 223, 219), (8, 109, 128))}
    return {"local Censible": ((255, 196, 87), (255, 196, 87))}


def compare_overlays(source, submitted, transform, panel):
    source = source.astype(np.int16)
    submitted = submitted.astype(np.int16)
    result = {}
    for label, (original, final) in label_colors(panel).items():
        rows, columns = np.where(np.all(source == original, axis=2))
        if len(rows) < 30:
            result[label] = {
                "source_color_pixels": len(rows),
                "check": "insufficient visible source ink",
            }
            continue
        xy = np.column_stack((columns, rows))
        x, y = np.rint(xy @ transform[:, :2].T + transform[:, 2]).astype(int).T
        visible = (x >= 0) & (x < submitted.shape[1]) & (y >= 0) & (y < submitted.shape[0])
        require(visible.any(), f"Overlay outside submitted panel: {label}")
        ink = np.max(np.abs(submitted - final), axis=2) <= 27
        require(ink.any(), f"Overlay color absent: {label}")
        distance = cv2.distanceTransform(
            (~ink).astype(np.uint8), cv2.DIST_L2, cv2.DIST_MASK_PRECISE
        )
        near = float(np.mean(distance[y[visible], x[visible]] <= 3))
        require(near >= 0.93, f"Overlay agreement below 93 percent: {panel} {label}")
        result[label] = {
            "mapped_source_color_pixels": int(visible.sum()),
            "fraction_within_3_px": near,
        }
    return result


def compare_stereo(source, submitted):
    starts_source = ((44, 137), (459, 137), (44, 429), (459, 429))
    starts_final = ((6, 0), (577, 0), (6, 368), (577, 368))
    expected, extracted = [], []
    for (x, y), (u, v) in zip(starts_source, starts_final, strict=True):
        rgb = np.asarray(source.crop((x, y, x + 386, y + 240)), dtype=np.int16)
        source_mask = (rgb[..., 1] - rgb[..., 0] > 50).astype(np.uint8)
        expected.append(cv2.resize(source_mask, (543, 332), interpolation=cv2.INTER_NEAREST) > 0)
        gray = np.asarray(submitted.crop((u, v, u + 543, v + 332)).convert("L"))
        extracted.append((gray >= 135) | ((gray >= 35) & (gray <= 70)))
    result = []
    for index, mask in enumerate(expected):
        scores = [
            float(np.count_nonzero(mask & other) / np.count_nonzero(mask | other))
            for other in extracted
        ]
        same = scores[index]
        other_best = max(value for j, value in enumerate(scores) if j != index)
        require(
            same >= 0.93 and same - other_best >= 0.12,
            f"Stereo support view order mismatch at view {index + 1}",
        )
        result.append(
            {"view": index + 1, "matched_mask_iou": same, "next_best_mask_iou": other_best}
        )
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extracted", type=Path, required=True)
    parser.add_argument("--orbital", type=Path, required=True)
    parser.add_argument("--stereo", type=Path, required=True)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    cv2.setRNGSeed(0)
    submitted = {
        figure: load_image(args.extracted / f"figure-{figure:02}-submitted.png", rgb_hash)
        for figure, rgb_hash in SUBMITTED_RGB_HASHES.items()
    }
    archived = {
        name: load_image(
            (args.stereo if name == "notion-stereo-support.png" else args.orbital) / name,
            expected,
            png_bytes=True,
        )
        for name, expected in SOURCE_HASHES.items()
    }
    result = {}
    for label, name, source_box, figure, final_box in PANELS:
        source = np.asarray(archived[name].crop(source_box))
        final = np.asarray(submitted[figure].crop(final_box))
        transform, metrics = align(source, final)
        result[label] = {**metrics, "overlays": compare_overlays(source, final, transform, label)}
    result["figure_6_stereo_views"] = compare_stereo(
        archived["notion-stereo-support.png"], submitted[6]
    )
    print(json.dumps({"opencv": cv2.__version__, "panels": result}, indent=2))


if __name__ == "__main__":
    main()
