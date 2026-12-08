"""Procedural polygon geometry for the reel (Blender Python, no AI meshes).

Every object here is real, editable mesh geometry: you can open the .blend,
select it, orbit around it, add modifiers, re-sculpt it.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

from common import EARTH_R


def _mesh_obj(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    return ob


def smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True


# ------------------------------------------------------------------ Earth
def uv_sphere(name, radius, segments=256, rings=128):
    bm = bmesh.new()
    bm.loops.layers.uv.new("UVMap")  # calc_uvs only fills an existing layer
    bmesh.ops.create_uvsphere(bm, u_segments=segments, v_segments=rings,
                              radius=radius, calc_uvs=True)
    ob = _mesh_obj(name, bm)
    smooth(ob)
    return ob


def earth(mats, with_atmosphere=True, segments=256):
    """Earth (radius 6.371 = 6371 km), cloud shell at +12 km (x3 exaggerated
    for parallax visibility), scattering atmosphere shell to ~100 km."""
    surf = uv_sphere("Earth", EARTH_R, segments, segments // 2)
    surf.data.materials.append(mats["earth"])
    clouds = uv_sphere("Earth_Clouds", EARTH_R * 1.0045, segments, segments // 2)
    clouds.data.materials.append(mats["clouds"])
    clouds.parent = surf
    objs = [surf, clouds]
    if with_atmosphere:
        atm = uv_sphere("Earth_Atmosphere", 1.03, 128, 64)  # object space: 1.0 = surface
        atm.scale = (EARTH_R,) * 3
        atm.data.materials.append(mats["atmosphere"])
        atm.visible_shadow = False
        objs.append(atm)
    return objs


# --------------------------------------------------------------- Rocks
def rock_mesh(name, seed=0, subdiv=5, radius=1.0, elong=(1.0, 0.8, 0.65),
              roughness=0.35, craters=6, crater_depth=0.12, ridge=0.0):
    """Irregular rocky body: icosphere -> anisotropic scale -> fractal noise
    displacement -> bowl-shaped impact craters with raised rims."""
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    off = Vector((rnd.uniform(-100, 100), rnd.uniform(-100, 100), rnd.uniform(-100, 100)))
    crater_list = []
    for _ in range(craters):
        d = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        size = rnd.uniform(0.12, 0.45) * (0.5 if rnd.random() < 0.6 else 1.0)
        crater_list.append((d, size, crater_depth * rnd.uniform(0.6, 1.3)))
    for v in bm.verts:
        n = v.co.normalized()
        p = n * 1.3 + off
        h = 0.0
        # large-scale lumpy shape + fine fractal detail (two noise bands)
        h += 0.22 * noise.fractal(p * 0.9, 0.6, 2.0, 3, noise_basis="PERLIN_ORIGINAL")
        h += roughness * 0.12 * noise.fractal(p * 4.0, 0.55, 2.1, 6, noise_basis="PERLIN_ORIGINAL")
        h += roughness * 0.05 * noise.ridged_multi_fractal(p * 9.0, 0.8, 2.0, 4, 1.0, 2.0)
        for d, size, depth in crater_list:
            ang = math.acos(max(-1.0, min(1.0, n.dot(d))))
            x = ang / size
            if x < 1.6:
                if x < 1.0:
                    h -= depth * (1 - x * x)  # bowl
                h += depth * 0.35 * math.exp(-((x - 1.0) ** 2) / 0.03)  # rim
        if ridge:
            h += ridge * math.exp(-(n.z ** 2) / 0.02)  # equatorial ridge (top shape)
        co = Vector((n.x * elong[0], n.y * elong[1], n.z * elong[2])) * (1.0 + h)
        v.co = co * radius
    ob = _mesh_obj(name, bm)
    smooth(ob)
    return ob


def phaethon(mat, subdiv=7):
    """3200 Phaethon. Radar (Arecibo 2017; Taylor et al. 2019) shows a roughly
    spheroidal body ~6 km across with an equatorial bulge ('top' shape) and a
    possible concavity; no spacecraft has imaged it, so surface detail here is
    a representative procedural rendering, not a measured shape model."""
    ob = rock_mesh("3200_Phaethon", seed=3200, subdiv=subdiv, radius=1.0,
                   elong=(1.0, 0.97, 0.88), roughness=0.22, craters=28,
                   crater_depth=0.05, ridge=0.035)
    ob.data.materials.append(mat)
    return ob


# ---------------------------------------------------------------- Trails
def trail_mesh(name, length=10.0, radius=0.15, rings=48, seg=16, flare=2.5):
    """Tapered tube along local +Z (head at origin, tail at +length).
    UV.x runs 0 at the head to 1 at the tail; width grows toward the tail
    as the ionised column diffuses."""
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    rows = []
    for i in range(rings + 1):
        t = i / rings
        r = radius * (0.25 + 0.75 * math.sqrt(t)) * (1 + (flare - 1) * t)
        if i == 0:
            r = radius * 0.05
        row = []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            row.append(bm.verts.new((r * math.cos(a), r * math.sin(a), t * length)))
        rows.append(row)
    for i in range(rings):
        for j in range(seg):
            f = bm.faces.new((rows[i][j], rows[i][(j + 1) % seg],
                              rows[i + 1][(j + 1) % seg], rows[i + 1][j]))
            for k, (ii, jj) in enumerate(((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                f.loops[k][uvl].uv = (ii / rings, jj / seg)
    ob = _mesh_obj(name, bm)
    smooth(ob)
    return ob


def volume_cylinder(name, length, radius):
    """Bounding cylinder for volumetric smoke (local +Z = along trail)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=radius * 0.2,
                          radius2=radius, depth=length)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, length / 2))
    ob = _mesh_obj(name, bm)
    return ob


def ico(name, radius=1.0, subdiv=3):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    ob = _mesh_obj(name, bm)
    smooth(ob)
    return ob


# --------------------------------------------------------------- Terrain
def terrain(name="Terrain", size=400.0, res=220, seed=14, height=18.0):
    """Night landscape: fractal hills (real displaced grid)."""
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=res, y_segments=res, size=size / 2)
    off = Vector((seed * 13.1, seed * 7.7, 0))
    for v in bm.verts:
        p = Vector((v.co.x, v.co.y, 0)) / 90.0 + off
        h = noise.fractal(p, 0.5, 2.0, 7, noise_basis="PERLIN_ORIGINAL")
        # flatter foreground valley, hills rising toward the horizon
        ramp = max(0.0, (v.co.y + 40) / 180.0)
        v.co.z = height * (0.15 + ramp) * h + height * 0.6 * ramp * ramp
    ob = _mesh_obj(name, bm)
    smooth(ob)
    return ob


# ------------------------------------------------------------ 3D type
def text3d(name, body, size=1.0, extrude=0.06, bevel=0.012, align="CENTER",
           font_path=None):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 3
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.space_character = 1.08
    if font_path:
        cu.font = bpy.data.fonts.load(font_path, check_existing=True)
    ob = bpy.data.objects.new(name, cu)
    return ob
