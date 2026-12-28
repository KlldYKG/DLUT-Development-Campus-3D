"""Qiyuan access links, bridge envelope and dorm approach."""
import math,bpy,bmesh,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from kb_common import MeshBuilder,box_between,add_sign_text
from kb_living15 import mat

BRIDGE="学苑桥 · 白色拱桥与玻璃雨棚"
LINK="憩苑 · 门区与高差衔接"
def bridge():
    obj=bpy.data.objects[BRIDGE]
    data=obj.data
    A=Vector((306.73,-148.49))
    D=Vector((-106.48,24.86))
    n=Vector((-D.y,D.x)).normalized()
    z0,mid,z1=[data.vertices[i].co.z+.34 for i in (0,13,26)]
    def deck(t):
        return mid-max(0,.43-t)*(mid-z0)/.43-max(0,t-.57)*(mid-z1)/.43
    # Keep the arch ribs, remove two transverse members below walking clearance.
    steel=next(f.index for f in data.polygons if f.material_index==3)
    glazing=next(f.index for f in data.polygons if f.material_index==4)
    assert glazing-steel==912
    ids=set()
    for i in (0,11):
        a=steel+6*(104+i)
        for f in data.polygons[a:a+6]:ids.update(f.vertices)
    glass=set()
    for f in data.polygons[glazing:glazing+108+252]:glass.update(f.vertices)
    def lift(t):return max(0,2.54-(.35+2.42*math.sin(math.pi*t)**.9))
    for i in glass:
        p=data.vertices[i].co
        t=(p.xy-A).dot(D)/D.length_squared
        p.z+=lift(t)
    bm=bmesh.new()
    bm.from_mesh(data)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if v.index in ids],context='VERTS')
    bm.to_mesh(data)
    bm.free()
    data.update()
    m=MeshBuilder("桥棚边柱")
    for i in range(7):
        t=.16+.68*i/6
        for s in (-2.4,2.4):
            xy=A+D*t+n*s
            z=deck(t)
            h=.35+2.42*math.sin(math.pi*t)**.9+lift(t)
            m.box(*xy,z-.18,.095,.095,h+.16,mat("白色钢构架"))
    m.build(obj.users_collection[0],name="学苑桥 · 罩棚边柱")

