"""R11: pedestrian landings and court access in the campus coordinate system."""
import math
import random

from kb_common import box_between, MeshBuilder
from kb_nature import add_blob

# Dimensions are fitted to the local court slab, its cross aisles and grade.
GATES = (2.0, 57.25, 119.0)
HALF_GATE = 1.55


def bridge_landing(mesh, mats, anchor, axis, top, foot, steps):
    """Long axis follows the route. Each tread spans both sides of the centreline."""
    x, y = anchor
    ux, uy = axis
    angle = math.atan2(uy, ux)
    flat = 1.36 if steps else 4.55
    going = .39

    def at(s, offset, z):
        return x + ux*s - uy*offset, y + uy*s + ux*offset, z

    def slab(a, b, z):
        cx, cy, _ = at((a+b)*.5, 0, z)
        low = min(top, foot)-1.55
        mesh.box(cx, cy, low, b-a, 5.10, z-low, mats["granite_light"], rot_z=angle)

    slab(0, flat, top)
    for i in range(steps):
        a = flat + i*going
        z = top + (foot-top)*(i+1)/steps
        slab(a, a+going, z)
        box_between(mesh, at(a+going-.043,-2.46,z+.006), at(a+going-.043,2.46,z+.006),
                    .049,.012,mats["metal_dark"])
    edge = flat + steps*going
    for side in (-2.46,2.46):
        for s in (0,flat/2):
            box_between(mesh,at(s,side,top-.14),at(s,side,top+1.04),.064,.064,mats["steel_white"])
        stations = [(0,top), (flat,top)]
        if steps:
            stations.append((edge,foot))
        for (a,za),(b,zb) in zip(stations,stations[1:]):
            for height in (.53,1.02):
                box_between(mesh,at(a,side,za+height),at(b,side,zb+height),
                            .065,.065,mats["steel_white"])
        for i in range(steps+1):
            s = flat + i*going
            z = top+(foot-top)*i/max(1,steps)
            box_between(mesh, at(s,side,z-.22), at(s,side,z+1.04),
                        .064,.064,mats["steel_white"])


def basket(mesh, mats, x, baseline, side, surface):
    """Pole behind baseline, board in court and a supported, open hoop."""
    pole_y = baseline + side*.95
    board_y = baseline - side*1.20
    hoop_y = board_y - side*.39
    mesh.box(x,pole_y,surface-.12,.18,.18,3.57,mats["metal_dark"])
    mesh.box(x,pole_y,surface-.12,.34,.34,1.54,mats["court_blue"])
    box_between(mesh,(x,pole_y,surface+3.39),(x,board_y,surface+3.39),
                .12,.13,mats["metal_dark"])
    box_between(mesh,(x,pole_y,surface+2.05),(x,board_y+side*.32,surface+3.33),
                .087,.087,mats["metal_dark"])
    mesh.box(x,board_y,surface+2.90,1.8,.063,1.05,mats["white"])
    for w,h,z,th in ((1.76,1.01,3.425,.036),(.59,.45,3.275,.038)):
        for s in (-1,1):
            mesh.box(x+s*(w-th)/2,board_y-side*.039,surface+z-h/2,th,.015,h,mats["metal_dark"])
            mesh.box(x,board_y-side*.039,surface+z+s*(h-th)/2-th/2,w,.015,th,mats["metal_dark"])
    mesh.box(x,board_y-side*.12,surface+3.03,.15,.24,.045,mats["orange"])

    def rim(i, radius, height):
        angle=math.tau*i/24
        return (x+radius*math.cos(angle),hoop_y+radius*math.sin(angle),surface+height)

    for i in range(24):
        box_between(mesh,rim(i,.225,3.05),rim(i+1,.225,3.05),.02,.02,mats["orange"])
        if i%2==0:
            for offset in (-1,1):
                box_between(mesh,rim(i,.225,3.04),rim(i+offset,.14,2.69),.009,.009,mats["white"])


