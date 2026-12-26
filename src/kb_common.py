"""KB-Campus common helpers: materials, mesh building, geometry utilities."""
import math
import random
import numpy as np
import bpy

# ----------------------------------------------------------------------------
# colour helpers
# ----------------------------------------------------------------------------

def srgb(r, g, b):
    """sRGB 0-255 -> linear RGBA tuple for Principled inputs."""
    def f(c):
        c = c / 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), 1.0)


def make_mat(name, color, rough=0.75, metal=0.0, spec=0.5, transmission=0.0,
             ior=1.45, emission=None, emission_strength=0.0, alpha=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["IOR"].default_value = ior
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
    if emission is not None:
        b.inputs["Emission Color"].default_value = emission
        b.inputs["Emission Strength"].default_value = emission_strength
    return m


def make_noisy_mat(name, c1, c2, scale=0.02, detail=4.0, rough=0.85, bump=0.0,
                   rough_var=0.0, metal=0.0):
    """Principled material whose base colour is a procedural noise mix of c1/c2."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = 0.55
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = c1
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = c2
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if bump > 0:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


# ----------------------------------------------------------------------------
# mesh accumulation
# ----------------------------------------------------------------------------

class MeshBuilder:
    """Accumulates verts/faces with per-face material index."""

    def __init__(self, name):
        self.name = name
        self.verts = []
        self.faces = []
        self.face_mat = []
        self.smooth = []
        self.mats = []

    def mat_index(self, mat):
        if mat not in self.mats:
            self.mats.append(mat)
        return self.mats.index(mat)

    def add(self, verts, faces, mat=None, smooth=False):
        """verts: list of (x,y,z), faces: list of index tuples (local)."""
        off = len(self.verts)
        self.verts.extend(verts)
        mi = self.mat_index(mat) if mat is not None else 0
        for f in faces:
            self.faces.append(tuple(off + i for i in f))
            self.face_mat.append(mi)
            self.smooth.append(smooth)

    def add_multi(self, verts, faces_mats, smooth=False):
        """faces_mats: list of (indices, mat)."""
        off = len(self.verts)
        self.verts.extend(verts)
        for f, mat in faces_mats:
            self.faces.append(tuple(off + i for i in f))
            self.face_mat.append(self.mat_index(mat))
            self.smooth.append(smooth)

    def quad(self, p0, p1, p2, p3, mat=None, smooth=False):
        self.add([p0, p1, p2, p3], [(0, 1, 2, 3)], mat, smooth)

    def box(self, cx, cy, z0, sx, sy, sz, mat=None, rot_z=0.0, mat_top=None,
            smooth=False):
        """Axis aligned (optionally z-rotated) box."""
        hx, hy = sx / 2.0, sy / 2.0
        pts = [(-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy)]
        c, s = math.cos(rot_z), math.sin(rot_z)
        vs = []
        for z in (z0, z0 + sz):
            for x, y in pts:
                vs.append((cx + x * c - y * s, cy + x * s + y * c, z))
        fs = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
              (4, 5, 6, 7), (3, 2, 1, 0)]
        off = len(self.verts)
        self.verts.extend(vs)
        m = self.mat_index(mat)
        mt = self.mat_index(mat_top) if mat_top is not None else m
        for i, f in enumerate(fs):
            self.faces.append(tuple(off + k for k in f))
            self.face_mat.append(mt if i == 4 else m)
            self.smooth.append(smooth)

    def build(self, collection, parent=None, name=None):
        if not self.verts:
            return None
        me = bpy.data.meshes.new(self.name + "_mesh")
        me.from_pydata(self.verts, [], self.faces)
        me.update()
        if self.mats:
            for mt in self.mats:
                me.materials.append(mt)
            if len(self.mats) > 1 or True:
                for i, p in enumerate(me.polygons):
                    p.material_index = self.face_mat[i]
                    p.use_smooth = self.smooth[i]
        ob = bpy.data.objects.new(name or self.name, me)
        collection.objects.link(ob)
        if hasattr(self,"tree_records"):
            import json
            ob["tree_records"] = json.dumps(self.tree_records)

        if parent is not None:
            ob.parent = parent
        return ob


# ----------------------------------------------------------------------------
# 2D geometry
# ----------------------------------------------------------------------------

def poly_area(pts):
    s = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s * 0.5


def poly_centroid(pts):
    return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))


def point_in_poly(x, y, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def bbox(pts):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def dist_point_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist_point_ring(px, py, ring):
    d = 1e9
    n = len(ring)
    for i in range(n):
        a = ring[i]
        b = ring[(i + 1) % n]
        dd = dist_point_seg(px, py, a[0], a[1], b[0], b[1])
        if dd < d:
            d = dd
    return d


def offset_ring(pts, off):
    """Offset a polygon ring outward (positive) by shifting each vertex away from centroid
    plus per-edge normal average (works well for convex-ish rings)."""
    c = poly_centroid(pts)
    out = []
    for i, p in enumerate(pts):
        vx, vy = p[0] - c[0], p[1] - c[1]
        L = math.hypot(vx, vy) or 1.0
        out.append((p[0] + vx / L * off, p[1] + vy / L * off))
    return out


def offset_ring_normal(pts, off):
    """Robust polygon offset using averaged edge normals (positive = outward)."""
    pts = list(pts)
    if len(pts) > 3 and pts[0] == pts[-1]:
        pts = pts[:-1]
    n = len(pts)
    ccw = poly_area(pts) > 0
    out = []
    for i in range(n):
        p_prev = pts[(i - 1) % n]
        p = pts[i]
        p_next = pts[(i + 1) % n]
        n1 = _edge_normal(p_prev, p, ccw)
        n2 = _edge_normal(p, p_next, ccw)
        nx, ny = n1[0] + n2[0], n1[1] + n2[1]
        L = math.hypot(nx, ny) or 1.0
        # miter correction
        cos_half = max(0.35, (n1[0] * nx + n1[1] * ny) / L)
        d = off / cos_half
        out.append((p[0] + nx / L * d, p[1] + ny / L * d))
    return out


def _edge_normal(a, b, ccw):
    """Outward unit normal for an edge of a CCW (or CW) polygon."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1.0
    return (dy / L, -dx / L) if ccw else (-dy / L, dx / L)


def catmull_rom(points, samples_per_seg=6, closed=False):
    """Smooth polyline through control points."""
    pts = list(points)
    if len(pts) < 3:
        return pts
    if closed:
        ext = [pts[-1]] + pts + [pts[0], pts[1]]
    else:
        ext = [pts[0]] + pts + [pts[-1]]
    out = []
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for s in range(samples_per_seg):
            t = s / samples_per_seg
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    if not closed:
        out.append(pts[-1])
    return out


def resample_line(pts, step):
    """Resample polyline at ~step spacing -> list of (x, y)."""
    if len(pts) < 2:
        return []
    out = [pts[0]]
    acc = 0.0
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg < 1e-9:
            continue
        pos = step - acc
        while pos <= seg:
            t = pos / seg
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t))
            pos += step
        acc = (acc + seg) % step
    return out


