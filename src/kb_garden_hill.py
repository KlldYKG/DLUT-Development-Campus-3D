"""Planting around the reading garden, stone park, and mapped hillside walks."""
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from kb_common import MeshBuilder, box_between, cyl, dist_point_seg, ellipse_ring, fill_ring, point_in_poly, resample_line
from kb_landscape import inside, remove_faces
from kb_nature import add_blob, add_tree
from kb_plazas import YINGLAN_CIRCLES

ROOT = Path(__file__).resolve().parents[1]
BOOK = (144, -108, 204, -69)
STONE = (51, -264, 222, -98)
HILL = (-231, 137, -83, 427)
BOXES = (BOOK, STONE, HILL)
HARD = ("沥青", "人行道", "园路", "花岗岩", "石材", "铺装", "广场地砖")
UP = Vector((0, 0, 1))
HILL_IDS = {1381450445, 1381450446}
STONE_IDS = {1381476340, 1381476341, 1381476342, 1381476336}
GARDEN_NAME = "???? ? ??????????"


def hill_walks(geo):
    return {route["id"]: route["line"] for k in ("paths", "steps") for route in geo[k]
            if route["id"] in HILL_IDS}


def distance_to_line(x, y, line):
    return min(dist_point_seg(x, y, *a, *b) for a, b in zip(line, line[1:]))


def focus(geo):
    park = next(p["ring"] for p in geo["parks"] if p["name"] == "趣石园")
    walks = hill_walks(geo)

    def zone(x, y):
        if inside(x, y, BOOK):
            return "樱兰书驿"
        if inside(x, y, STONE) and (point_in_poly(x, y, park) or min(
                dist_point_seg(x, y, *a, *b) for a, b in zip(park, park[1:])) < 3.0):
            return "趣石园"
        if inside(x, y, HILL) and min(distance_to_line(x, y, line)
                                     for line in walks.values()) < 8.0:
            return "锦屏山"
        return None

    return zone


def road_meshes(flat=False):
    verts, faces, hard = [], [], []
    for name in ("道路与步道", GARDEN_NAME, "樱兰书驿 · 三圆园路与阅读空间"):
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        for face in obj.data.polygons:
            if abs(face.normal.z) < .55:
                continue
            center = face.center
            if not any(inside(center.x, center.y, (a-6,b-6,c+6,d+6)) for a,b,c,d in BOXES):
                continue
            mat = obj.data.materials[face.material_index].name
            paved = any(word in mat for word in HARD)
            if flat and not paved:
                continue
            start = len(verts)
            for i in face.vertices:
                p = obj.matrix_world @ obj.data.vertices[i].co
                verts.append((p.x, p.y, 0.0 if flat else p.z))
            faces.append(tuple(range(start, len(verts))))
            hard.append(paved)
    return BVHTree.FromPolygons(verts, faces), hard


def pavement_samples(geo):
    zone = focus(geo)
    paving, hard = road_meshes()
    points = defaultdict(list)
    walks = hill_walks(geo)
    for x0, y0, x1, y1 in BOXES:
        for iy in range(math.ceil((y1-y0)/.55)):
            y = y0+(iy+.5)*.55
            for ix in range(math.ceil((x1-x0)/.55)):
                x = x0+(ix+.5)*.55
                name = zone(x, y)
                if name is None:
                    continue
                if name == "锦屏山":
                    d = {k: distance_to_line(x, y, line) for k, line in walks.items()}
                    if d[1381450446] < 2.1:
                        name = "锦屏山 · 台阶段"
                    elif d[1381450445] < 2.0:
                        name = "锦屏山 · 山脊步道"
                    else:
                        continue
                p, _, index, _ = paving.ray_cast(Vector((x, y, 320)), -UP)
                if p is not None and hard[index]:
                    points[name].append(p)
    return points


