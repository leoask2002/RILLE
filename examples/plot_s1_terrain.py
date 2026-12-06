"""Plot the public S1 elevation grid and its supported orthomosaic texture."""

import argparse
import hashlib
import io
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image

SHA256 = "bb6349250054c7dbb6c057121afd92f610ed14e9b5e567bd3ed28ebc13da0e47"


def read_s1_archive(path: Path) -> bytes:
    archive_bytes = path.read_bytes()
    if hashlib.sha256(archive_bytes).hexdigest() != SHA256:
        raise ValueError("S1 archive SHA-256 differs from v0.1.0rc1")
    return archive_bytes


def main() -> None:
    import matplotlib.pyplot as plt

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "archive", type=Path, help="Versioned S1 ZIP from the v0.1.0rc1 release"
    )
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with ZipFile(io.BytesIO(read_s1_archive(args.archive))) as archive:
        with np.load(io.BytesIO(archive.read("s1/surface.npz"))) as data:
            east, north = data["easting_m"], data["northing_m"]
            height = data["height_m"].copy()
            support = data["appearance_support"]
            vertices = data["vertices_m"].reshape(*height.shape, 3)
            uv = data["uv"].reshape(*height.shape, 2)
        with Image.open(io.BytesIO(archive.read("s1/terrain.png"))) as image:
            texture = np.array(image)

    if not np.allclose(vertices[:, :, 2], height, atol=1e-6):
        raise ValueError("Unexpected S1 vertex ordering")
    col = np.rint(uv[:, :, 0] * (texture.shape[1] - 1)).astype(int)
    row = np.rint((1 - uv[:, :, 1]) * (texture.shape[0] - 1)).astype(int)
    appearance = np.full(height.shape, np.nan)
    appearance[support] = texture[row[support], col[support]]
    if not np.allclose(vertices[:, 0, 1], north, atol=1e-6):
        raise ValueError("Unexpected S1 northing order")
    extent = east[0], east[-1], north[-1], north[0]

    fig, (relief, optical) = plt.subplots(1, 2, figsize=(10, 4.8), layout="constrained")
    elevation = relief.imshow(
        height, extent=extent, origin="upper", cmap="cividis", interpolation="nearest"
    )
    relief.contour(
        east,
        north,
        height,
        levels=np.arange(-0.8, 0.31, 0.1),
        colors="white",
        linewidths=0.35,
        alpha=0.55,
    )
    fig.colorbar(elevation, ax=relief, label="Local elevation (m)", shrink=0.8)
    optical.set_facecolor("#dce4e8")
    optical.imshow(
        appearance, extent=extent, origin="upper", cmap="gray", vmin=0, vmax=255
    )
    relief.set_title("A   Released elevation grid", loc="left", fontweight="bold")
    optical.set_title("B   Released texture support", loc="left", fontweight="bold")
    for ax in (relief, optical):
        ax.set(xlabel="Local east (m)", ylabel="Local north (m)", aspect="equal")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=180, facecolor="white")


if __name__ == "__main__":
    main()
