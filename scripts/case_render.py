"""Render the printed case. Blender runs this with `make case-images`."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / "build/case"
MM = 0.01
DRAFT = "--draft" in sys.argv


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
    if elevation > 90:
        # Look back over the jacks while keeping the wordmark upright.
        scene.camera.rotation_euler.rotate_axis("Z", math.pi)
    directory = PARTS if DRAFT else ROOT / "docs/images"
    scene.render.filepath = str(directory / f"case-{name}.jpg")
    bpy.ops.render.render(write_still=True)


def check_jacks(assembly):
    """Catch stale KiCad exports and misregistered case coordinates before rendering."""
    bpy.context.view_layer.update()
    for name, (x, z) in assembly["sma"].items():
        jack = bpy.data.objects[name]
        corners = [jack.matrix_world @ Vector(v) / MM for v in jack.bound_box]
        center = sum(corners, Vector()) / len(corners)
        # KiCad models the board at the stack's exact thickness. The case uses 1.6 mm.
        if abs(center.x - x) > 0.05 or abs(center.z - z) > 0.05:
            raise ValueError(f"{name} is off the opening axis")
        if max(v.y for v in corners) <= assembly["top"]:
            raise ValueError(f"{name} does not reach the top of the case")


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 5 if DRAFT else 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 95
    scene.render.resolution_x, scene.render.resolution_y = 1800, 1440
    scene.render.resolution_percentage = 36 if DRAFT else 100

    paint = material("plastic", (0.012, 0.014, 0.018), 0, 0.4)
    metal = material("metal", (0.61, 0.64, 0.68), 0.78, 0.33)
    gold = material("gold", (0.94, 0.57, 0.16), 0.92, 0.26)
    package = material("package", (0.029, 0.033, 0.038), 0, 0.45)
    pieces = {}
    assembly = json.loads((PARTS / "assembly.json").read_text())
    for name, triangles in assembly["meshes"].items():
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(triangles["vertices"], [], triangles["faces"])
        mesh.update()
        mesh.materials.append(metal if name == "metal" else paint)
        pieces[name] = bpy.data.objects.new(name, mesh)
        pieces[name].scale = (MM,) * 3
        scene.collection.objects.link(pieces[name])

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(PARTS / "board.glb"))
    board = bpy.data.objects.new("board", None)
    scene.collection.objects.link(board)
    for item in set(bpy.data.objects) - before - {board}:
        if item.parent is None:
            item.parent = board
        # KiCad's STEP components arrive without materials. Preserve the PCB layers.
        if item.type == "MESH" and not item.data.materials:
            if item.name in ("J2", "J3", "J4", "J5"):
                item.data.materials.append(gold)
            elif item.name.startswith(("U", "R", "FB")) and item.name != "U40":
                item.data.materials.append(package)
            else:
                item.data.materials.append(metal)
    # KiCad writes meters with the page's corner at zero.
    board.scale = (1000 * MM,) * 3
    board.location = Vector(assembly["origin"]) * MM
    check_jacks(assembly)

    bpy.ops.mesh.primitive_plane_add(size=100)
    floor = bpy.data.materials.new("floor")
    floor.use_nodes = True
    shader = floor.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.48, 0.51, 0.56, 1)
    shader.inputs["Roughness"].default_value = 0.7
    bpy.context.object.data.materials.append(floor)

    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.8, 0.85, 0.95, 1)
    scene.world = world
    middle = (0.32, -0.4, 0.1)
    lamp((-1.6, 1.2, 1.6), 85, (1.5, 0.4), middle)
    lamp((2.2, 0.6, 1.4), 50, (0.4, 1.8), middle)
    lamp((0.3, -2.2, 2.2), 28, (1.8, 0.5), middle)
    lamp((-0.7, 0.6, 0.55), 14, (0.75, 0.12), middle)

    camera = bpy.data.cameras.new("camera")
    camera.lens = 70
    scene.camera = bpy.data.objects.new("camera", camera)
    scene.collection.objects.link(scene.camera)

    shoot("front", 25, 117, 343, (32, -38, 6))
    shoot("antennas", 165, 25, 244, (32, -32, 6))
    pieces["lid"].hide_render = True
    shoot("board", 8, 70, 319, (32, -37, 6))
    pieces["lid"].hide_render = False
    for name in ("metal", "cable"):
        pieces[name].location.z = 28 * MM
    pieces["lid"].location.z = 75 * MM
    board.location.z += 28 * MM
    shoot("open", 24, 22, 422, (32, -38, 42))


if __name__ == "__main__":
    main()
