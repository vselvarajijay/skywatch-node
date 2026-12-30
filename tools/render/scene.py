"""Render the current board in Blender 5.1, with its status LEDs lit.

Run from the repository root after `make audit` and a GLB export of the board (see README.md):

    blender --background --factory-startup --python-exit-code 1 \\
        --python <pages>/tools/render/scene.py -- --out build/site-render [--draft] [--views top,angle] [--glb]

Placement, pads and outlines come from the KiCad files. Solder, finishes, lettering, lit LEDs and
some part bodies are illustrative. The cable between J5 and U41 is left out.
"""
import argparse, bpy, math, csv, json, sys
from mathutils import Matrix, Vector
from pathlib import Path
root=Path.cwd()
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,default=root/'build/site-render')
parser.add_argument('--draft',action='store_true')
parser.add_argument('--views',default='assembled,angle,frontend,leds')
parser.add_argument('--glb',action='store_true')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
work=args.out.resolve()
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
draft=args.draft
def mat(name, c, metallic, rough):
    material=bpy.data.materials.new(name)
    material.use_nodes=True
    node=material.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value=(*c,1)
    node.inputs['Metallic'].default_value=metallic
    node.inputs['Roughness'].default_value=rough
    if name in ('mask','black','pcb'):
        node.inputs['Specular IOR Level'].default_value=.145
    return material
m={k:mat(k,*p) for k,p in {
 'gold':((.96,.50,.085),.88,.255),'silver':((.53,.55,.59),.88,.39),
 'steel':((.45,.47,.49),.8,.31),'tin':((.61,.64,.69),.96,.217),
 'mask':((.004,.005,.007),.02,.5),'pcb':((.022,.024,.027),.12,.53),
 'green':((.011,.09,.047),.12,.37),'black':((.012,.013,.014),0,.55),
 'white':((.91,.94,.96),0,.43),'ink':((.035,.039,.042),.09,.52),
 'ceramic':((.46,.29,.158),.07,.38), 'ferrite':((.071,.078,.084),.2,.51),
 'led':((.86,.875,.65),.07,.27),'bg':((.52,.555,.59),.0,.69)
}.items()}
bpy.ops.import_scene.gltf(filepath=str(work/'board.glb'))
bpy.context.view_layer.update()
bom={v for row in csv.DictReader(open(root/"hardware/parts-list.csv"))for v in row['Places'].split()}
geometry=json.load(open(root/'build/audit/geometry.json'))
G={'footprints':{ref:[[x,y],angle,value] for ref,(x,y,angle,value) in geometry['parts'].items()},
   'pads':[(*pin.split('.',1),net,layer,point,shape) for layer,net,pin,point,shape in geometry['pads']]}
pts={}; models=set()
for ob in list(sc.objects):
    if ob.type!='MESH':continue
    name=ob.name
    ob.matrix_world=Matrix.Translation((0,0,-1.556)) @ Matrix.Scale(1000,4) @ ob.matrix_world.copy()
    if name not in bom:
        ob.data.materials.clear()
        layer=ob.data.name.split('_')[-1].split('.')[0]
        ob.data.materials.append(m[{'PCB':'pcb','pad':'gold','copper':'gold','via':'gold','soldermask':'mask','silkscreen':'white'}[layer]])
        continue
    models.add(name)
    mesh=ob.data
    keys=list(m)
    mesh.materials.clear()
    for matl in m.values():mesh.materials.append(matl)
    for f in mesh.polygons:
        x,y,z=f.center*1000
        a,b=abs(x),abs(y)
        col='silver'
        if name in ['J2','J3','J4']:
            col='gold'
            if x>9 and 0.36<math.hypot(y,z-.5)<1.98:col='white'
        elif name=='J5':
            col='gold' if z>.45 or z<.22 else 'white'
        elif name=='U40':
            if z<.81: col='gold' if (a>8.53 and y<5.8 or y<-12.3) and f.area<0.0000016 else 'mask'
            elif y>6.5: col='gold'
        elif name.startswith('U'):
            body={'U7':1.95,'U8':1.5,'U20':.80,'U3':.8,'U43':.8,'U47':.8}.get(name,.63)
            if a<body and z>.07:col='black'
        elif name in ['D31','D32','D33','D34']:
            col='led' if z>.23 else 'white' if a<.48 else 'tin'
        elif name=='FL4':col='tin' if a>1.22 or (b>.72 and a<.55) else 'ceramic'
        elif name.startswith('D'):col='black' if z>.16 or a<.26 else 'tin'
        elif name=='Y1':col='silver' if z>.38 else 'black' if z>.08 else 'gold'
        elif name.startswith('C'):col='ceramic' if a<(.69 if '0805' in mesh.name else .51) else 'tin'
        elif name.startswith('R'):col='black' if a<.56 and z>.3 else 'white' if a<.56 else 'tin'
        else:col='ferrite' if a<(.85 if name=='L33' else .53) else 'tin'
        f.material_index=keys.index(col)
