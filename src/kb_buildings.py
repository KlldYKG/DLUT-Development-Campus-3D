"""KB-Campus buildings v2 — parametric shells + landmark customs rebuilt from
2023-2026 official campus photographs.

Real appearance notes (docs/REFERENCES.md):
* teaching / info buildings: light grey-white aluminium panels, dark-blue ribbon
  glazing, blue glass curtain atrium, white steel roof trellis carrying red
  characters "大连理工大学软件学院";
* library: circular glass drum (slightly wider at top), white ring roof with
  radial ribs and raised elliptical skylight lantern, low flat SW wing;
* clock tower: slender white square shaft with glass strips, clocks, lantern & spire;
* gymnasium: beige stone walls, sweeping white roof, blue/white checker glass gable,
  fan-shaped grand steps, terracotta base;
* student culture centre: round 3-storey drum with white horizontal bands & flat ring roof;
* 7th student apartment: twin white 15-storey towers over a 2-storey beige podium;
* dorms / canteen: warm-white blocks, punched windows, flat roofs (no red tiles).
"""
import hashlib
import math
import random
from kb_common import (MeshBuilder, point_in_poly, poly_area, poly_centroid, offset_ring_normal,
                       fill_ring, ellipse_ring, bbox, dist_point_seg, box_between, add_sign_text,
                       cyl, disc, annulus, curved_roof_grid, icosphere, ring_shell, drum_band, curved_glass)

CAMPUS_NAMED = {
    232559611: "教学楼A区", 232559719: "综合楼", 357023723: "教学楼B区", 1422474849: "教学楼C区",
    1422474847: "信息楼", 1422474848: "图书馆", 1076344144: "体育馆", 1381473266: "学生文化中心",
    1381450451: "超大型三轴仪实验室", 375541048: "第六学生食堂", 375541049: "第七学生公寓",
    309375777: "第三学生公寓", 309375778: "第二学生公寓", 309375779: "第一学生公寓",
    309375780: "第四学生公寓", 309375781: "第五学生公寓", 375541046: "第六学生公寓",
    232559731: "北侧科研楼", 1422510304: "憩苑",
}


def _ccw(ring):
    r = list(ring)
    if len(r) > 3 and r[0] == r[-1]:
        r = r[:-1]
    if poly_area(r) < 0:
        return list(reversed(r))
    return r


def box_oriented(mb, cx, cy, ux, uy, hu, hn, z0, z1, mat, mat_top=None):
    """Axis-rotated box: centre (cx,cy), unit axis u=(ux,uy), half sizes hu (along u) / hn (normal)."""
    nx, ny = -uy, ux
    pts = [(-hu, -hn), (hu, -hn), (hu, hn), (-hu, hn)]
    vs = []
    for z in (z0, z1):
        for a, b in pts:
            vs.append((cx + ux * a + nx * b, cy + uy * a + ny * b, z))
    fs = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)]
    off = len(mb.verts)
    mb.verts.extend(vs)
    m = mb.mat_index(mat)
    mt = mb.mat_index(mat_top) if mat_top is not None else m
    for i, f in enumerate(fs):
        mb.faces.append(tuple(off + k for k in f))
        mb.face_mat.append(mt if i == 4 else m)
        mb.smooth.append(False)


def plinth(mb, ring, base_z, mat, mat_side, off=1.8, thick=0.28):
    r = _ccw(ring)
    r_out = offset_ring_normal(r, off) if off else r
    n = len(r_out)
    for i in range(n):
        a, b = r_out[i], r_out[(i + 1) % n]
        vs = [(a[0], a[1], base_z - 2.4), (b[0], b[1], base_z - 2.4),
              (b[0], b[1], base_z + thick), (a[0], a[1], base_z + thick)]
        mb.add(vs, [(0, 1, 2, 3)], mat_side)
    c = poly_centroid(r_out)
    verts = [(c[0], c[1], base_z + thick)] + [(p[0], p[1], base_z + thick) for p in r_out]
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    mb.add(verts, faces, mat)


def slab(mb, pts, z, mat, thick=0.0):
    c = poly_centroid(pts)
    verts = [(c[0], c[1], z)] + [(p[0], p[1], z) for p in pts]
    n = len(pts)
    mb.add(verts, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], mat)
    if thick > 0:
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            vs = [(a[0], a[1], z - thick), (b[0], b[1], z - thick), (b[0], b[1], z), (a[0], a[1], z)]
            mb.add(vs, [(0, 1, 2, 3)], mat)


def ellipse_band(mb, cx, cy, ax, ay, z0, z1, mat, n=48, smooth=True, ax1=None, ay1=None):
    if ax1 is None:
        ax1, ay1 = ax, ay
    r0 = ellipse_ring(cx, cy, ax, ay, n)
    r1 = ellipse_ring(cx, cy, ax1, ay1, n)
    vs = [(p[0], p[1], z0) for p in r0] + [(p[0], p[1], z1) for p in r1]
    fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mb.add(vs, fs, mat, smooth=smooth)


