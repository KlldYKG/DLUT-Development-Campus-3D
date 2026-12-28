"""R11.3. Local metric positions from roof outlines, not cadastral boundaries."""
import math

NE={1381995725,1465237222,1465237223,1465237242,1465237243,1465237245}

def fit(g):
    roads={r["id"]:r for r in g["roads"]}
    roads[1381995725]["line"]=roads[1381995725]["line"][:5]
    # A paved axis and two short lateral walks replace the guessed motor loop.
    lane=roads[1381503841]
    lane["line"]=[[87.55,-54.65],[83,-22],[81,26],[81,46],[81,76]]
    lane["highway"]="footway"
    g["roads"].remove(lane)
    g["paths"].append(lane)
    # Roof dimensions are indicative. Restore different proportions at each site.
    change={754:(-4,-1,.91,.88),756:(-3,0,.92,.91),759:(-9,3,.88,.94),
            761:(-5,0,.98,.96),772:(-20,7,.94,1.06),781:(-5,-3,.96,1.18)}
    for b in g["buildings"]:
        k=b["id"]-1384300000
        if k not in change:continue
        dx,dy,s,t=change[k]
        x,y=b["center"]
        b["ring"]=[[x+dx+s*(a-x),y+dy+t*(c-y)] for a,c in b["ring"]]
        b["center"]=[x+dx,y+dy]
        b["area"]*=s*t
    # Reference crop NW=(480,756); 0.465 m/px. Shorter blocks follow the lanes.
    rows=[(145,107,32),(230,104,30),(325,136,35),(424,166,25),
          (134,170,33),(228,166,26),(306,198,33),(400,218,27),
          (117,232,33),(205,230,22),(289,249,33),(380,274,24),
          (102,301,33),(206,288,26),(287,312,32),(367,330,23),
          (195,355,34),(270,377,23),(349,397,23)]
    for i,(u,v,length) in enumerate(rows):
        x,y=480+.465*u,756-.465*v
        angle=-.247
        co,si=math.cos(angle),math.sin(angle)
        ring=[[x+co*a*length/2-si*b*6.3,y+si*a*length/2+co*b*6.3]
              for a,b in ((-1,-1),(1,-1),(1,1),(-1,1),(-1,-1))]
        g["buildings"].append(dict(id=-1300-i,center=[x,y],ring=ring,area=length*12.6,
            building="residential",name=None,levels=3,height=None))

def court(mb,zm,mats):
    from kb_common import disc,annulus
    # Section-by-section plaza follows the curved B facade, leaving a tree margin.
    profile=[(-56,84,92),(-41,65,96),(-26,72,96),(-12,81,96),(-3,79,96),(5,69,96),
             (22,55,96),(40,45,96),(58,37,96),(69,34,96),(76,35,97)]
    for (y,l,r),(yy,ll,rr) in zip(profile,profile[1:]):
        n=math.ceil((yy-y)/1.4)
        verts=[];faces=[]
        for j in range(n+1):
            f=j/n
            for i in range(41):
                x=(l+(ll-l)*f)*(1-i/40)+(r+(rr-r)*f)*i/40
                b=y+f*(yy-y)
                verts.append((x,b,zm(x,b)+.19))
                if i*j:
                    a=len(verts)-1
                    faces.append((a-42,a-41,a,a-1))
        mb.add(verts,faces,mats["granite_light"])
    # Keep the entire bed above the tilted paving, including the uphill rim.
    start=len(mb.verts)
    disc(mb,75,54,0,5.1,mats["lawn_dark"],n=48)
    annulus(mb,75,54,0,5.1,5.65,mats["granite"],n=48)
    for i in range(start,len(mb.verts)):
        x,y,_=mb.verts[i]
        mb.verts[i]=(x,y,zm(x,y)+(.32 if i<start+49 else .35))

def finish(cols,mats):
    import bpy,json
    from mathutils import Vector
    from kb_ground_cover import mesh_bvh,DOWN
    from kb_common import MeshBuilder
    # Retain the bases of two roadside spruces and lift only the crowns.
    for o in bpy.data.objects:
        if 'tree_records' not in o:continue
        for r in json.loads(o["tree_records"]):
            x,y,z=r['root']
            for a,b,lift in [(305.92,636.04,.50),(593.38,-309.51,.91)]:
                if math.hypot(x-a,y-b)>.08:continue
                for i in range(*r["vertex"]):
                    v=o.data.vertices[i].co
                    v.z+=lift*max(0,min(1,(v.z-z)/1.05))
                o.data.update()
    # Bridge the detail transition outside the eastern road.
    near=bpy.data.objects["地形 · 校区近景"]
    far=bpy.data.objects["地形 · 大黑山与外围"]
    a=mesh_bvh(near,near.data.polygons)
    b=mesh_bvh(far,far.data.polygons)
    mb=MeshBuilder("东界缓坡")
    vs=[];fs=[]
    for y in range(-900,799,2):
        p=a.ray_cast(Vector((831.96,y,300)),DOWN)[0]
        q=b.ray_cast(Vector((893,y,300)),DOWN)[0]
        if p is None or q is None:raise ValueError(y)
        vs.extend([(831.96,y,p.z+.01),(893,y,q.z-.025)])
        j=len(vs)
        if j>2:fs.append((j-4,j-3,j-1,j-2))
    mb.add(vs,fs,mats["terrain_far"],smooth=True)
    mb.build(cols["terrain"],name="东侧地形过渡")
