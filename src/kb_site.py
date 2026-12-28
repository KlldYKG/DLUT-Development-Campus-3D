"""KB-Campus site layer v2: terrain mesh, lakes, roads (with medians / brick
sidewalks / curbs / crossings), street furniture, mowing stripes, helper clips."""
import math
import random
from kb_steps import _stair_path
import numpy as np
from kb_common import (MeshBuilder, ribbon, fill_ring, catmull_rom, resample_line,
                       poly_centroid, offset_ring_normal, point_in_poly, bbox,
                       stadium_ring, ellipse_ring, poly_area, cyl, disc, annulus, add_sign_text, box_between,
                       rounded_rect_ring)

# R3 横断面控制（m）：
#   secondary 学府大街：2×(2×3.55 车道) + 2.6 中分带 + 0.5 缓冲 + 2.1 红色自行车道 + 3.4 人行道
#   tertiary  图强路：9.0 车行道 + 2×2.2 红砖人行道
#   residential 内部环路（含食堂环路）：6.5 车行道（模型宽度，消防用途未核实） + 2×1.9 红砖人行道
#   service / living_street：4.2 模型默认宽度；unclassified：5.2 + 0.8
ROAD_SPEC = {
    "secondary": (17.6, 3.4),
    "tertiary": (9.0, 2.2),
    "residential": (6.5, 1.9),
    "service": (4.2, 0.0),
    "living_street": (4.2, 0.0),
    "unclassified": (5.2, 0.8),
}
BLVD_MEDIAN = 2.6
BLVD_CW = 7.1
BLVD_BIKE = 2.1
BLVD_SW = 3.4
BLVD_HALF = BLVD_MEDIAN / 2 + BLVD_CW + 0.5 + BLVD_BIKE + 0.15 + BLVD_SW   # 14.5 m
from kb_routes import LINKS, WALKS, split_route
# R4：生活区院落内环路 1381473260（花园—院坝连接段）与影像不符，跳过 OSM 绘制；
# R5：1381473259 只保留东北斜向段 (482,15)→(489,25)→(516,79)（R4 整条跳过导致斜路缺 55 m、
# 与第七公寓东环 1381503845 及北环路 1381473262 断开），院坝内环仍由 kb_living 重建。
LIVING_SKIP_ROADS = {1381473260}
LINE_OVERRIDE = {1381473259: [(482.0, 15.0), (489.0, 25.0), (516.0, 79.0)]}
# 校方双湖航拍可辨认的两处支路斑马线，坐标取相交的 OSM 节点。
LAKE_CROSSINGS = {
    1076344084: (-71.66, -26.48),
    1076346767: (-194.41, -263.24),
}
# 这些步道在 kb_plazas.build_lakescape 中统一生成。
LAKE_PATHS_REBUILT = {1076344123, 1076344124, 1076344125}
LIVING_GATE_ROAD = 1381473261
# 航拍按图强路南、北路口裁分；桥下正面照片确认此带为贴车道边的砖铺。
CAMPUS_STREET_SECTION = (-565.0, 389.0)
TEACHING_WALK_PAVING = {
    1381476336: (4.2, "granite_light"),
    1381476338: (2.8, "granite"),
    1381476339: (3.1, "sidewalk"),
}
# R5：学府大街在 OSM 为两条平行线（188806483 / 188806490，横向相距 11–15 m，同一条街的两次描线）。
# 以前两条各画一遍 29.3 m 断面 → 双中分带/四自行车道/双套人行道互相叠压；现在合并为一条中线只画一次。
BLVD_IDS = (188806483, 188806490)
BLVD_MAIN_ID = 188806483
BLVD_CLIP_Y = (-820.0, 1560.0)
BLVD_STATE = {"pts": [], "s": [], "mouths": []}      # build_roads 写入，build_furniture 读取
# R5：住宅支路（residential）不做圆形路口黑饼（R4 已关），改用与车行道同色的转角铺装板 + 路缘带开口；
# 仍保留中心虚线关闭（RESIDENTIAL_MARKINGS=False）。
RESIDENTIAL_MARKINGS = False


# ---------------------------------------------------------------------------
def build_terrain(terrain, col, mats):
    mb = MeshBuilder("地形 · 校区")
    xs, ys = terrain.gx, terrain.gy
    nx, ny = len(xs), len(ys)
    H = terrain.near_h
    verts = [(float(xs[j]), float(ys[i]), float(H[i, j])) for i in range(ny) for j in range(nx)]
    faces = []
    for i in range(ny - 1):
        for j in range(nx - 1):
            a = i * nx + j
            faces.append((a, a + 1, a + nx + 1, a + nx))
    mb.add(verts, faces, mats["terrain_near"], smooth=True)
    # skirt around near-grid boundary so the seam to the 60 m far mesh is hidden
    def vid(i, j):
        return i * nx + j
    boundary = [vid(0, j) for j in range(nx)] + [vid(i, nx - 1) for i in range(1, ny)] + \
               [vid(ny - 1, j) for j in range(nx - 2, -1, -1)] + [vid(i, 0) for i in range(ny - 2, 0, -1)]
    base = len(mb.verts)
    for idx in boundary:
        x, y, z = verts[idx]
        mb.verts.append((x, y, z - 45.0))
    m_far = mb.mat_index(mats["terrain_far"])
    nb = len(boundary)
    for k in range(nb):
        a = boundary[k]
        b = boundary[(k + 1) % nb]
        al = base + k
        bl = base + (k + 1) % nb
        mb.faces.append((a, b, bl, al))
        mb.face_mat.append(m_far)
        mb.smooth.append(True)
    near = mb.build(col, name="地形 · 校区近景")

    fb = MeshBuilder("地形 · 外围山体")
    fxs, fys = terrain.fgx, terrain.fgy
    fnx, fny = len(fxs), len(fys)
    FH = terrain.far_h
    mx0, mx1, my0, my1 = terrain.nx0 - 15.0, terrain.nx1 + 15.0, terrain.ny0 - 15.0, terrain.ny1 + 15.0
    fverts = []
    for i in range(fny):
        for j in range(fnx):
            x, y = float(fxs[j]), float(fys[i])
            z = float(FH[i, j])
            if mx0 <= x <= mx1 and my0 <= y <= my1:
                z -= 14.0            # tuck the coarse far mesh beneath the 8 m near mesh
            fverts.append((x, y, z))
    ffaces = []
    for i in range(fny - 1):
        for j in range(fnx - 1):
            corners = [(fxs[j], fys[i]), (fxs[j + 1], fys[i]), (fxs[j + 1], fys[i + 1]), (fxs[j], fys[i + 1])]
            if all(mx0 <= px <= mx1 and my0 <= py <= my1 for px, py in corners):
                continue
            a = i * fnx + j
            ffaces.append((a, a + 1, a + fnx + 1, a + fnx))
    fb.add(fverts, ffaces, mats["terrain_far"], smooth=True)
    far = fb.build(col, name="地形 · 大黑山与外围")
    return near, far


# ---------------------------------------------------------------------------
def build_water(geo, terrain, col, mats):
    mb = MeshBuilder("水体")
    for w in geo["waters"]:
        ring = w["ring"]
        c = poly_centroid(ring)
        if abs(c[0]) > 900 or abs(c[1]) > 900:
            continue
        wl = terrain.water_level(w["name"]) or 80.0
        verts = [(c[0], c[1], wl)] + [(p[0], p[1], wl) for p in ring]
        faces = [(0, 1 + i, 1 + (i + 1) % len(ring)) for i in range(len(ring))]
        mb.add(verts, faces, mats["water"])
    return mb.build(col, name="水体 · 涌泉湖与思源湖")


# ---------------------------------------------------------------------------
def _offset_polyline(pts, d):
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


def _dashes(mb, pts, z_fn, z_off, w, dash, gap, mat):
    samp = resample_line(pts, dash + gap)
    for i in range(len(samp) - 1):
        a, b = samp[i], samp[i + 1]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        if L < 1e-3:
            continue
        ux, uy = dx / L, dy / L
        e = min(dash, L * 0.62)
        p1 = (a[0] + ux * e, a[1] + uy * e)
        nx, ny = -uy * w * 0.5, ux * w * 0.5
        vs = [(a[0] + nx, a[1] + ny, z_fn(a[0] + nx, a[1] + ny) + z_off),
              (a[0] - nx, a[1] - ny, z_fn(a[0] - nx, a[1] - ny) + z_off),
              (p1[0] - nx, p1[1] - ny, z_fn(p1[0] - nx, p1[1] - ny) + z_off),
              (p1[0] + nx, p1[1] + ny, z_fn(p1[0] + nx, p1[1] + ny) + z_off)]
        mb.add(vs, [(0, 1, 2, 3)], mat)


def _solid_line(mb, pts, z_fn, z_off, w, mat):
    v, f = ribbon(pts, w, z_fn=z_fn, z_off=z_off)
    mb.add(v, f, mat)


