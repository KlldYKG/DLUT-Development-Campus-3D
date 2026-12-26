"""KB-Campus landmarks & plazas v2.

Rebuilt against 2023-2026 official campus photographs:
- circular glass library drum + SW flat-roof wing, book-rhyme radial plaza;
- white arch pedestrian bridge with teal glass canopy (学苑桥) over 学府大街;
- inner red-asphalt lakeside loop hugging each lake + granite dike + lamps/benches;
- south gate plaza: '腾飞' wing sculpture on tiered flower mound + standing white
  letters '大连理工大学' + blossom avenue;
- south-east library/teaching lawn details, 樱兰书驿 three tangent circles garden;
- upgraded 400 m track, west grandstand with curved canopy, courts.
"""
import math
import kb_final_access as access
import random
from kb_common import (MeshBuilder, ribbon, fill_ring, catmull_rom, resample_line,
                       poly_centroid, offset_ring_normal, point_in_poly, bbox, poly_area,
                       stadium_ring, ellipse_ring, dist_point_seg, offset_ring,
                       cyl, disc, annulus, curved_roof_grid, icosphere, add_sign_text,
                       box_between,
                       rounded_rect_ring)
from kb_site import _densify, _strip_fill, ROAD_SPEC, _offset_polyline, _poly_fill_ground, add_mowing_stripes

YINGLAN_CIRCLES = [(158.7, -80.4, 7.6), (170.0, -81.6, 3.7), (180.3, -94.0, 12.2)]
LAKE_DIKE_WAY = 1076344124
LAKE_SOUTH_WAY = 1076344125
LAKE_WEST_PATH = 1076344123
LAKE_NORTH_ARC = [
    (-168.41, -121.68), (-164.1, -112.2), (-161.1, -100.2),
    (-157.6, -79.5), (-154.4, -59.5), (-150.1, -40.1),
    (-142.7, -26.4), (-135.1, -20.8), (-124.8, -19.5),
    (-115.4, -21.8), (-108.3, -25.0), (-98.75, -37.9),
    (-88.0, -51.0), (-78.0, -66.0), (-66.0, -82.0),
    (-63.0, -96.0), (-65.0, -111.0), (-77.4, -125.84),
]


# ===========================================================================
# 1. LAKESIDE PARK (2026 renovation)
# ===========================================================================
def build_lakescape(geo, terrain, col, mats, rng_seed=21):
    zm = terrain.h
    rng = random.Random(rng_seed)
    mb = MeshBuilder("环湖步道与滨水景观")
    names = {w["name"]: w["ring"] for w in geo["waters"]}
    paths = {path["id"]: path["line"] for path in geo["paths"]}
    south = paths[LAKE_SOUTH_WAY]
    west = paths[LAKE_WEST_PATH]
    dike_way = paths[LAKE_DIKE_WAY]
    east_join = dike_way.index(south[0])
    dike_ctrl = dike_way[:east_join + 1]
    curves = [("涌泉湖", south, 2.5), ("思源湖", LAKE_NORTH_ARC, 2.0)]
    loops = []
    total = 0.0
    for name, ctrl, width in curves:
        loop = catmull_rom(ctrl, 4)
        total += sum(math.dist(a, b) for a, b in zip(loop, loop[1:]))
        loops.append((name, loop, width))
        v, f = ribbon(loop, width, z_fn=zm, z_off=0.12)
        mb.add(v, f, mats["track_red"])
        # white guide lines both edges
        for s in (-1, 1):
            lp = _offset_polyline(loop, s * (width / 2 - 0.16))
            v, f = ribbon(lp, 0.11, z_fn=zm, z_off=0.145)
            mb.add(v, f, mats["marking"])

    # --- dike path between the two lakes (granite, 450 m2) ---
    dike = catmull_rom(dike_ctrl, 5, closed=False)
    links = (
        (dike, 4.8),
        (catmull_rom(west[:5], 4), 2.8),
        (catmull_rom(west[13:], 4), 2.8),
        (catmull_rom(dike_way[east_join:], 4), 2.8),
    )
    for line,width in links:
        _strip_fill(mb,_densify(line,0.8),-width/2,width/2,4,zm,0.15,mats["granite"])
    for s in (-1, 1):
        v, f = ribbon(_offset_polyline(dike, s * 2.42), 0.2, z_fn=zm, z_off=0.165)
        mb.add(v, f, mats["granite_light"])

    # --- mile markers every ~50 m on the inner loop ---
    for name, loop, width in loops:
        seg = [(a, b, math.dist(a, b)) for a, b in zip(loop, loop[1:])]
        for target in range(50, int(sum(s[2] for s in seg)), 50):
            a = 0.0
            for p, q, L in seg:
                if a + L >= target:
                    t = (target - a) / L
                    x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
                    ang = math.atan2(q[1] - p[1], q[0] - p[0])
                    mb.box(x, y, zm(x, y) + 0.12, 0.22, 0.95, 0.025,
                           mats["white"], rot_z=ang)
                    break
                a += L
    # --- 34 garden lamps ---
    lamp_count = 0
    for name, loop, width in loops:
        n_l = 18 if name == "涌泉湖" else 12
        for k in range(n_l):
            i = int(k * len(loop) / n_l)
            p = loop[i]
            q = loop[(i + 1) % len(loop)]
            tx, ty = q[0] - p[0], q[1] - p[1]
            L = math.hypot(tx, ty) or 1.0
            nx, ny = ty / L, -tx / L
            x, y = p[0] + nx * 2.1, p[1] + ny * 2.1
            gz = zm(x, y)
            cyl(mb, x, y, gz - 0.1, gz + 3.3, 0.07, 0.055, mats["metal_dark"], n=7)
            mb.box(x, y, gz + 3.28, 0.34, 0.34, 0.36, mats["lamp_warm"])
            mb.box(x, y, gz + 3.64, 0.46, 0.46, 0.07, mats["metal_dark"])
            lamp_count += 1
    for k in range(4):
        x = -160 + k * 32
        y = -124.8
        gz = zm(x, y)
        cyl(mb, x, y, gz - 0.1, gz + 3.3, 0.07, 0.055, mats["metal_dark"], n=7)
        mb.box(x, y, gz + 3.28, 0.34, 0.34, 0.36, mats["lamp_warm"])
        mb.box(x, y, gz + 3.64, 0.46, 0.46, 0.07, mats["metal_dark"])
        lamp_count += 1

    # --- benches (16) on loop + dike, 2 swings ---
    wood = mats.get("wood", mats["plaza_red"])

    def bench(x, y, ang, gz):
        mb.box(x, y, gz + 0.38, 1.75, 0.46, 0.09, wood, rot_z=ang)
        mb.box(x - math.cos(ang + math.pi / 2) * 0.22, y - math.sin(ang + math.pi / 2) * 0.22,
               gz + 0.46, 1.75, 0.08, 0.42, wood, rot_z=ang)
        for s in (-0.62, 0.62):
            mb.box(x + math.cos(ang) * s, y + math.sin(ang) * s, gz, 0.10, 0.46, 0.40, mats["metal_dark"], rot_z=ang)

    for k in range(6):
        x = -172 + k * 19.0
        bench(x, -127.8 + 0.4 * math.sin(k), 0.0, zm(x, -127.8))
    for k, (name, loop, width) in enumerate(loops):
        n_b = 5
        for j in range(n_b):
            i = int((j + 0.5) * len(loop) / n_b)
            p, q = loop[i], loop[(i + 1) % len(loop)]
            tx, ty = q[0] - p[0], q[1] - p[1]
            L = math.hypot(tx, ty) or 1.0
            nx, ny = ty / L, -tx / L
            x, y = p[0] + nx * 2.35, p[1] + ny * 2.35
            bench(x, y, math.atan2(ty, tx), zm(x, y))
    # two swings near south-east shore (photo: wooden A-frames)
    for k, (sx, sy) in enumerate(((-58.0, -176.0), (-51.0, -168.0))):
        gz = zm(sx, sy)
        for s in (-0.8, 0.8):
            mb.box(sx + s, sy, gz, 0.10, 1.3, 2.3, mats["metal_dark"])
        mb.box(sx, sy, gz + 2.28, 2.0, 0.12, 0.12, mats["metal_dark"])
        for s in (-0.34, 0.34):
            mb.box(sx + s, sy, gz + 0.55, 0.05, 0.05, 1.7, mats["metal_dark"])
        mb.box(sx, sy, gz + 0.55, 0.72, 0.42, 0.07, wood)

    # --- south lakeside plaza with standing white campus-name letters ---
    # Keep the planting island between the twin walks and clear of traffic.
    for radius,ry,dz,key in [(8.0,5.2,0.11,"plaza"),(7.5,4.8,0.14,"lawn"),
                             (6.3,3.7,0.17,"flower_red"),(4.3,2.3,0.20,"flower_yellow")]:
        ring = ellipse_ring(-129,-275,radius,ry,48)
        v,f = fill_ring(ring,zm,dz)
        mb.add(v,f,mats[key])
    zpl = zm(-129,-281)
    mb.box(-129, -281, zpl + 0.15, 13.4, 0.55, 0.42, mats["granite_light"])
    add_sign_text(col, "湖滨 · 校名立体字", "大连理工大学", (-129, -281.3, zpl + 1.32),
                  (math.pi / 2, 0, 0), 1.62, mats["white_letter"], extrude=0.22, spacing=1.06)
    # --- lotus pads in 涌泉湖 NW bay ---
    wl = terrain.water_level("涌泉湖") or 80.35
    for k in range(46):
        a = rng.uniform(0, 2 * math.pi)
        rad = rng.uniform(0.35, 0.92)
        x = -128 + math.cos(a) * 52 * rad * 0.55 - 18
        y = -188 + math.sin(a) * 46 * rad * 0.55 + 6
        if point_in_poly(x, y, names["涌泉湖"]):
            disc(mb, x, y, wl + 0.025, rng.uniform(0.35, 0.72), mats.get("lily", mats["pitch_green"]), n=9)
    ob = mb.build(col, name="环湖步道 · 堤岸 · 座椅 · 庭院灯")
    print("[site] lake outer arcs %.0f m, shared dike %.0f m, lamps %d" %
          (total, sum(math.dist(a, b) for a, b in zip(dike, dike[1:])), lamp_count))
    return ob, loops + [("连接步道", line, width) for line, width in links], total


