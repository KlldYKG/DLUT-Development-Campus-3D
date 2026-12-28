"""Measure where terrain or ground-cover meshes rise above designed surfaces."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

DOWN = Vector((0, 0, -1))
SURFACES = ("篮球场 ·", "田径场 ·", "室外网球场", "体育馆 · 白色飞翼屋面", "道路与步道", "环湖步道",
            "书韵广场", "校门广场 · 腾飞", "信息楼前区", "憩苑 · 柏油路网",
            "第六食堂 · 台地", "第六食堂 · 前区", "???? ? ??????????")
BASE = ("沥青", "人行道", "园路", "花岗岩", "石材", "铺装", "广场地砖",
        "塑胶跑道", "足球场草坪", "球场", "混凝土")
COVER = ("草坪", "园路土面", "草坪浅条", "草坪深条", "二月兰")


def mesh_bvh(obj, faces):
    return BVHTree.FromPolygons([obj.matrix_world @ v.co for v in obj.data.vertices],
                               [tuple(p.vertices) for p in faces])


def get_surfaces():
    terrain = bpy.data.objects["地形 · 校区近景"]
    blockers = {terrain.name: mesh_bvh(terrain, terrain.data.polygons)}
    surface_meshes = []
    for obj in bpy.context.scene.objects:
        if obj.type != "MESH":
            continue
        if not obj.name.startswith(SURFACES + ("草坪 · 铺装", "二月兰与花境")):
            continue
        cover = []
        paved = []
        for face in obj.data.polygons:
            if abs(face.normal.z) < .57:
                continue
            material = obj.data.materials[face.material_index].name
            if "足球场" not in material and any(s in material for s in COVER):
                cover.append(face)
            elif "园路土面" not in material and any(s in material for s in BASE):
                paved.append(face)
        if cover:
            blockers[obj.name] = mesh_bvh(obj, cover)
        if paved and obj.name.startswith(SURFACES):
            surface_meshes.append((obj, paved))

    return blockers, surface_meshes

def scan(terrain_only=False):
    blockers, surface_meshes = get_surfaces()
    if terrain_only:
        blockers = {name: bvh for name, bvh in blockers.items() if name.startswith("地形")}
    report = {}
    corrections = defaultdict(float)
    for obj, faces in surface_meshes:
        design = mesh_bvh(obj, faces)
        points = set()
        for face in faces:
            verts = [obj.matrix_world @ obj.data.vertices[i].co for i in face.vertices]
            points.add(tuple(round(q, 3) for q in (face.center.x, face.center.y)))
            for a, b in zip(verts, verts[1:]+verts[:1]):
                slices = max(1, math.ceil((b-a).length/2))
                for i in range(slices):
                    v = a.lerp(b, (i+.5)/slices).lerp(face.center, .025)
                    points.add((round(v.x, 3), round(v.y, 3)))
            if face.area > 9:
                x0, x1 = min(v.x for v in verts), max(v.x for v in verts)
                y0, y1 = min(v.y for v in verts), max(v.y for v in verts)
                if (x1-x0)*(y1-y0) < 30000:
                    for ix in range(math.ceil(x0/2), math.floor(x1/2)+1):
                        for iy in range(math.ceil(y0/2), math.floor(y1/2)+1):
                            points.add((ix*2, iy*2))

        hits = defaultdict(list)
        total = 0
        for x, y in sorted(points):
            origin = Vector((x, y, 500))
            p, _, _, _ = design.ray_cast(origin, DOWN)
            if p is None:
                continue
            total += 1
            for name, bvh in blockers.items():
                if name == obj.name:
                    continue
                q, _, index, _ = bvh.ray_cast(origin, DOWN)
                if q is not None and q.z > p.z+.025:
                    hits[name].append((x,y,round(q.z-p.z,3)))
                    if terrain_only:
                        rise = q.z-p.z+.04
                        corrections[index] = max(corrections[index],rise)
        report[obj.name] = dict(samples=total, covers={
            name: dict(samples=len(rows), maximum_m=max(row[2] for row in rows),
                       examples=sorted(rows,key=lambda r:r[2],reverse=True)[:8])
            for name,rows in hits.items()})
    return (report, corrections) if terrain_only else report



def bounds(points):
    return tuple((math.floor(min(p[i] for p in points)/8),
                  math.floor(max(p[i] for p in points)/8)) for i in (0,1))


def tiles(points):
    (x0,x1),(y0,y1)=bounds(points)
    for i in range(x0,x1+1):
        for j in range(y0,y1+1):
            yield i,j


def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def half_planes(poly,a,b):
    """Split a convex polygon on an oriented boundary, interpolating z."""
    inside,outside=[],[]
    for p,q in zip(poly[-1:]+poly[:-1],poly):
        sp,sq=cross(a,b,p),cross(a,b,q)
        if (sp>=0)!=(sq>=0):
            edge=p.lerp(q,sp/(sp-sq))
            inside.append(edge)
            outside.append(edge)
        (inside if sq>=0 else outside).append(q)
    return inside,outside


def subtract(poly,triangle):
    intersection=poly
    for a,b in zip(triangle,triangle[1:]+triangle[:1]):
        intersection,_=half_planes(intersection,a,b)
        if len(intersection)<3:
            return [poly]
    area=sum(cross(intersection[0],a,b)
             for a,b in zip(intersection[1:-1],intersection[2:]))
    if abs(area)<1e-8:
        return [poly]
    rest=[]
    for a,b in zip(triangle,triangle[1:]+triangle[:1]):
        poly,exterior=half_planes(poly,a,b)
        if len(exterior)>=3:
            rest.append(exterior)
        if len(poly)<3:
            break
    return rest


def triangle_index(mesh_faces):
    bins=defaultdict(set)
    entries=[]
    for obj,faces in mesh_faces:
        selected={face.index for face in faces}
        obj.data.calc_loop_triangles()
        for tri in obj.data.loop_triangles:
            if tri.polygon_index not in selected:
                continue
            points=[obj.matrix_world @ obj.data.vertices[i].co for i in tri.vertices]
            determinant=cross(*points)
            if abs(determinant)<1e-7:
                continue
            if determinant<0:
                points.reverse()
            index=len(entries)
            entries.append((obj.name,points))
            for tile in tiles(points):
                bins[tile].add(index)
    return bins,entries


def overlaps(a,b):
    return all(min(p[i] for p in a)<max(p[i] for p in b)-1e-7 and
               min(p[i] for p in b)<max(p[i] for p in a)-1e-7 for i in (0,1))


def clip_cover():
    from kb_common import MeshBuilder

    _,paved=get_surfaces()
    design_bins,design=triangle_index(paved)
    ground=bpy.data.objects["地形 · 校区近景"]
    ground_bins,ground_tris=triangle_index([(ground,ground.data.polygons)])
    work=("草坪 · 铺装 · 公园地面","信息楼前区 · 校名石 · 旗杆 · 铁艺围栏",
          "憩苑 · 柏油路网与停车", "二月兰与花境")
    stats={}
    for name in work:
        obj=bpy.data.objects[name]
        lower=not name.startswith("憩苑")
        old=obj.data
        old.calc_loop_triangles()
        selected={p.index for p in old.polygons if abs(p.normal.z)>.57 and
                  any(s in old.materials[p.material_index].name for s in COVER)}
        mb=MeshBuilder(name+" · 地表修正")
        # Keep surfaces that are not lawn or soil in their original form.
        mb.verts=[tuple(v.co) for v in old.vertices]
        for p in old.polygons:
            if p.index not in selected:
                mb.faces.append(tuple(p.vertices))
                mb.face_mat.append(mb.mat_index(old.materials[p.material_index]))
                mb.smooth.append(p.use_smooth)
        for tri in old.loop_triangles:
            if tri.polygon_index not in selected:
                continue
            mat=old.materials[old.polygons[tri.polygon_index].material_index]
            points=[old.vertices[i].co.copy() for i in tri.vertices]
            if abs(cross(*points))<1e-7:
                continue
            patches=[]
            if lower:
                ground_candidates=set().union(*(ground_bins.get(k,()) for k in tiles(points)))
                for i in sorted(ground_candidates):
                    _,plane=ground_tris[i]
                    if not overlaps(points,plane):
                        continue
                    polygon=points
                    for a,b in zip(plane,plane[1:]+plane[:1]):
                        polygon,_=half_planes(polygon,a,b)
                        if len(polygon)<3:
                            break
                    if len(polygon)<3:
                        continue
                    a,b,c=plane
                    normal=(b-a).cross(c-a)
                    lift=.012
                    if "浅条" in mat.name:
                        lift=.022
                    elif "深条" in mat.name:
                        lift=.017
                    patches.append([Vector((v.x,v.y,a.z-(normal.x*(v.x-a.x)+normal.y*(v.y-a.y))/normal.z+lift))
                                    for v in polygon])
            else:
                patches.append(points)

            for patch in patches:
                candidates=set().union(*(design_bins.get(k,()) for k in tiles(patch)))
                pieces=[patch]
                for i in sorted(candidates):
                    other,mask=design[i]
                    if other==name or not overlaps(patch,mask):
                        continue
                    pieces=[part for piece in pieces
                            for part in (subtract(piece,mask) if overlaps(piece,mask) else [piece])]
                    if not pieces:
                        break
                for piece in pieces:
                    mb.add(piece,[tuple(range(len(piece)))],mat)
        replacement=mb.build(obj.users_collection[0])
        obj.data=replacement.data
        bpy.data.objects.remove(replacement,do_unlink=True)
        if old.users==0:
            bpy.data.meshes.remove(old)
        stats[name]={"original_cover_faces":len(selected),"total_faces":len(obj.data.polygons)}
    return stats


def support_court_edges(ground):
    """Close exposed slab edges down to the finished ground."""
    from kb_common import MeshBuilder, stadium_ring

    terrain=mesh_bvh(ground,ground.data.polygons)
    court=[(184,-14),(236,-14),(236,125),(184,125)]
    layouts=(("篮球场 · 2026 加装围网", "球场绿", court),
             ("田径场 · 跑道 · 看台 · 主席台", "塑胶跑道",
              stadium_ring(-335,71,48,44,24)))
    wall_mat=bpy.data.materials["KB · 混凝土"]
    counts={}
    for name,material,edge in layouts:
        obj=bpy.data.objects[name]
        mat_ids={j for j,m in enumerate(obj.data.materials) if material in m.name}
        z=min(p.center.z for p in obj.data.polygons if p.material_index in mat_ids)
        mesh=MeshBuilder(name+" · 场地收边")
        for a,b in zip(edge,edge[1:]+edge[:1]):
            segments=max(1,math.ceil(math.dist(a,b)/2.0))
            for j in range(segments):
                ends=[]
                for t in (j/segments,(j+1)/segments):
                    x=a[0]+(b[0]-a[0])*t
                    y=a[1]+(b[1]-a[1])*t
                    hit,_,_,_=terrain.ray_cast(Vector((x,y,z+10)),DOWN,30)
                    bottom=min(z-.045,hit.z-.035) if hit is not None else z-.13
                    ends.append(((x,y,z),(x,y,bottom)))
                mesh.add([ends[0][0],ends[1][0],ends[1][1],ends[0][1]],[(0,1,2,3)],wall_mat)
        result=mesh.build(obj.users_collection[0])
        counts[result.name]=len(result.data.polygons)
    return counts


def repair():
    ground=bpy.data.objects["地形 · 校区近景"]
    touched=set()
    for _ in range(3):
        _,corrections=scan(terrain_only=True)
        if not corrections:
            break
        edits=defaultdict(float)
        for index,rise in corrections.items():
            for vertex in ground.data.polygons[index].vertices:
                edits[vertex]=max(edits[vertex],rise)
        for vertex,rise in edits.items():
            ground.data.vertices[vertex].co.z-=rise
        ground.data.update()
        touched.update(edits)
    return {"east_road":east_road(),"adjusted_terrain_vertices":len(touched),"covers":clip_cover(),
            "slab_edges":support_court_edges(ground)}

def east_road(check_only=False):
    """Compare the outlying east street with the coarse background terrain."""
    terrain=bpy.data.objects["地形 · 大黑山与外围"]
    obj=bpy.data.objects["道路与步道"]
    road=mesh_bvh(obj,[p for p in obj.data.polygons if p.center.x>595 and
                        any(k in obj.material_slots[p.material_index].name for k in ("沥青","人行道"))])
    samples=[]
    for y in range(-330,185):
        for x in range(610,730):
            hit=road.ray_cast(Vector((x,y,200)),DOWN)[0]
            if hit is not None:
                samples.append((x,y,hit.z))
    if not samples:
        raise ValueError("Missing east street")
    if not check_only:
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(terrain.data)
        edges={e for f in bm.faces if 515<f.calc_center_median().x<825 and
               -435<f.calc_center_median().y<290 for e in f.edges}
        bmesh.ops.subdivide_edges(bm,edges=list(edges),cuts=11,use_grid_fill=True)
        bm.to_mesh(terrain.data)
        bm.free()
        terrain.data.update()
    for _ in range(1 if check_only else 4):
        bvh=mesh_bvh(terrain,terrain.data.polygons)
        edits=defaultdict(float)
        count=0
        for x,y,z in samples:
            p,_,idx,_=bvh.ray_cast(Vector((x,y,200)),DOWN)
            if p is not None and p.z>z-.045:
                count+=1
                for v in terrain.data.polygons[idx].vertices:
                    edits[v]=max(edits[v],p.z-z+.075)
        if check_only or not count:
            break
        for v,dz in edits.items():
            terrain.data.vertices[v].co.z-=dz
        terrain.data.update()
    return dict(samples=len(samples),covered=count)
