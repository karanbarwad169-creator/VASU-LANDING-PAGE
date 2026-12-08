"""Builds GEMINID_3D_PROJECT/Blender_Project/Main_Project.blend.

One Blender scene per shot, all 150 frames (5 s @ 30 fps), 1080x1920:
  S1_Earth       - Earth from space, NASA SVS textures, scattering atmosphere
  S2_Stream      - Geminid meteoroids in space, igniting in Earth's atmosphere
  S3_Entry       - one meteoroid entering the atmosphere (plasma, smoke, sparks)
  S4_Phaethon    - asteroid 3200 Phaethon, 360-degree orbit + dust trail
  S5_NightSky    - Geminid shower over a landscape, real sky for 14 Dec 2026

Usage:  python build_project.py [draft|preview|final]
   or:  blender -b -P build_project.py -- preview
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import camera_animation as CA  # noqa: E402
import lighting as LT  # noqa: E402
import materials as M  # noqa: E402
import objects as O  # noqa: E402
import particles as P  # noqa: E402
import scene_setup as SS  # noqa: E402
from common import BLEND, EARTH_R, deg, ease, link  # noqa: E402

FRAMES = 150
FONT_BOLD = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FONT_LIGHT = "/usr/share/fonts/opentype/inter/Inter-Light.otf"
if not os.path.exists(FONT_BOLD):  # fall back to Blender's built-in font
    FONT_BOLD = FONT_LIGHT = None


def _font(p):
    return p if p and os.path.exists(p) else None


def new_scene(name):
    from common import new_scene as ns
    return ns(name, FRAMES)


def key_input(sock, values):
    """Keyframe a shader-node input: values = [(frame, value), ...]."""
    for f, v in values:
        sock.default_value = v
        sock.keyframe_insert("default_value", frame=f)


def sun_from(sc, toward_sun, energy, color=(1.0, 0.98, 0.95), name="Sun"):
    s = LT.sun(sc, name, energy, (0, 0, 0), color)
    s.rotation_euler = Vector(toward_sun).normalized().to_track_quat("Z", "Y").to_euler()
    return s


def camera_text(sc, cam, body, size, loc, mat, font=None, extrude=0.02, name=None):
    """3D typography attached to camera space (stays framed, still truly 3D
    and lit by the scene)."""
    t = O.text3d(name or f"Text_{body[:12]}", body, size=size, extrude=extrude,
                 bevel=extrude * 0.25, font_path=_font(font))
    t.data.materials.append(mat)
    t.parent = cam
    t.location = loc
    link(sc, t)
    return t


# =========================================================== S1 EARTH
def build_s1(quality):
    sc = new_scene("S1_Earth")
    SS.configure_render(sc, quality, volumes=True)
    SS.star_world(sc, 1.0)
    SS.compositor(sc, bloom=0.35, threshold=1.2)
    mats = dict(earth=M.earth_surface(), clouds=M.earth_clouds(), atmosphere=M.atmosphere(unit_km=1000))
    earth, clouds, atm = O.earth(mats)
    for o in (earth, clouds, atm):
        link(sc, o)
    # Time-lapse rotation (west->east), ending with India facing camera.
    earth.rotation_euler = (deg(-23.4) * 0, 0, deg(-146))
    earth.keyframe_insert("rotation_euler", frame=1)
    earth.rotation_euler = (0, 0, deg(-166))
    earth.keyframe_insert("rotation_euler", frame=FRAMES)
    clouds.rotation_euler = (0, 0, 0)
    clouds.keyframe_insert("rotation_euler", frame=1)
    clouds.rotation_euler = (0, 0, deg(-1.5))  # clouds drift slightly faster
    clouds.keyframe_insert("rotation_euler", frame=FRAMES)
    from common import set_linear
    set_linear(earth)
    set_linear(clouds)
    # Earth's axial tilt (23.4 deg) via parent empty
    tilt = CA.target_empty(sc, "Earth_Axis_Tilt")
    tilt.rotation_euler = (deg(23.4) * 0.6, deg(-10), 0)
    earth.parent = tilt
    atm.parent = tilt
    sun_from(sc, (-1.0, -0.55, 0.25), 5.0)
    target = CA.target_empty(sc, "Cam_Target", (0, 0, 0.6))
    target.keyframe_insert("location", frame=1)
    target.location = (0.8, 0, 1.6)
    target.keyframe_insert("location", frame=FRAMES)
    cam = CA.camera(sc, lens=35, clip=(0.1, 500))
    CA.track_to(cam, target)
    CA.orbit(cam, (0, 0, 0), 38, 7, -28, 12, 1, FRAMES, radius_end=19.5, height_end=4.5)
    return sc


# ========================================================== S2 STREAM
def build_s2(quality):
    """1 unit = 1 km. Camera rides with the meteoroid stream ~1200 km above
    the night side near the dawn terminator; meteoroids tumble past, lit by
    the Sun, while those ahead burn up as meteors in the atmosphere below."""
    sc = new_scene("S2_Stream")
    SS.configure_render(sc, quality, volumes=True)
    SS.star_world(sc, 1.0)
    SS.compositor(sc, bloom=0.6, threshold=0.9)
    R = EARTH_R * 1000
    mats = dict(earth=M.earth_surface(), clouds=M.earth_clouds(), atmosphere=M.atmosphere(unit_km=1))
    earth = O.uv_sphere("Earth_km", R, 512, 256)
    earth.data.materials.append(mats["earth"])
    clouds = O.uv_sphere("Clouds_km", R + 6, 512, 256)
    clouds.data.materials.append(mats["clouds"])
    atm = O.uv_sphere("Atmosphere_km", 1.03, 256, 128)
    atm.scale = (R,) * 3
    atm.data.materials.append(mats["atmosphere"])
    atm.visible_shadow = False
    earth_center = Vector((0, 4200, -6900))
    rig = CA.target_empty(sc, "Earth_km_Rig", earth_center)
    for o in (earth, clouds, atm):
        o.parent = rig
        link(sc, o)
    earth.rotation_euler = (deg(10), deg(-30), deg(-40))
    clouds.rotation_euler = earth.rotation_euler
    # approach: Earth drifts toward camera (time-compressed)
    rig.keyframe_insert("location", frame=1)
    rig.location = earth_center + Vector((0, -260, 160))
    rig.keyframe_insert("location", frame=FRAMES)
    from common import set_linear
    set_linear(rig)

    # Sun to the left: meteoroids side-lit, terminator crossing the Earth's disc
    sun = sun_from(sc, (-0.85, 0.45, 0.2), 6.0, (1.0, 0.96, 0.9))
    LT.earthshine(sc, 0.03, (0.3, 0.6, -0.8))

    # View basis (camera looks slightly left and down, at the Earth's limb)
    fwd = Vector((-0.18, 0.94, -0.30)).normalized()
    right = fwd.cross(Vector((0, 0, 1))).normalized()
    upv = right.cross(fwd).normalized()

    # Stream direction (toward Earth, from upper-left behind the camera)
    D = Vector((0.25, 0.8, -0.55)).normalized()

    # --- foreground meteoroids (real meshes, 0.5-4 m) -------------------
    rmat = M.rock("Meteoroid_S2", "dark_rock", tint=(0.62, 0.58, 0.55, 1), scale=2.5)
    rnd = random.Random(7)
    specs = [  # (distance along view km, right km, up km, radius km, seed)
        (0.030, 0.000, -0.002, 0.0024, 1),
        (0.055, -0.012, 0.008, 0.0015, 2),
        (0.090, 0.018, 0.014, 0.0030, 3),
        (0.120, -0.028, -0.016, 0.0020, 4),
        (0.019, 0.007, 0.010, 0.0006, 5),
        (0.038, -0.010, -0.012, 0.0008, 6),
        (0.170, 0.040, 0.025, 0.0045, 8),
        (0.075, 0.030, -0.020, 0.0012, 9),
    ]
    rocks = []
    for dist, rx, uz, rad, seed in specs:
        off = fwd * dist + right * rx + upv * uz
        r = O.rock_mesh(f"Meteoroid_{seed}", seed=seed, subdiv=5, radius=rad,
                        elong=(1.0, rnd.uniform(0.6, 0.9), rnd.uniform(0.5, 0.8)),
                        roughness=0.45, craters=rnd.randint(3, 8))
        r.data.materials.append(rmat)
        link(sc, r)
        r.location = off
        r.rotation_euler = [rnd.uniform(0, 6.28) for _ in range(3)]
        r.keyframe_insert("rotation_euler", frame=1)
        r.rotation_euler = [a + rnd.uniform(-1.2, 1.2) for a in r.rotation_euler]
        r.keyframe_insert("rotation_euler", frame=FRAMES)
        # slight relative drift within the stream
        r.keyframe_insert("location", frame=1)
        r.location = off + Vector([rnd.uniform(-0.002, 0.002) for _ in range(3)]) + D * 0.004
        r.keyframe_insert("location", frame=FRAMES)
        set_linear(r)
        rocks.append(r)
    lead = rocks[0]

    # --- meteors burning up in the atmosphere below (trails at 100 km) ----
    cam_pos = Vector((0, 0, 0))
    rnd = random.Random(12)
    meteors = 0
    # sample points on the visible night-side atmosphere shell
    for i in range(400):
        if meteors >= 28:
            break
        dirv = (fwd + right * rnd.uniform(-0.45, 0.45) + upv * rnd.uniform(-0.75, 0.25)).normalized()
        # ray-sphere hit with R+100 shell (initial Earth position)
        oc = cam_pos - earth_center
        b = oc.dot(dirv)
        c = oc.dot(oc) - (R + 100) ** 2
        disc = b * b - c
        if disc < 0:
            continue
        hit = cam_pos + dirv * (-b - math.sqrt(disc))
        up = (hit - earth_center).normalized()
        to_sun = LT.sun_dir(sun)
        if up.dot(to_sun) > -0.02:  # only on the night side
            continue
        meteors += 1
        L = rnd.uniform(40, 90)
        tr = O.trail_mesh(f"S2_Meteor_{meteors}", length=L, radius=rnd.uniform(1.2, 2.0), rings=24, seg=8)
        mat = M.trail(f"S2_Trail_{meteors}", strength=0.0,
                      color=(1.0, 0.8, 0.45), tail_color=(0.3, 1.0, 0.45))
        tr.data.materials.append(mat)
        hit = hit - earth_center  # local to the Earth rig (no rotation)
        tr.location = hit
        tr.rotation_euler = (-D).to_track_quat("Z", "Y").to_euler()  # tail points back up-stream
        tr.parent = rig
        link(sc, tr)
        f0 = rnd.randint(-5, FRAMES - 20)
        dur = rnd.randint(12, 22)
        st = mat.node_tree.nodes["TrailStrength"].inputs[1]
        peak = rnd.uniform(60, 140)
        key_input(st, [(f0 - 1, 0.0), (f0 + 2, peak), (f0 + dur, peak * 0.6), (f0 + dur + 10, 0.0)])
        tr.scale = (1, 1, 0.05)
        tr.keyframe_insert("scale", frame=f0)
        tr.scale = (1, 1, 1)
        tr.keyframe_insert("scale", frame=f0 + dur)
        tr.location = hit + D * L * 0.9
        tr.keyframe_insert("location", frame=f0 + dur)
        tr.location = hit
        tr.keyframe_insert("location", frame=f0)

    # --- camera: rides with the stream, tracking the lead meteoroid -------
    cam = CA.camera(sc, lens=30, clip=(0.0005, 30000), dof_target=lead, fstop=4.0, unit_m=1000)
    tgt = CA.target_empty(sc, "Cam_Look")
    tgt.location = lead.location + fwd * 0.02 - upv * 0.004
    tgt.keyframe_insert("location", frame=1)
    tgt.location = lead.location + fwd * 0.02 - upv * 0.012
    tgt.keyframe_insert("location", frame=FRAMES)
    CA.track_to(cam, tgt)
    p0 = -fwd * 0.004 + right * 0.010 + upv * 0.004
    p1 = fwd * 0.006 - right * 0.004 + upv * 0.006
    p2 = fwd * 0.012 - right * 0.012 + upv * 0.003
    CA.key_path(cam, [(1, tuple(p0)), (75, tuple(p1)), (FRAMES, tuple(p2))])
    CA.shake(cam, strength=0.00012, scale=20, rot=0.002)
    return sc


# =========================================================== S3 ENTRY
def build_s3(quality):
    """1 unit = 1 m. The meteoroid rig flies along its local -Y axis through
    the air (tilted 35 deg below horizontal). Everything shed by the rock
    (sparks) is simulated in the air's rest frame and left behind."""
    sc = new_scene("S3_Entry")
    SS.configure_render(sc, quality, volumes=True)
    SS.star_world(sc, 0.8)
    SS.compositor(sc, bloom=0.45, threshold=2.0, size=7)
    from common import set_linear

    entry = deg(35)
    travel = Vector((0, -math.cos(entry), -math.sin(entry)))
    U = 3.0  # metres per frame (cinematic slow motion)

    rig = CA.target_empty(sc, "Meteor_Rig")
    rig.rotation_euler = (entry, 0, 0)
    rig.location = (0, 0, 0)
    rig.keyframe_insert("location", frame=1)
    rig.location = travel * U * (FRAMES - 1)
    rig.keyframe_insert("location", frame=FRAMES)
    set_linear(rig)

    # Rock (0.6 m), tumbling slowly
    rmat = M.rock("Meteoroid_Hot", "dark_rock", tint=(0.6, 0.56, 0.52, 1), scale=3.0,
                  heat=True, travel=tuple(travel))
    rock = O.rock_mesh("Meteoroid_Hero", seed=33, subdiv=6, radius=0.6,
                       elong=(1.0, 0.8, 0.7), roughness=0.5, craters=7)
    rock.data.materials.append(rmat)
    rock.parent = rig
    link(sc, rock)
    rock.rotation_euler = (0.3, 0.5, 0.1)
    rock.keyframe_insert("rotation_euler", frame=1)
    rock.rotation_euler = (0.9, 1.6, 0.4)
    rock.keyframe_insert("rotation_euler", frame=FRAMES)
    set_linear(rock)
    heat = rmat.node_tree.nodes["HeatStrength"].inputs[1]
    key_input(heat, [(1, 0.0), (35, 0.0), (60, 4.0), (95, 10.0), (150, 14.0)])

    # Plasma sheath (shock layer) - emission volume around the leading face
    pmat = M.plasma("Plasma_Sheath", color=(1.0, 0.82, 0.55), strength=0.0, falloff=1.6)
    sheath = O.ico("Plasma_Sheath", 1.0, 4)
    sheath.data.materials.append(pmat)
    sheath.parent = rig
    sheath.location = (0, 0.9, 0)
    sheath.scale = (1.3, 2.6, 1.3)
    link(sc, sheath)
    ps = pmat.node_tree.nodes["PlasmaStrength"].inputs[1]
    key_input(ps, [(1, 0.0), (40, 0.0), (65, 0.4), (100, 1.0), (150, 1.4)])
    pn = pmat.node_tree.nodes["PlasmaNoise"].inputs["W"]
    key_input(pn, [(1, 0.0), (FRAMES, 12.0)])

    # Ionised trail (luminous column) and ablation smoke train
    tmat = M.trail("Entry_Trail", color=(1.0, 0.7, 0.35), strength=0.0, tail_color=(0.25, 1.0, 0.45))
    trail = O.trail_mesh("Entry_Trail", length=90, radius=0.9, rings=64, seg=24, flare=3.0)
    trail.data.materials.append(tmat)
    trail.parent = rig
    trail.rotation_euler = (deg(-90), 0, 0)  # local +Z -> rig +Y (behind the rock)
    link(sc, trail)
    tsk = tmat.node_tree.nodes["TrailStrength"].inputs[1]
    key_input(tsk, [(1, 0.0), (50, 0.0), (80, 2.5), (120, 5.0), (150, 6.0)])
    trail.scale = (1, 1, 0.02)
    trail.keyframe_insert("scale", frame=50)
    trail.scale = (1, 1, 1)
    trail.keyframe_insert("scale", frame=120)

    smat = M.smoke("Ablation_Smoke", density=0.0)
    smk = O.volume_cylinder("Smoke_Train", 80, 3.5)
    smk.data.materials.append(smat)
    smk.parent = rig
    smk.rotation_euler = (deg(-90), 0, 0)
    smk.location = (0, 0.8, 0)
    link(sc, smk)
    sd = smat.node_tree.nodes["SmokeDensity"].inputs[1]
    key_input(sd, [(1, 0.0), (55, 0.0), (100, 0.25), (150, 0.4)])
    sn = smat.node_tree.nodes["SmokeNoise"].inputs["W"]
    key_input(sn, [(1, 0.0), (FRAMES, 6.0)])

    # Glow light from the fireball (illuminates smoke + rock)
    glow = LT.point(sc, "Fireball_Light", (0, -0.6, 0), 0.0, (1.0, 0.72, 0.42), radius=0.8)
    glow.parent = rig
    glow.data.energy = 0
    glow.data.keyframe_insert("energy", frame=40)
    glow.data.energy = 250
    glow.data.keyframe_insert("energy", frame=100)
    glow.data.energy = 500
    glow.data.keyframe_insert("energy", frame=FRAMES)

    # Sparks: molten droplets shed from the surface, decelerated by the air
    spark_inst = O.ico("Spark_Instance", 1.0, 1)
    link(sc, spark_inst)
    P.add_particles(sc, "Sparks", spark_inst, P.spark_material("Spark_Mat", strength=4),
                    **{"Count": 2500, "Emit Start": 50.0, "Emit End": float(FRAMES), "Lifetime": 22.0,
                       "Emitter Start": tuple(Vector((0, 0, 0)) + travel * 0.0),
                       "Emitter Velocity": tuple(travel * U), "Emitter Radius": 0.35,
                       "Velocity": tuple(travel * U * 0.9), "Velocity Random": 0.25,
                       "Drag": 0.35, "Turbulence": 2.0, "Size": 0.03, "Size Random": 0.7, "Seed": 3})

    # Earth far below (night side, ~90 km down), lit only at the far horizon
    R = EARTH_R * 1e6
    emats = dict(earth=M.earth_surface(), clouds=M.earth_clouds())
    earth = O.uv_sphere("Earth_m", R, 512, 256)
    earth.data.materials.append(emats["earth"])
    earth.location = (0, 0, -(R + 90000))
    earth.rotation_euler = (deg(30), deg(20), deg(-75))
    link(sc, earth)
    clouds = O.uv_sphere("Clouds_m", R + 8000, 512, 256)
    clouds.data.materials.append(emats["clouds"])
    clouds.location = earth.location
    clouds.rotation_euler = earth.rotation_euler
    link(sc, clouds)
    # Sun 8 deg below the local horizon: ground in night, rock (at altitude) sunlit
    sun_from(sc, (0.9, -0.2, -0.0), 1.2, (1.0, 0.62, 0.38))
    LT.sun(sc, "Moonlight", 0.04, (40, 0, 150), (0.6, 0.7, 1.0), angle=0.5)

    # Camera: fly-by then lock-on chase (parented to rig)
    look = CA.target_empty(sc, "Look_Rock")
    look.parent = rig
    look.location = (0, 0.3, 0)
    cam = CA.camera(sc, lens=28, clip=(0.05, 1e7), dof_target=look, fstop=2.0)
    cam.parent = rig
    CA.track_to(cam, look)
    CA.key_path(cam, [(1, (1.5, -55.0, 2.5)), (35, (1.8, -7.0, 0.8)), (55, (4.2, -1.0, 1.0)),
                      (85, (3.6, 3.5, 1.6)), (FRAMES, (2.6, 6.2, 1.2))])
    CA.shake(cam, strength=0.03, scale=4, rot=0.006, f0=60, f1=FRAMES)
    return sc