# ===========================================================================
# 2. 学苑桥 – white arch footbridge with teal glass canopy
# ===========================================================================
def build_bridge(geo, terrain, col, mats):
    zm = terrain.h
    bridge = [p for p in geo["paths"] if p["name"] == "学苑桥"][0]
    A, B = bridge["line"][0], bridge["line"][-1]
    dx, dy = B[0] - A[0], B[1] - A[1]
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    za, zb = terrain.CANTEEN_PAD + .37, zm(B[0], B[1]) + 1.2
    mid = ((A[0] + B[0]) / 2, (A[1] + B[1]) / 2)
    zroad = zm(mid[0], mid[1])
    zmid = max(za, zb, zroad + 5.2) + 0.4

    def P(t, s=0.0, z=0.0):
        return (A[0] + dx * t + nx * s, A[1] + dy * t + ny * s, z)

    def zdeck(t):
        if t < 0.43:
            return za + (zmid - za) * t / 0.43
        if t > 0.57:
            return zb + (zmid - zb) * (1.0 - t) / 0.43
        return zmid

    def zarch(t):
        return zdeck(t) + 6.4 * (math.sin(math.pi * max(0.0, min(1.0, t))) ** 0.92)

    mb = MeshBuilder("学苑桥")
    N = 26
    ts = [i / N for i in range(N + 1)]
    hw = 2.55
    # deck underside and white girders
    bot = [P(t, -hw, zdeck(t) - 0.34) for t in ts] + [P(t, hw, zdeck(t) - 0.34) for t in ts]
    n1 = N + 1
    faces = []
    for i in range(N):
        faces.append((i, i + 1, n1 + i + 1, n1 + i))
    mb.add(bot, [tuple(reversed(f)) for f in faces], mats["granite_light"])
    # 罩棚内的两段台阶与中部平台，防滑条随踏步横铺。
    walking = []
    for start, end in ((0.0, 0.43), (0.43, 0.57), (0.57, 1.0)):
        count = max(1, math.ceil(abs(zdeck(end) - zdeck(start)) / 0.17))
        for i in range(count):
            a = start + (end - start) * i / count
            b = start + (end - start) * (i + 1) / count
            z = zdeck(a if end <= 0.43 else b)
            walking.append((a, b, z))
    for i, (a, b, z) in enumerate(walking):
        mb.add([P(a, -hw, z), P(b, -hw, z), P(b, hw, z), P(a, hw, z)],
               [(0, 1, 2, 3)], mats["granite"])
        if i == 0:
            continue
        prev_z = walking[i - 1][2]
        if abs(z - prev_z) > 0.01:
            riser = [P(a, -hw, prev_z), P(a, hw, prev_z), P(a, hw, z), P(a, -hw, z)]
            mb.add(riser, [(0, 1, 2, 3) if z > prev_z else (3, 2, 1, 0)], mats["granite"])
            high = a + math.copysign(0.065 / L, z - prev_z)
            edge_z = max(z, prev_z) + 0.008
            lo, hi = sorted((a, high))
            mb.add([P(lo, -hw + 0.09, edge_z), P(hi, -hw + 0.09, edge_z),
                    P(hi, hw - 0.09, edge_z), P(lo, hw - 0.09, edge_z)],
                   [(0, 1, 2, 3)], mats["metal_dark"])
    for s in (-hw, hw):
        for i in range(N):
            a = P(ts[i], s, zdeck(ts[i]))
            b = P(ts[i + 1], s, zdeck(ts[i + 1]))
            box_between(mb, (a[0], a[1], a[2] - 0.22), (b[0], b[1], b[2] - 0.22), 0.30, 0.62, mats["steel_white"])
    # arch ribs both sides + cross braces + hangers
    for s in (-hw, hw):
        for i in range(N):
            a = P(ts[i], s, zarch(ts[i]))
            b = P(ts[i + 1], s, zarch(ts[i + 1]))
            box_between(mb, a, b, 0.42, 0.50, mats["steel_white"])
    for i in range(2, N - 1, 2):
        a = P(ts[i], -hw, zarch(ts[i]))
        b = P(ts[i], hw, zarch(ts[i]))
        box_between(mb, a, b, 0.16, 0.20, mats["steel_white"])
    # hangers & inclined stays
    for i in range(1, N):
        t = ts[i]
        if i % 2 == 0:
            for s in (-hw, hw):
                a = P(t, s, zarch(t))
                b = P(t, s, zdeck(t))
                box_between(mb, a, b, 0.075, 0.075, mats["steel_white"])
    for s in (-hw, hw):
        for i in (3, 6, 9, 17, 20, 23):
            t = ts[i]
            tt = min(0.98, max(0.02, t + (0.06 if i < 13 else -0.06)))
            a = P(t, s, zarch(t))
            b = P(tt, s, zdeck(tt))
            box_between(mb, a, b, 0.08, 0.08, mats["steel_white"])
    # teal glass canopy (vaulted between ribs, middle 68%)
    t0, t1 = 0.16, 0.84
    cols = 6
    rows = 18
    cverts = []
    for i in range(rows + 1):
        t = t0 + (t1 - t0) * i / rows
        for j in range(cols + 1):
            u = j / cols * 2 - 1
            s = u * (hw - 0.15)
            vault = 4.4 * (math.sin(math.pi * t) ** 0.9)
            z = zdeck(t) + 0.35 + vault * (0.55 + 0.45 * (1 - u * u))
            cverts.append(P(t, s, z))
    cfaces = []
    for i in range(rows):
        for j in range(cols):
            a = i * (cols + 1) + j
            cfaces.append((a, a + 1, a + cols + 2, a + cols + 1))
    mb.add(cverts, cfaces, mats["glass_teal"], smooth=True)
    # purlins across canopy every 3 rows
    for i in range(0, rows + 1, 3):
        t = t0 + (t1 - t0) * i / rows
        zc = zdeck(t) + 0.30 + 4.4 * (math.sin(math.pi * t) ** 0.9)
        for j in range(cols):
            u0, u1 = j / cols * 2 - 1, (j + 1) / cols * 2 - 1
            s0, s1 = u0 * (hw - 0.15), u1 * (hw - 0.15)
            a = P(t, s0, zdeck(t) + 0.35 + 4.4 * (math.sin(math.pi * t) ** 0.9) * (0.55 + 0.45 * (1 - u0 * u0)))
            b = P(t, s1, zdeck(t) + 0.35 + 4.4 * (math.sin(math.pi * t) ** 0.9) * (0.55 + 0.45 * (1 - u1 * u1)))
            box_between(mb, (a[0], a[1], a[2] - 0.07), (b[0], b[1], b[2] - 0.07), 0.09, 0.10, mats["steel_white"])
    # handrails
    for s in (-hw + 0.08, hw - 0.08):
        for hz in (0.55, 1.05):
            for i in range(N):
                a = P(ts[i], s, zdeck(ts[i]) + hz)
                b = P(ts[i + 1], s, zdeck(ts[i + 1]) + hz)
                box_between(mb, a, b, 0.07, 0.07, mats["steel_white"])
        for i in range(0, N + 1, 1):
            a = P(ts[i], s, zdeck(ts[i]))
            b = P(ts[i], s, zdeck(ts[i]) + 1.08)
            box_between(mb, a, b, 0.07, 0.07, mats["steel_white"])
    # end abutments & steps down to ground
    # 实景为台阶中间的暗红双侧可握扶手，24 米按梁面投影近似。
    delta = 12.0 / L
    for start, end in ((0.43 - delta, 0.43), (0.57, 0.57 + delta)):
        box_between(mb, P(start, 0, zdeck(start) + 0.9), P(end, 0, zdeck(end) + 0.9),
                    0.095, 0.085, mats["plaza_red"])
        for i in range(7):
            t = start + (end - start) * i / 6
            box_between(mb, P(t, 0, zdeck(t) - 0.18), P(t, 0, zdeck(t) + 0.90),
                        0.065, 0.065, mats["metal_dark"])
    access.bridge_landing(mb, mats, A, (-ux,-uy), za, za, 0)
    west_foot = (B[0]+ux*4.09, B[1]+uy*4.09)
    access.bridge_landing(mb, mats, B, (ux,uy), zb, zm(*west_foot)+.17, 7)
    ob = mb.build(col, name="学苑桥 · 白色拱桥与玻璃雨棚")
    return ob, zmid