bpy.context.view_layer.update()
def label(text,xy,z,size,angle=0):
    curve=bpy.data.curves.new(text,'FONT')
    curve.body=text
    curve.align_x='CENTER'
    curve.align_y='CENTER'
    curve.size=size
    curve.extrude=.001
    curve.materials.append(m['ink'])
    ob=bpy.data.objects.new(text,curve)
    sc.collection.objects.link(ob)
    ob.location=(*xy,z)
    ob.rotation_euler.z=math.radians(angle)
label('ESPRESSIF',(109.9,-176.2),3.105,1.33,180)
label('ESP32-S3',(109.9,-172.76),3.105,2.11,180)
label('WROOM-1',(109.9,-170.33),3.105,1.43,180)
label('N16R8',(109.9,-164.7),3.105,1.27,180)
# Construct a smooth, concave solder fillet on the exposed area of each terminal.
verts=[];faces=[]
def fillet(cx,cy,w,h,vx,vy,peak):
    start=len(verts)
    steps=20
    for t in [0,.08,.21,.44,.69,.9,1]:
        a=w*.475*(1-.21*t-.19*abs(vx)*t)
        b=h*.475*(1-.21*t-.19*abs(vy)*t)
        x=cx+vx*w*.17*t
        y=cy+vy*h*.17*t
        for j in range(steps):
            u=math.tau*j/steps
            def rounded(s):return math.copysign(abs(s)**.29,s)
            verts.append((x+a*rounded(math.cos(u)),y+b*rounded(math.sin(u)),-.046+(.053+peak*(t**2.5))*min(1,t*12.5)))
    for row in range(6):
        for j in range(steps):
            a=start+row*steps+j
            b=start+row*steps+(j+1)%steps
            faces.append((a,b,b+steps,a+steps))
    faces.append(tuple(start+6*steps+j for j in range(steps)))
seen=set();joined=set()
for ref,pin,net,layer,p,polys in G['pads']:
    if layer!='F.Cu' or ref not in bom or tuple(p) in seen:continue
    seen.add(tuple(p));joined.add(ref)
    cx,cy=p[0],-p[1]
    w,h=[max(a)-min(a)for a in zip(*polys[0])]
    bx,by=G['footprints'][ref][0]
    dx,dy=bx-cx,-by-cy
    if ref=='U24' or ref in ('U40','U41') and max(w,h)>2.8:continue
    if ref=='SH1':
        vx=vy=0; peak=.205
    elif ref in ('J2','J3','J4'):
        vx=vy=0;peak=.175
    elif ref=='J1':
        vx=vy=0;peak=.125 if pin=='S1' else .056
    elif ref in ('U40','U41'):
        vx=math.copysign(1,dx) if w>h else 0
        vy=math.copysign(1,dy) if h>w else 0
        vx*=-.23;vy*=-.23;peak=.425
    else:
        if ref.startswith('U') and abs(w-h)>.1: axis=w>h
        else:axis=abs(dx)>abs(dy)
        vx=math.copysign(1,dx) if axis else 0
        vy=math.copysign(1,dy) if not axis else 0
        peak=min(.235,min(w,h)*.224)
    fillet(cx,cy,w,h,vx,vy,peak)
