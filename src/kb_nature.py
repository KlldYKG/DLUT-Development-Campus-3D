"""KB-Campus vegetation v2 — richer species set & planting design matched to the real
campus (2026 photo survey): dense dark conifers (龙柏 / 云杉) around the library &
teaching forecourts, white-pink cherry avenues, 41 red-flowering peach trees along
the lakeside dike & loop, willows at the water, ginkgo rows, 二月兰 drifts, and
layered forest on 锦屏山."""
import math
import random
import numpy as np
from kb_common import (MeshBuilder, icosphere, point_in_poly, poly_centroid, bbox,
                       dist_point_seg, ellipse_ring, offset_ring_normal, fill_ring,
                       resample_line, cyl, disc, box_between)

_SPH = {}


def sph(sub=1):
    if sub not in _SPH:
        _SPH[sub] = icosphere(sub)
    return _SPH[sub]


def _cone(n=8):
    vs = [(math.cos(2 * math.pi * i / n), math.sin(2 * math.pi * i / n), 0.0) for i in range(n)]
    vs.append((0.0, 0.0, 1.0))
    fs = [(i, (i + 1) % n, n) for i in range(n)]
    fs.append(tuple(range(n - 1, -1, -1)))
    return vs, fs


_CONE = _cone(8)


def add_trunk(mb, x, y, z, h, r, mat, n=6):
    vs = []
    for k, (zz, rr) in enumerate(((0.0, r * 1.12), (h, r * 0.66))):
        for i in range(n):
            a = 2 * math.pi * i / n
            vs.append((x + math.cos(a) * rr, y + math.sin(a) * rr, z + zz))
    fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mb.add(vs, fs, mat)


def add_blob(mb, x, y, z, rx, ry, rz, mat, rng, jitter=0.15, sub=1, n_phase=None):
    vs0, fs = sph(sub)
    ph = rng.uniform(0, 6.28) if n_phase is None else n_phase
    vs = []
    for (vx, vy, vz) in vs0:
        j = 1.0 + rng.uniform(-jitter, jitter) + 0.10 * math.sin(vx * 4.1 + ph) * math.cos(vy * 3.7 + ph * 0.6)
        vs.append((x + vx * rx * j, y + vy * ry * j, z + vz * rz * j))
    mb.add(vs, fs, mat, smooth=True)


def add_cone(mb, x, y, z, r, h, mat, n=8, tilt=0.0):
    vs0, fs = _CONE
    vs = []
    for vx, vy, vz in vs0:
        vs.append((x + vx * r + tilt * vz * h, y + vy * r, z + vz * h))
    mb.add(vs, fs, mat, smooth=True)


PALETTES = {
    "broad": ["leaf_dark", "leaf_mid", "leaf_mid", "leaf_light", "leaf_olive"],
    "maple": ["leaf_redmaple", "leaf_redmaple", "leaf_olive"],
    "column": ["leaf_mid", "leaf_dark", "leaf_olive"],
    "ginkgo": ["leaf_yellow", "leaf_lightgreen"],
    "juniper": ["leaf_juniper", "leaf_juniper", "leaf_pine"],
    "spruce": ["leaf_spruce", "leaf_pine", "leaf_pine_dark"],
    "pine": ["leaf_pine", "leaf_pine_dark"],
    "willow": ["leaf_willow", "leaf_lightgreen"],
    "peach": ["leaf_peach", "leaf_pinklight"],
    "cherry": ["leaf_cherry", "leaf_cherry_pink"],
    "cherry_pink": ["leaf_cherry_pink", "leaf_pinklight"],
    "shrub": ["leaf_shrub", "leaf_shrub", "hedge"],
    "shrub_red": ["leaf_shrub_red", "leaf_shrub_red", "leaf_olive"],
}


