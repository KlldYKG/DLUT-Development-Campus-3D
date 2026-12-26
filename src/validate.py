"""Open-build self check for <candidate>/KB-Campus.blend -> <candidate>/validate.json

blender -b <candidate>/KB-Campus.blend --python src/validate.py
"""
import os
import json
import bpy, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import kb_batch as kb, numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
base=kb.target()
if Path(bpy.data.filepath).resolve()!=base/"KB-Campus.blend":
    raise ValueError("Wrong model for KB_BUILD")
OUT = base/"validate.json"

rep = {"blender": bpy.app.version_string, "scenes": [], "images": [], "fonts": [],
       "sounds": [], "libraries": [len(bpy.data.libraries)], "missing_external": [],
       "materials": len(bpy.data.materials), "objects_total": len(bpy.data.objects)}
rep["meshes"] = sum(1 for o in bpy.data.objects if o.type == "MESH")
rep["cameras"] = sum(1 for o in bpy.data.objects if o.type == "CAMERA")
rep["lights"] = sum(1 for o in bpy.data.objects if o.type == "LIGHT")
rep["polys"] = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
rep["verts"] = sum(len(o.data.vertices) for o in bpy.data.objects if o.type == "MESH")
rep["faces_by_collection"] = {}
for c in bpy.data.collections:
    n = 0
    for o in c.objects:
        if o.type == "MESH":
            n += len(o.data.polygons)
    rep["faces_by_collection"][c.name] = {"objects": len(c.objects), "polys": n}

for s in bpy.data.scenes:
    rep["scenes"].append({
        "name": s.name, "frame_start": s.frame_start, "frame_end": s.frame_end,
        "fps": s.render.fps, "engine": s.render.engine,
        "resolution": [s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage],
        "view_transform": s.view_settings.view_transform, "look": s.view_settings.look,
        "exposure": s.view_settings.exposure, "device": s.cycles.device,
        "samples": s.cycles.samples, "denoiser": s.cycles.denoiser,
        "active_camera": s.camera.name if s.camera else None,
        "world": s.world.name if s.world else None,
        "objects": len(s.objects),
        "markers": [{"name": m.name, "frame": m.frame, "camera": m.camera.name if m.camera else None}
                    for m in s.timeline_markers],
    })

for img in bpy.data.images:
    if img.name in ("Render Result", "Viewer Node"):
        continue
    rec = {"name": img.name, "filepath": img.filepath, "packed": bool(img.packed_file),
           "size": list(img.size), "source": img.source}
    if not img.packed_file:
        p = bpy.path.abspath(img.filepath)
        rec["exists_on_disk"] = os.path.exists(p)
        if not os.path.exists(p):
            rep["missing_external"].append(img.name + " -> " + img.filepath)
    rep["images"].append(rec)

for f in bpy.data.fonts:
    rep["fonts"].append({"name": f.name, "filepath": f.filepath or "", "packed": bool(getattr(f, "packed_file", None))})
for snd in bpy.data.sounds:
    rep["sounds"].append({"name": snd.name, "filepath": snd.filepath, "packed": bool(snd.packed_file)})

# text objects would need fonts; ours should be meshes
rep["text_objects"] = [o.name for o in bpy.data.objects if o.type == "FONT"]
rep["linked_libraries"] = [l.filepath for l in bpy.data.libraries]
meta=kb.timeline(base)
scene=bpy.context.scene
errors=[]
if (scene.frame_start,scene.frame_end,scene.render.fps,scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage)!=(1,meta["total_frames"],30,1920,1080,100):
    errors.append("Timeline or output mismatch")
markers=sorted(scene.timeline_markers,key=lambda marker:marker.frame)
if len(markers)!=len(meta["shots"]):
    errors.append("Marker count mismatch")
for marker,sh in zip(markers,meta["shots"]):
    if marker.frame!=sh["start"] or not marker.camera or marker.camera.name!=sh["id"]+" · "+sh["title"]:
        errors.append(sh["id"]+" marker")
        continue
    for f in (sh["start"],(sh["start"]+sh["end"])//2,sh["end"]):
        scene.frame_set(f)
        if scene.camera!=marker.camera or not np.isfinite(np.array(scene.camera.matrix_world)).all() or not scene.camera.data.lens>0:
            errors.append(f"camera frame {f}")
if rep["missing_external"] or rep["linked_libraries"] or any(not i["packed"] for i in rep["images"]):
    errors.append("External assets")
import hashlib
meshes={}
for mesh in bpy.data.meshes:
    h=hashlib.sha256()
    for items,field,n,dtype in ((mesh.vertices,"co",3,"f"),(mesh.loops,"vertex_index",1,"i"),(mesh.polygons,"loop_total",1,"i"),(mesh.polygons,"material_index",1,"i")):
        buf=np.empty(len(items)*n,dtype=dtype)
        items.foreach_get(field,buf)
        if not np.isfinite(buf).all():
            errors.append(mesh.name)
        h.update(buf.tobytes())
    meshes[mesh.name]=h.hexdigest()
rep.update(inputs=kb.identity(base),mesh_hashes=meshes,errors=errors)
json.dump(rep, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("[VALIDATE] scenes:", len(rep["scenes"]), "objects:", rep["objects_total"], "meshes:", rep["meshes"],
      "polys:", rep["polys"], "cams:", rep["cameras"], "mats:", rep["materials"])
print("[VALIDATE] images:", [(i["name"], i["packed"], i["size"]) for i in rep["images"]])
print("[VALIDATE] fonts:", rep["fonts"], "missing:", rep["missing_external"], "text objs:", rep["text_objects"])

if errors:
    raise RuntimeError(errors)
