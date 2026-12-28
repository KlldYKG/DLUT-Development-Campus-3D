"""KB-Campus R4 · 生活区（憩苑）柏油路网、停车与院落硬地补全。

真实依据（逐条来源见 docs/R4_LIVING_AREA.md / docs/REFERENCES.md §9）：
- Bing z19 卫星影像（WGS-84 对齐，约 0.23 m/px；宿舍一组团与院落格局 2016 年后未变）：
  1–5 舍围合院落实为「红砖铺装院坝 + 柏油环道/停车院 + 中央花园」：
  院落内柏油环道围绕中心花园一周，东半为林下柏油停车院；北侧道路北缘与东侧斜路
  东缘为路侧停车带（影像可见成排停放车辆）。
- 高德 z18 卫星影像（2022–2023）：第七公寓施工期环路（北/东/西）为柏油，北环
  南侧与南侧有路侧停车；第六食堂西/南侧环路与停车（R3 已做）。
- 校园管理与修缮中心 2026 通告：4 舍周边铺设花岗岩地面，各楼宇周边步道砖翻新 →
  院落与楼前为砖石铺装而非草坪。
- DUT 校园地图官方照片（黎明苑超市，2016-03-02）：宿舍楼前为红砖步道 + 绿篱。
- DUT 校园地图 POI：生活区正门（机动车可通行，2018-06-25 单日进出 90 辆）。

坐标均为工程本地坐标（m，x 东 / y 北）。本模块在 build_paved_areas 之后调用；
kb_site.build_roads 已跳过 LIVING_SKIP_ROADS（OSM 院落内环路 1381473259/1381473260，
其线位与影像不符），由本模块按影像重建院落内柏油环道、停车院与中心花园。
"""
import math
import random

try:      # 纯几何常量可在无 bpy 的规划检查脚本中导入
    from kb_common import MeshBuilder, poly_centroid, ribbon, disc, annulus, resample_line
    _HAS = True
except Exception:   # pragma: no cover
    _HAS = False

ZOFF = 0.20            # 与 kb_site.build_roads 的车行道抬高一致


def ellipse_ring(cx, cy, rx, ry, n=28, rot=0.0):
    """本地椭圆环（与 kb_common.ellipse_ring 同义；纯 Python 以便无 bpy 环境导入常量）。"""
    out = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(n):
        a = 2.0 * math.pi * i / n
        ex, ey = math.cos(a) * rx, math.sin(a) * ry
        out.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    return out

# ===========================================================================
# 一、宿舍一至五舍围合院落（x 397–519, y 19–92.5）
#    西半 = 憩苑中心花园（OSM park 多边形），东半 = 林下柏油停车院
# ===========================================================================
# R5：东缘按“东侧斜路西缘路缘石线”收边（斜路中线 x_c(y)=489+0.5(y-25)，路缘石线 x_c-3.50），
# 柏油院面/砖院坝不再盖住斜路的人行道与车行道（R4 跳过 1381473259 时斜路缺段，R5 已恢复）。
COURT_BRICK = [(397.0, 19.0), (397.0, 96.0), (519.2, 96.0), (485.6, 25.0), (470.0, 19.0)]
COURT_ASPHALT = [(407.0, 38.0), (407.0, 89.6), (517.8, 89.6), (487.25, 28.5), (446.0, 32.5)]
GROVE_ISLAND = ellipse_ring(481.0, 62.0, 19.0, 21.0, 28)          # 东半院落树岛（草地）
GROVE_TREES = [("pine", 472.0, 68.0, 1.00), ("pine", 486.0, 72.0, 0.94),
               ("juniper", 470.0, 56.0, 0.95), ("broad", 490.0, 60.0, 0.96),
               ("maple", 476.0, 48.0, 0.90), ("ginkgo", 491.0, 48.0, 0.94),
               ("juniper", 480.0, 64.0, 0.90), ("pine", 494.0, 70.0, 0.92)]