# ===========================================================================
# 3. 书韵广场 – radial plaza between 信息楼, 钟楼, 图书馆 and the lakes
# ===========================================================================
def build_shuyun_plaza(terrain, col, mats):
    cx, cy = -8.0, -336.0
    z = terrain.h(cx, cy) + 0.11
    mb = MeshBuilder("书韵广场")
    disc(mb, cx, cy, z, 46.0, mats["plaza_cream"], n=64)
    for r_in, r_out, mat in ((41.0, 43.0, mats["granite_light"]), (33.0, 36.2, mats["plaza_red"]),
                             (22.0, 24.4, mats["plaza_red"]), (11.0, 13.0, mats["granite_light"])):
        annulus(mb, cx, cy, z + 0.012, r_in, r_out, mat, n=64)
    # radial paving lines
    for k in range(24):
        a = 2 * math.pi * k / 24
        for rr0, rr1, wid in ((13.0, 22.0, 0.42), (24.4, 33.0, 0.42), (36.2, 41.0, 0.34)):
            rmid = (rr0 + rr1) / 2
            px, py = cx + math.cos(a) * rmid, cy + math.sin(a) * rmid
            mb.box(px, py, z + 0.012, rr1 - rr0, wid, 0.025, mats["granite_light"], rot_z=a)
    # central raised roundel: flower bed + low water bowl / sculpture base
    annulus(mb, cx, cy, z + 0.02, 8.6, 11.0, mats["granite"], n=40)
    disc(mb, cx, cy, z + 0.16, 8.6, mats["lawn"], n=40)
    annulus(mb, cx, cy, z + 0.18, 5.2, 7.6, mats["flower_red"], n=36)
    annulus(mb, cx, cy, z + 0.18, 2.4, 4.6, mats["flower_yellow"], n=32)
    disc(mb, cx, cy, z + 0.62, 2.4, mats["granite_light"], n=24)
    cyl(mb, cx, cy, z + 0.62, z + 2.5, 0.7, 0.45, mats["gold"], n=12)
    return mb.build(col, name="书韵广场 · 放射铺装")


# ===========================================================================
# 4. 校门广场 (south on 图强路): tiered flower mound, 腾飞 sculpture, white letters
# ===========================================================================
def _bezier(p0, p1, p2, n=12):
    out = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        z = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        out.append((x, z))
    return out


def _wing_blade(mb, cx, cy, cz, p0, p1, p2, w0, w1, thick, mat, y_tilt=0.0, n=14):
    """Curved tapered blade in the XZ plane centred at (cx,cy,cz); pts are relative."""
    pts = _bezier(p0, p1, p2, n)
    stations = []
    for i, (x, z) in enumerate(pts):
        x2, z2 = pts[min(i + 1, n)]
        x1, z1 = pts[max(i - 1, 0)]
        tx, tz = x2 - x1, z2 - z1
        L = math.hypot(tx, tz) or 1.0
        nx, nz = -tz / L, tx / L
        t = i / n
        w = w0 * (1 - t) + w1 * t
        stations.append((x, z, nx, nz, w))
    verts = []
    for (x, z, nx, nz, w) in stations:
        yt = y_tilt * x
        for s in (-1, 1):
            for yy in (-thick / 2, thick / 2):
                verts.append((cx + x + nx * s * w / 2, cy + yt + yy, cz + z + nz * s * w / 2))
    faces = []
    for i in range(n):
        a = i * 4
        b = (i + 1) * 4
        # four side faces of each station prism segment: indices per station [top-left, top-right?, ...]
        # ordering: s=-1 (yy- then yy+), s=+1 (yy- then yy+)
        faces += [(a + 0, b + 0, b + 1, a + 1), (a + 2, a + 3, b + 3, b + 2),
                  (a + 0, a + 2, b + 2, b + 0), (a + 1, b + 1, b + 3, a + 3)]
    mb.add(verts, faces, mat)
    # end caps
    a0 = 0
    mb.add([verts[0], verts[1], verts[3], verts[2]], [(0, 1, 2, 3)], mat)
    e = n * 4
    mb.add([verts[e + 0], verts[e + 1], verts[e + 3], verts[e + 2]], [(3, 2, 1, 0)], mat)