# ===========================================================================
# generic parametric building
# ===========================================================================
def generic_building(col, mats, key, ring, base_z, floors, fh, wall, trim, roof,
                     glass=None, bay=3.6, style="punched", win_ratio=0.62, ground_win=0.74,
                     balconies=False, entrance=True, roof_details=True, name=None,
                     roof_overhang=0.0, pergola_frac=0.0, pergola_h=2.4,
                     corner_piers=False, vertical_fins=False, sign=None,
                     base_band=None, roof_parapet=0.78, bands=True, inside_pier=0.0,
                     side_piers_every=0):
    from kb_dorm_facades import ENTRY_NORMAL, dorm_bays
    dorm_role = str(key) in ENTRY_NORMAL or str(key).startswith("dorm7_t")
    glass = glass or mats["glass"]
    mb = MeshBuilder(key)
    r = _ccw(ring)
    n = len(r)
    bottom = base_z - 2.4
    wall_top = base_z + floors * fh
    top_p = wall_top + roof_parapet
    x0, y0, x1, y1 = bbox(r)
    c = poly_centroid(r)

    def nrm(p, q):
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy) or 1.0
        return dy / L, -dx / L, dx / L, dy / L, L

    def teaching_join(p, q):
        x=(p[0]+q[0])/2
        y=(p[1]+q[1])/2
        if str(key)=="232559611":
            return (abs(x-16.15)<.22 and y>80) or (abs(y-80.4)<.22 and x>117)
        if str(key)=="357023723":
            return abs(x-16.15)<.22 and y>80
        return str(key)=="1422474849" and abs(y-80.35)<.22 and x>117

    joined_edges={i for i in range(n) if teaching_join(r[i],r[(i+1)%n])}
    joined_vertices=joined_edges | {(i+1)%n for i in joined_edges}

    # ---- walls & openings --------------------------------------------------
    for i in range(n):
        p, q = r[i], r[(i + 1) % n]
        nx, ny, ux, uy, L = nrm(p, q)
        if L < 0.5:
            continue
        vs = [(p[0], p[1], bottom), (q[0], q[1], bottom), (q[0], q[1], top_p), (p[0], p[1], top_p)]
        mb.add(vs, [(0, 1, 2, 3)], wall)
        if i in joined_edges:
            # The lower join stays flush. A's upper west windows are above B's roof.
            if str(key)=="232559611" and max(p[0],q[0])<17:
                from kb_facades import teaching_windows
                teaching_windows(mb,mats,str(key),p,q,(ux,uy),(nx,ny),L,
                                 base_z+3*fh,fh,floors-3,False)
            continue
        bay_n = max(1, int(round(L / bay)))
        bw = L / bay_n
        teaching = str(key) in ("232559611","357023723","1422474849")
        curved_end = str(key)=="1422474849" and max(p[1],q[1]) < -25
        if dorm_role:
            dorm_bays(mb,mats,str(key),p,(ux,uy),(nx,ny),L,base_z,fh,floors,bay_n)
        elif teaching and not (str(key)=="1422474849" and min(p[1],q[1])>79):
            from kb_facades import teaching_windows
            teaching_windows(mb,mats,str(key),p,q,(ux,uy),(nx,ny),L,base_z,fh,floors,curved_end)
        elif style == "ribbon":
            # continuous dark-blue glazing band on each floor
            for f in range(floors):
                if f == 0:
                    z1 = base_z + 0.62
                    z2 = base_z + fh - 0.62
                    marg = 0.55
                else:
                    z1 = base_z + f * fh + 0.98
                    z2 = base_z + (f + 1) * fh - 0.66
                    marg = 0.42
                if z2 - z1 < 0.7:
                    continue
                a0 = (p[0] + ux * marg + nx * 0.07, p[1] + uy * marg + ny * 0.07)
                a1 = (p[0] + ux * (L - marg) + nx * 0.07, p[1] + uy * (L - marg) + ny * 0.07)
                mb.add([(a0[0], a0[1], z1), (a1[0], a1[1], z1), (a1[0], a1[1], z2), (a0[0], a0[1], z2)],
                       [(0, 1, 2, 3)], glass)
                # vertical mullions
                for k in range(bay_n + 1):
                    s = marg + (L - 2 * marg) * k / bay_n
                    px, py = p[0] + ux * s + nx * 0.11, p[1] + uy * s + ny * 0.11
                    mb.box(px, py, z1 - 0.04, 0.11, 0.11, z2 - z1 + 0.08, trim, rot_z=math.atan2(uy, ux))
                if str(key)=="232559719" and ny < -.43:
                    zbar=z1+(z2-z1)*.73
                    mb.box((a0[0]+a1[0])/2+nx*.075,(a0[1]+a1[1])/2+ny*.075,
                           zbar,L-2*marg,.09,.075,mats["metallic_white"],rot_z=math.atan2(uy,ux))
                # thin sill under window band
                a0 = (p[0] + nx * 0.10, p[1] + ny * 0.10)
                a1 = (q[0] + nx * 0.10, q[1] + ny * 0.10)
                mb.add([(a0[0], a0[1], z1 - 0.10), (a1[0], a1[1], z1 - 0.10),
                        (a1[0], a1[1], z1 + 0.04), (a0[0], a0[1], z1 + 0.04)], [(0, 1, 2, 3)], trim)
        else:  # punched windows
            for f in range(floors):
                if f == 0:
                    z1, z2, wr = base_z + 0.55, base_z + fh - 0.55, ground_win
                else:
                    z1 = base_z + f * fh + 0.92
                    z2 = base_z + (f + 1) * fh - 0.62
                    wr = win_ratio
                if z2 - z1 < 0.6:
                    continue
                ww = bw * wr
                mg = (bw - ww) / 2
                for k in range(bay_n):
                    s0 = k * bw + mg
                    s1 = s0 + ww
                    gp = (p[0] + ux * s0 + nx * 0.08, p[1] + uy * s0 + ny * 0.08)
                    gq = (p[0] + ux * s1 + nx * 0.08, p[1] + uy * s1 + ny * 0.08)
                    mb.add([(gp[0], gp[1], z1), (gq[0], gq[1], z1),
                            (gq[0], gq[1], z2), (gp[0], gp[1], z2)], [(0, 1, 2, 3)], glass)
                    # white frame sill
                    mb.add([(gp[0], gp[1], z1 - 0.07), (gq[0], gq[1], z1 - 0.07),
                            (gq[0], gq[1], z1 + 0.015), (gp[0], gp[1], z1 + 0.015)], [(0, 1, 2, 3)], trim)
            # spandrel bands at floor lines (subtle)
            for f in range(1, floors):
                zc = base_z + f * fh
                mb.add([(p[0] + nx * 0.09, p[1] + ny * 0.09, zc - 0.10),
                        (q[0] + nx * 0.09, q[1] + ny * 0.09, zc - 0.10),
                        (q[0] + nx * 0.09, q[1] + ny * 0.09, zc + 0.10),
                        (p[0] + nx * 0.09, p[1] + ny * 0.09, zc + 0.10)], [(0, 1, 2, 3)], trim)

        # floor bands for ribbon; cornice for all
        if bands:
            for f in range(1, floors):
                zc = base_z + f * fh
                mb.add([(p[0] + nx * 0.12, p[1] + ny * 0.12, zc - 0.15),
                        (q[0] + nx * 0.12, q[1] + ny * 0.12, zc - 0.15),
                        (q[0] + nx * 0.12, q[1] + ny * 0.12, zc + 0.15),
                        (p[0] + nx * 0.12, p[1] + ny * 0.12, zc + 0.15)], [(0, 1, 2, 3)], trim)
        zc = wall_top
        mb.add([(p[0] + nx * 0.16, p[1] + ny * 0.16, zc - 0.26),
                (q[0] + nx * 0.16, q[1] + ny * 0.16, zc - 0.26),
                (q[0] + nx * 0.16, q[1] + ny * 0.16, zc + 0.12),
                (p[0] + nx * 0.16, p[1] + ny * 0.16, zc + 0.12)], [(0, 1, 2, 3)], trim)
        if vertical_fins:
            for k in range(0, bay_n + 1, 2):
                s = L * k / bay_n
                px, py = p[0] + ux * s + nx * 0.20, p[1] + uy * s + ny * 0.20
                mb.box(px, py, base_z + 0.3, 0.22, 0.30, wall_top - base_z - 0.5, trim, rot_z=math.atan2(uy, ux))
        if side_piers_every and L > 18:
            np_ = max(1, int(L / side_piers_every))
            for k in range(1, np_):
                s = L * k / np_
                px, py = p[0] + ux * s + nx * 0.14, p[1] + uy * s + ny * 0.14
                mb.box(px, py, base_z, 0.55, 0.32, wall_top + roof_parapet - base_z, trim, rot_z=math.atan2(uy, ux))

    # stone base band
    if base_band is not None:
        for i in range(n):
            p, q = r[i], r[(i + 1) % n]
            nx, ny, ux, uy, L = nrm(p, q)
            hb = base_band[1]
            mb.add([(p[0] + nx * 0.05, p[1] + ny * 0.05, base_z - 0.6),
                    (q[0] + nx * 0.05, q[1] + ny * 0.05, base_z - 0.6),
                    (q[0] + nx * 0.05, q[1] + ny * 0.05, base_z + hb),
                    (p[0] + nx * 0.05, p[1] + ny * 0.05, base_z + hb)], [(0, 1, 2, 3)], base_band[0])

    # corner piers
    if corner_piers:
        for i in range(n):
            if i in joined_vertices:
                continue
            p, q = r[i], r[(i + 1) % n]
            _, _, ux, uy, _ = nrm(p, q)
            mb.box(p[0], p[1], base_z, 0.62, 0.62, wall_top + roof_parapet - base_z + 0.18, trim, rot_z=math.atan2(uy, ux))

    # ---- roof --------------------------------------------------------------
    top_z = wall_top + roof_parapet - 0.16
    if roof_parapet > 0:
        for i in range(n):
            if i in joined_edges:
                continue
            p, q = r[i], r[(i + 1) % n]
            nx, ny, _, _, _ = nrm(p, q)
            mb.add([(p[0] + nx * 0.18, p[1] + ny * 0.18, top_p),
                    (q[0] + nx * 0.18, q[1] + ny * 0.18, top_p),
                    (q[0], q[1], top_p), (p[0], p[1], top_p)], [(0, 1, 2, 3)], trim)
    def roof_surface(points,height,material,thickness=0):
        if not joined_edges:
            slab(mb,points,height,material,thick=thickness)
            return
        from mathutils import Vector
        from mathutils.geometry import tessellate_polygon
        polygon=[Vector((x,y,height)) for x,y in points]
        for triangle in tessellate_polygon([polygon]):
            # Blender versions return either source indices or source vectors.
            coords=[tuple(polygon[v] if isinstance(v,int) else v) for v in triangle]
            mb.add(coords,[(0,1,2)],material)
        if thickness:
            for i,(x,y) in enumerate(points):
                if i in joined_edges:
                    continue
                qx,qy=points[(i+1)%len(points)]
                mb.add([(x,y,height),(qx,qy,height),(qx,qy,height-thickness),
                        (x,y,height-thickness)],[(0,1,2,3)],material)
    roof_surface(r,top_z,roof)
    if roof_overhang > 0:
        ro = offset_ring_normal(r, roof_overhang)
        ro = [r[i] if i in joined_vertices else point for i,point in enumerate(ro)]
        zr = top_p + 0.06
        _ov_mat = roof if roof in (mats["roof_grey_dark"],mats["roof_red"]) else mats["roof_white"]
        roof_surface(ro,zr,_ov_mat,thickness=.34)
        # fascia white edge
        for i in range(n):
            if i in joined_edges:
                continue
            p, q = ro[i], ro[(i + 1) % n]
            nx, ny, _, _, _ = nrm(p, q)
            mb.add([(p[0] + nx * 0.02, p[1] + ny * 0.02, zr - 0.36),
                    (q[0] + nx * 0.02, q[1] + ny * 0.02, zr - 0.36),
                    (q[0] + nx * 0.02, q[1] + ny * 0.02, zr + 0.06),
                    (p[0] + nx * 0.02, p[1] + ny * 0.02, zr + 0.06)], [(0, 1, 2, 3)], mats["frame_white"])
    # roof equipment
    if roof_details:
        zr = top_z + (0.36 if roof_overhang > 0 else 0.0)
        rng = random.Random(hashlib.sha256(str(key).encode("utf8")).digest())
        placed = []
        tries = 0
        while len(placed) < 3 and tries < 40:
            tries += 1
            fx, fy = rng.uniform(0.2, 0.8), rng.uniform(0.2, 0.8)
            px, py = x0 + fx * (x1 - x0), y0 + fy * (y1 - y0)
            if not point_in_poly(px, py, r):
                continue
            if any(math.hypot(px - qx, py - qy) < 9 for qx, qy in placed):
                continue
            placed.append((px, py))
            sx, sy, sz = rng.uniform(3.5, 7), rng.uniform(2.5, 5), rng.uniform(0.9, 2.2)
            mb.box(px, py, zr, sx, sy, sz, mats["metal_grey"])
        if point_in_poly(c[0], c[1], r) and (x1 - x0) * (y1 - y0) > 700:
            mb.box(c[0], c[1], zr, 6.0, 4.6, 2.6, wall)
            mb.box(c[0], c[1], zr + 2.6, 6.8, 5.4, 0.20, roof)
    # steel pergola / trellis with optional roof sign
    if pergola_frac > 0:
        zr = top_p + 0.06
        xe = x0 + (x1 - x0) * pergola_frac
        for yy in (y0 + 1.3, (y0 + y1) / 2, y1 - 1.3):
            mb.box((x0 + xe) / 2, yy, zr + pergola_h, xe - x0 + 2.0, 0.20, 0.26, mats["steel_white"])
        nn = max(3, int((xe - x0) / 2.2))
        for k in range(nn + 1):
            xx = x0 + (xe - x0) * k / nn
            mb.box(xx, (y0 + y1) / 2, zr + pergola_h + 0.12, 0.15, y1 - y0 + 2.8, 0.20, mats["steel_white"])
        for k in range(4):
            xx = x0 + (xe - x0) * k / 3
            for yy in (y0 + 0.5, y1 - 0.5):
                mb.box(xx, yy, zr, 0.24, 0.24, pergola_h + 0.2, mats["steel_white"])
    if sign:
        text, size, mat, zoff = sign[:4]
        add_sign_text(col, f"{key} · 屋顶校名", text, ((x0 + x1) / 2 + (sign[4] if len(sign) > 4 else 0.0), y0 - 0.45, top_p + zoff),
                      (math.pi / 2, 0, 0), size, mat, extrude=0.16, spacing=1.06)

    # balconies
    if balconies:
        for i in range(n):
            p, q = r[i], r[(i + 1) % n]
            nx, ny, ux, uy, L = nrm(p, q)
            if ny > -0.55 or L < 8:
                continue
            bay_n = max(1, int(round(L / 3.9)))
            bw = L / bay_n
            dep = 0.92
            for f in range(1, floors):
                zf = base_z + f * fh
                for k in range(bay_n):
                    s0 = k * bw + 0.18
                    s1 = (k + 1) * bw - 0.18
                    a = (p[0] + ux * s0, p[1] + uy * s0)
                    b = (p[0] + ux * s1, p[1] + uy * s1)
                    mb.add([(a[0], a[1], zf), (b[0], b[1], zf),
                            (b[0] + nx * dep, b[1] + ny * dep, zf),
                            (a[0] + nx * dep, a[1] + ny * dep, zf)], [(0, 1, 2, 3), (3, 2, 1, 0)], trim)
                    mb.add([(a[0] + nx * dep, a[1] + ny * dep, zf + 0.82),
                            (b[0] + nx * dep, b[1] + ny * dep, zf + 0.82),
                            (b[0] + nx * dep, b[1] + ny * dep, zf + 0.99),
                            (a[0] + nx * dep, a[1] + ny * dep, zf + 0.99)], [(0, 1, 2, 3)], trim)
                    mb.box((a[0] + b[0]) / 2 + nx * dep, (a[1] + b[1]) / 2 + ny * dep, zf + 0.05, 0.10, 0.10, 0.78, trim)

    # entrance (south-most suitable edge)
    projection = {"309375780":0.22,"309375777":0.42,"1422474849":0.23}.get(str(key),.62 if dorm_role else 1.0)
    if entrance:
        best = None
        for i in range(n):
            p, q = r[i], r[(i + 1) % n]
            nx, ny, ux, uy, L = nrm(p, q)
            mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
            hint=ENTRY_NORMAL.get(str(key))
            score=ny if hint is None else -(nx*hint[0]+ny*hint[1])
            if score < -.35 and L > (6.0 if str(key)=="1422474849" else 10.0):
                rank=my if hint is None else -L
                if best is None or rank < best[0]:
                    best = (rank, my, mx, p, q, nx, ny, ux, uy, L)
        if best is not None:
            _, my, mx, p, q, nx, ny, ux, uy, L = best
            ng = min(5.8 if dorm_role else 11.0, L * 0.38)
            ch = 3.2 if floors > 1 else 2.7
            # North door on the uphill side faces Q06 at the upper landing.
            if str(key) == "309375780":
                base_z = 54.48
            # canopy slab
            zc = base_z + ch
            mb.add([(mx - ux * ng / 2, my - uy * ng / 2, zc), (mx + ux * ng / 2, my + uy * ng / 2, zc),
                    (mx + ux * ng / 2 + nx * (3.4*projection), my + uy * ng / 2 + ny * (3.4*projection), zc - 0.22),
                    (mx - ux * ng / 2 + nx * (3.4*projection), my - uy * ng / 2 + ny * (3.4*projection), zc - 0.22)], [(0, 1, 2, 3)], mats["frame_white"])
            mb.add([(mx - ux * ng / 2 + nx * (3.4*projection), my - uy * ng / 2 + ny * (3.4*projection), zc - 0.50),
                    (mx + ux * ng / 2 + nx * (3.4*projection), my + uy * ng / 2 + ny * (3.4*projection), zc - 0.50),
                    (mx + ux * ng / 2 + nx * (3.4*projection), my + uy * ng / 2 + ny * (3.4*projection), zc - 0.22),
                    (mx - ux * ng / 2 + nx * (3.4*projection), my - uy * ng / 2 + ny * (3.4*projection), zc - 0.22)], [(0, 1, 2, 3)], mats["frame_white"])
            for s in (-1, 1):
                cx2 = mx + ux * s * (ng / 2 - 0.6) + nx * (3.0*projection)
                cy2 = my + uy * s * (ng / 2 - 0.6) + ny * (3.0*projection)
                mb.box(cx2, cy2, base_z, 0.42, 0.42, ch - 0.2, mats["frame_white"])
            if dorm_role or str(key) in ("232559611","357023723","1422474849","1422474847","232559719"):
                from kb_facades import glazed_entry
                glazed_entry(mb,mats,(mx,my),(ux,uy),(nx,ny),base_z,min(4.8,L*.72),2.65,0.22)
            # glass door panel
            mb.add([(mx - ux * 2.5 + nx * 0.10, my - uy * 2.5 + ny * 0.10, base_z + 0.05),
                    (mx + ux * 2.5 + nx * 0.10, my + uy * 2.5 + ny * 0.10, base_z + 0.05),
                    (mx + ux * 2.5 + nx * 0.10, my + uy * 2.5 + ny * 0.10, base_z + ch - 0.25),
                    (mx - ux * 2.5 + nx * 0.10, my - uy * 2.5 + ny * 0.10, base_z + ch - 0.25)],
                   [(0, 1, 2, 3)], mats["glass_dark"])
            ang = math.atan2(uy, ux)
            for k in range(3):
                box_oriented(mb, mx + nx * ((0.55 + k * 0.85)*projection), my + ny * ((0.55 + k * 0.85)*projection), ux, uy,
                             ng / 2 + 0.5 + 0.25 * k, 0.46 * projection, base_z - 0.66 + k * 0.17, base_z - 0.40 + k * 0.17,
                             mats["granite_light"])
    return mb.build(col, name=name)


