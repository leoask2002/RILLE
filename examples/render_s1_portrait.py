"""Photograph the public S1 showcase from a low, front-quarter camera."""

import argparse
from pathlib import Path

import numpy as np
import warp as wp
from PIL import Image
from render_s1_flyby import direction, load_scene


@wp.func
def soil_grain(p: wp.vec3):
    # Display-scale micro-normal only. The ray hits the released elevation mesh.
    xy = wp.vec2(p[0], p[1])
    seed = wp.rand_init(47)
    return (
        0.0010 * wp.noise(seed, xy * 49.0)
        + 0.00031 * wp.noise(seed, xy * 170.0)
        + 0.00012 * wp.noise(seed, xy * 450.0)
    )


@wp.kernel
def expose(
    mesh: wp.uint64,
    colors: wp.array(dtype=wp.vec3),
    terrain_faces: int,
    eye: wp.vec3,
    aim: wp.vec3,
    right: wp.vec3,
    up: wp.vec3,
    sun: wp.vec3,
    width: int,
    height: int,
    rays: int,
    pixels: wp.array(dtype=wp.vec3),
):
    index = wp.tid()
    rng = wp.rand_init(7621, index)
    total = wp.vec3(0.0)
    for sample in range(rays):
        u = (float(index % width) + wp.randf(rng) - float(width) * 0.5) / float(width)
        v = (float(height) * 0.5 - float(index // width) - wp.randf(rng)) / float(width)
        ray = wp.normalize(aim + 0.88 * (u * right + v * up))
        hit = wp.mesh_query_ray(mesh, eye, ray, 40.0)
        if hit.result:
            pos = eye + ray * hit.t
            n = hit.normal
            if wp.dot(n, ray) > 0.0:
                n = -n
            origin = pos + n * 0.0004
            albedo = colors[hit.face]
            if hit.face < terrain_faces:
                step = 0.001
                dx = soil_grain(pos + wp.vec3(step, 0.0, 0.0)) - soil_grain(
                    pos - wp.vec3(step, 0.0, 0.0)
                )
                dy = soil_grain(pos + wp.vec3(0.0, step, 0.0)) - soil_grain(
                    pos - wp.vec3(0.0, step, 0.0)
                )
                n = wp.normalize(n - wp.vec3(dx, dy, 0.0) / (2.0 * step))
                tone = wp.noise(wp.rand_init(241), wp.vec2(pos[0], pos[1]) * 3.8)
                albedo *= 1.0 + 0.32 * tone
            # A disk subtending 0.53 degrees. Traced occlusion and one diffuse
            # reflection keep the black sky from supplying artificial fill.
            a = wp.randf(rng) * 6.2831853
            r = wp.sqrt(wp.randf(rng)) * 0.004625
            t = wp.normalize(wp.cross(sun, wp.vec3(0.0, 0.0, 1.0)))
            light = wp.normalize(
                sun + r * (wp.cos(a) * t + wp.sin(a) * wp.cross(sun, t))
            )
            radiance = wp.vec3(0.0)
            if not wp.mesh_query_ray(mesh, origin, light, 40.0).result:
                radiance = albedo * wp.max(0.0, wp.dot(n, light))
                if hit.face >= terrain_faces:
                    half_vec = wp.normalize(light - ray)
                    spec = wp.pow(wp.max(0.0, wp.dot(n, half_vec)), 48.0)
                    radiance += wp.vec3(0.24 * spec)
            local = wp.sample_unit_hemisphere_surface(rng)
            bounce = wp.quat_rotate(
                wp.quat_between_vectors(wp.vec3(0.0, 0.0, 1.0), n), local
            )
            other = wp.mesh_query_ray(mesh, origin, bounce, 40.0)
            if other.result:
                m = other.normal
                if wp.dot(m, bounce) > 0.0:
                    m = -m
                ndotl = wp.max(0.0, wp.dot(m, light))
                if ndotl > 0.0:
                    second = origin + bounce * other.t + m * 0.0004
                    if not wp.mesh_query_ray(mesh, second, light, 40.0).result:
                        radiance += wp.cw_mul(albedo, colors[other.face]) * (
                            2.0 * local[2] * ndotl
                        )
            total += radiance
    pixels[index] = total / float(rays)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("s1_zip", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=1920)
    parser.add_argument("--samples", type=int, default=256)
    parser.add_argument("--device", choices=("cpu", "cuda:0"), default="cpu")
    args = parser.parse_args()
    if args.width < 32 or args.samples < 1:
        parser.error("width must be at least 32 and samples must be positive")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    wp.config.kernel_cache_dir = str(args.output.parent / "warp-cache")
    vertices, faces, colors, ground_faces, ground = load_scene(args.s1_zip)
    width, height = args.width, round(args.width * 0.43)
    eye = np.array((-0.15, -7.55, ground + 1.33))
    target = np.array((-0.20, -3.03, ground + 0.36))
    forward = direction(target - eye)
    right = direction(np.cross(forward, (0, 0, 1)))
    up = np.cross(right, forward)
    sun = direction(np.array((-0.96, -0.18, 0.22)))
    with wp.ScopedDevice(args.device):
        scene = wp.Mesh(
            points=wp.array(vertices, dtype=wp.vec3),
            indices=wp.array(faces.ravel(), dtype=wp.int32),
        )
        pixels = wp.empty(width * height, dtype=wp.vec3)
        wp.launch(
            expose,
            dim=width * height,
            inputs=[
                scene.id,
                wp.array(colors, dtype=wp.vec3),
                ground_faces,
                wp.vec3(*eye),
                wp.vec3(*forward),
                wp.vec3(*right),
                wp.vec3(*up),
                wp.vec3(*sun),
                width,
                height,
                args.samples,
                pixels,
            ],
        )
        linear = np.maximum(0.0, pixels.numpy().reshape(height, width, 3)) * 1.45
    srgb = np.where(
        linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055
    )
    Image.fromarray(np.uint8(np.rint(np.clip(srgb, 0.0, 1.0) * 255))).save(
        args.output, quality=93, subsampling=0, optimize=True
    )


if __name__ == "__main__":
    main()
