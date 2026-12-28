"""KB-Campus master builder v2 (high-detail revision).

blender -b --factory-startup --python src/build_scene.py -- --out-dir <new-candidate>
"""
import os
import sys
import json
import time
import math
import argparse

SRC = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(SRC)
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import bpy

import kb_batch as kb
import kb_common
import kb_terrain
import kb_site
import kb_plazas
import kb_living
import kb_buildings
import kb_nature
import kb_stage
import kb_cameras

T0 = time.time()


def log(*a):
    print("[KB %.1fs]" % (time.time() - T0), *a, flush=True)


def new_collection(name, parent):
    c = bpy.data.collections.new(name)
    parent.children.link(c)
    return c


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default=str(kb.target()))
    output_dir = os.path.abspath(parser.parse_args(argv).out_dir)
    if os.path.realpath(output_dir)==os.path.realpath(os.path.join(ROOT,"build")) or any(
            os.path.exists(os.path.join(output_dir,f)) for f in ["KB-Campus.blend","shots.json","frames"]):
        raise ValueError("Protected or existing build. Choose a new --out-dir")
    os.makedirs(output_dir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "开发区校区 · 影片场景"
    geo = json.load(open(os.path.join(ROOT, "build", "geo.json"), encoding="utf-8"))
    kb_living.fit_living_routes(geo)
    import kb_campus_fit
    kb_campus_fit.fit(geo)
    import kb_reference13
    kb_reference13.fit(geo)
    terrain = kb_terrain.Terrain(geo)
    log("terrain ready; centre %.1f m" % terrain.h(0, 0))

    cols = {}
    for key, nm in (("terrain", "00 · 地形 Terrain"), ("water", "01 · 水系 Water"),
                    ("roads", "02 · 道路 Roads"), ("bld", "03 · 建筑 Buildings"),
                    ("sport", "04 · 体育 Sports"), ("land", "05 · 景观 Landscape"),
                    ("veg", "06 · 植被 Vegetation"), ("light", "07 · 天空与光照 Sky"),
                    ("cam", "08 · 相机 Cameras")):
        cols[key] = new_collection(nm, scene.collection)
    mats = kb_stage.make_materials()
    log("materials", len(mats))

    # ---- terrain & water ----
    kb_site.build_terrain(terrain, cols["terrain"], mats)
    kb_site.build_water(geo, terrain, cols["water"], mats)
    log("terrain & water done")

    # ---- roads & paths ----
    road_ob, obst, roads_meta = kb_site.build_roads(geo, terrain, cols["roads"], mats)
    furn_ob = kb_site.build_furniture(terrain, cols["roads"], mats, roads_meta)
    log("roads & furniture done")

    # ---- lakeside park & bridge ----
    lake_ob, loops, loop_len = kb_plazas.build_lakescape(geo, terrain, cols["land"], mats)
    bridge_ob, zmid = kb_plazas.build_bridge(geo, terrain, cols["roads"], mats)
    log("lakeside loop %.0f m; bridge mid z %.2f" % (loop_len, zmid))

    # ---- sports ----
    sp = kb_plazas.build_sports(geo, terrain, cols["sport"], mats)
    kb_plazas.build_paved_areas(geo, terrain, cols["land"], mats)
    log("sports & paving done")

    # ---- plazas & gardens ----
    objs_land = []
    objs_land.append(kb_plazas.build_shuyun_plaza(terrain, cols["land"], mats))
    e1, e2 = kb_plazas.build_south_entrance(terrain, cols["land"], mats)
    objs_land += [e1, e2]
    objs_land.append(kb_plazas.build_info_forecourt(terrain, cols["land"], mats, geo))
    objs_land.append(kb_plazas.build_yinglan_garden(terrain, cols["land"], mats))
    objs_land.append(kb_plazas.build_canteen_site(terrain, cols["land"], mats, geo))
    objs_land.append(kb_living.build_living_area(terrain, cols["land"], mats, geo))
    log("plazas & gardens done")

    # ---- buildings ----
    blds = kb_buildings.build_all(geo, terrain, cols["bld"], mats)
    log("buildings", len(blds))

    # ---- vegetation & rocks ----
    bridge_line = next(path["line"] for path in geo["paths"] if path["name"] == "学苑桥")
    bridge_segs = [(*bridge_line[0], *bridge_line[-1], 10.0)]
    loop_pts = [(loop, width) for _, loop, width in loops]
    extra_rings = [
        [(-401, -25), (-269, -25), (-269, 167), (-401, 167)],
        [(-421, -115), (-300, -115), (-300, -49), (-421, -49)],
        [(-481, -123), (-424, -123), (-424, -42), (-481, -42)],
        [(184, -14), (236, -14), (236, 125), (184, 125)],
        [(240, -100), (275, -100), (275, -20), (240, -20)],
    ] + kb_living.exclusion_rings()      # R4：生活区院落柏油环道/停车带/树岛（避免随机树落到柏油上）
    vegs = kb_nature.build_vegetation(geo, terrain, cols["veg"], mats, obst, extra_rings,
                                      bridge_segs=bridge_segs, loop_pts=loop_pts)
    rocks = kb_nature.build_rocks(geo, terrain, cols["land"], mats)
    log("vegetation objects", len(vegs))

    import kb_clearance
    clearance=kb_clearance.repair(cols["land"],mats)
    with open(os.path.join(output_dir,"clearance_repairs.json"),"w",encoding="utf8") as f:
        json.dump(clearance,f,ensure_ascii=False,indent=2)

    import kb_road_grade
    kb_road_grade.adjust_grade()
    crown_edits = kb_road_grade.raise_low_crowns()
    with open(os.path.join(output_dir,"road_grade_repairs.json"),"w",encoding="utf8") as f:
        json.dump(crown_edits,f,ensure_ascii=False,indent=2)


    import kb_landscape
    landscape = kb_landscape.revise(geo, terrain, cols["veg"], mats, loops)
    with open(os.path.join(output_dir, "landscape_review.json"), "w", encoding="utf8") as f:
        json.dump(landscape, f, ensure_ascii=False, indent=2)

    import kb_garden_hill
    garden_hill = kb_garden_hill.revise(geo, terrain, cols["veg"], mats)
    with open(os.path.join(output_dir, "garden_hill_review.json"), "w", encoding="utf8") as f:
        json.dump(garden_hill, f, ensure_ascii=False, indent=2)

    shifts=kb_campus_fit.trees(terrain,geo)
    with open(os.path.join(output_dir,"tree_moves.json"),"w",encoding="utf8") as f:
        json.dump(shifts,f,ensure_ascii=False)
    import kb_ground_cover
    ground_cover = kb_ground_cover.repair()
    with open(os.path.join(output_dir, "ground_cover_repairs.json"), "w", encoding="utf8") as f:
        json.dump(ground_cover, f, ensure_ascii=False, indent=2)

    import kb_final_access
    kb_final_access.finish(geo, terrain, cols, mats)
    kb_campus_fit.finish()
    kb_reference13.finish(cols,mats)
    import kb_reference14
    kb_reference14.finish()
    import kb_living15
    kb_living15.finish()
    import kb_living16
    kb_living16.finish()
    import kb_living17
    kb_living17.finish()
    import kb_living18
    kb_living18.finish()
    import kb_living19
    kb_living19.finish()
    import kb_living20
    kb_living20.finish()
    import kb_living21
    kb_living21.finish()

    # ---- sky / lighting / render / compositor ----
    kb_stage.setup_world(scene, strength=0.80)
    kb_stage.setup_sun(scene, 205.0, 42.0, energy=4.4)
    kb_stage.setup_render(scene)
    kb_stage.setup_compositor(scene)

    # purge unused fonts
    for f in list(bpy.data.fonts):
        try:
            if f.users == 0:
                bpy.data.fonts.remove(f)
        except Exception:
            pass

    # ---- cameras ----
    shots = kb_cameras.make_shots(terrain)
    frames, total = kb_cameras.build_cameras(scene, terrain, cols["cam"], shots)
    meta = {"fps": 30, "total_frames": total, "shots": []}
    for sh in shots:
        s, e = frames[sh.sid]
        meta["shots"].append({"id": sh.sid, "title": sh.title, "sub": sh.sub, "dur": sh.dur,
                              "frames": sh.frames, "start": s, "end": e, "lens": sh.lens, "notes": sh.notes})
    with open(os.path.join(output_dir, "shots.json"), "w", encoding="utf-8") as stream:
        json.dump(meta, stream, ensure_ascii=False, indent=1)
    log("cameras", len(shots), "total frames", total, "= %.1fs" % (total / 30.0))

    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    polys = sum(len(o.data.polygons) for o in meshes)
    verts = sum(len(o.data.vertices) for o in meshes)
    log("objects", len(bpy.data.objects), "meshes", len(meshes), "verts", verts, "polys", polys)

    out = os.path.join(output_dir, "KB-Campus.blend")
    for image in bpy.data.images:
        if image.packed_file:
            image.filepath_raw = "//" + os.path.basename(image.filepath)
    scene.render.filepath = "//frames/"
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=False, relative_remap=False)
    log("saved", out, "%.1f MB" % (os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    main()
