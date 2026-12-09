"""Rebuild the two submitted Paper 3 orbital inputs from public LROC PDS data."""

import argparse
from hashlib import file_digest
import json
from pathlib import Path
from shutil import copyfileobj
from urllib.request import urlopen
import warnings
from zipfile import ZipFile, ZipInfo

import numpy as np
from PIL import Image
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

MOON_RADIUS_M = 1737400.0
DI_ORIGIN_LAT_LON_DEG = (-45.4565011111111, 177.588297777778)
FRAME = 'CE4_Local0105_ORTHOGRAPHIC_METRES'
MAP_ID = 'atlas039-scale-february-native-001'


def _centers(bounds, spacing):
    west, south, east, north = bounds
    width, height = np.rint(np.array([east - west, north - south]) / spacing).astype(int)
    return np.meshgrid(
        west + (np.arange(width) + 0.5) * spacing,
        north - (np.arange(height) + 0.5) * spacing,
    )


def _source_xy(e, n, central_lat, central_lon):
    """Convert CE4 Local0105 orthographic metres to LROC spherical eqc metres."""
    latitude, longitude = np.deg2rad(DI_ORIGIN_LAT_LON_DEG)
    east, north = e / MOON_RADIUS_M, n / MOON_RADIUS_M
    cosine = np.sqrt(1.0 - east**2 - north**2)
    lat = np.arcsin(cosine * np.sin(latitude) + north * np.cos(latitude))
    lon = longitude + np.arctan2(east, cosine * np.cos(latitude) - north * np.sin(latitude))
    return (
        MOON_RADIUS_M * np.cos(np.deg2rad(central_lat)) * (lon - np.deg2rad(central_lon)),
        MOON_RADIUS_M * lat,
    )


def _sample_lroc(path, e, n, *, dem):
    # The caller verifies a locked digest before decoding this known PDS image.
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=Image.DecompressionBombWarning)
        with Image.open(path) as image:
            geokeys = image.tag_v2[34736]
            if (
                geokeys[3:5] != (0.0, 0.0)
                or geokeys[5:7] != (MOON_RADIUS_M, MOON_RADIUS_M)
                or not image.tag_v2[34737].startswith("Equirectangular Moon|")
                or image.mode != ("F" if dem else "L")
            ):
                raise ValueError("Unexpected native lunar GeoTIFF CRS or band type")
            sx, sy, _ = image.tag_v2[33550]
            i, j, _, x0, y0, _ = image.tag_v2[33922]
            if i or j or not np.allclose([sx, sy], 5.0 if dem else 1.4):
                raise ValueError("Unexpected native lunar GeoTIFF pixel registration")
            x, y = _source_xy(e, n, geokeys[2], geokeys[1])
            column, row = (x - x0) / sx - 0.5, (y0 - y) / sy - 0.5
            ci, ri = np.floor(column).astype(int), np.floor(row).astype(int)
            left, top = int(ci.min()), int(ri.min())
            right, bottom = int(ci.max()) + 2, int(ri.max()) + 2
            if not (0 <= left < right <= image.width and 0 <= top < bottom <= image.height):
                raise ValueError("Requested support is beyond the native lunar raster")
            source = np.asarray(image.crop((left, top, right, bottom)))
    c, r = ci - left, ri - top
    fx, fy = column - ci, row - ri
    samples = np.stack((source[r, c], source[r, c + 1], source[r + 1, c], source[r + 1, c + 1]))
    valid = np.all(np.isfinite(samples) & (samples > (-1e6 if dem else 0)), axis=0)
    top = samples[0] * (1.0 - fx) + samples[1] * fx
    bottom = samples[2] * (1.0 - fx) + samples[3] * fx
    return np.where(valid, (top * (1.0 - fy) + bottom * fy), np.nan).astype(np.float32)