def vegetation_hits(points):
    verts, faces, owners = [], [], []
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        if "tree_records" in obj:
            ranges = [(r["face"], tuple(r["root"])) for r in json.loads(obj["tree_records"])
                      if any(inside(*r["root"][:2], (a-10,b-10,c+10,d+10)) for a,b,c,d in BOXES)]
        elif obj.name.startswith("R10.1 · 地被"):
            ranges = [((0,len(obj.data.polygons)), ())]
        else:
            continue
        if not ranges:
            continue
        offset = len(verts)
        verts.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        for interval, root in ranges:
            for i in range(*interval):
                faces.append(tuple(offset+v for v in obj.data.polygons[i].vertices))
                owners.append((obj.name, root))
    bvh = BVHTree.FromPolygons(verts, faces)
    hits = {}
    for name, probes in points.items():
        hits[name] = defaultdict(list)
        for p in probes:
            loc, _, face, _ = bvh.ray_cast(p + UP*.08, UP, 2.12)
            if loc is not None:
                hits[name][owners[face]].append((p, loc))
    return hits


def report(points, hits):
    return {name: dict(samples=len(probes), blocked=sum(map(len, hits[name].values())),
                       plants=[dict(object=obj, root=root, samples=len(impacts))
                               for (obj, root), impacts in sorted(hits[name].items())])
            for name, probes in points.items()}


def clear_vegetation(points, paving, terrain):
    edits = []
    for _ in range(8):
        by_plant = defaultdict(list)
        for collisions in vegetation_hits(points).values():
            for key, impacts in collisions.items():
                by_plant[key].extend(impacts)
        if not by_plant:
            return edits
        by_mesh = defaultdict(dict)
        for (obj, root), impacts in by_plant.items():
            if not root:
                raise RuntimeError(f"Ground cover obstructs pavement: {obj}")
            by_mesh[obj][root] = impacts
        for obj_name, impacts_by_root in by_mesh.items():
            obj = bpy.data.objects[obj_name]
            records = json.loads(obj["tree_records"])
            rejected = []
            for r in records:
                root = tuple(r["root"])
                if root not in impacts_by_root:
                    continue
                impacts = impacts_by_root[root]
                ground_hit = min(hit.z-root[2] for _, hit in impacts)
                setback = paving.find_nearest((*root[:2],0))[3]
                # Keep the confirmed evergreen groups on the islands.
                destinations = {(160.1,-82.7):(157.2,-82.1), (177.0,-90.1):(179.0,-94.2),
                                (159.8,-79.4):(157.2,-78.7)}
                destination = destinations.get(tuple(round(v,1) for v in root[:2]))
                if destination is not None:
                    x,y = destination
                    dz = terrain.h(x,y)-terrain.h(*root[:2])
                    for i in range(*r["vertex"]):
                        obj.data.vertices[i].co += Vector((x-root[0],y-root[1],dz))
                    r["root"] = [x,y,root[2]+dz]
                    edits.append(dict(object=obj_name,root=root,destination=destination,
                                      action="移入圆岛种植面"))
                    continue
                if r["kind"].startswith("shrub") or setback < .30 or ground_hit < .40:
                    rejected.append(r)
                    edits.append(dict(object=obj_name, root=root, action="移除侵入通行面的模型植株"))
                    continue
                lift = max(p.z + 2.27 - hit.z for p, hit in impacts)
                for i in range(*r["vertex"]):
                    v = obj.data.vertices[i].co
                    v.z += lift * min(1.0, max(0.0, (v.z-root[2])/.46))
                edits.append(dict(object=obj_name, root=root, action="抬高低枝", metres=round(lift,3)))
            if rejected:
                remove_faces(obj, records, rejected)
            else:
                obj["tree_records"] = json.dumps(records)
            obj.data.update()
    if any(vegetation_hits(points).values()):
        raise RuntimeError("Garden and hill clearance did not converge")
    return edits