# ======================================================== S4 PHAETHON
def build_s4(quality):
    """1 unit = 1 km. 3200 Phaethon ~5.8 km across (radar: Taylor et al.
    2019), dark B-type surface (geometric albedo ~0.1), rotation 3.6 h."""
    sc = new_scene("S4_Phaethon")
    SS.configure_render(sc, quality, volumes=False)
    SS.star_world(sc, 1.0, rotation=(0, deg(30), 0))
    SS.compositor(sc, bloom=0.4, threshold=1.0)
    from common import set_linear

    amat = M.rock("Phaethon_Regolith", "dark_rock", tint=(0.42, 0.42, 0.45, 1), scale=1.4)
    ast = O.phaethon(amat, subdiv=7)
    ast.scale = (2.9, 2.9, 2.9)
    link(sc, ast)
    ast.rotation_euler = (deg(12), 0, 0)
    ast.keyframe_insert("rotation_euler", frame=1)
    ast.rotation_euler = (deg(12), 0, deg(40))
    ast.keyframe_insert("rotation_euler", frame=FRAMES)
    set_linear(ast)

    sun = sun_from(sc, (-1.0, -0.25, 0.35), 7.0)
    LT.sun(sc, "Rim_Fill", 0.6, (0, 0, 0), (0.55, 0.65, 1.0))
    bpy.data.objects["Rim_Fill"].rotation_euler = Vector((1.0, 0.6, -0.2)).to_track_quat("Z", "Y").to_euler()

    # Debris/dust stream shed along the orbit (anti-sunward drift)
    dust_inst = O.rock_mesh("Dust_Grain", seed=99, subdiv=2, radius=1.0, roughness=0.6, craters=0)
    link(sc, dust_inst)
    P.add_particles(sc, "Debris_Stream", dust_inst, P.dust_material("Debris_Mat", glow=0.15),
                    **{"Count": 5000, "Emit Start": -300.0, "Emit End": float(FRAMES), "Lifetime": 300.0,
                       "Emitter Radius": 2.4, "Velocity": (0.06, 0.02, -0.006),
                       "Velocity Random": 0.5, "Drag": 0.0, "Turbulence": 0.6,
                       "Size": 0.035, "Size Random": 0.8, "Seed": 5})

    # Camera: pivot rotates a full 360 deg; camera child does a dolly zoom
    pivot = CA.target_empty(sc, "Orbit_Pivot")
    pivot.rotation_euler = (deg(-8), 0, deg(-40))
    pivot.keyframe_insert("rotation_euler", frame=1)
    pivot.rotation_euler = (deg(6), 0, deg(320))
    pivot.keyframe_insert("rotation_euler", frame=FRAMES)
    CA._interp(pivot, "BEZIER")
    cam = CA.camera(sc, lens=85, clip=(0.1, 5000), dof_target=ast, fstop=5.6, unit_m=1000)
    cam.parent = pivot
    cam.location = (0, -34, 0)
    cam.rotation_euler = (deg(90), 0, 0)
    CA.dolly_zoom(cam, (0, 0, 0), 1, 50, 85, 30)
    cam.location = (0, -12.0, 0)
    cam.keyframe_insert("location", frame=FRAMES)

    # Labels (3D type, camera space)
    lab = M.text_metal("Label_Metal")
    t1 = camera_text(sc, cam, "3200 PHAETHON", 0.075, (0, 0.33, -1.2), lab, FONT_BOLD, 0.008, "Label_Title")
    t2 = camera_text(sc, cam, "PARENT BODY OF THE GEMINIDS", 0.032, (0, 0.27, -1.2), lab, FONT_LIGHT,
                     0.004, "Label_Sub")
    t3 = camera_text(sc, cam, "~5\u20136 km wide  |  orbits the Sun every 1.4 years", 0.026, (0, -0.33, -1.2), lab,
                     FONT_LIGHT, 0.003, "Label_Facts")
    for t, f0 in ((t1, 40), (t2, 50), (t3, 70)):
        t.scale = (0.001,) * 3
        t.keyframe_insert("scale", frame=f0)
        t.scale = (1, 1, 1)
        t.keyframe_insert("scale", frame=f0 + 12)
    return sc


