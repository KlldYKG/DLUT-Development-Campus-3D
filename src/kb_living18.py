"""Living quarter service frontage and canteen forecourt."""
import bpy,math
from kb_common import MeshBuilder,add_sign_text,box_between
from kb_living15 import mat,xy,DOORS

def lot(u,v):
    return 317+.968*u+.251*v,-200-.251*u+.968*v
def grade(u,v):
    return 71.67-.00035*u+.008*v

def parking():
    o=bpy.data.objects["第六食堂 · 台地/坡道/停车/花池"]
    d=o.data
    slab=next(f for f in d.polygons if 176<f.area<179 and f.normal.z>.95 and f.center.y<-200 and d.materials[f.material_index]==mat("沥青路面"))
    start=min(slab.vertices)-4
    assert d.materials[d.polygons[slab.index+23*6].material_index]==mat("白漆")
    # 1 asphalt slab, 12 stripes, 2 groups of five accessibility markings.
    for k in range(23):
        low,high=[(-.64,0),(.006,.014),(.003,.009),(.011,.018)][0 if not k else 1 if k<=12 else 2 if k in (13,18) else 3]
        for i in range(8):
            p=d.vertices[start+8*k+i].co
            u=(.968*(p.x-317)-.251*(p.y+200))/1.000025
            v=(.251*(p.x-317)+.968*(p.y+200))/1.000025
            p.z=grade(u,v)+(low if i<4 else high)
    m=MeshBuilder("停车细部")
    for j,bay in enumerate((1,4,6)):
        u=(bay+.5)*2.62
        v=-2.5
        for k in range(3):
            for i in range(8):
                p=d.vertices[start+8*(23+j*3+k)+i].co
                X,Y=lot(u,v)
                du=(.968*(p.x-X)-.251*(p.y-Y))/1.000025
                dv=(.251*(p.x-X)+.968*(p.y-Y))/1.000025
                p.x,p.y=lot(u+dv,v-du)
                p.z=grade(u+dv,v-du)+[(.25,.87),(.87,1.39),(1.39,1.45)][k][int(i>=4)]
        def pos(s,t,h):
            return (*lot(u+s,v+t),grade(u+s,v+t)+h)
        for a in (-1,1):
            for b in (-1,1):
                # Tyres with inset hubs, oriented across the car.
                for radius,depth,material in [(.306,.23,"深色金属"),(.18,.25,"银灰金属")]:
                    points=[]
                    for side in (-1,1):
                        for i in range(16):
                            t=math.tau*i/16
                            points.append(pos(a*.81+side*depth/2,b*1.39+radius*math.cos(t),.306+radius*math.sin(t)))
                    m.add(points,[tuple(range(15,-1,-1)),tuple(range(16,32))]+[(i,(i+1)%16,(i+1)%16+16,i+16) for i in range(16)],mat(material))
                m.box(*pos(a*.61,b*2.18,.57),.41,.05,.16,mat("白色线脚" if b>0 else "红花"),rot_z=math.atan2(-.251,.968))
    d.update()
    m.build(o.users_collection[0],name="食堂南侧 · 车轮及灯组")

def entrance():
    o=bpy.data.objects["第六食堂 · 米黄面砖圆厅餐厅"]
    d=o.data
    steps=[f for f in d.polygons if f.normal.z>.99 and abs(f.center.x-341.5)<.01 and -196<f.center.y<-194 and 1.86<f.area<1.88]
    assert len(steps)==3
    for k,f in enumerate(sorted(steps,key=lambda f:f.center.y)):
        first=min(f.vertices)-4
        for i in range(8):
            p=d.vertices[first+i].co
            p.z=71.55 if i<4 else 71.588+(k+1)*.07066667
    d.update()
    m=MeshBuilder("食堂门前")
    m.box(341.5,-194.0,71.55,5.2,1.16,.25,mat("浅色石材"))
    for side in (-1,1):
        for x in (.47,1.54):
            m.box(341.5+side*x,-193.48,71.85,.88,.045,2.54,mat("憩苑窗玻璃"))
        for x in (1.03,2.04):
            m.box(341.5+side*x,-193.57,71.8,.075,.1,2.64,mat("白色钢构"))
        m.box(341.5+side*.15,-193.64,72.65,.05,.12,.6,mat("银灰金属"))
        for y,h in [(-195.41,71.6587),(-194.75,71.8),(-193.85,71.8)]:
            m.box(341.5+side*2.47,y,h,.06,.06,.91,mat("银灰金属"))
        x=341.5+side*2.47
        for a,b in [((-195.41,72.5687),(-194.75,72.71)),((-194.75,72.71),(-193.85,72.71))]:
            box_between(m,(x,*a),(x,*b),.068,.068,mat("银灰金属"))
    m.box(341.5,-193.57,73.98,4.12,.1,.075,mat("白色钢构"))
    # Retain the ochre masonry and lighten the dark curtain wall.
    for slot in o.material_slots:
        if slot.material==mat("茶灰反射玻璃"):slot.material=mat("憩苑窗玻璃")
    m.build(o.users_collection[0],name="六食堂南门 · 门厅平台及扶手")

