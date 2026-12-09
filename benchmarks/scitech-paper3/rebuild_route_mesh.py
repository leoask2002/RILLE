"""Recover the submitted 200 m heightfield crop from hash-pinned Atlas tiles."""

import argparse
from collections import Counter
from contextlib import nullcontext
from hashlib import file_digest, sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

import numpy as np


PINS = Path(__file__).with_name("route-mesh-source-pins.json")
MESH_NAME = "atlas-diagonal-ground.private.npz"


def file_sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def read_tile(name, pin, directory, archive):
    if archive is None:
        path = directory / name
        size = path.stat().st_size
        load = path.read_bytes
    else:
        size = archive.getinfo(name).file_size
        load = lambda: archive.read(name)
    if size != pin["bytes"]:
        raise SystemExit(f"Ground tile length differs: {Path(name).name}")
    data = load()
    if sha256(data).hexdigest() != pin["sha256"]:
        raise SystemExit(f"Ground tile digest differs: {Path(name).name}")
    return BytesIO(data)


def crop_source(pins, directory, archive):
    begin = np.array(pins["crop_begin_tile_grid_index_en"])
    end = np.array(pins["crop_end_tile_grid_index_en"])
    shape = (end - begin)[::-1]
    mesh = np.full(shape, np.nan, dtype="f4")
    seen = np.zeros(shape, dtype=bool)
    kinds = Counter()
    count = pins["ground_tile_cells_per_side"]
    block = pins["block_size"]
    for name, pin in pins["tiles"].items():
        origin = np.array(pin["tile_origin_index_en"])
        lo, hi = np.maximum(origin, begin), np.minimum(origin + count, end)
        a, b = lo - origin, hi - origin
        h_slice = np.s_[a[1]:b[1], a[0]:b[0]]
        k_slice = np.s_[a[1] * block:b[1] * block, a[0] * block:b[0] * block]
        with np.load(read_tile(name, pin, directory, archive), allow_pickle=False) as member:
            h = member["inherited_enu_z_m"].reshape(count, block, count, block).mean(axis=(1, 3))
            k = member["inherited_source_kind"][k_slice]
            values, totals = np.unique(k, return_counts=True)
            kinds.update(dict(zip(map(int, values), map(int, totals), strict=True)))
        a, b = lo - begin, hi - begin
        destination = np.s_[a[1]:b[1], a[0]:b[0]]
        if seen[destination].any():
            raise SystemExit("Pinned route tile crops unexpectedly overlap.")
        mesh[destination] = h[h_slice]
        seen[destination] = True
    if not seen.all() or not np.isfinite(mesh).all():
        raise SystemExit("Pinned tiles do not provide complete finite route coverage.")
    coords = [
        lo + pins["spacing_m"] * np.arange(first, last)
        for lo, first, last in zip(pins["crop_grid_origin_en_m"], begin, end, strict=True)
    ]
    return coords, mesh, kinds


def write_transport(mesh, route, path, pins):
    with ZipFile(path, "x") as archive:
        for target_name, source in ((MESH_NAME, mesh), ("route.json", route)):
            info = ZipInfo(target_name, (2026, 11, 29, 20, 31, 30))
            info.create_system = 0
            info.external_attr = 0x81B60000
            archive.writestr(info, source.read_bytes())
    if file_sha(path) != pins["transport_sha256"]:
        raise SystemExit("Restored route transport archive digest differs.")
    return pins["transport_sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--atlas-root", type=Path)
    sources.add_argument("--atlas-zip", type=Path)
    parser.add_argument("--route-json", type=Path, help="optional original route to regenerate its transport ZIP")
    parser.add_argument("--output", type=Path, required=True, help="new route-only output directory")
    args = parser.parse_args()
    pins = json.loads(PINS.read_bytes())
    if args.output.exists():
        parser.error("choose a new output directory")
    if args.route_json and file_sha(args.route_json) != pins["route_sha256"]:
        raise SystemExit("Original route configuration digest differs.")
    parent = pins["parent_archive"]
    is_parent = args.atlas_zip is not None and args.atlas_zip.name == parent["name"]
    if is_parent and (args.atlas_zip.stat().st_size != parent["bytes"] or file_sha(args.atlas_zip) != parent["sha256"]):
        raise SystemExit("Frozen parent Atlas archive digest differs.")
    with (ZipFile(args.atlas_zip) if args.atlas_zip else nullcontext()) as archive:
        (east, north), mesh, categories = crop_source(pins, args.atlas_root, archive)
    args.output.mkdir()
    mesh_path = args.output / MESH_NAME
    with mesh_path.open("xb") as stream:
        np.savez_compressed(stream, east_m=east, north_m=north, up_m=mesh)
    if file_sha(mesh_path) != pins["mesh_sha256"]:
        raise SystemExit("Rebuilt route mesh digest differs.")
    receipt = {
        "selected_atlas_members": len(pins["tiles"]),
        "whole_parent_atlas_archive_verified": is_parent,
        "high_resolution_source_kind_counts": dict(sorted(categories.items())),
        "mesh_shape_north_east": mesh.shape,
        "mesh_sha256": pins["mesh_sha256"],
    }
    if args.route_json:
        receipt["plant_transport_sha256"] = write_transport(
            mesh_path, args.route_json, args.output / pins["transport_archive_name"], pins,
        )
    with (args.output / "route-mesh-verification.json").open("x", encoding="utf-8") as stream:
        json.dump(receipt, stream, indent=2)
        stream.write("\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