def add_tree(mb, mats, kind, x, y, z, sc, rng):
    leaf = mats[rng.choice(PALETTES[kind])]
    bark = mats["bark_dark"] if kind in ("juniper", "spruce", "cherry", "cherry_pink", "peach") else mats["bark"]
    if kind in ("broad", "maple"):
        th = (2.5 + rng.random() * 1.1) * sc
        add_trunk(mb, x, y, z - 0.35, th + 0.35, (0.20 if kind == "broad" else 0.15) * sc, bark)
        cr = ((2.7 + rng.random() * 0.9) if kind == "broad" else (1.9 + rng.random() * 0.6)) * sc
        ph = rng.uniform(0, 6.28)
        add_blob(mb, x, y, z + th + cr * 0.72, cr * 1.05, cr * 1.02, cr * 0.88, leaf, rng, 0.14, n_phase=ph)
        nb = 4 if kind == "broad" else 3
        for k in range(nb):
            a = 2 * math.pi * (k + rng.random() * 0.5) / nb
            rr = cr * rng.uniform(0.52, 0.72)
            add_blob(mb, x + math.cos(a) * cr * 0.62, y + math.sin(a) * cr * 0.62,
                     z + th + cr * rng.uniform(0.42, 1.05), rr, rr, rr * 0.84, leaf, rng, 0.16, n_phase=ph + k)
        add_blob(mb, x + rng.uniform(-.5, .5) * sc, y + rng.uniform(-.5, .5) * sc,
                 z + th + cr * 1.12, cr * 0.55, cr * 0.55, cr * 0.5, leaf, rng, 0.15, n_phase=ph + 2)
    elif kind == "column":
        th = (2.6 + rng.random() * 1.0) * sc
        add_trunk(mb, x, y, z - 0.35, th + 0.35, 0.17 * sc, bark)
        hh = (8.8 + rng.random() * 2.6) * sc
        r = (1.45 + rng.random() * 0.4) * sc
        add_blob(mb, x, y, z + th + hh * 0.40, r, r, hh * 0.42, leaf, rng, 0.13)
        add_blob(mb, x, y, z + th + hh * 0.72, r * 0.78, r * 0.78, hh * 0.32, leaf, rng, 0.14)
        add_cone(mb, x, y, z + th + hh * 0.86, r * 0.42, hh * 0.22, leaf)
    elif kind == "ginkgo":
        th = (2.9 + rng.random() * 0.8) * sc
        add_trunk(mb, x, y, z - 0.35, th + 0.35, 0.16 * sc, bark)
        hh = (8.6 + rng.random() * 2.0) * sc
        r = (1.85 + rng.random() * 0.45) * sc
        add_blob(mb, x, y, z + th + hh * 0.42, r, r, hh * 0.42, leaf, rng, 0.14)
        add_blob(mb, x, y, z + th + hh * 0.72, r * 0.78, r * 0.78, hh * 0.30, leaf, rng, 0.14)
        add_cone(mb, x, y, z + th + hh * 0.80, r * 0.45, hh * 0.30, leaf)
    elif kind == "juniper":
        # 龙柏: dense columnar-conical evergreen, 4.5-6.5 m
        th = (0.55 + rng.random() * 0.2) * sc
        add_trunk(mb, x, y, z - 0.3, th + 0.3, 0.10 * sc, bark)
        hh = (4.4 + rng.random() * 1.5) * sc
        r = (0.98 + rng.random() * 0.2) * sc
        add_blob(mb, x, y, z + th + hh * 0.24, r, r, hh * 0.27, leaf, rng, 0.09)
        add_blob(mb, x, y, z + th + hh * 0.50, r * 0.90, r * 0.90, hh * 0.27, leaf, rng, 0.09)
        add_blob(mb, x, y, z + th + hh * 0.74, r * 0.66, r * 0.66, hh * 0.24, leaf, rng, 0.08)
        add_cone(mb, x, y, z + th + hh * 0.80, r * 0.42, hh * 0.26, leaf)
    elif kind == "spruce":
        # 云杉: layered dark tiered conifer
        th = (1.1 + rng.random() * 0.5) * sc
        add_trunk(mb, x, y, z - 0.35, th + 0.35, 0.16 * sc, bark)
        hh = (8.5 + rng.random() * 3.5) * sc
        r = (2.3 + rng.random() * 0.6) * sc
        tiers = 6
        for k in range(tiers):
            t = k / (tiers - 1)
            rr = r * (1.0 - 0.78 * t)
            zz = z + th + hh * 0.08 + hh * 0.72 * t
            add_cone(mb, x, y, zz, rr, hh * 0.34 * (1 - 0.32 * t), leaf, tilt=0.0)
    elif kind == "pine":
        # Chinese pine: bare reddish trunk + umbrella crown
        th = (3.2 + rng.random() * 1.0) * sc
        add_trunk(mb, x, y, z - 0.35, th + 0.35, 0.20 * sc, bark)
        add_trunk(mb, x + 0.5 * sc, y, z + th * 0.72, th * 0.5, 0.11 * sc, bark)
        cr = (2.5 + rng.random() * 0.7) * sc
        add_blob(mb, x, y, z + th + cr * 0.42, cr * 1.15, cr * 1.1, cr * 0.55, leaf, rng, 0.16)
        add_blob(mb, x + cr * 0.55, y + cr * 0.2, z + th + cr * 0.66, cr * 0.62, cr * 0.6, cr * 0.38, leaf, rng, 0.16)
        add_blob(mb, x - cr * 0.5, y - cr * 0.25, z + th + cr * 0.58, cr * 0.58, cr * 0.55, cr * 0.36, leaf, rng, 0.16)
    elif kind == "willow":
        th = (2.4 + rng.random() * 0.8) * sc
        add_trunk(mb, x, y, z - 0.35, th + 0.35, 0.26 * sc, mats["bark"])
        cr = (3.4 + rng.random() * 1.0) * sc
        ph = rng.uniform(0, 6.28)
        add_blob(mb, x, y, z + th + cr * 0.95, cr * 1.14, cr * 1.14, cr * 0.66, leaf, rng, 0.15, n_phase=ph)
        for k in range(4):
            a = 2 * math.pi * (k + rng.random() * .4) / 4
            add_blob(mb, x + math.cos(a) * cr * 0.78, y + math.sin(a) * cr * 0.78, z + th + cr * rng.uniform(0.42, 0.78),
                     cr * 0.58, cr * 0.58, cr * 0.62, leaf, rng, 0.16, n_phase=ph + k)
        add_blob(mb, x, y, z + th + cr * 1.32, cr * 0.62, cr * 0.62, cr * 0.46, leaf, rng, 0.15, n_phase=ph + 1)
    elif kind in ("peach", "cherry", "cherry_pink"):
        th = ((1.55 if kind == "peach" else 2.15) + rng.random() * 0.45) * sc
        add_trunk(mb, x, y, z - 0.3, th + 0.3, 0.13 * sc, bark)
        # spreading scaffold branches
        for k in range(3):
            a = 2 * math.pi * (k + rng.random() * 0.5) / 3
            box_between(mb, (x, y, z + th * 0.82),
                        (x + math.cos(a) * 1.5 * sc, y + math.sin(a) * 1.5 * sc, z + th + 1.15 * sc),
                        0.105 * sc, 0.105 * sc, bark)
        cr = ((1.55 if kind == "peach" else 1.95) + rng.random() * 0.45) * sc
        ph = rng.uniform(0, 6.28)
        # airy blossom cloud made of 6 small clusters held 2.4-4.6 m above ground
        for k in range(6):
            a = 2 * math.pi * (k + rng.random() * 0.5) / 6
            rr = cr * rng.uniform(0.46, 0.68)
            off = cr * rng.uniform(0.55, 0.95)
            add_blob(mb, x + math.cos(a) * off, y + math.sin(a) * off,
                     z + th + cr * rng.uniform(0.75, 1.45), rr, rr, rr * rng.uniform(0.55, 0.72),
                     leaf, rng, 0.20, n_phase=ph + k)
        add_blob(mb, x, y, z + th + cr * 1.52, cr * 0.62, cr * 0.62, cr * 0.42, leaf, rng, 0.18, n_phase=ph)
    elif kind in ("shrub", "shrub_red"):
        cr = (0.62 + rng.random() * 0.3) * sc
        add_blob(mb, x, y, z + cr * 0.62, cr, cr, cr * 0.68, leaf, rng, 0.13)


