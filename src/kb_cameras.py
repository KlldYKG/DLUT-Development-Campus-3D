"""KB-Campus shot list v2 — 13 cameras aligned to the real campus landmarks."""
import math
import bpy
from mathutils import Vector

FPS = 30


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class Shot:
    def __init__(self, sid, title, sub, dur, fn, lens, notes=""):
        self.sid = sid
        self.title = title
        self.sub = sub
        self.dur = dur
        self.frames = int(round(dur * FPS))
        self.fn = fn
        self.lens = lens
        self.notes = notes


def make_shots(terrain):
    h = terrain.h
    shots = []

    # S01 片头 · 全校航拍
    def s01(t):
        e = smooth(t)
        x = 525 + (370 - 525) * e
        y = -680 + (-570 + 680) * e
        z = h(x, y) + 172 + (132 - 172) * e
        tx = 25 + (10 - 25) * e
        ty = 55 + (20 - 55) * e
        return (x, y, z), (tx, ty, h(tx, ty) + 12), 26.0
    shots.append(Shot("S01", "大连理工大学开发区校区", "图强路321号 · 大黑山南麓", 4.5, s01, 26.0,
                      "片头：东南高空缓推下降，校园与远处大黑山同框"))

    # S02 南门 · 校门广场
    def s02(t):
        e = smooth(t)
        x = -15 + (-7 + 15) * e
        y = -588 + (-581 + 588) * e
        z = h(x, y) + 5.3 + (4.2 - 5.3) * e
        tx, ty = -9.0, -555.0
        return (x, y, z), (tx, ty, h(-9, -555) + 5.5), 26.0
    shots.append(Shot("S02", "南门 · 校门广场", "图强路321号 · 腾飞雕塑、校名立体字与樱花大道", 4.0, s02, 28.0,
                      "沿图强路横移：白色校名立体字、腾飞雕塑花坛与樱花行"))

    # S03 信息楼 / 软件学院教学主楼
    def s03(t):
        e = smooth(t)
        x = 86 + (48 - 86) * e
        y = -530 + (-512 + 530) * e
        z = h(x, y) + 6.4 + (4.4 - 6.4) * e
        tx, ty = -4.0 + (4.0) * e, -431.0
        return (x, y, z), (tx, ty, h(tx, ty) + 10.5), 24.0
    shots.append(Shot("S03", "软件学院教学主楼 · 信息楼", "屋顶校名花架、蓝玻璃中庭与门前校名石、旗杆", 4.5, s03, 24.0,
                      "前草坪推进：170 m 长主楼、'大连理工大学软件学院' 屋顶红字、校名石、旗杆、铁艺围栏"))

    # S04 书韵广场 · 钟楼
    def s04(t):
        e = smooth(t)
        x = -38 + (-18 + 38) * e
        y = -362 + (-348 + 362) * e
        z = h(x, y) + 9.0 + 3.0 * e
        tx, ty = 40.0 + (34.0 - 40.0) * e, -312.0 + (-308.0 + 312.0) * e
        return (x, y, z), (tx, ty, h(tx, ty) + 25.5 - 1.0 * e), 22.5
    shots.append(Shot("S04", "书韵广场 · 钟楼", "放射铺装连接信息楼、钟楼与图书馆", 3.8, s04, 23.0,
                      "推进：放射铺装广场、钟楼塔身、图书馆鼓楼与信息楼"))

    # S05 图书馆
    def s05(t):
        e = smooth(t)
        az = math.radians(222 + (182 - 222) * e)
        R = 141 + (124 - 141) * e
        cx, cy = 90.0, -311.0
        x = cx + R * math.cos(az)
        y = cy + R * math.sin(az)
        z = 105.0 - 7.0 * e
        return (x, y, z), (90.0, -311.0, 85.5), 30.0
    shots.append(Shot("S05", "图书馆", "2004年建成开放 · 建筑面积1.7万平方米 · 椭圆圆台造型，四周玻璃墙体", 5.2, s05, 30.0,
                      "环绕：圆形玻璃鼓楼、白色环带屋顶与椭圆采光塔、西南平屋顶裙房"))

    # S06 双湖 · 环湖步道
    def s06(t):
        e = smooth(t)
        x = -86 + (-246 + 86) * e
        y = -438 + (-408 + 438) * e
        z = h(x, y) + 92 + 10 * e
        tx, ty = -124.0, -152.0
        return (x, y, z), (tx, ty, 80.6), 23.0
    shots.append(Shot("S06", "涌泉湖与思源湖", "环湖步道全长629米 · 铁红色沥青路面 · 2026年完成环境升级", 5.2, s06, 25.0,
                      "高空横移：两湖红色内环步道、花岗岩堤岸、庭院灯与座椅，南侧校名立体字广场"))

    # S07 学苑桥
    def s07(t):
        e = smooth(t)
        x = 202 + (240 - 202) * e
        y = -238 + (-204 + 238) * e
        z = h(x, y) + 24 - 7 * e
        tx, ty = 268.0, -128.0
        return (x, y, z), (tx, ty, h(tx, ty) + 12.5), 27.0
    shots.append(Shot("S07", "学苑桥", "一桥横跨学府大街，连接教学区与生活区", 4.2, s07, 27.0,
                      "斜向推进：白色拱桥、青色玻璃雨棚横跨学府大街"))

    # S08 教学楼 A/B/C · 樱兰书驿
    def s08(t):
        e = smooth(t)
        x = 302 + (224 - 302) * e
        y = -152 + (-182 + 152) * e
        z = h(x, y) + 62 - 12 * e
        tx, ty = 105.0, 25.0
        return (x, y, z), (tx, ty, h(tx, ty) + 8.0), 25.0
    shots.append(Shot("S08", "教学楼A/B/C区 · 樱兰书驿", "弧形教学楼环湖而布 · 教学楼南侧的三圆咬合阅读花园", 4.6, s08, 25.0,
                      "推进：弧形 B 区、A/C 区板楼与三圆咬合彩色沥青花园"))

    # S09 体育馆
    def s09(t):
        e = smooth(t)
        x = -288 + (-366 + 288) * e
        y = -254 + (-246 + 254) * e
        z = h(x, y) + 44 - 2 * e
        tx, ty = -360.0, -76.0
        return (x, y, z), (tx, ty, h(-360, -76) + 9.5), 24.0
    shots.append(Shot("S09", "体育馆", "2004年投入使用 · 2026年完成屋面、照明与东广场升级改造", 4.6, s09, 25.0,
                      "推进：白色飞翼屋面、蓝白格玻璃山墙、扇形大台阶、松柏列植与东侧豆沙粒广场"))

    # S10 田径场
    def s10(t):
        e = smooth(t)
        x = -452 + (-398 + 452) * e
        y = 142 + (196 - 142) * e
        z = h(x, y) + 44 + 8 * e
        tx, ty = -326.0, 72.0
        return (x, y, z), (tx, ty, h(tx, ty) + 7.0), 25.0
    shots.append(Shot("S10", "田径场", "2018年修缮启用 · 新建看台可容纳3972人", 4.2, s10, 25.0,
                      "弧线推进：西侧看台与弧形白色雨棚、主席台、400 m 塑胶跑道与条纹草坪"))

    # S11 憩苑 · 文化中心 · 第七公寓
    def s11(t):
        e = smooth(t)
        x = 204 + (262 - 204) * e
        y = -186 + (-198 + 186) * e
        z = h(x, y) + 50 - 8 * e
        tx, ty = 366.0, -56.0
        return (x, y, z), (tx, ty, h(tx, ty) + 21.0), 24.0
    shots.append(Shot("S11", "憩苑 · 学生文化中心 · 第七学生公寓", "第七学生公寓2024年2月验收，地上15层，设5部电梯", 5.0, s11, 24.0,
                      "航拍推进，展示七舍折角主楼、活动裙房、憩苑宿舍群与食堂"))

    # S12 二期草坪 · 锦屏山
    def s12(t):
        e = smooth(t)
        x = -566 + (-452 + 566) * e
        y = 614 + (532 - 614) * e
        z = h(x, y) + 62 - 10 * e
        tx, ty = -250.0, 332.0
        return (x, y, z), (tx, ty, h(tx, ty) + 10.0), 26.0
    shots.append(Shot("S12", "二期草坪 · 锦屏山", "二期场地绿化约15万平方米，草坪96,953平方米", 4.2, s12, 26.0,
                      "高空滑行：条纹大草坪、锦屏山针阔混交林带"))

    # S13 尾声航拍
    def s13(t):
        e = smooth(t)
        x = 112 + (326 - 112) * e
        y = -938 + (-820 + 938) * e
        z = h(x, y) + 130 + (196 - 130) * e
        tx = 26 + (10 - 26) * e
        ty = 76 + (110 - 76) * e
        return (x, y, z), (tx, ty, h(tx, ty) + 36.0), 23.0
    shots.append(Shot("S13", "大连理工大学开发区校区", "背靠大黑山，坐拥涌泉湖 · 2004年8月正式启用", 4.6, s13, 23.0,
                      "拉升收尾：由南向北越过校园，金鸡山余脉与大黑山为背景"))
    return shots


