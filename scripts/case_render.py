"""Render the printed case. Blender runs this with `make case-images`."""

import math
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / "build/case"
MM = 0.01
BOARD_BACK = 4.5  # as in case.py


def material(name, color, metallic, roughness):
    paint = bpy.data.materials.new(name)
    paint.use_nodes = True
    shader = paint.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return paint


def lamp(location, power, size, target):
    light = bpy.data.lights.new("light", "AREA")
    light.shape = "RECTANGLE"
    light.energy, (light.size, light.size_y) = power, size
    item = bpy.data.objects.new("light", light)
    item.location = location
    item.rotation_euler = (Vector(target) - item.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(item)


def shoot(name, turn, elevation, distance, target):
    scene = bpy.context.scene
    a, e = math.radians(turn), math.radians(elevation)
    offset = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    scene.camera.location = (Vector(target) + offset * distance) * MM
    scene.camera.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(ROOT / f"docs/images/case-{name}.jpg")
    bpy.ops.render.render(write_still=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    scene.render.resolution_x, scene.render.resolution_y = 1500, 1200

    paint = material("plastic", (0.006, 0.006, 0.007), 0, 0.45)
    metal = material("metal", (0.75, 0.75, 0.76), 0.3, 0.35)
    pieces = {}
    for name in ("base", "lid", "metal", "cable"):
        bpy.ops.wm.stl_import(filepath=str(PARTS / f"{name}.stl"), global_scale=MM)
        pieces[name] = bpy.context.object
        pieces[name].data.materials.append(metal if name == "metal" else paint)

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(PARTS / "board.glb"))
    board = bpy.data.objects.new("board", None)
    scene.collection.objects.link(board)
    for item in set(bpy.data.objects) - before - {board}:
        if item.parent is None:
            item.parent = board
    # KiCad writes meters, with the page's corner at zero. The board starts at 100, 100 mm.
    board.scale = (1000 * MM,) * 3
    board.location = (-100 * MM, 100 * MM, BOARD_BACK * MM)

    bpy.ops.mesh.primitive_plane_add(size=100)
    floor = bpy.data.materials.new("floor")
    floor.use_nodes = True
    shader = floor.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.32, 0.33, 0.35, 1)
    shader.inputs["Roughness"].default_value = 0.7
    bpy.context.object.data.materials.append(floor)

    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.85, 0.95, 1)
    scene.world = world
    middle = (0.32, -0.4, 0.1)
    lamp((-1.6, 1.2, 1.6), 45, (1.5, 0.4), middle)
    lamp((2.2, 0.6, 1.4), 35, (0.4, 1.8), middle)
    lamp((0.3, -2.2, 2.2), 25, (1.8, 0.5), middle)

    camera = bpy.data.cameras.new("camera")
    camera.lens = 70
    scene.camera = bpy.data.objects.new("camera", camera)
    scene.collection.objects.link(scene.camera)

    shoot("front", 28, 48, 330, (32, -40, 6))
    shoot("antennas", 150, 36, 340, (32, -34, 6))
    for name in ("metal", "cable"):
        pieces[name].location.z = 28 * MM
    pieces["lid"].location.z = 75 * MM
    board.location.z += 28 * MM
    shoot("open", 28, 24, 430, (32, -38, 42))
    pieces["lid"].hide_render = True
    shoot("board", 8, 62, 330, (32, -36, 30))


if __name__ == "__main__":
    main()