_raw_add_tree = add_tree

def add_tree(mb, mats, kind, x, y, z, sc, rng):
    start_v,start_f=len(mb.verts),len(mb.faces)
    _raw_add_tree(mb,mats,kind,x,y,z,sc,rng)
    if not hasattr(mb,"tree_records"):
        mb.tree_records=[]
    mb.tree_records.append(dict(kind=kind,root=[x,y,z],scale=sc,
        vertex=[start_v,len(mb.verts)],face=[start_f,len(mb.faces)]))


class Exclusions:
    def __init__(self):
        self.rings = []
        self.segs = []

    def add_ring(self, ring, pad=0.0):
        self.rings.append(offset_ring_normal(ring, pad) if pad else ring)

    def add_seg(self, x0, y0, x1, y1, half):
        self.segs.append((x0, y0, x1, y1, half))

    def add_circle(self, cx, cy, r):
        self.rings.append([(cx + math.cos(2 * math.pi * i / 24) * r, cy + math.sin(2 * math.pi * i / 24) * r) for i in range(24)])

    def free(self, x, y, extra=0.0):
        for r in self.rings:
            x0, y0, x1, y1 = bbox(r)
            if x0 - extra <= x <= x1 + extra and y0 - extra <= y <= y1 + extra:
                if point_in_poly(x, y, r):
                    return False
        for (x0, y0, x1, y1, half) in self.segs:
            if (min(x0, x1) - half - extra) <= x <= (max(x0, x1) + half + extra) and \
               (min(y0, y1) - half - extra) <= y <= (max(y0, y1) + half + extra):
                if dist_point_seg(x, y, x0, y0, x1, y1) < half + extra:
                    return False
        return True