def build_south_entrance(terrain, col, mats):
    zm = terrain.h
    cx, cy = -8.0, -556.0
    z0 = zm(cx, cy)
    mb = MeshBuilder("校门广场")
    # paved forecourt
    v, f = fill_ring(ellipse_ring(cx, -563.0, 38.0, 15.0, 44), zm, 0.075)
    mb.add(v, f, mats["plaza"])
    for r, mat in ((30.0, mats["plaza_cream"]), (26.0, mats["plaza_red"])):
        ring = ellipse_ring(cx, -563.0, r, r * 0.34, 40)
        v, f = fill_ring(ring, zm, 0.09)
        mb.add(v, f, mat)
    # tiered flower mound (3 terraces) centred slightly north
    mound_y = -553.0
    tiers = ((15.5, 0.55), (11.2, 1.10), (7.0, 1.65))
    for i, (r, h) in enumerate(tiers):
        cyl(mb, cx, mound_y, z0 - 0.15, z0 + h, r, r, mats["hedge"] if i < 2 else mats["lawn"], n=40, smooth=True)
        annulus(mb, cx, mound_y, z0 + h + 0.012, r - 0.55, r, mats["granite_light"], n=40)
        # flower ring on terrace top
        if i == 0:
            annulus(mb, cx, mound_y, z0 + h + 0.02, r - 3.4, r - 0.9, mats["flower_yellow"], n=40)
        elif i == 1:
            annulus(mb, cx, mound_y, z0 + h + 0.02, r - 2.6, r - 0.8, mats["flower_red"], n=36)
    # sculpture base: low white drum + pedestal ring
    cyl(mb, cx, mound_y, z0 + 1.65, z0 + 2.55, 3.0, 2.3, mats["white"], n=24)
    annulus(mb, cx, mound_y, z0 + 2.56, 1.4, 2.3, mats["granite_light"], n=24)
    base_z = z0 + 2.6
    # "腾飞" abstract soaring-bird sculpture: blue swoosh + four golden wings
    _wing_blade(mb, cx, mound_y, base_z, (-3.3, 0.55), (-1.1, 1.55), (3.1, 1.65), 0.85, 0.22, 0.46, mats["sculpt_blue"], y_tilt=0.0)
    _wing_blade(mb, cx, mound_y, base_z, (0.2, 0.2), (2.0, 2.4), (5.8, 5.6), 1.50, 0.14, 0.30, mats["gold"], y_tilt=0.045)
    _wing_blade(mb, cx, mound_y, base_z, (-0.2, 0.2), (-1.8, 2.8), (-5.4, 6.2), 1.45, 0.14, 0.30, mats["gold"], y_tilt=-0.045)
    _wing_blade(mb, cx, mound_y, base_z + 0.15, (0.1, 0.1), (1.0, 1.8), (2.7, 3.5), 0.95, 0.12, 0.26, mats["gold_dark"], y_tilt=0.03)
    _wing_blade(mb, cx, mound_y, base_z + 0.15, (-0.1, 0.1), (-0.9, 2.0), (-2.5, 3.9), 0.90, 0.12, 0.26, mats["gold_dark"], y_tilt=-0.03)
    # white bird head / crest at the centre
    _wing_blade(mb, cx, mound_y, base_z + 0.2, (0.0, 0.0), (0.5, 1.6), (2.2, 2.9), 0.75, 0.10, 0.32, mats["white"], y_tilt=0.02)
    # low box hedge ring around mound foot
    annulus(mb, cx, mound_y, z0 + 0.30, 17.0, 18.4, mats["hedge"], n=48)
    # standing white university-name letters on low plinth facing south
    mb.box(cx, -568.4, z0 + 0.02, 16.2, 0.72, 0.42, mats["granite_light"])
    add_sign_text(col, "校门广场 · 校名立体字", "大连理工大学", (cx, -568.8, z0 + 1.46),
                  (math.pi / 2, 0, 0), 1.95, mats["white_letter"], extrude=0.26, spacing=1.05)
    ob = mb.build(col, name="校门广场 · 腾飞雕塑与校名立体字")
    # bollards along north-west border of the forecourt
    bb = MeshBuilder("广场隔离柱")
    for k in range(10):
        x = -44 + k * 8.2
        if abs(x - cx) < 14:
            continue
        y = -573.6
        gz = zm(x, y)
        cyl(bb, x, y, gz - 0.1, gz + 0.62, 0.14, 0.13, mats["granite_light"], n=10)
        cyl(bb, x, y, gz + 0.62, gz + 0.68, 0.16, 0.16, mats["metal_dark"], n=10)
    ob2 = bb.build(col, name="广场隔离柱")
    return ob, ob2


# ===========================================================================
# 5. 信息楼前区: iron fence, name stone ('校名石'), flagpoles, striped lawn
# ===========================================================================
def build_info_forecourt(terrain, col, mats, geo):
    zm = terrain.h
    mb = MeshBuilder("信息楼前区")
    # striped front lawn (mowing bands)
    lawn_ring = [(-99, -530), (99, -530), (99, -456), (-99, -456)]
    v, f = fill_ring(lawn_ring, zm, 0.055)
    mb.add(v, f, mats["lawn"])
    add_mowing_stripes(mb, lawn_ring, 0.0, 3.0, zm, 0.075, mats["lawn_light"])
    add_mowing_stripes(mb, lawn_ring, 90.0, 18.0, zm, 0.072, mats["lawn_dark"])

    # iron fence with brick base along the lawn's north edge (gap at building axis)
    fy = -455.5
    gap = (-27.0, 3.0)
    for seg in ((-99.0, gap[0]), (gap[1], 99.0)):
        x0, x1 = seg
        n = int((x1 - x0) / 2.4)
        for i in range(n):
            xa = x0 + (x1 - x0) * i / n
            xb = x0 + (x1 - x0) * (i + 1) / n
            xm = (xa + xb) / 2
            gz = zm(xm, fy)
            mb.box(xm, fy, gz - 0.1, xb - xa, 0.32, 0.42, mats["granite_light"])
            mb.box(xm, fy, gz + 1.55, xb - xa, 0.07, 0.07, mats["iron_fence"])
            mb.box(xm, fy, gz + 1.05, xb - xa, 0.05, 0.05, mats["iron_fence"])
            for xx in (xa, xb):
                mb.box(xx, fy, gz + 0.3, 0.075, 0.075, 1.32, mats["iron_fence"])
        # taller posts every 4 bays
        for i in range(0, n + 1, 4):
            xx = x0 + (x1 - x0) * i / n
            gz = zm(xx, fy)
            mb.box(xx, fy, gz + 0.3, 0.16, 0.16, 1.55, mats["iron_fence"])
            mb.box(xx, fy, gz + 1.85, 0.26, 0.26, 0.10, mats["iron_fence"])
    # gate piers at gap
    for gx in gap:
        gz = zm(gx, fy)
        mb.box(gx, fy, gz - 0.2, 0.85, 0.85, 2.35, mats["granite_light"])
        mb.box(gx, fy, gz + 2.1, 1.05, 1.05, 0.16, mats["stone_dark"])

    # name stone (校名石) – natural grey jasper boulder with red engraved university name
    sx, sy = 31.0, -492.0
    sgz = zm(sx, sy)
    vs0, fs = icosphere(2)
    rng = random.Random(5)
    vs = []
    for vx, vy, vz in vs0:
        j = 1.0 + 0.10 * math.sin(vx * 9.0 + 1.0) + 0.06 * math.sin(vy * 13.0) + 0.05 * math.sin(vz * 11.0 + 2.0)
        vs.append((sx + vx * 4.9 * j, sy + vy * 1.55 * j, sgz + 1.05 + vz * 2.05 * j))
    mb.add(vs, fs, mats["name_stone"], smooth=True)
    # planted bed around boulder
    v, f = fill_ring(ellipse_ring(sx, sy, 7.6, 3.1, 28), zm, 0.085)
    mb.add(v, f, mats["soil"])
    for k in range(12):
        a = 2 * math.pi * k / 12
        x, y = sx + math.cos(a) * 6.7, sy + math.sin(a) * 2.5
        cyl(mb, x, y, zm(x, y) + 0.07, zm(x, y) + 0.52, 0.55, 0.5, mats["hedge"], n=10)
    # flagpoles + red flags
    for k, fx in enumerate((8.0, 16.0, 24.0)):
        fy2 = -473.0 - k * 1.2
        gz = zm(fx, fy2)
        cyl(mb, fx, fy2, gz - 0.2, gz + 13.6, 0.10, 0.055, mats["steel_white"], n=10)
        cyl(mb, fx, fy2, gz + 13.6, gz + 13.95, 0.16, 0.05, mats["gold"], n=10)
        # flag with gentle wave (subdivided strip)
        vs_f = []
        nflag = 8
        for i in range(nflag + 1):
            t = i / nflag
            xx = fx + 0.12 + t * 2.6
            yy = fy2 + 0.28 * t * t + 0.06 * math.sin(t * 6.0)
            zz0 = gz + 11.6 + 0.05 * math.sin(t * 5.0)
            vs_f.append((xx, yy, zz0))
            vs_f.append((xx, yy, zz0 + 1.55 - 0.05 * t))
        mb.add(vs_f, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(nflag)], mats["red_letter"])
    # hedge + conifer strip behind fence
    for k in range(30):
        x = -94 + k * 6.4
        if -30 < x < 6:
            continue
        y = -461.5
        cyl(mb, x, y, zm(x, y) + 0.05, zm(x, y) + 0.62, 0.62, 0.56, mats["hedge"], n=10)

    ob_a = mb.build(col, name="信息楼前区 · 校名石 · 旗杆 · 铁艺围栏")
    # engraved red characters separate objects (so they can be edited independently)
    add_sign_text(col, "校名石 · 校名", "大连理工大学", (sx, sy - 1.66, sgz + 1.74),
                  (math.pi / 2, 0, 0), 0.66, mats["red_letter"], extrude=0.10, spacing=1.06)
    add_sign_text(col, "校名石 · 校区", "开发区校区", (sx - 0.3, sy - 1.62, sgz + 1.10),
                  (math.pi / 2, 0, 0), 0.34, mats["red_letter"], extrude=0.08, spacing=1.10)
    return ob_a


