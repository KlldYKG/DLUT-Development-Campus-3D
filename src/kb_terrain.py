"""KB-Campus terrain: Terrarium DEM -> smoothed elevation grids -> sampled surface.

DEM source: Mapzen / AWS Terrain Tiles (Terrarium PNG), zooms 13 & 15.
Heights are metres above sea level, mapped to Blender Z directly.
"""
import math
from kb_routes import split_route
import os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LON0, LAT0 = 121.8120, 39.0848
M_LAT = 111019.0
M_LON = 86407.0

Z15 = {"z": 15, "x0": 27470, "y0": 12512}
Z13 = {"z": 13, "x0": 6866, "y0": 3126}

# design water levels (m). 思源湖 lies north (up-slope), 涌泉湖 south (down-slope).
LAKE_LEVELS = [("思源湖", 81.25), ("涌泉湖", 80.35)]


def _box_blur(a, r):
    if r <= 0:
        return a
    k = 2 * r + 1
    p = np.pad(a, r, mode="edge")
    c = np.cumsum(p, axis=0, dtype=np.float64)
    c = np.vstack([np.zeros((1, c.shape[1])), c])
    a2 = (c[k:] - c[:-k]) / k
    c = np.cumsum(a2, axis=1, dtype=np.float64)
    c = np.hstack([np.zeros((c.shape[0], 1)), c])
    return ((c[:, k:] - c[:, :-k]) / k).astype(np.float32)


def _proj_polyline(pts, x, y):
    """nearest point on polyline: (dist, qx, qy)."""
    bd, qx, qy = 1e18, 0.0, 0.0
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-12:
            continue
        t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / l2))
        px, py = ax + dx * t, ay + dy * t
        d = math.hypot(x - px, y - py)
        if d < bd:
            bd, qx, qy = d, px, py
    return bd, qx, qy


def blvd_centerline(geo):
    """R6：与 kb_site._merge_parallel_ways + _clip_y 同一规则（逐 8 m 取两条平行 way 的中点，按 y 裁切）。
    返回 [(x, y), ...]（约 4 m 间距）供地形横断面整平使用。"""
    by = {r.get("id"): r for r in geo.get("roads", [])}
    ra, rb = by.get(188806483), by.get(188806490)
    if not ra:
        return []
    la = ra["line"]
    lb = rb["line"] if rb else None
    merged = []
    for p, q in zip(la[:-1], la[1:]):
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        n = max(1, int(math.ceil(L / 8.0)))
        for k in range(n):
            t = k / n
            x, y = p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t
            if lb is not None:
                d, qx, qy = _proj_polyline(lb, x, y)
                if d <= 30.0:
                    x, y = (x + qx) * 0.5, (y + qy) * 0.5
            if not merged or math.hypot(x - merged[-1][0], y - merged[-1][1]) > 0.8:
                merged.append((x, y))
    merged.append(tuple(la[-1]))
    y0, y1 = Terrain.BLVD_CLIP_Y
    runs, cur = [], []
    for a, b in zip(merged[:-1], merged[1:]):
        ia, ib = y0 <= a[1] <= y1, y0 <= b[1] <= y1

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
    if len(cur) >= 2:
        runs.append(cur)
    if not runs:
        return []
    line = max(runs, key=len)
    out = [line[0]]
    for a, b in zip(line[:-1], line[1:]):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = max(1, int(math.ceil(L / 4.0)))
        for k in range(1, n + 1):
            t = k / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


