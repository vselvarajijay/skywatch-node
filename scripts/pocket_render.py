"""Render the pocket receiver concept from build/pocket/parts/. Blender runs this.

blender --background --factory-startup --python scripts/pocket_render.py -- [views]

Views: phone, stand, screen, open.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from flat_render import IMAGES, MM, ROOT, lamp, material

PARTS = ROOT / "build/pocket/parts"
APART = {
    "phone": 75,
    "base": 30,
    "coil": 8,
    "cell": -22,
    "board": -55,
    "antenna": -55,
    "shell": -95,
    "stand": -125,
}
JACK = (84.0, 11.4)  # y and z of the antenna connectors, from pocket_concept.py
HINGE, OPEN, LEAN = (62.0, 15.0), 60.0, 30.7  # from pocket_concept.py, which prints the lean


def shoot(name, angle, elevation, distance, target):
    scene = bpy.context.scene
    a, e = math.radians(angle), math.radians(elevation)
    offset = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    scene.camera.location = (Vector(target) + offset * distance) * MM
    scene.camera.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(IMAGES / f"pocket-{name}.jpg")
    bpy.ops.render.render(write_still=True)


def main():
    wanted = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    wanted = wanted or ["phone", "stand", "screen", "open"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    scene.view_settings.view_transform = "AgX"
    preferences = bpy.context.preferences.addons["cycles"].preferences
    preferences.compute_device_type = "METAL"
    preferences.get_devices()
    for device in preferences.devices:
        device.use = True
    scene.cycles.device = "GPU"

    groups = {}
    for path in sorted(PARTS.glob("*.stl")):
        group, _, finish = path.stem.split("__")
        bpy.ops.wm.stl_import(filepath=str(path), global_scale=MM)
        item = bpy.context.object
        item.rotation_euler = (math.pi / 2, 0, 0)  # the phone stands upright, its back to us
        item.data.materials.clear()
        item.data.materials.append(material(finish))
        groups.setdefault(group, []).append(item)

    bpy.ops.mesh.primitive_plane_add(size=600)
    paint = bpy.data.materials.new("floor")
    paint.use_nodes = True
    shader = paint.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.05, 0.051, 0.055, 1)
    shader.inputs["Roughness"].default_value = 0.45
    bpy.context.object.data.materials.append(paint)
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.56, 0.65, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.25
    scene.world = world
    middle = (0, 0, 1.0)
    lamp((-4.5, -1.2, 3.0), 260, (0.8, 4), middle)
    lamp((4.5, 0.4, 2.0), 260, (0.6, 4), middle)
    lamp((0.5, -3.5, 5.0), 170, (4, 0.8), middle)
    lamp((0, 4, 3), 160, (5, 1), middle)

    camera = bpy.data.cameras.new("camera")
    camera.lens = 75
    scene.camera = bpy.data.objects.new("camera", camera)
    scene.collection.objects.link(scene.camera)
    scene.render.resolution_x, scene.render.resolution_y = 1300, 1600
    if "phone" in wanted:
        shoot("phone", 28, 14, 640, (3, 0, 126))
    if "stand" in wanted or "screen" in wanted:
        hinge = Vector((0, HINGE[0], HINGE[1])) * MM
        swing = Matrix.Rotation(math.radians(-OPEN), 4, "X")
        opened = Matrix.Translation(hinge) @ swing @ Matrix.Translation(-hinge)
        # The antennas turn on their connectors to stand straight up.
        axis = Vector((0, *JACK)) * MM
        back = Matrix.Rotation(math.radians(-LEAN), 4, "X")
        level = Matrix.Translation(axis) @ back @ Matrix.Translation(-axis)
        tilt = Matrix.Rotation(math.radians(90 + LEAN), 4, "X")
        before = {item: item.matrix_basis.copy() for items in groups.values() for item in items}
        upright = Matrix.Rotation(math.radians(90), 4, "X")
        for item, basis in before.items():
            swung = Matrix()
            if item in groups["stand"]:
                swung = opened
            elif item in groups["antenna"]:
                swung = level
            item.matrix_basis = tilt @ swung @ upright.inverted() @ basis
        if "stand" in wanted:
            shoot("stand", 66, 19, 660, (0, -62, 108))
        if "screen" in wanted:
            shoot("screen", 140, 14, 660, (0, -62, 108))
        for item, basis in before.items():
            item.matrix_basis = basis
    if "open" in wanted:
        scene.render.resolution_x, scene.render.resolution_y = 1900, 1200
        for group, items in groups.items():
            for item in items:
                item.location.y = APART[group] * MM
        shoot("open", 58, 16, 900, (0, 0, 110))


if __name__ == "__main__":
    main()