KINDS = ("broad", "maple", "column", "ginkgo", "juniper", "spruce", "pine", "willow",
         "peach", "cherry", "cherry_pink", "shrub", "shrub_red")


def build_vegetation(geo, terrain, col, mats, obst, extra_rings, bridge_segs=None, loop_pts=None):
    from kb_plazas import YINGLAN_CIRCLES

    zm = terrain.h
    rng = random.Random(20261216)
    ex = Exclusions()
    for b in geo["buildings"]:
        c = b["center"]
        if -840 < c[0] < 840 and -940 < c[1] < 780:
            ex.add_ring(b["ring"], 3.0)
    for w in geo["waters"]:
        c = poly_centroid(w["ring"])
        if abs(c[0]) < 900:
            ex.add_ring(w["ring"], 2.6)
    for s in obst:
        ex.add_seg(*s)
    if bridge_segs:
        for s in bridge_segs:
            ex.add_seg(*s)
    if loop_pts:
        for loop, width in loop_pts:
            for a, b in zip(loop, loop[1:]):
                ex.add_seg(a[0], a[1], b[0], b[1], width / 2 + 0.7)
    for r in extra_rings:
        ex.add_ring(r, 0.4)
    # hard-exclude key plazas & corridors
    ex.add_circle(-8, -336, 47.5)         # 书韵广场
    ex.add_circle(-8, -560, 26)           # 校门广场 mound/letters
    ex.add_ring([(147.0, -68.5), (196.0, -72.5), (201.0, -99.0), (160.0, -106.0),
                 (148.0, -91.0)], 1.0)  # 樱兰书驿园路及接入口
    ex.add_circle(-132, -292, 34)         # 湖滨广场
    # R3 第六食堂台地（种植池与入口两侧树木由 build_canteen_site 专门布置）
    from kb_common import rounded_rect_ring
    ex.add_ring(rounded_rect_ring(345.0, -164.0, 35.2, 41.2, 10.0, 6), 0.8)
    ex.add_seg(-99, -456, 99, -456, 2.2)  # 信息楼 fence line
    # keep the front lawn & visual axis from 校门广场 to 信息楼 open
    ex.add_ring([(-36, -552), (24, -552), (24, -456), (-36, -456)], 0.0)
    ex.add_ring([(-94, -522), (94, -522), (94, -462), (-94, -462)], 0.0)

    builders = {k: MeshBuilder("植被 · " + k) for k in KINDS}
    counts = {k: 0 for k in KINDS}
    total = 0

    def put(kind, x, y, sc=1.0, extra=0.0):
        nonlocal total
        if not ex.free(x, y, extra):
            return False
        add_tree(builders[kind], mats, kind, x, y, zm(x, y), sc, rng)
        counts[kind] += 1
        total += 1
        return True

    # ---- 1. formal conifer & street-tree planting along roads ----
    for r in geo["roads"]:
        hw = r["highway"]
        pts = r["line"]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if not (-760 <= cx <= 800 and -720 <= cy <= 820):
            continue
        name = r.get("name") or ""
        if hw == "secondary" and "学府" in name:
            # median ornamentals every ~12 m
            for p in resample_line(pts, 12.0):
                if not (-500 < p[0] < 560 and -700 < p[1] < 640):
                    continue
                if ex.free(p[0], p[1], 0.2):
                    kind = rng.choice(["maple", "cherry_pink", "maple", "cherry"])
                    add_tree(builders[kind], mats, kind, p[0], p[1], zm(p[0], p[1]) + 0.18,
                             0.62 + rng.random() * 0.18, rng)
                    counts[kind] += 1
                    total += 1
            # outer street trees
            for sgn in (-1, 1):
                spts = _off(pts, sgn * 2.6)
                for p in resample_line(spts, 13.0):
                    if not (-500 < p[0] < 560 and -720 < p[1] < 640):
                        continue
                    kind = rng.choice(["juniper", "cherry_pink", "ginkgo", "maple", "cherry"])
                    put(kind, p[0] + rng.uniform(-.6, .6), p[1] + rng.uniform(-.6, .6), 0.9 + rng.random() * 0.25, 0.2)
            continue
        if hw == "tertiary" and "图强" in name:
            for sgn in (-1, 1):
                for p in resample_line(_off(pts, sgn * 6.4), 12.0):
                    if not (-450 < p[0] < 620 and -660 < p[1] < 620):
                        continue
                    kind = rng.choice(["cherry", "juniper", "ginkgo", "broad"])
                    put(kind, p[0] + rng.uniform(-.6, .6), p[1] + rng.uniform(-.6, .6), 0.92 + rng.random() * 0.25, 0.2)
            continue
        if hw in ("tertiary", "residential"):
            for p in resample_line(pts, 14.0):
                if not (-560 < p[0] < 620 and -620 < p[1] < 700):
                    continue
                sgn = rng.choice((-1, 1))
                q = _off([p, pts[min(len(pts) - 1, 1)]], sgn * 5.0)[0]
                kind = rng.choice(["broad", "column", "juniper", "ginkgo", "cherry_pink"])
                put(kind, p[0] + rng.uniform(-1.2, 1.2), p[1] + rng.uniform(-1.2, 1.2), 0.9 + rng.random() * 0.3, 0.3)

    # ---- 2. library conifer ring & cherry blossom group ----
    lcx, lcy = 90.0, -311.0
    for k in range(30):
        a = math.radians(k * 12.0 + 8)
        # skip the west plaza entrance sector
        if 150 < (math.degrees(a) % 360) < 230:
            continue
        rr = 53.5 + (1.2 if k % 2 else 0.0)
        x, y = lcx + math.cos(a) * rr, lcy + math.sin(a) * rr
        kind = "juniper" if k % 3 else "spruce"
        put(kind, x, y, 0.95 + rng.random() * 0.2)
    for k in range(8):
        x = lcx - 24 + k * 8.2
        put("cherry", x + rng.uniform(-1, 1), lcy - 54.5 + rng.uniform(-1, 1), 0.95 + rng.random() * 0.2)

    # ---- 3. 信息楼 forecourt formal rows ----
    for k in range(22):
        x = -94 + k * 9.0
        if -26 < x < 2:
            continue
        put("juniper", x, -452.0, 0.86 + rng.random() * 0.12)
    for k in range(14):
        put("juniper", -96 + k * 14.8, -530.0 + rng.uniform(-.4, .4), 0.8 + rng.random() * 0.12)
    for k in range(6):
        x = 46 + k * 8.5
        y = -481 + rng.uniform(-1.6, 1.6)
        add_tree(builders["cherry"], mats, "cherry", x, y, zm(x, y), 0.92 + rng.random() * 0.14, rng)
        total += 1


    # ---- 4. 校门广场 cherry avenue along 图强路 + yellow forsythia ----
    for side_y in (-570.5, -590.5):
        for k in range(26):
            x = -128 + k * 10.2
            if -46 < x < 30:
                continue  # keep the gate-axis view to letters & sculpture open (both rows)
            if rng.random() < 0.12:
                continue
            put(rng.choice(["cherry", "cherry", "cherry_pink"]), x + rng.uniform(-1, 1), side_y + rng.uniform(-1.2, 1.2),
                0.95 + rng.random() * 0.25)

    # ---- 5. lakeside: willows + 41 red peach + flowering cherries along loop/dike ----
    lake_names = {w["name"]: w["ring"] for w in geo["waters"] if w["name"] in ("涌泉湖", "思源湖")}
    peach_n = 0
    for name, ring in lake_names.items():
        x0, y0, x1, y1 = bbox(ring)
        c = poly_centroid(ring)
        for _ in range(2600):
            if peach_n >= 41 and name == "思源湖":
                break
            x = rng.uniform(x0 - 22, x1 + 22)
            y = rng.uniform(y0 - 22, y1 + 22)
            dmin = 1e9
            for i in range(len(ring)):
                a, b = ring[i], ring[(i + 1) % len(ring)]
                d = dist_point_seg(x, y, a[0], a[1], b[0], b[1])
                if d < dmin:
                    dmin = d
            if dmin < 8.6 or dmin > 20.0:
                continue
            if rng.random() < 0.55:
                continue
            if peach_n < 41 and rng.random() < 0.46:
                if put("peach", x, y, 0.9 + rng.random() * 0.28):
                    peach_n += 1
            elif rng.random() < 0.45:
                put("willow", x, y, 0.95 + rng.random() * 0.3)
            elif rng.random() < 0.5:
                put(rng.choice(["cherry", "broad", "column"]), x, y, 0.9 + rng.random() * 0.25)
    # extra peaches planted in rows on the dike
    for k in range(10):
        x = -170 + k * 13.0
        for yy in (-118.6, -129.4):
            if peach_n < 41 and rng.random() < 0.8:
                if put("peach", x + rng.uniform(-1, 1), yy + rng.uniform(-0.4, 0.4), 0.88 + rng.random() * 0.22):
                    peach_n += 1

    # ---- 6. 樱兰书驿 & teaching-east grove ----
    ygc = (169.0, -85.0)
    # 两侧圆岛保留密植，中间小圆为景石。
    garden_rng = random.Random(723)
    plantings = ((0, -2.1, -1.3, "juniper", 0.73), (0, 1.1, 1.0, "spruce", 0.71),
                 (0, 1.4, -2.3, "juniper", 0.61), (2, -3.6, -3.7, "juniper", 0.92),
                 (2, 0.2, 0.7, "spruce", 0.94), (2, 3.9, -2.0, "juniper", 0.82),
                 (2, -3.3, 3.9, "juniper", 0.85), (2, 3.6, 3.7, "spruce", 0.85))
    for circle, dx, dy, kind, scale in plantings:
        cx, cy, _ = YINGLAN_CIRCLES[circle]
        x, y = cx + dx, cy + dy
        add_tree(builders[kind], mats, kind, x, y, zm(x, y) + 0.22, scale, garden_rng)
        counts[kind] += 1
        total += 1
    # surrounding cherry + juniper grove
    for _ in range(260):
        a = rng.uniform(0, 2 * math.pi)
        rr = rng.uniform(27.5, 46.0)
        x, y = ygc[0] + math.cos(a) * rr, ygc[1] + math.sin(a) * rr * 0.9
        if rng.random() < 0.45:
            put(rng.choice(["juniper", "spruce"]), x, y, 0.85 + rng.random() * 0.25)
        else:
            put(rng.choice(["cherry", "cherry_pink", "broad"]), x, y, 0.9 + rng.random() * 0.25)

    # ---- 7. 趣石园 ----
    park = [p for p in geo["parks"] if p["name"] == "趣石园"]
    if park:
        ring = park[0]["ring"]
        x0, y0, x1, y1 = bbox(ring)
        placed = 0
        for _ in range(700):
            if placed >= 26:
                break
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if not point_in_poly(x, y, ring) or rng.random() < 0.4:
                continue
            kind = rng.choice(["broad", "broad", "pine", "peach", "juniper", "cherry", "maple"])
            if put(kind, x, y, 0.85 + rng.random() * 0.3):
                placed += 1

    # ---- 8. 锦屏山 forest ----
    for wd in geo["woods"]:
        c = poly_centroid(wd["ring"])
        if not (-300 < c[0] < 150 and 50 < c[1] < 700):
            continue
        ring = wd["ring"]
        x0, y0, x1, y1 = bbox(ring)
        placed = 0
        for _ in range(5200):
            if placed >= 420:
                break
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if not point_in_poly(x, y, ring):
                continue
            kind = rng.choice(["spruce", "spruce", "pine", "pine", "broad", "broad", "juniper", "ginkgo"])
            if put(kind, x, y, 0.95 + rng.random() * 0.4):
                placed += 1

    # ---- 9. 二期草坪: perimeter belt + one specimen clump ----
    lawn = [g for g in geo["grass"] if g["name"] and "二期草坪" in g["name"]]
    if lawn:
        ring = lawn[0]["ring"]
        x0, y0, x1, y1 = bbox(ring)
        for _ in range(4200):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if not point_in_poly(x, y, ring):
                continue
            dmin = 1e9
            for i in range(len(ring)):
                a, b = ring[i], ring[(i + 1) % len(ring)]
                d = dist_point_seg(x, y, a[0], a[1], b[0], b[1])
                if d < dmin:
                    dmin = d
            if dmin < 24 and rng.random() < 0.42:
                put(rng.choice(["broad", "juniper", "spruce", "ginkgo", "column", "pine"]), x, y, 0.92 + rng.random() * 0.32)
            elif dmin > 45 and rng.random() < 0.008:
                put(rng.choice(["broad", "pine"]), x, y, 0.95 + rng.random() * 0.3)

    # ---- 10. campus scatter (green pockets) ----
    placed = 0
    boundary = geo["boundary"][0]["ring"] if geo["boundary"] else None
    living = None
    for it in geo["other"]:
        if it.get("role") == "living_area":
            living = it["ring"]
    for _ in range(11000):
        if placed >= 600:
            break
        x, y = rng.uniform(-490, 620), rng.uniform(-470, 700)
        if boundary is not None and not point_in_poly(x, y, boundary):
            if living is None or not point_in_poly(x, y, living):
                continue
        if rng.random() < 0.30:
            continue
        kind = rng.choice(["broad", "broad", "broad", "juniper", "juniper", "spruce", "ginkgo", "column", "willow", "cherry_pink", "peach"])
        if put(kind, x, y, 0.85 + rng.random() * 0.38):
            placed += 1

    # ---- 10b. south front belt & living-area garden clusters ----
    placed_s = 0
    for _ in range(3200):
        if placed_s >= 240:
            break
        x, y = rng.uniform(-200, 220), rng.uniform(-560, -462)
        # keep the two front lawns readable (信息楼前区), plant the flanks & road edge
        if -100 < x < 102 and y > -534:
            if rng.random() < 0.9:
                continue
        if rng.random() < 0.35:
            continue
        kind = rng.choice(["broad", "broad", "juniper", "spruce", "cherry_pink", "ginkgo", "column", "pine"])
        if put(kind, x, y, 0.88 + rng.random() * 0.35):
            placed_s += 1
    placed_l = 0
    for _ in range(3600):
        if placed_l >= 230:
            break
        x, y = rng.uniform(262, 592), rng.uniform(-370, 118)
        if living is not None and not point_in_poly(x, y, living):
            continue
        if rng.random() < 0.35:
            continue
        kind = rng.choice(["broad", "broad", "juniper", "spruce", "ginkgo", "cherry_pink", "column", "maple"])
        if put(kind, x, y, 0.85 + rng.random() * 0.32):
            placed_l += 1

    # ---- 11. outer context greenery ----
    placed = 0
    for _ in range(5200):
        if placed >= 480:
            break
        x, y = rng.uniform(-760, 800), rng.uniform(-680, 800)
        if boundary is not None and point_in_poly(x, y, boundary):
            continue
        if living is not None and point_in_poly(x, y, living):
            continue
        if rng.random() < 0.45:
            continue
        put(rng.choice(["broad", "broad", "broad", "column", "spruce", "spruce", "pine", "juniper", "ginkgo"]), x, y, 0.95 + rng.random() * 0.45)

    # ---- 12. gym flanking spruce rows & planting ----
    for sgn in (-1, 1):
        for k in range(7):
            x = -366 + sgn * (22 + k * 5.2)
            put("spruce", x, -128.0 - 1.1 * k * 0.0 + rng.uniform(-.5, .5), 0.72 + rng.random() * 0.12)
    for k in range(8):
        put(rng.choice(["juniper", "cherry_pink", "broad"]), -438 + k * 13.5, -122 + rng.uniform(-2, 2), 0.85 + rng.random() * 0.2)

    # ---- 13. shrubs / hedge balls along plazas, fence & buildings ----
    for k in range(24):
        x = -98 + k * 8.6
        if -24 < x < 2:
            continue
        add_tree(builders[rng.choice(["shrub", "shrub_red"])], mats, "shrub", x, -459.2 + rng.uniform(-.2, .2),
                 zm(x, -459.2), 1.0 + rng.random() * 0.25, rng)
        total += 1
    for k in range(18):
        a = 2 * math.pi * k / 18
        if 150 < (math.degrees(a) % 360) < 230:
            continue
        kind = rng.choice(["shrub", "shrub_red"])
        add_tree(builders[kind], mats, kind, -8 + math.cos(a) * 45.0, -336 + math.sin(a) * 45.0,
                 zm(-8 + math.cos(a) * 45.0, -336 + math.sin(a) * 45.0), 1.05 + rng.random() * 0.3, rng)
        total += 1

    objs = []
    for k, mb in builders.items():
        if mb.verts:
            objs.append(mb.build(col, name=f"植被 · {k}"))
    print("[nature] trees total %d, species counts %s, peach(lake) %d" % (total, counts, peach_n))
    return objs