# 中心花园（按 Bing z19 影像读取，较 OSM park 多边形偏北约 4 m；CCW）
GARDEN_RING = [(410.5, 42.0), (445.0, 37.5), (453.0, 79.5), (418.5, 81.0)]
# 4 舍北立面外的既有通行带。2026 年修缮报道明确为花岗岩。
DORM4_FORECOURT = [(396, 28), (420, 20.5), (421, 26), (398, 33)]
GARDEN_GREEN_TREES = [("juniper", 420.0, 77.0, 0.56), ("spruce", 437.0, 78.0, 0.52),
                      ("juniper", 417.5, 52.5, 0.55), ("spruce", 428.5, 51.5, 0.50),
                      ("juniper", 440.5, 53.0, 0.54), ("spruce", 444.0, 73.0, 0.50)]
# 柏油环道北缘的小乔木行（影像 y≈89–90 一排小圆冠树）
BAND_TREES = [("cherry_pink", 445.0, 89.3, 0.62), ("cherry_pink", 461.0, 89.6, 0.60),
              ("cherry_pink", 478.0, 89.8, 0.62), ("cherry_pink", 496.0, 90.0, 0.60),
              ("cherry_pink", 510.0, 90.2, 0.58)]

# 东半院落南缘垂直式车位（靠 5 舍北侧）
COURT_BAYS = {"x0": 458.0, "n": 9, "w": 2.6, "y_back": 21.9, "y_front": 27.0, "cars": (1, 3, 5, 7)}

# 北侧道路（1381473262 北段 y≈120.5）北缘平行式停车带（靠北围墙）
NORTH_PARK = {"x0": 400.0, "x1": 498.0, "y0": 125.95, "y1": 128.30, "w": 5.8}   # w=平行式车位长(沿路)

# 东侧斜路（原 1381473259 (516,79)→(489,25)）东缘垂直式停车带
DIAG_PARK = {"p0": (516.0, 79.0), "p1": (489.0, 25.0), "t0": 8.0, "t1": 46.4, "w": 2.6,
             "depth": 5.0, "gap": 0.35}

# 第七公寓北环（1381473263 (399,-16)→(440,-34)）南侧平行式停车带
D7_PARK = {"p0": (399.0, -16.0), "p1": (440.0, -34.0), "s0": 2.0, "s1": 38.0, "len": 6.0,
           "w": 2.3, "gap": 0.30}


def _fill_convex(mb, ring, zm, dz, mat, n_ring=4):
    """凸多边形贴地铺设：从重心做同心缩放环（蛛网三角化），每个顶点都取 zm(x,y)+dz，
    避免大三角形线性插值浮起/下沉（kb_common.fill_ring 的整块扇面在 80–100 m 尺度上
    与地形偏差可达 0.3 m，会与相邻铺装互相穿插）。"""
    cx, cy = sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)
    n = len(ring)
    verts = [(cx, cy, zm(cx, cy) + dz)]
    idx = []
    for r_i in range(n_ring):
        k = (r_i + 1.0) / n_ring
        row = []
        for p in ring:
            x, y = cx + (p[0] - cx) * k, cy + (p[1] - cy) * k
            row.append(len(verts))
            verts.append((x, y, zm(x, y) + dz))
        idx.append(row)
    faces = []
    for i in range(n):
        faces.append((0, idx[0][i], idx[0][(i + 1) % n]))
    for r_i in range(n_ring - 1):
        for i in range(n):
            a, b = idx[r_i][i], idx[r_i][(i + 1) % n]
            c, d = idx[r_i + 1][i], idx[r_i + 1][(i + 1) % n]
            faces.append((a, d, c))
            faces.append((a, b, d))
    mb.add(verts, faces, mat)


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]


def exclusion_rings():
    """返回植被布点需排除的多边形（柏油/铺装/停车带）。"""
    rings = [COURT_BRICK, COURT_ASPHALT, GROVE_ISLAND, DORM4_FORECOURT,
             _rect(NORTH_PARK["x0"] - 0.6, NORTH_PARK["y0"] - 0.4, NORTH_PARK["x1"] + 0.6, NORTH_PARK["y1"] + 0.6),
             diag_park_quad(), d7_park_quad()]
    return rings


