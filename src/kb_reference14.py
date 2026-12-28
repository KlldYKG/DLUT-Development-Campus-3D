"""R11.4: trim the landing to the surveyed mesh edge; rebuild the NE facades."""
import bpy, bmesh, math
from mathutils import Vector
from kb_common import MeshBuilder
from kb_dorm_facades import seven_point

def landing():
    road=bpy.data.objects["道路与步道"]
    entry=bpy.data.objects["第七学生公寓 · 入口柱廊"]
    # Remove only the near-side rail span between the two existing posts.
    bm=bmesh.new()
    bm.from_mesh(road.data)
    target=[f for f in bm.faces if "浅色栏杆" in road.data.materials[f.material_index].name
            and (f.calc_center_median()-Vector((378.22,-109.12,54.09))).length<.13]
    assert len(target)==4,len(target)
    bmesh.ops.delete(bm,geom=list({v for f in target for v in f.verts}),context="VERTS")
    bm.to_mesh(road.data)
    bm.free()
    road.data.update()
    # Near edge of the mapped 2.4 m path. Recess the vertical face by 5 mm.
    nx,ny=24.11,87.94
    length=math.hypot(nx,ny)
    nx,ny=nx/length,ny/length
    def edge(x,y):return (x-319.76)*nx+(y+94.29)*ny-1.2
    m=entry.data
    moved=0
    for v in m.vertices:
        x,y,z=v.co
        if edge(x,y)<0 and y<-108:
            dist=(.005-edge(x,y))/(.28*nx+.96*ny)
            v.co.x+=.28*dist
            v.co.y+=.96*dist
            moved+=1
    assert moved==4,moved
    m.update()
    bottom,top,count,old=entry["entry_levels"]
    entry["entry_levels"]=[bottom,top,count,old+edge(*seven_point(old))/(.28*nx+.96*ny)+.001]
    # A flush cap closes the movement joint, without a vertical wall in the walk.
    mb=MeshBuilder("七舍收口")
    vs=[]
    for k in (-1.55,1.55):
        x,y=seven_point(old,k)
        for extra in (-.013,.012):
            s=(edge(x,y)+extra)/(.28*nx+.96*ny)
            vs.append((x-.28*s,y-.96*s,top+.001))
    mb.add(vs,[(0,1,3,2)],entry.data.materials[0])
    mb.build(entry.users_collection[0],name="七舍平台 · 压缝条")

