"""Rebuild a real Chang'e-6 patch, or stage the complete author source grids."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import rasterio
from rasterio.windows import Window

from grid import pack, sha256, verify
from rille.portable_mujoco import run
from rille.portable_scene import TerrainBundle
from rille.scene_cli import DATA


MAP = (
    "Map1_DTM_0.03.tif",
    "https://zenodo.org/records/14934337/files/Map1_DTM_0.03.tif?download=1",
    15_600_229,
    "4021e3be08b311fbeb52cb935d302f502c115d11470a413899e9d9bcab21c081",
)
GRAS = "https://moon.bao.ac.cn/Moon/cedownload/CCD/CE6ATC/"
FULL = {
    "dem": (
        ("CE6_LCAM_DEM.rar", GRAS + "CE6_LCAM_DEM.rar", 104_911_780,
         "25b41b3cd3b8dc9497d0023932a166c069f2b60e4a9f3cc78d17570bc9819ea4"),
        ("CE6_LCAM_DEM_1cm.tif", 3_509_076_824,
         "f11d073471a63beeb739da7700d4274af0f6c6d09a2396a730bce2a2ff85ab2c"),
    ),
    "dom": (
        ("CE6_LCAM_DOM.rar", GRAS + "CE6_LCAM_DOM.rar", 166_683_318,
         "252b8617be1cb35732b0ae924766289e5b2e906e6a03527e4c200e91e36a3d9b"),
        ("CE6_LCAM_DOM_1cm.tif", 5_261_472_144,
         "fafb5e9aa45be58f75823d4b2903d991361b17db18e7048cc4ca2c22106328c5"),
    ),
}
ATTRIBUTION = {
    "creators": (
        "Chenxu Zhao, Zhaoqin Liu, Kaichang Di, Sheng Gou, Zongyu Yue, Wenzhe Fa, "
        "Jia Wang, Guolin Hu, Ziqing Cheng, Biao Wang, Wenhui Wan, Man Peng, Bin Xie, Yuke Kou"
    ),
    "title": "Supporting data for Characterization of meter- to hectometer-scale craters "
    "and centimeter-sized rocks in the Chang'e-6 landing site measured from descent imagery",
    "doi": "https://doi.org/10.5281/zenodo.14934337",
    "license": "https://creativecommons.org/licenses/by/4.0/",
    "changes": "Cropped Map 1 DTM, reversed raster rows, translated pixel centres and vertical datum "
    "into a local grid, and generated a collision heightfield, triangular mesh and synthetic views.",
}


def write_json(path, document):
    raw = (json.dumps(document, indent=2, allow_nan=False) + "\n").encode()
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def verify_member(path, size, digest):
    if path.stat().st_size != size or sha256(path) != digest:
        raise ValueError(f"Unexpected source length or SHA-256: {path}")


def acquire(cache, source, offline):
    name, url, size, digest = source
    path = cache / name
    if not path.exists():
        if offline:
            raise FileNotFoundError(f"Place the pinned original {name} in {cache}")
        with tempfile.TemporaryDirectory(dir=cache) as temporary:
            partial = Path(temporary) / name
            with urlopen(url, timeout=90) as reply, partial.open("wb") as stream:
                remaining = size
                while block := reply.read(min(1 << 20, remaining + 1)):
                    remaining -= len(block)
                    if remaining < 0:
                        raise ValueError(f"Publisher sent too many bytes for {name}")
                    stream.write(block)
            verify_member(partial, size, digest)
            partial.replace(path)
    verify_member(path, size, digest)
    return path


def extract(cache, archive, expected):
    name, size, digest = expected
    path = cache / name
    if not path.exists():
        with tempfile.TemporaryDirectory(dir=cache) as temporary:
            with (Path(temporary) / name).open("wb") as stream:
                subprocess.run(["tar.exe", "-xOf", str(archive), name], stdout=stream, check=True)
            verify_member(Path(temporary) / name, size, digest)
            (Path(temporary) / name).replace(path)
    verify_member(path, size, digest)
    return path


def build_grids(cache, output, offline, workers):
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    for key, (archive_spec, raster_spec) in FULL.items():
        raster = cache / raster_spec[0]
        if not raster.exists():
            raster = extract(cache, acquire(cache, archive_spec, offline), raster_spec)
        verify_member(raster, *raster_spec[1:])
        target = output / key
        pack(raster, target, key, 1024, 2, workers, False, raster_spec[-1])
        result = verify(target, False, raster)
        if result["tiles"] != 858 or result["source_sites_in_index"] != 874_942_128:
            raise RuntimeError(f"Incomplete author source grid: {key}")
        results[key] = result
    write_json(output / "verification.json", results)


def patch(source):
    """Use one source-aligned, fully observed 4.8 × 2.4 m patch."""
    column, row, width, height = 800, 1000, 161, 81
    with rasterio.open(source) as raster:
        affine = raster.transform
        if raster.shape != (2086, 1760) or not np.allclose(
            (affine.a, affine.b, affine.d, affine.e), (0.03, 0, 0, -0.03), atol=1e-10, rtol=0
        ):
            raise ValueError("Unexpected Map 1 source grid")
        values = raster.read(1, window=Window(column, row, width, height), masked=True)
        if np.ma.getmaskarray(values).any() or not np.isfinite(values.data).all():
            raise ValueError("Drive patch contains unsupported terrain")
        up = values.data[::-1].astype(np.float64)
        origin = [*raster.xy(row + height - 1, column), float(up[0, 0])]
        source_crs = raster.crs.to_wkt() if raster.crs else None
    up -= origin[2]
    east = np.arange(width, dtype=float) * affine.a
    north = np.arange(height, dtype=float) * -affine.e
    return east, north, up, {
        "source_window_col_row_width_height": [column, row, width, height],
        "southwest_pixel_centre_source_xyz_m": origin,
        "source_transform_gdal": list(affine.to_gdal()),
        "source_crs_wkt": source_crs,
        "terrain_spacing_m": 0.03,
    }


def geometry(east, north, up):
    x, y = np.meshgrid(east, north)
    vertices = np.column_stack((x.ravel(), y.ravel(), up.ravel()))
    indices = np.arange(up.size, dtype=np.int32).reshape(up.shape)
    a, b, c, d = (view.ravel() for view in
                  (indices[:-1, :-1], indices[:-1, 1:], indices[1:, :-1], indices[1:, 1:]))
    faces = np.column_stack((a, b, c, b, d, c)).reshape(-1, 3)
    return vertices, faces


def render_patch(output, backend, vertices, faces):
    from rille.render import Renderer, _inputs, _publish

    case = {
        "id": "map1-patch",
        "camera": {
            "eye_enup_m": [0.4, 0.65, 0.95],
            "target_enup_m": [3.3, 1.35, 0.05],
            "horizontal_fov_deg": 60,
            "resolution_px": [160, 100],
        },
        "sun": {"azimuth_deg": 95, "elevation_deg": 17, "radius_deg": 0.264},
    }
    width, height, inputs = _inputs([case])
    renderer = Renderer(backend, vertices.astype(np.float32), faces.ravel(), (width, height, inputs))
    result = renderer.run()
    hits = int(np.count_nonzero(result[0] > 0))
    if hits == 0:
        raise RuntimeError("Patch camera returned no terrain hits")
    return {
        "case": case, "backend": backend, "hits": hits,
        "products": _publish(output, "camera", [case], (width, height), result),
    }


def smoke(cache, output, offline, render):
    source = acquire(cache, MAP, offline)
    east, north, up, source_grid = patch(source)
    profiles_path = DATA / "portable-rovers-byor-example-v1.json"
    profiles = profiles_path.read_bytes()
    manifest = {
        "schema": "rille.ce6-map1-smoke/1",
        "frame": {"axes": ["easting", "northing", "up"], "units": "m", **source_grid},
        "route": {"start_en_m": [0.75, 1.2], "end_east_m": 3.9, "max_cross_track_m": 0.25},
        "source_sha256": MAP[-1],
        "source_attribution": ATTRIBUTION,
        "rover_profiles": profiles_path.name,
        "assets": {profiles_path.name: {"sha256": hashlib.sha256(profiles).hexdigest()}},
        "scope": "Map 1 native-geometry patch, portable MuJoCo rigid-contact profile.",
    }
    output.mkdir(parents=True, exist_ok=False)
    vertices, faces = geometry(east, north, up)
    mesh = output / "terrain.obj"
    with mesh.open("w", encoding="ascii", newline="\n") as stream:
        np.savetxt(stream, vertices, fmt="v %.10f %.10f %.10f")
        np.savetxt(stream, faces + 1, fmt="f %d %d %d")
    manifest["assets"][mesh.name] = {"sha256": sha256(mesh)}
    (output / profiles_path.name).write_bytes(profiles)
    manifest_hash = write_json(output / "scene.json", manifest)
    drive = run(TerrainBundle(output, manifest_hash, manifest, east, north, up, float(east[80]),
                              json.loads(profiles)), "byor-survey-proxy")
    drive["scope"] = (
        "Chang'e-6 Zhao Map 1 terrain, CPU rigid contact. "
        "The portable controller uses simulated pose for this integration check."
    )
    write_json(output / "drive.json", drive)
    if not drive["passed"]:
        raise RuntimeError(f"Portable drive gates failed. See {output / 'drive.json'}")
    if render:
        write_json(output / "camera.json", render_patch(output, render, vertices, faces))
    print(f"RILLE CHANG'E-6 PASS ({output / 'drive.json'})")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("smoke", "full-grid"))
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--render", choices=("cpu", "cuda"))
    parser.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = parser.parse_args()
    os.environ["PROJ_NETWORK"] = "OFF"
    args.cache.mkdir(parents=True, exist_ok=True)
    if args.action == "full-grid":
        if args.render:
            parser.error("--render applies to the bounded drive patch")
        build_grids(args.cache.resolve(), args.output.resolve(), args.offline, args.workers)
    else:
        smoke(args.cache.resolve(), args.output.resolve(), args.offline, args.render)


if __name__ == "__main__":
    main()