def west_fence(mesh, mats, floor):
    # Keep the whole apron and fence on the same datum as the court.
    x = 184
    def panel(a,b):
        count=math.ceil((b-a)/5)
        for i in range(count+1):
            y=a+(b-a)*i/count
            mesh.box(x,y,floor-.14,.115,.115,4.36,mats["metal_dark"])
            if i<count:
                length=(b-a)/count
                mesh.box(x,y+length/2,floor+.05,.037,length,4.15,mats["fence"])
                for h in (.08,2.12,4.16):
                    mesh.box(x,y+length/2,floor+h,.07,length,.07,mats["metal_dark"])

    start=-14
    for y in GATES:
        panel(start,y-HALF_GATE)
        for sign in (-1,1):
            mesh.box(x,y+sign*HALF_GATE,floor,.155,.155,2.56,mats["steel_white"])
        mesh.box(x,y,floor+2.56,.15,2*HALF_GATE+.16,.125,mats["steel_white"])
        mesh.box(x,y,floor+2.685,.045,2*HALF_GATE,1.51,mats["fence"])
        mesh.box(x,y,floor+4.16,.09,2*HALF_GATE,.09,mats["metal_dark"])
        start=y+HALF_GATE
    panel(start,125)


def path_slab(mesh, mats, first, last, width, material):
    """Solid sloped paving, connecting the actual heights at both ends."""
    x0,y0,z0=first
    x1,y1,z1=last
    length=math.hypot(x1-x0,y1-y0)
    nx,ny=(y0-y1)/length,(x1-x0)/length
    ring=[(x+s*nx*width/2,y+s*ny*width/2,z)
          for (x,y,z),s in ((first,-1),(last,-1),(last,1),(first,1))]
    underside=[(x,y,min(z0,z1)-1.0) for x,y,z in ring]
    mesh.add(ring+underside,[(0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),
                              (2,6,7,3),(3,7,4,0)],mats[material])


def court_connections(mesh, mats, height, floor):
    """Use the measured sidewalk top at each landing and the existing field level."""
    # Overlap the finished walk at its outer edge, away from the raised kerb.
    for y in GATES[:2]:
        left=180.83 if y==GATES[0] else 181.25
        z=height(left,y)
        path_slab(mesh,mats,(left,y,z+.008),(184.0,y,floor),2.85,"granite_light")
        path_slab(mesh,mats,(184.0,y,floor+.002),(186.0,y,floor+.002),2.85,"granite_light")
    y=GATES[2]
    x=182.66
    low_y=y-8.4
    bottom=height(180.82,low_y)
    path_slab(mesh,mats,(180.82,low_y,bottom+.008),(183.73,low_y,bottom+.008),2.14,"granite_light")
    start,end=low_y+1.07,y-1.16
    count=math.ceil((floor-bottom)/.165)
    for i in range(count):
        a=start+(end-start)*i/count
        b=start+(end-start)*(i+1)/count
        top=bottom+(floor-bottom)*(i+1)/count
        mesh.box(x,(a+b)*.5,bottom-.55,2.14,b-a,top-bottom+.55,mats["granite_light"])
        mesh.box(x,a+.037,top+.002,2.07,.044,.009,mats["granite"])
    for side in (-1,1):
        xx=x+side*.997
        for i in range(count+1):
            z=bottom+(floor-bottom)*i/count
            yy=start+(end-start)*i/count
            if i%3==0 or i==count:
                mesh.box(xx,yy,z-.15,.062,.062,1.16,mats["metal_dark"])
        box_between(mesh,(xx,start,bottom+1),(xx,end,floor+1),.079,.079,mats["metal_dark"])
    path_slab(mesh,mats,(x-1.07,y,floor+.002),(186.0,y,floor+.002),2.32,"granite_light")
    for yy in (y-1.115,y+1.115):
        for xx in (x-1.02,183.94):
            mesh.box(xx,yy,floor,.072,.072,1.02,mats["metal_dark"])
        if yy>y:
            mesh.box(x-.2,yy,floor+.95,2.45,.07,.07,mats["metal_dark"])
    mesh.box(x-1.02,y,floor+.95,.07,2.23,.07,mats["metal_dark"])