def ellipse_ring(cx, cy, rx, ry, n=48, rot=0.0):
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, y = rx * math.cos(a), ry * math.sin(a)
        c, s = math.cos(rot), math.sin(rot)
        pts.append((cx + x * c - y * s, cy + x * s + y * c))
    return pts


def stadium_ring(cx, cy, half_len, r, n=20, axis='y'):
    """Stadium (discorectangle) outline centred cx,cy; long axis y by default."""
    pts = []
    # top semicircle
    for i in range(n + 1):
        a = math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + half_len + r * math.sin(a)))
    # bottom semicircle
    for i in range(n + 1):
        a = math.pi + math.pi * i / n
        pts.append((cx + r * math.cos(a), cy - half_len + r * math.sin(a)))
    if axis == 'x':
        pts = [(cy + (p[1] - cy), cx + (p[0] - cx)) for p in pts]  # swap about centre
        pts = [(p[0], p[1]) for p in pts]
    return pts


def ribbon(pts, width, closed=False, z_fn=None, z_off=0.0, width_fn=None):
    """Build a flat ribbon along polyline (list of (x,y)) rising by z_off above z_fn.
    Returns (verts, faces)."""
    n = len(pts)
    if n < 2:
        return [], []
    verts = []
    for i in range(n):
        if closed:
            p_prev = pts[(i - 1) % n]
            p_next = pts[(i + 1) % n]
            p = pts[i]
            tx, ty = p_next[0] - p_prev[0], p_next[1] - p_prev[1]
        else:
            if i == 0:
                tx, ty = pts[1][0] - pts[0][0], pts[1][1] - pts[0][1]
            elif i == n - 1:
                tx, ty = pts[-1][0] - pts[-2][0], pts[-1][1] - pts[-2][1]
            else:
                tx, ty = pts[i + 1][0] - pts[i - 1][0], pts[i + 1][1] - pts[i - 1][1]
            p = pts[i]
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        w = width_fn(i) if width_fn else width
        a = (p[0] + nx * w / 2, p[1] + ny * w / 2)
        b = (p[0] - nx * w / 2, p[1] - ny * w / 2)
        za = (z_fn(a[0], a[1]) if z_fn else 0.0) + z_off
        zb = (z_fn(b[0], b[1]) if z_fn else 0.0) + z_off
        verts.append((a[0], a[1], za))
        verts.append((b[0], b[1], zb))
    faces = []
    m = n if closed else n - 1
    for i in range(m):
        a0 = 2 * i
        a1 = 2 * ((i + 1) % n)
        faces.append((a0, a1, a1 + 1, a0 + 1))
    return verts, faces


