"""Living gate landmarks. Dimensions inferred, not survey data."""
import math,bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from kb_common import MeshBuilder,box_between
from kb_living15 import mat
from kb_living19 import LINK,north,south
GATE="憩苑 · 岗亭与分流栏"
def surface(name):
    return BVHTree.FromObject(bpy.data.objects[name],bpy.context.evaluated_depsgraph_get())
def height(tree,x,y):
    hit=tree.ray_cast(Vector((x,y,80)),Vector((0,0,-1)))[0]
    return hit.z if hit else 0

def finish():
    rd=surface("道路与步道")
    ground=surface("地形 · 校区近景")
    o=bpy.data.objects[LINK]
    d=o.data
    assert abs(d.vertices[240].co.x-384)<.01 and abs(d.vertices[0].co.x-324)<.01
    # Match the slant of the arterial. Only asphalt extends into the carriageway.
    for i in range(16*241):
        p=d.vertices[i].co
        w=p.y-121.47
        j=i%241
        if j>40:continue
        brick=i//482 in (0,5,6,7)
        edge=325.16+.259*w
        start=edge+(.37 if brick else -1.24)
        p.x=start+(334-start)*j/40
        q=p.x-edge
        if q<2.45:
            z=height(rd,edge-1.24,p.y)
            assert z>50
            p.z=z+.006+.138*min(1,max(0,(q+1.24)/1.17))+.008*max(0,q)
            if brick:p.z+=.009
            if i//241 in (13,15):p.z-=.55
    # Follow the local curb crest at the internal turn as well.
    for i in range(16*241):
        p=d.vertices[i].co
        if (371<p.x<383 or 327<p.x<333) and i//241 not in (13,15):
            p.z=max(p.z,max(height(rd,p.x+j*.1,p.y+offset)+.012-.09*abs(j*.1)-.03*abs(offset) for offset in (-.38,0,.38) for j in range(-17,18)))
    for row in range(16):
        strip=[d.vertices[241*row+k].co for k in range(241)]
        for seq in (range(1,241),range(239,-1,-1)):
            for k in seq:
                p=strip[k]
                last=strip[k-seq.step]
                p.z=max(p.z,last.z-.105*abs(p.x-last.x))
    d.update()
    bpy.context.view_layer.update()
    link=surface(LINK)
    m=MeshBuilder("门区")
    grey=mat("浅灰铝板墙")
    steel=mat("白色钢构")
    metal=mat("银灰金属")
    dark=mat("深色金属")
    red=mat("红色字牌")
    yellow=mat("减速带黄")
    glass=mat("憩苑窗玻璃")
    def Z(fn,t,s):
        p=fn(t,s)
        return max(height(r,*p) for r in (ground,rd,link))
    def rail(fn,t0,t1,s,H,fence=False):
        n=math.ceil((t1-t0)/1.65)
        for i in range(n+1):
            t=t0+(t1-t0)*i/n
            x,y=fn(t,s)
            z=Z(fn,t,s)
            m.box(x,y,z-.08,.086,.086,H+.13,dark if fence else steel)
            if i:
                for h in (.17,H):
                    box_between(m,(*a,b+h),(x,y,z+h),.065,.065,dark if fence else steel)
                for k in range(1,9):
                    f=k/9
                    m.box(a[0]+f*(x-a[0]),a[1]+f*(y-a[1]),b+f*(z-b)+.17,.032,.032,H-.17,metal if fence else steel)
            a,b=(x,y),z
    # Blend each exposed lip into the adjacent pavement.
    def feather(point,rows,cols,material):
        vs=[]
        for j in range(cols+1):
            line=[]
            for i in range(rows+1):
                x,y=point(i/rows,j/cols)
                z=max(height(rd,x,y),height(link,x,y))
                assert z>40
                line.append([x,y,z+.006])
            for seq in (range(1,rows+1),range(rows-1,-1,-1)):
                for k in seq:
                    other=line[k-seq.step]
                    line[k][2]=max(line[k][2],other[2]-.095*math.dist(line[k][:2],other[:2]))
            vs.extend(line)
        m.add(vs,[(k,k+1,k+rows+2,k+rows+1) for k in range(len(vs)-rows-1) if k%(rows+1)!=rows],material)
    for side in (-1,1):
        def corner(f,g):
            w=side*(3.19+1.37*(g if side>0 else 1-g))
            return 325.16+.259*w-1.38+2.19*f,121.47+w
        feather(corner,44,9,mat("沥青路面"))
    for edge in (-1,1):
        def lip(f,g):
            dx=edge*(2.57+3.45*(f if edge>0 else 1-f))
            dy=-2.10+.93*g
            X,Y=south(0,6.35)
            return X+math.cos(-.226)*dx-math.sin(-.226)*dy,Y+math.sin(-.226)*dx+math.cos(-.226)*dy
        feather(lip,69,9,mat("红砖人行道"))
    m.build(o.users_collection[0],name="憩苑 · 门区接坡")
    m=MeshBuilder("岗亭")
    # Booth to the north of the south access, facing inbound traffic.
    angle=-math.atan(.23)
    def box(t,s,z,w,b,h,M):
        m.box(*south(t,s),z,w,b,h,M,rot_z=angle)
    t=-8.6
    s=7.23
    z=Z(south,t,5.23)+.09
    box(t,s,z-1.1,4.38,3.15,1.1,grey)
    box(t,s,z,4,2.85,.93,grey)
    box(t,s,z+.93,3.94,2.76,1.35,glass)
    box(t,s,z+2.28,4,2.85,.44,grey)
    box(t,s,z+2.72,4.48,3.24,.14,steel)
    box(t,s,z+2.86,4.52,3.27,.085,dark)
    for v in (-1,1):
        for dx in (-1.92,-.64,.64,1.92):
            box(t+dx,s+v*1.385,z+.92,.105,.135,1.39,steel)
        for dy in (-.48,.48):
            box(t+v*1.94,s+dy,z+.92,.13,.08,1.37,steel)
        box(t,s+1.42*v,z+1.99,4.05,.12,.07,steel)
        box(t+1.97*v,s,z+1.99,.1,2.9,.07,steel)
    box(t+1.99,s,z+.02,.09,1,2.22,dark)
    box(t+2.05,s,z+.82,.05,.84,1.27,glass)
    box(t+2.58,s,z-.54,.97,1.25,.54,grey)
    # Raised barriers and a short central divider, kept outside both walking bands.
    for sign in (-1,1):
        u=t+sign*.85
        v=sign*3.21
        h=Z(south,u,v)
        box(u,v,h-.05,.43,.36,1.06,yellow)
        box(u,v,h+1.01,.45,.385,.085,dark)
        for i in range(10):
            box(u,v-.22*sign,h+.87+.27*i,.108,.09,.27,steel if i%2==0 else red)
    rail(south,-13.8,-5.2,0,.47)
    rail(south,-6.9,1.9,3.51,.84)
    rail(south,-7.1,-1.2,-3.53,.84)
    rail(south,-5.4,-2.7,7.55,1.49,True)
    rail(south,2.6,8.1,7.55,1.49,True)
    rail(north,61,69.48,7.46,1.49,True)
    rail(north,74.51,85,7.46,1.49,True)
    for sign in (-1,1):
        rail(north,10,18,sign*3.21,.81)
        rail(north,39,46,sign*3.21,.81)
    # Double-sided pickup locker backs, ventilation slots, display and canopy.
    for fn,t,s in [(north,72,6.25),(south,0,6.35)]:
        X,Y=fn(t,s)
        a=0 if fn==north else -.226
        def panel(dx,dy,H,w,b,h,M):
            m.box(X+math.cos(a)*dx-math.sin(a)*dy,Y+math.sin(a)*dx+math.cos(a)*dy,z+H,w,b,h,M,rot_z=a)
        z=height(link,X,Y-.02)
        panel(0,.51,2.025,5.08,1.38,.103,metal)
        panel(.226,.118,1,.386,.07,.58,dark)
        panel(.226,.075,1.12,.274,.024,.35,mat("采光玻璃"))
        for i in range(10):
            x=-2.05+i*.455
            for j in range(5):
                if i!=5:panel(x+.14,.139,.25+j*.33,.05,.032,.027,dark)
                panel(x,1.01,.1+j*.33,.43,.038,.31,grey)
                panel(x,1.032,.16+j*.33,.16,.013,.02,dark)
    m.build(o.users_collection[0],name=GATE)