def planted_edges(mesh, mats, terrain):
    """Set seating and low planting between gate approaches and outside the sidewalk."""
    rng=random.Random(11073)
    for y in (11,35,48,67,89,101):
        x=182.95
        z=terrain(x,y)
        for side in (-.85,.85):
            mesh.box(x,y+side,z-.41,.58,.13,.84,mats["granite"])
        for dx in (-.21,0,.21):
            mesh.box(x+dx,y,z+.41,.185,2.34,.083,mats["wood"])
        for h in (.66,.85):
            mesh.box(x+.29,y,z+h,.07,2.34,.135,mats["wood"])
        for s in (-.95,.95):
            mesh.box(x+.29,y+s,z+.35,.055,.055,.59,mats["metal_dark"])
        for side in (-1,1):
            for j in range(9):
                yy=y+side*(1.82+j*.49)
                xx=x+rng.uniform(-.12,.12)
                zz=terrain(xx,yy)
                add_blob(mesh,xx,yy,zz+.18,.47,.42,rng.uniform(.26,.4),
                         mats["leaf_shrub"],rng,.105)
                for k in (-1,1):
                    px=xx-.45
                    py=yy+k*.14
                    add_blob(mesh,px,py,terrain(px,py)+.16,.16,.17,.18,
                             mats[rng.choice(("flower_white","flower_yellow","leaf_lightgreen"))],rng,.12)


def arrival_plaza(mesh,mats,geometry,terrain,heights):
    """West approach on the mapped garden junction, outside the bridge stairs."""
    end=next(p["line"][-1] for p in geometry["paths"] if p["name"]=="学苑桥")
    direction=next(p["line"] for p in geometry["paths"] if p["id"]==1381476336)
    ax,ay=end
    bx,by=direction[-1]
    length=math.hypot(bx-ax,by-ay)
    ux,uy=(bx-ax)/length,(by-ay)/length
    def point(d,s):
        return (ax+ux*d-uy*s,ay+uy*d+ux*s)
    # Fan out at the fork. Leave both teaching and library branches open.
    rows=[(3.96,2.53),(5.1,3.20),(7.4,3.18),(10.1,2.77),(14.6,2.09)]
    for (a,wa),(b,wb) in zip(rows,rows[1:]):
        for i in range(6):
            t=i/6
            u=(i+1)/6
            def vertex(v,s):
                d=a+(b-a)*v
                w=wa+(wb-wa)*v
                x,y=point(d,s*w)
                return x,y,max(terrain(x,y)+.173,heights(x,y))+.012
            mesh.quad(vertex(t,-1),vertex(u,-1),vertex(u,1),vertex(t,1),mats["granite_light"])
    for side in (-1,1):
        for d in (6.0,8.2,10.4,12.6):
            x,y=point(d,side*(2.91 if d<11 else 2.42))
            z=max(terrain(x,y)+.173,heights(x,y))
            mesh.box(x,y,z-.26,.41,.28,.695,mats["granite"],rot_z=math.atan2(uy,ux))
            mesh.box(x,y,z+.435,.44,.31,.04,mats["lamp_warm"],rot_z=math.atan2(uy,ux))

def finish(geo, terrain, cols, mats):
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    graph = bpy.context.evaluated_depsgraph_get()
    ground = BVHTree.FromObject(bpy.data.objects["地形 · 校区近景"], graph)
    roads = BVHTree.FromObject(bpy.data.objects["道路与步道"], graph)

    def surface(tree,x,y):
        hit = tree.ray_cast(Vector((x,y,250)),Vector((0,0,-1)))[0]
        return hit.z if hit else terrain.h(x,y)

    def soil(x,y):
        return surface(ground,x,y)

    def paving(x,y):
        return max(soil(x,y),surface(roads,x,y))

    floor = max(terrain.h(x,y) for x in (186,234) for y in (-12,123))+.02
    access = MeshBuilder("场地入口")
    court_connections(access,mats,paving,floor)
    access.build(cols["sport"],name="篮球场 · 三处入口与北梯")
    garden = MeshBuilder("场外休息带")
    planted_edges(garden,mats,soil)
    garden.build(cols["land"],name="篮球场 · 场外坐凳与花境")
    plaza = MeshBuilder("桥西")
    arrival_plaza(plaza,mats,geo,soil,paving)
    plaza.build(cols["roads"],name="学苑桥西 · 分流平台与边灯")