# ======================================================== S5 NIGHT SKY
def sky_matrix(lat, lst_deg, az_offset):
    """Rotation turning world directions (x=E, y=N, z=Up, then yawed by
    az_offset) into the NASA star-map texture direction."""
    phi = math.radians(lat)
    th = math.radians(lst_deg)
    E = Matrix(((-math.sin(th), math.cos(th), 0),
                (-math.sin(phi) * math.cos(th), -math.sin(phi) * math.sin(th), math.cos(phi)),
                (math.cos(phi) * math.cos(th), math.cos(phi) * math.sin(th), math.sin(phi))))
    D = Matrix(((-1, 0, 0), (0, -1, 0), (0, 0, 1)))
    yaw = Matrix.Rotation(math.radians(az_offset), 3, "Z")
    return D @ E.transposed() @ yaw


def radiant_altaz(lat, lst_deg, ra_deg=112.0, dec_deg=33.0):
    phi, d = math.radians(lat), math.radians(dec_deg)
    H = math.radians(lst_deg - ra_deg)
    up = math.sin(phi) * math.sin(d) + math.cos(phi) * math.cos(d) * math.cos(H)
    north = math.cos(phi) * math.sin(d) - math.sin(phi) * math.cos(d) * math.cos(H)
    east = -math.cos(d) * math.sin(H)
    return Vector((east, north, up)).normalized()


