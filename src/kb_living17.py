"""Follow the actual courtyard mesh, including its crossfall."""
import json,math,bpy
from mathutils import Vector
from kb_common import MeshBuilder
from kb_ground_cover import mesh_bvh,DOWN
from kb_living15 import mat

ROUTES=[((477,84),(481,38)),((479.087,60),(505,65.65))]

def finish():
    court=bpy.data.objects["憩苑 · 柏油路网与停车"]
    data=court.data
    def selected(name):
        return [p for p in data.polygons if data.materials[p.material_index]==mat(name)]
    def height(tree,x,y):
        p=tree.ray_cast(Vector((x,y,60)),DOWN)[0]
        return p.z if p else None
    brick=mesh_bvh(court,selected("红砖人行道"))
    ring={i for f in selected("浅色石材") if math.hypot(f.center.x-432.5,f.center.y-59)<6.5 for i in f.vertices}
    assert len(ring)==56,len(ring)
    for i in ring:
        p=data.vertices[i].co
        p.z=height(brick,p.x,p.y)+.012
    data.update()
    lawn=mesh_bvh(court,selected("草坪"))
    road=mesh_bvh(court,selected("沥青路面"))
    # Move juniper clear of path edge, within the same patch.
    for obj in bpy.data.objects:
        if "tree_records" not in obj:continue
        rec=json.loads(obj["tree_records"])
        for r in rec:
            if math.dist(r["root"][:2],(480,64))<.01:
                dst=Vector((482,65,height(lawn,482,65)+.015))
                for i in range(*r["vertex"]):obj.data.vertices[i].co+=dst-Vector(r["root"])
                r["root"]=list(dst)
                obj["tree_records"]=json.dumps(rec)
                obj.data.update()
    old=bpy.data.objects["憩苑东园 · 横向园径"]
    mb=MeshBuilder("东园")
    for j,(a,b) in enumerate(ROUTES):
        x,y=a
        dx,dy=b[0]-x,b[1]-y
        L=math.hypot(dx,dy)
        ux,uy=dx/L,dy/L
        widths=[-.99,-.85,0,.85,.99]
        rows=[]
        for w in widths:
            def pt(t):return x+t*ux-w*uy,y+t*uy+w*ux
            lo=0 if j else next(i*.02 for i in range(300) if height(lawn,*pt(i*.02)))
            hi=next(L-i*.02 for i in range(300) if height(lawn,*pt(L-i*.02)))
            assert .9<L-hi<5,(j,w,L-hi)
            z0=height(lawn,*pt(lo))+.026
            z1=height(lawn,*pt(hi))+.026
            vs=[]
            if not j:vs.extend([(*pt(lo-1.4),height(road,*pt(lo-1.4))+.004),(*pt(lo-.18),z0)])
            for i in range(121):
                t=lo+(hi-lo)*i/120
                X,Y=pt(t)
                vs.append((X,Y,height(lawn,X,Y)+.026+(.009*max(0,1-t/2) if j else 0)))
            vs.extend([(*pt(hi+.18),z1),(*pt(hi+1.4),height(road,*pt(hi+1.4))+.004)])
            rows.append(vs)
        for k,(s,t) in enumerate(zip(rows,rows[1:])):
            n=len(s)
            mb.add(s+t,[(i,i+1,n+i+1,n+i) for i in range(n-1)],mat("浅色石材" if k in (0,3) else "红砖人行道"))
    col=old.users_collection[0]
    name=old.name
    bpy.data.objects.remove(old,do_unlink=True)
    mb.build(col,name=name)