def _off(pts, d):
    out = []
    n = len(pts)
    for i in range(n):
        if i == 0:
            tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == n - 1:
            tx, ty = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        out.append((pts[i][0] + nx * d, pts[i][1] + ny * d))
    return out


# ===========================================================================
def build_rocks(geo, terrain, col, mats):
    """趣石园 boulders, 二月兰 drifts, forsythia bands around plazas, hedge flower beds."""
    zm = terrain.h
    rng = random.Random(88)
    mb = MeshBuilder("趣石园景石")
    park = [p for p in geo["parks"] if p["name"] == "趣石园"]
    if park:
        ring = park[0]["ring"]
        x0, y0, x1, y1 = bbox(ring)
        n = 0
        for _ in range(500):
            if n >= 24:
                break
            x, y = rng.uniform(x0 + 5, x1 - 5), rng.uniform(y0 + 5, y1 - 5)
            if not point_in_poly(x, y, ring):
                continue
            rx = rng.uniform(1.6, 4.3)
            rz = rng.uniform(1.2, 3.2)
            ry = rng.uniform(1.2, 2.6)
            z = zm(x, y)
            add_blob(mb, x, y, z + rz * 0.34, rx, ry, rz, mats[rng.choice(["rock", "rock_light", "rock_pink", "name_stone"])], rng, 0.22, sub=2)
            n += 1
    objs = [mb.build(col, name="趣石园 · 景石群")]

    fb = MeshBuilder("二月兰与花境")
    # 二月兰 drifts (purple-blue ground cover) — under trees east of C & around hill foot
    # R6：删去图书馆东侧 (118,-296) 与钟楼脚 (46,-300) 两片——前者落在图书馆平面内、后者盖住钟楼基座与台阶入口；
    # 另移开压硬地/压路的 3 片（均移到周边草地，逐点校核距道路红线 ≥11 m、距建筑/跑道/水体留余量）：
    #   (-300,150,14,6)→(-252,158,11,5) 压田径场北弯跑道；
    #   (-52,128,16,6)→(-24,154,16,6) 与 (-240,40,12,6)→(-220,30,12,6) 分别压 1076344082 / 1076344089 三级路路缘与人行道。
    # 樱兰书驿园路落回实景位置后，南侧花斑避开新环路和汀步。
    patches = [(214, -24, 12, 7), (226, -6, 9, 6), (165, -105, 5, 3), (92, 126, 14, 5),
               (-24, 154, 16, 6), (-220, 30, 12, 6),
               (-252, 158, 11, 5), (240, 160, 12, 6)]
    for (px, py, rx, ry) in patches:
        for k in range(3):
            ring = ellipse_ring(px + rng.uniform(-3, 3), py + rng.uniform(-2, 2), rx * rng.uniform(.6, 1.0), ry * rng.uniform(.6, 1.0), 20)
            v, f = fill_ring(ring, zm, 0.10 + 0.004 * k)
            fb.add(v, f, mats["flower_purple"])
    # yellow forsythia / flower bands at 校门广场 flanks & 学府大街 median accents
    z0 = zm(-8, -556)
    for sgn in (-1, 1):
        for k in range(4):
            x = -8 + sgn * (20 + k * 5.2)
            ring = ellipse_ring(x, -559 - 0.3 * k, 2.6, 1.5, 14)
            v, f = fill_ring(ring, lambda xx, yy: z0 + 0.13, 0.0)
            fb.add(v, f, mats["flower_yellow"])
    # flower bed around 校名石
    sx, sy = 31.0, -492.0
    ring = ellipse_ring(sx, sy, 7.0, 2.7, 24)
    v, f = fill_ring(ring, zm, 0.10)
    fb.add(v, f, mats["flower_red"])
    ring2 = ellipse_ring(sx, sy, 5.0, 1.9, 20)
    v, f = fill_ring(ring2, zm, 0.115)
    fb.add(v, f, mats["flower_yellow"])
    objs.append(fb.build(col, name="二月兰与花境"))
    return objs