def house(o,ground):
    a=-.247
    c,s=math.cos(a),math.sin(a)
    m=o.data
    wall=max(m.polygons,key=lambda p:p.area)
    base=min(m.vertices[i].co.z for i in wall.vertices)+3.2
    xx,yy,_=zip(*o.bound_box)
    x=(min(xx)+max(xx))/2
    y=(min(yy)+max(yy))/2
    half=round(max((v.co.x-x)*c+(v.co.y-y)*s for v in m.vertices)-.4,1)
    mb=MeshBuilder("东北住宅 · 瓦顶联排")
    def pt(u,v,h):return (x+c*u-s*v,y+s*u+c*v,base+h)
    def box(u,v,h,w,d,z,mat):
        px,py,pz=pt(u,v,h)
        mb.box(px,py,pz,w,d,z,mat,rot_z=a)
    def mat(name):return bpy.data.materials["KB · "+name]
    stucco=mat("暖黄墙面")
    dark=mat("深灰屋面")
    stone=mat("深灰石材")
    trim=mat("米黄墙面")
    tile=mat("灰红瓦屋面")
    glass=mat("窗玻璃")
    def grade(u,v):
        px,py,_=pt(u,v,0)
        return ground.ray_cast(Vector((px,py,250)),Vector((0,0,-1)))[0].z
    n=max(3,round(half*2/7))
    w=half*2/n
    levels=[]
    for j in range(n):
        u=-half+(j+.5)*w
        base=max(grade(u+k*w,v) for k in (-.49,0,.49) for v in (-6.6,0,6.6))-.4
        base=max(base,grade(u-w*.178,-6.9)+.05)
        levels.append(base)
        box(u,0,-5,w-.006,12.6,14.6,stucco)
        box(u,0,-5.05,w-.002,12.76,5.75,stone)
        for h in (.69,6.31,9.28):box(u,0,h,w,12.88,.16,trim)
        for side in (-1,1):
            for off in (-w/2+.23,w/2-.23):
                box(u+off,side*6.41,.76,.32,.32,8.65,trim)
                box(u+off,side*6.43,6.23,.46,.4,.26,stone)
            for level in range(3):
                for off in (-w*.178,w*.178):
                    h=level*3.2+.9
                    door=level==0 and off<0 and side==-1
                    if door:h=.18
                    tall=2.35 if door else 1.65
                    width=w*.285
                    box(u+off,side*6.345,h,width+.15,.095,tall+.12,dark)
                    box(u+off,side*6.405,h+.06,width,.055,tall,glass)
                    box(u+off,side*6.45,h+.055,.05,.045,tall,dark)
                    box(u+off,side*6.45,h+tall*.76,width,.05,.055,dark)
                    box(u+off,side*6.47,h-.05,width+.3,.34,.11,trim)
                    if door:
                        box(u+off,-6.78,2.76,width+.8,1.05,.18,tile)
                        box(u+off,-6.74,-2.8,width+.65,.94,2.97,stone)
                        for step in range(1,17):
                            v=-7.21-(step-.5)*.29
                            h=.17-step*.16
                            if base+h<grade(u+off,v)-.10:break
                            box(u+off,v,h-2.8,width+.45,.294,2.8,stone)
            # Shallow arch over the middle storey.
            for i in range(12):
                def band(k,d):
                    t=k/6-1
                    return pt(u+t*w*.365,side*6.49,5.92+.34*(1-t*t)+d)
                vs=[band(i,0),band(i+1,0),band(i+1,.15),band(i,.15)]
                mb.add(vs,[(0,1,2,3) if side<0 else (3,2,1,0)],stone)
        left=u-w/2-(.45 if j==0 else 0)
        right=u+w/2+(.45 if j==n-1 else 0)
        box((left+right)/2,0,9.46,right-left,13.64,.20,dark)
        a0=left+(3.05 if j==0 else 0)
        a1=right-(3.05 if j==n-1 else 0)
        vs=[pt(left,-6.82,9.66),pt(right,-6.82,9.66),pt(right,6.82,9.66),pt(left,6.82,9.66),pt(a0,0,11.96),pt(a1,0,11.96)]
        mb.add(vs,[(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)],tile)
        box((a0+a1)/2,0,11.92,a1-a0,.24,.17,tile)
        for slope in (-1,1):
            for k in range(1,15):
                t=k/15
                l=left+(a0-left)*t
                r=right+(a1-right)*t
                box((l+r)/2,slope*6.82*(1-t),9.66+2.3*t,r-l,.075,.052,tile)
        if j<n-1:
            box(right-.38,1,10.48,.46,.65,1.76,stone)
            box(right-.38,1,12.24,.62,.8,.13,tile)
    for side in (-1,1):
        base=levels[0 if side<0 else -1]
        for h in (1,4.2,7.4):
            for v in (-3,0,3):
                box(side*(half+.06),v,h,.14,1.55,1.55,dark)
                box(side*(half+.145),v,h+.07,.045,1.42,1.41,glass)
    o["floor_levels"]=levels
    tmp=mb.build(o.users_collection[0])
    o.data=tmp.data
    bpy.data.objects.remove(tmp,do_unlink=True)
    if not m.users:bpy.data.meshes.remove(m)
    o["eaves_model_m"]=9.66
    o["floors_inferred"]=3

def finish():
    landing()
    b=bpy.data.objects["周边住宅.011"]
    assert abs(b.bound_box[0][0]+395)<1
    for v in b.data.vertices:v.co.y+=1.85
    b.data.update()
    homes=[o for o in bpy.data.objects if o.name.startswith("东北住宅")]
    assert len(homes)==19
    from mathutils.bvhtree import BVHTree
    ground=BVHTree.FromObject(bpy.data.objects["地形 · 校区近景"],bpy.context.evaluated_depsgraph_get())
    for o in homes:house(o,ground)
