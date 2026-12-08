"""Shared paths and helpers for the Geminid 3D pipeline.

Every script in this folder is plain Blender Python (bpy). Run them either with
a Blender install (`blender -b -P build_project.py`) or with the official
`bpy` wheel from PyPI (`python build_project.py`), which is what this project
was built with (Blender 5.3.0, Cycles).
"""
import math
import os
import sys

import bpy

SCRIPTS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SCRIPTS)
TEX = os.path.join(ROOT, "Assets", "Textures")
MODELS = os.path.join(ROOT, "Assets", "Models")
BLEND = os.path.join(ROOT, "Blender_Project", "Main_Project.blend")
PREVIEW_DIR = os.path.join(ROOT, "Preview_Renders")
FINAL_DIR = os.path.join(ROOT, "Final_Renders")

FPS = 30
WIDTH, HEIGHT = 1080, 1920

# 1 Blender unit = 1000 km for every scene that shows the whole Earth.
EARTH_R = 6.371


def tex(name):
    path = os.path.join(TEX, name)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing texture {path}. Run Scripts/fetch_assets.py")
    return path


def load_image(name, colorspace="sRGB"):
    img = bpy.data.images.load(tex(name), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def new_scene(name, frames):
    """Create an empty Blender scene with the reel's format."""
    sc = bpy.data.scenes.new(name)
    sc.render.resolution_x = WIDTH
    sc.render.resolution_y = HEIGHT
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.frame_start = 1
    sc.frame_end = frames
    return sc


def link(sc, obj, collection=None):
    (collection or sc.collection).objects.link(obj)
    return obj


def ease(t):
    """Smoothstep easing 0..1."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def set_bezier_ease(obj):
    """Make all keyframes on an object ease in/out (Bezier, auto-clamped)."""
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    for layer in getattr(ad.action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "BEZIER"
                        kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"


def set_linear(obj):
    ad = obj.animation_data
    if not ad or not ad.action:
        return
    for layer in getattr(ad.action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"


def look_at(obj, target):
    from mathutils import Vector
    d = Vector(target) - obj.location
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = d.to_track_quat("-Z", "Y")


def deg(x):
    return math.radians(x)
