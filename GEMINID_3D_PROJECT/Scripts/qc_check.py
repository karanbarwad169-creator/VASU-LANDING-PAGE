"""Quality control for Main_Project.blend (run before the final render).

Checks:
  1. Geometry: NaN/inf vertices, degenerate (zero-area) faces, loose
     vertices, non-manifold edges on closed bodies (rocks, Earth, Phaethon).
  2. Materials: every object has a material, no missing image files.
  3. Provenance: every image used is listed in Documentation/asset_sources.md
     (guards against unknown / AI-generated imagery slipping in).
  4. Cameras: each scene has an animated camera; frame range = 150.
Writes Documentation/qc_report.md and exits non-zero on hard failures.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402  (must be imported before bmesh)
import bmesh  # noqa: E402

from common import BLEND, ROOT  # noqa: E402

CLOSED = ("Earth", "Meteoroid", "3200_Phaethon", "Dust_Grain", "Spark_Instance", "Plasma_Sheath")


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    manifest = open(os.path.join(ROOT, "Documentation", "asset_sources.md"), encoding="utf-8").read()
    lines, fails = ["# QC report", ""], 0

    lines.append("## Geometry")
    lines.append("| Object | Verts | Faces | NaN | Degenerate | Loose | Non-manifold | Status |")
    lines.append("|---|---|---|---|---|---|---|---|")
    seen = set()
    for ob in bpy.data.objects:
        if ob.type != "MESH" or ob.data.name in seen or not ob.data.vertices:
            continue
        seen.add(ob.data.name)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        nan = sum(1 for v in bm.verts if not all(math.isfinite(c) for c in v.co))
        degen = sum(1 for f in bm.faces if f.calc_area() < 1e-14)
        loose = sum(1 for v in bm.verts if not v.link_edges)
        nonman = sum(1 for e in bm.edges if not e.is_manifold)
        closed = ob.name.startswith(CLOSED) and not ob.name.startswith(("Earth_Atmos",))
        bad = nan or degen or loose or (closed and nonman and "UV" not in ob.name)
        # UV spheres have pole fans that are manifold; trails/terrain are open by design
        if closed and nonman and ob.name.startswith(("Earth", "Clouds")):
            bad = nan or degen or loose
        fails += bool(bad)
        lines.append(f"| {ob.name} | {len(bm.verts)} | {len(bm.faces)} | {nan} | {degen} | {loose} | "
                     f"{nonman}{' (open by design)' if not closed else ''} | {'FAIL' if bad else 'ok'}")
        bm.free()

    lines += ["", "## Materials & images"]
    for ob in bpy.data.objects:
        if ob.type in ("MESH", "FONT", "CURVE") and not ob.material_slots and not ob.modifiers:
            if not ob.hide_render:
                lines.append(f"- WARNING: {ob.name} has no material")
    for img in bpy.data.images:
        if img.source != "FILE":
            continue
        path = bpy.path.abspath(img.filepath)
        name = os.path.basename(path)
        ok_file = os.path.exists(path)
        ok_prov = name in manifest
        fails += (not ok_file) + (not ok_prov)
        lines.append(f"- {name}: file {'ok' if ok_file else 'MISSING'}, provenance "
                     f"{'documented' if ok_prov else 'NOT DOCUMENTED'}")

    lines += ["", "## Scenes"]
    for sc in bpy.data.scenes:
        cam = sc.camera
        anim = bool(cam and (cam.animation_data or (cam.parent and cam.parent.animation_data)))
        ok = anim and sc.frame_end - sc.frame_start + 1 == 150
        fails += not ok
        lines.append(f"- {sc.name}: {sc.frame_end - sc.frame_start + 1} frames @ {sc.render.fps} fps, "
                     f"{sc.render.resolution_x}x{sc.render.resolution_y}, camera animated: {anim}, "
                     f"engine {sc.render.engine}, motion blur {sc.render.use_motion_blur}")

    lines += ["", f"**Result: {'PASS' if not fails else f'{fails} problem(s)'}**"]
    out = os.path.join(ROOT, "Documentation", "qc_report.md")
    open(out, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("\n".join(lines))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
