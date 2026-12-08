"""Render scenes from Main_Project.blend.

  python render.py <quality> <scene|all> [--frames 1,75,150] [--step 2] [--start N --end M]

quality: draft | preview | final   (see scene_setup.QUALITY)
Frames go to Preview_Renders/<scene>/ or Final_Renders/<scene>/ as PNG.
Already-rendered frames are skipped, so an interrupted render can resume.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import scene_setup as SS  # noqa: E402
from common import BLEND, FINAL_DIR, PREVIEW_DIR  # noqa: E402

SCENES = ["S1_Earth", "S2_Stream", "S3_Entry", "S4_Phaethon", "S5_NightSky"]
VOLUMETRIC = {"S1_Earth", "S2_Stream", "S3_Entry"}


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("quality", choices=list(SS.QUALITY))
    ap.add_argument("scene")
    ap.add_argument("--frames", default=None)
    ap.add_argument("--step", type=int, default=1)
    ap.add_argument("--start", type=int, default=None)
    ap.add_argument("--end", type=int, default=None)
    ap.add_argument("--samples", type=int, default=None)
    ap.add_argument("--percent", type=int, default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)

    bpy.ops.wm.open_mainfile(filepath=BLEND)
    names = SCENES if a.scene == "all" else a.scene.split(",")
    base = a.out or (FINAL_DIR if a.quality == "final" else PREVIEW_DIR)
    for name in names:
        sc = bpy.data.scenes[name]
        # animation is only evaluated for the window's active scene
        if bpy.context.window is not None:
            bpy.context.window.scene = sc
        SS.configure_render(sc, a.quality, volumes=name in VOLUMETRIC)
        if a.samples:
            sc.cycles.samples = a.samples
        if a.percent:
            sc.render.resolution_percentage = a.percent
        if a.frames:
            frames = [int(f) for f in a.frames.split(",")]
        else:
            s = a.start or sc.frame_start
            e = a.end or sc.frame_end
            frames = list(range(s, e + 1, a.step))
        outdir = os.path.join(base, name)
        os.makedirs(outdir, exist_ok=True)
        for f in frames:
            path = os.path.join(outdir, f"{name}_{f:04d}.png")
            if os.path.exists(path):
                continue
            t = time.time()
            sc.frame_set(f)
            sc.render.filepath = path
            bpy.ops.render.render(write_still=True, scene=name)
            print(f"[render] {name} frame {f} {time.time() - t:.1f}s", flush=True)


if __name__ == "__main__":
    main()
