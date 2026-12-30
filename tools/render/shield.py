"""Display-only Laird BMI-S-203-F and removable BMI-S-203-C, in PCB mm.

The 2020-07-14 BMI-S-203-SALES drawing gives the frame, foot lengths,
notch depth and material dimensions. Bridge shape, snap embosses and
cover perforations are illustrated from the undimensioned views.
"""
from math import asin, cos, pi, sin
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

CX, CY = 144.0, -118.84
R, HEIGHT, GAUGE = 26.21/2, 5.08, .2


def _part(name, coords, faces, mat, bevel=.02):
    mesh = bpy.data.meshes.new('SH1 ' + name)
    mesh.from_pydata([(CX + x, CY + y, z) for x, y, z in coords], [], faces)
    mesh.materials.append(mat)
    mesh.update()
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.collection.objects.link(obj)
    if bevel:
        mod = obj.modifiers.new('Fold highlights','BEVEL')
        mod.width, mod.segments = bevel, 3
        mod.limit_method = 'ANGLE'
        mod.harden_normals = True
    return obj


def _turn(x,y,i):
    return ((x,y),(-y,x),(-x,-y),(y,-x))[i]


def _plate(name, loops, z, thick, mat, side=None):
    # Counterclockwise silhouette, clockwise punched holes. The side
    # coordinate system runs along the wall, up, then towards -Y.
    rings = [[Vector((x,y,0)) for x,y in loop] for loop in loops]
    points = [v for loop in loops for v in loop]
    n = len(points)
    faces = []
    for a,b,c in tessellate_polygon(rings):
        (x,y),(u,v),(s,t) = points[a],points[b],points[c]
        if (u-x)*(t-y)<(s-x)*(v-y):
            b,c = c,b
        faces.extend([(a+n,b+n,c+n),(c,b,a)])
    offset = 0
    for loop in loops:
        for j in range(len(loop)):
            a,b = offset+j, offset+(j+1)%len(loop)
            faces.append((a,b,b+n,a+n))
        offset += len(loop)
    verts = []
    for depth in (z,z+thick):
        for x,y in points:
            if side is None:
                verts.append((x,y,depth))
            else:
                verts.append((*_turn(x,-depth,side),y))
    return _part(name, verts, faces,mat, min(.04, thick/4))


def _square(r,clip):
    return [_turn(x,-r,i) for i in range(4) for x in (-r+clip,r-clip)]


def _stud(side,x,z,m):
    coords, faces = [], []
    for j in range(5):
        a=j*pi/10
        radius=.44*cos(a)
        extension=.16*sin(a)
        for k in range(16):
            b=k*pi/8
            coords.append((*_turn(x+radius*cos(b),-R-extension,side),z+radius*sin(b)))
            if j:
                p = 16*j+k
                q = 16*j+(k+1)%16
                faces.append((p-16,q-16,q,p))
    faces.append(tuple(range(64,80)))
    obj = _part("frame detent",coords,faces,m['tin'],0)
    for p in obj.data.polygons:
        p.use_smooth = True


def shield(m):
    # Metal between the four apertures is the integral pick-and-place bridge.
    lip = R-.95
    angle = asin(.5/3.0)
    aperture = [(lip-2,lip),(lip,lip-2),(lip,.95),(lip-.45,.5)]
    for j in range(17):
        a = angle + j*(pi/2-2*angle)/16
        aperture.append((3*cos(a),3*sin(a)))
    aperture.extend([(.5,lip-.45),(.95,lip)])
    loops = [_square(R,.22)]
    loops.extend([_turn(x,y,i) for x,y in aperture] for i in range(4))
    _plate("frame pickup",loops,HEIGHT-GAUGE,GAUGE,m['tin'])
    # Each folded wall starts with a corner foot, then four 3 mm windows.
    wall = [(-R+.22,0)]
    for s in (-R+2.61,-4.5,1.5,R-5.61):
        wall.extend([(s,0),(s,.5),(s+3,.5),(s+3,0)])
    wall.extend([(R-.22,0),(R-.22,HEIGHT-GAUGE),(-R+.22,HEIGHT-GAUGE)])
    for i in range(4):
        _plate("frame wall",[wall],R-GAUGE,GAUGE,m['tin'],i)
        for x in (-9,0,9):
            _stud(i,x,4.36,m)


def lid(m):
    # The cover is separate from the fitted frame in the parts list.
    outer = 13.40
    t, top = .13, 5.21
    loops = [_square(outer,.24)]
    for i in range(-3,4):
        for j in range(-3,4):
            if max(abs(i),abs(j))<=1:
                continue
            loops.append([(i*3.55+.72*cos(k*pi/12), j*3.55-.72*sin(k*pi/12))
                          for k in range(24)])
    _plate("removable cover",loops,HEIGHT,t,m['tin'])
    wall=[(-outer+.16,top-2),(outer-.16,top-2),(outer-.16,HEIGHT),(-outer+.16,HEIGHT)]
    slots = []
    for x in (-9,0,9):
        slots.append([(x-1.1,4.0),(x-1.1,4.67),(x+1.1,4.67),(x+1.1,4.0)])
    for i in range(4):
        _plate("cover skirt",[wall,*slots],outer-t,t,m['tin'],i)