class Terrain:
    # R3: 第六食堂平台（圆角矩形，m）—— 由地形切坡/回填形成，见 docs/R3_CANTEEN_ROADS.md
    CANTEEN_C = (345.0, -164.0)
    CANTEEN_HX, CANTEEN_HY, CANTEEN_R = 35.5, 41.5, 10.0
    CANTEEN_PAD = 71.20

    # 东侧过陡连接段改作步行台阶（不参与车行道纵坡整平）


    # R4：憩苑宿舍院落（1–5 舍围合区）整平为单一斜面 z = a + b·x + c·y
    #（对现状地形最小二乘拟合：残差 std 0.10 m、max 0.25 m），使院内砖铺院坝、
    # 柏油环道、中心花园、停车带共面贴合；矩形外 8 m 平滑过渡。
    COURT_LEVEL = (396.0, 522.0, 18.0, 94.0, 8.0)          # x0, x1, y0, y1, blend
    COURT_PLANE = (57.1372, -0.00895, 0.00477)             # a, b, c

    ROAD_HALF = {"secondary": 14.6, "tertiary": 7.0, "residential": 5.2, "service": 2.4,
                 "living_street": 2.4, "unclassified": 3.8}
    ROAD_GMAX = {"secondary": 0.045, "tertiary": 0.055, "residential": 0.055, "service": 0.060,
                 "living_street": 0.060, "unclassified": 0.060}

    # R6：学府大街走廊横断面整平——中线两侧 ±14.5 m（29.3 m 路幅）压成平坡，外缘 12 m 过渡。
    # 基线现状跨向横坡 3.1–8.1%（29.3 m 宽即 0.9–2.4 m 高差），车行道/自行车道/人行道全跟着斜。
    BLVD_IDS = (188806483, 188806490)
    BLVD_CLIP_Y = (-820.0, 1560.0)
    BLVD_XLEVEL_HALF = 14.5
    BLVD_XLEVEL_BLEND = 12.0

    def __init__(self, geo):
        self.geo = geo
        self.dem15 = np.load(os.path.join(ROOT, "ref", "dem", "elev_15.npy"))
        self.dem13 = np.load(os.path.join(ROOT, "ref", "dem", "elev_13.npy"))
        self.blur15 = _box_blur(_box_blur(self.dem15, 3), 3)   # ~2 x 3px ≈ 45m support
        self.blur13 = _box_blur(self.dem13, 2)
        self.waters = [w for w in geo["waters"] if abs(w["center"][0] if "center" in w else
                                                     sum(p[0] for p in w["ring"]) / len(w["ring"])) < 800]
        self._build_near()
        self._build_far()

    # ---- raw DEM bilinear sampling in local metres -------------------------
    def _sample(self, arr, meta, x, y, blur=None):
        z = meta["z"]
        N = 2 ** z
        lon = LON0 + np.asarray(x, dtype=np.float64) / M_LON
        lat = LAT0 + np.asarray(y, dtype=np.float64) / M_LAT
        fx = (lon + 180.0) / 360.0 * N
        lr = np.deg2rad(lat)
        fy = (1.0 - np.log(np.tan(lr) + 1.0 / np.cos(lr)) / np.pi) / 2.0 * N
        px = (fx - meta["x0"]) * 256.0
        py = (fy - meta["y0"]) * 256.0
        src = blur if blur is not None else arr
        H, W = src.shape
        px = np.clip(px, 0, W - 1.001)
        py = np.clip(py, 0, H - 1.001)
        ix = px.astype(int)
        iy = py.astype(int)
        tx = px - ix
        ty = py - iy
        return (src[iy, ix] * (1 - tx) * (1 - ty) + src[iy, ix + 1] * tx * (1 - ty) +
                src[iy + 1, ix] * (1 - tx) * ty + src[iy + 1, ix + 1] * tx * ty)

    def dem_at(self, x, y, fine=True):
        if fine:
            return float(self._sample(self.dem15, Z15, np.array([x]), np.array([y]), self.blur15)[0])
        return float(self._sample(self.dem13, Z13, np.array([x]), np.array([y]), self.blur13)[0])

    # ---- near grid (campus) -------------------------------------------------
    def _lake_dist(self, X, Y, ring):
        d = np.full(X.shape, 1e9, dtype=np.float32)
        n = len(ring)
        for i in range(n):
            ax, ay = ring[i]
            bx, by = ring[(i + 1) % n]
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            if l2 < 1e-9:
                continue
            t = np.clip(((X - ax) * dx + (Y - ay) * dy) / l2, 0.0, 1.0)
            dd = np.hypot(X - (ax + t * dx), Y - (ay + t * dy))
            d = np.minimum(d, dd)
        # inside test (ray casting, vectorised)
        inside = np.zeros(X.shape, dtype=bool)
        j = n - 1
        for i in range(n):
            xi, yi = ring[i]
            xj, yj = ring[j]
            cond = ((yi > Y) != (yj > Y)) & (X < (xj - xi) * (Y - yi) / (yj - yi + 1e-12) + xi)
            inside ^= cond
            j = i
        return np.where(inside, -d, d)

    def _build_near(self):
        # R6：南界由 −640 延到 −960（S13 尾声航拍机位在 y≈−820…−938 向南俯瞰，
        # 原近景网格在南缘收口，近/远景 14 m 落差在画面底部形成一条横贯黑带）；
        # 北/东/西界不变。新增带内无整平/台地处理，高程与旧 dem_at 细网格一致。
        self.nx0, self.nx1, self.nstep = -640.0, 832.0, 8.0
        self.ny0, self.ny1 = -960.0, 800.0
        xs = np.arange(self.nx0, self.nx1 + 0.1, self.nstep, dtype=np.float32)
        ys = np.arange(self.ny0, self.ny1 + 0.1, self.nstep, dtype=np.float32)
        self.gx, self.gy = xs, ys
        X, Y = np.meshgrid(xs, ys)
        h = self._sample(self.dem15, Z15, X, Y, self.blur15).astype(np.float32)

        # lake basin grading
        names = {w["name"]: w for w in self.waters}
        wsum = np.zeros(X.shape, dtype=np.float32)
        tsum = np.zeros(X.shape, dtype=np.float32)
        lake_distances = []
        for nm, wl in LAKE_LEVELS:
            if nm not in names:
                continue
            ring = names[nm]["ring"]
            d = self._lake_dist(X, Y, ring)
            lake_distances.append((d, wl))
            target = np.where(d < 0, wl - 1.5, wl + 0.45 + 0.115 * d)
            # weight: 1 inside/near shore, fades out by 80 m
            w = np.clip((80.0 - d) / (80.0 - 24.0), 0.0, 1.0)
            w = w * w * (3 - 2 * w)
            wsum += w
            tsum += w * target
        blend = np.clip(wsum, 0.0, 1.0)
        h = h * (1 - blend) + np.where(wsum > 0, tsum / np.maximum(wsum, 1e-6), h) * blend

        # graded platforms: sports plateau (track, gym, tennis courts) cut/filled flat
        for c, (ax, ay), lvl, bl in (((-335.0, 71.0), (70.0, 110.0), 89.5, 22.0),
                                     ((-375.0, -77.0), (112.0, 60.0), 89.5, 18.0),
                                     ((-8.0, -336.0), (52.0, 52.0), 76.2, 10.0),   # 书韵广场
                                     ((-8.0, -556.0), (42.0, 25.0), 71.2, 9.0),    # 校门广场
                                     ((198.0, -58.0), (29.0, 29.0), 72.7, 8.0),    # 樱兰书驿
                                     ((-132.0, -292.0), (36.0, 17.0), 82.4, 8.0)): # 湖滨广场
            dd = np.sqrt(((X - c[0]) / ax) ** 2 + ((Y - c[1]) / ay) ** 2)
            w = np.clip((1.0 + bl / min(ax, ay) - dd) / (bl / min(ax, ay)), 0.0, 1.0)
            w = w * w * (3 - 2 * w)
            h = h * (1 - w) + lvl * w

        # R3 第六食堂平台（圆角矩形 71×85 m，标高 71.2 m；东、北侧设挡墙与花池）
        hx, hy, rr, bl = self.CANTEEN_HX, self.CANTEEN_HY, self.CANTEEN_R, 5.0
        qx = np.abs(X - self.CANTEEN_C[0]) - (hx - rr)
        qy = np.abs(Y - self.CANTEEN_C[1]) - (hy - rr)
        sd = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rr
        wp = np.clip((bl - sd) / bl, 0.0, 1.0)
        wp = wp * wp * (3 - 2 * wp)
        h = h * (1 - wp) + self.CANTEEN_PAD * wp

        # R3 车行道走廊整平（在场地台地之后执行，避免广场切坡造成道路断崖）
        h = self._grade_road_corridors(X, Y, h)
        self.grade1_iterations, self.grade1_worst = self.grade_iterations, self.grade_worst

        # R6 学府大街走廊横断面整平：先沿第一次整平后的中线纵断面把 29.3 m 路幅压平（外缘 12 m 过渡），
        # 再做第二次走廊整平——把路幅（±14.5 m）钉在平面上，只让外缘过渡带与相接支路重新找坡，
        # 既消除 3–8% 横坡，又保留 R5 的纵坡成果（相接支路仍受各自等级纵坡约束）。
        h = self._level_blvd_cross(X, Y, h)
        h = self._grade_road_corridors(X, Y, h, pin=self.blvd_pin, pin_h=self.blvd_tgt)
        self.grade2_iterations, self.grade2_worst = self.grade_iterations, self.grade_worst

        # R4 憩苑宿舍院落整平为单一斜面（在走廊整平之后执行；院内无过境车行道，仅东缘斜路、北缘道路擦过，
        # 平面与现状地形差 ≤0.33 m，不会改变道路纵坡结论）
        x0, x1, y0, y1, bl = self.COURT_LEVEL
        dcx = np.maximum(np.maximum(x0 - X, X - x1), 0.0)
        dcy = np.maximum(np.maximum(y0 - Y, Y - y1), 0.0)
        dc = np.hypot(dcx, dcy)
        wc = np.clip(1.0 - dc / bl, 0.0, 1.0)
        wc = wc * wc * (3 - 2 * wc)
        ca, cb, cc = self.COURT_PLANE
        plane = (ca + cb * X + cc * Y).astype(np.float32)
        h = h * (1 - wc) + plane * wc
        # 邻湖高程混合与道路整平可能将湖底抬出水面。最后仅压低岸线内的节点，
        # 不降低两湖间的堤岸与外侧步道。
        for distance, water_level in lake_distances:
            depth_weight = np.clip(-distance / 4.0, 0.0, 1.0)
            floor_limit = water_level - 0.9
            h -= depth_weight * np.maximum(h - floor_limit, 0.0)
        self.near_h = h.astype(np.float32)


    def _level_blvd_cross(self, X, Y, h):
        """R6：学府大街中线两侧 BLVD_XLEVEL_HALF 范围内路面横坡压平，外缘 BLVD_XLEVEL_BLEND 过渡。
        中线高程取当前地形沿中线的线性插值；逐网格节点找最近中线投影。"""
        if not getattr(self, "geo", None):
            return h
        line = blvd_centerline(self.geo)
        self.blvd_xline = line
        if len(line) < 2:
            return h
        gx, gy = self.gx, self.gy
        step = float(gx[1] - gx[0])
        half, blend = self.BLVD_XLEVEL_HALF, self.BLVD_XLEVEL_BLEND
        R = half + blend
        best = np.full(X.shape, 1e9, dtype=np.float32)
        tgt = np.zeros(X.shape, dtype=np.float32)
        for p, q in zip(line[:-1], line[1:]):
            dx, dy = q[0] - p[0], q[1] - p[1]
            l2 = dx * dx + dy * dy
            if l2 < 1e-9:
                continue
            zp = self._grid_sample(h, gx, gy, p[0], p[1])
            zq = self._grid_sample(h, gx, gy, q[0], q[1])
            ix0 = max(0, int((min(p[0], q[0]) - R - gx[0]) / step))
            ix1 = min(len(gx) - 1, int((max(p[0], q[0]) + R - gx[0]) / step) + 1)
            iy0 = max(0, int((min(p[1], q[1]) - R - gy[0]) / step))
            iy1 = min(len(gy) - 1, int((max(p[1], q[1]) + R - gy[0]) / step) + 1)
            if ix0 > ix1 or iy0 > iy1:
                continue
            subX = X[iy0:iy1 + 1, ix0:ix1 + 1]
            subY = Y[iy0:iy1 + 1, ix0:ix1 + 1]
            t = np.clip(((subX - p[0]) * dx + (subY - p[1]) * dy) / l2, 0.0, 1.0)
            dist = np.hypot(subX - (p[0] + t * dx), subY - (p[1] + t * dy)).astype(np.float32)
            zc = (zp + (zq - zp) * t).astype(np.float32)
            bsub = best[iy0:iy1 + 1, ix0:ix1 + 1]
            sel = (dist < R) & (dist < bsub - 1e-4)
            if sel.any():
                bsub[sel] = dist[sel]
                tgt[iy0:iy1 + 1, ix0:ix1 + 1][sel] = zc[sel]
        # pin：距中线 ≤ half 的路幅节点（过渡带起步前，w=1）——第二次走廊整平时保持平面
        self.blvd_pin = (best <= half + 1e-3)
        self.blvd_tgt = tgt
        self.blvd_best = best
        w = np.clip((R - best) / blend, 0.0, 1.0)
        w = (w * w * (3 - 2 * w)).astype(np.float32)
        self.dbg_blvd_xw = w
        return (h * (1.0 - w) + tgt * w).astype(np.float32)

    def _grade_road_corridors(self, X, Y, h, pin=None, pin_h=None):
        """R3/R5 road grading: blend corridor to a smoothed surface and enforce max
        longitudinal grade per road class (8 m grid, iterative Lipschitz clamp).
        R6: optional pin/pin_h keep the 学府大街 carriageway cross-section flat while
        neighbouring banks and joining side roads are re-graded around it."""
        if not getattr(self, "geo", None):
            return h
        if pin is not None and pin_h is not None:
            pin = np.asarray(pin, dtype=bool)
            pin_h = np.asarray(pin_h, dtype=np.float64)
        else:
            pin = None
        gx, gy = self.gx, self.gy
        step = float(gx[1] - gx[0])
        w = np.zeros(X.shape, dtype=np.float32)
        gm = np.full(X.shape, 0.08, dtype=np.float32)
        for r in self.geo.get("roads", []):
            hw = r.get("highway")
            if hw not in self.ROAD_HALF:
                continue
            pts = r["line"]
            if not any(-650 < q[0] < 660 and -660 < q[1] < 800 for q in pts):
                continue
            rid = r["id"]
            pts,_ = split_route(rid,pts)
            if len(pts)<2:
                continue
            half = self.ROAD_HALF.get(hw, 4.0)
            blend = {"secondary": 14.0, "tertiary": 12.0, "residential": 12.0,
                     "service": 8.0, "living_street": 8.0, "unclassified": 8.0}.get(hw, 8.0)
            gmax = self.ROAD_GMAX.get(hw, 0.08)
            for ia in range(len(pts) - 1):
                ax, ay = pts[ia]; bx, by = pts[ia + 1]
                L = math.hypot(bx - ax, by - ay)
                if L < 0.1:
                    continue
                nseg = max(1, int(L / 6.0))
                for k in range(nseg):
                    t0, t1 = k / nseg, (k + 1) / nseg
                    sx0, sy0 = ax + (bx - ax) * t0, ay + (by - ay) * t0
                    sx1, sy1 = ax + (bx - ax) * t1, ay + (by - ay) * t1
                    R = half + blend
                    ix0 = max(0, int((min(sx0, sx1) - R - gx[0]) / step))
                    ix1 = min(len(gx) - 1, int((max(sx0, sx1) + R - gx[0]) / step) + 1)
                    iy0 = max(0, int((min(sy0, sy1) - R - gy[0]) / step))
                    iy1 = min(len(gy) - 1, int((max(sy0, sy1) + R - gy[0]) / step) + 1)
                    if ix0 > ix1 or iy0 > iy1:
                        continue
                    subX = X[iy0:iy1 + 1, ix0:ix1 + 1]
                    subY = Y[iy0:iy1 + 1, ix0:ix1 + 1]
                    dx, dy = sx1 - sx0, sy1 - sy0
                    l2 = dx * dx + dy * dy
                    if l2 < 1e-9:
                        continue
                    t = np.clip(((subX - sx0) * dx + (subY - sy0) * dy) / l2, 0.0, 1.0)
                    dist = np.hypot(subX - (sx0 + t * dx), subY - (sy0 + t * dy))
                    ww = np.clip((half + blend - dist) / blend, 0.0, 1.0)
                    ww = (ww * ww * (3 - 2 * ww)).astype(np.float32)
                    sel = ww > w[iy0:iy1 + 1, ix0:ix1 + 1]
                    if not sel.any():
                        continue
                    wsub = w[iy0:iy1 + 1, ix0:ix1 + 1]
                    wsub[sel] = ww[sel]
                    gsub = gm[iy0:iy1 + 1, ix0:ix1 + 1]
                    # core: strict class limit; outer blend band: up to 22% (cut/fill bank)
                    g_eff = np.where(ww >= 0.75, gmax, gmax + (0.22 - gmax) * (0.75 - ww) / 0.75)
                    gsub[sel] = np.minimum(gsub[sel], g_eff[sel])

        if float(w.max()) < 0.05:
            return h
        # box-blurred DEM inside the corridor footprint removes canopy/DEM spikes
        p3 = np.pad(h.astype(np.float64), 3, mode="edge")
        acc = np.zeros_like(h, dtype=np.float64)
        for dy in range(7):
            for dx in range(7):
                acc += p3[dy:dy + h.shape[0], dx:dx + h.shape[1]]
        hb = acc / 49.0
        mov = w > 0.02
        hc = np.where(mov, hb, h.astype(np.float64))
        if pin is not None:
            hc = np.where(pin, pin_h, hc)
        # gentle core smoothing
        for _ in range(8):
            p = np.pad(hc, 1, mode="edge")
            nb = (p[2:, 1:-1] + p[:-2, 1:-1] + p[1:-1, 2:] + p[1:-1, :-2] + 2.0 * hc) / 6.0
            hc = np.where(w > 0.45, nb, hc)
            if pin is not None:
                hc[pin] = pin_h[pin]
        # pair slope limit: strict class grade in core, up to 22% in cut/fill bank
        gme = np.where(w >= 0.75, gm, gm + (0.22 - gm) * (0.75 - w) / 0.75).astype(np.float64)
        sqrt2 = 1.41421356
        for _ in range(360):
            prev = hc.copy()
            for axis in (1, 0):
                for fwd in (True, False):
                    n = hc.shape[axis]
                    inds = range(1, n) if fwd else range(n - 2, -1, -1)
                    for i in inds:
                        j = i - 1 if fwd else i + 1
                        if axis == 1:
                            a, b = hc[:, j], hc[:, i]
                            ma, mb = mov[:, j], mov[:, i]
                            pa, pb = (pin[:, j], pin[:, i]) if pin is not None else (False, False)
                            lim = (gme[:, j] + gme[:, i]) * 0.5 * step
                        else:
                            a, b = hc[j, :], hc[i, :]
                            ma, mb = mov[j, :], mov[i, :]
                            pa, pb = (pin[j, :], pin[i, :]) if pin is not None else (False, False)
                            lim = (gme[j, :] + gme[i, :]) * 0.5 * step
                        if pin is not None:
                            ma = ma & ~pa
                            mb = mb & ~pb
                        d = b - a
                        e = (d - np.clip(d, -lim, lim)) * 0.5
                        both = mb & ma
                        b -= np.where(both, e * 0.5, np.where(mb, e, 0.0))
                        a += np.where(both, e * 0.5, np.where((~mb) & ma, e, 0.0))
            # R6: diagonal neighbours so slopes sampled obliquely do not exceed class limit
            for diag in (0, 1):
                for fwd in (True, False):
                    n = hc.shape[0]
                    inds = range(1, n) if fwd else range(n - 2, -1, -1)
                    for i in inds:
                        j = i - 1 if fwd else i + 1
                        if diag == 0:
                            a, b = hc[j, :-1], hc[i, 1:]
                            ma, mb = mov[j, :-1], mov[i, 1:]
                            pa, pb = (pin[j, :-1], pin[i, 1:]) if pin is not None else (False, False)
                            lim = (gme[j, :-1] + gme[i, 1:]) * 0.5 * step * sqrt2
                        else:
                            a, b = hc[j, 1:], hc[i, :-1]
                            ma, mb = mov[j, 1:], mov[i, :-1]
                            pa, pb = (pin[j, 1:], pin[i, :-1]) if pin is not None else (False, False)
                            lim = (gme[j, 1:] + gme[i, :-1]) * 0.5 * step * sqrt2
                        if pin is not None:
                            ma = ma & ~pa
                            mb = mb & ~pb
                        d = b - a
                        e = (d - np.clip(d, -lim, lim)) * 0.5
                        both = mb & ma
                        b -= np.where(both, e * 0.5, np.where(mb, e, 0.0))
                        a += np.where(both, e * 0.5, np.where((~mb) & ma, e, 0.0))
            if pin is not None:
                hc[pin] = pin_h[pin]
            change = float(np.abs(hc - prev).max())
            if change < 0.003:
                break
        self.grade_iterations = _ + 1
        self.grade_worst = change
        self.dbg_w, self.dbg_hc, self.dbg_gm, self.dbg_gmov = w, hc, gm, mov
        return (h * (1.0 - w) + hc * w).astype(np.float32)

    def _build_far(self):
        self.fx0, self.fx1, self.fstep = -2400.0, 2400.0, 60.0
        self.fy0, self.fy1 = -2100.0, 2700.0
        xs = np.arange(self.fx0, self.fx1 + 0.1, self.fstep, dtype=np.float32)
        ys = np.arange(self.fy0, self.fy1 + 0.1, self.fstep, dtype=np.float32)
        self.fgx, self.fgy = xs, ys
        X, Y = np.meshgrid(xs, ys)
        h = self._sample(self.dem13, Z13, X, Y, self.blur13).astype(np.float32)
        # sink farmost edge to a distant haze plain? keep DEM as-is
        self.far_h = h

    # ---- public elevation sampler ------------------------------------------
    def h(self, x, y):
        if self.nx0 <= x <= self.nx1 and self.ny0 <= y <= self.ny1:
            return self._grid_sample(self.near_h, self.gx, self.gy, x, y)
        v = self._grid_sample(self.far_h, self.fgx, self.fgy, x, y)
        # blend ring just outside near bbox for continuity (use fine DEM where possible)
        if -900 <= x <= 900 and -900 <= y <= 1000:
            return float(self.dem_at(x, y, True))
        return v

    @staticmethod
    def _grid_sample(h, xs, ys, x, y):
        fx = (x - xs[0]) / (xs[1] - xs[0])
        fy = (y - ys[0]) / (ys[1] - ys[0])
        fx = min(max(fx, 0.0), len(xs) - 1.001)
        fy = min(max(fy, 0.0), len(ys) - 1.001)
        ix, iy = int(fx), int(fy)
        tx, ty = fx - ix, fy - iy
        return float(h[iy, ix] * (1 - tx) * (1 - ty) + h[iy, ix + 1] * tx * (1 - ty) +
                     h[iy + 1, ix] * (1 - tx) * ty + h[iy + 1, ix + 1] * tx * ty)

    def min_h(self, pts):
        return min(self.h(p[0], p[1]) for p in pts)

    def water_level(self, name):
        for nm, wl in LAKE_LEVELS:
            if nm == name:
                return wl
        return None
