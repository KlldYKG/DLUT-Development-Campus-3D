"""R11.2 model-space corrections. Applied before grading; raw map retained."""
import json,math

def fit(geo):
    roads={r["id"]:r["line"] for r in geo["roads"]+geo["paths"]+geo["steps"]}
    # Use the existing south entrance into the teaching courtyard.
    roads[1381503841][:]=[[105.33,-60.94],[104,-26],[104,54],[98,65],[49,65],
                           [42,59],[45,47],[67,16],[84,0],[87.55,-54.65]]
    roads[1381503830][1:5]=[[-285,-58],[-285,-110],[-291,-116],[-319.36,-116]]
    roads[1076344091][8:10]=[[146,-300.36],[140,-332],[129,-362.45]]
    roads[1076344094][1:6]=[[54,-350],[47,-345],[44,-339],[43,-326],[41,-321]]
    roads[1381476345][:2]=[[54,-350],[49,-358],[47,-385]]
    roads[1076344092][:]=[[129,-362.45],[97,-357]]
    roads[1381503832][0]=[-285,-81.17]
    roads[1076346768][-1]=[-318.2,-247.35]
    roads[1076344083][9:16]=[[165,-33],[157,-45],[148,-53],[139,-58],[135,-59],[125,-63],[115,-64]]
    roads[1381476338][-1]=[139,-58]
    interior=next(r for r in geo["roads"] if r["id"]==1381503841)
    interior["highway"]="service"
def trees(terrain,geo):
    water=[w["ring"] for w in geo["waters"]]
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from kb_landscape import remove_faces
    vertices=[];faces=[]
    for o in bpy.data.objects:
        if o.type!="MESH" or not any(c.name.startswith(("02","03","05")) for c in o.users_collection):continue
        walls=any(c.name.startswith("03") for c in o.users_collection)
        for f in o.data.polygons:
            if abs(f.normal.z)<.65:continue
            mat=o.data.materials[f.material_index].name if o.data.materials else ""
            if not walls and (not any(k in mat for k in ("沥青","人行道","园路","花岗岩","铺装","广场地砖","石材","混凝土","砂石")) or "土面" in mat):continue
            i=len(vertices)
            vertices.extend((p.x,p.y,0) for p in (o.matrix_world@o.data.vertices[j].co for j in f.vertices))
            faces.append(tuple(range(i,len(vertices))))
    tree=BVHTree.FromPolygons(vertices,faces)
    def clear(x,y,r):
        return tree.find_nearest(Vector((x,y,0)),r)[0] is None
    objects=[(o,json.loads(o["tree_records"])) for o in bpy.data.objects if "tree_records" in o]
    pits=[q["root"][:2] for q in json.loads((__import__("pathlib").Path(__file__).resolve().parents[1]/"config/clearance_repairs.json").read_text("utf8")) if q["action"]=="tree_pit"]
    occupied=[r["root"] for o,rs in objects for r in rs]
    log=[]
    for o,rs in objects:
        rejected=[]
        for t in rs:
            root=t["root"]
            x,y,z=root
            if not (-610<x<740 and -610<y<720) or clear(x,y,.23):continue
            if any(math.dist(root[:2],p)<.45 for p in pits):continue
            if "第六食堂" in o.name or "憩苑" in o.name:continue
            radius=.7 if "shrub" in t["kind"] else 1.6
            dest=None
            for dist in (2,3,4,5,6,8,10,12):
                for i in (2,6,0,4,1,3,5,7):
                    a=x+dist*math.cos(i*math.pi/4);b=y+dist*math.sin(i*math.pi/4)
                    if not clear(a,b,radius) or abs(terrain.h(a,b)-z)>2.5:continue
                    if any(q is not root and (q[0]-a)**2+(q[1]-b)**2<(radius*1.8)**2 for q in occupied):continue
                    if any(__import__("kb_common").point_in_poly(a,b,ring) for ring in water):continue
                    dest=[a,b,terrain.h(a,b)];break
                if dest:break
            log.append([o.name,root[:],dest])
            if not dest:rejected.append(t);continue
            delta=Vector(dest)-Vector(root)
            for j in range(*t["vertex"]):o.data.vertices[j].co+=delta
            root[:]=dest
        if rejected:remove_faces(o,rs,rejected)
        else:o["tree_records"]=json.dumps(rs)
        o.data.update()
    return log