def shops():
    col=bpy.data.objects["第三学生公寓"].users_collection[0]
    m=MeshBuilder("生活服务")
    x,y,nx,ny,z=DOORS[2]
    angle=math.atan2(nx,-ny)
    def at(t,b):return x-ny*t+nx*b,y+nx*t+ny*b
    def sign(label,p,h,angle,size):
        obj=add_sign_text(col,"憩苑导视 · "+label,label,(*p,h),(math.pi/2,0,angle),size,mat("白色线脚"),extrude=.014,spacing=1.08)
        if obj is None or obj.type!="MESH":raise RuntimeError(label)
    def piece(t,b,h,W,D,H,M):
        m.box(*at(t,b),54.14+h,W,D,H,mat(M),rot_z=angle)
    t=11.88
    piece(t,.30,2.46,14.4,.62,.59,"蓝底标识")
    sign("大学生超市",at(t,.64),56.89,angle,.51)
    for s in (-5.45,-1.82,1.82,5.45):
        q=t+s
        piece(q,.22,.04,3.55,.35,2.42,"浅灰铝板墙")
        door=s>5
        h=.06 if door else .85
        piece(q,.415,h,2.83,.06,2.42-h,"憩苑窗玻璃")
        for a in (-1.41,0,1.41):piece(q+a,.46,h,.06,.055,2.42-h,"白色线脚")
        piece(q,.46,2.03,2.85,.055,.06,"白色线脚")
        if door:
            for a in (-.12,.12):piece(q+a,.52,.94,.045,.09,.46,"银灰金属")
            piece(q,.54,-.09,3,.92,.15,"花岗岩")
        else:
            for i in range(-5,6):piece(q+.23*i,.47,h,.016,.025,1.16,"银灰金属")
            piece(q,.34,.76,3,.43,.09,"浅色石材")
    # Second-floor service directory. No independent street doors.
    a=math.atan2(-.28,.96)
    for u,label in [(7.375,"便利店"),(14.875,"咖啡")]:
        m.box(*xy(u,-.24),53.76,6.8,.18,.60,mat("蓝底标识"),rot_z=a)
        sign(label,xy(u,-.36),54.06,a,.44)
        for offset in (-1.875,1.875):
            for i in (-1,1):
                m.box(*xy(u+offset+i*.81,-.235),54.4,.065,.071,2.77,mat("银灰金属"),rot_z=a)
            m.box(*xy(u+offset,-.245),56.57,3.36,.07,.06,mat("白色线脚"),rot_z=a)
    m.build(col,name="憩苑 · 三舍超市与七舍二层服务指引")

def court():
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    obj=bpy.data.objects["憩苑 · 柏油路网与停车"]
    tree=BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())
    m=MeshBuilder("院内停车")
    for i in range(9):
        x=459.3+2.6*i
        for side in (-1,1):
            X=x+side*.71
            z=tree.ray_cast(Vector((X,22.55,53.6)),Vector((0,0,-1)))[0].z
            m.box(X,22.55,z-.015,.58,.16,.125,mat("深色金属"))
            m.box(X,22.55,z+.11,.24,.157,.008,mat("白色标线"))
            if i not in (1,3,5,7):continue
            for y in (23.08,25.82):
                for r,w,material in [(.292,.24,"深色金属"),(.163,.252,"银灰金属")]:
                    vs=[]
                    for s in (-1,1):
                        for k in range(16):
                            t=math.tau*k/16
                            vs.append((x+.815*side+s*w/2,y+r*math.cos(t),z+.29+r*math.sin(t)))
                    m.add(vs,[tuple(range(15,-1,-1)),tuple(range(16,32))]+[(k,(k+1)%16,(k+1)%16+16,k+16) for k in range(16)],mat(material))
    m.build(obj.users_collection[0],name="五舍北侧 · 车轮和限位挡块")

def finish():
    court()
    parking()
    entrance()
    shops()
    for font in list(bpy.data.fonts):
        if not font.users and font.filepath.endswith("msyhbd.ttc"):
            bpy.data.fonts.remove(font)