# ===========================================================================
# Landmark 1: 信息楼 / 软件学院教学主楼
# ===========================================================================
def build_info_building(terrain, geo, mats, col):
    b = [x for x in geo["buildings"] if x["id"] == 1422474847][0]
    ring = b["ring"]
    r = _ccw(ring)
    base_z = terrain.min_h(ring) + 0.32
    mb = MeshBuilder("信息楼")
    # plinth
    plinth(mb, r, base_z, mats["paving_warm"], mats["wall_stone"], off=2.2, thick=0.24)
    ob_pl = mb.build(col, name="信息楼 · 台基")
    ob = generic_building(col, mats, "1422474847", ring, base_z, 4, 4.15,
                          mats["wall_panel"], mats["trim_white"], mats["roof_lightgrey"],
                          glass=mats["glass_ribbon"], bay=4.2, style="ribbon",
                          roof_details=True, roof_overhang=0.65, corner_piers=True,
                          pergola_frac=0.72, pergola_h=2.45,
                          sign=("大连理工大学软件学院", 2.35, mats["red_letter"], 3.62, -4.0),
                          entrance=True, side_piers_every=21.0, name="信息楼 · 软件学院教学主楼")
    # attach extra details on a second mesh: central blue glass curtain atrium on south facade
    mb2 = MeshBuilder("信息楼立面细节")
    # find the south edge of the polygon (largest length with outward normal pointing south)
    best = None
    for i in range(len(r)):
        p, q = r[i], r[(i + 1) % len(r)]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        nx, ny = (q[1] - p[1]) / L, -(q[0] - p[0]) / L
        if ny < -0.3 and (best is None or L > best[0]):
            best = (L, p, q, nx, ny)
    L, p, q, nx, ny = best
    ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
    wall_top = base_z + 4 * 4.15
    # central curtain wall width 31 m centred on edge
    s_c = L * 0.52
    w_c = 31.0
    s0, s1 = s_c - w_c / 2, s_c + w_c / 2
    a0 = (p[0] + ux * s0 + nx * 0.30, p[1] + uy * s0 + ny * 0.30)
    a1 = (p[0] + ux * s1 + nx * 0.30, p[1] + uy * s1 + ny * 0.30)
    z1, z2 = base_z + 0.35, wall_top - 0.55
    mb2.add([(a0[0], a0[1], z1), (a1[0], a1[1], z1), (a1[0], a1[1], z2), (a0[0], a0[1], z2)], [(0, 1, 2, 3)], mats["glass_blue"])
    from kb_facades import glazed_entry
    for shift in (-4.1,4.1):
        centre=((a0[0]+a1[0])/2+ux*shift,(a0[1]+a1[1])/2+uy*shift)
        glazed_entry(mb2,mats,centre,(ux,uy),(nx,ny),base_z,3.9,2.85,0.58)
    # white mullion grid on atrium
    cols_n, rows_n = 16, 8
    ang = math.atan2(uy, ux)
    for k in range(cols_n + 1):
        s = s0 + (s1 - s0) * k / cols_n
        px, py = p[0] + ux * s + nx * 0.40, p[1] + uy * s + ny * 0.40
        mb2.box(px, py, z1, 0.20, 0.26, z2 - z1, mats["frame_white"], rot_z=ang)
    for k in range(rows_n + 1):
        zz = z1 + (z2 - z1) * k / rows_n
        cx2, cy2 = (a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2
        box_oriented(mb2, cx2, cy2, ux, uy, w_c / 2, 0.22, zz - 0.09, zz + 0.09, mats["frame_white"])
    # vertical light-grey frame strips flanking atrium
    for s in (s0 - 0.75, s1 + 0.75):
        px, py = p[0] + ux * s + nx * 0.32, p[1] + uy * s + ny * 0.32
        mb2.box(px, py, base_z, 0.85, 0.46, wall_top - base_z, mats["trim_white"], rot_z=ang)
    # top fascia band over curtain
    box_oriented(mb2, (a0[0] + a1[0]) / 2, (a0[1] + a1[1]) / 2, ux, uy, w_c / 2 + 0.9, 0.46, wall_top - 0.55, wall_top + 0.08, mats["trim_white"])
    # wide entry steps in front of atrium
    mbz = terrain.h((a0[0] + a1[0]) / 2 + nx * 5, (a0[1] + a1[1]) / 2 + ny * 5)
    for k in range(5):
        box_oriented(mb2, (a0[0] + a1[0]) / 2 + nx * (1.2 + k * 0.62), (a0[1] + a1[1]) / 2 + ny * (1.2 + k * 0.62),
                     ux, uy, w_c / 2 + 2.2 + 0.3 * k, 0.34, mbz - 0.2 - k * 0.05, base_z - 0.05 - k * 0.14, mats["granite_light"])
    # door frame & glazing at ground
    mb2.box((a0[0] + a1[0]) / 2 + nx * 0.42, (a0[1] + a1[1]) / 2 + ny * 0.42, base_z + 0.05, w_c * 0.55, 0.14, 3.1, mats["glass_dark"], rot_z=ang)
    ob2 = mb2.build(col, name="信息楼 · 蓝玻璃中庭与台阶")
    return [ob_pl, ob, ob2]


# ===========================================================================
# Landmark 2: circular glass library drum (+ SW flat-roof wing) & 钟楼
# ===========================================================================
def build_library(terrain, geo, mats, col):
    zm = terrain.h
    cx, cy = 90.0, -311.0
    R0, R1 = 38.6, 43.6
    N = 64
    base_z = zm(cx, cy) + 0.22
    mb = MeshBuilder("图书馆")
    # Restrict the modeled base to the glass drum. The former full rings
    # extended into the mapped east drive and west walking route.
    disc(mb,cx,cy,base_z-0.10,39.6,mats["plaza"],n=N)
    cyl(mb,cx,cy,base_z-9.0,base_z-0.10,39.6,39.6,mats["wall_stone"],n=N)
    annulus(mb,cx,cy,base_z-0.10,38.65,39.6,mats["granite_light"],n=N)
    floors, fh = 4, 4.45
    # glass drum, slightly wider at top
    for f in range(4):
        ta, tb = f / 4.0, (f + 1) / 4.0
        rl = R0 + (R1 - R0) * ta
        rh = R0 + (R1 - R0) * tb
        zl, zh = base_z + f * fh, base_z + (f + 1) * fh
        ellipse_band(mb, cx, cy, rl, rl, zl, zh, mats["glass_blue"], n=N, ax1=rh, ay1=rh)
        # dark spandrel line at floor division + white horizontal band
        annulus(mb, cx, cy, zh - 0.14, rh - 0.02, rh + 0.36, mats["frame_white"], n=N)
        annulus(mb, cx, cy, zh - 0.62, rh + 0.3, rh + 0.36, mats["frame_white"], n=N)
        # vertical mullions
        for i in range(N):
            a = 2 * math.pi * i / N
            px, py = cx + math.cos(a) * (rh + 0.16), cy + math.sin(a) * (rh + 0.16)
            mb.box(px, py, zl, 0.20, 0.26, zh - zl, mats["frame_white"], rot_z=a)
    # entrance portal south (facing 信息楼 lawn axis)
    ey = cy - R0 - 0.3
    ez = base_z
    mb.box(cx, ey - 4.2, ez + 4.3, 13.0, 9.0, 0.45, mats["frame_white"])
    mb.box(cx, ey - 4.2, ez + 3.95, 12.2, 8.4, 0.16, mats["metallic_white"])
    for sx in (cx - 5.6, cx + 5.6):
        mb.box(sx, ey - 7.8, ez - 0.2, 0.5, 0.5, 4.6, mats["frame_white"])
    mb.box(cx, ey - 0.1, ez + 0.05, 9.5, 0.45, 3.7, mats["glass_dark"])
    for k in range(6):
        mb.box(cx, ey - 8.8 - k * 0.85, ez - 0.18 - k * 0.13, 13.8 + 0.5 * k, 0.94, 0.28, mats["granite_light"])
    from kb_facades import glazed_entry
    glazed_entry(mb,mats,(cx,ey),(1,0),(0,-1),ez,8.8,3.55,0.37)
    # Full-height light ribs align with the broad divisions in the facade photo.
    for i in range(16):
        angle=2*math.pi*i/16
        co,si=math.cos(angle),math.sin(angle)
        box_between(mb,(co*(R0+.34)+cx,si*(R0+.34)+cy,base_z),
                    (co*(R1+.51)+cx,si*(R1+.51)+cy,base_z+4*fh),
                    .29,.40,mats["metallic_white"])
    # big white ring roof with radial ribs
    roof_z = base_z + 4 * fh + 0.30
    R_out, R_in = 47.7, 23.5
    annulus(mb, cx, cy, roof_z, R_in, R_out, mats["roof_white"], n=N)
    # outer fascia (thick white rim)
    cyl(mb, cx, cy, roof_z - .28, roof_z, R_out, R_out, mats["frame_white"], n=N, smooth=True)
    for i in range(32):
        angle = 2*math.pi*i/32
        co,si=math.cos(angle),math.sin(angle)
        box_between(mb,(cx+co*(R1+.2),cy+si*(R1+.2),roof_z-1.05),
                    (cx+co*(R_out-.22),cy+si*(R_out-.22),roof_z-.20),
                    .19,.23,mats["frame_white"])
    annulus(mb, cx, cy, roof_z - 0.02, R_out - 0.3, R_out, mats["frame_white"], n=N)
    annulus(mb, cx, cy, roof_z - 0.95, R_out - 0.1, R_out + 0.9, mats["frame_white"], n=N)
    # radial ribs on roof ring
    for i in range(36):
        a = 2 * math.pi * i / 36
        rmid = (R_in + R_out) / 2
        px, py = cx + math.cos(a) * rmid, cy + math.sin(a) * rmid
        mb.box(px, py, roof_z + 0.02, R_out - R_in - 1.0, 0.34, 0.16, mats["frame_white"], rot_z=a)
    # inner ring upstand & raised elliptical skylight lantern
    cyl(mb, cx, cy, roof_z, roof_z + 0.55, R_in + 0.3, R_in + 0.3, mats["frame_white"], n=N)
    annulus(mb, cx, cy, roof_z + 0.55, R_in - 0.5, R_in + 0.3, mats["roof_white"], n=N)
    # elliptical lantern (long axis N-S like real top view)
    ax_l, ay_l = 21.0, 14.5
    ellipse_band(mb, cx, cy, ax_l, ay_l, roof_z + 0.3, roof_z + 2.55, mats["glass_clear"], n=48)
    # lantern white fins + top ring
    for i in range(24):
        a = 2 * math.pi * i / 24
        px, py = cx + math.cos(a) * (ax_l + 0.2), cy + math.sin(a) * (ay_l + 0.2)
        mb.box(px, py, roof_z + 0.3, 0.22, 0.24, 2.25, mats["frame_white"], rot_z=a)
    ring_l = ellipse_ring(cx, cy, ax_l + 0.55, ay_l + 0.55, 48)
    ring_i = ellipse_ring(cx, cy, ax_l - 0.35, ay_l - 0.35, 48)
    vs = [(a[0], a[1], roof_z + 2.55) for a in ring_i] + [(a[0], a[1], roof_z + 2.55) for a in ring_l]
    mb.add(vs, [(i, (i + 1) % 48, 48 + (i + 1) % 48, 48 + i) for i in range(48)], mats["frame_white"])
    vs2 = [(a[0], a[1], roof_z + 2.55) for a in ring_l] + [(a[0], a[1], roof_z + 3.15) for a in ring_l]
    mb.add(vs2, [(i, (i + 1) % 48, 48 + (i + 1) % 48, 48 + i) for i in range(48)], mats["frame_white"])
    ring_top = ellipse_ring(cx, cy, ax_l - 1.6, ay_l - 1.6, 48)
    slab(mb, ring_top, roof_z + 2.82, mats["glass_dome"], thick=0.0)
    # small cap ring on lantern centre
    annulus(mb, cx, cy, roof_z + 2.86, 3.0, 4.4, mats["roof_white"], n=24)
    disc(mb, cx, cy, roof_z + 2.90, 3.0, mats["glass_dome"], n=24)

    # ---- attached SW flat-roof wing (from OSM library footprint southern part) ----
    wing = [(52.0, -404.1), (87.0, -404.1), (87.0, -358.0), (56.0, -360.0)]
    wr = _ccw(wing)
    wz = terrain.min_h(wr) + 0.28
    for i in range(len(wr)):
        p, q = wr[i], wr[(i + 1) % len(wr)]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        nx, ny = uy, -ux
        mb.add([(p[0], p[1], wz - 2.2), (q[0], q[1], wz - 2.2), (q[0], q[1], wz + 9.4), (p[0], p[1], wz + 9.4)], [(0, 1, 2, 3)], mats["wall_panel_white"])
        # ribbon glass bands 2F
        for f in range(2):
            z1 = wz + f * 4.4 + 1.1
            z2 = z1 + 2.5
            mb.add([(p[0] + nx * 0.08 + ux * 0.6, p[1] + ny * 0.08 + uy * 0.6, z1),
                    (q[0] + nx * 0.08 - ux * 0.6, q[1] + ny * 0.08 - uy * 0.6, z1),
                    (q[0] + nx * 0.08 - ux * 0.6, q[1] + ny * 0.08 - uy * 0.6, z2),
                    (p[0] + nx * 0.08 + ux * 0.6, p[1] + ny * 0.08 + uy * 0.6, z2)], [(0, 1, 2, 3)], mats["glass_ribbon"])
        mb.add([(p[0] + nx * 0.14, p[1] + ny * 0.14, wz + 9.2), (q[0] + nx * 0.14, q[1] + ny * 0.14, wz + 9.2),
                (q[0] + nx * 0.14, q[1] + ny * 0.14, wz + 9.85), (p[0] + nx * 0.14, p[1] + ny * 0.14, wz + 9.85)], [(0, 1, 2, 3)], mats["frame_white"])
    ro_w = offset_ring_normal(wr, 0.45)
    slab(mb, ro_w, wz + 9.75, mats["roof_white"], thick=0.4)
    # roof skylight strips on wing
    for k in range(3):
        xx = 58.0 + k * 10.0
        mb.box(xx, -383.0, wz + 9.78, 4.6, 34.0, 0.42, mats["glass_blue"])
        mb.box(xx, -383.0, wz + 9.76, 5.4, 36.0, 0.20, mats["frame_white"])
    # glass link between wing north edge & drum
    mb.box(72.0, -357.0, wz - 0.1, 22.0, 8.0, 7.6, mats["glass_blue"])
    mb.box(72.0, -357.0, wz + 7.5, 23.6, 9.4, 0.5, mats["frame_white"])
    plinth(mb, wr, wz, mats["paving_warm"], mats["wall_stone"], off=1.8, thick=0.2)
    ob = mb.build(col, name="图书馆 · 圆形玻璃鼓楼与椭圆采光塔")
    add_sign_text(col, "图书馆 · 馆名", "图书馆", (cx, ey - 8.90, ez + 4.32),
                  (math.pi / 2, 0, 0), 1.05, mats["red_letter"], extrude=0.12, spacing=1.12)
    return ob


def build_clock_tower(terrain, col, mats, x=30.0, y=-288.0):
    zm = terrain.h
    bz = zm(x, y) + 0.15
    mb = MeshBuilder("钟楼")
    # stepped base
    for w, h, mat in ((11.4, 1.0, mats["granite_light"]), (9.6, 2.4, mats["wall_beige_plain"]), (8.4, 4.6, mats["wall_beige_plain"])):
        mb.box(x, y, bz if w == 11.4 else (bz + (1.0 if w == 9.6 else 3.4)), w, w, h, mat)
    z0 = bz + 8.0
    # window slits on base
    for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        px, py = x + d[0] * 4.22, y + d[1] * 4.22
        mb.box(px, py, bz + 4.4, 1.3 if d[0] else 0.16, 0.16 if d[0] else 1.3, 2.2, mats["glass"])
    # main shaft 7.4 x 7.4 from z0 to z0+34
    shaft_h = 33.0
    mb.box(x, y, z0, 7.4, 7.4, shaft_h, mats["wall_panel_white"])
    # corner pilasters (slightly lighter & protruding)
    for dx in (-3.78, 3.78):
        for dy in (-3.78, 3.78):
            mb.box(x + dx, y + dy, z0, 0.55, 0.55, shaft_h, mats["frame_white"])
    # glass strips on four faces
    for k in range(4):
        ang = k * math.pi / 2
        nx, ny = math.cos(ang), math.sin(ang)
        tx, ty = -ny, nx
        for seg in range(4):
            zz0 = z0 + 2.0 + seg * 7.9
            zz1 = zz0 + 5.6
            mb.box(x + nx * 3.72, y + ny * 3.72, zz0, 1.65, 0.16, zz1 - zz0, mats["glass_blue"], rot_z=ang)
            mb.box(x + nx * 3.74, y + ny * 3.74, zz0, 0.12, 0.18, zz1 - zz0, mats["frame_white"], rot_z=ang)
            mb.box(x + nx * 3.66, y + ny * 3.66, zz0 - 0.35, 2.3, 0.24, 0.22, mats["frame_white"], rot_z=ang)
    # white horizontal rings
    for k in range(5):
        zz = z0 + 1.0 + k * 8.2
        if zz < z0 + shaft_h:
            mb.box(x, y, zz, 7.78, 7.78, 0.24, mats["frame_white"])
    # clock stage  (wider cornice, 4 clock faces)
    zc = z0 + shaft_h
    mb.box(x, y, zc, 9.2, 9.2, 0.55, mats["frame_white"])
    mb.box(x, y, zc + 0.55, 8.0, 8.0, 5.4, mats["wall_panel_white"])
    for k in range(4):
        ang = k * math.pi / 2
        nx, ny = math.cos(ang), math.sin(ang)
        px, py = x + nx * 4.03, y + ny * 4.03
        mb.box(px, py, zc + 1.15, 4.3, 0.14, 4.3, mats["glass_dark"], rot_z=ang)
        # white clock ring & hands (stylised)
        mb.box(px + nx * 0.05, py + ny * 0.05, zc + 2.0, 3.55, 0.16, 3.55, mats["frame_white"], rot_z=ang)
        mb.box(px + nx * 0.08, py + ny * 0.08, zc + 2.45, 3.05, 0.16, 3.05, mats["glass_dark"], rot_z=ang)
        mb.box(px + nx * 0.12, py + ny * 0.12, zc + 3.75, 0.20, 0.12, 1.35, mats["frame_white"], rot_z=ang)
        mb.box(px + nx * 0.12, py + ny * 0.12, zc + 3.78, 1.15, 0.12, 0.20, mats["frame_white"], rot_z=ang)
    # lantern stage (glass + white mullions & balcony)
    zl = zc + 5.95
    mb.box(x, y, zl, 9.6, 9.6, 0.45, mats["frame_white"])
    mb.box(x, y, zl + 0.45, 6.6, 6.6, 7.6, mats["glass_blue"])
    for dx in (-3.35, 3.35):
        for dy in (-3.35, 3.35):
            mb.box(x + dx, y + dy, zl + 0.45, 0.42, 0.42, 7.6, mats["frame_white"])
    for k in range(4):
        ang = k * math.pi / 2
        mb.box(x + math.cos(ang) * 3.34, y + math.sin(ang) * 3.34, zl + 0.45, 0.18, 0.18, 7.6, mats["frame_white"], rot_z=ang)
    mb.box(x, y, zl + 8.05, 8.8, 8.8, 0.5, mats["frame_white"])
    mb.box(x, y, zl + 8.55, 7.0, 7.0, 2.4, mats["glass_blue"])
    # white dome/pyramid cap and long needle spire
    cyl(mb, x, y, zl + 10.95, zl + 15.4, 4.9, 0.45, mats["roof_white"], n=4, smooth=False)
    cyl(mb, x, y, zl + 15.4, zl + 17.2, 0.42, 0.42, mats["frame_white"], n=10)
    cyl(mb, x, y, zl + 17.2, zl + 21.8, 0.30, 0.03, mats["steel_white"], n=8)
    cyl(mb, x, y, zl + 21.8, zl + 24.6, 0.05, 0.02, mats["metal_dark"], n=6)
    return mb.build(col, name="钟楼 · 校园钟塔")


# ===========================================================================
# Landmark 3: 体育馆 (gymnasium) — sweeping white roof, checker glass gable, fan steps
# ===========================================================================
def build_gym(terrain, geo, mats, col):
    zm = terrain.h
    x0, x1, y0, y1 = -416.0, -306.0, -110.0, -55.0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    gz = zm(cx, cy)
    base_z = gz + 0.22
    floor_z = base_z + 1.75
    mb = MeshBuilder("体育馆")
    ch = 5.0
    fp = [(x0 + ch, y0), (x1 - ch, y0), (x1, y0 + ch), (x1, y1 - ch), (x1 - ch, y1),
          (x0 + ch, y1), (x0, y1 - ch), (x0, y0 + ch)]
    wall_h = 15.2
    top = floor_z + wall_h
    for i in range(len(fp)):
        p, q = fp[i], fp[(i + 1) % len(fp)]
        vs = [(p[0], p[1], base_z - 2.4), (q[0], q[1], base_z - 2.4), (q[0], q[1], top), (p[0], p[1], top)]
        mb.add(vs, [(0, 1, 2, 3)], mats["wall_beige_plain"])
    # terracotta base band (2.4 m) around building
    for i in range(len(fp)):
        p, q = fp[i], fp[(i + 1) % len(fp)]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        nx, ny = (q[1] - p[1]) / L, -(q[0] - p[0]) / L
        vs = [(p[0] + nx * 0.06, p[1] + ny * 0.06, base_z - 0.2), (q[0] + nx * 0.06, q[1] + ny * 0.06, base_z - 0.2),
              (q[0] + nx * 0.06, q[1] + ny * 0.06, floor_z + 1.55), (p[0] + nx * 0.06, p[1] + ny * 0.06, floor_z + 1.55)]
        mb.add(vs, [(0, 1, 2, 3)], mats["wall_terracotta"])
    # side walls: tall narrow ribbon windows + beige pilasters
    for xx, sgn in ((x0, -1),):
        for k in range(4):
            yy = y0 + 13 + k * 7.0
            mb.box(xx + sgn * 0.05, yy, floor_z + 4.6, 0.14, 3.6, 8.6, mats["glass_blue"])
            mb.box(xx + sgn * 0.07, yy, floor_z + 3.9, 0.18, 4.6, 0.28, mats["frame_white"])
            mb.box(xx + sgn * 0.07, yy, floor_z + 12.9, 0.18, 4.6, 0.28, mats["frame_white"])
        for k in range(5):
            yy = y0 + 8 + k * 9.8
            mb.box(xx + sgn * 0.12, yy, floor_z + 2.6, 0.30, 0.75, wall_h - 2.6, mats["wall_beige_plain"])
    # ---- south facade: entrance + checker gable + white steel truss ----
    facade_start=len(mb.verts)
    fy = y0 - 0.10
    # ground floor glass entry strip
    mb.box(cx, fy - 0.06, floor_z, 30.0, 0.4, 4.1, mats["glass_dark"])
    for k in range(7):
        dxx = cx - 12 + k * 4.0
        mb.box(dxx, fy - 0.24, floor_z, 0.26, 0.36, 4.15, mats["frame_white"])
    mb.box(cx, fy - 0.26, floor_z + 3.85, 28.5, 0.5, 0.34, mats["frame_white"])
    # beige stone band carrying "体育馆"
    mb.box(cx, fy - 0.10, floor_z + 4.25, 46.0, 0.75, 1.65, mats["wall_beige_plain"])
    mb.box(cx, fy - 0.30, floor_z + 4.18, 47.0, 0.35, 0.14, mats["frame_white"])
    # checker glass gable (blue / white panels) x cx±16.5, z floor+6.1..top-0.4
    gx0, gx1 = cx - 16.5, cx + 16.5
    zl, zh = floor_z + 6.0, top - 0.35
    cols, rows = 10, 5
    dx = (gx1 - gx0) / cols
    dz = (zh - zl) / rows
    for r_ in range(rows):
        for c_ in range(cols):
            mat = mats["glass_blue"] if (r_+c_)%3 else mats["glass_white" if (r_+c_)%6 else "wall_terracotta"]
            xa, xb = gx0 + c_ * dx, gx0 + (c_ + 1) * dx
            za, zb = zl + r_ * dz, zl + (r_ + 1) * dz
            # triangular gable silhouette: clip top rows toward centre slightly
            frac = 1.0 - max(0.0, (zb - (zl + 2 * dz))) / (zh - zl) * 0.0
            mb.add([(xa, fy - 0.02, za), (xb, fy - 0.02, za), (xb, fy - 0.02, zb), (xa, fy - 0.02, zb)], [(0, 1, 2, 3)], mat)
    # white steel gable truss: columns, top chord, diagonal web
    for px in (gx0 - 1.2, gx0, cx - 5.5, cx, cx + 5.5, gx1, gx1 + 1.2):
        mb.box(px, fy - 0.42, floor_z, 0.55, 0.60, wall_h + 1.0, mats["steel_white"])
    mb.box(cx, fy - 0.42, top + 0.1, 36.5, 0.66, 0.52, mats["steel_white"])
    mb.box(cx, fy - 0.42, floor_z + 5.55, 36.5, 0.58, 0.42, mats["steel_white"])
    for s in (-1, 1):
        a = (cx + s * 18.0, fy - 0.42, top + 0.3)
        b = (cx + s * 5.5, fy - 0.42, floor_z + 5.9)
        box_between(mb, a, b, 0.36, 0.44, mats["steel_white"])
        c = (cx + s * 5.5, fy - 0.42, top + 0.3)
        d = (cx + s * 5.5, fy - 0.42, floor_z + 5.9)
        box_between(mb, c, d, 0.30, 0.36, mats["steel_white"])
    from kb_facades import glazed_entry
    for dx in (-8.75,0,8.75):
        glazed_entry(mb,mats,(cx+dx,fy),(1,0),(0,-1),floor_z,7.2,3.35,.33)
    for i in range(facade_start,len(mb.verts)):
        x,y,z=mb.verts[i]
        mb.verts[i]=(x1+y0-y,cy+x-cx,z)

    # ---- iconic sweeping white roof ----
    rx0, rx1 = x0 - 10.0, x1 + 10.0
    ry0, ry1 = y0 - 11.0, y1 + 8.5
    eave = top + 0.25
    rc_y = (ry0 + ry1) / 2 + 3.0

    def roof_z(x, y):
        t=max(0,min(1,(x-rx0)/(rx1-rx0)))
        sweep=2.35*(1-t)**3+5.45*t**3.6
        return eave+sweep+.42*(1-((y-cy)/39)**2)

    curved_roof_grid(mb,rx0,rx1,ry0,ry1,40,36,roof_z,mats["roof_white"],
                     mats["metallic_white"],.38,mats["frame_white"])
    for k in range(1,38):
        x=rx0+(rx1-rx0)*k/38
        for j in range(18):
            ya=ry0+(ry1-ry0)*j/18
            yb=ry0+(ry1-ry0)*(j+1)/18
            box_between(mb,(x,ya,roof_z(x,ya)+.024),(x,yb,roof_z(x,yb)+.024),
                        .047,.032,mats["metallic_white"])
    # 6 slender white masts with stay cables (2026 upgraded look)
    masts_x = [x0 + 12 + k * (x1 - x0 - 24) / 5.0 for k in range(6)]
    my = y0 + 12.0
    for mx in masts_x:
        zb = roof_z(mx, my)
        zt = zb + 11.0
        cyl(mb, mx, my, zb - 0.6, zt, 0.22, 0.14, mats["steel_white"], n=10)
        cyl(mb, mx, my, zt, zt + 0.42, 0.30, 0.12, mats["sign_blue"], n=10)
        for ax, ay in ((mx - 9, rc_y), (mx, rc_y), (mx + 9, rc_y), (mx, my + 8), (mx, my - 5.5)):
            box_between(mb, (mx, my, zt - 0.15), (ax, ay, roof_z(ax, ay) + 0.2), 0.075, 0.075, mats["steel_white"])
    from kb_sport_access import gym_entrances
    gym_entrances(mb,mats,zm,x1,cy,floor_z)
    plinth(mb, fp, base_z, mats["paving_warm"], mats["wall_stone"], off=1.5, thick=0.2)
    ob = mb.build(col, name="体育馆 · 白色飞翼屋面")
    add_sign_text(col, "体育馆 · 馆名", "体育馆", (x1 + 0.62, cy, floor_z + 4.66),
                  (math.pi / 2, 0, math.pi/2), 1.12, mats["red_letter"], extrude=0.14, spacing=1.18)
    return ob


# ===========================================================================
# Landmark 4: 学生文化中心 (round glass drum with white bands)
# ===========================================================================
def build_culture_center(terrain, geo, mats, col):
    zm = terrain.h
    # Fit between the sloping west road, north branch and seventh dorm podium.
    cx, cy = 373.0, -44.0
    base_z = zm(cx, cy) + 0.25
    mb = MeshBuilder("学生文化中心")
    ax, ay, N = 21.0, 16.0, 56
    plinth_ring = ellipse_ring(cx, cy, ax + 6.0, ay + 5.0, N)
    plinth(mb, plinth_ring, base_z - 0.25, mats["paving_warm"], mats["wall_stone"], off=0, thick=0.25)
    floors, fh = 3, 4.95
    for f in range(3):
        zl, zh = base_z + f * fh, base_z + (f + 1) * fh
        if f == 2:
            ellipse_band(mb, cx, cy, ax, ay, zl, zh, mats["wall_panel_white"], n=N)
        else:
            ellipse_band(mb, cx, cy, ax, ay, zl, zh, mats["glass_blue"], n=N)
        # white horizontal band at floor line
        r_out = ellipse_ring(cx, cy, ax + 0.7, ay + 0.7, N)
        r_in = ellipse_ring(cx, cy, ax - 0.05, ay - 0.05, N)
        vs = [(p[0], p[1], zh - 0.42) for p in r_in] + [(p[0], p[1], zh - 0.42) for p in r_out] + \
             [(p[0], p[1], zh + 0.18) for p in r_out] + [(p[0], p[1], zh + 0.18) for p in r_in]
        fs = []
        for i in range(N):
            j = (i + 1) % N
            fs += [(i, j, N + j, N + i), (N + i, N + j, 2 * N + j, 2 * N + i), (2 * N + i, 2 * N + j, 3 * N + j, 3 * N + i)]
        mb.add(vs, fs, mats["frame_white"])
        # vertical mullions on glazed tiers
        if f < 2:
            for i in range(N):
                a = 2 * math.pi * i / N
                px, py = cx + math.cos(a) * (ax + 0.14), cy + math.sin(a) * (ay + 0.14)
                mb.box(px, py, zl, 0.16, 0.22, zh - zl, mats["frame_white"], rot_z=a)
        else:
            for i in range(0, N, 2):
                a = 2 * math.pi * i / N
                px, py = cx + math.cos(a) * (ax + 0.10), cy + math.sin(a) * (ay + 0.10)
                mb.box(px, py, zl + 1.8, 2.6, 0.12, 1.9, mats["glass_ribbon"], rot_z=a + math.pi / 2)
    # flat white ring roof with overhang + central dome skylight
    rz = base_z + 3 * fh + 0.22
    ring_o = ellipse_ring(cx, cy, ax + 4.6, ay + 4.2, N)
    slab(mb, ring_o, rz, mats["roof_white"], thick=0.42)
    cyl(mb, cx, cy, rz - 0.65, rz, 1.0, 1.0, mats["frame_white"], n=4)  # tiny guard (invisible cap)
    # fascia
    ell = ellipse_ring(cx, cy, ax + 4.65, ay + 4.25, N)
    vs = [(p[0], p[1], rz - 0.5) for p in ell] + [(p[0], p[1], rz + 0.04) for p in ell]
    mb.add(vs, [(i, (i + 1) % N, N + (i + 1) % N, N + i) for i in range(N)], mats["frame_white"], smooth=True)
    # central elliptical dome lantern
    ellipse_band(mb, cx, cy, 15.0, 11.0, rz + 0.1, rz + 1.7, mats["glass_clear"], n=40)
    slab(mb, ellipse_ring(cx, cy, 15.6, 11.6, 40), rz + 1.7, mats["frame_white"], thick=0.25)
    slab(mb, ellipse_ring(cx, cy, 12.0, 8.6, 40), rz + 1.95, mats["glass_dome"], thick=0.0)
    # Fine intermediate curtain-wall divisions sit between the existing ribs.
    for floor in range(2):
        for i in range(N):
            angle=2*math.pi*(i+.5)/N
            x=cx+math.cos(angle)*(ax+.12)
            y=cy+math.sin(angle)*(ay+.12)
            mb.box(x,y,base_z+floor*fh+.22,.075,.09,fh-.56,
                   mats["metallic_white"],rot_z=angle+math.pi/2)
    from kb_facades import glazed_entry
    for y in (cy-2.65,cy+3.65):
        glazed_entry(mb,mats,(cx-ax-.36,y),(0,-1),(-1,0),base_z,4.9,3.25,.10)
    # west entrance portico + red sign
    ex = cx - ax - 3.2
    mb.box(ex, cy + 0.5, base_z + 4.6, 10.5, 20.0, 0.5, mats["frame_white"])
    mb.box(ex - 0.2, cy + 0.5, base_z + 4.22, 10.2, 18.6, 0.18, mats["metallic_white"])
    mb.box(cx - ax - 0.1, cy + 0.5, base_z, 0.5, 14.0, 4.0, mats["glass_dark"])
    for dyy in (-8.5, 8.5):
        for dxx in (-4.6, 3.8):
            mb.box(ex + dxx, cy + 0.5 + dyy, base_z - 0.2, 0.5, 0.5, 4.9, mats["frame_white"])
    mb.box(ex - 4.6, cy + 0.5, base_z + 4.74, 0.28, 12.2, 0.85, mats["sign_red"])
    for k in range(4):
        mb.box(ex - 2.6 - k * 0.9, cy + 0.5, base_z - 0.2 - k * 0.02, 0.95, 15.0, 0.28, mats["granite_light"])
    # Connect the actual door to the brick walk on the east side of the road.
    for i in range(20):
        def landing(t, y):
            x0 = 345.05 + (y + 3.79) * 25.29 / 90.5 + 4.6
            x = x0 + t * (ex - 5.3 - x0)
            return (x,y,(1-t)*(zm(x0,y)+.29)+t*(base_z+.015))
        a, b = i/20, (i+1)/20
        mb.quad(landing(a,cy-5),landing(b,cy-5),landing(b,cy+6),landing(a,cy+6),mats["granite_light"])
    mb.box(347.8,cy+.5,base_z-.35,9,15,.37,mats["granite_light"])
    ob = mb.build(col, name="学生文化中心 · 圆形玻璃鼓楼")
    add_sign_text(col, "学生文化中心 · 铭牌", "学生文化中心", (ex - 4.78, cy + 0.5, base_z + 5.12),
                  (math.pi / 2, 0, -math.pi / 2), 0.72, mats["sign_text"], extrude=0.07, spacing=1.04)
    return ob


# ===========================================================================
# Landmark 5: 第七学生公寓 — twin 15-storey towers on a 2-storey podium
# ===========================================================================
def build_dorm7(terrain, geo, mats, col):
    b = [x for x in geo["buildings"] if x["id"] == 375541049][0]
    ring = _ccw(b["ring"])
    x0, y0, x1, y1 = bbox(ring)
    cx, cy = poly_centroid(ring)
    zm = terrain.h
    base_z = terrain.min_h(ring) + 0.32
    objs = []
    # podium (2 floors, beige stone, ribbon glazing)
    pod_pl = MeshBuilder("第七学生公寓台基")
    plinth(pod_pl, ring, base_z, mats["paving_warm"], mats["wall_stone"], off=0.65, thick=0.22)
    objs.append(pod_pl.build(col, name="第七学生公寓 · 台基"))
    fh_p = 4.9
    pod_top = base_z + 2 * fh_p
    objs.append(_tower_podium(col, mats, ring, base_z, 2, fh_p))
    mbp = MeshBuilder("第七学生公寓门廊")
    from kb_dorm_facades import seven_entry, seven_point
    threshold, path_z, steps, length = seven_entry(mbp,mats,terrain,base_z)
    entry=mbp.build(col,name="第七学生公寓 · 入口柱廊")
    entry["entry_levels"]=[threshold,path_z,steps,length]
    objs.append(entry)
    sx,sy=seven_point(2.77)
    add_sign_text(col,"第七学生公寓 · 铭牌","第七学生公寓",(sx,sy,threshold+3.22),
                  (math.pi/2,0,-.284),.52,mats["sign_red"],extrude=.045,spacing=1.05)
    # two towers, clipped plans keep the east/south edges inside the mapped footprint.
    import json
    from pathlib import Path
    tower_plans=json.loads((Path(__file__).resolve().parents[1]/"config/dorm7_towers.json").read_text())["rings"]
    t_w, t_d = 30.4, 22.5
    ty_c = y0 + 2.4 + t_d / 2          # flush with the south podium edge
    towers = ((x0 + 3.2 + t_w / 2, ty_c), (x1 - 3.2 - t_w / 2, ty_c))
    for ti, (tx, ty) in enumerate(towers):
        tower_ring = tower_plans[ti]
        ob = generic_building(col, mats, f"dorm7_t{ti}", tower_ring, pod_top, 13, 3.18,
                              mats["wall_panel_white"], mats["trim_white"], mats["roof_lightgrey"],
                              glass=mats["glass_blue"], bay=3.05, style="punched", win_ratio=0.58,
                              ground_win=0.66, balconies=False, entrance=False, roof_details=True,
                              roof_overhang=0.55, corner_piers=True, vertical_fins=False,
                              name=f"第七学生公寓 · {'A' if ti == 0 else 'B'} 座")
        objs.append(ob)
    # stair core in the slot between towers (blue glass)
    mb = MeshBuilder("第七学生公寓核心筒")
    slot_x = (towers[0][0] + towers[1][0]) / 2
    mb.box(slot_x, ty_c + 1.0, pod_top - 0.4, 8.0, 10.0, 13 * 3.18 + 4.0, mats["glass_blue"])
    mb.box(slot_x, ty_c + 1.0, pod_top + 13 * 3.18 + 3.6, 9.2, 11.2, 0.45, mats["frame_white"])
    for dx in (-4.1, 4.1):
        mb.box(slot_x + dx, ty_c + 1.0, pod_top - 0.4, 0.55, 10.4, 13 * 3.18 + 4.4, mats["frame_white"])
    objs.append(mb.build(col, name="第七学生公寓 · 玻璃核心筒"))
    return [o for o in objs if o is not None]


def _tower_podium(col, mats, ring, base_z, floors, fh):
    r = _ccw(ring)
    mb = MeshBuilder("dorm7_podium")
    n = len(r)
    for i in range(n):
        p, q = r[i], r[(i + 1) % n]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < 0.8:
            continue
        ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        nx, ny = uy, -ux
        mb.add([(p[0], p[1], base_z - 2.0), (q[0], q[1], base_z - 2.0), (q[0], q[1], base_z + floors * fh + 0.7), (p[0], p[1], base_z + floors * fh + 0.7)],
               [(0, 1, 2, 3)], mats["wall_beige_plain"])
        bay_n = max(1, int(round(L / 4.6)))
        bw = L / bay_n
        for f in range(floors):
            z1 = base_z + f * fh + 1.0
            z2 = z1 + 2.9
            for k in range(bay_n):
                s0 = k * bw + bw * 0.12
                s1 = (k + 1) * bw - bw * 0.12
                a0 = (p[0] + ux * s0 + nx * 0.09, p[1] + uy * s0 + ny * 0.09)
                a1 = (p[0] + ux * s1 + nx * 0.09, p[1] + uy * s1 + ny * 0.09)
                mb.add([(a0[0], a0[1], z1), (a1[0], a1[1], z1), (a1[0], a1[1], z2), (a0[0], a0[1], z2)], [(0, 1, 2, 3)],
                       mats["glass_blue"] if (k + f) % 4 else mats["glass_dark"])
            # white spandrel band
            zc = base_z + (f + 1) * fh
            mb.add([(p[0] + nx * 0.12, p[1] + ny * 0.12, zc - 0.35), (q[0] + nx * 0.12, q[1] + ny * 0.12, zc - 0.35),
                    (q[0] + nx * 0.12, q[1] + ny * 0.12, zc + 0.35), (p[0] + nx * 0.12, p[1] + ny * 0.12, zc + 0.35)], [(0, 1, 2, 3)], mats["trim_white"])
        mb.add([(p[0] + nx * 0.18, p[1] + ny * 0.18, base_z + floors * fh + 0.55), (q[0] + nx * 0.18, q[1] + ny * 0.18, base_z + floors * fh + 0.55),
                (q[0] + nx * 0.18, q[1] + ny * 0.18, base_z + floors * fh + 1.05), (p[0] + nx * 0.18, p[1] + ny * 0.18, base_z + floors * fh + 1.05)], [(0, 1, 2, 3)], mats["frame_white"])
    slab(mb, r, base_z + floors * fh + 0.75, mats["roof_grey_dark"])
    # roof terrace details: skylights, planter strips, rooftop units
    def rooftop_box(x,y,z,sx,sy,sz,mat):
        if all(point_in_poly(x+dx*sx/2,y+dy*sy/2,r) for dx in (-1,1) for dy in (-1,1)):
            mb.box(x,y,z,sx,sy,sz,mat)
    rt = base_z + floors * fh + 0.78
    x0, y0, x1, y1 = bbox(r)
    for k in range(4):
        xx = x0 + 8 + k * 17.0
        rooftop_box(xx, y1 - 6.0, rt, 7.5, 2.4, 0.55, mats["glass_blue"])
        rooftop_box(xx, y1 - 6.0, rt, 8.3, 3.0, 0.30, mats["frame_white"])
    rooftop_box((x0 + x1) / 2, y1 - 11.5, rt, (x1 - x0) - 8, 2.6, 0.62, mats["hedge"])
    rooftop_box((x0 + x1) / 2, y0 + 1.0, rt, (x1 - x0) - 10, 1.6, 0.55, mats["hedge"])
    for k in range(3):
        rooftop_box(x0 + 12 + k * 22, y1 - 15.0, rt, 4.2, 3.4, 1.1, mats["metal_grey"])
    return mb.build(col, name="第七学生公寓 · 两层裙房")


# ===========================================================================
# Landmark 6: 超大型三轴仪实验室 (industrial lab shed) + teaching / other
# ===========================================================================

# ============================================================================
# R3 · 第六学生食堂（3 层；米黄面砖 + 圆柱玻璃餐厅 + 绿色螺旋钢梯）
# 依据：实景照片（3 层、西侧三层连续弧形玻璃圆厅、米黄小面砖、粗石基座、
# 层间米白腰带、南侧叠层阳台/门厅、东北角绿色螺旋梯）；2025 外墙保温及
# 推拉窗改造（总建筑面积约 8,800 m²）；2026 一层大伙/档口、二层民族餐厅
# 及包间、三层教工餐厅。详见 docs/R3_CANTEEN_ROADS.md。
# ============================================================================

def _window_panel(mb, p, q, offset, z1, z2, ww_frac, mats, frame_mat, glass_mat, bay, skip_fn=None):
    dx, dy = q[0] - p[0], q[1] - p[1]
    L = math.hypot(dx, dy)
    if L < 2.6:
        return
    ux, uy = dx / L, dy / L
    nx, ny = uy, -ux
    nb = max(1, int(round(L / bay)))
    bw = L / nb
    ww = min(bw * ww_frac, bw - 0.9)
    if ww < 0.9:
        return
    for k in range(nb):
        s0 = (k + 0.5) * bw - ww / 2
        s1 = s0 + ww
        mx, my = p[0] + ux * (s0 + s1) / 2, p[1] + uy * (s0 + s1) / 2
        if skip_fn and skip_fn(mx, my):
            continue
        a = (p[0] + ux * s0 + nx * offset, p[1] + uy * s0 + ny * offset)
        b = (p[0] + ux * s1 + nx * offset, p[1] + uy * s1 + ny * offset)
        mb.add([(a[0], a[1], z1), (b[0], b[1], z1), (b[0], b[1], z2), (a[0], a[1], z2)],
               [(0, 1, 2, 3)], glass_mat)
        # dark aluminium frame (4 sides + centre mullion)
        o2 = offset + 0.045
        a2 = (p[0] + ux * s0 + nx * o2, p[1] + uy * s0 + ny * o2)
        b2 = (p[0] + ux * s1 + nx * o2, p[1] + uy * s1 + ny * o2)
        fw = 0.075
        for (sx0, sx1, sz0, sz1) in ((s0, s1, z1, z1 + fw), (s0, s1, z2 - fw, z2),
                                      (s0, s0 + fw, z1, z2), (s1 - fw, s1, z1, z2)):
            qa = (p[0] + ux * sx0 + nx * o2, p[1] + uy * sx0 + ny * o2)
            qb = (p[0] + ux * sx1 + nx * o2, p[1] + uy * sx1 + ny * o2)
            mb.add([(qa[0], qa[1], sz0), (qb[0], qb[1], sz0), (qb[0], qb[1], sz1), (qa[0], qa[1], sz1)],
                   [(0, 1, 2, 3)], frame_mat)
        sm = (s0 + s1) / 2
        qa = (p[0] + ux * (sm - fw * 0.45) + nx * o2, p[1] + uy * (sm - fw * 0.45) + ny * o2)
        qb = (p[0] + ux * (sm + fw * 0.45) + nx * o2, p[1] + uy * (sm + fw * 0.45) + ny * o2)
        mb.add([(qa[0], qa[1], z1), (qb[0], qb[1], z1), (qb[0], qb[1], z2), (qa[0], qa[1], z2)],
               [(0, 1, 2, 3)], frame_mat)
        # cream stone sill
        o3 = offset + 0.10
        sa = (p[0] + ux * (s0 - 0.09) + nx * o3, p[1] + uy * (s0 - 0.09) + ny * o3)
        sb = (p[0] + ux * (s1 + 0.09) + nx * o3, p[1] + uy * (s1 + 0.09) + ny * o3)
        mb.add([(sa[0], sa[1], z1 - 0.10), (sb[0], sb[1], z1 - 0.10),
                (sb[0], sb[1], z1 + 0.02), (sa[0], sa[1], z1 + 0.02)], [(0, 1, 2, 3)], mats["band_cream"])


def build_canteen(terrain, geo, mats, col):
    b = [x for x in geo["buildings"] if x["id"] == 375541048][0]
    r = _ccw(b["ring"])
    n = len(r)
    zm = terrain.h
    pad = terrain.CANTEEN_PAD
    base_z = pad + 0.60
    H1, H2, H3 = 4.90, 4.40, 4.40
    Z1 = base_z
    Z2 = Z1 + H1
    Z3 = Z2 + H2
    Z4 = Z3 + H3
    top_z = Z4 + 0.24
    par_top = Z4 + 1.06
    mb = MeshBuilder("第六食堂")
    nx0, nx1, nx2, nx3 = mats["tile_beige"], mats["band_cream"], mats["stone_ashlar"], mats["metal_dark"]
    gl = mats["glass_tint"]
    cx, cy = b["center"]
    drum_c = (331.2, -167.5)
    R = 16.30

    # near the real south loggia / entrance feature
    def near_loggia(mx, my):
        return (335.5 < mx < 348.5 and my < -185.0) or (mx < 315.0 and -180 < my < -150) \
            or (367.0 < mx < 373.5 and -146 < my < -133)

    # ---- main wing: tile wall, stone base, bands, windows -------------------
    for i in range(n):
        p, q = r[i], r[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy)
        if L < 0.4:
            continue
        ux, uy = dx / L, dy / L
        nx, ny = uy, -ux

        def offd(o):
            return (p[0] + nx * o, p[1] + ny * o, q[0] + nx * o, q[1] + ny * o)
        # wall from base to cornice (inset slightly for plinth reveal)
        ax, ay, bx, by = offd(0.0)
        mb.add([(ax, ay, Z1 - 1.6), (bx, by, Z1 - 1.6), (bx, by, Z4 - 0.42), (ax, ay, Z4 - 0.42)],
               [(0, 1, 2, 3)], nx0)
        # rough stone base (projects 0.07, 1.05 m high above pad)
        ax, ay, bx, by = offd(0.07)
        mb.add([(ax, ay, Z1 - 1.6), (bx, by, Z1 - 1.6), (bx, by, Z1 + 1.05), (ax, ay, Z1 + 1.05)],
               [(0, 1, 2, 3)], nx2)
        # top of stone base cap
        ax, ay, bx, by = offd(0.11)
        mb.add([(ax, ay, Z1 + 1.05), (bx, by, Z1 + 1.05), (bx, by, Z1 + 1.14), (ax, ay, Z1 + 1.14)],
               [(0, 1, 2, 3)], nx1)
        # light cream string courses at each floor line
        for zc in (Z2, Z3):
            ax, ay, bx, by = offd(0.115)
            mb.add([(ax, ay, zc - 0.17), (bx, by, zc - 0.17), (bx, by, zc + 0.17), (ax, ay, zc + 0.17)],
                   [(0, 1, 2, 3)], nx1)
        # cornice + parapet
        ax, ay, bx, by = offd(0.24)
        mb.add([(ax, ay, Z4 - 0.42), (bx, by, Z4 - 0.42), (bx, by, Z4 + 0.10), (ax, ay, Z4 + 0.10)],
               [(0, 1, 2, 3)], nx1)
        ax, ay, bx, by = offd(0.0)
        mb.add([(ax, ay, Z4 + 0.10), (bx, by, Z4 + 0.10), (bx, by, par_top), (ax, ay, par_top)],
               [(0, 1, 2, 3)], nx0)
        ax, ay, bx, by = offd(0.14)
        mb.add([(ax, ay, par_top), (bx, by, par_top), (bx, by, par_top + 0.14), (ax, ay, par_top + 0.14)],
               [(0, 1, 2, 3)], nx1)

        # windows (3 floors, punched; ground floor squarer & larger)
        skip = near_loggia
        _window_panel(mb, p, q, 0.045, Z1 + 1.30, Z2 - 0.70, 0.56, mats, nx3, gl, 4.7, skip)
        _window_panel(mb, p, q, 0.045, Z2 + 0.88, Z3 - 0.62, 0.46, mats, nx3, gl, 4.0, skip)
        _window_panel(mb, p, q, 0.045, Z3 + 0.88, Z4 - 0.72, 0.46, mats, nx3, gl, 4.0, skip)

    # ---- south stacked loggia + entrance vestibule --------------------------
    fx, fy = 341.5, -191.9
    fin_mat = mats["plaster_beige"]
    fw = 7.6
    fd = 1.15
    # side piers
    for sx in (-1, 1):
        mb.box(fx + sx * (fw / 2 - 0.68), fy - 0.30, Z1 - 0.4, 1.36, fd + 0.55, Z4 + 0.62 - (Z1 - 0.4), fin_mat)
    # roof cap
    mb.box(fx + 0.5, fy - 0.28, Z4 + 0.42, fw - 0.5, fd + 1.00, 0.32, fin_mat)
    # recessed loggia floors / bands (2F & 3F)
    for zc in (Z2, Z3):
        mb.box(fx + 0.6, fy - 0.30, zc - 0.10, fw - 3.0, fd + 0.20, 0.22, fin_mat)   # balcony slab
        mb.box(fx + 0.6, fy - 0.74, zc + 0.10, fw - 3.0, 0.22, 0.55, fin_mat)        # low parapet
        mb.box(fx, fy - 0.26, zc + 1.18, fw - 2.2, 0.10, 2.45, gl)               # recessed glass
        mb.box(fx, fy - 0.78, zc + 1.10, fw - 2.7, 0.08, 0.07, nx3)              # thin handrail
        # mullion on loggia glazing
        for sx in (-1.4, 0.0, 1.4):
            mb.box(fx + sx, fy - 0.78, zc + 1.18, 0.07, 0.10, 2.45, nx3)
    # signature sloping fin wall (smooth beige render, rises above parapet on the west side)
    xf0, xf1 = fx - fw / 2 - 0.20, fx - fw / 2 + 1.85
    yf0, yf1 = fy - 1.05, fy + 0.30
    zlo = Z1 - 0.45
    # prism extruded along Y: sail-like wall, high on the west edge, sloping down eastwards
    fv = [(xf0, yf0, zlo), (xf1, yf0, zlo), (xf1, yf0, Z4 + 0.72), (xf0, yf0, Z4 + 2.75),
          (xf0, yf1, zlo), (xf1, yf1, zlo), (xf1, yf1, Z4 + 0.72), (xf0, yf1, Z4 + 2.75)]
    ff = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 3, 7, 4), (1, 5, 6, 2), (3, 2, 6, 7), (0, 4, 5, 1)]
    mb.add(fv, ff, mats["band_cream"])
    # feature wall on the east side of the fin (balcony return) up to parapet
    # featureground: entrance vestibule + glazed doors
    vx, vy = fx, fy - 0.46
    mb.box(vx, vy - 0.55, Z1, fw - 2.9, 0.10, 2.66, gl)
    for sx in (-1, 1):
        mb.box(vx + sx * (fw / 2 - 1.45), vy - 0.15, Z1, 0.10, 1.05, 2.66, gl)
        mb.box(vx + sx * (fw / 2 - 1.42), vy - 0.95, Z1, 0.16, 0.16, 2.86, mats["frame_white"])
    for sx in (-0.56, 0.0, 0.56):
        mb.box(vx + sx, vy - 1.20, Z1, 0.075, 0.10, 2.66, nx3)
    mb.box(vx, vy - 1.22, Z1 + 2.66, 0.10, 0.12, 0.10, nx3)
    # canopy + blue name board "第六食堂"
    mb.box(vx, vy - 0.85, Z1 + 2.86, fw - 2.4, 2.15, 0.20, mats["frame_white"])
    mb.box(vx, vy - 1.94, Z1 + 2.82, 4.55, 0.12, 0.66, mats["sign_blue"])
    add_sign_text(col, "第六食堂 · 门楣铭牌", "第六食堂", (vx, vy - 2.02, Z1 + 3.155),
                  (math.pi / 2, 0, 0), 0.47, mats["white_letter"], extrude=0.05, spacing=1.06)
    # entrance steps (3 steps from pad to floor)
    for k in range(3):
        mb.box(vx, vy - 2.4 - k * 0.34, Z1 - 0.30 + k * 0.10, 5.2, 0.36, 0.13, mats["granite_light"])

    # ---- circular glazed dining rotunda (SW corner) ------------------------
    dcx, dcy = drum_c
    nseg = 64
    # ground floor: recessed curtain wall + colonnade
    curved_glass(mb, dcx, dcy, Z1 - 0.15, Z2 - 0.55, R - 1.55, gl, n=nseg)
    # ground transom
    ring_shell(mb, dcx, dcy, Z1 + 2.36, Z1 + 2.45, R - 1.60, R - 1.50, nx3, n=nseg)
    for k in range(16):
        a = 2 * math.pi * (k + 0.5) / 16
        px, py = dcx + math.cos(a) * (R - 0.55), dcy + math.sin(a) * (R - 0.55)
        mb.box(px, py, Z1 - 0.50, 0.66, 0.66, (Z2 - 0.48) - (Z1 - 0.50), nx1, rot_z=a)
    # floor-1 canopy / fascia ring
    drum_band(mb, dcx, dcy, Z2 - 0.50, Z2 + 0.14, R - 1.30, R + 0.42, nx1, n=nseg)
    # 2F glazing & spandrels
    curved_glass(mb, dcx, dcy, Z2 + 0.72, Z3 - 0.14, R + 0.02, gl, n=nseg)
    drum_band(mb, dcx, dcy, Z2 + 0.14, Z2 + 0.80, R - 0.90, R + 0.22, nx1, n=nseg)
    ring_shell(mb, dcx, dcy, Z2 + 2.20, Z2 + 2.28, R - 0.02, R + 0.06, nx3, n=nseg)
    drum_band(mb, dcx, dcy, Z3 - 0.16, Z3 + 0.80, R - 0.90, R + 0.22, nx1, n=nseg)
    # 3F glazing
    curved_glass(mb, dcx, dcy, Z3 + 0.80, Z4 - 0.42, R + 0.02, gl, n=nseg)
    ring_shell(mb, dcx, dcy, Z3 + 2.18, Z3 + 2.26, R - 0.02, R + 0.06, nx3, n=nseg)
    # crown ring + roof + top rail
    drum_band(mb, dcx, dcy, Z4 - 0.44, Z4 + 0.32, R - 1.05, R + 0.22, nx1, n=nseg)
    cyl(mb, dcx, dcy, Z4 + 0.28, Z4 + 0.90, R + 0.10, R + 0.10, nx1, n=nseg)
    disc(mb, dcx, dcy, Z4 + 0.905, R + 0.02, mats["roof_lightgrey"], n=nseg)
    # drum roof drain ring + roof railing
    ring_shell(mb, dcx, dcy, Z4 + 1.48, Z4 + 1.54, R - 0.10, R - 0.04, mats["metal_railing"], n=48)
    ring_shell(mb, dcx, dcy, Z4 + 1.16, Z4 + 1.21, R - 0.10, R - 0.04, mats["metal_railing"], n=48)
    for k in range(24):
        a = 2 * math.pi * k / 24
        px, py = dcx + math.cos(a) * (R - 0.07), dcy + math.sin(a) * (R - 0.07)
        mb.box(px, py, Z4 + 0.90, 0.065, 0.065, 0.64, mats["metal_railing"])
    # vertical mullions on glazed bands
    for fl, (za, zb) in enumerate(((Z2 + 0.80, Z3 - 0.16), (Z3 + 0.80, Z4 - 0.44))):
        for k in range(48):
            a = 2 * math.pi * k / 48
            px, py = dcx + math.cos(a) * (R + 0.06), dcy + math.sin(a) * (R + 0.06)
            mb.box(px, py, za, 0.085, 0.12, zb - za, nx3, rot_z=a + math.pi / 2)
    # ground floor colonnade opening entrance on west side (steps from pad)
    for k in range(3):
        mb.box(dcx - R + 1.0 - k * 0.33, dcy, pad + 0.05 + k * 0.0, 0.34, 4.4, 0.12 + k * 0.09, mats["granite_light"])

    from kb_facades import glazed_entry
    glazed_entry(mb,mats,(vx,vy-.55),(1,0),(0,-1),Z1,4.55,2.57,.08)
    # Slim light frames pick out the bands on the circular dining hall.
    for za,zb in ((Z2+.8,Z3-.16),(Z3+.8,Z4-.44)):
        for k in range(24):
            angle=2*math.pi*k/24
            x=dcx+math.cos(angle)*(R+.105)
            y=dcy+math.sin(angle)*(R+.105)
            mb.box(x,y,za,.10,.12,zb-za,mats["metallic_white"],rot_z=angle+math.pi/2)

    # ---- roof of main wing --------------------------------------------------
    c = poly_centroid(r)
    mb.add([(c[0], c[1], top_z)] + [(p[0], p[1], top_z) for p in r],
           [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], mats["roof_lightgrey"])
    # roof railing along parapet
    for i in range(n):
        p, q = r[i], r[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy)
        if L < 1.0:
            continue
        ux, uy = dx / L, dy / L
        nx, ny = uy, -ux
        for h, th in ((0.52, 0.045), (0.96, 0.045)):
            mb.box((p[0] + q[0]) / 2 - nx * 0.10, (p[1] + q[1]) / 2 - ny * 0.10, par_top + h,
                   L, 0.055, th, mats["metal_railing"], rot_z=math.atan2(uy, ux))
        np_ = max(1, int(L / 3.8))
        for k in range(np_ + 1):
            px, py = p[0] + ux * L * k / np_ - nx * 0.10, p[1] + uy * L * k / np_ - ny * 0.10
            mb.box(px, py, par_top, 0.055, 0.055, 1.02, mats["metal_railing"])
    # roof lights + kitchen exhausts + AHUs
    mb.box(354.5, -137.0, top_z, 23.0, 3.0, 0.34, mats["glass_blue"], rot_z=-0.26)
    mb.box(354.5, -137.0, top_z + 0.28, 23.8, 3.6, 0.10, mats["metal_light"], rot_z=-0.26)
    mb.box(352.0, -143.5, top_z, 16.0, 2.4, 0.30, mats["glass_blue"], rot_z=-0.26)
    mb.box(355.0, -172.0, top_z, 15.0, 2.6, 0.32, mats["glass_blue"], rot_z=-1.58)
    for k, (fx_, fy_) in enumerate(((360.5, -133.8), (357.0, -138.0), (350.0, -131.8), (363.0, -143.0))):
        if point_in_poly(fx_, fy_, r):
            cyl(mb, fx_, fy_, top_z, top_z + 1.75, 0.42, 0.50, mats["metal_grey"], n=12)
            cyl(mb, fx_, fy_, top_z + 1.75, top_z + 1.95, 0.56, 0.56, mats["metal_dark"], n=12)
    for (ax_, ay_) in ((347.0, -150.5), (361.5, -153.5)):
        if point_in_poly(ax_, ay_, r):
            mb.box(ax_, ay_, top_z, 2.6, 1.7, 1.25, mats["metal_grey"], rot_z=-0.26)
    # service door on east facade
    mb.box(370.7, -166.5, Z1 + 0.25, 0.12, 2.3, 2.55, mats["metal_door"], rot_z=math.radians(-8))

    # ---- green spiral steel stair at NE corner -----------------------------
    scx, scy, sr = 368.2, -136.8, 2.35
    turns = 4.2
    total = int(turns * 22)
    z0s, z1s = Z1 + 0.05, Z4 + 1.05
    cyl(mb, scx, scy, Z1 - 0.2, z1s + 0.35, 0.24, 0.18, nx3, n=12)
    prev = None
    hstep = (z1s - z0s) / total
    for k in range(total + 1):
        a = 2 * math.pi * turns * k / total
        z_ = z0s + hstep * k
        ro = sr
        px, py = scx + math.cos(a) * ro, scy + math.sin(a) * ro
        if prev is not None:
            (pa, pza) = prev
            mb.add([(pa[0], pa[1], pza), (px, py, z_), (px, py, z_ + 1.02), (pa[0], pa[1], pza + 1.02)],
                   [(0, 1, 2, 3)], mats["green_perf"])
            # handrail above
            mb.add([(pa[0] * 0.999, pa[1] * 0.999, pza + 1.0), (px * 0.999, py * 0.999, z_ + 1.0),
                    (px * 0.999, py * 0.999, z_ + 1.07), (pa[0] * 0.999, pa[1] * 0.999, pza + 1.07)],
                   [(0, 1, 2, 3)], nx3)
        prev = ((px, py), z_)
        if k % 6 == 0:
            # tread
            mb.box(scx + math.cos(a) * (sr - 0.85), scy + math.sin(a) * (sr - 0.85), z_, 1.9, 0.52, 0.07,
                   nx3, rot_z=a + math.pi / 2)
    # top landing ring
    annulus(mb, scx, scy, z1s + 0.02, 0.3, sr + 0.15, mats["metal_dark"], n=24)
    # landing link to roof
    mb.box(scx - 2.2, scy + 0.5, z1s - 0.14, 4.2, 1.1, 0.12, nx3, rot_z=-0.35)

    return mb.build(col, name="第六食堂 · 米黄面砖圆厅餐厅")

