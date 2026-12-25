"""Render the single-unit receiver from its CAD files. Blender runs this: use `make case-images`.

Reads build/case/, which `make case` writes, and writes docs/images/carrier-*.jpg.
Colors, lights and the camera are set here. Shapes come from the CAD files.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build/case"
IMAGES = ROOT / "docs/images"
MM = 0.01  # Blender units per mm

# Case position of the radio deck's KiCad origin, written by scripts/carrier_case.py.
DECK_CORNER = Vector(map(float, (BUILD / "deck-corner.txt").read_text().split()))

MATERIALS = {  # color, metallic, roughness
    "case_plastic": ((0.022, 0.024, 0.028), 0, 0.55),
    "black_plastic": ((0.012, 0.012, 0.013), 0, 0.4),
    "white_plastic": ((0.8, 0.8, 0.8), 0, 0.45),
    "blue_plastic": ((0.02, 0.12, 0.55), 0, 0.4),
    "yellow_plastic": ((0.75, 0.42, 0.04), 0, 0.5),
    "black_board": ((0.012, 0.016, 0.014), 0, 0.35),
    "green_board": ((0.01, 0.09, 0.045), 0, 0.35),
    "steel": ((0.62, 0.62, 0.62), 1, 0.3),
    "aluminum": ((0.42, 0.43, 0.45), 1, 0.38),
    "gold": ((0.85, 0.6, 0.22), 1, 0.28),
    "gray_plastic": ((0.09, 0.09, 0.095), 0, 0.5),
    "ceramic": ((0.42, 0.3, 0.19), 0, 0.5),
}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    color, metallic, roughness = MATERIALS[name]
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    shader = made.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    return made


def load():
    """Each group of parts as one empty object that can be moved."""
    groups = {}

    def group(name):
        if name not in groups:
            groups[name] = bpy.data.objects.new(name, None)
            bpy.context.scene.collection.objects.link(groups[name])
        return groups[name]

    for path in sorted((BUILD / "parts").glob("*.stl")):
        name, _, finish = path.stem.split("__")
        bpy.ops.wm.stl_import(filepath=str(path), global_scale=MM)
        part = bpy.context.object
        part.data.materials.clear()
        part.data.materials.append(material(finish))
        part.parent = group(name)

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(BUILD / "radio_board.glb"))
    # KiCad exports in meters, with the sheet position (100, 100) as the board's corner.
    place = Matrix.Translation(DECK_CORNER * MM) @ Matrix.Rotation(math.pi, 4, "Y")
    place = place @ Matrix.Scale(1000 * MM, 4) @ Matrix.Translation(Vector((-0.1, 0.1, 0)))
    for item in set(bpy.data.objects) - before:
        if item.parent is None:
            item.matrix_world = place @ item.matrix_world
            item.parent = group("deck")
        # KiCad's export leaves most parts without a color.
        if item.type == "MESH" and not any(slot.material for slot in item.material_slots):
            item.data.materials.clear()
            item.data.materials.append(material(part_finish(item.data.name)))
    return groups


def part_finish(footprint):
    if footprint.startswith("C_"):
        return "ceramic"
    if footprint.startswith(("SMA", "USB", "Laird", "Crystal")):
        return "gold" if footprint.startswith("SMA") else "steel"
    return "black_plastic"


def studio():
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=600)
    floor = bpy.context.object
    paint = bpy.data.materials.new("floor")
    paint.use_nodes = True
    paint.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
        0.7,
        0.71,
        0.73,
        1,
    )
    paint.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    floor.data.materials.append(paint)
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.85, 0.88, 0.95, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
    scene.world = world
    for location, power, size in (
        ((-2.5, -3.5, 5), 330, 3),
        ((4.5, 1, 3.5), 200, 2.5),
        ((0, 5, 4), 230, 3),
    ):
        light = bpy.data.lights.new("light", "AREA")
        light.energy, light.size = power, size
        lamp = bpy.data.objects.new("light", light)
        lamp.location = location
        lamp.rotation_euler = (
            (Vector((1, 0.5, 0)) - lamp.location).to_track_quat("-Z", "Y").to_euler()
        )
        scene.collection.objects.link(lamp)
    return floor


def shoot(name, target, angle, elevation, distance, width=1800, height=1200):
    scene = bpy.context.scene
    target = Vector(target) * MM
    a, e = math.radians(angle), math.radians(elevation)
    offset = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    camera = scene.camera
    camera.location = target + offset * distance * MM
    camera.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = width, height
    scene.render.filepath = str(IMAGES / f"carrier-{name}.jpg")
    bpy.ops.render.render(write_still=True)


def main():
    wanted = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    scene.render.image_settings.color_mode = "RGB"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = 0.2
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("METAL", "OPTIX", "CUDA", "HIP"):
        try:
            preferences.compute_device_type = kind
        except TypeError:
            continue
        preferences.get_devices()
        for device in preferences.devices:
            device.use = True
        scene.cycles.device = "GPU"
        break

    camera = bpy.data.cameras.new("camera")
    camera.lens = 70
    scene.camera = bpy.data.objects.new("camera", camera)
    scene.collection.objects.link(scene.camera)
    groups = load()
    floor = studio()

    def show(name, shown):
        for item in groups[name].children_recursive:
            item.hide_render = not shown

    def view_front():
        shoot("front", (55, 42, 26), -32, 26, 430)

    def view_back():
        shoot("back", (55, 46, 26), 150, 24, 430)

    def view_open():
        show("cover", False)
        shoot("open", (55, 40, 16), -34, 36, 430)
        show("cover", True)

    def view_exploded():
        lift = {"tray": 0, "deck": 32, "ssd": 62, "carrier": 88, "cover": 150}
        for name, height in lift.items():
            groups[name].location.z = height * MM
        shoot("exploded", (55, 44, 98), -34, 20, 640, 1400, 1700)

    def view_below():
        show("tray", False)
        floor.hide_render = True
        show("cover", False)
        sky = bpy.context.scene.world.node_tree.nodes["Background"].inputs["Strength"]
        usual, sky.default_value = sky.default_value, 2
        shoot("below", (55, 40, 25), -24, -48, 400)
        sky.default_value = usual
        show("tray", True)
        show("cover", True)
        floor.hide_render = False

    views = {
        "front": view_front,
        "back": view_back,
        "open": view_open,
        "below": view_below,
        "exploded": view_exploded,
    }
    for name, view in views.items():
        if not wanted or name in wanted:
            view()


main()