# ---- 停车带几何（也供规划检查脚本使用） -------------------------------------

def _unit(p0, p1):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dx, dy) or 1.0
    return (dx / L, dy / L), L


def diag_park_frame():
    d = DIAG_PARK
    u, L = _unit(d["p0"], d["p1"])
    n_e = (-u[1], u[0])                     # 斜路东侧法线（u=(-0.447,-0.894) → n=(0.894,-0.447)）
    return u, n_e, L


def diag_park_quad():
    d = DIAG_PARK
    u, n_e, L = diag_park_frame()
    c0 = 3.25 + 0.2 + 1.9 + d["gap"]
    h = d["depth"] / 2.0
    cc = c0 + h
    pts = []
    for t in (d["t0"], d["t1"]):
        for s in (-h, h):
            pts.append((d["p0"][0] + u[0] * t + n_e[0] * (cc + s),
                        d["p0"][1] + u[1] * t + n_e[1] * (cc + s)))
    # pts: (t0,-h),(t0,+h),(t1,-h),(t1,+h) -> quad (t0,-h),(t0,+h),(t1,+h),(t1,-h)
    return [pts[0], pts[1], pts[3], pts[2]]


def d7_park_frame():
    d = D7_PARK
    u, L = _unit(d["p0"], d["p1"])
    n_s = (u[1], -u[0])                     # 道路南侧法线（u=(0.916,-0.402) → n=(-0.402,-0.916)）
    return u, n_s, L


def d7_park_quad():
    d = D7_PARK
    u, n_s, L = d7_park_frame()
    c0 = 3.25 + 0.2 + 1.9 + d["gap"]
    cc = c0 + d["w"] / 2.0
    pts = []
    for s in (d["s0"], d["s1"]):
        for o in (-d["w"] / 2.0, d["w"] / 2.0):
            pts.append((d["p0"][0] + u[0] * s + n_s[0] * (cc + o),
                        d["p0"][1] + u[1] * s + n_s[1] * (cc + o)))
    return [pts[0], pts[1], pts[3], pts[2]]


# ===========================================================================
# 构建
# ===========================================================================

def _car(mb, mats, x, y, z, ang, paint):
    """简化小汽车：车身 + 玻璃舱 + 车顶；长轴沿方向 ang（弧度，自 +x 逆时针）。"""
    mb.box(x, y, z + 0.26, 4.30, 1.78, 0.60, paint, rot_z=ang)
    mb.box(x, y, z + 0.88, 2.35, 1.58, 0.50, mats["glass_dark"], rot_z=ang)
    mb.box(x, y, z + 1.40, 2.00, 1.50, 0.06, paint, rot_z=ang)


def _lamp_points(geo, region):
    """复算 kb_site.build_furniture 在 region 内的路灯位置，避免车位/车辆与灯杆重叠。"""
    import kb_site
    from kb_common import resample_line as _rs
    x0, x1, y0, y1 = region
    pts_out = []
    for r in geo["roads"]:
        hw = r["highway"]
        if hw not in ("residential", "tertiary"):
            continue
        pts = r["line"]
        if not pts:
            continue
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        if not (x0 - 80 <= cx <= x1 + 80 and y0 - 120 <= cy <= y1 + 120):
            continue
        w, sw = kb_site.ROAD_SPEC[hw]
        off = w / 2 + sw + 0.55
        for sgn in (-1, 1):
            spts = kb_site._offset_polyline(pts, sgn * off)
            samp = _rs(spts, 32.0)
            for i, p in enumerate(samp):
                if i == 0 or i == len(samp) - 1:
                    continue
                if x0 <= p[0] <= x1 and y0 <= p[1] <= y1:
                    pts_out.append((p[0], p[1]))
    return pts_out


