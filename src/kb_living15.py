"""Qiyuan student residences. Model geometry in metres, no photo textures."""
import bpy,json,math
from mathutils import Vector,Matrix
from kb_common import MeshBuilder, box_between, cyl, disc
from kb_landscape import remove_faces

def mat(n):
    return bpy.data.materials["KB · "+n]

def xy(u,v):
    return 381.7+.96*u+.28*v,-96.47-.28*u+.96*v

def local(x,y):
    x-=381.7;y+=96.47
    return .96*x-.28*y,.28*x+.96*y

def seven(col):
    # The new L-shaped block encloses a single activity deck. Retain south stairs.
    for o in list(bpy.data.objects):
        if o.type=="MESH" and o.name.startswith(("学生文化中心 ·","第七学生公寓 · A 座","第七学生公寓 · B 座","第七学生公寓 · 两层裙房","第七学生公寓 · 玻璃核心筒","第七学生公寓 · 台基")):
            bpy.data.objects.remove(o,do_unlink=True)
    for o in list(bpy.data.objects):
        if "tree_records" not in o:continue
        records=json.loads(o["tree_records"])
        cut=[]
        for r in records:
            u,v=local(*r["root"][:2])
            if -44<u<30 and -1<v<68:cut.append(r)
        if cut:remove_faces(o,records,cut)
    white=mat("白色铝板墙");grey=mat("银灰金属");glass=mat("带窗玻璃")
    dark=mat("深灰屋面");wood=mat("防腐木")
    angle=math.atan2(-.28,.96)
    mb=MeshBuilder("憩苑七舍裙房")
    def box(x,y,z,w,d,h,m,rot=0):
        mb.box(*xy(x,y),z,w,d,h,m,rot_z=angle+rot)
    def wall(a,b,z,h,m,depth=.12):
        x,y=a;u,v=b
        box((x+u)/2,(y+v)/2,z,math.hypot(u-x,v-y),depth,h,m,math.atan2(v-y,u-x))
    ring=[(-38,0),(28,0),(28,64),(22,67),(-32,67)]
    for i in range(1,11):
        t=math.pi/2+i*math.pi/20
        ring.append((-32+9*math.cos(t),58+9*math.sin(t)))
    ring.extend([(-41,22),(-38,0)])
    for a,b in zip(ring,ring[1:]):
        wall(a,b,40,17.9,white,.2)
        wall(a,b,57.85,.48,white,.42)
        spans=[(a,b)] if a[0]!=-41 or b[0]!=-41 else [(a,(-41,47.5)),((-41,40.5),b)]
        for p,q in spans:
            wall(p,q,58.33,.84,mat("采光玻璃"),.08)
            wall(p,q,59.16,.07,grey,.13)
    vs=[(*xy(0,35),58.32)]+[(*xy(*p),58.32) for p in ring]
    mb.add(vs,[(0,i,i+1) for i in range(1,len(ring))],mat("米色铺装"))
    for side in (-1,1):
        for k in range(6):
            u=side*(5.5+k*3.75)
            box(u,-.145,50.36,3.36,.12,3.34,glass)
            box(u,-.145,54.4,3.36,.12,2.77,glass)
            box(u,-.22,50.42,.085,.065,6.75,grey)
    for j in range(15):
        v=3+j*4
        box(28.15,v,50, .14,3.58,3.38,glass)
        box(28.15,v,54, .14,3.58,2.9,glass)
        if 2<=j<=11:box(-41.17,25+(j-2)*3.1,53,.19,2.89,3.15,wood)
    for j in range(13):
        box(-30+4*j,67.14,51.45,3.7,.13,4.65,glass)
        box(-30+4*j,67.25,51.45,.095,.075,4.65,grey)
    mb.build(col,name="第七学生公寓 · 两层活动裙房")
    mb=MeshBuilder("憩苑七舍屋顶庭院")
    for u,v,w,d in [(-24,40,18,20),(-3,44,15,13),(-18,60,28,5)]:
        box(u,v,58.32,w+.64,d+.64,.27,white)
        box(u,v,58.59,w,d,.065,mat("草坪"))
    for u,v in [(-34,33),(-34,42),(-34,51),(-12,39),(-12,48),(2,55)]:
        box(u,v,58.32,1,3,.48,wood)
    for u,v in [(-20,25),(-9,25),(2,25)]:
        box(u,v,58.33,8,4,.24,wood)
        for a in (-3.65,3.65):
            for b in (-1.65,1.65):box(u+a,v+b,58.56,.15,.15,2.68,wood)
        for j in range(12):box(u-3.85+j*.7,v,61.2,.17,4.3,.2,wood)
    # Two flights separated by a level landing, west garden exit.
    heights=[58.32]*(1)
    for i in range(1,25):
        heights.append(58.32-i*(3.48/24))
        if i==12:heights.extend([heights[-1]]*4)
    heights.extend([54.84]*5)
    for k,z in enumerate(heights):
        u=-41-(k+.5)*.42
        box(u,44,49,.42,7,z-49,mat("浅色石材"))
        if k and z<heights[k-1]:box(u+.19,44,z,.035,6.8,.008,grey)
        for v in (40.6,47.4):
            if k%3==0:box(u,v,z,.065,.065,1.01,grey)
            if k:
                box_between(mb,(*xy(u+.42,v),heights[k-1]+1),(*xy(u,v),z+1),.065,.065,grey)
    # Open joint between lateral walkway and last tread.
    from mathutils.bvhtree import BVHTree
    path=BVHTree.FromObject(bpy.data.objects["道路与步道"],bpy.context.evaluated_depsgraph_get())
    strips=[]
    for i in range(15):
        v=40.5+.5*i
        p=xy(-41-len(heights)*.42,v)
        for j in range(80):
            x,y=xy(-55.20-.025*j,v)
            hit=path.ray_cast(Vector((x,y,80)),Vector((0,0,-1)))[0]
            if hit:break
        if not hit:raise ValueError("West walk missing")
        strips.extend([(*p,54.84),(x,y,hit.z+.006)])
    mb.add(strips,[(i,i+2,i+3,i+1) for i in range(0,28,2)],mat("浅色石材"))
    for u,v in [(-28,44),(-20,32),(-5,42),(-8,48),(-22,59)]:
        x,y=xy(u,v)
        cyl(mb,x,y,58.64,59.08,.85,1.1,mat("灌木绿"),n=14)
        cyl(mb,x,y,59.08,59.53,1.1,.23,mat("叶中绿"),n=14)
    mb.build(col,name="七舍 · 屋顶庭院与廊架")
    mb=MeshBuilder("七舍折角楼")
    box(-4,11.2,58.32,62,18.4,50.35,white)
    box(17.5,41.7,58.32,19,42.6,50.35,white)
    def face(a,b,n,sign=False):
        du=b[0]-a[0];dv=b[1]-a[1];span=math.hypot(du,dv)
        ux,uy=du/span,dv/span
        def panel(t,off,z,w,d,h,m):
            box(a[0]+ux*t+uy*off,a[1]+uy*t-ux*off,z,w,d,h,m,math.atan2(uy,ux))
        bay=(span-1.8)/n
        for j in range(n):
            t=.9+(j+.5)*bay
            for i in range(13):
                if sign and 1<=j<n-1 and i>=10:continue
                z=58.32+i*3.75
                panel(t,.07,z+.55,.66*bay,.16,2.9,glass)
                panel(t,.17,z+.55,.065,.055,2.9,grey)
                panel(t,.17,z+2.72,.66*bay,.055,.075,grey)
                if i%2==0 and i!=12:panel(t,.075,z+3.45,.66*bay,.15,.85,dark)
            panel(t+bay*.42,.1,58.35,.12,.19,48.7,white)
        for h in (107.25,107.85,108.43):panel(span/2,.12,h,span,.27,.095,grey)
        if sign:panel(span/2,.14,96.12,span-2*bay-1.8,.21,10.34,dark)
    face((-35,2),(27,2),19)
    face((27,2),(27,63),18)
    face((27,63),(8,63),5,True)
    face((8,63),(8,20.4),13)
    face((8,20.4),(-35,20.4),13)
    face((-35,20.4),(-35,2),5)
    for u,v,w,d in [(-4,11.2,61.6,17.9),(17.5,41.7,18.6,42.5)]:
        box(u,v,108.67,w,d,.09,mat("浅灰屋面"))
        box(u,v,108.76,7.8,6.2,2.21,white)
    mb.build(col,name="第七学生公寓 · L形主楼")
    # Geometric lettering on the north end. No external font dependency.
    mb=MeshBuilder("七舍北端标识")
    for j,lines in enumerate([[(0,0),(0,1.9),(1.27,1.9),(1.78,1.5),(1.78,.4),(1.27,0),(0,0)],[(0,1.9),(0,.36),(.36,0),(1.42,0),(1.78,.36),(1.78,1.9)],[(0,1.9),(1.78,1.9),(.89,1.9),(.89,0)]]):
        for p,q in zip(lines,lines[1:]):
            def pos(pt):return (*xy(21.45-j*3.03-pt[0],63.37),98.3+pt[1])
            if p[0]==q[0]:box(21.45-j*3.03-p[0],63.37,98.3+min(p[1],q[1]),.23,.23,abs(p[1]-q[1]),white)
            else:box_between(mb,pos(p),pos(q),.23,.23,white)
    for i in range(48):
        def arc(k):
            t=math.tau*k/48
            return (*xy(17.5+1.89*math.cos(t),63.37),103.23+1.89*math.sin(t))
        box_between(mb,arc(i),arc(i+1),.15,.15,white)
    mb.build(col,name="七舍北端 · DUT")