def build_lab(terrain, geo, mats, col):
    b = [x for x in geo["buildings"] if x["id"] == 1381450451][0]
    ring = _ccw(b["ring"])
    zm = terrain.h
    c = poly_centroid(ring)
    base_z = terrain.min_h(ring) + 0.3
    mb = MeshBuilder("三轴仪实验室")
    n = len(ring)
    h = 11.0
    plinth(mb, ring, base_z, mats["concrete"], mats["wall_stone"], off=2.2, thick=0.2)
    top = base_z + h
    for i in range(n):
        p, q = ring[i], ring[(i + 1) % n]
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < 0.8:
            continue
        ux, uy = (q[0] - p[0]) / L, (q[1] - p[1]) / L
        nx, ny = uy, -ux
        mb.add([(p[0], p[1], base_z - 1.0), (q[0], q[1], base_z - 1.0), (q[0], q[1], top), (p[0], p[1], top)], [(0, 1, 2, 3)], mats["wall_bluegrey"])
        nb = max(1, int(L / 5.0))
        for k in range(nb):
            s0 = (k + 0.15) * L / nb
            s1 = (k + 0.85) * L / nb
            a0 = (p[0] + ux * s0 + nx * 0.06, p[1] + uy * s0 + ny * 0.06)
            a1 = (p[0] + ux * s1 + nx * 0.06, p[1] + uy * s1 + ny * 0.06)
            mb.add([(a0[0], a0[1], base_z + 5.8), (a1[0], a1[1], base_z + 5.8), (a1[0], a1[1], base_z + 8.2), (a0[0], a0[1], base_z + 8.2)], [(0, 1, 2, 3)], mats["glass"])
    slab(mb, ring, top, mats["roof_metal"])
    x0, y0, x1, y1 = bbox(ring)
    mb.box(c[0], c[1], top, 14.0, 8.0, 2.3, mats["metal_grey"])
    for k in range(3):
        mb.box(x0 + 8 + k * 9, c[1] + 4, top, 1.2, 1.2, 4.0, mats["metal_light"])
    mb.box(c[0], y0 - 0.07, base_z, 9.0, 0.14, 5.2, mats["metal_door"])
    return mb.build(col, name="超大型三轴仪实验室")


