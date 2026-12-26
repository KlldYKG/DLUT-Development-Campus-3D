"""Photo-informed planting and clearance for the R10 review areas."""
import bisect
import json
import math
import random

import bpy
from mathutils.bvhtree import BVHTree
from kb_common import MeshBuilder, catmull_rom, dist_point_seg, point_in_poly, resample_line
from kb_living import GARDEN_RING, ZOFF
from kb_nature import add_blob, add_tree
from kb_plazas import LAKE_DIKE_WAY
from kb_road_grade import pavement_faces

GARDEN_CENTER = (432.5, 59.0)
GARDEN_ENTRIES = (((409.0, 60.0), 2.1), ((452.5, 78.0), 1.6), ((445.0, 37.5), 1.5))
LAKE_BOX = (-207, -255, -50, -18)
AVENUE_BOX = (-128, -598, 129, -565)


def inside(x, y, box):
    x0, y0, x1, y1 = box
    return x0 <= x <= x1 and y0 <= y <= y1


def edge_in_garden(x, y):
    if point_in_poly(x, y, GARDEN_RING):
        return min(math.dist((x, y), GARDEN_CENTER) - 8.3,
                   *(dist_point_seg(x, y, *GARDEN_CENTER, *end) - half
                     for end, half in GARDEN_ENTRIES))
    return None


def projected_pavement(mats):
    vertices, faces = [], []
    surfaces = list(pavement_faces())
    plaza = bpy.data.objects["校门广场 · 腾飞雕塑与校名立体字"]
    plaza_mats = {mats[k] for k in ("plaza", "plaza_cream", "plaza_red")}
    surfaces.extend((plaza, face) for face in plaza.data.polygons
                    if plaza.data.materials[face.material_index] in plaza_mats)
    # Include narrow triangles at paved boundaries that the crown sampler ignores.
    for obj, face in surfaces:
        points = [obj.matrix_world @ obj.data.vertices[i].co for i in face.vertices]
        if not any(inside(p.x, p.y, LAKE_BOX) or inside(p.x, p.y, AVENUE_BOX) for p in points):
            continue
        offset = len(vertices)
        vertices.extend((p.x, p.y, 0) for p in points)
        faces.append(tuple(range(offset, offset + len(points))))
    return BVHTree.FromPolygons(vertices, faces)


def remove_faces(obj, records, rejected):
    removed = sorted(i for r in rejected for i in range(*r["face"]))
    skip = set(removed)
    old = obj.data
    kept_faces = [f for f in old.polygons if f.index not in skip]
    mesh = bpy.data.meshes.new(old.name + "_r10")
    mesh.from_pydata([tuple(v.co) for v in old.vertices], [],
                     [tuple(f.vertices) for f in kept_faces])
    for mat in old.materials:
        mesh.materials.append(mat)
    for face, prior in zip(mesh.polygons, kept_faces):
        face.material_index = prior.material_index
        face.use_smooth = prior.use_smooth
    mesh.update()
    obj.data = mesh
    if old.users == 0:
        bpy.data.meshes.remove(old)
    kept = [r for r in records if r not in rejected]
    for r in kept:
        r["face"] = [i - bisect.bisect_left(removed, i) for i in r["face"]]
    obj["tree_records"] = json.dumps(kept)


