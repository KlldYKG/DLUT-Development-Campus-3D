"""Qiyuan follow-up. Roof outlines interpreted, not measured."""
import math,json,bpy,bmesh
from pathlib import Path
from kb_common import MeshBuilder,cyl
from kb_living15 import xy,local,mat,DOORS

def garden(col):
    old=bpy.data.objects["七舍 · 屋顶庭院与廊架"]
    bm=bmesh.new()
    bm.from_mesh(old.data)
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if local(*v.co.xy)[0]>-40.95],context="VERTS")
    bm.to_mesh(old.data)
    bm.free()
    old.data.update()
    m=MeshBuilder("庭院")
    angle=math.atan2(-.28,.96)
    def box(x,y,z,w,d,h,material):
        m.box(*xy(x,y),z,w,d,h,mat(material),rot_z=angle)
    def bed(x,y,w,d,r):
        # Quarter-circle ends, raised coping and inset soil surface.
        for inset,z,h,material in [(0,58.32,.34,"浅色石材"),(.32,58.66,.06,"草坪")]:
            pts=[]
            for i in range(4):
                for k in range(10):
                    t=(i+k/9)*math.pi/2
                    pts.append(xy(x+(w/2-r)*(1 if i in (0,3) else -1)+(r-inset)*math.cos(t),
                                  y+(d/2-r)*(1 if i<2 else -1)+(r-inset)*math.sin(t)))
            vs=[(*p,Z) for Z in (z,z+h) for p in pts]
            m.add(vs,[tuple(range(40,80))]+[(i,(i+1)%40,(i+1)%40+40,i+40) for i in range(40)],mat(material))
    bed(-23,35,25,15,7.3)
    bed(-3,52,15,11,5.3)
    bed(-32,59,9,10,4.3)
    for x,y in [(-31,35),(-26,31),(-15,35),(-5,54),(-32,59)]:
        for j in range(8):
            t=j*2.4
            a,b=xy(x+.58*math.sqrt(j)*math.cos(t),y+.58*math.sqrt(j)*math.sin(t))
            z=59.18+.18*math.sin(t)
            cyl(m,a,b,58.71,z,.56,.89,mat("灌木绿"),n=12)
            cyl(m,a,b,z,z+.47,.89,.22,mat("叶中绿" if j%2 else "黄杨绿篱"),n=12)
    for x,y in [(-25,45.5),(-15,45.5),(-18,58),(-4,42),(0,30)]:
        for side in (-1,1):box(x+side*1.22,y,58.32,.22,1,.41,"浅色石材")
        for i in range(7):box(x,y-.48+.16*i,58.73,3.3,.14,.08,"防腐木")
    for x in (-23,-10):
        for j in range(24):box(x-4.6+.4*j,24,58.32,.386,4,.046,"防腐木")
        for a in (-4.48,4.48):
            for b in (-1.8,1.8):box(x+a,24+b,58.366,.17,.17,2.62,"防腐木")
            box(x+a,24,60.986,.19,4.25,.18,"防腐木")
        for s in (-1,1):box(x,24+s*1.8,61.166,9.65,.16,.18,"防腐木")
        for k in range(19):box(x-4.5+k*.5,24,61.346,.15,4.32,.15,"防腐木")
    m.build(col,name="七舍 · 弧形花池与双廊")