def build_cameras(scene, terrain, col, shots):
    total = 0
    frames = {}
    for sh in shots:
        cd = bpy.data.cameras.new(sh.sid + " · " + sh.title)
        cd.lens = sh.lens
        cd.sensor_width = 36.0
        cd.sensor_fit = "HORIZONTAL"
        cd.clip_start = 0.4
        cd.clip_end = 12000.0
        cam = bpy.data.objects.new(sh.sid + " · " + sh.title, cd)
        col.objects.link(cam)
        start = total + 1
        end = total + sh.frames
        frames[sh.sid] = (start, end)
        for f in range(sh.frames):
            t = f / max(1, sh.frames - 1)
            pos, tgt, lens = sh.fn(t)
            frame = start + f
            cam.location = pos
            d = Vector(tgt) - Vector(pos)
            cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler("XYZ")
            cd.lens = lens
            cam.keyframe_insert("location", frame=frame)
            cam.keyframe_insert("rotation_euler", frame=frame)
            cd.keyframe_insert("lens", frame=frame)
        for idb in (cam, cd):
            if idb.animation_data and idb.animation_data.action:
                for fc in idb.animation_data.action.fcurves:
                    for kp in fc.keyframe_points:
                        kp.interpolation = "LINEAR"
        m = scene.timeline_markers.new(f"{sh.sid} · {sh.title}", frame=start)
        m.camera = cam
        total = end
    scene.frame_start = 1
    scene.frame_end = total
    scene.camera = bpy.data.objects[shots[0].sid + " · " + shots[0].title]
    scene.render.fps = FPS
    return frames, total
