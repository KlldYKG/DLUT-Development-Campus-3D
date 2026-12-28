"""Local pavement grading and clearance for registered vegetation."""
import json
import math

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

UP = Vector((0, 0, 1))
CROWN_CLEARANCE = 2.2
# Model coordinates, radius of transition, centre lift in metres.
GRADE = [
    (-98.5,-37.4,5.0,.36), (-86.5,-33.5,3,.14),
    (-11,-109.4,5.5,.41), (314.1,-114.5,4.5,.49),
    (20.1,-284.1,4,.19), (-33.7,-293.2,4.8,.44),
]
PAVEMENT_NAMES = {
    "憩苑 · 门区与高差衔接", "道路与步道", "环湖步道 · 堤岸 · 座椅 · 庭院灯", "第六食堂 · 台地/坡道/停车/花池",
}
PAVEMENT_MATERIALS = ("沥青","人行道","园路","花岗岩","石材","铺装","广场地砖")

def pavement_faces():
    for obj in bpy.data.objects:
        if obj.type!="MESH" or obj.name not in PAVEMENT_NAMES:
            continue
        for face in obj.data.polygons:
            if face.normal.z > .76 and face.area >= .28 and any(
                name in obj.data.materials[face.material_index].name for name in PAVEMENT_MATERIALS
            ):
                yield obj, face

def adjust_grade():
    for name in PAVEMENT_NAMES:
        obj = bpy.data.objects.get(name)
        if obj is None:
            continue
        for vertex in obj.data.vertices:
            x,y,z = vertex.co
            lift = 0
            if name.startswith("第六"):
                continue
            for cx,cy,radius,rise in GRADE:
                t = max(0, 1-math.hypot(x-cx,y-cy)/radius)
                lift = max(lift, rise*t*t*(3-2*t))
            vertex.co.z += lift
        obj.data.update()

def raise_low_crowns():
    """Raise canopy geometry and stretch its stem from the original root."""
    samples = []
    for obj,face in pavement_faces():
        point = obj.matrix_world @ face.center
        if -560 < point.x < 600 and -610 < point.y < 720:
            samples.append(point)
    edits = []
    for _ in range(3):
        verts, faces, owners, tree_objects = [], [], [], []
        for obj in bpy.data.objects:
            if obj.type != "MESH" or "tree_records" not in obj:
                continue
            records = json.loads(obj["tree_records"])
            start = len(verts)
            verts.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
            for index,record in enumerate(records):
                for fi in range(*record["face"]):
                    faces.append(tuple(start+i for i in obj.data.polygons[fi].vertices))
                    owners.append((len(tree_objects),index))
            tree_objects.append((obj,records))
        tree = BVHTree.FromPolygons(verts,faces)
        changes = {}
        for point in samples:
            hit,_,index,_ = tree.ray_cast(point+UP*.55, UP, CROWN_CLEARANCE-.55)
            if hit is None:
                continue
            owner = owners[index]
            obj,records = tree_objects[owner[0]]
            root_z = records[owner[1]]["root"][2]
            height = hit.z-root_z
            if height < 1.05:
                continue
            shift = point.z+CROWN_CLEARANCE+.075-hit.z
            changes[owner] = max(changes.get(owner,0),shift)
        if not changes:
            break
        for (obj_index,record_index), shift in sorted(changes.items()):
            obj,records = tree_objects[obj_index]
            record = records[record_index]
            x,y,z = record["root"]
            for vi in range(*record["vertex"]):
                v = obj.data.vertices[vi]
                v.co.z += shift * max(0,min(1,(v.co.z-z)/1.05))
            obj.data.update()
            edits.append(dict(object=obj.name,root=[x,y,z],lift=round(shift,3)))
    return edits