def build_living_area(terrain, col, mats, geo):
    zm = terrain.h
    rng = random.Random(40617)
    mb = MeshBuilder("憩苑 · 柏油路网与停车")
    obst = []

    def Z(x, y, dz):
        return (x, y, zm(x, y) + dz)

    # ------------------------------------------------------------------ 1. 院落砖铺院坝
    _fill_convex(mb, COURT_BRICK, zm, ZOFF + 0.045, mats["paving_brick"], n_ring=5)
    _fill_convex(mb, DORM4_FORECOURT, zm, ZOFF + 0.085, mats["granite"], n_ring=6)

    # ------------------------------------------------------------------ 2. 院落柏油环道与东半停车院
    _fill_convex(mb, COURT_ASPHALT, zm, ZOFF + 0.130, mats["asphalt"], n_ring=7)
    obst.append(poly_centroid(COURT_ASPHALT))

    # ------------------------------------------------------------------ 3. 东半树岛（草地 + 路缘石 + 乔灌木）
    _fill_convex(mb, GROVE_ISLAND, zm, ZOFF + 0.225, mats["lawn"], n_ring=4)
    v, f = ribbon(GROVE_ISLAND, 0.24, closed=True, z_fn=zm, z_off=ZOFF + 0.238)
    mb.add(v, f, mats["granite_light"])

    # ------------------------------------------------------------------ 4. 东半院落南缘垂直车位
    cb = COURT_BAYS
    yb, yf = cb["y_back"], cb["y_front"]
    _fill_convex(mb,_rect(457.6,yb-0.25,481.8,yf+0.4),zm,ZOFF+0.13,mats["asphalt"])
    for k in range(cb["n"] + 1):
        xx = cb["x0"] + k * cb["w"]
        v, f = ribbon([(xx, yb), (xx, yf)], 0.11, z_fn=zm, z_off=ZOFF + 0.146)
        mb.add(v, f, mats["marking"])
    v, f = ribbon([(cb["x0"], yb), (cb["x0"] + cb["n"] * cb["w"], yb)], 0.11, z_fn=zm, z_off=ZOFF + 0.146)
    mb.add(v, f, mats["marking"])

    # ------------------------------------------------------------------ 5. 中心花园（影像中的东南、东北和西侧通道）
    gcx, gcy = 432.5, 59.0
    _fill_convex(mb, GARDEN_RING, zm, ZOFF + 0.225, mats["lawn"], n_ring=6)
    for mouth, width in (((409.0, 60.0), 4.2), ((452.5, 78.0), 3.2), ((445.0, 37.5), 3.0)):
        pts = resample_line([(gcx, gcy), mouth], 1.7)
        v, f = ribbon(pts, width, z_fn=zm, z_off=ZOFF + 0.255)
        mb.add(v, f, mats["paving_brick"])
    # 中心圆广场 + 花坛
    zc = zm(gcx, gcy)
    _fill_convex(mb, ellipse_ring(gcx, gcy, 8.3, 6.8, 32), zm,
                 ZOFF + 0.272, mats["paving_brick"], n_ring=5)
    annulus(mb, gcx, gcy, zc + ZOFF + 0.277, 5.3, 6.2, mats["granite_light"], n=28)
    disc(mb, gcx, gcy, zc + ZOFF + 0.286, 2.8, mats["shrub"], n=24)
    disc(mb, gcx, gcy, zc + ZOFF + 0.292, 1.8, mats["flower_red"], n=20)
    disc(mb, gcx, gcy, zc + ZOFF + 0.298, 0.9, mats["flower_yellow"], n=16)

    # ------------------------------------------------------------------ 6. 北侧路缘平行停车带（北围墙下）
    npk = NORTH_PARK
    strip = _rect(npk["x0"], npk["y0"], npk["x1"], npk["y1"])
    _fill_convex(mb, strip, zm, ZOFF + 0.022, mats["asphalt"], n_ring=8)
    nst = int((npk["x1"] - npk["x0"]) / npk["w"])
    for k in range(nst + 1):
        xx = npk["x0"] + k * npk["w"]
        if xx > npk["x1"]:
            break
        v, f = ribbon([(xx, npk["y0"] + 0.08), (xx, npk["y1"] - 0.08)], 0.11, z_fn=zm, z_off=ZOFF + 0.036)
        mb.add(v, f, mats["marking"])
    north_stalls = []
    for k in range(nst):
        if npk["x0"] + (k + 1) * npk["w"] > npk["x1"]:
            break
        north_stalls.append((npk["x0"] + (k + 0.5) * npk["w"], (npk["y0"] + npk["y1"]) / 2.0))

    # ------------------------------------------------------------------ 7. 斜路东缘垂直停车带
    d = DIAG_PARK
    u, n_e, _L = diag_park_frame()
    quad = diag_park_quad()
    _fill_convex(mb, quad, zm, ZOFF + 0.022, mats["asphalt"], n_ring=4)
    c_edge = 3.25 + 0.2 + 1.9 + d["gap"]
    cc = c_edge + d["depth"] / 2.0
    nst2 = int(round((d["t1"] - d["t0"]) / d["w"]))
    diag_stalls = []
    for k in range(nst2 + 1):
        t = d["t0"] + k * d["w"]
        a = (d["p0"][0] + u[0] * t + n_e[0] * (c_edge + 0.06), d["p0"][1] + u[1] * t + n_e[1] * (c_edge + 0.06))
        b = (d["p0"][0] + u[0] * t + n_e[0] * (c_edge + d["depth"] - 0.06), d["p0"][1] + u[1] * t + n_e[1] * (c_edge + d["depth"] - 0.06))
        v, f = ribbon([a, b], 0.11, z_fn=zm, z_off=ZOFF + 0.036)
        mb.add(v, f, mats["marking"])
    t_end = d["t0"] + nst2 * d["w"]
    ea = (d["p0"][0] + u[0] * d["t0"] + n_e[0] * (c_edge + d["depth"] - 0.08), d["p0"][1] + u[1] * d["t0"] + n_e[1] * (c_edge + d["depth"] - 0.08))
    eb = (d["p0"][0] + u[0] * t_end + n_e[0] * (c_edge + d["depth"] - 0.08), d["p0"][1] + u[1] * t_end + n_e[1] * (c_edge + d["depth"] - 0.08))
    v, f = ribbon([ea, eb], 0.11, z_fn=zm, z_off=ZOFF + 0.036)
    mb.add(v, f, mats["marking"])
    for k in range(nst2):
        t = d["t0"] + (k + 0.5) * d["w"]
        diag_stalls.append((d["p0"][0] + u[0] * t + n_e[0] * cc, d["p0"][1] + u[1] * t + n_e[1] * cc))

    # ------------------------------------------------------------------ 8. 第七公寓北环南侧平行停车带
    d7 = D7_PARK
    u7, n_s7, _L7 = d7_park_frame()
    _fill_convex(mb, d7_park_quad(), zm, ZOFF + 0.022, mats["asphalt"], n_ring=4)
    c7 = 3.25 + 0.2 + 1.9 + d7["gap"] + d7["w"] / 2.0
    n7 = int((d7["s1"] - d7["s0"]) / d7["len"])
    d7_stalls = []
    for k in range(n7 + 1):
        s = d7["s0"] + k * d7["len"]
        a = (d7["p0"][0] + u7[0] * s + n_s7[0] * (c7 - d7["w"] / 2.0 - 0.05), d7["p0"][1] + u7[1] * s + n_s7[1] * (c7 - d7["w"] / 2.0 - 0.05))
        b = (d7["p0"][0] + u7[0] * s + n_s7[0] * (c7 + d7["w"] / 2.0 + 0.05), d7["p0"][1] + u7[1] * s + n_s7[1] * (c7 + d7["w"] / 2.0 + 0.05))
        v, f = ribbon([a, b], 0.11, z_fn=zm, z_off=ZOFF + 0.036)
        mb.add(v, f, mats["marking"])
    for k in range(n7):
        s = d7["s0"] + (k + 0.5) * d7["len"]
        d7_stalls.append((d7["p0"][0] + u7[0] * s + n_s7[0] * c7, d7["p0"][1] + u7[1] * s + n_s7[1] * c7))

    # ------------------------------------------------------------------ 9. 车辆
    paints = [mats["white"], mats["metal_dark"], mats["metal_grey"], mats["sign_blue"],
              mats["steel_silver"], mats["white"], mats["sign_red"], mats["metal_grey"]]
    lamps = _lamp_points(geo, (380.0, 540.0, 0.0, 140.0))

    def near_lamp(x, y, r=2.0):
        for lx, ly in lamps:
            if (lx - x) ** 2 + (ly - y) ** 2 < r * r:
                return True
        return False

    ci = 0

    def put_car(x, y, ang, dz=0.032, skip_lamp=True):
        nonlocal ci
        if skip_lamp and near_lamp(x, y, 2.2):
            return False
        _car(mb, mats, x, y, zm(x, y) + ZOFF + dz, ang, paints[ci % len(paints)])
        ci += 1
        return True

    # 院落南缘垂直车位（朝北）
    for k in cb["cars"]:
        x = cb["x0"] + (k + 0.5) * cb["w"]
        y = (yb + yf) / 2.0 + 0.15
        put_car(x, y, math.pi / 2.0, dz=0.132)
    # 北侧平行车位
    north_taken = []
    for k, (x, y) in enumerate(north_stalls):
        if near_lamp(x, y, 2.2) or near_lamp(x - 1.1, y, 1.9) or near_lamp(x + 1.1, y, 1.9):
            continue
        if rng.random() < 0.50:
            continue
        if put_car(x, y, 0.0, dz=0.030):
            north_taken.append(k)
    # 斜路东缘垂直车位（车头朝东）
    ang_d = math.atan2(n_e[1], n_e[0])
    for k, (x, y) in enumerate(diag_stalls):
        if near_lamp(x, y, 2.0):
            continue
        if k in (0, 5, 9, 13):
            continue
        if rng.random() < 0.35:
            continue
        put_car(x, y, ang_d, dz=0.030, skip_lamp=False)
    # 第七公寓北环平行车位
    ang_7 = math.atan2(u7[1], u7[0])
    for k, (x, y) in enumerate(d7_stalls):
        if k in (1, 4):
            continue
        put_car(x, y, ang_7, dz=0.030)

    # ------------------------------------------------------------------ 10. 树岛与花园乔灌木
    try:
        import kb_nature
        builders = {}

        def put_tree(kind, tx, ty, sc, dz):
            if kind not in builders:
                builders[kind] = MeshBuilder("憩苑 · " + kind)
            kb_nature.add_tree(builders[kind], mats, kind, tx, ty, zm(tx, ty) + dz, sc, rng)

        for kind, tx, ty, sc in GROVE_TREES:
            put_tree(kind, tx, ty, sc, ZOFF + 0.227)
        for kind, tx, ty, sc in GARDEN_GREEN_TREES:
            put_tree(kind, tx, ty, sc, ZOFF + 0.247)
        for kind, tx, ty, sc in BAND_TREES:
            put_tree(kind, tx, ty, sc, ZOFF + 0.132)
        for kind, tmb in builders.items():
            if tmb.verts:
                tmb.build(col, name="憩苑 · 绿化 " + kind)
        n_trees = len(GROVE_TREES) + len(GARDEN_GREEN_TREES) + len(BAND_TREES)
    except Exception as e:      # pragma: no cover
        print("[living] trees skipped:", e)
        n_trees = 0

    ob = mb.build(col, name="憩苑 · 柏油路网与停车")
    print("[living] cars %d, trees %d, lamps-near %d" % (ci, n_trees, len(lamps)))
    return ob


def fit_living_routes(geo):
    # Keep shared junctions fixed. Move bends outside walls and sidewalk envelopes.
    roads = {r['id']: r['line'] for r in geo['roads']}
    roads[1381473262][1:3] = [[535, 91], [536, 121]]
    roads[1381503845][1:3] = [
        [429, -88], [431, -74], [433, -58], [439.57, -34.18], [458, -17], [472, -9]]
    # Neighbourhood east of the dorms: retain the north and south junctions.
    roads[1076344081][9:12] = [
        [654, 102], [664, 34.66], [679, -79.55], [714, -254.41]]
    for b in geo['buildings']:
        if b['id'] == 1384300771:
            b['ring'] = [[x-21,y] for x,y in b['ring']]
            b['center'][0] -= 21
