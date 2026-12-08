"""Physically motivated lighting rigs.

Space scenes: one hard Sun (0.53 deg angular diameter = real solar disc),
no ambient fill (space has none), optional faint Earthshine bounce.
"""
import math

import bpy
from mathutils import Euler, Vector

from common import link


def sun(sc, name="Sun", energy=6.0, direction=(80, 0, 30), color=(1.0, 0.98, 0.95),
        angle=0.53):
    lamp = bpy.data.lights.new(name, "SUN")
    lamp.energy = energy
    lamp.color = color
    lamp.angle = math.radians(angle)
    ob = bpy.data.objects.new(name, lamp)
    ob.rotation_euler = Euler([math.radians(a) for a in direction])
    link(sc, ob)
    return ob


def sun_dir(ob):
    """Unit vector pointing *toward* the sun."""
    return (ob.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()


def point(sc, name, loc, energy, color=(1, 1, 1), radius=0.1):
    lamp = bpy.data.lights.new(name, "POINT")
    lamp.energy = energy
    lamp.color = color
    lamp.shadow_soft_size = radius
    ob = bpy.data.objects.new(name, lamp)
    ob.location = loc
    link(sc, ob)
    return ob


def area(sc, name, loc, target, energy, size=5.0, color=(1, 1, 1)):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.energy = energy
    lamp.size = size
    lamp.color = color
    ob = bpy.data.objects.new(name, lamp)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    link(sc, ob)
    return ob


def earthshine(sc, strength=0.03, direction=(0, 0, -1)):
    """Very faint blue bounce light from Earth's dayside."""
    d = Vector(direction).normalized()
    ob = sun(sc, "Earthshine", strength, (0, 0, 0), (0.55, 0.7, 1.0), angle=60)
    ob.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    return ob
