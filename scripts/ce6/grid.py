"""Lossless, restartable raster tiling for the RILLE 2 source grid."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.windows import Window


def sha256(path):
    with Path(path).open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def json_bytes(item):
    return (json.dumps(item, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def save_json(path, item):
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as result:
        result.write(json_bytes(item))
        temporary = Path(result.name)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def finite_metadata(values):
    return [v if v is None or math.isfinite(v) else str(v) for v in values]


def describe(source):
    return {
        "shape_rc": [source.height, source.width],
        "bounds_xy": list(source.bounds),
        "spacings_xy": list(source.res),
        "affine_corner_xy": list(source.transform)[:6],
        "pixel_center": "affine(col + 0.5, row + 0.5)",
        "crs_wkt": source.crs.to_wkt() if source.crs else None,
        "bands": source.count,
        "dtype": list(source.dtypes),
        "nodata": finite_metadata(source.nodatavals),
        "color_interpretation": [item.name for item in source.colorinterp],
        "mask_flags": [[item.name for item in flags] for flags in source.mask_flag_enums],
        "offsets": finite_metadata(source.offsets),
        "scales": finite_metadata(source.scales),
        "units": list(source.units),
        "block_shapes": [list(shape) for shape in source.block_shapes],
        "tags": source.tags(),
        "band_tags": [source.tags(band) for band in source.indexes],
        "associated_files": [Path(file).name for file in source.files],
    }


def tile_name(row, col):
    return f"r{row:04d}-c{col:04d}"


def expected_tiles(shape, tile):
    rows, cols = (math.ceil(n / tile) for n in shape)
    return [(row, col) for row in range(rows) for col in range(cols)]


def tile_windows(shape, tile, halo, row, col):
    height, width = shape
    owner = [row * tile, col * tile, min((row + 1) * tile, height), min((col + 1) * tile, width)]
    top, left, bottom, right = owner
    stored = [
        max(0, top - halo),
        max(0, left - halo),
        min(height, bottom + halo),
        min(width, right + halo),
    ]
    return owner, stored


def tile_slice(window, stored):
    return (
        slice(window[0] - stored[0], window[2] - stored[0]),
        slice(window[1] - stored[1], window[3] - stored[1]),
    )


def digest_arrays(pixels, mask, window):
    digest = hashlib.sha256()
    for array in (pixels, mask):
        digest.update(np.ascontiguousarray(array[(..., *window)]).view(np.uint8))
    return digest.hexdigest()


def seam_hashes(pixels, mask, owner, stored, shape, halo):
    r0, c0, r1, c1 = owner
    h, w = shape
    boxes = {
        "north": (r0, h, [max(0, r0 - halo), c0, min(h, r0 + halo), c1]),
        "south": (r1, h, [max(0, r1 - halo), c0, min(h, r1 + halo), c1]),
        "west": (c0, w, [r0, max(0, c0 - halo), r1, min(w, c0 + halo)]),
        "east": (c1, w, [r0, max(0, c1 - halo), r1, min(w, c1 + halo)]),
    }
    return {
        edge: digest_arrays(pixels, mask, tile_slice(window, stored))
        for edge, (boundary, length, window) in boxes.items()
        if 0 < boundary < length
    }


def load_receipt(root, name, identity, *, verify_hash):
    folder = root / "tiles" / name
    receipt = json.loads((folder / "tile.json").read_bytes())
    tile = folder / "pixels.npz"
    if receipt["job_sha256"] != identity or receipt["tile"] != name:
        raise ValueError(f"Tile {name} belongs to a different build")
    if tile.stat().st_size != receipt["bytes"] or (
        verify_hash and sha256(tile) != receipt["sha256"]
    ):
        raise ValueError(f"Tile payload failed integrity check: {name}")
    return receipt


def commit_tile(root, name, identity, owner, stored, pixels, band_valid, shape, halo):
    start = time.perf_counter()
    base = root / "tiles"
    owned = tile_slice(owner, stored)
    with tempfile.TemporaryDirectory(dir=root, prefix=f".pending-{name}-") as tmp:
        stage = Path(tmp) / name
        stage.mkdir()
        payload = stage / "pixels.npz"
        np.savez(payload, pixels=pixels, band_valid=band_valid)
        valid = np.all(band_valid[(..., *owned)], axis=0)
        record = {
            "tile": name,
            "job_sha256": identity,
            "owner_rc": owner,
            "stored_rc": stored,
            "cells": valid.size,
            "valid_cells_all_bands": int(np.count_nonzero(valid)),
            "seams": seam_hashes(pixels, band_valid, owner, stored, shape, halo),
            "bytes": payload.stat().st_size,
            "sha256": sha256(payload),
        }
        save_json(stage / "tile.json", record)
        stage.rename(base / name)
    return record, time.perf_counter() - start


def selected_columns(shape, tile, pilot):
    tiles = expected_tiles(shape, tile)
    if not pilot:
        return tiles
    maxrow, maxcol = tiles[-1]
    return sorted({(0, 0), (maxrow // 2, maxcol // 2), (maxrow, maxcol)})


def pack(source_path, root, name, tile, halo, workers, pilot, source_digest):
    start = time.perf_counter()
    root.mkdir(parents=True, exist_ok=True)
    (root / "tiles").mkdir(exist_ok=True)
    digest = sha256(source_path)
    if source_digest and digest != source_digest.lower():
        raise ValueError(f"Original source digest failed verification: {source_path}")
    with rasterio.Env(GDAL_CACHEMAX=256 * 1024**2, PROJ_NETWORK="OFF"), rasterio.open(
        source_path
    ) as source:
        code = sha256(__file__)
        inputs = [
            {"name": Path(path).name, "bytes": Path(path).stat().st_size, "sha256": sha256(path)}
            for path in source.files
            if Path(path).resolve() != source_path.resolve()
        ]
        metadata = describe(source)
        spec = {
            "schema": "rille2.source-grid/1",
            "layer": name,
            "source": {"name": source_path.name, "bytes": source_path.stat().st_size, "sha256": digest},
            "associated_inputs": inputs,
            "grid": metadata,
            "tile_size_pixels": tile,
            "halo_pixels": halo,
            "build_code_sha256": code,
            "support_definition": "per-band GDAL valid mask intersected with finite source samples",
            "accuracy_claim": None,
        }
        spec_path = root / "grid.json"
        identity = hashlib.sha256(json_bytes(spec)).hexdigest()
        if spec_path.exists() and spec_path.read_bytes() != json_bytes(spec):
            raise ValueError("Incompatible source or configuration. Use a fresh output directory.")
        save_json(spec_path, spec)
        shape = metadata["shape_rc"]
        receipts = []
        new_times = []
        read_seconds = 0.0
        by_row = {}
        resumed = 0
        for row, col in selected_columns(shape, tile, pilot):
            key = tile_name(row, col)
            if (root / "tiles" / key).exists():
                receipts.append(load_receipt(root, key, identity, verify_hash=True))
                resumed += 1
            else:
                by_row.setdefault(row, []).append(col)

        with ThreadPoolExecutor(max_workers=workers) as executor:
            for row, columns in by_row.items():
                requests = [tile_windows(shape, tile, halo, row, col) for col in columns]
                top = requests[0][1][0]
                bottom = requests[0][1][2]
                left = requests[0][1][1]
                right = requests[-1][1][3]
                source_window = Window(left, top, right - left, bottom - top)
                read_started = time.perf_counter()
                pixels = source.read(window=source_window)
                valid = source.read_masks(window=source_window) != 0
                valid &= np.isfinite(pixels)
                read_seconds += time.perf_counter() - read_started
                futures = []
                for col, (owner, stored) in zip(columns, requests, strict=True):
                    sl = tile_slice(stored, [top, left, bottom, right])
                    futures.append(
                        executor.submit(
                            commit_tile,
                            root,
                            tile_name(row, col),
                            identity,
                            owner,
                            stored,
                            pixels[(..., *sl)],
                            valid[(..., *sl)],
                            shape,
                            halo,
                        )
                    )
                for future in futures:
                    receipt, elapsed = future.result()
                    receipts.append(receipt)
                    new_times.append(elapsed)
    receipts.sort(key=lambda item: item["tile"])
    index = {
        "schema": "rille2.tile-index/1",
        "grid_sha256": identity,
        "complete": not pilot,
        "tiles": receipts,
    }
    summary = verify_adjacency(index, spec)
    name = "pilot.json" if pilot else "index.json"
    save_json(root / name, index)
    elapsed = time.perf_counter() - start
    return {
        "manifest": str(root / name),
        **summary,
        "tiles_written": len(new_times),
        "tiles_reused_after_hash_check": resumed,
        "wall_seconds_including_source_hash": elapsed,
        "source_window_decode_seconds": read_seconds,
        "total_writer_seconds": sum(new_times),
        "tiles_written_per_wall_second": len(new_times) / elapsed,
    }


def verify_adjacency(index, spec):
    shape = spec["grid"]["shape_rc"]
    tile, halo = spec["tile_size_pixels"], spec["halo_pixels"]
    found = {record["tile"]: record for record in index["tiles"]}
    expected = {tile_name(row, col): (row, col) for row, col in expected_tiles(shape, tile)}
    if len(found) != len(index["tiles"]) or found.keys() - expected.keys():
        raise ValueError("Tile index has duplicates or out-of-footprint addresses")
    if index["complete"] and found.keys() != expected.keys():
        raise ValueError("Tile index leaves a gap in the source footprint")
    pairs = 0
    valid = 0
    owned = 0
    for key, record in found.items():
        row, col = expected[key]
        owner, stored = tile_windows(shape, tile, halo, row, col)
        if record["owner_rc"] != owner or record["stored_rc"] != stored:
            raise ValueError(f"Out-of-position tile: {key}")
        cells = (owner[2] - owner[0]) * (owner[3] - owner[1])
        if cells != record["cells"] or not 0 <= record["valid_cells_all_bands"] <= cells:
            raise ValueError(f"Invalid support counts: {key}")
        owned += cells
        valid += record["valid_cells_all_bands"]
        for next_key, edge, other in (
            (tile_name(row + 1, col), "south", "north"),
            (tile_name(row, col + 1), "east", "west"),
        ):
            if next_key in found:
                if record["seams"][edge] != found[next_key]["seams"][other]:
                    raise ValueError(f"Neighbor halos differ: {key}, {next_key}")
                pairs += 1
    return {
        "tiles": len(found),
        "expected_tiles": len(expected),
        "source_sites_in_index": owned,
        "source_sites_valid_all_bands": valid,
        "valid_fraction_of_indexed_cells": valid / owned,
        "neighbor_seams_verified": pairs,
        "data_bytes": sum(item["bytes"] for item in found.values()),
    }


def verify(root, pilot, original=None):
    start = time.perf_counter()
    spec_path = root / "grid.json"
    spec = json.loads(spec_path.read_bytes())
    index = json.loads((root / ("pilot.json" if pilot else "index.json")).read_bytes())
    identity = sha256(spec_path)
    if index["grid_sha256"] != identity or index["complete"] == pilot:
        raise ValueError("Index and source-grid identity differ")
    summary = verify_adjacency(index, spec)
    for record in index["tiles"]:
        actual = load_receipt(root, record["tile"], identity, verify_hash=True)
        if actual != record:
            raise ValueError("Tile sidecar and sealed index differ")
    if original is not None:
        expected = spec["source"]["sha256"]
        if sha256(original) != expected:
            raise ValueError("Restore original source hash mismatch")
        picks = sorted({0, len(index["tiles"]) // 2, len(index["tiles"]) - 1})
        with rasterio.open(original) as source:
            for pick in picks:
                record = index["tiles"][pick]
                r0, c0, r1, c1 = record["stored_rc"]
                win = Window(c0, r0, c1 - c0, r1 - r0)
                raw = source.read(window=win)
                valid = (source.read_masks(window=win) != 0) & np.isfinite(raw)
                with np.load(root / "tiles" / record["tile"] / "pixels.npz", allow_pickle=False) as a:
                    if raw.tobytes() != a["pixels"].tobytes() or not np.array_equal(
                        valid, a["band_valid"]
                    ):
                        raise ValueError("Restored tile differs from original source pixels")
        summary["source_pixel_roundtrip_tiles"] = len(picks)
    return {**summary, "wall_seconds": time.perf_counter() - start, "manifest_sha256": identity}


def read_window(root, box, *, require_complete=True):
    """Read original pixels and support with a half-open source row/column window."""
    root = Path(root)
    spec = json.loads((root / "grid.json").read_bytes())
    if require_complete and not (root / "index.json").is_file():
        raise ValueError("A sealed full tile index is required")
    r0, c0, r1, c1 = box
    height, width = spec["grid"]["shape_rc"]
    if not (0 <= r0 < r1 <= height and 0 <= c0 < c1 <= width):
        raise ValueError("Window is outside source bounds")
    grid = spec["grid"]
    output = np.empty((grid["bands"], r1 - r0, c1 - c0), dtype=grid["dtype"][0])
    valid = np.empty(output.shape, dtype=bool)
    tile = spec["tile_size_pixels"]
    for row in range(r0 // tile, (r1 - 1) // tile + 1):
        for col in range(c0 // tile, (c1 - 1) // tile + 1):
            owner, stored = tile_windows([height, width], tile, spec["halo_pixels"], row, col)
            common = [max(r0, owner[0]), max(c0, owner[1]), min(r1, owner[2]), min(c1, owner[3])]
            dest = (..., *tile_slice(common, box))
            src = (..., *tile_slice(common, stored))
            with np.load(root / "tiles" / tile_name(row, col) / "pixels.npz", allow_pickle=False) as data:
                output[dest] = data["pixels"][src]
                valid[dest] = data["band_valid"][src]
    return output, valid


def query(root, box):
    """Return a bounded native window, its original masks, and the coordinate convention."""
    from affine import Affine

    r0, c0, r1, c1 = box
    if r1 - r0 > 32 or c1 - c0 > 32:
        raise ValueError("CLI query supports windows up to 32 × 32 posts; use read_window for arrays")
    values, support = read_window(root, box)
    path = root / "grid.json"
    grid = json.loads(path.read_bytes())["grid"]
    affine = Affine(*grid["affine_corner_xy"])
    return {"window_rc_half_open": box,
            "corner_affine_xy": list(affine * Affine.translation(c0, r0))[:6],
            "row0_col0_pixel_center_xy_m": list(affine * (c0 + .5, r0 + .5)),
            "bands": [[[sample.item() if admitted else None for sample, admitted in zip(row, keep, strict=True)]
                       for row, keep in zip(band, mask, strict=True)]
                      for band, mask in zip(values, support, strict=True)],
            "band_support": support.tolist(), "grid_sha256": sha256(path),
            "source_wkt": grid["crs_wkt"], "spacings_xy": grid["spacings_xy"],
            "units": grid["units"], "source_sample_scales": grid["scales"], "source_sample_offsets": grid["offsets"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    inspect = subs.add_parser("inspect")
    inspect.add_argument("sources", nargs="+", type=Path)
    build = subs.add_parser("pack")
    build.add_argument("source", type=Path)
    build.add_argument("output", type=Path)
    build.add_argument("--layer", required=True)
    build.add_argument("--source-sha256")
    build.add_argument("--tile", type=int, default=1024)
    build.add_argument("--halo", type=int, default=2)
    build.add_argument("--workers", type=int, default=6)
    build.add_argument("--pilot", action="store_true")
    audit = subs.add_parser("verify")
    audit.add_argument("output", type=Path)
    audit.add_argument("--pilot", action="store_true")
    audit.add_argument("--original", type=Path)
    lookup = subs.add_parser("query")
    lookup.add_argument("output", type=Path)
    lookup.add_argument("window_rc", nargs=4, type=int, metavar="PIXEL")
    args = parser.parse_args()
    if args.action == "inspect":
        result = {}
        for path in args.sources:
            with rasterio.open(path) as source:
                result[str(path)] = describe(source)
    elif args.action == "pack":
        if not 1 <= args.halo <= args.tile // 2 or not 1 <= args.workers <= 16:
            parser.error("Require at least one halo pixel, at most half a tile, and 1–16 writers.")
        result = pack(
            args.source, args.output, args.layer, args.tile, args.halo, args.workers,
            args.pilot, args.source_sha256,
        )
    elif args.action == "query":
        result = query(args.output, args.window_rc)
    else:
        result = verify(args.output, args.pilot, args.original)
    print(json_bytes(result).decode(), end="")


if __name__ == "__main__":
    main()