def _pos_on_polyline(pts, frac):
    """position, unit tangent at arc-length fraction"""
    segs = []
    tot = 0.0
    for a, b in zip(pts[:-1], pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        segs.append((a, b, L))
        tot += L
    target = frac * tot
    acc = 0.0
    for a, b, L in segs:
        if acc + L >= target:
            t = (target - acc) / L
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
        acc += L
    a, b = segs[-1][0], segs[-1][1]
    L = segs[-1][2]
    return b, ((b[0] - a[0]) / L, (b[1] - a[1]) / L)


def _zebra(mb, pts, frac, road_w, z_fn, mat, bar_len=4.6, z_abs=None):
    """zebra crossing across a road at arc fraction"""
    (px, py), (tx, ty) = _pos_on_polyline(pts, frac)
    nx, ny = -ty, tx
    zoff = 0.10 if z_abs is None else z_abs
    n = 10
    span = road_w - 1.6
    for k in range(n):
        d = -span / 2 + (k + 0.5) * span / n
        bw = span / n * 0.52
        cx, cy = px + nx * d, py + ny * d
        hx, hy = tx * bar_len / 2, ty * bar_len / 2
        ex, ey = nx * bw / 2, ny * bw / 2
        q = [(cx - hx - ex, cy - hy - ey), (cx + hx - ex, cy + hy - ey),
             (cx + hx + ex, cy + hy + ey), (cx - hx + ex, cy - hy + ey)]
        vs = [(x, y, z_fn(x, y) + zoff) for x, y in q]
        mb.add(vs, [(0, 1, 2, 3)], mat)


def _zebra_pt(mb, pts, idx, road_w, z_fn, mat, bar_len=4.2, z_abs=0.25, tact_mat=None):
    """zebra crossing at a polyline vertex index + tactile strips at kerbs"""
    i = max(1, min(len(pts) - 2, idx))
    p = pts[i]
    a, b = pts[i - 1], pts[i + 1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1.0
    tx, ty = dx / L, dy / L
    nx, ny = -ty, tx
    n = 10
    span = max(2.0, road_w - 1.2)
    for k in range(n):
        d = -span / 2 + (k + 0.5) * span / n
        bw = span / n * 0.52
        cx, cy = p[0] + nx * d, p[1] + ny * d
        hx, hy = tx * bar_len / 2, ty * bar_len / 2
        ex, ey = nx * bw / 2, ny * bw / 2
        q = [(cx - hx - ex, cy - hy - ey), (cx + hx - ex, cy + hy - ey),
             (cx + hx + ex, cy + hy + ey), (cx - hx + ex, cy - hy + ey)]
        vs = [(x, y, z_fn(x, y) + z_abs) for x, y in q]
        mb.add(vs, [(0, 1, 2, 3)], mat)
    if tact_mat is not None:
        for sgn in (-1, 1):
            cx, cy = p[0] + nx * sgn * (span / 2 + 0.75), p[1] + ny * sgn * (span / 2 + 0.75)
            z0 = z_fn(cx, cy) + z_abs - 0.02
            mb.box(cx, cy, z0, 1.25, 0.62, 0.035, tact_mat, rot_z=math.atan2(ty, tx))


def _densify(pts, step=3.2):
    """Insert intermediate vertices so ribbons follow the 8 m terrain grid closely."""
    if len(pts) < 2:
        return pts
    out = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(L / step)))
        for k in range(1, n + 1):
            t = k / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def _seg_inter(a, b, c, d):
    """Intersection of 2D segments ab & cd; returns (x,y) or None."""
    rx, ry = b[0] - a[0], b[1] - a[1]
    sx, sy = d[0] - c[0], d[1] - c[1]
    den = rx * sy - ry * sx
    if abs(den) < 1e-9:
        return None
    qx, qy = c[0] - a[0], c[1] - a[1]
    t = (qx * sy - qy * sx) / den
    u = (qx * ry - qy * rx) / den
    if -0.02 <= t <= 1.02 and -0.02 <= u <= 1.02:
        return (a[0] + rx * t, a[1] + ry * t)
    return None


def _speed_hump(mb, mats, zm, p, tx, ty, width=6.4, zbase=0.20):
    """Yellow/black speed table across a road at p with tangent (tx,ty)."""
    L = math.hypot(tx, ty) or 1.0
    tx, ty = tx / L, ty / L
    nx, ny = -ty, tx
    ang = math.atan2(ty, tx)
    z0 = zm(p[0], p[1]) + zbase + 0.015
    mb.box(p[0], p[1], z0, 2.3, width, 0.12, mats["hump_yellow"], rot_z=ang)
    for k in (-0.78, -0.26, 0.26, 0.78):
        mb.box(p[0] + tx * k, p[1] + ty * k, z0 + 0.115, 0.26, width - 0.1, 0.018, mats["asphalt"], rot_z=ang)
    # white edge chevrons on both shoulders
    for sgn in (-1, 1):
        mb.box(p[0] + nx * sgn * (width / 2 - 0.08), p[1] + ny * sgn * (width / 2 - 0.08), z0 + 0.005, 2.55, 0.16, 0.02,
               mats["marking"], rot_z=ang)


def _limit_sign(col, mats, zm, x, y, text="20", face=0.0, pole_h=2.55):
    """Round 20 km/h limit sign; face = rotation about Z for the sign normal (default faces -Y)."""
    z0 = zm(x, y)
    cyl_dummy = None
    mbp = MeshBuilder("sign")
    cyl(mbp, x, y, z0 - 0.1, z0 + pole_h, 0.055, 0.048, mats["metal_railing"], n=8)
    # sign plate: red disc rim (square board approximation with white inner circle using octagon)
    import math as _m
    R1, R0, th = 0.34, 0.255, 0.032
    yb = -0.06
    def disc_face(rad, yy, mat):
        pts = [(x + _m.cos(2 * _m.pi * k / 16 + face) * rad,
                y + yy + _m.sin(2 * _m.pi * k / 16 + face) * rad * -1.0) for k in range(16)]
        vv = [(p[0], p[1], z0 + pole_h - 0.12) for p in pts] + [(p[0], p[1], z0 + pole_h - 0.12) for p in pts]
        return vv
    # flat plates facing -Y: build in XZ plane at y-0.07, rotated by face around Z
    def plate(rad, mat, dy):
        vs = []
        for k in range(16):
            a = 2 * _m.pi * k / 16
            lx, lz = _m.cos(a) * rad, _m.sin(a) * rad
            px = x + lx * _m.cos(face) - dy * _m.sin(face) * 0
            py = y + dy + lx * _m.sin(face) * -1.0 * 0
            # rotate in XY around pole by face then offset in -Y
            wx = x + _m.cos(a) * rad * _m.cos(face) - _m.sin(face) * 0
            # simpler: local coords (u along face tangent, v = -Y normal)
            pass
        # local frame: tangent tx = (cos(face), -sin(face)), normal face dir = (sin(face), cos(face)) facing -Y when face=0
        tx, ty = _m.cos(face), -_m.sin(face)
        nx, ny = _m.sin(face), _m.cos(face)
        for k in range(16):
            a = 2 * _m.pi * k / 16
            u, w = _m.cos(a) * rad, _m.sin(a) * rad
            vs.append((x + tx * u + nx * dy, y + ty * u + ny * dy, z0 + pole_h - 0.14 + w))
        return vs, [(0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15)], mat
    for rad, mat, dy in ((R1, mats["sign_red"], -0.055), (R0, mats["white"], -0.075)):
        vs, fs, m_ = plate(rad, mat, dy)
        mbp.add(vs, fs, m_)
    ob = mbp.build(col, name="限速标志 20")
    # number text (black) facing outward
    tx, ty = _m.cos(face), -_m.sin(face)
    nx, ny = _m.sin(face), _m.cos(face)
    cx0, cy0 = x + nx * (-0.095), y + ny * (-0.095)
    add_sign_text(col, "限速20 数字", text, (cx0, cy0, z0 + pole_h - 0.44), (_m.pi / 2, 0, face), 0.34,
                  mats["metal_dark"], extrude=0.012)


# ---------------------------------------------------------------------------
# R5 road-network helpers
# ---------------------------------------------------------------------------