mesh=bpy.data.meshes.new('Visible joints')
mesh.from_pydata(verts,[],faces)
mesh.materials.append(m['tin'])
for f in mesh.polygons:f.use_smooth=len(f.vertices)==4
mesh.update()
sc.collection.objects.link(bpy.data.objects.new('Illustrative solder',mesh))
assert joined==bom,(joined-bom,bom-joined)
print('Host connectivity and parts',len(bom),len(models),len(joined),'missing bodies',sorted(bom-models),flush=True)
from modules import modules
from shield import shield
modules(m);shield(m)
from extras import extras
extras(m)
allnames={o.name for o in sc.objects if o.type=='MESH'}
represented = {r for r in bom if r in allnames or any(n.startswith(r+' ') for n in allnames)}
print('BOM to rendered bodies',len(represented),'missing', sorted(bom-represented),flush=True)
if not draft:assert bom==represented
# All board-space values in mm.
target=Vector((132,-135,0))
def light(delta,power,x,y,color):
    lamp=bpy.data.lights.new('Softbox','AREA')
    lamp.shape='RECTANGLE'
    lamp.energy=power*10000
    lamp.size=x;lamp.size_y=y
    lamp.color=color
    item=bpy.data.objects.new('Studio',lamp)
    sc.collection.objects.link(item)
    item.location=target+Vector(delta)
    item.rotation_euler=(-Vector(delta)).to_track_quat('-Z','Y').to_euler()
light((-87,-75,132),38,100,71,(1,.95,.9))
light((98,30,108),26,39,150,(.81,.9,1))
light((-45,119,92),48,133,28,(1,.99,.94))
light((40,-45,165),12,95,85,(.94,.97,1))
world=bpy.data.worlds.new('Daylight');world.use_nodes=True
world.node_tree.nodes['Background'].inputs['Strength'].default_value=.45
world.node_tree.nodes['Background'].inputs['Color'].default_value=(.82,.88,1,1)
sc.world=world
bpy.ops.mesh.primitive_plane_add(size=3200,location=(132,-135,-2.685))
bpy.context.object.data.materials.append(m['bg'])
cam=bpy.data.cameras.new('Camera')
sc.camera=bpy.data.objects.new('Camera',cam)
sc.collection.objects.link(sc.camera)
sc.render.engine='CYCLES'
sc.cycles.use_denoising=True
sc.cycles.samples=4 if draft else 32
sc.cycles.max_bounces=6
sc.render.resolution_percentage=34 if draft else 100
sc.render.image_settings.file_format='JPEG'
sc.render.image_settings.quality=97
sc.render.image_settings.color_mode='RGB'
sc.render.image_settings.compression=18
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.64
exec((here/'leds.py').read_text())
VIEWS={ # name: size, camera, focus, millimetres across (flat) or lens (perspective)
 'assembled':((3200,2400),(132,-135.3,250),(132,-135.3,0),115.5,None),
 'angle':((3200,2400),(189,-252,214),(131,-140.5,0),None,62),
 'frontend':((3200,2400),(90,-178,80),(115,-113,0),None,66),
 'leds':((3200,2400),(158,-226,48),(140,-166,0),None,85),
}
def render(view):
    size,loc,focus,zoom,lens=VIEWS[view]
    sc.render.resolution_x,sc.render.resolution_y=size
    sc.cycles.samples=6 if draft else 40
    sc.camera.location=Vector(loc)
    sc.camera.rotation_euler=(Vector(focus)-Vector(loc)).to_track_quat('-Z','Y').to_euler()
    if zoom:
        cam.type='ORTHO';cam.ortho_scale=zoom
        sc.camera.rotation_euler.rotate_axis('Z',-math.pi/2)
    else:
        cam.type='PERSP';cam.lens=lens
        # Only the LEDs may glow. At an angle the gold connectors reflect the lamps.
        gl.inputs['Threshold'].default_value=26
        surface.inputs['Emission Strength'].default_value=85
        for ref in diodes:bpy.data.objects[ref+' lens'].data.energy=700
    sc.render.filepath=str(work/(('draft-' if draft else '')+view+'.jpg'))
    bpy.ops.render.render(write_still=True)
for view in filter(None,args.views.split(',')):render(view)
if args.glb:exec((here/'export_glb.py').read_text())
