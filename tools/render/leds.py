# Show one moment with system healthy, a phone connected and both recent traffic flags on.
diodes=['D31','D32','D33','D34']
assert all(G['footprints'][key][2].endswith('green') for key in diodes)
for key in diodes:
    ledob=bpy.data.objects[key]
    assert sum(ledob.data.materials[face.material_index]==m['led'] for face in ledob.data.polygons)>0
tree=m['led'].node_tree
surface=tree.nodes['Principled BSDF']
surface.inputs['Base Color'].default_value=(.014,.3,.008,1)
coords=tree.nodes.new('ShaderNodeTexCoord')
distance=tree.nodes.new('ShaderNodeVectorMath')
distance.operation='DISTANCE'
distance.inputs[1].default_value=(.5,.5,1)
tree.links.new(coords.outputs['Generated'],distance.inputs[0])
ramp=tree.nodes.new('ShaderNodeValToRGB')
r=ramp.color_ramp
r.elements[0].color=(.012,1,.04,1)
r.elements[1].position=.56
r.elements[1].color=(.0002,.060,.0006,1)
r.elements.new(.34).color=(.001,.34,.006,1)
r.interpolation='EASE'
tree.links.new(distance.outputs['Value'],ramp.inputs['Fac'])
tree.links.new(ramp.outputs['Color'],surface.inputs['Emission Color'])
surface.inputs['Emission Strength'].default_value=31
    # Light falling on the mask and adjacent pads from the translucent package.
for ref in diodes:
    x,y=G['footprints'][ref][0]
    lamp=bpy.data.lights.new(ref+' local light','POINT')
    lamp.color=(.008,1,.065); lamp.shadow_soft_size=.64;lamp.energy=360
    item=bpy.data.objects.new(ref+' lens',lamp)
    item.location=(x,-y,1.24)
    sc.collection.objects.link(item)
# Lens glow and soft scattering limited to very bright emitters.
comp=bpy.data.node_groups.new('Indicator glow','CompositorNodeTree')
sc.compositing_node_group=comp
comp.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
out=comp.nodes.new('NodeGroupOutput')
rl=comp.nodes.new('CompositorNodeRLayers')
gl=comp.nodes.new('CompositorNodeGlare')
gl.inputs['Type'].default_value='Bloom'
gl.inputs['Quality'].default_value='High'
gl.inputs['Threshold'].default_value=5.0
gl.inputs['Size'].default_value=.28
gl.inputs['Strength'].default_value=2.15
gl.inputs['Saturation'].default_value=1.1
comp.links.new(rl.outputs['Image'],gl.inputs['Image'])
comp.links.new(gl.outputs['Image'],out.inputs['Image'])