# ===========================================================================
# 6. 樱兰书驿 – three tangent circles reading garden (south of teaching C)
# ===========================================================================
def build_yinglan_garden(terrain, col, mats):
    zm = terrain.h
    mb = MeshBuilder("????")
    # ???????????????????????
    plaza = [(158.8, -76.7), (164.0, -74.7), (169.4, -76.8), (174.4, -79.7),
             (180.6, -79.2), (187.0, -81.0), (188.1, -87.8), (178.0, -90.1),
             (172.4, -94.2), (167.2, -93.2), (161.6, -89.9), (158.5, -86.1)]
    _poly_fill_ground(mb, plaza, zm, 0.185, mats["asphalt_light"], rings=7)
    links = [
        ([(152.8, -79.0), (149.8, -78.5), (149.4, -81.0), (152.9, -81.6)], "granite"),
        ([(183.5, -79.4), (190.0, -77.2), (192.0, -80.5), (188.2, -84.3),
          (183.0, -83.4)], "asphalt_light"),
        ([(185.2, -93.5), (192.0, -91.8), (196.8, -91.6), (197.8, -94.6),
          (190.6, -95.4), (185.8, -98.7)], "asphalt_light"),
    ]
    for ring, material in links:
        _poly_fill_ground(mb, ring, zm, 0.18, mats[material], rings=5)

    for (x, y, radius), width, material, opening in zip(
            YINGLAN_CIRCLES, (1.65, 1.00, 1.95), ("asphalt_light", "track_red", "track_red"),
            ((151.1, -80.4), None, (192.5, -94.0))):
        centerline = radius - width / 2
        rim = ellipse_ring(x, y, centerline, centerline, 54)
        v, f = ribbon(rim, width, closed=True, z_fn=zm, z_off=0.211)
        mb.add(v, f, mats[material])
        for edge in (radius - width, radius):
            rim = ellipse_ring(x, y, edge, edge, 54)
            v, f = ribbon(rim, 0.1, closed=True, z_fn=zm, z_off=0.222)
            if edge == radius and opening is not None:
                f = [face for point, face in zip(rim, f) if math.dist(point, opening) >= 1.55]
            mb.add(v, f, mats["granite_light"])
        bed = ellipse_ring(x, y, radius - width, radius - width, 44)
        _poly_fill_ground(mb, bed, zm, 0.22, mats["lawn"], rings=5)

    stones = catmull_rom([(160.0, -87.4), (163.0, -90.2), (166.0, -93.9),
                          (168.7, -96.0)], 5)
    for a, b in zip(stones, stones[1:]):
        x, y = a
        angle = math.atan2(b[1] - y, b[0] - x)
        mb.box(x, y, zm(x, y) + 0.08, 0.67, 1.16, 0.1, mats["granite_light"], rot_z=angle)

    x, y, _ = YINGLAN_CIRCLES[1]
    verts, faces = icosphere(1)
    rock = [(x + vx * 1.25, y + vy * 0.95, zm(x, y) + 0.65 + vz * 0.8)
            for vx, vy, vz in verts]
    mb.add(rock, faces, mats["rock_light"], smooth=True)
    for x, y, angle in ((162.0, -75.7, 0.45), (185.0, -83.0, -0.75), (186.8, -98.3, 0.9)):
        z = zm(x, y)
        mb.box(x, y, z + 0.05, 2.3, 0.55, 0.39, mats["granite"], rot_z=angle)
        mb.box(x, y, z + 0.44, 2.3, 0.55, 0.10, mats["wood"], rot_z=angle)
    return mb.build(col, name="???? ? ??????????")


