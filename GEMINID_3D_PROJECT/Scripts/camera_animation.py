"""Camera rigs: orbit, dolly, dolly-zoom (Vertigo), chase, handheld shake,
speed-ramped moves and depth of field."""
import math

import bpy
from mathutils import Vector

from common import ease, link


def camera(sc, name="Camera", lens=35.0, clip=(0.1, 10000.0), dof_target=None,
           fstop=2.8, sensor=36.0, unit_m=1.0):
    """unit_m: metres per Blender unit. Cycles computes the aperture from the
    focal length in metres, so for km-scale scenes the f-stop is scaled to
    keep a physically correct depth of field."""
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_fit = "VERTICAL"  # 9:16 frame: sensor height is the long side
    cd.sensor_height = sensor
    cd.clip_start, cd.clip_end = clip
    ob = bpy.data.objects.new(name, cd)
    link(sc, ob)
    sc.camera = ob
    if dof_target is not None:
        cd.dof.use_dof = True
        cd.dof.focus_object = dof_target
        cd.dof.aperture_fstop = fstop * unit_m
        cd.dof.aperture_blades = 7
    return ob


def target_empty(sc, name, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    e.location = loc
    link(sc, e)
    return e


def track_to(cam, target):
    c = cam.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    return c


def key_path(ob, frames_and_locs, interp="BEZIER"):
    for f, loc in frames_and_locs:
        ob.location = loc
        ob.keyframe_insert("location", frame=f)
    _interp(ob, interp)


def _fcurves(ob, data=False):
    owner = ob.data if data else ob
    ad = owner.animation_data
    if not ad or not ad.action:
        return []
    out = []
    for layer in ad.action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


def _interp(ob, interp, data=False):
    for fc in _fcurves(ob, data):
        for kp in fc.keyframe_points:
            kp.interpolation = interp
            if interp == "BEZIER":
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"


def orbit(cam, center, radius, height, start_deg, end_deg, f0, f1, step=5,
          radius_end=None, height_end=None, speed_ramp=None):
    """Keyframed circular orbit around `center` (dense keys, linear between,
    timing shaped by `ease` or a custom speed_ramp(t)->t)."""
    shape = speed_ramp or ease
    c = Vector(center)
    radius_end = radius if radius_end is None else radius_end
    height_end = height if height_end is None else height_end
    for f in list(range(f0, f1, step)) + [f1]:
        t = (f - f0) / (f1 - f0)
        s = shape(t)
        a = math.radians(start_deg + (end_deg - start_deg) * s)
        r = radius + (radius_end - radius) * s
        h = height + (height_end - height) * s
        cam.location = c + Vector((r * math.sin(a), -r * math.cos(a), h))
        cam.keyframe_insert("location", frame=f)
    _interp(cam, "LINEAR")


def dolly_zoom(cam, target, f0, f1, lens0, lens1, step=2):
    """Vertigo effect: move the camera along its view axis while changing focal
    length so the subject keeps the same size and the background warps."""
    t = Vector(target)
    d0 = (cam.location - t).length
    direction = (cam.location - t).normalized()
    for f in list(range(f0, f1, step)) + [f1]:
        s = ease((f - f0) / (f1 - f0))
        lens = lens0 + (lens1 - lens0) * s
        dist = d0 * lens / lens0
        cam.location = t + direction * dist
        cam.data.lens = lens
        cam.keyframe_insert("location", frame=f)
        cam.data.keyframe_insert("lens", frame=f)
    _interp(cam, "LINEAR")
    _interp(cam, "LINEAR", data=True)


def shake(cam, strength=0.02, scale=6.0, rot=0.004, phase=0.0, f0=None, f1=None):
    """Handheld / buffeting shake via F-curve noise modifiers on location and
    rotation (keeps the base animation editable)."""
    if not cam.animation_data or not cam.animation_data.action:
        cam.keyframe_insert("location", frame=1)
        cam.keyframe_insert("rotation_euler", frame=1)
    if not any(fc.data_path == "rotation_euler" for fc in _fcurves(cam)):
        cam.keyframe_insert("rotation_euler", frame=1)
    for fc in _fcurves(cam):
        if fc.data_path not in ("location", "rotation_euler"):
            continue
        m = fc.modifiers.new("NOISE")
        m.strength = strength if fc.data_path == "location" else rot
        m.scale = scale
        m.phase = phase + fc.array_index * 17.3
        if f0 is not None:
            m.use_restricted_range = True
            m.frame_start, m.frame_end = f0, f1
            m.blend_in = m.blend_out = 6


def speed_ramp(slow=0.25):
    """Time curve: slow-fast-slow (cinematic speed ramp). `slow` = fraction
    of the move used by the slow sections."""
    def f(t):
        # piecewise: slow in, fast middle, slow out
        if t < 0.5:
            return 0.5 * (2 * t) ** 2.4
        return 1 - 0.5 * (2 * (1 - t)) ** 2.4
    return f
