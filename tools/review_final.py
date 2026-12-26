import sys
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import kb_stage

version, folder, *selected = sys.argv[sys.argv.index("--") + 1:]
folder = str(Path(folder).resolve())
scene = bpy.context.scene
for marker in scene.timeline_markers:
    marker.camera = None
scene.render.resolution_x, scene.render.resolution_y = 1300, 800
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 94
backend = kb_stage.enable_gpu()
scene.cycles.device = "CPU" if backend == "CPU" else "GPU"
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPTIX" if backend == "OPTIX" else "OPENIMAGEDENOISE"
scene.cycles.samples = 8
scene.cycles.adaptive_threshold = 0.05
scene.cycles.max_bounces = 4
data = bpy.data.cameras.new("Landscape review")
cam = bpy.data.objects.new("Landscape review", data)
scene.collection.objects.link(cam)
scene.camera = cam
data.type = "ORTHO"
data.clip_end = 4000
ground = BVHTree.FromObject(bpy.data.objects["地形 · 校区近景"],
                            bpy.context.evaluated_depsgraph_get())
def height(x, y):
    return ground.ray_cast(Vector((x, y, 350)), Vector((0, 0, -1)))[0].z

views = {
    "north": ((157,102,32), (184,115,2), 28),
    "middle": ((202,39,22), (183,57,1), 26),
    "basket": ((207,4,8), (199,-3,2), 11),
    "west": ((176,-144,16), (194,-122,1), 32),
    "east": ((321,-120,15), (309,-149,1), 29),
    "campus": ((-620,-980,780), (0,-105,0), 1710),
}
for name, (position, target, width) in views.items():
    if selected and name not in selected:
        continue
    position = (*position[:2], (73 if name=="campus" else height(*position[:2]))+position[2])
    target = (*target[:2], height(*target[:2])+target[2])
    cam.location = position
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
    data.ortho_scale = width
    scene.render.filepath = str(Path(folder) / f"r11-{version}-{name}.jpg")
    bpy.ops.render.render(write_still=True)


