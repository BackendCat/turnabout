"""Makes samples/donut.glb in Blender: a ring of dough, icing with a wavy edge, and sprinkles.

    blender --background --python tools/make_donut.py -- samples/donut.glb
"""

import math
import random
import sys

import bmesh
import bpy


def paint(name, colour):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    # By type, since names are translated.
    node = next(node for node in material.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    node.inputs["Base Color"].default_value = (*colour, 1)
    return material


def ring(thickness, segments, material):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=1, minor_radius=thickness, major_segments=segments[0], minor_segments=segments[1]
    )
    made = bpy.context.object
    made.data.materials.append(material)
    for face in made.data.polygons:
        face.use_smooth = True
    return made


def is_bare(place):
    """Whether the dough is seen here, below the edge of the icing."""
    return place.z < 0.10 + 0.07 * math.sin(7 * math.atan2(place.y, place.x))


bpy.ops.wm.read_factory_settings(use_empty=True)
ring(0.45, (64, 28), paint("dough", (0.62, 0.33, 0.12)))
icing = ring(0.47, (96, 32), paint("icing", (0.9, 0.18, 0.42)))
mesh = bmesh.new()
mesh.from_mesh(icing.data)
bmesh.ops.delete(mesh, geom=[face for face in mesh.faces if is_bare(face.calc_center_median())], context="FACES")
mesh.to_mesh(icing.data)
mesh.free()

random.seed(4)
COLOURS = [(1, 0.85, 0.1), (0.1, 0.6, 0.95), (0.95, 0.95, 0.95), (0.2, 0.8, 0.3)]
paints = [paint(f"sprinkle {i}", colour) for i, colour in enumerate(COLOURS)]
for _ in range(70):
    around, over = random.uniform(0, 2 * math.pi), random.uniform(0.5, 2.64)
    radius = 1 + 0.49 * math.cos(over)
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=6,
        radius=0.03,
        depth=0.17,
        location=(radius * math.cos(around), radius * math.sin(around), 0.49 * math.sin(over)),
        rotation=(math.pi / 2, random.uniform(-0.4, 0.4), random.uniform(0, 2 * math.pi)),
    )
    bpy.context.object.data.materials.append(random.choice(paints))

bpy.ops.export_scene.gltf(filepath=sys.argv[-1], export_format="GLB", export_apply=True)