def finish():
    """Final fit of the east terrain, C entrance verge, clock link and low crowns."""
    import bpy
    from mathutils import Vector
    from kb_ground_cover import mesh_bvh, DOWN
    from kb_common import MeshBuilder
    from kb_site import _poly_fill_ground
    road=bpy.data.objects["道路与步道"]
    for v in road.data.vertices:
        x,y,z=v.co
        factor=max(0,min(1,(17-math.hypot(x-151,y+47))/9))
        if factor:
            v.co.x+=factor*1.65
            v.co.y-=factor*1.95
    road.data.update()
    near=bpy.data.objects["地形 · 校区近景"]
    ground=mesh_bvh(near,near.data.polygons)
    def height(x,y):
        return ground.ray_cast(Vector((x,y,250)),DOWN)[0].z
    mb=MeshBuilder("钟楼西侧步道接缝")
    rim=[(19.95+2.25*math.cos(i*math.pi/16),-294.6+2.65*math.sin(i*math.pi/16)) for i in range(32)]
    mat=next(m for m in road.data.materials if "米色铺装" in m.name)
    _poly_fill_ground(mb,rim,height,.175,mat)
    mb.build(road.users_collection[0],name="钟楼西侧步道接缝")
    far=bpy.data.objects["地形 · 大黑山与外围"]
    street=mesh_bvh(road,[p for p in road.data.polygons if p.center.x>580 and p.center.y<-300 and
                         any(k in road.data.materials[p.material_index].name for k in ("沥青","人行道"))])
    far_bvh=mesh_bvh(far,far.data.polygons)
    cuts={}
    for i in range(1190,1450):
        for j in range(-870,-620):
            origin=Vector((i/2,j/2,200))
            p=street.ray_cast(origin,DOWN)[0]
            if p is None:continue
            q,_,idx,_=far_bvh.ray_cast(origin,DOWN)
            if q is not None and q.z>p.z-.05:
                for vid in far.data.polygons[idx].vertices:
                    cuts[vid]=max(cuts.get(vid,0),q.z-p.z+.09)
    for vid,dz in cuts.items():far.data.vertices[vid].co.z-=dz
    far.data.update()
    # Only the crowns move. Keep trunk bases, tree pits and route levels fixed.
    fixes=[(-198.40,-198.36,.48),(60.90,669.21,.70),(424.14,-79.55,.75),
           (43.43,-545.19,.80),(-30.50,-297.03,0)]
    for o in bpy.data.objects:
        if "tree_records" not in o:continue
        for r in json.loads(o["tree_records"]):
            x,y,z=r["root"]
            for a,b,dz in fixes:
                if math.hypot(x-a,y-b)>.05:continue
                for vi in range(*r["vertex"]):
                    co=o.data.vertices[vi].co
                    if dz:co.z+=dz*max(0,min(1,(co.z-z)/1.1))
                    else:co.xy=(x+.46*(co.x-x),y+.46*(co.y-y))
                o.data.update()

    fit_verge()

def fit_verge():
    import bpy
    from mathutils import Vector
    from kb_ground_cover import mesh_bvh,DOWN
    near=bpy.data.objects["地形 · 校区近景"]
    road=bpy.data.objects["道路与步道"]
    strip=mesh_bvh(road,[f for f in road.data.polygons if abs(f.center.x-151)<24 and abs(f.center.y+47)<25
                         and any(k in road.data.materials[f.material_index].name for k in ("沥青","人行道"))])
    bvh=mesh_bvh(near,near.data.polygons)
    edits={}
    for i in range(520,700):
        for j in range(-268,-108):
            origin=Vector((i/4,j/4,200))
            p=strip.ray_cast(origin,DOWN)[0]
            if p is None:continue
            q,_,idx,_=bvh.ray_cast(origin,DOWN)
            if q.z>p.z-.05:
                for vi in near.data.polygons[idx].vertices:
                    edits[vi]=max(edits.get(vi,0),q.z-p.z+.09)
    for vi,dz in edits.items():near.data.vertices[vi].co.z-=dz
    near.data.update()
    bvh=mesh_bvh(near,near.data.polygons)
    for o in bpy.data.objects:
        if "tree_records" not in o:continue
        rs=json.loads(o["tree_records"])
        for r in rs:
            x,y,z=r["root"]
            if math.hypot(x-165.016,y+45.291)>.05:continue
            p=bvh.ray_cast(Vector((x+3.5,y-1,200)),DOWN)[0]
            for vi in range(*r["vertex"]):o.data.vertices[vi].co+=p-Vector(r["root"])
            r["root"]=list(p)
            o.data.update()
            o["tree_records"]=json.dumps(rs)

    move_pair()

def move_pair():
    import bpy
    from mathutils import Vector
    from kb_ground_cover import mesh_bvh,DOWN
    near=bpy.data.objects["地形 · 校区近景"]
    bvh=mesh_bvh(near,near.data.polygons)
    for o in bpy.data.objects:
        if "tree_records" not in o:continue
        rs=json.loads(o["tree_records"])
        for r in rs:
            x,y,z=r["root"]
            for a,b,dest in [(158.968,-52.350,-62),(159.175,-53.541,-67)]:
                if math.hypot(x-a,y-b)>.05:continue
                p=bvh.ray_cast(Vector((164,dest,200)),DOWN)[0]
                for vi in range(*r["vertex"]):o.data.vertices[vi].co+=p-Vector(r["root"])
                r["root"]=list(p)
                o.data.update()
                o["tree_records"]=json.dumps(rs)