def finish():
    from kb_buildings import _ccw
    from kb_dorm_facades import ENTRY_NORMAL
    from kb_stage import srgb
    col=bpy.data.objects["第一学生公寓"].users_collection[0]
    garden(col)
    glass=mat("带窗玻璃").copy()
    glass.name="KB · 憩苑窗玻璃"
    node=next(n for n in glass.node_tree.nodes if n.type=="BSDF_PRINCIPLED")
    node.inputs["Base Color"].default_value=srgb(67,97,119)
    node.inputs["Roughness"].default_value=.24
    node.inputs["Metallic"].default_value=.23
    g=json.loads((Path(__file__).resolve().parents[1]/"build/geo.json").read_text("utf8"))
    white=mat("白色线脚")
    metal=mat("银灰金属")
    for j,(bid,normal) in enumerate(ENTRY_NORMAL.items()):
        name="第"+"一二三四五六"[j]+"学生公寓"
        o=bpy.data.objects[name]
        for slot in o.material_slots:
            if "玻璃" in slot.material.name:slot.material=glass
        m=MeshBuilder(name+"门窗")
        base=min(v.co.z for v in o.data.vertices)+2.4
        ring=_ccw(next(b["ring"] for b in g["buildings"] if b["id"]==int(bid)))
        x,y,nx,ny,z=DOORS[j]
        for p,q in zip(ring,ring[1:]+ring[:1]):
            L=math.dist(p,q)
            if L<=13:continue
            a=math.atan2(q[1]-p[1],q[0]-p[0])
            u,v=math.cos(a),math.sin(a)
            if v*normal[0]-u*normal[1]<.7:continue
            n=round(L/3.8)
            w=L/n*(.60 if j==3 else .73)
            for i in range(n):
                t=L/n*(i+.5)
                def strip(s,d,h,W,D,H,M):
                    m.box(p[0]+u*(t+s)+v*d,p[1]+v*(t+s)-u*d,base+h,W,D,H,M,rot_z=a)
                for f in range(1,6):
                    h=3.2*f
                    front=.19 if j==3 else .44
                    for s in (-1,1):
                        strip(s*w*.26,front,h+.68,.044,.06,2.02,white)
                    if j!=3:
                        strip(0,.255,h+2.73,w+.14,.51,.125,white)
                        strip(0,.26,h+2.86,w,.49,.26,mat("浅灰铝板墙"))
                    else:
                        strip(0,.17,h+2.76,w+.16,.33,.105,metal)
        a=math.atan2(nx,-ny)
        depth=.77 if j==3 else (.93 if j<2 else 2.24)
        def part(s,d,h,w,b,H,M):
            m.box(x-ny*s+nx*d,y+nx*s+ny*d,z+h,w,b,H,M,rot_z=a)
        part(0,depth+.1,2.86,1.5,.065,.33,mat("蓝底标识"))
        # Seven-segment building numbers replace the tally marks.
        for k in ("bc","abdeg","abcdg","bcfg","acdfg","acdefg")[j]:
            s,h=[(0,.105),(.061,.053),(.061,-.053),(0,-.105),(-.061,-.053),(-.061,.053),(0,0)]["abcdefg".index(k)]
            part(s,depth+.144,3.025+h-.012 if not s else 3.025+h-.05,.122 if not s else .024,.02,.024 if not s else .1,white)
        for side in (-1,1):
            part(side*2.37,depth+.01,0,.39,.025,.68,mat("花岗岩"))
            part(side*2.37,depth+.02,1.28,.22,.035,.33,mat("蓝底标识"))
            part(side*1.54,.616,.09,.95,.048,2.22,glass)
            part(side*.52,.61,.1,.94,.035,.13,metal)
            part(side*1.54,.65,1.03,.94,.04,.065,white)
        # Tie each threshold into the highest existing walking surface.
        from mathutils import Vector
        scene=bpy.context.scene
        dg=bpy.context.evaluated_depsgraph_get()
        vs=[]
        end=1.09 if j==3 else 1.47
        for i in range(41):
            s=(i-20)*.065
            X,Y=x-ny*s,y+nx*s
            hit=scene.ray_cast(dg,Vector((X+nx*end,Y+ny*end,z+.45)),Vector((0,0,-1)))
            assert hit[0] and abs(hit[1].z-z)<.35,(name,i,hit[1])
            for off,h in ((.46,z+.011),(.73,z+.011),(end,hit[1].z+.007)):
                vs.append((X+nx*off,Y+ny*off,h))
        m.add(vs,[(i,i+1,i+4,i+3) for i in range(120) if i%3!=2],mat("花岗岩"))
        for k in (0,120):
            for i in (k,k+1):
                A,B=vs[i:i+2]
                m.add([A,B,(*B[:2],z-.55),(*A[:2],z-.55)],[(0,1,2,3)],mat("花岗岩"))
        m.build(col,name=name+" · 窗扇与门牌")