def _dtm(path):
    """Read the existing 5 m projected LROC mesh as a mask-aware elevation raster."""
    with np.load(path, allow_pickle=False) as data:
        vertices, faces = data["vertices"], data["faces"]
    width = int(np.count_nonzero(vertices[:, 1] == vertices[0, 1]))
    surface = vertices.reshape(-1, width, 3)
    x, y = surface[0, :, 0], surface[:, 0, 1]
    dx, dy = float(np.median(np.diff(x))), float(np.median(np.diff(y)))
    if (
        not np.allclose(surface[:, :, 0], x[None])
        or not np.allclose(surface[:, :, 1], y[:, None])
        or not np.isclose(dx, 5.0)
        or not np.isclose(dy, -5.0)
    ):
        raise ValueError("Expected the regular 5 m LROC raster gauge")
    used = np.zeros(len(vertices), bool)
    used[np.unique(faces)] = True
    elevation = np.where(used.reshape(surface.shape[:2]), surface[:, :, 2], np.nan)
    return elevation, np.array([dx, 0, x[0] - dx / 2, 0, dy, y[0] - dy / 2])


def _sample(raster, east, north):
    array, affine = raster
    u = (east - affine[2]) / affine[0] - 0.5
    v = (north - affine[5]) / affine[4] - 0.5
    iu, iv = np.floor(u).astype(int), np.floor(v).astype(int)
    h, w = array.shape
    inside = (iu >= 0) & (iv >= 0) & (iu < w - 1) & (iv < h - 1)
    x, y = np.clip(iu, 0, w - 2), np.clip(iv, 0, h - 2)
    du, dv = u - iu, v - iv
    corners = (array[y, x], array[y, x + 1], array[y + 1, x], array[y + 1, x + 1])
    supported = inside & np.isfinite(corners).all(axis=0)
    a, b, c, d = corners
    bilinear = (a * (1 - du) + b * du) * (1 - dv) + (c * (1 - du) + d * du) * dv
    return np.where(supported, bilinear, 0).astype("f4"), supported


SOURCE_PINS = {
    'NAC_DTM_CHANGE4.TIF': '268e5759ee244b2d51327c4f61e7a051bcb2c42fa199165927e8c8597c3a5f38',
    'NAC_DTM_CHANGE4_M1303640934_140CM.TIF': '07ec46bcd2e627d0eec201a7ccec4fe6a8dbd5126c319280621820fd6ffe34b3',
}
PDS_SOURCE = 'https://pds.lroc.im-ldi.com/data/LRO-L-LROC-5-RDR-V1.0/LROLRC_2001/'
PDS_MEMBERS = {
    'NAC_DTM_CHANGE4.TIF': 'DATA/SDP/NAC_DTM/CHANGE4/NAC_DTM_CHANGE4.TIF',
    'NAC_DTM_CHANGE4_M1303640934_140CM.TIF': 'EXTRAS/BROWSE/NAC_DTM/CHANGE4/NAC_DTM_CHANGE4_M1303640934_140CM.TIF',
}
NPZ_PINS = {
    'february.npz': 'a8ece9386ac2dd5c77bd2bbe993ba59afcb50500e14fbc66e7a5c9974205fa8a',
    'orbital.npz': 'c197cb2edd6db4e2c5d369127d4c33d827aeed401805a54dbf95dcd036a574de',
}
TRANSPORT_PINS = {
    'SciTech-Paper3-v18-orbital-intensity.private.zip': '83926ca76ac8e663e68150b3943a822e7d42de6e0ad2ab33be66d7eabddaa83c',
    'SciTech-Paper3-v18-february-dem.01.zip': '061bf673ee4122a7f752636d3e2729e3203eeed63feb2d348ae4f7c6cd6c929a',
    'SciTech-Paper3-v18-february-dem.02.zip': 'bc4edaaa8e3d13e8d39723ed904a15a776f5ac81648d9f80c7f28cea01aab429',
}