def build_s5(quality):
    """1 unit = 1 m. Observer at 21 N (central India) on 14 Dec 2026, ~22:40
    local time (LST ~ 4h20m). Geminid radiant RA 7h28m, Dec +32.5 (IMO),
    near Castor. The sky texture is rotated to that real geometry so the
    meteors radiate from the correct place among the real stars."""
    sc = new_scene("S5_NightSky")
    SS.configure_render(sc, quality, volumes=False)
    SS.compositor(sc, bloom=0.7, threshold=0.8, size=8)
    from common import set_linear

    # 22:40 IST (17:10 UT) 14 Dec 2026 at 79 E -> local sidereal time ~5h00m
    lat, lst = 21.0, 75.0
    rad = radiant_altaz(lat, lst, 112.0, 32.5)
    az = math.degrees(math.atan2(rad.x, rad.y))  # azimuth from north toward east
    # yaw the world so the radiant's azimuth sits straight ahead (+Y)
    Mtx = sky_matrix(lat, lst, -az)
    r_world = Matrix.Rotation(math.radians(az), 3, "Z") @ rad
    print(f"S5 radiant altitude {math.degrees(math.asin(rad.z)):.1f} deg, azimuth {az:.1f} deg")
    w = SS.star_world(sc, 1.6, name="World_Sky_14Dec2026")
    nt = w.node_tree
    mp = next(n for n in nt.nodes if n.type == "MAPPING")
    mp.inputs["Rotation"].default_value = tuple(Mtx.to_euler("XYZ"))
    # horizon airglow / distant light-dome gradient
    tc = next(n for n in nt.nodes if n.type == "TEX_COORD")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value = 0.35
    mr.inputs["From Max"].default_value = 0.0
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.2
    nt.links.new(mr.outputs["Result"], pw.inputs[0])
    glowc = nt.nodes.new("ShaderNodeMix")
    glowc.data_type = "RGBA"
    glowc.blend_type = "ADD"
    env = next(n for n in nt.nodes if n.type == "TEX_ENVIRONMENT")
    nt.links.new(env.outputs["Color"], glowc.inputs["A"])
    sc_mul = nt.nodes.new("ShaderNodeMath")
    sc_mul.operation = "MULTIPLY"
    sc_mul.inputs[1].default_value = 0.05
    nt.links.new(pw.outputs[0], sc_mul.inputs[0])
    nt.links.new(sc_mul.outputs[0], glowc.inputs["Factor"])
    glowc.inputs["B"].default_value = (0.25, 0.42, 0.85, 1)
    bgn = next(n for n in nt.nodes if n.type == "BACKGROUND" and n.inputs["Color"].is_linked)
    nt.links.new(glowc.outputs["Result"], bgn.inputs["Color"])

    # Terrain (photo-scanned rock texture), very low moonlight
    terr = O.terrain("Terrain", size=900, res=260, seed=14, height=28)
    terr.data.materials.append(M.ground())
    terr.location = (0, 260, -6)
    link(sc, terr)
    LT.sun(sc, "Crescent_Moonlight", 0.02, (0, 0, 0), (0.62, 0.72, 1.0), angle=0.5)
    bpy.data.objects["Crescent_Moonlight"].rotation_euler = Vector((-0.8, -0.3, 0.12)).to_track_quat("Z", "Y").to_euler()

    # Meteors radiating from the radiant (great-circle paths, 1 km sky shell)
    rnd = random.Random(2026)
    D = 1000.0
    nmet = 22
    for i in range(nmet):
        # random direction 8..50 deg from the radiant
        for _ in range(100):
            th = math.radians(rnd.uniform(8, 55))
            ang = rnd.uniform(0, 2 * math.pi)
            perp1 = r_world.cross(Vector((0, 0, 1))).normalized()
            perp2 = perp1.cross(r_world).normalized()
            axis = (perp1 * math.cos(ang) + perp2 * math.sin(ang)).normalized()
            s = (r_world * math.cos(th) + axis * math.sin(th)).normalized()
            if s.z > 0.12:
                break
        dth = math.radians(rnd.uniform(5, 14))
        e = (r_world * math.cos(th + dth) + axis * math.sin(th + dth)).normalized()
        head0, head1 = s * D, e * D
        L = (head1 - head0).length
        tr = O.trail_mesh(f"S5_Meteor_{i+1}", length=L, radius=rnd.uniform(0.6, 1.2), rings=32, seg=10)
        green = rnd.random() < 0.3
        mat = M.trail(f"S5_Trail_{i+1}", strength=0.0,
                      color=(1.0, 0.85, 0.55) if not green else (0.8, 1.0, 0.6),
                      tail_color=(0.3, 1.0, 0.45) if green else (1.0, 0.6, 0.3))
        tr.data.materials.append(mat)
        dirv = (head1 - head0).normalized()
        tr.rotation_euler = (-dirv).to_track_quat("Z", "Y").to_euler()
        link(sc, tr)
        f0 = rnd.randint(5, FRAMES - 20) if i else 112
        dur = rnd.randint(7, 15) if i else 22
        peak = rnd.uniform(15, 40) if i else 90
        st = mat.node_tree.nodes["TrailStrength"].inputs[1]
        key_input(st, [(f0 - 1, 0.0), (f0 + 1, peak), (f0 + dur, peak * 0.7), (f0 + dur + 8, 0.0)])
        tr.location = head0
        tr.scale = (1, 1, 0.02)
        tr.keyframe_insert("location", frame=f0)
        tr.keyframe_insert("scale", frame=f0)
        tr.location = head1
        tr.scale = (1, 1, 1)
        tr.keyframe_insert("location", frame=f0 + dur)
        tr.keyframe_insert("scale", frame=f0 + dur)
        set_linear(tr)
        if i == 0:  # bright fireball lights up the landscape
            fl = LT.point(sc, "Fireball_Flash", tuple(head0 * 0.6), 0, (1.0, 0.85, 0.6), radius=30)
            fl.data.keyframe_insert("energy", frame=f0)
            fl.data.energy = 6e6
            fl.data.keyframe_insert("energy", frame=f0 + 6)
            fl.data.energy = 0
            fl.data.keyframe_insert("energy", frame=f0 + dur + 10)

    # Camera: low on the ground, slow tilt up from horizon to the radiant
    look = CA.target_empty(sc, "Sky_Look")
    look.location = Vector((0, 1000, 480))
    look.keyframe_insert("location", frame=1)
    look.location = r_world * 1000 * 0.55 + Vector((0, 1000, 120)) * 0.45
    look.keyframe_insert("location", frame=FRAMES)
    CA._interp(look, "BEZIER")
    cam = CA.camera(sc, lens=20, clip=(0.1, 20000))
    CA.track_to(cam, look)
    CA.key_path(cam, [(1, (0, -60, 2.2)), (FRAMES, (0, -48, 2.6))])

    # Radiant marker + 3D titles
    lab = M.text_metal("Title_Metal_S5")
    mk = O.text3d("Radiant_Label", "RADIANT  ·  GEMINI", size=22, extrude=1.0, bevel=0.2,
                  font_path=_font(FONT_LIGHT))
    mk.data.materials.append(lab)
    mk.location = r_world * 900 + Vector((0, 0, -40))
    mk.rotation_euler = (r_world * -1).to_track_quat("Z", "Y").to_euler()
    link(sc, mk)
    ring = bpy.data.curves.new("Radiant_Ring", "CURVE")
    ring.dimensions = "3D"
    ring.bevel_depth = 0.8
    sp = ring.splines.new("POLY")
    pts = 64
    sp.points.add(pts)
    for k in range(pts + 1):
        a = 2 * math.pi * k / pts
        sp.points[k].co = (25 * math.cos(a), 25 * math.sin(a), 0, 1)
    ringo = bpy.data.objects.new("Radiant_Ring", ring)
    ringo.data.materials.append(M.emissive("Ring_Glow", (0.8, 0.9, 1.0), 3.0))
    ringo.location = r_world * 900
    ringo.rotation_euler = (r_world * -1).to_track_quat("Z", "Y").to_euler()
    link(sc, ringo)
    for o, f0 in ((ringo, 30), (mk, 34)):
        o.scale = (0.001,) * 3
        o.keyframe_insert("scale", frame=f0)
        o.scale = (1, 1, 1)
        o.keyframe_insert("scale", frame=f0 + 10)

    title = M.text_metal("Title_Metal_Date")
    t1 = camera_text(sc, cam, "14–15 DECEMBER 2026", 0.11, (0, -0.42, -2.0), title, FONT_BOLD,
                     0.02, "Title_Date")
    t2 = camera_text(sc, cam, "GEMINID METEOR SHOWER", 0.075, (0, -0.6, -2.0), title, FONT_LIGHT,
                     0.012, "Title_Name")
    for t, f0 in ((t1, 60), (t2, 72)):
        base = t.location.copy()
        t.location = base + Vector((0, -0.08, 0))
        t.scale = (0.85,) * 3
        t.keyframe_insert("location", frame=f0)
        t.keyframe_insert("scale", frame=f0)
        t.location = base
        t.scale = (1, 1, 1)
        t.keyframe_insert("location", frame=f0 + 18)
        t.keyframe_insert("scale", frame=f0 + 18)
        t.hide_render = True
        t.keyframe_insert("hide_render", frame=f0 - 1)
        t.hide_render = False
        t.keyframe_insert("hide_render", frame=f0)
    return sc


BUILDERS = [build_s1, build_s2, build_s3, build_s4, build_s5]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    quality = argv[0] if argv else "preview"
    only = argv[1].split(",") if len(argv) > 1 else None
    default = bpy.data.scenes.get("Scene")
    built = []
    for b in BUILDERS:
        tag = b.__name__.split("_")[1]
        if only and tag not in only:
            continue
        built.append(b(quality))
        print("built", built[-1].name)
    if default and len(bpy.data.scenes) > 1:
        bpy.data.scenes.remove(default)
    os.makedirs(os.path.dirname(BLEND), exist_ok=True)
    bpy.ops.file.pack_all() if False else None
    bpy.ops.wm.save_as_mainfile(filepath=BLEND, relative_remap=True, compress=True)
    print("saved", BLEND)


if __name__ == "__main__":
    main()
