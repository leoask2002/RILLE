"""Render each authored rover at the end of the CPU drive's settling phase."""

import argparse
from pathlib import Path

import mujoco as mj
from PIL import Image

from rille.portable_mujoco import (
    PINNED_VERSION,
    _parameters,
    _profile_options,
    _xml,
)
from rille.portable_scene import load_bundle


def render_profile(bundle_path: Path, rover_id: str) -> Image.Image:
    bundle = load_bundle(bundle_path)
    parameters = _parameters(bundle, rover_id)
    _, mounts = _profile_options(parameters)
    xml, elevations = _xml(bundle, parameters, mounts)
    model = mj.MjModel.from_xml_string(xml)
    model.hfield_data[:] = elevations
    model.vis.global_.offwidth = 640
    model.vis.global_.offheight = 400
    model.vis.headlight.ambient[:] = 0.25
    model.vis.headlight.diffuse[:] = 0.85
    model.geom("terrain").rgba[:] = (0.41, 0.39, 0.36, 1.0)
    model.geom("chassis").rgba[:] = (0.82, 0.83, 0.76, 1.0)
    for index in range(model.ngeom):
        if model.geom(index).name.startswith("wheel_"):
            model.geom(index).rgba[:] = (0.27, 0.31, 0.34, 1.0)

    data = mj.MjData(model)
    east, north = bundle.manifest["route"]["start_en_m"]
    data.qpos[:3] = (
        east,
        north,
        bundle.height(east, north) + parameters["wheel_radius_m"] + 0.09,
    )
    mj.mj_forward(model, data)
    for _ in range(int(1.5 / model.opt.timestep)):
        mj.mj_step(model, data)

    camera = mj.MjvCamera()
    camera.type = mj.mjtCamera.mjCAMERA_FREE
    camera.lookat[:] = data.qpos[:3]
    camera.distance = 1.60
    camera.azimuth = 140
    camera.elevation = -25
    with mj.Renderer(model, width=640, height=400) as renderer:
        renderer.update_scene(data, camera=camera)
        return Image.fromarray(renderer.render())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gallery", type=Path, help="Directory with scene and guest-scene bundles")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if mj.__version__ != PINNED_VERSION:
        parser.error(f"Use the MuJoCo {PINNED_VERSION} CPU drive lock")

    profiles = (
        ("scene", "compact-four"),
        ("scene", "survey-six"),
        ("guest-scene", "byor-survey-proxy"),
    )
    strip = Image.new("RGB", (3 * 640 + 2 * 6, 400), "#0e151c")
    for column, (bundle, rover) in enumerate(profiles):
        strip.paste(render_profile(args.gallery / bundle, rover), (646 * column, 0))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    strip.save(args.output, optimize=True)


if __name__ == "__main__":
    main()