def _cumlen(pts):
    s = [0.0]
    for a, b in zip(pts[:-1], pts[1:]):
        s.append(s[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    return s


def _nearest_on(pts, sarr, x, y):
    """Nearest point on polyline to (x, y) -> (dist, s, qx, qy, (tx, ty))."""
    n = len(pts)
    if n == 1:
        return (math.hypot(x - pts[0][0], y - pts[0][1]), 0.0, pts[0][0], pts[0][1], (1.0, 0.0))
    best = None
    for i in range(n - 1):
        ax, ay = pts[i]
        bx, by = pts[i + 1]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-12:
            continue
        t = ((x - ax) * dx + (y - ay) * dy) / l2
        if t < 0.0:
            t = 0.0
        elif t > 1.0:
            t = 1.0
        qx, qy = ax + dx * t, ay + dy * t
        d = math.hypot(x - qx, y - qy)
        if best is None or d < best[0]:
            L = math.sqrt(l2)
            best = (d, sarr[i] + L * t, qx, qy, (dx / L, dy / L))
    return best


def _pos_at_s(pts, sarr, s):
    s = max(0.0, min(sarr[-1], s))
    for i in range(len(pts) - 1):
        if sarr[i] <= s <= sarr[i + 1]:
            L = sarr[i + 1] - sarr[i] or 1.0
            t = (s - sarr[i]) / L
            return ((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * t,
                     pts[i][1] + (pts[i + 1][1] - pts[i][1]) * t),
                    ((pts[i + 1][0] - pts[i][0]) / L, (pts[i + 1][1] - pts[i][1]) / L))
    return pts[-1], (1.0, 0.0)


def _slice_poly(pts, sarr, a, b):
    """Sub-polyline between arclengths a..b with interpolated ends."""
    if b <= a + 1e-6:
        return []
    p0, _ = _pos_at_s(pts, sarr, a)
    p1, _ = _pos_at_s(pts, sarr, b)
    out = [p0]
    for i, p in enumerate(pts):
        if a + 1e-6 < sarr[i] < b - 1e-6:
            out.append(p)
    out.append(p1)
    return out


def _cut_bands(pts, mouths, extra=0.0, tol=4.0):
    """Cut dense polyline by junction mouths [(mx,my,half)] → kept sub-polylines."""
    if not mouths:
        return [pts]
    sarr = _cumlen(pts)
    L = sarr[-1]
    ivs = []
    for mx, my, half in mouths:
        d, s, qx, qy, t = _nearest_on(pts, sarr, mx, my)
        if d <= tol + half * 0.5:
            # respect the ends of the road: clamp interval into [0, L]
            a = max(0.0, s - half - extra)
            b = min(L, s + half + extra)
            if b > a + 0.01:
                ivs.append((a, b))
    if not ivs:
        return [pts]
    ivs.sort()
    merged = [list(ivs[0])]
    for a, b in ivs[1:]:
        if a <= merged[-1][1] + 0.4:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    out = []
    cur = 0.0
    for a, b in merged:
        if a - cur > 0.5:
            out.append(_slice_poly(pts, sarr, cur, a))
        cur = max(cur, b)
    if L - cur > 0.5:
        out.append(_slice_poly(pts, sarr, cur, L))
    return [p for p in out if len(p) >= 2]


def _merge_parallel_ways(line_a, line_b, step=8.0, maxd=30.0):
    """Merge two OSM ways mapping the same 学府大街 (parallel, 11–15 m apart) into one centreline."""
    pts = _densify(line_a, step)
    sb = _cumlen(line_b)
    out = []
    for p in pts:
        d, s, qx, qy, t = _nearest_on(line_b, sb, p[0], p[1])
        q = ((p[0] + qx) * 0.5, (p[1] + qy) * 0.5) if d <= maxd else p
        if not out or math.hypot(q[0] - out[-1][0], q[1] - out[-1][1]) > 0.8:
            out.append(q)
    return out


def _clip_y(pts, y0, y1):
    """Clip polyline to y0 <= y <= y1; returns list of runs."""
    runs = []
    cur = []
    for a, b in zip(pts[:-1], pts[1:]):
        ia = y0 <= a[1] <= y1
        ib = y0 <= b[1] <= y1

        def cut(p, q, yc):
            t = (yc - p[1]) / (q[1] - p[1]) if abs(q[1] - p[1]) > 1e-9 else 0.0
            return (p[0] + (q[0] - p[0]) * t, yc)

        if ia and ib:
            if not cur:
                cur.append(a)
            cur.append(b)
        elif ia and not ib:
            if not cur:
                cur.append(a)
            cur.append(cut(a, b, y1 if b[1] > y1 else y0))
            runs.append(cur)
            cur = []
        elif (not ia) and ib:
            cur = [cut(a, b, y1 if a[1] > y1 else y0), b]
    if cur and len(cur) >= 2:
        runs.append(cur)
    return runs


def _trim_outside_blvd(pts0, dcut, step=2.0):
    """Keep only parts of a road outside the blvd corridor (dist > dcut), with interpolated ends."""
    bpts, bs = BLVD_STATE["pts"], BLVD_STATE["s"]
    if not bpts:
        return [pts0]
    dense = _densify(pts0, step)
    dd = [_nearest_on(bpts, bs, x, y)[0] for x, y in dense]
    out = []
    cur = []
    for i, p in enumerate(dense):
        if dd[i] > dcut:
            if not cur and i > 0:
                d0, d1 = dd[i - 1], dd[i]
                t = (dcut - d0) / (d1 - d0) if abs(d1 - d0) > 1e-9 else 0.5
                cur.append((dense[i - 1][0] + (p[0] - dense[i - 1][0]) * t,
                            dense[i - 1][1] + (p[1] - dense[i - 1][1]) * t))
            cur.append(p)
        elif cur:
            d0, d1 = dd[i - 1], dd[i]
            t = (dcut - d0) / (d1 - d0) if abs(d1 - d0) > 1e-9 else 0.5
            cur.append((dense[i - 1][0] + (p[0] - dense[i - 1][0]) * t,
                        dense[i - 1][1] + (p[1] - dense[i - 1][1]) * t))
            if len(cur) >= 2:
                out.append(cur)
            cur = []
    if cur and len(cur) >= 2:
        out.append(cur)
    return out if out else [pts0]


def _strip_fill(mb, pts, lat0, lat1, n_lat, z_fn, dz, mat):
    """Terrain-following strip along a dense polyline: lateral offsets lat0..lat1 (m, + = left normal)
    with n_lat lateral subdivisions and per-vertex z = zm(x,y)+dz (no cross-width linear interpolation)."""
    M = len(pts)
    if M < 2:
        return
    ncol = n_lat + 1
    verts = []
    for i, p in enumerate(pts):
        if i == 0:
            tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
        elif i == M - 1:
            tx, ty = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
        else:
            tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        for k in range(ncol):
            lat = lat0 + (lat1 - lat0) * k / n_lat
            x, y = p[0] + nx * lat, p[1] + ny * lat
            verts.append((x, y, z_fn(x, y) + dz))
    faces = []
    for i in range(M - 1):
        for k in range(n_lat):
            a0 = i * ncol + k
            b0 = a0 + 1
            c0 = a0 + ncol
            d0 = c0 + 1
            faces.append((a0, c0, d0, b0))
    mb.add(verts, faces, mat)


def _poly_fill_ground(mb, ring, zm, dz, mat, rings=3):
    """Small terrain-following polygon fill: concentric rings from the centroid + fan
    (each vertex gets z = zm(x,y)+dz; avoids long linear interpolation across grade changes)."""
    n = len(ring)
    if n < 3:
        return
    cx = sum(p[0] for p in ring) / n
    cy = sum(p[1] for p in ring) / n
    verts = [(cx, cy, zm(cx, cy) + dz)]
    idx = []
    for r_i in range(rings):
        k = (r_i + 1.0) / rings
        row = []
        for p in ring:
            x, y = cx + (p[0] - cx) * k, cy + (p[1] - cy) * k
            row.append(len(verts))
            verts.append((x, y, zm(x, y) + dz))
        idx.append(row)
    faces = []
    for i in range(n):
        faces.append((0, idx[0][i], idx[0][(i + 1) % n]))
    for r_i in range(rings - 1):
        for i in range(n):
            a, b = idx[r_i][i], idx[r_i][(i + 1) % n]
            c, d = idx[r_i + 1][i], idx[r_i + 1][(i + 1) % n]
            faces.append((a, d, c))
            faces.append((a, b, d))
    mb.add(verts, faces, mat)


def _fillet_spandrel(C, wA, wB, R, n_arc=7):
    """Corner fillet spandrel between two kerb-edge rays from corner C (directions wA, wB pointing
    into the junction). Returns (ring, arc_pts) or None. Curb return radius R (tangent to both edges)."""
    dot = max(-0.98, min(0.98, wA[0] * wB[0] + wA[1] * wB[1]))
    theta = math.acos(dot)
    if theta < 0.35 or theta > math.pi - 0.35:
        return None
    t = R / math.tan(theta * 0.5)
    bx, by = wA[0] + wB[0], wA[1] + wB[1]
    bl = math.hypot(bx, by)
    if bl < 1e-6:
        return None
    bx, by = bx / bl, by / bl
    d = R / math.sin(theta * 0.5)
    ox, oy = C[0] + bx * d, C[1] + by * d
    TA = (C[0] + wA[0] * t, C[1] + wA[1] * t)
    TB = (C[0] + wB[0] * t, C[1] + wB[1] * t)
    a0 = math.atan2(TB[1] - oy, TB[0] - ox)
    a1 = math.atan2(TA[1] - oy, TA[0] - ox)
    da = math.atan2(math.sin(a1 - a0), math.cos(a1 - a0))
    arc = []
    for k in range(1, n_arc):
        a = a0 + da * k / n_arc
        arc.append((ox + R * math.cos(a), oy + R * math.sin(a)))
    ring = [TA, C, TB] + arc
    kerb = [TA] + arc[::-1] + [TB]
    return ring, kerb


def _draw_junction(mb, mats, zm, zoff, px, py, uA, uB, eA, eB, R):
    """R6 交叉口一次成形：包络交叠多边形铺柏油（贴地）+ 四角圆弧缘石半径（红砖铺装 + 花岗岩弧形缘石）。
    取代 R5 的“沿两路方向各叠一块矩形板”。"""
    nA = (-uA[1], uA[0])
    nB = (-uB[1], uB[0])
    den = uA[0] * nB[0] + uA[1] * nB[1]
    if abs(den) < 0.18:
        return
    dot_n = nA[0] * nB[0] + nA[1] * nB[1]
    corners = {}
    for sa in (-1, 1):
        for sb in (-1, 1):
            t = (sb * eB - sa * eA * dot_n) / den
            C = (px + sa * eA * nA[0] + t * uA[0], py + sa * eA * nA[1] + t * uA[1])
            corners[(sa, sb)] = (C, t)
    poly = sorted((c[0] for c in corners.values()), key=lambda c: math.atan2(c[1] - py, c[0] - px))
    _poly_fill_ground(mb, poly, zm, zoff + 0.014, mats["asphalt"], rings=5)
    for (sa, sb), (C, tC) in corners.items():
        # 沿 A 边的“进入路口”方向与沿 B 边的方向
        sB = 1.0 if den > 0 else -1.0
        sA = 1.0 if (uB[0] * nA[0] + uB[1] * nA[1]) > 0 else -1.0
        wA = (-sB * sb * uA[0], -sB * sb * uA[1])
        wB = (-sA * sa * uB[0], -sA * sa * uB[1])
        # 两条边到对角的可用长度（限制圆角半径，避免超过半个路口）
        cA = corners[(sa, -sb)][0]
        cB = corners[(-sa, sb)][0]
        LA = math.hypot(cA[0] - C[0], cA[1] - C[1])
        LB = math.hypot(cB[0] - C[0], cB[1] - C[1])
        Rc = min(R, 0.34 * LA, 0.34 * LB)
        if Rc < 0.8:
            continue
        res = _fillet_spandrel(C, wA, wB, Rc)
        if res is None:
            continue
        ring, kerb = res
        _poly_fill_ground(mb, ring, zm, zoff + 0.060, mats["paving_brick"], rings=2)
        if len(kerb) >= 2:
            v, f = ribbon(kerb, 0.22, z_fn=zm, z_off=zoff + 0.095)
            mb.add(v, f, mats["granite_light"])


def _pave_arrow(mb, zm, xt, yt, ux, uy, kind, dz, mat):
    """导向箭头（贴地薄面）：(xt,yt) 箭尾中心，(ux,uy) 行车方向；u 前进向，v 左向。"""
    nx, ny = -uy, ux
    if kind == "L":
        parts = (
            [(0.0, -0.16), (1.55, -0.16), (1.55, 0.16), (0.0, 0.16)],
            [(0.80, 0.16), (1.55, 0.16), (1.55, 0.72), (0.80, 0.72)],
            [(0.60, 0.68), (1.75, 0.68), (1.175, 1.95)],
        )
    else:
        parts = (
            [(0.0, -0.16), (2.30, -0.16), (2.30, 0.16), (0.0, 0.16)],
            [(2.25, -0.52), (3.60, 0.0), (2.25, 0.52)],
        )
    verts, faces = [], []
    for poly in parts:
        base = len(verts)
        for (u, v) in poly:
            x, y = xt + ux * u + nx * v, yt + uy * u + ny * v
            verts.append((x, y, zm(x, y) + dz))
        faces.append(tuple(range(base, base + len(poly))))
    mb.add(verts, faces, mat)


def _draw_stop_mark(mb, col, mats, zm, zoff, px, py, ux, uy, lane_off, half_lane, text, mat_mark):
    """停车/让行标线：0.38 m 白色停止线（只占来向半幅车道）+ 路面文字（停/让）。"""
    vx, vy = uy, -ux                       # 驾驶员右侧
    cx_, cy_ = px + vx * lane_off, py + vy * lane_off
    v, f = ribbon([(cx_ - vx * half_lane, cy_ - vy * half_lane), (cx_ + vx * half_lane, cy_ + vy * half_lane)],
                  0.38, z_fn=zm, z_off=zoff + 0.036)
    mb.add(v, f, mat_mark)
    tx_, ty_ = cx_ - ux * 4.6, cy_ - uy * 4.6
    # 文字“上”方向 = 行车方向（驾驶员正读）：局部 +Y 旋转后为 (-sin a, cos a) = (ux, uy)
    add_sign_text(col, "路面文字 · " + text, text, (tx_, ty_, zm(tx_, ty_) + zoff + 0.034),
                  (0, 0, math.atan2(-ux, uy)), 2.5, mats["white"], extrude=0.010)


def _side_stop_for_part(mb, col, mats, zm, zoff, part, w, jx, jy, half, text):
    """次路在 (jx,jy) 路口的来向若在本段存在，则在路口外缘上游画停止线 + 文字（双向分别判定）。"""
    if len(part) < 2:
        return
    # 路口附近的方向：取最靠近路口的线段方向
    k = min(range(len(part)), key=lambda i: (part[i][0] - jx) ** 2 + (part[i][1] - jy) ** 2)
    k2 = k + 1 if k + 1 < len(part) else k - 1
    dx, dy = part[k][0] - part[k2][0], part[k][1] - part[k2][1]
    L = math.hypot(dx, dy)
    if L < 1e-6:
        return
    dx, dy = dx / L, dy / L
    for sgn in (1.0, -1.0):
        ux, uy = dx * sgn, dy * sgn
        # 上游（-u 方向）是否有 ≥ half+3 m 的路段
        up = False
        for q in part:
            rx, ry = q[0] - jx, q[1] - jy
            along = rx * ux + ry * uy
            perp = abs(rx * (-uy) + ry * ux)
            if along < -(half + 3.0) and perp < w * 0.9 + 0.6:
                up = True
                break
        if not up:
            continue
        off = half + 2.0
        _draw_stop_mark(mb, col, mats, zm, zoff, jx - ux * off, jy - uy * off, ux, uy,
                        w / 4.0, w / 4.0 - 0.15, text, mats["marking"])


def _rot_rounded_rect(cx, cy, hx, hy, r, ang, n=4):
    ring = rounded_rect_ring(0.0, 0.0, hx, hy, min(r, hx, hy), n)
    ca, sa = math.cos(ang), math.sin(ang)
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in ring]


def _prep_road_line(r):
    """Return the drawable polyline for an OSM road (cuts stairs / overrides / skip list) or None."""
    hw = r.get("highway")
    if hw not in ROAD_SPEC:
        return None
    rid = r.get("id")
    if rid in LIVING_SKIP_ROADS:
        return None
    raw = LINE_OVERRIDE.get(rid, r.get("line"))
    if not raw or len(raw) < 2:
        return None
    raw,_ = split_route(rid,raw)
    from kb_reference13 import NE
    if rid not in NE and not any(-560 < q[0] < 600 and -600 < q[1] < 700 for q in raw):
        return None
    return raw


def build_roads(geo, terrain, col, mats):
    mb = MeshBuilder("道路")
    obst = []
    zm = terrain.h
    roads_meta = []
    zoff = 0.20
    roads = geo["roads"]
    by_id = {r.get("id"): r for r in roads}

    # =====================================================================
    # 0. 预处理：学府大街双线合并 → 单条中线（只画一次 29.3 m 断面）
    # =====================================================================
    merged = None
    if BLVD_MAIN_ID in by_id and 188806490 in by_id:
        merged = _merge_parallel_ways(by_id[188806483]["line"], by_id[188806490]["line"])
    elif BLVD_MAIN_ID in by_id:
        merged = by_id[BLVD_MAIN_ID]["line"]
    blvd_line = None
    if merged:
        runs = _clip_y(merged, BLVD_CLIP_Y[0], BLVD_CLIP_Y[1])
        if runs:
            blvd_line = max(runs, key=len)
        bdense = _densify(blvd_line, 2.0)
        bs = _cumlen(bdense)
        BLVD_STATE["pts"] = bdense
        BLVD_STATE["s"] = bs
        BLVD_STATE["mouths"] = []
    else:
        BLVD_STATE["pts"] = []
        BLVD_STATE["s"] = []
        BLVD_STATE["mouths"] = []

    # 其它道路的可绘制线（去掉台阶改步道 / R4 跳过段 / 1381473259 仅留东北斜段）
    prep = {}
    for r in roads:
        rid = r.get("id")
        if rid in BLVD_IDS:
            continue
        ln = _prep_road_line(r)
        if ln:
            prep[rid] = ln

    # =====================================================================
    # 1. 学府大街沿线路口：识别与各路的接入口，裁掉路口内的断面带（中分带/自行车道/
    #    人行道/缘石/标线），路口铺一块整幅柏油板 + 两侧斑马线；侧路在学府大街外缘截断。
    # =====================================================================
    parts_map = {}
    living_gate_mouth = None
    if blvd_line:
        bpts, bs = BLVD_STATE["pts"], BLVD_STATE["s"]
        for rid, pts0 in prep.items():
            r = by_id[rid]
            w, sw = ROAD_SPEC[r["highway"]]
            dense = _densify(pts0, 2.0)
            ds = [_nearest_on(bpts, bs, x, y) for x, y in dense]
            near_idx = [i for i, v in enumerate(ds) if v[0] < BLVD_HALF + 2.5]
            if not near_idx:
                continue
            groups = []
            cur = [near_idx[0]]
            for i in near_idx[1:]:
                if i - cur[-1] <= 3:
                    cur.append(i)
                else:
                    groups.append(cur)
                    cur = [i]
            groups.append(cur)
            half = (w + 2 * sw) / 2 + 2.0
            for g in groups:
                j = min(g, key=lambda i: ds[i][0])
                d, s, qx, qy, t = ds[j]
                # 路口在哪一侧：n=(-ty,tx) 为学府大街中线左侧（+1=西侧，-1=东侧，0=横穿双侧）
                nx_l, ny_l = -t[1], t[0]
                has_pos = has_neg = False
                for i, v in enumerate(ds):
                    if v[0] > BLVD_HALF + 3.0 and math.hypot(dense[i][0] - qx, dense[i][1] - qy) < 70.0:
                        pr = (dense[i][0] - qx) * nx_l + (dense[i][1] - qy) * ny_l
                        if pr > 5.0:
                            has_pos = True
                        elif pr < -5.0:
                            has_neg = True
                side = 0 if (has_pos and has_neg) else (1 if has_pos else (-1 if has_neg else 0))
                mouth = (qx, qy, half, side)
                if rid == LIVING_GATE_ROAD:
                    mouth = (qx, qy, half, -1)
                    living_gate_mouth = mouth
                BLVD_STATE["mouths"].append(mouth)
            parts_map[rid] = _trim_outside_blvd(pts0, BLVD_HALF + 0.30)

    # ---- 学府大街路口：各侧路（被裁到 BLVD_HALF+0.30 的端点）的来向 → 停止线 + “停” ----
    blvd_side_stops = []      # (Ex, Ey, ux, uy, side_road_w)
    if blvd_line:
        for rid_, parts_ in parts_map.items():
            hw_ = by_id[rid_]["highway"]
            if hw_ not in ROAD_SPEC:
                continue
            w_ = ROAD_SPEC[hw_][0]
            for part_ in parts_:
                if len(part_) < 2:
                    continue
                for end_i in (0, -1):
                    E_ = part_[end_i]
                    A_ = part_[1] if end_i == 0 else part_[-2]
                    d_, s_, qx_, qy_, t_ = _nearest_on(bpts, bs, E_[0], E_[1])
                    if d_ > BLVD_HALF + 2.5:
                        continue
                    ux_, uy_ = E_[0] - A_[0], E_[1] - A_[1]
                    Lu_ = math.hypot(ux_, uy_)
                    if Lu_ < 1e-6:
                        continue
                    blvd_side_stops.append((E_[0], E_[1], ux_ / Lu_, uy_ / Lu_, w_, hw_))

    # =====================================================================
    # 2. 非学府大街路口：求所有 pair 交点 → 交叉口包络多边形 + 四角圆弧缘石半径（R6）
    #    + 各路的缘石/人行道/标线在该路口范围开口；次路接三级路设让行标线。
    # =====================================================================
    mouth_pts = {}        # rid -> [(mx, my, half)]
    junc_all = []         # (x, y, angA, angB, eA, eB, R)
    side_stops = {}       # rid -> [(jx, jy, "让")]
    ids = [rid for rid in prep.keys() if by_id[rid]["highway"] != "secondary"]
    MINOR = ("residential", "service", "living_street", "unclassified")

    def _junc_radius(ha, hb):
        # R6 路口缘石转弯半径（m）：按道路等级取小客车/消防车可通行的校园内部值，
        # 避免半径接近路幅一半把路口画成圆形；上限再由每条边的 0.34 倍夹紧。
        if ha == "tertiary" and hb == "tertiary":
            return 4.6
        if ha == "tertiary" or hb == "tertiary":
            return 3.8
        if ha in ("service", "living_street") or hb in ("service", "living_street"):
            return 2.4
        return 3.0

    for ia in range(len(ids)):
        for ib in range(ia + 1, len(ids)):
            ra, rb = by_id[ids[ia]], by_id[ids[ib]]
            hwa, hwb = ra["highway"], rb["highway"]
            a_pts, b_pts = prep[ids[ia]], prep[ids[ib]]
            wa, swa = ROAD_SPEC[hwa]
            wb, swb = ROAD_SPEC[hwb]
            hA = wa / 2.0 + swa + 0.25
            hB = wb / 2.0 + swb + 0.25
            for a0, a1 in zip(a_pts[:-1], a_pts[1:]):
                if max(a0[0], a1[0]) < -560 or min(a0[0], a1[0]) > 600 or max(a0[1], a1[1]) < -600 or min(a0[1], a1[1]) > 700:
                    continue
                for b0, b1 in zip(b_pts[:-1], b_pts[1:]):
                    p = _seg_inter(a0, a1, b0, b1)
                    if p is None or not (-560 < p[0] < 600 and -600 < p[1] < 700):
                        continue
                    da = (a1[0] - a0[0], a1[1] - a0[1])
                    db = (b1[0] - b0[0], b1[1] - b0[1])
                    la = math.hypot(*da) or 1.0
                    lb = math.hypot(*db) or 1.0
                    dot = abs((da[0] * db[0] + da[1] * db[1]) / (la * lb))
                    if dot > 0.82:
                        continue
                    angA = math.atan2(da[1], da[0])
                    angB = math.atan2(db[1], db[0])
                    junc_all.append((p[0], p[1], angA, angB, hA + 0.06, hB + 0.06, _junc_radius(hwa, hwb)))
                    mouth_pts.setdefault(ids[ia], []).append((p[0], p[1], hB + 0.20))
                    mouth_pts.setdefault(ids[ib], []).append((p[0], p[1], hA + 0.20))
                    if hwa in MINOR and hwb == "tertiary":
                        side_stops.setdefault(ids[ia], []).append((p[0], p[1], "让"))
                    elif hwb in MINOR and hwa == "tertiary":
                        side_stops.setdefault(ids[ib], []).append((p[0], p[1], "让"))

    # 同一路口重复交点去重（按 3 m 网格；取圆角/包络最大者）
    junc_map = {}
    for item in junc_all:
        key = (round(item[0] / 3.0), round(item[1] / 3.0))
        if key not in junc_map or item[6] > junc_map[key][6]:
            junc_map[key] = item
    junctions = list(junc_map.values())
    # 路口开口 / 让行点同样去重
    for rid, lst in list(mouth_pts.items()):
        seen = []
        for (x, y, half) in lst:
            if not any(abs(x - a) < 2.0 and abs(y - b) < 2.0 and abs(half - c) < 0.4 for a, b, c in seen):
                seen.append((x, y, half))
        mouth_pts[rid] = seen
    for rid, lst in list(side_stops.items()):
        seen = []
        for (x, y, txt) in lst:
            if not any(abs(x - a) < 2.5 and abs(y - b) < 2.5 for a, b, _ in seen):
                seen.append((x, y, txt))
        side_stops[rid] = seen

    # =====================================================================
    # 3. 逐路绘制
    # =====================================================================
    for r in roads:
        rid = r.get("id")
        hw = r.get("highway")
        if hw not in ROAD_SPEC:
            continue
        if rid == 188806490 and blvd_line is not None:
            continue                                   # 已并入 188806483 的中线
        if rid != BLVD_MAIN_ID and rid not in prep:
            continue
        w, sw = ROAD_SPEC[hw]
        name = r.get("name") or ""
        is_blvd = (rid == BLVD_MAIN_ID and blvd_line is not None)
        r2 = dict(r)
        r2["line"] = blvd_line if is_blvd else prep[rid]
        roads_meta.append((r2, w, sw))

        if is_blvd:
            # ---- 学府大街（单条合并中线）：双向四车道 + 2.6 m 绿化中分带 + 红色自行车道 ----
            # 车行道按横向 8 段贴地网格铺（不靠 29.3 m 整幅线性插值）；路口处分侧开口。
            pts = BLVD_STATE["pts"]
            sarr = BLVD_STATE["s"]
            mouths_b = BLVD_STATE["mouths"]          # (x, y, half, side)
            _strip_fill(mb, pts, -8.8, 8.8, 8, zm, zoff, mats["asphalt"])
            m_all = [m[:3] for m in mouths_b if m != living_gate_mouth]
            # 先沿用旧路口断面，已复核的憩苑正门处保持中央分隔带连续。
            for bp in _cut_bands(pts, m_all, extra=0.20):
                v, f = ribbon(bp, BLVD_MEDIAN, z_fn=zm, z_off=zoff + 0.11)
                mb.add(v, f, mats["lawn"])
                for sgn in (-1, 1):
                    v, f = ribbon(_offset_polyline(bp, sgn * (BLVD_MEDIAN / 2 - 0.11)), 0.24, z_fn=zm, z_off=zoff + 0.15)
                    mb.add(v, f, mats["granite_light"])
                if len(bp) > 8:
                    for i in range(3, len(bp) - 3, 6):
                        p = bp[i]
                        q = bp[i + 1]
                        ang = math.atan2(q[1] - p[1], q[0] - p[0])
                        mb.box(p[0], p[1], zoff + 0.13, 6.0, 1.05, 0.38, mats["hedge"], rot_z=ang)
            # 两侧（+1 西 / -1 东）：车道虚线、边线、自行车道、缘石、人行道 —— 只在“同侧或横穿”路口断开
            section_lo, section_hi = CAMPUS_STREET_SECTION
            for sgn in (-1, 1):
                side_mouths = [m for m in mouths_b if m[3] == 0 or m[3] == sgn]
                ms = [m[:3] for m in side_mouths]
                bands = _cut_bands(pts, ms, extra=0.20)
                lane_mouths = [m[:3] for m in side_mouths if m != living_gate_mouth]
                for bp in _cut_bands(pts, lane_mouths, extra=0.20):
                    offc = sgn * (BLVD_MEDIAN / 2 + BLVD_CW / 2)
                    _dashes(mb, _offset_polyline(bp, offc), zm, zoff + 0.032, 0.15, 6.0, 9.0, mats["marking"])
                for bp in bands:
                    _solid_line(mb, _offset_polyline(bp, sgn * (BLVD_MEDIAN / 2 + BLVD_CW - 0.22)),
                                zm, zoff + 0.032, 0.15, mats["marking"])
                    # 校区沿线为紧邻路缘的红砖铺装带，外侧是绿带。
                    for near in _clip_y(bp, section_lo, section_hi):
                        pavement = _offset_polyline(near, sgn * 10.16)
                        _strip_fill(mb, pavement, -1.30, 1.30, 3, zm, zoff + 0.066, mats["paving_brick"])
                        curb = _offset_polyline(near, sgn * 8.86)
                        v, f = ribbon(curb, 0.2, z_fn=zm, z_off=zoff + 0.11)
                        mb.add(v, f, mats["granite_light"])
                other_bands = []
                transition = 14.0
                for bp in bands:
                    other_bands.extend(_clip_y(bp, -math.inf, section_lo - transition))
                    other_bands.extend(_clip_y(bp, section_hi + transition, math.inf))
                    for edge, outside in ((section_lo, section_lo - transition),
                                          (section_hi, section_hi + transition)):
                        for run in _clip_y(bp, min(edge, outside), max(edge, outside)):
                            inner = _offset_polyline(run, sgn * 10.16)
                            outer_offset = BLVD_MEDIAN / 2 + BLVD_CW + 0.5 + BLVD_BIKE + 0.25 + BLVD_SW / 2
                            outer = _offset_polyline(run, sgn * outer_offset)
                            weights = [min(1.0, max(0.0, abs(p[1] - edge) / transition)) for p in run]
                            trail = [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
                                     for a, b, t in zip(inner, outer, weights)]
                            v, f = ribbon(trail, 2.6, z_fn=zm, z_off=zoff + 0.066,
                                          width_fn=lambda i: 2.6 + (BLVD_SW - 2.6) * weights[i])
                            mb.add(v, f, mats["paving_brick"])
                for bp in other_bands:
                    bi = _offset_polyline(bp, sgn * (BLVD_MEDIAN / 2 + BLVD_CW + 0.5 + BLVD_BIKE / 2))
                    _strip_fill(mb, bi, -BLVD_BIKE / 2, BLVD_BIKE / 2, 2, zm, zoff + 0.012, mats["bike_red"])
                    _solid_line(mb, _offset_polyline(bp, sgn * (BLVD_MEDIAN / 2 + BLVD_CW + 0.5 + BLVD_BIKE - 0.12)),
                                zm, zoff + 0.040, 0.10, mats["marking"])
                    kerb_off = sgn * (BLVD_MEDIAN / 2 + BLVD_CW + 0.5 + BLVD_BIKE + 0.12)
                    v, f = ribbon(_offset_polyline(bp, kerb_off), 0.25, z_fn=zm, z_off=zoff + 0.11)
                    mb.add(v, f, mats["granite_light"])
                    spts = _offset_polyline(bp, sgn * (BLVD_MEDIAN / 2 + BLVD_CW + 0.5 + BLVD_BIKE + 0.25 + BLVD_SW / 2))
                    _strip_fill(mb, spts, -BLVD_SW / 2, BLVD_SW / 2, 2, zm, zoff + 0.06, mats["sidewalk"])
            # 路口：整幅柏油板（按开口侧单侧/双侧铺，贴地网格）+ 两侧斑马线
            ap_out = BLVD_HALF + 0.30
            ap_in = 8.80
            for (mx, my, half, side) in mouths_b:
                d, s0, qx, qy, t = _nearest_on(pts, sarr, mx, my)
                if (mx, my, half, side) == living_gate_mouth:
                    # 航拍仅见东侧接入口。两块缓弯的砖铺角岛围出渐宽喇叭口。
                    tx, ty = t
                    curb_widths = [(8.35, 7.3), (9.0, 6.6), (10.0, 5.2),
                                   (11.3, 4.15), (13.0, 3.45), (15.6, 3.25)]

                    def gate_point(lateral, along):
                        return (qx + ty * lateral + tx * along, qy - tx * lateral + ty * along)

                    aprons = [[gate_point(lateral, sign * width)
                               for lateral, width in curb_widths] for sign in (-1, 1)]
                    _poly_fill_ground(mb, aprons[0] + aprons[1][::-1], zm,
                                      zoff + 0.030, mats["asphalt"], rings=6)
                    for sign, edge in zip((-1, 1), aprons):
                        # 远端收至支路人行道外缘，避免砖面在接缝处伸入草地。
                        corner = edge[1:] + [gate_point(15.6, sign * 5.35),
                                             gate_point(13.0, sign * 5.65),
                                             gate_point(11.46, sign * (half + 0.2)),
                                             gate_point(9.0, sign * (half + 0.2))]
                        _poly_fill_ground(mb, corner, zm, zoff + 0.070, mats["paving_brick"], rings=5)
                        v, f = ribbon(edge[1:], 0.2, z_fn=zm, z_off=zoff + 0.1)
                        mb.add(v, f, mats["granite_light"])
                    continue
                sl = _slice_poly(pts, sarr, s0 - half - 0.20, s0 + half + 0.20)
                if len(sl) >= 2:
                    if side == 1:        # 西侧开口：西侧铺到人行道外缘，东侧止于车行道边
                        lat0, lat1 = -ap_in, ap_out
                    elif side == -1:     # 东侧开口
                        lat0, lat1 = -ap_out, ap_in
                    else:                # 横穿路口
                        lat0, lat1 = -ap_out, ap_out
                    _strip_fill(mb, sl, lat0, lat1, 10, zm, zoff + 0.014, mats["asphalt"])
                for sgn in (-1, 1):
                    sz_ = s0 + sgn * (half - 2.55)
                    (zx, zy), (tx, ty) = _pos_at_s(pts, sarr, sz_)
                    Lz = math.hypot(tx, ty) or 1.0
                    tx, ty = tx / Lz, ty / Lz
                    _zebra(mb, [(zx - tx, zy - ty), (zx + tx, zy + ty)], 0.5, 17.6, zm,
                           mats["marking"], bar_len=4.2, z_abs=zoff + 0.022)
                # 横穿路口（四向）在两来向车道前加停止线 + 导向箭头（内车道左转、外车道直行）
                if side == 0:
                    for sgn, lat_c in ((1.0, -BLVD_MEDIAN / 2.0 - BLVD_CW * 0.25),
                                       (-1.0, BLVD_MEDIAN / 2.0 + BLVD_CW * 0.25)):
                        # sgn=+1：南侧来车（北行，东半幅）；sgn=-1：北侧来车（南行，西半幅）
                        s_stop_ = s0 - sgn * ((half - 2.55) + 2.2)
                        sgn_lat = 1.0 if sgn < 0 else -1.0
                        p_c, t_c = _pos_at_s(pts, sarr, s_stop_)
                        p_a = (p_c[0] + (-t_c[1]) * (sgn_lat * (BLVD_MEDIAN / 2.0 + 0.25)),
                               p_c[1] + t_c[0] * (sgn_lat * (BLVD_MEDIAN / 2.0 + 0.25)))
                        p_b = (p_c[0] + (-t_c[1]) * (sgn_lat * (BLVD_MEDIAN / 2.0 + BLVD_CW - 0.15)),
                               p_c[1] + t_c[0] * (sgn_lat * (BLVD_MEDIAN / 2.0 + BLVD_CW - 0.15)))
                        v_, f_ = ribbon([p_a, p_b], 0.40, z_fn=zm, z_off=zoff + 0.036)
                        mb.add(v_, f_, mats["marking"])
                        for back in (5.6, 13.2):
                            for lat_off, kind in ((BLVD_CW * 0.25, "L"), (BLVD_CW * 0.75, "S")):
                                s_tail = s_stop_ - sgn * back
                                p_t, t_t = _pos_at_s(pts, sarr, s_tail)
                                qx_ = p_t[0] + (-t_t[1]) * (sgn_lat * lat_off)
                                qy_ = p_t[1] + t_t[0] * (sgn_lat * lat_off)
                                _pave_arrow(mb, zm, qx_, qy_, sgn * t_t[0], sgn * t_t[1], kind,
                                            zoff + 0.034, mats["marking"])
                # 侧路（接入学府大街）停止线 + “停”
                for (Ex_, Ey_, ux_, uy_, w_, hw_) in blvd_side_stops:
                    # 该侧路端点是否属于本路口：取端点在学府大街中线上的投影与 mouth 点比对
                    dE_, sE_, qxE_, qyE_, tE_ = _nearest_on(bpts, bs, Ex_, Ey_)
                    gap_ = math.hypot(qxE_ - mx, qyE_ - my)
                    gmin_ = min(math.hypot(qxE_ - m0[0], qyE_ - m0[1]) for m0 in mouths_b)
                    if gap_ > 9.0 or gap_ > gmin_ + 0.3:
                        continue          # 只归到最近的一个路口（横穿路的两个来向可同归一个路口）
                    # 端点若已在大街路廊内（OSM 侧路画到中线附近，被路口板盖住），沿 -u 退到路廊外 2.6 m 再画停止线
                    back_ = 2.8
                    if dE_ < BLVD_HALF + 0.30:
                        t_ = 0.0
                        while t_ < 45.0:
                            t_ += 0.4
                            if _nearest_on(bpts, bs, Ex_ - ux_ * t_, Ey_ - uy_ * t_)[0] >= BLVD_HALF + 0.30:
                                break
                        back_ = t_ + 2.8
                    _draw_stop_mark(mb, col, mats, zm, zoff, Ex_ - ux_ * back_, Ey_ - uy_ * back_, ux_, uy_,
                                w_ / 4.0, w_ / 4.0 - 0.15, ("让" if hw_ == "tertiary" else "停"), mats["marking"])
            for a, b in zip(r2["line"][:-1], r2["line"][1:]):
                obst.append((a[0], a[1], b[0], b[1], 19.6))
            continue

        # ---- 图强路 / 内部道路（可在学府大街外缘被截成 1–2 段）---
        parts = parts_map.get(rid, [prep[rid]])
        mouths_r = mouth_pts.get(rid, [])
        if rid in LAKE_CROSSINGS:
            junction = LAKE_CROSSINGS[rid]
            for part in parts:
                if min(math.dist(part[0], junction), math.dist(part[-1], junction)) > 1.0:
                    continue
                approach = part if math.dist(part[0], junction) < 1.0 else part[::-1]
                center, tangent = _pos_at_s(approach, _cumlen(approach), 7.0)
                a = (center[0] - tangent[0], center[1] - tangent[1])
                b = (center[0] + tangent[0], center[1] + tangent[1])
                _zebra(mb, [a, b], 0.5, w, zm, mats["marking"],
                       bar_len=2.8, z_abs=zoff + 0.045)
                break
        if rid == 1381473264:
            mouths_r = mouths_r + [(302,-174,12.0),(371,-211,7.5)]
        if rid == 1381503844:
            mouths_r = mouths_r + [(302,-183,12.5)]
            # South approach continues on the terrace mesh in kb_plazas.
            parts=[prep[rid][:4]]
        for part in parts:
            pts = _densify(part, 2.0)
            v, f = ribbon(pts, w, z_fn=zm, z_off=zoff)
            mb.add(v, f, mats["asphalt"])
            for (jx_, jy_, txt_) in side_stops.get(rid, []):
                hl_ = None
                for (mx_, my_, hh_) in mouth_pts.get(rid, []):
                    if abs(mx_ - jx_) < 2.5 and abs(my_ - jy_) < 2.5:
                        hl_ = hh_
                        break
                if hl_ is not None:
                    _side_stop_for_part(mb, col, mats, zm, zoff, part, w, jx_, jy_, hl_, txt_)
            bands = _cut_bands(pts, mouths_r) if mouths_r else [pts]
            for bp in bands:
                if rid == 1076344091:
                    sidewalk_parts = _cut_bands(bp, [(40.8,-228.3,10.5)])
                else:
                    sidewalk_parts = [bp]
                for walk in sidewalk_parts if sw > 0 else []:
                    for sgn in (1, -1):
                        edges = [walk]
                        # Only the outside sidewalk continues across each fork.
                        forks = {1076344082: (-109.65,-295.85,20.5),
                                 1076344089: (-149.15,-293.62,21.5)}
                        if sgn == 1 and rid in forks:
                            edges = _cut_bands(walk,[forks[rid]])
                        elif sgn == 1 and rid == 1076344093:
                            edges = [[q for q in walk if -138 < q[0] < -120]]
                        mat_sw = "paving_brick" if hw in ("tertiary","residential","unclassified") else "sidewalk"
                        for edge in edges:
                            if len(edge)<2:
                                continue
                            for d,b,k,h in [(w/2+0.2+sw/2,sw,mat_sw,0.06),
                                            (w/2+0.1,0.22,"granite_light",0.095)]:
                                v,f = ribbon(_offset_polyline(edge,sgn*d),b,z_fn=zm,z_off=zoff+h)
                                mb.add(v,f,mats[k])
                if rid == 1076344093:
                    continue
                if rid in (1076344082,1076344089):
                    for sub in _cut_bands(bp,[forks[rid]]):
                        _dashes(mb,sub,zm,zoff+0.032,0.15,5.5,7.5,mats["marking"])
                        for side in (-1,1):
                            _solid_line(mb,_offset_polyline(sub,side*(w/2-0.28)),zm,zoff+0.032,0.13,mats["marking"])
                    continue
                if hw in ("secondary", "tertiary") and len(bp) > 1:
                    _dashes(mb, bp, zm, zoff + 0.032, 0.15, 5.5, 7.5, mats["marking"])
                    for sgn in (-1, 1):
                        _solid_line(mb, _offset_polyline(bp, sgn * (w / 2 - 0.28)), zm, zoff + 0.032, 0.13, mats["marking"])
                elif hw == "residential" and len(bp) > 1 and RESIDENTIAL_MARKINGS:
                    _dashes(mb, bp, zm, zoff + 0.030, 0.11, 3.2, 4.8, mats["marking"])
                    for sgn in (-1, 1):
                        _solid_line(mb, _offset_polyline(bp, sgn * (w / 2 - 0.22)), zm, zoff + 0.030, 0.09, mats["marking"])
                elif hw in ("service", "living_street") and len(bp) > 1:
                    for sgn in (-1, 1):
                        _solid_line(mb, _offset_polyline(bp, sgn * (w / 2 - 0.20)), zm, zoff + 0.030, 0.09, mats["marking"])
            for a, b in zip(pts[:-1], pts[1:]):
                obst.append((a[0], a[1], b[0], b[1], w / 2 + sw + 0.55))

    # ---- 非学府大街交叉口：包络交叠多边形柏油 + 四角圆弧缘石（红砖 + 花岗岩弧形缘石）----
    for (px, py, angA, angB, eA, eB, R) in junctions:
        if math.hypot(px-302,py+174)<2 or math.hypot(px-371,py+211)<2:
            continue
        _draw_junction(mb, mats, zm, zoff, px, py, (math.cos(angA), math.sin(angA)),
                       (math.cos(angB), math.sin(angB)), eA, eB, R)

    # ---- zebra crossings on gate road & campus loop near key places ----
    def zebra_near(road_id, x, y, road_w, bar_len=4.2):
        rr = by_id.get(road_id)
        if not rr:
            return
        line = prep.get(road_id, LINE_OVERRIDE.get(road_id, rr["line"]))
        pts = _densify(line, 2.0)
        best = min(range(len(pts)), key=lambda i: (pts[i][0] - x) ** 2 + (pts[i][1] - y) ** 2)
        _zebra_pt(mb, pts, best, road_w, zm, mats["marking"], bar_len, zoff + 0.108, mats["hump_yellow"])

    zebra_near(1076344081, -8.0, -582.0, 9.0, 4.4)
    zebra_near(1076344081, 26.0, -585.0, 9.0, 4.4)

    zebra_near(1381473264, 340.0, -205.0, 6.5, 4.0)
    zebra_near(1076344089, 0.0, -368.0, 9.0, 4.4)
    zebra_near(1076344082, -48.0, -520.0, 9.0, 4.4)
    zebra_near(1076344083, 139.01, -54.99, 6.5, 3.2)

    # ---- 综合楼南侧环岛（2026 年改造项目）------------------------------------
    rcx, rcy = -322.4, -265.2
    zr = zm(rcx, rcy)
    disc(mb, rcx, rcy, zr + zoff + 0.055, 7.05, mats["granite_light"], n=32)
    disc(mb, rcx, rcy, zr + zoff + 0.075, 6.72, mats["lawn"], n=32)
    annulus(mb, rcx, rcy, zr + zoff + 0.105, 4.9, 6.1, mats["shrub"], n=32)
    disc(mb, rcx, rcy, zr + zoff + 0.115, 3.1, mats["flower_purple"], n=24)
    disc(mb, rcx, rcy, zr + zoff + 0.125, 1.5, mats["flower_yellow"], n=20)
    for k in range(36):
        a = 2 * math.pi * k / 36
        mb.box(rcx + math.cos(a) * 9.4, rcy + math.sin(a) * 9.4, zr + zoff + 0.045, 1.15, 0.16, 0.02,
               mats["marking"], rot_z=a + math.pi / 2)
    for (tx_, ty_, ang, txt) in ((rcx - 15.5, rcy + 1.0, math.pi / 2, "让"), (rcx + 14.0, rcy - 1.0, -math.pi / 2, "让"),
                                 (-322.0, rcy + 15.2, 0.0, "慢")):
        add_sign_text(col, "环岛 · " + txt, txt, (tx_, ty_, zm(tx_, ty_) + zoff + 0.045), (0, 0, ang), 2.3,
                      mats["white"], extrude=0.012)

    # ---- reclassified steep pedestrian links (steps + handrails) ----------
    for rid, spec in LINKS.items():
        _, seg = split_route(rid,by_id[rid]["line"])
        width=spec["width"]
        _stair_path(mb, mats, zm, seg, 0.15, width)
        for a,b in zip(seg,seg[1:]):
            obst.append((*a,*b,width/2+0.3))

    # ---- speed humps & "慢" pavement text on key downhill / gate sections --
    def hump_on(road_id, x, y, width=6.2):
        rr = by_id.get(road_id)
        if not rr:
            return None
        pts = _densify(rr["line"], 2.0)
        best = min(range(len(pts)), key=lambda i: (pts[i][0] - x) ** 2 + (pts[i][1] - y) ** 2)
        p = pts[best]
        q = pts[min(len(pts) - 1, best + 3)]
        r0 = pts[max(0, best - 3)]
        _speed_hump(mb, mats, zm, p, q[0] - r0[0], q[1] - r0[1], width, zoff)
        return p, (q[0] - r0[0], q[1] - r0[1])

    hump_on(1076344081, -12.0, -581.0, 8.4)
    hump_on(1076344081, 36.0, -587.0, 8.4)
    # Leave the sloped approach clear of procedurally scattered trees.
    for a,b in zip(prep[1381503844][3:],prep[1381503844][4:]):
        obst.append((*a,*b,9.8))

    # ---- 20 km/h limit signs at campus entrances ---------------------------
    _limit_sign(col, mats, zm, 8.6, -576.0, "20", face=0.18)
    _limit_sign(col, mats, zm, -17.0, -592.0, "20", face=math.pi + 0.12)
    _limit_sign(col, mats, zm, 300.0, -162.0, "20", face=math.pi / 2 + 0.2)

    obst.extend([(316,-205,344,-212,6),(310,-187,313,-198,5)])
    # R7 living area: walkways located from garden edges and dorm footprints.
    for walk in WALKS:
        path,width=walk["line"],walk["width"]
        line=_densify(path,1.25)
        _strip_fill(mb,line,-width/2,width/2,5,zm,walk["offset"],mats[walk["surface"]])
        for a,b in zip(path,path[1:]):
            obst.append((*a,*b,width/2+0.5))

    # R7 internal walks. Dimensions estimated on z18, local metres.
    def surface(line, width, key, dz, shift=0):
        pts = _densify(line, 1.25)
        _strip_fill(mb, pts, shift-width/2, shift+width/2,
                    max(1, math.ceil(width/1.4)), zm, dz, mats[key])
        if width >= 1:
            mid = _offset_polyline(pts, shift)
            for a,b in zip(mid,mid[1:]):
                obst.append((*a,*b,width/2+0.25))

    # Close inside corner seams at measured pavement gaps.
    for x,y in [(176.53,121.19),(536,121),(380.05,121.47),(365.36,-229.92),
                (380.89,-478.23),(416.59,-464.35),(392.95,-404.52),(351.67,-487.75),(369.13,-483.65)]:
        ring=[(x+3.24*math.cos(i*math.pi/16),y+3.24*math.sin(i*math.pi/16)) for i in range(32)]
        _poly_fill_ground(mb,ring,zm,.209,mats["asphalt"])
    # Main mall, station zero at the internal ring road, positive north.
    def station(t):
        return (40.8+0.245*t, -228.3+0.9695*t)
    for start,end in [(-78,-71),(-52,-3.25),(3.25,175)]:
        line = [station(start),station(end)]
        surface(line,21,'plaza_cream',0.177)
        for side in (-1,1):
            for offset in (5.7,10.25):
                surface(line,0.32,'granite',0.191,side*offset)
        for t in range(-75,175,5):
            if start+1<t<end-1:
                surface([station(t),station(t+0.10)],21,'granite',0.187)
    # Image-visible square planting beds, leave lateral routes open.
    surface([station(-71),station(-52)],6.0,"plaza_cream",.177,7.5)
    for t in (-42,-21,11,32,51,77,101,120,145,160):
        surface([station(t-3.9),station(t+3.9)],6.6,'granite',0.21)
        surface([station(t-3.4),station(t+3.4)],5.6,'lawn_dark',0.232)

    # East turnout with circular paving and a pale centre.
    surface([(64,-157),(89,-163.4)],31,'plaza_cream',0.161)
    for radius,key,dz in [(15.5,'plaza_red',0.18),(10,'plaza_cream',0.194)]:
        ring = [(89+radius*math.cos(i*math.pi/48), -163.4+radius*math.sin(i*math.pi/48))
                for i in range(96)]
        _poly_fill_ground(mb,ring,zm,dz,mats[key],rings=14)
    obst.append((89,-163.4,89.01,-163.4,15.7))
    # South lake landing and twin connectors.
    surface([(-148,-259),(-106,-259)],15,'granite_light',0.176)
    internal = {
        1076344130:(4.6,'granite_light'),1076344131:(4.6,'granite_light'),
        1076344132:(3.6,'plaza_red'),1076344133:(1.8,'path_sand'),
        1381476342:(2.6,'sidewalk'),1381503837:(2.0,'path_sand'),
    }
    # Join the isolated southeast footway stub to the adjoining mapped path.
    # The short interpolation follows endpoint geometry in the current model.
    surface([(296.83,-362.95),(295.55,-360.45),(293.65,-357.35),
             (291.68,-354.91)],2.8,"path_sand",0.15)
    from kb_reference13 import court
    court(mb,zm,mats)
    for p in geo["paths"] + geo["steps"]:
        if p["id"]==1381503841:
            continue
        hw = p["highway"]
        if p["name"] == "学苑桥" or p["id"] in LAKE_PATHS_REBUILT:
            continue
        if p["id"] == 1076344126:
            # Restore the omitted link, extending to the rebuilt north lake arc.
            surface(p["line"]+[(-162.4,-104.81)],2.8,"granite",0.16)
            continue
        if p["id"] == 1381450453:
            surface(p["line"],2.8,"granite",0.17)
            continue
        if p["id"] == 1076344094:
            surface(p["line"][:9],5.2,"granite_light",0.168)
            continue
        if p["id"] in (1381476343,1381476344):
            continue
        if p["id"] in internal:
            surface(p["line"], *internal[p["id"]], 0.154)
            continue
        wpath = {"steps": 3.4, "track": 1.9, "construction": 4.0, "path": 2.8}.get(hw, 2.8)
        pts = _densify(p["line"], 2.6)
        cx = sum(q[0] for q in pts) / len(pts)
        cy = sum(q[1] for q in pts) / len(pts)
        if not (-700 <= cx <= 720 and -640 <= cy <= 820):
            continue
        if p["id"] in TEACHING_WALK_PAVING:
            wpath, material = TEACHING_WALK_PAVING[p["id"]]
            _strip_fill(mb, pts, -wpath / 2, wpath / 2, 3, zm, 0.17, mats[material])
        else:
            v, f = ribbon(pts, wpath, z_fn=zm, z_off=0.15)
            mb.add(v, f, mats["path_sand"] if hw == "footway" else mats["path"])
        for a, b in zip(pts[:-1], pts[1:]):
            obst.append((a[0], a[1], b[0], b[1], wpath / 2 + 0.3))
    ob = mb.build(col, name="道路与步道")
    return ob, obst, roads_meta


# ---------------------------------------------------------------------------
def build_furniture(terrain, col, mats, roads_meta, rng_seed=7):
    """Street lamps, benches, bollards + basic parked cars."""
    mb = MeshBuilder("街道家具")
    zm = terrain.h
    rng = random.Random(rng_seed)
    # lamps along roads
    for r, w, sw in roads_meta:
        pts = r["line"]
        if r.get("id")==1381503844:
            pts=pts[:4]
        name = r.get("name") or ""
        if not (-650 <= sum(p[0] for p in pts) / len(pts) <= 700):
            continue
        if r["highway"] not in ("secondary", "tertiary", "residential"):
            continue
        step = 26.0 if r["highway"] != "residential" else 32.0
        is_blvd = r["highway"] == "secondary"
        off = (w / 2 + (1.9 if is_blvd else sw + 0.55))
        if is_blvd:
            # lamps in the green median (double arm)
            samp = resample_line(pts, step)
            b_mouths = BLVD_STATE.get("mouths") or []
            for i, p in enumerate(samp):
                if i == 0 or i == len(samp) - 1:
                    continue
                if any(math.hypot(p[0] - m[0], p[1] - m[1]) < m[2] + 2.5 for m in b_mouths):
                    continue          # R5：路口开口处中分带断开，不设灯
                gz = zm(p[0], p[1]) + 0.31
                cyl(mb, p[0], p[1], gz, gz + 9.5, 0.13, 0.10, mats["metal_dark"], n=8)
                # two arms across median
                (_, _), (tx, ty) = _pos_on_polyline(pts, i / max(1, len(samp) - 1)), (0, 0)
                dx, dy = samp[min(i + 1, len(samp) - 1)][0] - samp[i - 1][0], samp[min(i + 1, len(samp) - 1)][1] - samp[i - 1][1]
                L = math.hypot(dx, dy) or 1
                nx, ny = -dy / L, dx / L
                for sgn in (-1, 1):
                    mb.box(p[0] + sgn * nx * 1.15, p[1] + sgn * ny * 1.15, gz + 9.2, 2.3, 0.09, 0.09, mats["metal_dark"], rot_z=math.atan2(ny, nx))
                    mb.box(p[0] + sgn * nx * 2.2, p[1] + sgn * ny * 2.2, gz + 9.05, 0.72, 0.34, 0.12, mats["metal_dark"], rot_z=math.atan2(ny, nx))
                    mb.box(p[0] + sgn * nx * 2.2, p[1] + sgn * ny * 2.2, gz + 8.98, 0.56, 0.26, 0.05, mats["lamp_warm"], rot_z=math.atan2(ny, nx))
            continue
        for sgn in (-1, 1):
            spts = _offset_polyline(pts, sgn * off)
            samp = resample_line(spts, step)
            for i, p in enumerate(samp):
                if i == 0 or i == len(samp) - 1:
                    continue
                if not (-560 < p[0] < 620 and -600 < p[1] < 700):
                    continue
                if -30.0 < p[0] < 6.0 and -592.0 < p[1] < -552.0:
                    continue   # keep the gate-axis vista to the white letters / sculpture clear
                if BLVD_STATE["pts"] and _nearest_on(BLVD_STATE["pts"], BLVD_STATE["s"], p[0], p[1])[0] < BLVD_HALF + 1.2:
                    continue   # R5：学府大街路面 / 路口整幅铺装内不设侧路灯
                gz = zm(p[0], p[1])
                cyl(mb, p[0], p[1], gz - 0.2, gz + 6.6, 0.085, 0.06, mats["metal_dark"], n=7)
                dx, dy = samp[min(i + 1, len(samp) - 1)][0] - samp[i - 1][0], samp[min(i + 1, len(samp) - 1)][1] - samp[i - 1][1]
                L = math.hypot(dx, dy) or 1
                nx, ny = -dy / L * (-sgn), dx / L * (-sgn)
                mb.box(p[0] + nx * 0.65, p[1] + ny * 0.65, gz + 6.5, 1.35, 0.08, 0.08, mats["metal_dark"], rot_z=math.atan2(dy, dx))
                mb.box(p[0] + nx * 1.25, p[1] + ny * 1.25, gz + 6.36, 0.62, 0.30, 0.11, mats["metal_dark"], rot_z=math.atan2(dy, dx))
                mb.box(p[0] + nx * 1.25, p[1] + ny * 1.25, gz + 6.30, 0.48, 0.24, 0.05, mats["lamp_warm"], rot_z=math.atan2(dy, dx))

    # R3: 学府大街取消路内停车（保持双向四车道与自行车道），机动车停放集中至
    # 食堂南侧地面停车位、图书馆/教学楼门前停车带及新增充电区，见 R3 报告。
    return mb.build(col, name="路灯 · 座椅 · 车辆")


# ---------------------------------------------------------------------------
def add_mowing_stripes(mb, ring, angle_deg, spacing, z_fn, z_off, mat, shrink=2.0):
    """Ribbon-like mowing stripes clipped inside a polygon ring (works on terrain)."""
    c = poly_centroid(ring)
    x0, y0, x1, y1 = bbox(ring)
    rad = math.hypot(x1 - x0, y1 - y0) / 2
    a = math.radians(angle_deg)
    ux, uy = math.cos(a), math.sin(a)
    vx, vy = -uy, ux
    D = rad * 0.95
    n = int(D / spacing)
    step = 1.25
    for k in range(-n, n + 1):
        d = k * spacing
        runs = []
        cur = []
        t = -rad
        while t <= rad:
            px = c[0] + vx * d + ux * t
            py = c[1] + vy * d + uy * t
            if point_in_poly(px, py, ring):
                cur.append((px, py, t))
            else:
                if len(cur) >= 3:
                    runs.append(cur)
                cur = []
            t += step
        if len(cur) >= 3:
            runs.append(cur)
        for run in runs:
            hw = spacing * 0.44
            ok = []
            for (px, py, tt) in run:
                e1 = (px + vx * hw, py + vy * hw)
                e2 = (px - vx * hw, py - vy * hw)
                ok.append(point_in_poly(e1[0], e1[1], ring) and point_in_poly(e2[0], e2[1], ring))
            best_a = best_b = -1
            cur_a = None
            for i, v in enumerate(ok):
                if v and cur_a is None:
                    cur_a = i
                if (not v or i == len(ok) - 1) and cur_a is not None:
                    cur_b = i if v else i - 1
                    if cur_b - cur_a > best_b - best_a:
                        best_a, best_b = cur_a, cur_b
                    cur_a = None
            if best_b - best_a < 2:
                continue
            flat = []
            faces = []
            npts = 0
            for idx in range(best_a, best_b + 1):
                px, py, tt = run[idx]
                e1 = (px + vx * hw, py + vy * hw)
                e2 = (px - vx * hw, py - vy * hw)
                flat.append((e1[0], e1[1], z_fn(e1[0], e1[1]) + z_off))
                flat.append((e2[0], e2[1], z_fn(e2[0], e2[1]) + z_off))
                npts += 1
            for i in range(npts - 1):
                faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
            mb.add(flat, faces, mat)