def fill_ring(pts, z_fn=None, z_off=0.0, triangulate_fan=True):
    """Flat (terrain-following) polygon fill. Fan triangulation from centroid
    (works for star-shaped polygons; used for lakes/parks/plazas)."""
    cx, cy = poly_centroid(pts)
    verts = [(cx, cy, (z_fn(cx, cy) if z_fn else 0.0) + z_off)]
    for p in pts:
        verts.append((p[0], p[1], (z_fn(p[0], p[1]) if z_fn else 0.0) + z_off))
    faces = []
    n = len(pts)
    for i in range(n):
        faces.append((0, 1 + i, 1 + (i + 1) % n))
    return verts, faces


# ----------------------------------------------------------------------------
# icosphere template for tree crowns / rocks
# ----------------------------------------------------------------------------

def icosphere(subdiv=1):
    t = (1.0 + math.sqrt(5.0)) / 2.0
    vs = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0),
          (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
          (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    fs = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
          (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
          (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
          (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    L = math.sqrt(1 + t * t)
    vs = [tuple(c / L for c in v) for v in vs]
    for _ in range(subdiv):
        cache = {}
        nf = []

        def mid(a, b):
            key = (min(a, b), max(a, b))
            if key in cache:
                return cache[key]
            p = ((vs[a][0] + vs[b][0]) / 2, (vs[a][1] + vs[b][1]) / 2, (vs[a][2] + vs[b][2]) / 2)
            ln = math.sqrt(p[0] ** 2 + p[1] ** 2 + p[2] ** 2)
            vs.append((p[0] / ln, p[1] / ln, p[2] / ln))
            cache[key] = len(vs) - 1
            return cache[key]

        for a, b, c in fs:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        fs = nf
    return vs, fs


# ----------------------------------------------------------------------------
# 3D signage text (converted to mesh so no external font dependency remains)
# ----------------------------------------------------------------------------
import os as _os

_FONT_CANDIDATES = [
    r"C:/Windows/Fonts/msyhbd.ttc",
    r"C:/Windows/Fonts/simhei.ttf",
    r"C:/Windows/Fonts/msyh.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]


def add_sign_text(col, name, text, loc, rot, size, mat, extrude=0.05,
                  align="CENTER", spacing=1.02, font_path=None):
    """Create extruded 3D text facing along local +Z rotated by rot, then convert
    the font curve to a mesh so the .blend no longer depends on a system font."""
    fp = font_path or _os.environ.get("KB_FONT")
    if not fp:
        fp = next((p for p in _FONT_CANDIDATES if _os.path.isfile(p)), None)
    if not fp:
        print(f"WARNING: omitted sign {name}. Set KB_FONT to a Chinese font file.")
        return None
    try:
        font = bpy.data.fonts.load(fp, check_existing=True)
    except RuntimeError as error:
        raise RuntimeError(f"Cannot load {fp} for {name}. Check KB_FONT.") from error
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.font = font
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.space_character = spacing
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    ob.rotation_euler = rot
    cu.materials.append(mat)
    col.objects.link(ob)
    try:
        bpy.context.view_layer.update()
        for o in bpy.context.selected_objects:
            o.select_set(False)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.convert(target="MESH")
    except Exception as e:
        print("text convert warn", name, e)
    return ob


# ----------------------------------------------------------------------------
# extra primitives used by the detailed landmarks
# ----------------------------------------------------------------------------

def cyl(mb, x, y, z0, z1, r0, r1, mat, n=16, smooth=True, cap_top=True, cap_bot=False):
    """Vertical (possibly tapered) cylinder / cone frustum."""
    vs = []
    for z, r in ((z0, r0), (z1, r1)):
        for i in range(n):
            a = 2 * math.pi * i / n
            vs.append((x + math.cos(a) * r, y + math.sin(a) * r, z))
    faces = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mb.add(vs, faces, mat, smooth=smooth)
    if cap_top and r1 > 0.01:
        c = (x, y, z1)
        vs2 = [c] + [(x + math.cos(2 * math.pi * i / n) * r1, y + math.sin(2 * math.pi * i / n) * r1, z1) for i in range(n)]
        mb.add(vs2, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], mat)
    if cap_bot and r0 > 0.01:
        vs2 = [(x, y, z0)] + [(x + math.cos(2 * math.pi * i / n) * r0, y + math.sin(2 * math.pi * i / n) * r0, z0) for i in range(n)]
        mb.add(vs2, [(0, 1 + (i + 1) % n, 1 + i) for i in range(n)], mat)


def disc(mb, x, y, z, r, mat, n=24):
    vs = [(x, y, z)] + [(x + math.cos(2 * math.pi * i / n) * r, y + math.sin(2 * math.pi * i / n) * r, z) for i in range(n)]
    mb.add(vs, [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], mat)


def annulus(mb, x, y, z, r_in, r_out, mat, n=32, z_out=None):
    zo = z if z_out is None else z_out
    vs = [(x + math.cos(2 * math.pi * i / n) * r_in, y + math.sin(2 * math.pi * i / n) * r_in, z) for i in range(n)]
    vs += [(x + math.cos(2 * math.pi * i / n) * r_out, y + math.sin(2 * math.pi * i / n) * r_out, zo) for i in range(n)]
    mb.add(vs, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat, smooth=False)


def curved_roof_grid(mb, x0, x1, y0, y1, nx, ny, zfn, mat_top, mat_bot=None, thickness=0.45, mat_edge=None):
    """Double-sided parametric surface z = zfn(x, y) over a rectangular plan."""
    top, bot = [], []
    for i in range(nx + 1):
        x = x0 + (x1 - x0) * i / nx
        for j in range(ny + 1):
            y = y0 + (y1 - y0) * j / ny
            z = zfn(x, y)
            top.append((x, y, z))
            bot.append((x, y, z - thickness))
    faces = []
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j
            faces.append((a, a + 1, a + ny + 2, a + ny + 1))
    mb.add(top, faces, mat_top, smooth=True)
    if mat_bot is not None:
        mb.add(bot, [tuple(reversed(f)) for f in faces], mat_bot, smooth=True)
    if mat_edge is not None:
        per = [j for j in range(ny + 1)] + [i * (ny + 1) + ny for i in range(1, nx + 1)] + \
              [nx * (ny + 1) + j for j in range(ny - 1, -1, -1)] + [i * (ny + 1) for i in range(nx - 1, 0, -1)]
        for k in range(len(per)):
            a, b = per[k], per[(k + 1) % len(per)]
            mb.add([top[a], top[b], bot[b], bot[a]], [(0, 1, 2, 3)], mat_edge)


def box_between(mb, p0, p1, w, h, mat):
    """Rectangular prism along 3D segment p0->p1 (w across, h vertical-ish)."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    if L < 1e-6:
        return
    ux, uy, uz = dx / L, dy / L, dz / L
    sx, sy, sz = -uy, ux, 0.0
    sl = math.hypot(sx, sy) or 1.0
    sx, sy = sx / sl, sy / sl
    vx = uy * sz - uz * sy
    vy = uz * sx - ux * sz
    vz = ux * sy - uy * sx
    hw, hh = w / 2, h / 2
    corners = []
    for p in (p0, p1):
        for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            corners.append((p[0] + sx * a * hw + vx * b * hh,
                            p[1] + sy * a * hw + vy * b * hh,
                            p[2] + sz * a * hw + vz * b * hh))
    fs = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    mb.add(corners, fs, mat)


# ----------------------------------------------------------------------------
# R3 additions: rounded-rectangle pads, curved shells, signs for canteen & roads
# ----------------------------------------------------------------------------

def rounded_rect_ring(cx, cy, hx, hy, r, n=6):
    """CCW rounded rectangle outline (hx,hy are half extents, r corner radius)."""
    r = min(r, hx, hy)
    pts = []
    corners = ((cx + hx - r, cy + hy - r, 0.0),
               (cx - hx + r, cy + hy - r, math.pi / 2),
               (cx - hx + r, cy - hy + r, math.pi),
               (cx + hx - r, cy - hy + r, 3 * math.pi / 2))
    for ox, oy, a0 in corners:
        for k in range(n + 1):
            a = a0 + (math.pi / 2) * k / n
            pts.append((ox + math.cos(a) * r, oy + math.sin(a) * r))
    return pts


def ring_shell(mb, cx, cy, z0, z1, r0, r1, mat, n=48, top_mat=None, bottom=False):
    """Annular drum wall between radii r0 (at z0) and r1 (at z1) with top ring."""
    outer = [(cx + math.cos(2 * math.pi * i / n) * r1, cy + math.sin(2 * math.pi * i / n) * r1, z1) for i in range(n)]
    inner = [(cx + math.cos(2 * math.pi * i / n) * r0, cy + math.sin(2 * math.pi * i / n) * r0, z0) for i in range(n)]
    outer_b = [(x, y, z0) for x, y, _ in outer] if abs(r1 - r0) > 1e-3 else [(cx + math.cos(2 * math.pi * i / n) * r1,
             cy + math.sin(2 * math.pi * i / n) * r1, z0) for i in range(n)]
    top = [(cx + math.cos(2 * math.pi * i / n) * r1, cy + math.sin(2 * math.pi * i / n) * r1, z1) for i in range(n)]
    top_in = [(cx + math.cos(2 * math.pi * i / n) * r0, cy + math.sin(2 * math.pi * i / n) * r0, z1) for i in range(n)]
    # outer vertical shell
    mb.add(outer + outer_b, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat, smooth=True)
    # top ring
    mb.add(top + top_in, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], top_mat or mat, smooth=False)
    if bottom:
        mb.add(inner + top_in, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], top_mat or mat, smooth=False)


def drum_band(mb, cx, cy, z0, z1, r_in, r_out, mat, n=56):
    """Solid masonry band around a drum (outer face + top + underside)."""
    vs_o = [(cx + math.cos(2 * math.pi * i / n) * r_out, cy + math.sin(2 * math.pi * i / n) * r_out) for i in range(n)]
    vs_i = [(cx + math.cos(2 * math.pi * i / n) * r_in, cy + math.sin(2 * math.pi * i / n) * r_in) for i in range(n)]
    # outer wall
    mb.add([(x, y, z0) for x, y in vs_o] + [(x, y, z1) for x, y in vs_o],
           [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat, smooth=True)
    # top ring
    mb.add([(x, y, z1) for x, y in vs_i] + [(x, y, z1) for x, y in vs_o],
           [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat)
    # bottom ring
    mb.add([(x, y, z0) for x, y in vs_i] + [(x, y, z0) for x, y in vs_o],
           [(n + i, n + (i + 1) % n, (i + 1) % n, i) for i in range(n)], mat)
    # inner wall (soffit/return)
    mb.add([(x, y, z0) for x, y in vs_i] + [(x, y, z1) for x, y in vs_i],
           [((i + 1) % n, i, n + i, n + (i + 1) % n) for i in range(n)], mat, smooth=True)


def curved_glass(mb, cx, cy, z0, z1, r, mat, n=56, seg=0):
    """Open cylinder curtain wall (double-sided) segment range [seg, seg+n]."""
    vs = [(cx + math.cos(2 * math.pi * i / n) * r, cy + math.sin(2 * math.pi * i / n) * r, z0) for i in range(n)]
    vs += [(x, y, z1) for x, y, _ in vs]
    mb.add(vs, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], mat, smooth=True)
