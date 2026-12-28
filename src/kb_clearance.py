"""Apply reviewed trunk clearance decisions without changing RNG consumption."""
import json,bisect
from pathlib import Path
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from kb_common import MeshBuilder,disc,annulus
ROOT=Path(__file__).resolve().parents[1]


def repair(col,mats):
    rules=json.loads((ROOT/'config/clearance_repairs.json').read_text(encoding='utf8'))
    # Rebind randomized plant variants to the reviewed planting sites.
    roots=[(o.name,t["root"]) for o in bpy.data.objects if "tree_records" in o for t in json.loads(o["tree_records"])]
    for q in rules[:]:
        if not q["object"].startswith("植被"):
            continue
        shrub="shrub" in q["object"]
        matches=[(n,r) for n,r in roots if n.startswith("植被") and ("shrub" in n)==shrub
                 and sum((a-b)**2 for a,b in zip(q["root"][:2],r[:2])) < (.41 if shrub else .01)**2]
        if len(matches)==1:
            q["object"],q["root"]=matches[0]
        elif not matches and q["reason"][0][0]=="building":
            print("Vacated planting site",q["root"])
            rules.remove(q)
    from kb_dorm_facades import seven_point
    from kb_common import dist_point_seg
    start, end = seven_point(.4), seven_point(13.24)
    existing={(rule["object"],*rule["root"]) for rule in rules}
    for plant in bpy.data.objects:
        if "tree_records" not in plant:
            continue
        for entry in json.loads(plant["tree_records"]):
            x,y,z=entry["root"]
            if (plant.name,x,y,z) in existing:
                continue
            if ((x-373)/29)**2+((y+44)/23)**2<1 or (338<x<353 and -55<y<-33):
                rules.append(dict(object=plant.name,root=[x,y,z],action="remove",reason="R11.1 west portico and hall"))
            elif dist_point_seg(x,y,*start,*end) < 2.25:
                rules.append(dict(object=plant.name,root=[x,y,z],action="remove",
                                  reason="七舍门厅至南侧既有通道的连接带"))
    logs=[];mb=MeshBuilder('明确树池')
    paving=[]
    for o in bpy.data.objects:
        if o.type=='MESH' and any(c.name.startswith(('02','05')) for c in o.users_collection) and 'tree_records' not in o:
            paving.append((o,BVHTree.FromPolygons([o.matrix_world@v.co for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])))
    for o in list(bpy.data.objects):
        if 'tree_records' not in o:continue
        records=json.loads(o['tree_records']);removed=[];kept=[]
        for r in records:
            rule=next((q for q in rules if q['object']==o.name and sum((a-b)**2 for a,b in zip(q['root'][:2],r['root'][:2]))<.0001),None)
            if rule is None:
                kept.append(r);continue
            logs.append(dict(rule,root=r["root"],found=True))
            if rule['action']=='remove':
                removed.extend(range(*r['face']));continue
            kept.append(r)
            x,y,z=r['root'];levels=[]
            for obj,bvh in paving:
                p,n,idx,d=bvh.ray_cast(Vector((x,y,z+.9)),Vector((0,0,-1)),1.8)
                if p is not None and abs(n.z)>.6:levels.append(p.z)
            if not levels:raise ValueError(f'Missing tree pit surface {x},{y}')
            h=max(levels)+.035;radius=rule['radius']
            disc(mb,x,y,h,radius,mats['lawn_dark'],n=24)
            annulus(mb,x,y,h+.018,radius,radius+.10,mats['granite'],n=24)
        if removed:
            removed=sorted(set(removed));skip=set(removed);mesh=o.data
            faces=[tuple(f.vertices) for f in mesh.polygons if f.index not in skip]
            mats0=list(mesh.materials)
            info=[(f.material_index,f.use_smooth) for f in mesh.polygons if f.index not in skip]
            new=bpy.data.meshes.new(mesh.name+'_clear')
            new.from_pydata([tuple(v.co) for v in mesh.vertices],[],faces)
            for mat in mats0:new.materials.append(mat)
            for f,(idx,smooth) in zip(new.polygons,info):f.material_index=idx;f.use_smooth=smooth
            new.update();o.data=new
            if mesh.users==0:bpy.data.meshes.remove(mesh)
            for r in kept:r['face']=[i-bisect.bisect_left(removed,i) for i in r['face']]
        o['tree_records']=json.dumps(kept)
    if len(logs)!=len(rules):
        print("missing", [q["root"] for q in rules if not any(t["root"][:2]==q["root"][:2] for t in logs)])
        raise ValueError(f'Reviewed tree decisions no longer match model: {len(logs)}/{len(rules)}')
    mb.build(col,name='树池 · 通行带避让')
    return logs