def sha(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def check_group(root, pins):
    actual = {name: sha(root / name) for name in pins}
    if actual != pins:
        wrong = {name: actual[name] for name in pins if actual[name] != pins[name]}
        raise SystemExit(f'Frozen digest differs: {wrong}')
    return actual


def fetch_missing(root):
    root.mkdir(parents=True, exist_ok=True)
    for name, part in PDS_MEMBERS.items():
        product = root / name
        if product.exists():
            continue
        partial = product.with_suffix('.tif.partial')
        with urlopen(PDS_SOURCE + part, timeout=60) as response, partial.open('xb') as out:
            copyfileobj(response, out)
        if sha(partial) != SOURCE_PINS[name]:
            raise SystemExit(f'PDS download digest differs: {name}. See {partial.name}.')
        partial.rename(product)


def build_mesh(source, output, spec):
    west, north = spec['legacy_grid_west_m'], spec['legacy_grid_north_m']
    length = spec['legacy_grid_width']
    spacing = spec['legacy_grid_spacing_m']
    x = west + np.arange(length) * spacing
    y = north - np.arange(length) * spacing
    xy = np.meshgrid(x, y)
    with rasterio.open(source) as nac:
        z = np.full((length, length), np.nan)
        reproject(source=rasterio.band(nac, 1), destination=z, src_transform=nac.transform, src_crs=nac.crs,
                  src_nodata=nac.nodata, dst_transform=from_origin(west - 2.5, north + 2.5, 5, 5),
                  dst_crs=rasterio.crs.CRS.from_wkt(spec['pancam_destination_crs_wkt']),
                  dst_nodata=np.nan, resampling=Resampling.bilinear)
    valid = np.isfinite(z) & (z > -20000)
    z = np.where(valid, z, 0)
    z += spec['legacy_elevation_offset_m']
    vertices = np.column_stack([v.ravel() for v in (*xy, z)]).astype('f4')
    ids = np.arange(length * length, dtype='i4').reshape((length, length))
    a, b, c, d = ids[:-1, :-1], ids[:-1, 1:], ids[1:, :-1], ids[1:, 1:]
    faces = np.vstack((np.stack((a, c, b), axis=-1).reshape(-1, 3), np.stack((b, c, d), axis=-1).reshape(-1, 3)))
    faces = faces[np.all(valid.ravel()[faces], axis=1)]
    with output.open('xb') as stream:
        np.savez(stream, vertices=vertices, faces=faces)


def build_orbital(source, february, output, spec):
    bounds = spec['orbital_grid_bounds_en_m']
    east, north = _centers(bounds, 1.0)
    image = _sample_lroc(source, east, north, dem=False)
    heights, valid = _sample(_dtm(february), east, north)
    with output.open('xb') as stream:
        np.savez_compressed(stream, image=image, orbital_elevation_m=np.where(valid, heights, np.nan).astype('f4'),
                            transform=[1.0, 0, bounds[0], 0, -1.0, bounds[3]], frame_id=FRAME, map_id=MAP_ID)


def make_transport(output):
    def single_file(name, member, payload, attributes):
        info = ZipInfo(member, (2026, 12, 8, 21, 22, 0))
        info.create_system = 0
        info.external_attr = attributes
        with ZipFile(output / name, 'x') as archive:
            archive.writestr(info, payload)

    names = list(TRANSPORT_PINS)
    single_file(names[0], 'orbital.npz', (output/'orbital.npz').read_bytes(), 0x1800000)
    dem = (output/'february.npz').read_bytes()
    half = len(dem) // 2
    for name, payload in zip(names[1:], (dem[:half], dem[half:]), strict=True):
        single_file(name, Path(name).with_suffix('.bin').name, payload, 0x81b60000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sources', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--fetch-missing', action='store_true')
    args = parser.parse_args()
    if args.fetch_missing:
        fetch_missing(args.sources)
    source_pins = check_group(args.sources, SOURCE_PINS)
    output = args.output
    output.mkdir()
    spec = json.loads(Path(__file__).with_name('orbital-rebuild-grid.json').read_bytes())
    dtm, orthophoto = (args.sources/name for name in SOURCE_PINS)
    february = output/'february.npz'
    build_mesh(dtm, february, spec)
    build_orbital(orthophoto, february, output/'orbital.npz', spec)
    product_pins = check_group(output, NPZ_PINS)
    make_transport(output)
    transport_pins = check_group(output, TRANSPORT_PINS)
    print(json.dumps({'raw_products':source_pins,'recreated_npz':product_pins,'recreated_transfer_archives':transport_pins},indent=2))


if __name__ == '__main__':
    main()
