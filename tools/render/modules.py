"""Visual-only module bodies in mm above the host board.

Espressif ESP32-C5-WROOM-1/1U v1.3 Figs 10-2, 10-3, 11-2.
ADSBee m1421 Dec 14 2026, cover and section 2.1.
Outline, contact layout, can envelope and socket from the vendor drawings.
Finish, lettering, stamped rims and solder thickness are illustrative.
"""
import math
import bpy

pi = math.pi

def modules(m):
    def new(name, verts, faces, mat, bevel=0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        mesh.materials.append(m[mat])
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        if bevel:
            mod = ob.modifiers.new("Formed edges", "BEVEL")
            mod.width, mod.segments = bevel, 4
            mod.harden_normals = True
            ob.modifiers.new("Normals", "WEIGHTED_NORMAL")
        return ob

    def slab(name, poly, z0, z1, mat, bevel=0):
        area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))
        if area < 0: poly = poly[::-1]
        n=len(poly)
        v=[(x,y,z) for z in (z0,z1) for x,y in poly]
        f=[tuple(reversed(range(n))),tuple(range(n,n*2))]
        f += [(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
        return new(name,v,f,mat,bevel)

    def box(name,x,y,z0,z1,w,h,mat,bevel=0):
        return slab(name, [(x+i*w/2,y+j*h/2) for i,j in ((-1,-1),(1,-1),(1,1),(-1,1))], z0,z1,mat,bevel)

    def ellipse(x,y,a,b,start=0,end=2*pi,n=40):
        return [(x+a*math.cos(start+(end-start)*i/n), y+b*math.sin(start+(end-start)*i/n)) for i in range(n+1)]

    def dot(name,x,y,z0,z1,r,mat):
        return slab(name,ellipse(x,y,r,r)[:-1],z0,z1,mat)

    def label(name,s,x,y,z,size,mat,angle=0):
        curve = bpy.data.curves.new(name, "FONT")
        curve.body=s
        curve.align_x,curve.align_y="CENTER","CENTER"
        curve.size=size
        curve.resolution_u=5
        curve.offset=size*.012
        curve.materials.append(m[mat])
        ob=bpy.data.objects.new(name,curve)
        ob.location=(x,y,z)
        ob.rotation_euler.z=angle
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def stroke(name,points,z,width,mat):
        curve = bpy.data.curves.new(name, "CURVE")
        curve.dimensions="3D"
        curve.bevel_depth=width*.5
        curve.bevel_resolution=2
        sp=curve.splines.new('POLY')
        sp.points.add(len(points)-1)
        for p,(x,y) in zip(sp.points,points):
            p.co=(x,y,z,1)
        curve.materials.append(m[mat])
        ob=bpy.data.objects.new(name,curve)
        bpy.context.scene.collection.objects.link(ob)

    # U41. Each gold contact has a semicircular edge recess with plated wall.
    side= [(-101.49-i*1.27) for i in range(14)]
    north=[124.1,122.83,121.56]
    outline=[(111.1,-121),(129.1,-121)]
    def cast(x,y,theta):
        def point(u,v):
            return (x + math.cos(theta)*u - math.sin(theta)*v, y + math.sin(theta)*u + math.cos(theta)*v)
        def arc(r):
            return [point(r*math.cos(a),r*math.sin(a)) for a in [pi-i*pi/16 for i in range(17)]]
        outline.extend(arc(.275))
        outer=[point(-.45,0),point(-.45,.45),point(.45,.45),point(.45,0)]
        slab("U41 contact",outer+arc(.275)[::-1],.888,.907,"gold")
        slab("U41 recess",arc(.275)+arc(.26)[::-1],.09,.898,"gold")
        slab("U41 termination",[point(-.45,0),point(-.45,.85),point(.45,.85),point(.45,0)]+arc(.275)[::-1],.065,.092,"gold")
    for y in side[::-1]: cast(129.1,y,pi/2)
    outline.append((129.1,-99.8))
    for x in north: cast(x,-99.8,pi)
    outline.append((111.1,-99.8))
    for y in side: cast(111.1,y,-pi/2)
    slab("U41",outline,.09,.89,"mask")
    can=[(112.2,-120.5),(128,-120.5),(128,-104.6),(123.3,-104.6),(123.3,-100.9),(112.2,-100.9)]
    slab("U41 shield seat",can,.89,1.13,"steel",.055)
    slab("U41 shield",can,1.065,3.39,"silver",.21)
    # Espressif identification, deliberately without invented serial numbers or regulatory marks.
    dot("U41 fiducial",112.8,-119.9,3.391,3.396,.24,"ink")
    label("U41 manufacturer","ESPRESSIF",117.5,-103.25,3.404,1.39,"ink")
    label("U41 series","ESP32-C5",120.1,-108.9,3.404,2.37,"ink")
    label("U41 family","WROOM-1U",120.1,-111.25,3.404,1.47,"ink")
    label("U41 variant","N8R8",120.1,-117.8,3.404,1.24,"ink")
    # U.FL compatible connector. The center is 3 mm from the right, 2.38 mm from the top.
    x,y=126.1,-102.18
    box("U41 connector",x,y,.898,1.28,2.6,2.6,"white",.1)
    for s in (-1,1):
        box("U41 ground",x,y+s*1.28,.91,1.14,1.8,.44,"gold",.038)
        box("U41 foot",x+s*1.355,y,.905,1.105,.39,.6,"gold",.021)
    dot("U41 shield barrel",x,y,1.21,2.14,1,"gold")
    dot("U41 dielectric",x,y,2.141,2.145,.80,"white")
    dot("U41 contact pin",x,y,2.145,2.161,.25,"gold")
    for z,r in [(1.45,1),(2.07,.97)]:
        stroke("U41 socket rim",ellipse(x,y,r,r),z,.115,"gold")

    # U24. Unlike U41 this is an LGA. The contact pads are inset and hidden below its body.
    cx,cy=122.3,-134.5
    box("U24",cx,cy,.09,.89,14.5,23.5,"mask",.06)
    for x in (cx+6.25,cx-6.25):
        for i in range(18):
            box("U24 LGA",x,cy-10.795+i*1.27,.06,.092,1.2,.8,"gold")
    box("U24 shield frame",cx,cy,.89,1.34,13.91,22.89,"steel",.115)
    box("U24 shield lip",cx,cy,1.225,1.39,14.13,23.1,"tin",.055)
    box("U24 formed shield",cx,cy,1.33,2.79,14.04,23.05,"silver",.36)
    # Top artwork is rotated 180 degrees with pin 1 at the southeast corner.
    label("U24 series","ADSBee",cx+2.94,cy-3.7,2.805,1.65,"ink",pi)
    label("U24 code","m1421",cx-1.58,cy-1.65,2.805,2.96,"ink",pi)
    label("U24 maker","pantsforbirds.com",cx,cy+9.73,2.805,1.22,"ink",pi)
    slab("U24 orientation",[(cx+5.98,cy-10.55),(cx+4.36,cy-10.55),(cx+5.98,cy-8.93)],2.793,2.801,"ink")
    # Stylized laser-etched bee, no custom serial markings.
    def bee(points, width=.125):
        stroke("U24 mark",[(cx-x,cy-7.21-y)for x,y in points],2.801,width,"ink")
    bee(ellipse(-1.42,-.48,2.76,1.7))
    bee(ellipse(-2.72,-.41,1.44,1.53))
    for a in (-1.78,-.65,.32):
        bee(ellipse(a,-.47,.82,1.67,-1.13,1.13,22),.30)
    bee([(-2.18,1),(-1.13,2.54),(-.22,3.02),(1.37,3.08),(2.24,2.74),(2.32,2.26),(1.65,1.53),(.8,1.26),(-.5,1.15)])
    bee([(-3.2,.99),(-4.45,1.62),(-5.53,1.45)])
    bee([(-3.55,.51),(-4.65,.86),(-5.55,.5)])
    dot("U24 bee eye",cx+3.23,cy-7.06,2.796,2.815,.259,"ink")
    for k in (0,1,2):
        for a,b in ellipse(1.74,-.21,1.44+k*.95,1.05+k*.76,-1.7,1.28,8+k*3):
            dot("U24 mark",cx-a,cy-7.21-b,2.795,2.81,.10,"ink")
