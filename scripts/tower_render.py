"""Render the mast unit or the weather station from their build folders. Blender runs this.

blender --background --factory-startup --python scripts/tower_render.py -- [views]

Views: towers, main, zoom, or weather on its own.
"""

import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flat_render as studio

studio.MATERIALS |= {
    "light_gray": ((0.42, 0.42, 0.43), 0, 0.5),
    "glass": ((0.004, 0.006, 0.012), 0.2, 0.04),
    "thermal": ((0.12, 0.05, 0.03), 1, 0.12),
    "lamp_glass": ((0.35, 0.36, 0.38), 0.6, 0.12),
    "pole": ((0.05, 0.05, 0.053), 0.8, 0.45),
}


def main():
    wanted = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 96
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

    folder = "weather" if "weather" in wanted else "tower"
    for path in sorted((studio.ROOT / f"build/{folder}/parts").glob("*.stl")):
        finish = path.stem.split("__")[2]
        bpy.ops.wm.stl_import(filepath=str(path), global_scale=studio.MM)
        item = bpy.context.object
        item.data.materials.clear()
        item.data.materials.append(studio.material(finish))
        if finish in ("glass", "thermal", "lamp_glass"):
            for face in item.data.polygons:
                face.use_smooth = True

    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.6, 0.68, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.75
    scene.world = world
    middle = Vector((0, 0, 2))
    studio.lamp((-7, -5, 7), 1500, (2, 5), middle)
    studio.lamp((8, -3, 4), 1100, (1.2, 6), middle)
    studio.lamp((2, 8, 8), 900, (6, 2), middle)

    zoom = Vector((11.5, 0, 2))
    studio.lamp((5, -7, 6), 1300, (2, 5), zoom)
    studio.lamp((18, -4, 4), 900, (1.2, 6), zoom)

    camera = bpy.data.cameras.new("camera")
    camera.lens = 75
    camera.clip_end = 1000
    scene.camera = bpy.data.objects.new("camera", camera)
    scene.collection.objects.link(scene.camera)
    if folder == "weather":
        bpy.ops.mesh.primitive_circle_add(radius=300, vertices=128, fill_type="NGON")
        ground = bpy.data.materials.new("ground")
        ground.use_nodes = True
        color = ground.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
        color.default_value = (0.3, 0.305, 0.315, 1)
        bpy.context.object.data.materials.append(ground)
        scene.render.resolution_x, scene.render.resolution_y = 1300, 1700
        # Look down far enough that the floor fills the picture.
        studio.shoot("weather", 26, 17, 4700, (0, 0, 850))
        return
    if not wanted or "towers" in wanted:
        scene.render.resolution_x, scene.render.resolution_y = 1700, 1600
        studio.shoot("towers", 16, -4, 5500, (560, 0, 420))
    if not wanted or "main" in wanted:
        scene.render.resolution_x, scene.render.resolution_y = 1200, 1700
        studio.shoot("main-tower", 24, -4, 4300, (0, 0, 700))
        scene.render.resolution_x, scene.render.resolution_y = 1500, 1300
        studio.shoot("main-cameras", 24, 5, 1250, (0, 0, 190))
    if not wanted or "zoom" in wanted:
        scene.render.resolution_x, scene.render.resolution_y = 1500, 1500
        studio.shoot("zoom-tower", 24, 9, 1750, (1150, 0, 270))


if __name__ == "__main__":
    main()
