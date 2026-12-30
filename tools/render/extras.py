"""Render-only component envelopes. Local features and finishes are illustrative.
Placement, pin 1 and contacts from the saved Rev D PCB and F.Fab layers.
HRO TYPE-C-31-M-12, XKB TS-1187A-B-A-B, ECS-96SMF, TA0970A,
TA0689A, ADL5350 CP-8-23, Mini-Circuits WW107 and SOT-523.
"""
import math
import bpy


def extras(m):
    collection = bpy.context.scene.collection
    tau = math.tau

    def mesh(name, mat, v, faces, edge=.025):
        data = bpy.data.meshes.new(name)
        data.from_pydata(v, [], faces)
        data.update()
        data.materials.append(m[mat])
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        if edge:
            mod = obj.modifiers.new("Edge finish", "BEVEL")
            mod.width, mod.segments = edge, 3
            mod.limit_method = "ANGLE"
            mod.harden_normals = True
            obj.modifiers.new("Normals", "WEIGHTED_NORMAL")
        return obj

    def prism(name, mat, xy, z0, z1, edge=.025, mapping=lambda x,y,z: (x,y,z)):
        n=len(xy)
        points=[mapping(x,y,z) for z in (z0,z1) for x,y in xy]
        faces=[tuple(reversed(range(n))),tuple(range(n,2*n))]
        faces.extend((i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n))
        return mesh(name,mat,points,faces,edge)

    def rect(name,mat,x,y,z,w,h,d,edge=.025):
        return prism(name,mat,[(x+w*a*.5,y+h*b*.5) for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))],z,z+d,edge)

    def roundpart(name,mat,x,y,z,r,d,edge=.025):
        ring=[(x+r*math.cos(i*tau/56),y+r*math.sin(i*tau/56)) for i in range(56)]
        return prism(name,mat,ring,z,z+d,edge)

    def octagon(name,mat,x,y,z,size,cut,d,edge):
        a=size/2
        b=a-cut
        return prism(name,mat,[(x+dx,y+dy) for dx,dy in [(-b,-a),(b,-a),(a,-b),(a,b),(b,a),(-b,a),(-a,b),(-a,-b)]],z,z+d,edge)

    # One continuous USB shell with a true opening. The two capsule ends are
    # joined along y. All dimensions in mm, external face pointing towards +X.
    y,z=-165.60,1.65
    def capsule(radius):
        return [(y+side*2.89+radius*math.cos(tau*(i/48-.25+turn)),
                 z+radius*math.sin(tau*(i/48-.25+turn)))
                for side,turn in ((1,0),(-1,.5)) for i in range(25)]
    outer,inner=capsule(1.58),capsule(1.35)
    n=len(outer)
    vertices=[(a,b,c) for ring in (outer,inner) for a in (156.95,164.30) for b,c in ring]
    faces=[]
    for i in range(n):
        j=(i+1)%n
        faces.extend([(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),
                      (n+i,n+j,3*n+j,3*n+i),(i,2*n+i,2*n+j,j)])
    mesh("J1","steel",vertices,faces,.035)
    prism("J1.retainer","black",inner,156.90,158.0,.02,lambda y,z,x:(x,y,z))
    rect("J1.tongue","black",160.44,y,z-.31,5.3,6.65,.62,.135)
    for side in (-1,1):
        for pos in (.25,.75,1.25,2.75):
            for face in (-1,1):
                rect("J1.contact","gold",161.3,y+side*pos,z+.31*face-.021,3.05,.21,.042,.016)
        for offset,width in ((.25,.22),(.75,.22),(1.25,.22),(1.75,.22),(2.45,.48),(3.25,.48)):
            rect("J1.pin","tin",156.61,y+offset*side,.055,1.10,width,.14,.03)
        for x,w in ((157.47,1.36),(161.65,.98)):
            rect("J1.anchor","tin",x,y+side*4.32,-1.45,w,.22,3.0,.045)
        for x in (158.65,161.98):
            rect("J1.spring","black",x,y+side*1.88,3.23,.88,.48,.009,.003)
            rect("J1.spring-tab","silver",x-.06,y+side*1.88,3.235,.70,.27,.018,.007)

    for name,x,y in (("SW1",104.60,-157.60),("SW2",125,-167.50)):
        octagon(name,"black",x,y,.10,5.1,1.08,.76,.08)
        octagon(name+".plate","silver",x,y,.84,4.80,1.00,.17,.035)
        roundpart(name+".collar","steel",x,y,.99,1.69,.075,.032)
        roundpart(name+".rim","black",x,y,1.05,1.35,.052,.02)
        roundpart(name+".button","gold",x,y,1.07,1.02,.48,.095)
        for a in (-1,1):
            for b in (-1,1):
                rect(name+".lead","tin",x+2.65*a,y+1.875*b,.06,1.12,.52,.14,.03)
                roundpart(name+".stake","black",x+1.60*a,y+1.60*b,.975,.24,.115,.035)

    # Ceramic filter packages with peripheral contacts and welded metal lids.
    for ref,x,y,w,h,height,pitch in (("FL1",153.08,-126.79,5,7,1.35,1.27),
                                   ("FL2",108.95,-134.4,3.8,3.8,1.39,1.27),
                                   ("FL3",108.95,-130.25,3,3,1.37,1.19)):
        rect(ref,"ceramic",x,y,.08,w,h,height-.24,.095)
        for a in (-1,1):
            for b in (-1,0,1):
                if ref=="FL1" and b:
                    rect(ref+".pin","gold",x+pitch*a,y+3.11*b,.06,1.04,.84,.34,.025)
                else:
                    rect(ref+".pin","gold",x+(w/2-.31)*a,y+pitch*b,.06,.68,.91 if ref=="FL1" else .46,.34,.025)
        rect(ref+".rim","steel",x,y,height-.16,w-.14,h-.14,.13,.05)
        rect(ref+".lid","silver",x,y,height-.035,w-.42,h-.42,.10,.045)
        a=1 if ref=="FL1" else -1
        roundpart(ref+".index","ink",x+a*(w/2-.55),y-a*(h/2-.55),height+.065,.135,.009,.003)

    x,y=141.7,-127.14
    rect("U5","black",x,y,.09,2,3,.73,.07)
    for a in (-1,1):
        for dy in (-.75,-.25,.25,.75):
            rect("U5.pin","tin",x+.87*a,y+dy,.05,.36,.23,.18,.015)
    roundpart("U5.index","ink",x-.63,y+1.10,.82,.14,.008,.003)

    def formed(name,x,y,angle,start,end,width,rise,t):
        # Extrude a bent lead along its breadth. Positive radial axis outward.
        curve=[(start,rise),(start+.16,rise),(start+.42,.06),(end,.06),
               (end,.06+t),(start+.50,.06+t),(start+.24,rise+t),(start,rise+t)]
        c,s=math.cos(angle),math.sin(angle)
        prism(name,"tin",curve,-width/2,width/2,.025,lambda r,z,b:(x+c*r+s*b,y+s*r-c*b,z))

    x,y=153,-116.24
    roundpart("U6","black",x,y,.12,1.08,1.46,.13)
    for i in range(4):
        formed("U6.pin",x,y,i*tau/4,.90,2.54 if i==2 else 2.34,.51,.66,.18)
    roundpart("U6.index","white",x-.62,y,1.58,.135,.008,.003)

    x,y=149.9,-111.86
    rect("D5","black",x,y,.12,.8,1.6,.69,.075)
    for dy,direction in ((-.5,1),(.5,1),(0,-1)):
        rect("D5.pin","tin",x+direction*.53,y+dy,.055,.47,.23,.115,.025)
        rect("D5.bend","tin",x+direction*.42,y+dy,.09,.17,.23,.27,.025)
    roundpart("D5.index","ink",x+.16,y-.55,.81,.075,.008,.002)