def residences(col):
    from pathlib import Path
    from kb_buildings import _ccw
    from kb_dorm_facades import ENTRY_NORMAL
    g=json.loads((Path(__file__).resolve().parents[1]/"build/geo.json").read_text("utf8"))
    ids=[309375779,309375778,309375777,309375780,309375781,375541046]
    white=mat("白色线脚");metal=mat("银灰金属");grey=mat("浅灰铝板墙")
    grille=mat("深灰屋面");panel=mat("蓝色幕墙玻璃")
    for j,bid in enumerate(ids):
        name="第"+"一二三四五六"[j]+"学生公寓"
        o=bpy.data.objects[name]
        # Replace the former entrance assembly, whose roof crosses the uphill door.
        import bmesh
        mesh=o.data
        first=len(mesh.polygons)-99
        assert mesh.materials[mesh.polygons[first].material_index].name=="KB · 白色钢构"
        bm=bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.index>=first],context="FACES")
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        base=min(v.co.z for v in o.data.vertices)+2.4
        ring=_ccw(next(b["ring"] for b in g["buildings"] if b["id"]==bid))
        mb=MeshBuilder(name+"立面")
        hint=ENTRY_NORMAL[str(bid)]
        for p,q in zip(ring,ring[1:]+ring[:1]):
            length=math.dist(p,q)
            if length<7:continue
            a=math.atan2(q[1]-p[1],q[0]-p[0])
            ux,uy=math.cos(a),math.sin(a)
            def point(t,d):return p[0]+ux*t+uy*d,p[1]+uy*t-ux*d
            def piece(t,d,z,w,b,h,m):
                mb.box(*point(t,d),base+z,w,b,h,m,rot_z=a)
            face=uy*hint[0]-ux*hint[1]>.7
            count=round(length/3.8)
            bay=length/count
            depth=.52 if face and j!=3 and length>13 else .23
            for i in range(count):
                t=bay*(i+.5)
                for f in range(1,6):
                    h=3.2*f
                    piece(t,depth,h+.60,bay*.74,.20,.085,white)
                    if length<14:continue
                    if face:
                        piece(t,.22,h+.19,bay*.69,.44,.36,grey)
                        piece(t+bay*.24,depth+.02,h+.21,.32,.07,.30,mat("蓝灰金属墙"))
                    if (i+j)%2==0 and not (face and f==1 and abs(t-length/2)<3.8):
                        t0=t-.18*bay
                        piece(t0,depth+.21,h+.02,.82,.46,.56,white)
                        piece(t0,depth+.45,h+.085,.55,.04,.42,grille)
                        for r in range(4):piece(t0,depth+.48,h+.12+r*.105,.53,.03,.025,metal)
                        piece(t0+.34,depth+.45,h+.18,.08,.04,.22,grey)
            if length>15:
                for t in (.45,length-.45):
                    piece(t,.17,.45,.11,.15,18.96,metal)
                    for f in range(6):piece(t,.19,.8+3.2*f,.18,.18,.08,white)
                piece(length/2,.14,19.15,length,.32,.18,metal)
        # Determine the roof axis from its longest wall; avoid the existing service cores.
        pts=[Vector(p) for p in ring]
        u=max((b-a for a,b in zip(pts,pts[1:]+pts[:1])),key=lambda v:v.length).normalized()
        if u.x<0:u=-u
        side=Vector((-u.y,u.x))
        def bounds(axis):return min(p.dot(axis) for p in pts),max(p.dot(axis) for p in pts)
        lo,hi=bounds(u);l,r=bounds(side)
        angle=math.atan2(u.y,u.x)
        for i in range(int((hi-lo-4)/2.55)):
            for row in range(3 if j<2 else 2):
                c=u*(lo+3.4+2.55*i)+side*((l+r)/2+3.6*(row-1))
                corners=[c+u*dx+side*dy for dx in (-1.21,1.21) for dy in (-1.2,1.2)]
                from kb_common import point_in_poly
                if not all(point_in_poly(t.x,t.y,ring) for t in corners):continue
                if any(v.co.z>base+20.4 and (v.co.xy-c).length<4.1 for v in o.data.vertices):continue
                for dx in (-.93,.93):
                    post=c+u*dx
                    mb.box(*post,base+19.7,.12,.13,1.07,metal,rot_z=angle)
                mb.box(*c,base+20.72,2.47,2.10,.14,metal,rot_z=angle)
                for k in range(3):
                    v=c+u*(k-1)*.80
                    mb.box(*v,base+20.86,.765,2.02,.045,panel,rot_z=angle)
        mb.build(col,name=name+" · 分格窗台及屋面设备")

