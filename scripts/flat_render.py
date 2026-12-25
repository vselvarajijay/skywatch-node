"""Render the flat unit's exterior concept from build/flat/parts/. Blender runs this.

blender --background --factory-startup --python scripts/flat_render.py -- [views]

Views: front, detail, wall, back, service, underside, open.
"""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[1]
PARTS = ROOT / "build/flat/parts"
IMAGES = ROOT / "docs/images"
MM = 0.01
MATERIALS = {  # color, metallic, roughness
    "housing": ((0.0025, 0.0025, 0.0028), 0, 0.42),
    "black_steel": ((0.02, 0.02, 0.022), 1, 0.25),
    "dark_steel": ((0.16, 0.16, 0.17), 1, 0.3),
    "steel": ((0.55, 0.55, 0.56), 1, 0.32),
    "aluminum": ((0.42, 0.43, 0.45), 1, 0.38),
    "gold": ((0.85, 0.6, 0.22), 1, 0.28),
    "black_plastic": ((0.012, 0.012, 0.013), 0, 0.4),
    "gray_plastic": ((0.09, 0.09, 0.095), 0, 0.5),
    "white_plastic": ((0.8, 0.8, 0.8), 0, 0.45),
    "blue_plastic": ((0.012, 0.012, 0.013), 0, 0.4),
    "black_board": ((0.012, 0.016, 0.014), 0, 0.35),
    "green_board": ((0.01, 0.09, 0.045), 0, 0.35),
    "inlay": ((0.0015, 0.0015, 0.0017), 0, 0.3),
    "light": ((1, 1, 1), 0, 0.5),
}


def material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    color, metallic, roughness = MATERIALS[name]
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    nodes, links = made.node_tree.nodes, made.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if name == "light":
        shader.inputs["Emission Color"].default_value = (0.9, 0.95, 1, 1)
        shader.inputs["Emission Strength"].default_value = 3
    if name == "housing":
        shader.inputs["Specular IOR Level"].default_value = 0.3
        # soft edges and a fine bead-blasted grain
        bevel = nodes.new("ShaderNodeBevel")
        bevel.inputs["Radius"].default_value = 0.5 * MM
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 900
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.05
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bevel.outputs["Normal"], bump.inputs["Normal"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return made


def lamp(location, power, size, target=(1.05, 0.36, 0.2)):
    light = bpy.data.lights.new("light", "AREA")
    light.shape = "RECTANGLE"
    light.energy, (light.size, light.size_y) = power, size
    item = bpy.data.objects.new("light", light)
    item.location = location
    item.rotation_euler = (Vector(target) - item.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(item)
    return item


def shoot(name, angle, elevation, distance, target=(105, 36, 20), up="Z"):
    scene = bpy.context.scene
    a, e = math.radians(angle), math.radians(elevation)
    offset = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    scene.camera.location = (Vector(target) + offset * distance) * MM
    if up == "X":  # hanging on a wall, antennas up
        right = Vector((1, 0, 0)).cross(offset).normalized()
        axes = Matrix((right, offset.cross(right), offset)).transposed()
        scene.camera.rotation_euler = axes.to_euler()
    else:
        scene.camera.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(IMAGES / f"flat-{name}.jpg")
    bpy.ops.render.render(write_still=True)


def main():
    wanted = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 64
    scene.cycles.use_denoising = True
    scene.render.resolution_x, scene.render.resolution_y = 1800, 1100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 90
    scene.view_settings.view_transform = "AgX"
    preferences = bpy.context.preferences.addons["cycles"].preferences
    preferences.compute_device_type = "METAL"
    preferences.get_devices()
    for device in preferences.devices:
        device.use = True
    scene.cycles.device = "GPU"

    shell, plate = [], []
    for path in sorted(PARTS.glob("*.stl")):
        group, _, finish = path.stem.split("__")
        bpy.ops.wm.stl_import(filepath=str(path), global_scale=MM)
        item = bpy.context.object
        item.data.materials.clear()
        item.data.materials.append(material(finish))
        if group == "shell":
            shell.append(item)
        if group == "plate":
            plate.append(item)

    bpy.ops.mesh.primitive_plane_add(size=600)
    floor = bpy.context.object
    paint = bpy.data.materials.new("floor")
    paint.use_nodes = True
    paint.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
        0.035,
        0.036,
        0.039,
        1,
    )
    paint.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.4
    floor.data.materials.append(paint)
    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.5, 0.56, 0.65, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.12
    scene.world = world
    lamp((-3.0, 4.2, 1.5), 55, (3, 0.4))
    lamp((-4.0, -0.8, 2.2), 230, (0.8, 3))
    lamp((5.4, 0.6, 1.5), 260, (0.5, 3))
    front = lamp((0.4, -4.6, 3.0), 210, (5, 0.5))

    camera = bpy.data.cameras.new("camera")
    camera.lens = 75
    scene.camera = bpy.data.objects.new("camera", camera)
    scene.collection.objects.link(scene.camera)
    if not wanted or "front" in wanted:
        shoot("front", 33, 20, 640, (105, 36, 12))
    if not wanted or "detail" in wanted:
        shoot("detail", 28, 30, 300, (158, 6, 28))
    if not wanted or "wall" in wanted:
        scene.render.resolution_x, scene.render.resolution_y = 1300, 1500
        above = lamp((6.0, 2.5, 3.5), 330, (1, 4))
        shoot("wall", 14, 52, 800, (108, 33, 12), up="X")
        above.hide_render = True
        scene.render.resolution_x, scene.render.resolution_y = 1800, 1100
    behind = lamp((0.6, 5.4, 3.4), 260, (5, 0.6))
    front.data.energy = 40  # its reflection would turn the black top gray from behind
    if not wanted or "back" in wanted:
        shoot("back", 152, 22, 640, (105, 36, 12))
    for item in plate:
        item.hide_render = True
    if not wanted or "service" in wanted:
        shoot("service", 164, 20, 640, (105, 36, 12))
    if not wanted or "underside" in wanted:
        floor.hide_render = True
        below = [lamp((-4.0, -0.6, -2.6), 900, (1, 1)), lamp((4.6, 4.4, -4.2), 220, (4, 4))]
        shoot("underside", -50, -50, 690, (104, 33, 12))
        floor.hide_render = False
        for light in below:
            light.hide_render = True
    if not wanted or "open" in wanted:
        for item in shell:
            item.hide_render = True
        front.data.energy = 420
        scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5
        behind.hide_render = True
        shoot("open", 28, 42, 640)


if __name__ == "__main__":
    main()
