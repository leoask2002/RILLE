"""Render an inspection flyby of the RILLE rover exteriors on public S1 terrain."""

import argparse
import io
import math
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import warp as wp
from PIL import Image, ImageFilter
from plot_s1_terrain import read_s1_archive

MODEL = Path(__file__).resolve().parents[1] / "media/showcase/rover-exterior.npz"


@wp.kernel
def inspect(
    mesh: wp.uint64,
    eye: wp.vec3,
    forward: wp.vec3,
    right: wp.vec3,
    up: wp.vec3,
    sun: wp.vec3,
    colors: wp.array(dtype=wp.vec3),
    ground_faces: int,
    width: int,
    height: int,
    pixels: wp.array(dtype=wp.vec3),
):
    index = wp.tid()
    u = (float(index % width) + 0.5 - 0.5 * float(width)) / float(width)
    v = (0.5 * float(height) - float(index // width) - 0.5) / float(width)
    ray = wp.normalize(forward + 0.92 * (right * u + up * v))
    hit = wp.mesh_query_ray(mesh, eye, ray, 35.0)
    if not hit.result:
        pixels[index] = wp.vec3(0.0)
        return
    normal = hit.normal
    if wp.dot(normal, ray) > 0.0:
        normal = -normal
    point = eye + hit.t * ray
    blocker = wp.mesh_query_ray(mesh, point + normal * 0.001, sun, 35.0)
    lighting = 0.09 + 0.12 * wp.max(normal[2], 0.0)
    highlight = 0.0
    if not blocker.result:
        lighting += 0.76 * wp.max(0.0, wp.dot(normal, sun))
        if hit.face >= ground_faces:
            half_vector = wp.normalize(sun - ray)
            highlight = 0.11 * wp.pow(wp.max(wp.dot(normal, half_vector), 0.0), 28.0)
    reflectance = colors[hit.face]
    if hit.face < ground_faces:
        seed = wp.rand_init(137)
        xy = wp.vec2(point[0], point[1])
        grain = wp.noise(seed, xy * 58.0)
        mottling = wp.noise(seed, xy * 6.5)
        reflectance *= 1.0 + 0.35 * grain + 0.18 * mottling
    pixels[index] = reflectance * lighting + wp.vec3(highlight)


def load_scene(archive_path: Path):
    bundle = read_s1_archive(archive_path)
    with (
        ZipFile(io.BytesIO(bundle)) as archive,
        np.load(io.BytesIO(archive.read("s1/surface.npz"))) as data,
    ):
        points = data["vertices_m"]
        faces = data["triangles"]
        height = data["height_m"]
        east, north = data["easting_m"], data["northing_m"][::-1]
        uv = data["uv"]
        textured = data["photographic_faces"]
        texture_support = data["texture_support"]
        with Image.open(io.BytesIO(archive.read("s1/terrain.png"))) as image:
            texture = np.array(image)

    colors = np.full((len(faces), 3), (0.27, 0.255, 0.24), dtype=np.float32)
    st = np.clip(uv[faces[textured]].mean(axis=1), 0.0, 1.0)
    col = np.rint(st[:, 0] * (texture.shape[1] - 1)).astype(int)
    row = np.rint((1.0 - st[:, 1]) * (texture.shape[0] - 1)).astype(int)
    # Feather the appearance support to avoid a hard texture seam in the preview.
    feather = Image.fromarray(texture_support.astype(np.uint8) * 255).filter(
        ImageFilter.GaussianBlur(radius=20)
    )
    reference = float(np.median(texture[texture_support]))
    relative_tone = (texture[row, col].astype(float) - reference) / 255.0
    strength = np.array(feather)[row, col] / 255.0
    colors[textured] *= (1.0 + 0.65 * relative_tone * strength)[:, None]

    def ground(x, y):
        return float(
            np.interp(y, north, [np.interp(x, east, row) for row in height[::-1]])
        )

    parts = [(points, faces, colors)]
    with np.load(MODEL) as rover:
        for x, y, yaw in ((-0.95, -3.35, -0.31), (1.15, -2.05, 0.04)):
            sine, cosine = math.sin(yaw), math.cos(yaw)
            rotation = np.array(((cosine, -sine, 0), (sine, cosine, 0), (0, 0, 1)))
            hubs = (
                np.array(
                    [
                        (-0.295, -0.272, 0),
                        (-0.295, 0.272, 0),
                        (0.295, -0.272, 0),
                        (0.295, 0.272, 0),
                    ]
                )
                @ rotation.T
            )
            hubs += [x, y, 0]
            hubs[:, 2] = [ground(a, b) + 0.164 for a, b, _ in hubs]
            base = np.array([x, y, np.mean(hubs[:, 2]) + 0.051])
            parts.append(
                (
                    rover["body_points"] @ rotation.T + base,
                    rover["body_faces"],
                    rover["body_colors"],
                )
            )
            for hub in hubs:
                parts.append(
                    (
                        rover["wheel_points"] @ rotation.T + hub,
                        rover["wheel_faces"],
                        rover["wheel_colors"],
                    )
                )

    vertices, triangles, albedo = [], [], []
    offset = 0
    for xyz, indices, materials in parts:
        vertices.append(xyz)
        triangles.append(indices + offset)
        albedo.append(materials)
        offset += len(xyz)
    return (
        np.vstack(vertices),
        np.vstack(triangles),
        np.vstack(albedo),
        len(faces),
        ground(0, -2.7),
    )


def direction(vector):
    return vector / np.linalg.norm(vector)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("s1_zip", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--frames", type=int, default=120)
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--device", choices=("cpu", "cuda:0"), default="cpu")
    args = parser.parse_args()
    if args.frames < 1 or args.width < 16 or args.width % 32:
        parser.error("frames must be positive and width must be a multiple of 32")
    width, height = args.width, args.width * 9 // 16
    args.output.mkdir(parents=True, exist_ok=True)
    wp.config.kernel_cache_dir = str(args.output / "warp-cache")
    vertices, faces, colors, ground_faces, ground = load_scene(args.s1_zip)
    device = args.device
    mesh = wp.Mesh(
        points=wp.array(vertices.astype(np.float32), dtype=wp.vec3, device=device),
        indices=wp.array(faces.ravel(), dtype=wp.int32, device=device),
    )
    albedo = wp.array(colors, dtype=wp.vec3, device=device)
    pixels = wp.empty(width * height, dtype=wp.vec3, device=device)
    sun = wp.vec3(*direction(np.array((-0.68, -0.61, 0.41))))
    aim = np.array((0.04, -2.73, ground + 0.30))
    for index in range(args.frames):
        fraction = index / max(1, args.frames - 1)
        angle = math.radians(241 + 40 * fraction)
        radius = 4.65 + 0.45 * fraction
        eye = aim + [
            radius * math.cos(angle),
            radius * math.sin(angle),
            1.40 + 0.70 * fraction,
        ]
        forward = direction(aim - eye)
        right = direction(np.cross(forward, (0, 0, 1)))
        up = np.cross(right, forward)
        wp.launch(
            inspect,
            dim=width * height,
            device=device,
            inputs=[
                mesh.id,
                wp.vec3(*eye),
                wp.vec3(*forward),
                wp.vec3(*right),
                wp.vec3(*up),
                sun,
                albedo,
                ground_faces,
                width,
                height,
                pixels,
            ],
        )
        linear = np.clip(pixels.numpy().reshape(height, width, 3), 0.0, 1.0)
        srgb = np.where(
            linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055
        )
        Image.fromarray(np.rint(srgb * 255).astype(np.uint8)).save(
            args.output / f"frame-{index:04d}.png", compress_level=1
        )


if __name__ == "__main__":
    main()