def _dc(r):
    return (sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r))


def build_all(geo, terrain, col, mats):
    objs = []
    used = set()
    zm = terrain.h
    bmap = {b["id"]: b for b in geo["buildings"]}

    # --- custom landmarks ---
    objs += build_info_building(terrain, geo, mats, col)
    used.add(1422474847)
    objs.append(build_library(terrain, geo, mats, col))
    used.add(1422474848)
    objs.append(build_clock_tower(terrain, col, mats))
    objs.append(build_gym(terrain, geo, mats, col))
    used.add(1076344144)
    objs.append(build_culture_center(terrain, geo, mats, col))
    used.add(1381473266)
    objs += build_dorm7(terrain, geo, mats, col)
    used.add(375541049)
    objs.append(build_lab(terrain, geo, mats, col))
    used.add(1381450451)
    objs.append(build_canteen(terrain, geo, mats, col))
    used.add(375541048)

    def add_generic(bid, floors, fh, wall, trim, roof, **kw):
        b = bmap[bid]
        ring = b["ring"]
        base_z = terrain.min_h(ring) + 0.28
        r = _ccw(ring)
        if kw.pop("do_plinth", True):
            mb = MeshBuilder("plinth")
            plinth(mb, r, base_z, mats["paving_warm"], mats["wall_stone"], off=kw.get("plinth_off", .42 if bid in (309375777,309375780,309375781) else 1.8), thick=0.22)
            objs.append(mb.build(col, name=(CAMPUS_NAMED.get(bid, "建筑") + " · 台基")))
        ob = generic_building(col, mats, f"{bid}", ring, base_z, floors, fh, wall, trim, roof,
                              glass=kw.pop("glass", None), bay=kw.pop("bay", 3.6), style=kw.pop("style", "punched"),
                              win_ratio=kw.pop("win_ratio", 0.62), ground_win=kw.pop("ground_win", 0.74),
                              balconies=kw.pop("balconies", False), entrance=kw.pop("entrance", True),
                              roof_details=kw.pop("roof_details", True), name=kw.pop("name", None),
                              roof_overhang=kw.pop("roof_overhang", 0.0), pergola_frac=kw.pop("pergola_frac", 0.0),
                              corner_piers=kw.pop("corner_piers", False), vertical_fins=kw.pop("vertical_fins", False),
                              sign=kw.pop("sign", None), base_band=kw.pop("base_band", None),
                              side_piers_every=kw.pop("side_piers_every", 0), bands=kw.pop("bands", True),
                              roof_parapet=kw.pop("roof_parapet", 0.78))
        used.add(bid)
        return [ob] if ob is not None else []

    # 教学楼 A / C (ribbon academic blocks) & B (crescent with green roof)
    objs += add_generic(232559611, 5, 3.95, mats["wall_panel_warm"], mats["trim_white"], mats["roof_lightgrey"],
                        style="ribbon", glass=mats["glass_ribbon"], bay=4.1, roof_overhang=0.8,
                        corner_piers=True, side_piers_every=24.0, name="教学楼A区")
    objs += add_generic(1422474849, 5, 3.95, mats["wall_panel_white"], mats["trim_white"], mats["roof_lightgrey"],
                        style="ribbon", glass=mats["glass_ribbon"], bay=4.1, roof_overhang=1.4,
                        corner_piers=True, side_piers_every=26.0, name="教学楼C区")
    objs += add_generic(357023723, 2, 4.35, mats["wall_panel"], mats["trim_white"], mats["roof_lightgrey"],
                        style="ribbon", glass=mats["glass_blue"], bay=3.6, roof_overhang=1.8,
                        roof_details=False, entrance=True, name="教学楼B区 · 弧形裙楼")
    # 综合楼 (5F with blue curtain centre)
    objs += add_generic(232559719, 5, 3.9, mats["wall_panel"], mats["trim_white"], mats["roof_lightgrey"],
                        style="ribbon", glass=mats["glass_ribbon"], bay=3.9, roof_overhang=1.3,
                        corner_piers=True, name="综合楼")
    # 学生公寓 1-6
    for bid in (309375779, 309375778, 309375777, 309375780, 309375781, 375541046):
        objs += add_generic(bid, 6, 3.2, mats["wall_panel_white" if bid==309375780 else "dorm_body"], mats["trim_white"], mats["roof_bluegrey"],
                            style="punched", glass=mats["glass"], bay=3.8, win_ratio=0.50, ground_win=0.60,
                            balconies=False, roof_overhang=0.5, base_band=(mats["wall_panel" if bid==309375780 else "wall_stone"], 1.1),
                            name=CAMPUS_NAMED[bid])
    # 北侧科研楼
    objs += add_generic(232559731, 4, 3.9, mats["wall_panel"], mats["trim_white"], mats["roof_lightgrey"],
                        style="ribbon", glass=mats["glass_ribbon"], bay=4.0, roof_overhang=1.1, corner_piers=True,
                        name="北侧科研楼")

    # ---------------- remaining OSM buildings ----------------
    rng = random.Random(20261216)
    for b in geo["buildings"]:
        bid = b["id"]
        if bid in used:
            continue
        ring = b["ring"]
        c = _dc(ring)
        x0, y0, x1, y1 = bbox(ring)
        area = b["area"]
        kind = b["building"] or "yes"
        if c[0] < -820 or c[0] > 820 or c[1] < -920 or c[1] > 760:
            continue
        outer = not (-560 <= c[0] <= 590 and -560 <= c[1] <= 700)
        base_z = terrain.min_h(ring) + 0.25
        lv = b["levels"]
        if kind == "house":
            floors, fh = 2, 3.2
        elif kind == "kindergarten":
            floors, fh = 3, 3.8
        elif kind == "dormitory":
            floors, fh = 6, 3.2
        elif lv:
            floors, fh = max(1, min(lv, 12)), 3.7
        elif area > 2400:
            floors, fh = 4, 3.9
        elif area > 800:
            floors, fh = 5, 3.6
        elif area > 450:
            floors, fh = 4, 3.4
        else:
            floors, fh = 3, 3.25
        if outer and floors > 6:
            floors = 6
        if bid < 0 and -1400 < bid <= -1300:
            objs += add_generic(bid,3,3.2,mats["wall_warm"],mats["trim_white"],mats["roof_red"],
                                bay=3.4,roof_overhang=.4,entrance=False,do_plinth=False,name="东北住宅")
            continue
        if outer:
            # surrounding city: warm residential slabs with punched windows/balconies
            wall = rng.choice([mats["wall_warm"], mats["wall_cream"], mats["wall_panel_warm"], mats["wall_beige_plain"]])
            objs += add_generic(bid, floors, fh, wall, mats["trim_white"], mats["roof_grey"],
                                style="punched", bay=3.9, win_ratio=0.52, entrance=False,
                                roof_details=True, balconies=(floors >= 5), do_plinth=False, name="周边住宅")
        elif kind in ("residential", "house", "kindergarten") or area < 450:
            wall = rng.choice([mats["wall_panel_warm"], mats["wall_cream"], mats["wall_white"]])
            objs += add_generic(bid, floors, fh, wall, mats["trim_white"], mats["roof_lightgrey"],
                                style="punched", bay=3.5, win_ratio=0.55, entrance=(area > 380),
                                roof_details=False, do_plinth=False, plinth_off=1.0, name="校园住宅/公寓")
        else:
            wall = rng.choice([mats["wall_panel"], mats["wall_panel_warm"], mats["wall_panel_white"]])
            objs += add_generic(bid, floors, fh, wall, mats["trim_white"], mats["roof_lightgrey"],
                                style="ribbon", glass=mats["glass_ribbon"], bay=4.0, entrance=True,
                                roof_overhang=1.0, corner_piers=True, name="校园建筑")

    objs += build_context_city(geo, terrain, col, mats)
    return [o for o in objs if o is not None]