def revise(geo, terrain, col, mats, loops):
    rng = random.Random(101604)
    paving = projected_pavement(mats)
    water = [w["ring"] for w in geo["waters"] if w["name"] in ("涌泉湖", "思源湖")]
    roots = []
    changes = []
    trees = MeshBuilder("R10 · 樱花与堤岸碧桃")
    beds = MeshBuilder("R10 · 低绿篱与地被")
    minimum_margin = 100.0
    counts = {}
    clearance = {
        (-188.59, -132.43): ("lift", 1.35),
        (-62.79, -194.87): ("lift", 1.35),
        (444.0, 73.0): ("north", 1.7),
    }
    adjusted = []

    def edge(x, y):
        margin = edge_in_garden(x, y)
        if margin is not None:
            return margin
        return paving.find_nearest((x, y, 0))[3]

    def dry(x, y, setback):
        return all(not point_in_poly(x, y, ring) and all(
            dist_point_seg(x, y, *a, *b) > setback
            for a, b in zip(ring, ring[1:] + ring[:1])) for ring in water)

    def register(group, x, y, radius):
        nonlocal minimum_margin
        minimum_margin = min(minimum_margin, edge(x, y) - radius)
        counts[group] = counts.get(group, 0) + 1

    for obj in list(bpy.data.objects):
        if "tree_records" not in obj:
            continue
        records = json.loads(obj["tree_records"])
        rejected = []
        for r in records:
            x, y, z = r["root"]
            kind = r["kind"]
            avenue = inside(x, y, AVENUE_BOX) and abs(x + 8) > 32
            lake = inside(x, y, LAKE_BOX)
            garden = point_in_poly(x, y, GARDEN_RING)
            if lake and kind == "peach":
                action = "堤岸集中补植"
            elif avenue and kind in ("cherry", "cherry_pink"):
                action = "重排樱花行列"
            elif (lake or avenue or garden) and edge(x, y) < (.85 if kind.startswith("shrub") else .40):
                action = "腾出通行面"
            else:
                key = (round(x, 2), round(y, 2))
                if key in clearance:
                    action, amount = clearance[key]
                    adjusted.append(dict(root=r["root"][:], kind=kind, action=action, metres=amount))
                    for i in range(*r["vertex"]):
                        vertex = obj.data.vertices[i].co
                        if action == "lift":
                            vertex.z += amount * max(0, min(1, (vertex.z-z)/1.05))
                        else:
                            vertex.y += amount
                            vertex.z += terrain.h(x, y+amount) - terrain.h(x, y)
                    if action == "north":
                        r["root"] = [x, y+amount, z+terrain.h(x,y+amount)-terrain.h(x,y)]
                        y += amount
                    obj.data.update()
                roots.append((x, y))
                continue
            rejected.append(r)
            changes.append(dict(root=r["root"], kind=kind, action=action))
        if rejected:
            remove_faces(obj, records, rejected)
        else:
            obj["tree_records"] = json.dumps(records)

    def plant(group, kind, x, y, scale, radius, spacing):
        if (edge(x, y) < radius + .16 or not dry(x, y, .27)
                or any(math.hypot(x-a, y-b) < spacing for a, b in roots)):
            return False
        add_tree(trees, mats, kind, x, y, terrain.h(x, y), scale, rng)
        roots.append((x, y))
        register(group, x, y, radius)
        return True

    for y in (-569.2, -591.0):
        for x in range(-119, 122, 8):
            if -47 < x < 32:
                continue
            for offset in (0, -1.1, 1.1, -2.2, 2.2):
                if plant("樱花大道", "cherry", x, y + offset, rng.uniform(.75, .91), 2.9, 3.5):
                    break

    dike = next(p["line"] for p in geo["paths"] if p["id"] == LAKE_DIKE_WAY)
    dike = catmull_rom(dike[:9], 5)
    for spacing in (4.45, 3.5, 2.7, 2.4):
        points = resample_line(dike, spacing)
        for a, b in zip(points, points[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            for side in (-1, 1):
                for offset in (5.05, 5.65, 6.25, 7.0, 7.7):
                    if counts.get("湖间堤岸", 0) >= 41:
                        break
                    x = (a[0] + b[0])/2 - side * dy / length * offset
                    y = (a[1] + b[1])/2 + side * dx / length * offset
                    if plant("湖间堤岸", "peach", x, y, rng.uniform(.48, .64), 2.2, spacing):
                        break

    def low(group, x, y, dz, radius, height, material):
        if edge(x, y) < radius * 1.25 + .18 or not dry(x, y, radius + .12):
            return
        if any(math.hypot(x-a, y-b) < .48 for a, b in roots):
            return
        z = terrain.h(x, y) + dz
        add_blob(beds, x, y, z + height*.39, radius, radius*.79, height*.64,
                 mats[material], rng, .10)
        register(group, x, y, radius * 1.25)

    for name, line, width in loops:
        if name not in ("涌泉湖", "思源湖"):
            continue
        points = resample_line(line, .70)
        for i, (a, b) in enumerate(zip(points, points[1:])):
            # Long hedge fragments reflect the trimmed low masses in the lake photos.
            # Leave breaks for seats and cross-paths, then filter against the paving.
            if i % 31 > 20:
                continue
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = math.hypot(dx, dy)
            if length < .01:
                continue
            for side in (-1, 1):
                if side == 1 and i % 40 > 12:
                    continue
                distance = width / 2 + 1.0
                x = a[0] - side * dy / length * distance
                y = a[1] + side * dx / length * distance
                low(name + "低绿篱", x, y, .015, .51, rng.uniform(.38, .53), "leaf_shrub")
                if i % 31 < 6:
                    low(name + "入口地被", x - side * dy / length * .67,
                        y + side * dx / length * .67, .015, .42, .21,
                        rng.choice(("leaf_shrub", "lawn_light", "flower_red", "flower_yellow")))

    # Garden vegetation stays within the lawn sectors visible from above.
    for cx, cy in ((419, 52), (442, 52), (424, 73), (440, 74)):
        for _ in range(32):
            x, y = cx + rng.uniform(-2.7, 2.7), cy + rng.uniform(-2.8, 2.8)
            if point_in_poly(x, y, GARDEN_RING):
                low("憩苑草坪地被", x, y, ZOFF+.225, rng.uniform(.29, .58),
                    rng.uniform(.12, .23), rng.choice(("leaf_shrub", "lawn_light", "lawn_dark")))
    # The central bed already has a colored ring. Add structure within its rim.
    for i in range(34):
        a = math.tau * i / 34
        x, y = GARDEN_CENTER[0] + math.cos(a)*2.49, GARDEN_CENTER[1] + math.sin(a)*2.49
        add_blob(beds, x, y, terrain.h(x, y) + ZOFF+.43, .29, .28, .19,
                 mats["leaf_shrub"], rng, .08)

    for mb in (trees, beds):
        mb.build(col)
    return dict(instances=counts, replaced=changes, clearance_adjustments=adjusted,
                minimum_projected_setback_m=round(minimum_margin, 3),
                garden_planter_shrubs=34)
