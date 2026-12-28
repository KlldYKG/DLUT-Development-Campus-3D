"""R11.11. Inferred pickup aprons kept separate from the surveyed footprint."""
import bpy,math
from kb_living20 import surface,height,south,north,LINK,mat,GATE
from kb_common import MeshBuilder,box_between
PAV="憩苑 · 取餐外场与岗亭接坡（推定）"
RACK="憩苑 · 带棚取餐架（位置推定）"
def finish():
    col=bpy.data.objects[LINK].users_collection[0]
    rd=surface("道路与步道")
    ground=surface("地形 · 校区近景")
    # Pull each open boom assembly toward the curb, leaving the walking strip clear.
    gate_data=bpy.data.objects[GATE].data
    for side in (-1,1):
        t=-8.6+side*.85
        x,y=south(t,side*3.21)
        base=height(rd,x,y)
        moved=0
        for v in gate_data.vertices:
            dx,dy=v.co.x-x,v.co.y-y
            if abs(dx-.23*dy)<.29 and abs(.23*dx+dy)<.34:
                v.co.x+=side*.056
                v.co.y+=side*.244
                v.co.z+=.11 if v.co.z>base else -.03
                moved+=1
        assert moved==96,moved
    gate_data.update()
    bpy.context.view_layer.update()
    gate=surface(GATE)
    apron=surface(LINK)
    m=MeshBuilder(PAV)
    def strip(fn,a,b,c,d,zfn,material="花岗岩"):
        n=math.ceil(abs(b-a)/.24)
        w=math.ceil(abs(d-c)/.24)
        pts=[]
        for i in range(n+1):
            for j in range(w+1):
                t=a+(b-a)*i/n
                s=c+(d-c)*j/w
                p=fn(t,s)
                pts.append((*p,max(height(ground,*p)+.034,zfn(t,s,p))))
        m.add(pts,[(k,k+w+1,k+w+2,k+1) for k in range(n*(w+1)) if k%(w+1)!=w],mat(material))
        for edge in [pts[:w+1],pts[-w-1:],pts[::w+1],pts[w::w+1]]:
            L=len(edge)
            m.add(edge+[(x,y,h-.92) for x,y,h in edge],[(k,k+1,k+L+1,k+L) for k in range(L-1)],mat("浅色石材"))
    def mix(x,y,t):return x+(y-x)*min(1,max(0,t))
    # Public side behind north pickup bank, with a graded link to the existing sidewalk.
    def nz(x):return 57.405-.047*(x-396)
    def north_z(x,y,p):
        z=mix(nz(x),height(rd,x,140.37)+.008,(y-130.9)/9.47)
        return max(z,height(rd,*p)+.006)
    def world(x,y):return x,y
    strip(world,389.6,398.8,128.83,131,north_z)
    strip(world,393.9,395.9,131,140.37,north_z,"红砖人行道")
    # Rack on the campus side of the existing fence, leaving the parking row free.
    def front(x,y,p):
        return max(height(rd,*p)+.005,mix(height(rd,x,125.78)+.008,57.62,(y-125.78)/1.92))
    strip(world,389.65,393.25,125.78,128.82,front)
    # South outer walkway turns back to the footway west of the booth.
    def sz(t):return 71.545-.055*t
    def back(t,s,p):return sz(t)
    strip(south,-13.85,2.95,9.1,10.85,back,"红砖人行道")
    strip(south,-2.95,2.95,7.58,9.14,lambda t,s,p:sz(t)+.004)
    def corner(t,s,p):
        return max(height(rd,*p)+.006,mix(height(rd,*south(t,4.98))+.008,sz(t)+.004,(s-4.98)/4.12))
    strip(south,-13.85,-12.10,4.98,9.14,corner,"红砖人行道")
    # Two even rises between the gatehouse platform and the brick walkway.
    z=height(gate,*south(-6.01,7.2))
    assert 71.9<z<72.3
    def tread(t,s,p):
        return max(height(rd,*p)+.006,mix(height(rd,*south(t,5.06))+.006,z-.124,(s-5.06)/.86))
    strip(south,-6.57,-5.53,5.06,5.93,tread)
    strip(south,-6.57,-5.53,5.93,6.34,lambda *_:z-.124)
    strip(south,-6.57,-5.53,6.34,6.69,lambda *_:z)
    m.build(col,name=PAV)
    m=MeshBuilder(RACK)
    silver=mat("银灰金属")
    light=mat("白色钢构")
    dark=mat("深色金属")
    x,y=391.48,128.21
    for u in (-1.45,0,1.45):
        for v in (-.4,.4):
            m.box(x+u,y+v,57.6,.065,.065,2.07,silver)
    for i in range(4):
        h=57.88+i*.425
        m.box(x,y,h,2.96,.86,.045,silver)
        m.box(x,y-.415,h+.045,2.96,.035,.045,dark)
        for j in range(1,8):
            m.box(x-1.45+.3625*j,y,h+.045,.018,.76,.12,silver)
    for k in range(12):
        m.box(x-1.39+.253*k,y+.418,57.89,.023,.026,1.6,silver)
    m.box(x,y,59.66,3.14,1.05,.08,dark)
    m.box(x,y,59.74,3.21,1.1,.04,silver)
    m.build(col,name=RACK)
    m=MeshBuilder("岗亭")
    a=-math.atan(.23)
    def block(t,s,H,w,d,h,M):
        m.box(*south(t,s),H,w,d,h,M,rot_z=a)
    for side in (-1,1):
        block(-8.6,7.23+side*1.44,z+.87,4.12,.14,.09,light)
        block(-8.6,7.23+side*1.45,z+2.45,4.05,.06,.08,silver)
        block(-8.6+1.93*side,7.23,z+1.56,.13,.09,1.39,light)
        u=-8.6+side*.85
        v=side*3.21
        base=height(rd,*south(u,v))+.11
        u+=side*.056
        v+=side*.25688
        block(u,v,base+1.1,.25,.22,.27,dark)
        block(u-.13,v,base+1.19,.028,.15,.09,mat("采光玻璃"))
    for i in range(6):
        block(-8.55+i*.13,5.775,z+.23,.055,.035,.39,silver)
    block(-6.48,7.52,z+.94,.06,.035,.28,silver)
    m.build(col,name="憩苑南侧 · 岗亭细部与抬杆机头")