# ===========================================================================
# Surrounding city context (unlabelled scenery, outside OSM coverage)
# ===========================================================================
def build_context_city(geo, terrain, col, mats, seed=77):
    rng = random.Random(seed)
    zm = terrain.h
    road_segs = []
    for r in geo["roads"]:
        pts = r["line"]
        for a, b in zip(pts[:-1], pts[1:]):
            road_segs.append((a[0], a[1], b[0], b[1]))
    blds = geo["buildings"]
    clusters = [
        dict(x0=-980, x1=1010, y0=-1320, y1=-770, sx=94, sy=88, p=0.62, fl=(12, 24), brick=False),
        dict(x0=860, x1=1420, y0=-620, y1=560, sx=90, sy=96, p=0.55, fl=(8, 22), brick=False),
        dict(x0=-1400, x1=-860, y0=-420, y1=560, sx=96, sy=92, p=0.45, fl=(6, 18), brick=False),
        dict(x0=-760, x1=-420, y0=120, y1=560, sx=86, sy=86, p=0.42, fl=(4, 6), brick=True),
        dict(x0=-820, x1=-440, y0=-260, y1=90, sx=88, sy=86, p=0.36, fl=(4, 6), brick=True),
    ]
    objs = []
    cnt = 0

    def clear(x, y, rad):
        for (x0, y0, x1, y1) in road_segs:
            if min(x0, x1) - 24 < x < max(x0, x1) + 24 and min(y0, y1) - 24 < y < max(y0, y1) + 24:
                if dist_point_seg(x, y, x0, y0, x1, y1) < 20.0:
                    return False
        for b in blds:
            c = b["center"]
            if abs(c[0] - x) < rad + 62 and abs(c[1] - y) < rad + 62:
                if point_in_poly(x, y, b["ring"]):
                    return False
                for p in b["ring"]:
                    if math.hypot(p[0] - x, p[1] - y) < rad * 0.8:
                        return False
        return True

    for cl in clusters:
        y = cl["y0"]
        while y < cl["y1"]:
            x = cl["x0"]
            while x < cl["x1"]:
                if rng.random() < cl["p"]:
                    if cl["brick"]:
                        sx, sy = rng.uniform(34, 52), rng.uniform(15, 19)
                    else:
                        sx, sy = rng.uniform(26, 42), rng.uniform(15, 19)
                    cx = x + rng.uniform(-8, 8)
                    cy = y + rng.uniform(-8, 8)
                    ang = rng.uniform(-0.14, 0.14)
                    ca, sa = math.cos(ang), math.sin(ang)
                    ring = [(cx + (sx / 2) * a * ca - (sy / 2) * b * sa,
                             cy + (sx / 2) * a * sa + (sy / 2) * b * ca)
                            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                    if terrain.h(cx, cy) > 108.0:
                        x += cl["sx"]
                        continue
                    pts_c = [ring[0], ring[1], ring[2], ring[3], (cx, cy)]
                    if all(clear(px, py, 24) for px, py in (ring[0], ring[2], (cx, cy))) and \
                       not any(point_in_poly(px, py, b["ring"]) for b in blds
                               if abs(b["center"][0] - cx) < 95 and abs(b["center"][1] - cy) < 95
                               for px, py in pts_c):
                        fl = rng.randint(*cl["fl"])
                        gz = min(terrain.min_h(ring), zm(cx, cy) - 2.0) + 0.25
                        if cl["brick"]:
                            ob = generic_building(col, mats, f"ctxb{cnt}", ring, gz, fl, 4.2,
                                                  mats["wall_brick"], mats["trim_white"], mats["roof_grey_dark"],
                                                  glass=mats["glass"], bay=3.6, style="punched",
                                                  win_ratio=0.5, ground_win=0.55, entrance=False,
                                                  roof_details=False, roof_parapet=0.9,
                                                  name="周边院校 · 红砖楼")
                        else:
                            wall = rng.choice([mats["wall_warm"], mats["wall_cream"], mats["wall_beige_plain"], mats["wall_panel_warm"]])
                            ob = generic_building(col, mats, f"ctx{cnt}", ring, gz, fl, 3.25, wall,
                                                  mats["trim_white"], mats["roof_grey"], glass=mats["glass"],
                                                  bay=4.6, style="punched", win_ratio=0.55, ground_win=0.5,
                                                  entrance=False, roof_details=True, balconies=(fl >= 8),
                                                  name="城市背景 · 周边住宅")
                        if ob:
                            objs.append(ob)
                            cnt += 1
                x += cl["sx"]
            y += cl["sy"]
    return objs