def finish():
    col=bpy.data.objects["第一学生公寓"].users_collection[0]
    seven(col)
    residences(col)
    court()
    entrances(col)

def court():
    # Replace the ellipse with a tapered lawn and two connected garden walks.
    o=bpy.data.objects["憩苑 · 柏油路网与停车"]
    data=o.data
    indices=set()
    for f in data.polygons:
        x,y,_=f.center
        if 459<x<503 and 40<y<84 and data.materials[f.material_index].name in ("KB · 浅色石材","KB · 草坪"):
            indices.update(f.vertices)
    for i in indices:
        p=data.vertices[i].co
        u,v=(p.x-481)/19,(p.y-62)/21
        r=math.hypot(u,v)
        if r<.001 or r>1.04:continue
        scale=r/(abs(u)**6+abs(v)**6)**(1/6)
        xx=481+u*scale*(20+v*6)+v*4-(2.7*max(0,-v)*max(0,u))
        yy=61+v*scale*20
        p.z+=-.00895*(xx-p.x)+.00477*(yy-p.y)
        p.x=xx;p.y=yy
    data.update()
    mb=MeshBuilder("憩苑东园")
    from mathutils.bvhtree import BVHTree
    tree=BVHTree.FromObject(o,bpy.context.evaluated_depsgraph_get())
    for a,b in [((481,38),(477,84)),((479,60),(502,65))]:
        dx,dy=b[0]-a[0],b[1]-a[1]
        length=math.hypot(dx,dy)
        vs=[]
        for i in range(81):
            for s in (-.85,.85):
                x=a[0]+dx*i/80-dy*s/length
                y=a[1]+dy*i/80+dx*s/length
                hit=tree.ray_cast(Vector((x,y,60)),Vector((0,0,-1)))[0]
                vs.append((x,y,hit.z+.023+(.01 if a[0]==479 else 0)))
        mb.add(vs,[(k,k+2,k+3,k+1) for k in range(0,160,2)],mat("红陶铺装"))
    mb.build(o.users_collection[0],name="憩苑东园 · 横向园径")

