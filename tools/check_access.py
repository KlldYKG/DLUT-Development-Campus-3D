"""Blender: sample approach heights and headroom in the evaluated scene."""
import bpy
import json
import sys
import math
from pathlib import Path
from mathutils import Vector

scene = bpy.context.scene
graph = bpy.context.evaluated_depsgraph_get()
routes = {
    "south": [(180,2,70.23),(188,2,70.12)],
    "middle": [(180,57.25,69.98),(188,57.25,70.12)],
    "north": [(180.1,110.6,67.87),(182.66,110.6,67.6),(182.66,111.67,67.6),
              (182.66,117.84,70.12),(182.66,119,70.12),(188,119,70.12)],
    "east": [(306.73,-148.49,71.57),(312.9,-149.93,71.57)],
    "west": [(200.25,-123.63,78.06),(198.925,-123.321,78.06),
             (196.267,-122.70,76.92),(185.9,-120.43,76.5)]
}

def inspect(points):
    samples = []
    for a,b in zip(points,points[1:]):
        n = math.ceil(math.dist(a[:2],b[:2])/.1)
        for i in range(n):
            x,y,z = (p+(q-p)*i/n for p,q in zip(a,b))
            hit,pt,_,_,obj,_ = scene.ray_cast(graph,Vector((x,y,z+.62)),Vector((0,0,-1)),distance=2)
            if not hit:
                raise ValueError((x,y,"no surface"))
            hit,obstacle,_,_,blocker,_ = scene.ray_cast(graph,Vector((x,y,pt.z+.03)),Vector((0,0,1)),distance=2.07)
            samples.append((x,y,pt.z,obj.name,blocker.name if hit else None))
    peak = max(abs(p[2]-q[2]) for p,q in zip(samples,samples[1:]))
    return dict(samples=len(samples),max_step=round(peak,4),
                blocks=sorted({p[4] for p in samples if p[4]}),
                surfaces=sorted({p[3] for p in samples}),
                issues=[p for p,q in zip(samples,samples[1:]) if abs(p[2]-q[2])>.18][:5])

result = {k:inspect(path) for k,path in routes.items()}
Path(sys.argv[-1]).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
if any(r["blocks"] or r["issues"] for r in result.values()):
    raise ValueError("Inspect route report")