# ===========================================================================
# 7. Sports: 400 m track + west grandstand + football field, basketball, tennis
# ===========================================================================
def build_sports(geo, terrain, col, mats):
    zm = terrain.h
    objs = []
    # ---------------- 田径场 ----------------
    cx, cy = -335.0, 71.0
    R_out, Lh = 48.0, 44.0
    lane = 1.22
    R_in = R_out - 8 * lane
    zt = zm(cx, cy) + 0.10
    mb = MeshBuilder("田径场")
    outer = stadium_ring(cx, cy, Lh, R_out, 24)
    inner = stadium_ring(cx, cy, Lh, R_in, 24)
    verts = [(p[0], p[1], zt) for p in outer] + [(p[0], p[1], zt) for p in inner]
    n = len(outer)
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mb.add(verts, faces, mats["track_run"])
    for k in range(0, 9):
        r = R_in + k * lane
        ring = stadium_ring(cx, cy, Lh, r, 24)
        v, f = ribbon(ring, 0.085, z_fn=lambda x, y: zt, z_off=0.02)
        mb.add(v, f, mats["marking"])
    v, f = fill_ring(inner, lambda x, y: zt, 0.015)
    mb.add(v, f, mats["pitch_green"])
    # mowing stripes on the football pitch
    inner_ring = inner if poly_area(inner) > 0 else list(reversed(inner))
    add_mowing_stripes(mb, inner_ring, 90.0, 6.3, lambda x, y: zt, 0.035, mats["pitch_green_light"])
    fl, fw = 100.0, 64.0

    def rect_lines(x0, y0, x1, y1, mat, w=0.14):
        pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
        for a, b in zip(pts[:-1], pts[1:]):
            v, f = ribbon([a, b], w, z_fn=lambda x, y: zt, z_off=0.05)
            mb.add(v, f, mat)

    rect_lines(cx - fw / 2, cy - fl / 2, cx + fw / 2, cy + fl / 2, mats["marking"])
    rect_lines(cx - fw / 2 + 0.12, cy - fl / 2 + 0.12, cx + fw / 2 - 0.12, cy + fl / 2 - 0.12, mats["marking"])
    v, f = ribbon([(cx - fw / 2, cy), (cx + fw / 2, cy)], 0.14, z_fn=lambda x, y: zt, z_off=0.05)
    mb.add(v, f, mats["marking"])
    ring = ellipse_ring(cx, cy, 9.15, 9.15, 40)
    for i in range(len(ring)):
        v, f = ribbon([ring[i], ring[(i + 1) % len(ring)]], 0.13, z_fn=lambda x, y: zt, z_off=0.05)
        mb.add(v, f, mats["marking"])
    disc(mb, cx, cy, zt + 0.05, 0.22, mats["marking"], n=12)
    for s in (-1, 1):
        y0 = cy + s * fl / 2
        rect_lines(cx - 20.15, y0, cx + 20.15, y0 - s * 16.5, mats["marking"])
        rect_lines(cx - 9.15, y0, cx + 9.15, y0 - s * 5.5, mats["marking"])
        v, f = ribbon([(cx, y0 - s * 11.0), (cx, y0 - s * 9.15)], 0.13, z_fn=lambda x, y: zt, z_off=0.05)
        mb.add(v, f, mats["marking"])
    for s in (-1, 1):
        gy = cy + s * fl / 2
        for gx in (cx - 3.66, cx + 3.66):
            cyl(mb, gx, gy, zt, zt + 2.44, 0.065, 0.065, mats["white"], n=8)
            # net support
            box_between2 = None
        mb.box(cx, gy, zt + 2.40, 7.44, 0.10, 0.10, mats["white"])
        for gx in (cx - 3.66, cx + 3.66):
            mb.box(gx, gy - s * 0.6, zt + 2.38, 0.08, 1.2, 0.08, mats["white"])

    from kb_sport_access import grandstand
    grandstand(mb,mats,zm,cx,cy,zt)
    # floodlights
    for fx, fy in ((cx - 56, cy - 88), (cx + 56, cy - 88), (cx - 56, cy + 88), (cx + 56, cy + 88)):
        gz = zm(fx, fy)
        cyl(mb, fx, fy, gz - 0.5, gz + 19.0, 0.24, 0.15, mats["metal_grey"], n=10)
        mb.box(fx, fy, gz + 18.2, 3.4, 0.9, 2.0, mats["metal_dark"])
        mb.box(fx, fy - 0.48, gz + 18.5, 3.0, 0.10, 1.5, mats["light_panel"])
    objs.append(mb.build(col, name="田径场 · 跑道 · 看台 · 主席台"))

    # ---------------- 篮球场 (8 片 + 2026 围网) ----------------
    mb = MeshBuilder("篮球场")
    bx0, bx1, by0, by1 = 186.0, 234.0, -12.0, 123.0
    mbz = max(zm(bx0, by0), zm(bx1, by1), zm(bx0, by1), zm(bx1, by0)) + 0.12
    v, f = fill_ring([(bx0, by0), (bx1, by0), (bx1, by1), (bx0, by1)], lambda x, y: mbz - 0.1, 0.0)
    mb.add(v, f, mats["court_green"])
    cw, cl = 15.0, 28.0
    colx = [bx0 + 6.0 + cw / 2, bx1 - 6.0 - cw / 2]
    rowy = [by0 + 8.0 + k * 31.5 + cl / 2 for k in range(4)]
    for cxx in colx:
        for cyy in rowy:
            ring = [(cxx - cw / 2, cyy - cl / 2), (cxx + cw / 2, cyy - cl / 2),
                    (cxx + cw / 2, cyy + cl / 2), (cxx - cw / 2, cyy + cl / 2)]
            v, f = fill_ring(ring, lambda x, y: mbz, 0.02)
            mb.add(v, f, mats["court_blue"] if rowy.index(cyy) % 2 == 0 else mats["court_red"])
            edge = ring + [ring[0]]
            for a, b in zip(edge[:-1], edge[1:]):
                v, f = ribbon([a, b], 0.12, z_fn=lambda x, y: mbz, z_off=0.04)
                mb.add(v, f, mats["marking"])
            v, f = ribbon([(cxx - cw / 2, cyy), (cxx + cw / 2, cyy)], 0.12, z_fn=lambda x, y: mbz, z_off=0.04)
            mb.add(v, f, mats["marking"])
            cr = ellipse_ring(cxx, cyy, 1.8, 1.8, 18)
            for i in range(len(cr)):
                v, f = ribbon([cr[i], cr[(i + 1) % len(cr)]], 0.10, z_fn=lambda x, y: mbz, z_off=0.04)
                mb.add(v, f, mats["marking"])
            for s in (-1, 1):
                gy = cyy + s * cl / 2
                access.basket(mb, mats, cxx, gy, s, mbz+.02)

    floor = mbz-.10
    inner = [(186,-12),(234,-12),(234,123),(186,123)]
    outer = [(184,-14),(236,-14),(236,125),(184,125)]
    for i in range(4):
        j = (i+1)%4
        mb.quad(*[(x,y,floor) for x,y in (outer[i],outer[j],inner[j],inner[i])], mats["court_green"])
    access.west_fence(mb,mats,floor)
    fence_h = 4.2
    per = outer
    for a, b in zip(per, per[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        nseg = max(2, int(L / 6))
        for k in range(nseg):
            t0, t1 = k / nseg, (k + 1) / nseg
            p0 = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)
            p1 = (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)
            mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
            ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
            gz = floor
            mb.box(p0[0], p0[1], gz - 0.3, 0.14, 0.14, fence_h + 0.3, mats["metal_dark"])
            mb.box(mx, my, gz + 0.08, L / nseg, 0.05, fence_h, mats["fence"], rot_z=ang)
            mb.box(mx, my, gz + fence_h, L / nseg, 0.08, 0.08, mats["metal_dark"], rot_z=ang)
    objs.append(mb.build(col, name="篮球场 · 2026 加装围网"))

    # ---------------- 室外网球场 (6 片) ----------------
    mb = MeshBuilder("网球场")
    tx0, tx1, ty0, ty1 = -479.0, -426.0, -121.0, -44.0
    tz = max(zm(tx0, ty0), zm(tx1, ty1), zm(tx0, ty1), zm(tx1, ty0)) + 0.10
    v, f = fill_ring([(tx0, ty0), (tx1, ty0), (tx1, ty1), (tx0, ty1)], lambda x, y: tz - 0.1, 0.0)
    mb.add(v, f, mats["court_green"])
    for cxx in (-468.5, -450.5, -432.5):
        for cyy in (-65.5, -94.0):
            hw, hl = 5.0, 11.2
            ring = [(cxx - hw, cyy - hl), (cxx + hw, cyy - hl), (cxx + hw, cyy + hl), (cxx - hw, cyy + hl)]
            v, f = fill_ring(ring, lambda x, y: tz, 0.02)
            mb.add(v, f, mats["court_blue"])
            edge = ring + [ring[0]]
            for a, b in zip(edge[:-1], edge[1:]):
                v, f = ribbon([a, b], 0.09, z_fn=lambda x, y: tz, z_off=0.04)
                mb.add(v, f, mats["marking"])
            for yy in (cyy - hl + 4.5, cyy + hl - 4.5):
                v, f = ribbon([(cxx - hw, yy), (cxx + hw, yy)], 0.09, z_fn=lambda x, y: tz, z_off=0.04)
                mb.add(v, f, mats["marking"])
            v, f = ribbon([(cxx, cyy - hl + 4.5), (cxx, cyy + hl - 4.5)], 0.07, z_fn=lambda x, y: tz, z_off=0.04)
            mb.add(v, f, mats["marking"])
            mb.box(cxx, cyy, tz, 0.06, 12.8, 0.92, mats["fence"])
            mb.box(cxx - hw - 0.3, cyy, tz, 0.09, 0.09, 1.07, mats["metal_dark"])
            mb.box(cxx + hw + 0.3, cyy, tz, 0.09, 0.09, 1.07, mats["metal_dark"])
    objs.append(mb.build(col, name="室外网球场"))
    return objs


def box_between_simple(mb, p0, p1, w, h, mat):
    """Re-exported local copy to avoid circular import at module load."""
    from kb_common import box_between
    box_between(mb, p0, p1, w, h, mat)


# ===========================================================================
# 8. Ground finishes: lawns, living-area paving, parks, striped lawns
# ===========================================================================
def build_paved_areas(geo, terrain, col, mats):
    zm = terrain.h
    mb = MeshBuilder("草坪 · 铺装 · 公园地面")
    # living area 憩苑：R4 起不再用整块扇形草坪面（其线性插值标高会浮起 0.3–1 m 盖住院内铺装）；
    # 地面直接由地形（草色）承担，柏油路网、砖铺院坝、花园与停车由 kb_living 按影像铺设。
    for it in geo["other"]:
        if it.get("role") == "living_area":
            continue
    # grass polygons (OSM): 二期草坪 etc, with mowing stripes
    for g in geo["grass"]:
        ring = g["ring"]
        c = poly_centroid(ring)
        if abs(c[0]) > 800 or abs(c[1]) > 800:
            continue
        if not (g.get("name") and "二期草坪" in g["name"]):
            continue          # small OSM lawn scraps overlap the new plazas; base terrain is lawn-green
        v, f = fill_ring(ring, zm, 0.065)
        mb.add(v, f, mats["lawn"])
        if True:
            inner = offset_ring_normal(ring, -4.0)
            if poly_area(inner) < 0:
                inner = list(reversed(inner))
            add_mowing_stripes(mb, inner, 28.0, 8.2, zm, 0.083, mats["lawn_light"])
            add_mowing_stripes(mb, inner, -62.0, 25.0, zm, 0.076, mats["lawn_dark"])
    # parks
    for p in geo["parks"]:
        c = poly_centroid(p["ring"])
        if abs(c[0]) > 800:
            continue
        if p["name"] == "趣石园":
            v, f = fill_ring(p["ring"], zm, 0.072)
            mb.add(v, f, mats["park_ground"])
        else:
            # R4：憩苑中心花园改由 kb_living.build_living_area 按 Bing z19 影像重建
            #（外圈红陶步道 + X 形对角园路 + 中心圆广场 + 草坪），此处不再重复铺装。
            continue
    # level pad around clock tower (follows terrain)
    v, f = fill_ring(ellipse_ring(30.0, -288.0, 10.5, 10.5, 28), zm, 0.14)
    mb.add(v, f, mats["granite_light"])
    return mb.build(col, name="草坪 · 铺装 · 公园地面")


# ===========================================================================
# R3 · 第六食堂前区（71.2 m 台地、挡墙、无障碍坡道、停车位、非机动车棚）
# ===========================================================================
def build_canteen_site(terrain, col, mats, geo):
    import random as _rnd
    zm = terrain.h
    pad = terrain.CANTEEN_PAD
    deck = pad + 0.32          # R3 台地面标高 71.52：高于整平后局部抬升的地形，形成整片硬质台地
    cx, cy = 345.0, -164.0
    hx, hy, rr = 35.5, 41.5, 10.0
    mb = MeshBuilder("第六食堂 · 前区台地与停车")

    def P(x, y, dz=0.0):
        return (x, y, zm(x, y) + dz)

    # --- terrace paving (rounded rectangle) --------------------------------
    r_pad = rounded_rect_ring(cx, cy, hx, hy, rr, 8)
    zconst = lambda x, y: deck
    v, f = fill_ring(r_pad, zconst, 0.050)
    mb.add(v, f, mats["paving_warm"])
    # apron around building (light stone) reading as the concourse
    b = [x for x in geo["buildings"] if x["id"] == 375541048][0]
    ring = b["ring"]
    if poly_area(ring) < 0:
        ring = list(reversed(ring))
    apron = offset_ring_normal(ring, 5.4)
    if poly_area(apron) > 0:
        v, f = fill_ring(apron, zconst, 0.068)
        mb.add(v, f, mats["plaza"])
    # subtle 8 m paving joints on the concourse
    for k in range(-3, 4):
        yy = cy + k * 8.2
        v, f = ribbon([(cx - hx + 1.5, yy), (cx + hx - 1.5, yy)], 0.10, z_fn=zconst, z_off=0.078)
        mb.add(v, f, mats["paving_warm"])

    # --- perimeter retaining walls where the terrace is above grade -------
    wall_ring = offset_ring_normal(rounded_rect_ring(cx, cy, hx + 0.15, hy + 0.15, rr, 8), 0.45)
    # Split the long west retaining wall at both sides of the bridge approach.
    split = []
    for a,c in zip(wall_ring,wall_ring[1:]+wall_ring[:1]):
        split.append(a)
        if max(a[0],c[0]) < 311:
            for y in sorted((-152.5,-146.0),reverse=a[1]>c[1]):
                if min(a[1],c[1]) < y < max(a[1],c[1]):
                    split.append((a[0]+(c[0]-a[0])*(y-a[1])/(c[1]-a[1]),y))
    wall_ring = split
    nw = len(wall_ring)
    for i in range(nw):
        a, c = wall_ring[i], wall_ring[(i + 1) % nw]
        mx, my = (a[0] + c[0]) / 2, (a[1] + c[1]) / 2
        # outward probe
        ox, oy = mx - cx, my - cy
        ol = math.hypot(ox, oy) or 1.0
        g_out = zm(mx + ox / ol * 1.6, my + oy / ol * 1.6)
        hw = deck + 0.20 - g_out
        if hw < 0.35 or (mx<311 and (-191<my<-166 or -152.5<my<-146)) or my < -202:
            continue
        z_lo = g_out - 0.8
        z_hi = deck + 0.16
        nx, ny = (c[1] - a[1]), -(c[0] - a[0])
        L = math.hypot(c[0] - a[0], c[1] - a[1]) or 1.0
        nx, ny = -ny / L, nx / L
        # outward normal for CCW ring should point away from center
        if (mx - cx) * nx + (my - cy) * ny < 0:
            nx, ny = -nx, -ny
        mb.add([(a[0], a[1], z_lo), (c[0], c[1], z_lo), (c[0], c[1], z_hi), (a[0], a[1], z_hi)],
               [(0, 1, 2, 3)], mats["stone_ashlar"])
        # granite coping
        mb.add([(a[0] - nx * 0.28, a[1] - ny * 0.28, z_hi), (c[0] - nx * 0.28, c[1] - ny * 0.28, z_hi),
                (c[0] + nx * 0.12, c[1] + ny * 0.12, z_hi), (a[0] + nx * 0.12, a[1] + ny * 0.12, z_hi)],
               [(0, 1, 2, 3)], mats["granite_light"])
        mb.add([(a[0] + nx * 0.12, a[1] + ny * 0.12, z_hi - 0.14), (c[0] + nx * 0.12, c[1] + ny * 0.12, z_hi - 0.14),
                (c[0] + nx * 0.12, c[1] + ny * 0.12, z_hi), (a[0] + nx * 0.12, a[1] + ny * 0.12, z_hi)],
               [(0, 1, 2, 3)], mats["granite_light"])

    # --- covered bike racks on west side (near bridge / 憩苑 flow) ----------
    bx0, by0 = 313.8, -150.0
    for k in range(7):
        yy = by0 - k * 2.1
        for dxx in (-0.45, 0.45):
            mb.box(bx0 + dxx, yy, deck + 0.06, 0.07, 0.07, 0.78, mats["metal_dark"])
        mb.box(bx0, yy, deck + 0.82, 1.08, 0.07, 0.07, mats["metal_dark"])
    mb.box(bx0, by0 - 6.3, deck + 2.30, 3.4, 15.8, 0.12, mats["frame_white"])
    for yy in (by0 + 0.8, by0 - 6.3, by0 - 13.4):
        mb.box(bx0 + 1.35, yy, deck + 0.06, 0.12, 0.12, 2.28, mats["metal_dark"])
        mb.box(bx0 - 1.35, yy, deck + 0.06, 0.12, 0.12, 2.28, mats["metal_dark"])

    # R7 west entrance: independent low/high landings. Geometry is illustrative.
    top=deck+0.092
    low=zm(305.0,-182.5)+0.224
    def slab(x0,x1,y0,y1,z,mat):
        mb.box((x0+x1)/2,(y0+y1)/2,z-0.34,x1-x0,y1-y0,0.34,mats[mat])
    slab(305.08,306.05,-183.6,-181.4,low,"granite")
    slab(309.25,314.15,-183.6,-181.4,top,"granite")
    x0,x1,ry=306.05,309.25,-182.5
    def ramp(t,off,h=0):
        return x0+(x1-x0)*t,ry+off,low+(top-low)*t+h
    mb.add([ramp(0,-0.95),ramp(1,-0.95),ramp(1,0.95),ramp(0,0.95)],
           [(0,1,2,3)],mats["granite_light"])
    for side in (-0.91,0.91):
        mb.add([ramp(0,side),ramp(1,side),ramp(1,side,-0.4),ramp(0,side,-0.4)],
               [(0,1,2,3)],mats["granite"])
        for h in (0.7,0.92):
            box_between(mb,ramp(0,side,h),ramp(1,side,h),0.045,0.045,mats["metal_railing"])
        for k in range(5):
            mb.box(*ramp(k/4,side,-0.025),0.05,0.05,0.965,mats["metal_railing"])
    stair_low=zm(307,-176)+0.29
    slab(305.65,309.8,-172.3,-168.4,stair_low-0.01,"granite")
    slab(305.15,307.6,-179.7,-172.3,stair_low,"granite")
    slab(305.2,309.55,-181.42,-179.65,low-0.02,"granite")
    for k in range(3):
        xx=307.6+0.46*k
        height=stair_low+(top-stair_low)*(k+1)/3
        slab(xx,xx+0.46,-179.7,-172.3,height,"granite_light")
        mb.box(xx+0.065,-176,height,0.07,7.4,0.007,mats["granite"])
    slab(308.98,313.8,-179.7,-172.3,top,"granite_light")
    # Southern drive, clear of the former parked cars. Transition off the deck.
    import kb_site
    route=[(302,-182.9),(302,-184.2),(303,-186.5),(310,-192),(317,-196),(330,-199.7),
           (345,-203.5),(360,-207.5),(366,-209),(371,-211)]
    def drive_z(x,y):
        west=min(1,max(0,(x-301)/7))
        east=min(1,max(0,(373-x)/5))
        fall=min(1,max(0,(-y-205.8)/6))
        blend=west*east*(1-fall)*min(1,max(0,(-y-183.6)/3.9))
        g=zm(x,y)+0.215
        return g+max(0,deck+0.115-g)*blend
    # Side face of the raised approach where it leaves the terrace.
    drive=kb_site._densify(route,0.75)
    approach_start=len(mb.verts)
    for side in (-3.65,3.65):
        edge=kb_site._offset_polyline(drive,side)
        for u,v in zip(edge,edge[1:]):
            mb.add([(*u,drive_z(*u)),(*v,drive_z(*v)),(*v,zm(*v)-0.1),(*u,zm(*u)-0.1)],
                   [(0,1,2,3)],mats["stone_ashlar"])
    kb_site._strip_fill(mb,drive,-3.65,3.65,10,drive_z,0,mats["asphalt_antislip"])
    for side in (-1,1):
        kb_site._strip_fill(mb,drive,side*3.65,side*3.82,1,drive_z,0.02,mats["granite"])
    # Taper only the eastern edge at the west landing, including the kerb.
    for i in range(approach_start,len(mb.verts)):
        x,y,z=mb.verts[i]
        if y > -186.0 and x>302:
            relief=max(0,min(1,(y+186.0)/2.1))
            mb.verts[i]=(x-(x-302)*0.214*relief,y,z)
    # Preserve west and south pedestrian landings, keep vehicles off them.
    parking_start=len(mb.verts)
    # --- parking row south of concourse (8 standard + 2 accessible) --------
    px0, px1 = 320.2, 349.6
    py0, py1 = -201.4, -196.4
    mb.box((px0 + px1) / 2, (py0 + py1) / 2, deck + 0.064, px1 - px0 + 1.2, py1 - py0 + 0.8, 0.012, mats["asphalt"])
    xs = [px0]
    widths = [2.62] * 8 + [3.55, 3.55]
    for wdt in widths:
        xs.append(xs[-1] + wdt)
    for xx in xs:
        mb.box(xx, (py0 + py1) / 2, deck + 0.077, 0.11, py1 - py0 - 0.15, 0.012, mats["marking"])
    mb.box((px0 + px1) / 2, py1 - 0.03, deck + 0.077, px1 - px0, 0.11, 0.012, mats["marking"])
    # accessible stalls (blue surface + white pictogram bars)
    for i in (8, 9):
        ax0, ax1 = xs[i] + 0.15, xs[i + 1] - 0.15
        acx = (ax0 + ax1) / 2
        mb.box(acx, (py0 + py1) / 2, deck + 0.073, ax1 - ax0, py1 - py0 - 0.25, 0.010, mats["paint_blue"])
        # simple wheelchair pictogram (head + body + wheel arc bars)
        mb.box(acx, (py0 + py1) / 2 + 0.25, deck + 0.082, 0.30, 0.30, 0.008, mats["white"])
        mb.box(acx, (py0 + py1) / 2 - 0.15, deck + 0.082, 0.25, 0.60, 0.008, mats["white"])
        for s in (-1, 1):
            mb.box(acx + s * 0.38, (py0 + py1) / 2 - 0.15, deck + 0.081, 0.07, 0.72, 0.008, mats["white"])
    # a few parked cars (consistent with the street furniture style)
    car_cols = [mats["white"], mats["metal_dark"], mats["metal_grey"], mats["sign_blue"]]
    for k, idx in enumerate((1, 4, 6)):
        ccx = (xs[idx] + xs[idx + 1]) / 2
        ccol = car_cols[k % len(car_cols)]
        mb.box(ccx, (py0 + py1) / 2, deck + 0.27, 1.78, 4.35, 0.62, ccol, rot_z=math.pi / 2)
        mb.box(ccx, (py0 + py1) / 2, deck + 0.90, 1.58, 2.35, 0.52, mats["glass_dark"], rot_z=math.pi / 2)
        mb.box(ccx, (py0 + py1) / 2, deck + 1.43, 1.50, 2.0, 0.06, ccol, rot_z=math.pi / 2)

    # Rotate the entire bay row, including cars and paint, along the road.
    for i in range(parking_start,len(mb.verts)):
        x,y,z=mb.verts[i]
        dx,dy=x-320.2,y+196.4
        x,y=317+0.968*dx+0.251*dy,-200-0.251*dx+0.968*dy
        mb.verts[i]=(x,y,drive_z(x,y)+z-deck-0.055)
    # --- planters & feature trees ------------------------------------------
    def planter(px, py, sx=3.2, sy=1.0, mat=mats["flower_red"]):
        mb.box(px, py, deck + 0.06, sx + 0.36, sy + 0.36, 0.46, mats["granite_light"])
        mb.box(px, py, deck + 0.46, sx, sy, 0.24, mats["shrub"])
        mb.box(px, py, deck + 0.66, sx * 0.86, sy * 0.72, 0.16, mat)
    planter(318.0, -160.0, 1.0, 6.2, mats["flower_yellow"])

    planter(374.0, -150.0, 0.95, 5.0, mats["flower_red"])

    try:
        import kb_nature
        rng = random.Random(31216)
        builders = {}
        trees = [("cherry", 320.7, -155.5, 0.92), ("cherry", 320.8, -167.0, 0.88),
                 ("broad", 373.2, -171.0, 0.95), ("broad", 372.5, -187.5, 0.90),
                 
                 ("ginkgo", 375.0, -137.0, 0.95), ("maple", 319.0, -143.5, 0.88)]
        for kind, tx, ty, sc in trees:
            if kind not in builders:
                builders[kind] = MeshBuilder("第六食堂 · " + kind)
            kb_nature.add_tree(builders[kind], mats, kind, tx, ty, deck + 0.02, sc, rng)
        for kind, tmb in builders.items():
            if tmb.verts:
                tmb.build(col, name="第六食堂 · 绿化 " + kind)
    except Exception as e:
        print("[site] canteen trees skipped:", e)

    return mb.build(col, name="第六食堂 · 台地/坡道/停车/花池")
