# Run by scene.py --glb: save the assembled board as one GLB for the 3D view.
sc.compositing_node_group=None
# Approximate the lit LEDs with an emissive material that any glTF 2 renderer can read.
surf=m['led'].node_tree.nodes['Principled BSDF']
for link in list(surf.inputs['Emission Color'].links): m['led'].node_tree.links.remove(link)
surf.inputs['Emission Color'].default_value=(.015,1,.056,1)
surf.inputs['Emission Strength'].default_value=1.0
for obj in list(sc.objects):
    if obj.type not in ('MESH','CURVE','FONT') or obj.active_material==m['bg']:
        bpy.data.objects.remove(obj,do_unlink=True)
bpy.ops.object.select_all(action='SELECT')
bpy.context.view_layer.objects.active=next(o for o in sc.objects if o.type=='MESH')
bpy.ops.object.convert(target='MESH')
bpy.context.view_layer.update()
center=Matrix.Scale(.001,4) @ Matrix.Translation((-132,137,0))
for obj in list(sc.objects):
    assert obj.parent is None, obj.name
    obj.matrix_world=center @ obj.matrix_world.copy()
bpy.context.view_layer.update()
for label in ('J2','J3','J4','U40','U41','U24','J1'):
    pair=[ob for ob in sc.objects if ob.name==label or ob.name.startswith(label+' ')]
    assert len(pair)
    print(label,pair[0].name,pair[0].matrix_world.translation,flush=True)
bpy.ops.export_scene.gltf(filepath=str(work/'assembled.glb'),export_format='GLB',export_cameras=False,export_lights=False,export_extras=False,export_yup=True, export_texcoords=False, export_normals=True, export_materials='EXPORT', export_animations=False)