def north(t,s):return 324+t,121.47+s
def six(t,s):return 330.79+.2493*t-.9684*s,-235.455+.9684*t+.2493*s
def ramp(t,s):return 302+t,-182.5+s
def stairs(t,s):return 302+t,-176+s
def south(t,s):return 285+t,-170.5-.23*t+s
def finish():
    bridge()
    road=bpy.data.objects["道路与步道"]
    col=road.users_collection[0]
    dg=bpy.context.evaluated_depsgraph_get()
    def tree(name):return BVHTree.FromObject(bpy.data.objects[name],dg)
    ground=tree("地形 · 校区近景")
    surfaces=[tree(i) for i in ("道路与步道","第六食堂 · 台地/坡道/停车/花池","一至六舍 · 门厅雨棚与入户石径")]
    def h(b,x,y):
        p=b.ray_cast(Vector((x,y,80)),Vector((0,0,-1)))[0]
        return p.z if p else 0
    for o in bpy.data.objects:
        if "tree_records" not in o:continue
        rec=json.loads(o["tree_records"])
        for r in rec:
            x,y,z=r["root"]
            if 325<x<378 and 116<y<127:
                dst=Vector((x,130,h(ground,x,130)))
                for i in range(*r["vertex"]):o.data.vertices[i].co+=dst-Vector(r["root"])
                r["root"]=list(dst)
                o["tree_records"]=json.dumps(rec)
                o.data.update()
    m=MeshBuilder("门区连接")
    def line(fn,start,end,offsets,materials,step,rate,sub):
        # Upper envelope avoids cutting through backing slabs at their lips.
        N=math.ceil((end-start)/step)
        ds=(end-start)/N
        strips=[]
        for w in offsets:
            pts=[fn(start+ds*i,w) for i in range(N+1)]
            z=[max(h(ground,*p)+sub,*(h(b,*p) for b in surfaces))+.007 for p in pts]
            for seq in (range(1,N+1),range(N-1,-1,-1)):
                for i in seq:z[i]=max(z[i],z[i-seq.step]-ds*rate)
            strips.append([(*p,H) for p,H in zip(pts,z)])
        for a,b,M in zip(strips,strips[1:],materials):
            m.add(a+b,[(i,i+1,i+N+2,i+N+1) for i in range(N)],mat(M))
        for edge in (strips[0],strips[-1]):
            m.add(edge+[(x,y,z-.55) for x,y,z in edge],[(i,i+1,i+N+2,i+N+1) for i in range(N)],mat("浅色石材"))
    brick="红砖人行道"
    stone="花岗岩"
    asphalt="沥青路面"
    line(north,0,60,[-4.55,-3.2,-1.6,0,1.6,3.2,4.55],[brick]+[asphalt]*4+[brick],.25,.098,.18)
    line(six,3,10.84,[-1.32,-1.14,-.65,0,.65,1.14,1.32],[stone]*2+["浅色石材"]*2+[stone]*2,.08,.073,.025)
    line(ramp,1.0,4.24,[-.85,0,.85],[stone]*2,.06,.072,.08)
    line(stairs,.3,4.6,[-2.9,-1.5,0,1.5,2.9],[stone]*4,.1,.09,.08)
    # Keep the actual gate roadway unobstructed; equipment sits on a side apron.
    for fn,t,s,z,name in [(north,72,6.25,59.03,"憩苑北侧"),(south,0,6.35,71.59,"憩苑南侧")]:
        X,Y=fn(t,s)
        z=h(surfaces[0],*fn(t,4.35))+.025
        if z<40:z=h(ground,X,Y)+.14
        a=0 if fn==north else -.226
        def block(x,y,H,w,d,b,M):
            m.box(X+math.cos(a)*x-math.sin(a)*y,Y+math.sin(a)*x+math.cos(a)*y,z+H,w,d,b,mat(M),rot_z=a)
        # Keep the cabinet level, warp the front lip onto the existing sidewalk.
        vs=[]
        for i in range(29):
            for j in range(18):
                dx=-2.8+.2*i
                dy=-2.12+min(j,16)*.1275 if j<17 else 1.18
                xx=X+math.cos(a)*dx-math.sin(a)*dy
                yy=Y+math.sin(a)*dx+math.cos(a)*dy
                zz=max(h(surfaces[0],xx,yy)+.016,h(ground,xx,yy)+.04,z if j>=16 else z-.14*(16-j)/16)
                assert abs(zz-z)<.35,(xx,yy,zz,z)
                vs.append((xx,yy,zz))
        m.add(vs,[(i,i+18,i+19,i+1) for i in range(504) if i%18!=17],mat(stone))
        for i,j in [(k,k+1) for start in (0,504) for k in range(start,start+17)]+[(17,521)]:
            a1,b1=vs[i],vs[j]
            m.add([a1,b1,(*b1[:2],z-.8),(*a1[:2],z-.8)],[(0,1,2,3)],mat(stone))
        block(0,.6,0,4.65,.79,1.96,"深色金属")
        for i in range(10):
            for j in range(5):
                block(-2.05+i*.455,.18,.1+j*.33,.434,.06,.312,"浅灰铝板墙" if i!=5 else "蓝底标识")
        block(0,.55,1.8,4.85,1.05,.22,"蓝底标识")
        add_sign_text(col,name+" · 取餐指引","取餐柜",(X+.01*math.sin(a),Y-.01*math.cos(a),z+1.91),(math.pi/2,0,a),.17,mat("白色线脚"),extrude=.008)
    m.build(col,name=LINK)
    for f in list(bpy.data.fonts):
        if not f.users and f.filepath.endswith("msyhbd.ttc"):bpy.data.fonts.remove(f)