def revise(geo, terrain, col, mats):
    rng = random.Random(100109)
    paving, _ = road_meshes(flat=True)
    zone = focus(geo)
    roots = [r["root"][:2] for o in bpy.data.objects if "tree_records" in o
             for r in json.loads(o["tree_records"])]
    rock_obj = bpy.data.objects["趣石园 · 景石群"]
    rock_tree = BVHTree.FromPolygons(
        [(v.co.x,v.co.y,0) for v in rock_obj.data.vertices],
        [tuple(f.vertices) for f in rock_obj.data.polygons])
    trees = MeshBuilder("R10.1 · 樱树与纪念林")
    shrubs = MeshBuilder("R10.1 · 地被与低矮灌木")
    litter = MeshBuilder("R10.1 · 林下落叶层")
    counts = Counter()

    def clear_edge(x,y,radius):
        return paving.find_nearest((x,y,0))[3] > radius

    def tree(group, kind, x, y, scale, margin, dz=0):
        if not clear_edge(x,y,margin) or any(math.hypot(x-a,y-b)<2.6 for a,b in roots):
            return
        if group == "趣石园玉兰" and rock_tree.find_nearest((x,y,0))[3] < 1.2:
            return
        z = terrain.h(x,y) + dz
        if kind in ("magnolia","deciduous"):
            start_v,start_f=len(trees.verts),len(trees.faces)
            cyl(trees,x,y,z-.1,z+2.7*scale,.083*scale,.038*scale,mats["bark"],n=7)
            from kb_common import box_between
            for k in range(7):
                a = math.tau*k/7 + rng.uniform(-.25,.25)
                ox,oy = math.cos(a)*.83*scale, math.sin(a)*.83*scale
                h = rng.uniform(1.84,2.85)*scale
                box_between(trees,(x,y,z+1.08*scale),(x+ox,y+oy,z+h),
                            .041*scale,.041*scale,mats["bark"])
                if kind == "deciduous":
                    box_between(trees,(x+ox*.55,y+oy*.55,z+h*.95),
                                (x+ox*1.42,y+oy*1.42,z+(h+.49*scale)),
                                .023*scale,.023*scale,mats["bark"])
                    continue
                for i in range(3):
                    add_blob(trees,x+ox+rng.uniform(-.24,.24),y+oy+rng.uniform(-.24,.24),
                             z+h+rng.uniform(-.16,.27),.17*scale,.13*scale,.19*scale,
                             mats["leaf_cherry"],rng,.10)
            if kind == "magnolia":
                for a in (0,math.tau/3,2*math.tau/3):
                    sx,sy=x+math.cos(a)*.65,y+math.sin(a)*.65
                    box_between(trees,(sx,sy,terrain.h(sx,sy)),(x,y,z+.98*scale),
                                .046,.046,mats["wood"])
            if not hasattr(trees,"tree_records"):
                trees.tree_records=[]
            trees.tree_records.append(dict(kind=kind,root=[x,y,z],scale=scale,
                vertex=[start_v,len(trees.verts)],face=[start_f,len(trees.faces)]))
        else:
            add_tree(trees,mats,kind,x,y,z,scale,rng)
        roots.append((x,y))
        counts[group]+=1

    def low(group,x,y,radius,height,material,dz=0,inner_bed=False):
        if not inner_bed and not clear_edge(x,y,radius*1.25+.24):
            return
        if zone(x,y) is None or any(math.hypot(x-a,y-b)<.36 for a,b in roots):
            return
        if zone(x,y) == "趣石园" and rock_tree.find_nearest((x,y,0))[3] < radius*.5:
            return
        z=terrain.h(x,y)+dz
        add_blob(shrubs,x,y,z+height*.40,radius,radius*.82,height*.62,mats[material],rng,.12)
        counts[group]+=1

    # The two existing evergreen groves remain. Use beds and soft margins around them.
    for x,y,k,s in ((151,-71,"cherry",.70),(179,-72,"cherry_pink",.70),
                    (191,-105,"cherry",.72),(174,-105,"cherry_pink",.70),
                    (153,-89,"cherry",.70),(200,-88,"cherry_pink",.67)):
        tree("樱兰书驿早樱与晚樱",k,x,y,s,2.65)
    for i in (0,2):
        cx,cy,r=YINGLAN_CIRCLES[i]
        for _ in range(160 if i==2 else 75):
            a=rng.uniform(0,math.tau)
            d=(r-2.3)*math.sqrt(rng.random())
            x,y=cx+d*math.cos(a),cy+d*math.sin(a)
            low("樱兰书驿二月兰",x,y,rng.uniform(.17,.37),rng.uniform(.08,.19),
                rng.choice(("flower_purple","flower_purple","leaf_shrub")),.214)
    cx,cy,_=YINGLAN_CIRCLES[1]
    for j,(a, r) in enumerate(((1.1,1.84),(2.1,1.86),(3.75,1.78),(5.1,1.85),(6.05,1.80))):
        if j == 1:
            low("樱兰书驿红豆杉",cx+r*math.cos(a),cy+r*math.sin(a),
                .34,.82,"leaf_shrub",.216,inner_bed=True)
        else:
            low("樱兰书驿小叶黄杨球",cx+r*math.cos(a),cy+r*math.sin(a),
                .29,.44,"leaf_shrub",.216,inner_bed=True)
        for _ in range(9):
            x=cx+r*math.cos(a)+rng.uniform(-.42,.42)
            y=cy+r*math.sin(a)+rng.uniform(-.42,.42)
            low("樱兰书驿中华景天",x,y,.15,.085,"lawn_light",.212,inner_bed=True)

    # The campus report confirms a magnolia memorial planting. Coordinates are illustrative.
    for x,y in ((181,-147),(184,-155),(188,-161),(192,-169),(188,-177),(194,-182),
                (183,-187),(178,-165),(171,-170),(177,-176),(185,-172)):
        if zone(x,y) == "趣石园":
            tree("趣石园玉兰","magnolia",x,y,rng.uniform(.72,1.04),1.7)
    for cx,cy in ((180,-159),(186,-181),(153,-200),(111,-190),(127,-222),(92,-148)):
        for _ in range(33):
            x,y=cx+rng.uniform(-4,4),cy+rng.uniform(-3,3)
            if zone(x,y)=="趣石园":
                low("趣石园草本地被",x,y,rng.uniform(.24,.54),rng.uniform(.13,.27),
                    rng.choice(("lawn_dark","lawn_light","leaf_shrub")))

    for route, line in hill_walks(geo).items():
        points=resample_line(line,1.35)
        for i,(a,b) in enumerate(zip(points,points[1:])):
            dx,dy=b[0]-a[0],b[1]-a[1]
            length=math.hypot(dx,dy)
            if length<.01 or i%13>7 or i<4 or len(points)-i<6:
                continue
            for side in (-1,1):
                # Loose understory margins with openings, no continuous clipped hedge.
                offset=rng.uniform(2.8,4.1) if route==1381450446 else rng.uniform(2.5,3.6)
                x,y=a[0]-side*dy/length*offset,a[1]+side*dx/length*offset
                if zone(x,y)=="锦屏山":
                    if clear_edge(x,y,1.30):
                        ring=ellipse_ring(x,y,1.05,.77,12)
                        v,f=fill_ring(ring,terrain.h,.047)
                        litter.add(v,f,mats["soil"])
                        counts["锦屏山落叶土面"]+=1
                    if i%4 == 1:
                        tree("锦屏山林缘落叶乔木","deciduous",x-side*dy/length*1.55,
                             y+side*dx/length*1.55,rng.uniform(1.18,1.88),2.1)
                    low("锦屏山林缘地被",x,y,rng.uniform(.28,.61),rng.uniform(.16,.38),
                        rng.choice(("lawn_dark","lawn_light","leaf_shrub")))
    bottom = hill_walks(geo)[1381450446][-1]
    for i in range(12):
        x,y=bottom[0]+rng.uniform(-2.5,4.2),bottom[1]+rng.uniform(2.8,6.1)
        low("锦屏山入口矮灌木",x,y,.46,.49,
            "leaf_shrub" if i%4 else "leaf_shrub_red")
    for mb in (trees,shrubs,litter):
        mb.build(col)
    points=pavement_samples(geo)
    edits=clear_vegetation(points,paving,terrain)
    return dict(plantings=dict(counts), clearance_edits=edits,
                pavement_check=report(points,vegetation_hits(points)))


def scan_existing():
    geo=json.loads((ROOT/"build/geo.json").read_text(encoding="utf8"))
    points=pavement_samples(geo)
    return report(points,vegetation_hits(points))
