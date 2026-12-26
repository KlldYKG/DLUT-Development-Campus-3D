"""Render KB-Campus shot frames from <candidate>/KB-Campus.blend.

blender -b <candidate>/KB-Campus.blend --python src/render.py -- [options]
  --shots all | S01,S05        selected shots
  --scale 100                  resolution percentage
  --samples 32                 cycles samples
  --step 1                     frame step (preview)
  --max 0                      max frames per shot (0 = all)
  --out <candidate>/frames           output directory
  --format PNG                 PNG or JPEG
  --frames 12,45               explicit global frame numbers (overrides shots)
"""
import os
import sys
import json
import time

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import bpy
import kb_stage
from pathlib import Path
import kb_batch as kb

T0 = time.time()


def log(*a):
    print("[RENDER %.1fs]" % (time.time() - T0), *a, flush=True)


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = {"shots": "all", "scale": "100", "samples": "32", "step": "1", "max": "0",
           "out": str(kb.target()/"frames"), "format": "PNG", "frames": "",
           "adaptive": "0.04", "bounces": "5", "denoise": "1", "denoiser": "OIDN", "skip-existing": "0"}
    i = 0
    while i < len(argv):
        k = argv[i].lstrip("-")
        if i + 1 < len(argv):
            opt[k] = argv[i + 1]
        i += 2
    return opt


def main():
    opt = parse_args()
    if not os.path.isabs(opt["out"]):
        opt["out"] = os.path.abspath(opt["out"])
    base = kb.target()
    if Path(bpy.data.filepath).resolve() != base/"KB-Campus.blend":
        raise ValueError("Selected model does not match KB_BUILD")
    meta = kb.timeline(base)
    dev = kb_stage.enable_gpu()
    if dev != "OPTIX" and opt["denoiser"] == "OPTIX":
        opt["denoiser"] = "OIDN"
    settings = {k:v for k,v in opt.items() if k not in {"out","shots","frames","step","max","skip-existing"}}
    settings.update(blender=bpy.app.version_string, renderer=kb.digest(__file__), device=dev)
    token = kb.batch(base,opt["out"],settings)
    scene = bpy.context.scene
    scene.cycles.device = "GPU" if dev != "CPU" else "CPU"
    log("device", dev)

    shots = meta["shots"]
    scene.render.resolution_percentage = int(opt["scale"])
    scene.cycles.samples = int(opt["samples"])
    scene.cycles.adaptive_threshold = float(opt["adaptive"])
    mb = int(opt["bounces"])
    scene.cycles.max_bounces = mb
    scene.cycles.diffuse_bounces = min(2, mb)
    scene.cycles.glossy_bounces = min(2, mb)
    scene.cycles.transmission_bounces = min(2, mb)
    scene.cycles.transparent_max_bounces = min(4, mb + 1)
    scene.cycles.use_denoising = opt["denoise"] != "0"
    if opt["denoise"] != "0" and opt["denoiser"] == "OPTIX":
        scene.cycles.denoiser = "OPTIX"
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    elif opt["denoise"] != "0":
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
        scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = opt["format"]
    if opt["format"] == "JPEG":
        scene.render.image_settings.quality = 92

    os.makedirs(opt["out"], exist_ok=True)
    jobs = []   # (shot, frame)
    if opt["frames"]:
        wanted = [int(x) for x in opt["frames"].split(",") if x.strip()]
        for f in wanted:
            for sh in shots:
                if sh["start"] <= f <= sh["end"]:
                    jobs.append((sh, f))
                    break
    else:
        sel = None if opt["shots"] == "all" else set(opt["shots"].split(","))
        step = int(opt["step"])
        mx = int(opt["max"])
        for sh in shots:
            if sel and sh["id"] not in sel:
                continue
            frames = list(range(sh["start"], sh["end"] + 1, step))
            if mx > 0:
                # evenly sample up to mx frames
                if len(frames) > mx:
                    idx = [round(i * (len(frames) - 1) / (mx - 1)) for i in range(mx)] if mx > 1 else [0]
                    frames = [frames[i] for i in idx]
            for f in frames:
                jobs.append((sh, f))
    log("jobs", len(jobs))
    for n, (sh, f) in enumerate(jobs):
        cam = bpy.data.objects.get(f"{sh['id']} · {sh['title']}")
        if cam is None:
            raise ValueError(sh["id"])
        scene.camera = cam
        scene.frame_set(f)
        d = os.path.join(opt["out"], sh["id"])
        os.makedirs(d, exist_ok=True)
        ext = ".png" if opt["format"] == "PNG" else ".jpg"
        scene.render.filepath = os.path.join(d, f"{sh['id']}_{f:04d}{ext}")
        path = Path(scene.render.filepath)
        if opt["skip-existing"] == "1" and kb.verified(path,token):
            continue
        t = time.time()
        if "FINISHED" not in bpy.ops.render.render(write_still=True):
            raise RuntimeError(str(path))
        path.with_suffix(".sha256").write_text(kb.receipt(path,token))
        log(f"{n + 1}/{len(jobs)} {sh['id']} frame {f} ({time.time() - t:.1f}s)")
    log("done")


if __name__ == "__main__":
    main()