def entrances(col):
    from mathutils.bvhtree import BVHTree
    from kb_ground_cover import mesh_bvh,DOWN
    ground=bpy.data.objects["地形 · 校区近景"]
    terrain=mesh_bvh(ground,ground.data.polygons)
    road=bpy.data.objects["道路与步道"]
    paths=mesh_bvh(road,[p for p in road.data.polygons if abs(p.normal.z)>.7])
    for o in bpy.data.objects:
        if "tree_records" not in o:continue
        records=json.loads(o["tree_records"])
        for r in records:
            x,y,z=r["root"]
            if math.hypot(x-329.73,y+231.645)<.05:
                new=terrain.ray_cast(Vector((324.5,-228,120)),DOWN)[0]
                for vi in range(*r["vertex"]):o.data.vertices[vi].co+=new-Vector(r["root"])
                r["root"]=list(new)
                o["tree_records"]=json.dumps(records)
                o.data.update()
    mb=MeshBuilder("宿舍入口")
    # Facing the actual uphill forecourt, including No. 5 where the old lintel was buried.
    doors=DOORS
    for j,(x,y,nx,ny,z) in enumerate(doors):
        def pos(a,b):return (x-ny*a+nx*b,y+nx*a+ny*b)
        def box(a,b,h,w,d,t,m):
            mb.box(*pos(a,b),z+h,w,d,t,mat(m),rot_z=math.atan2(nx,-ny))
        depth=.77 if j==3 else (.93 if j in (0,1) else 2.24)
        box(0,.42,.01,4.35,.22,2.84,"深色玻璃")
        for k in range(-2,3):box(k*1.03,.56,.02,.072,.075,2.84,"银灰金属")
        box(0,.58,2.36,4.25,.075,.075,"白色线脚")
        for side in (-1,1):
            box(side*2.37,depth/2,-.4,.39,depth,3.57,"浅灰铝板墙")
            box(side*.14,.62,.92,.055,.11,.6,"银灰金属")
        box(0,depth/2,2.85,5.16,depth,.36,"浅灰铝板墙")
        box(0,depth/2,2.8,4.24,depth,.05,"青色雨棚玻璃")
        box(0,depth+.04,2.89,1.42,.08,.28,"蓝底标识")
        for i in range(j+1):box((i-j/2)*.16,depth+.09,2.94,.065,.025,.17,"白色线脚")
        if j in (2,4,5):
            length=(8.8,11.6,10.6)[(2,4,5).index(j)]
            vs=[]
            for i in range(45):
                for a in (-1.65,1.65):
                    px,py=pos(a,.3+length*i/44)
                    p=terrain.ray_cast(Vector((px,py,120)),DOWN)[0]
                    q=paths.ray_cast(Vector((px,py,120)),DOWN)[0]
                    level=max(p.z+.09,(q.z+.025 if q else 0),z-.02-.03*i)
                    vs.append((px,py,level))
            mb.add(vs,[(k,k+2,k+3,k+1) for k in range(0,88,2)],mat("花岗岩"))
    mb.build(col,name="一至六舍 · 门厅雨棚与入户石径")

DOORS=[(505.815,95.995,-.0049,-1,53.49),(429.645,95.405,-.0084,-1,54.15),
           (399.045,52.685,.9642,-.2651,54.14),(379.355,30.725,.3002,.9539,54.47),
           (440.225,18.765,-.0217,.9998,53.55),(330.79,-235.455,.2493,.9684,71.32)]
