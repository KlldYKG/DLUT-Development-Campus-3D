"""KB-Campus materials, sky, lighting, Cycles render + compositor configuration.

Palette revised against 2023-2026 official campus photographs (see docs/REFERENCES.md):
modern light-grey / off-white panel buildings, blue glass curtain walls, white steel
trellises, circular glass library drum, beige stone gym with sweeping white roof.
"""
import os
import math
import bpy
from mathutils import Vector
from kb_common import srgb, make_mat, make_noisy_mat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def make_brick_mat(name, c1, c2, mortar, brick_w=0.5, row_h=0.25, offset=0.5,
                   scale=1.0, rough=0.82, mortar_size=0.025, bump=0.18,
                   squash=1.0):
    """Two-tone procedural brick / tile / panel grid using Brick Texture."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale * squash)
    bt = nt.nodes.new("ShaderNodeTexBrick")
    bt.inputs["Color1"].default_value = c1
    bt.inputs["Color2"].default_value = c2
    bt.inputs["Mortar"].default_value = mortar
    bt.inputs["Scale"].default_value = 1.0
    bt.inputs["Mortar Size"].default_value = mortar_size
    bt.inputs["Mortar Smooth"].default_value = 0.2
    bt.inputs["Bias"].default_value = 0.0
    bt.inputs["Brick Width"].default_value = brick_w
    bt.inputs["Row Height"].default_value = row_h
    bt.offset = offset
    bt.squash = squash
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], bt.inputs["Vector"])
    # add slight large-scale brightness variation
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.15 * scale
    nz.inputs["Detail"].default_value = 3.0
    mix = nt.nodes.new("ShaderNodeMixRGB")
    mix.blend_type = "MULTIPLY"
    mix.inputs["Fac"].default_value = 0.22
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(bt.outputs["Color"], mix.inputs["Color1"])
    nt.links.new(nz.outputs["Color"], mix.inputs["Color2"])
    nt.links.new(mix.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough
    if bump > 0:
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        bp.invert = True
        nt.links.new(bt.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m


def make_materials():
    M = {}
    A = M.__setitem__

    # ---- ground / terrain --------------------------------------------------
    A("terrain_near", make_noisy_mat("KB · 草地地表", srgb(62, 92, 44), srgb(96, 122, 58),
                                     scale=0.030, detail=7.0, rough=0.93, bump=0.35))
    A("terrain_far", make_noisy_mat("KB · 山体林地", srgb(30, 56, 36), srgb(70, 92, 52),
                                    scale=0.0075, detail=9.0, rough=0.96, bump=0.65))
    A("lawn", make_noisy_mat("KB · 草坪", srgb(72, 118, 46), srgb(102, 144, 60), scale=0.16, rough=0.9, bump=0.2))
    A("lawn_light", make_noisy_mat("KB · 草坪浅条", srgb(86, 132, 52), srgb(116, 156, 70), scale=0.16, rough=0.9, bump=0.2))
    A("lawn_dark", make_noisy_mat("KB · 草坪深条", srgb(62, 104, 42), srgb(88, 128, 54), scale=0.16, rough=0.9, bump=0.2))
    A("park_ground", make_noisy_mat("KB · 园路土面", srgb(120, 114, 92), srgb(142, 136, 108), scale=0.3, rough=0.95))
    A("paving_warm", make_noisy_mat("KB · 生活区铺装", srgb(160, 152, 138), srgb(180, 172, 158), scale=0.12, rough=0.86, bump=0.12))
    A("plaza", make_brick_mat("KB · 广场地砖", srgb(204, 198, 186), srgb(216, 210, 198), srgb(168, 160, 148),
                              brick_w=1.2, row_h=1.2, offset=0.5, scale=1.0, rough=0.8, mortar_size=0.02, bump=0.12))
    A("plaza_light", make_noisy_mat("KB · 浅色广场", srgb(196, 190, 178), srgb(216, 210, 198), scale=0.15, rough=0.82))
    A("plaza_red", make_noisy_mat("KB · 红陶铺装", srgb(146, 92, 72), srgb(174, 112, 86), scale=0.15, rough=0.82))
    A("plaza_cream", make_noisy_mat("KB · 米色铺装", srgb(196, 178, 150), srgb(214, 198, 170), scale=0.15, rough=0.82))
    A("paving_brick", make_brick_mat("KB · 红砖人行道", srgb(150, 76, 58), srgb(166, 88, 68), srgb(116, 108, 100),
                                     brick_w=0.24, row_h=0.12, offset=0.5, scale=1.0, rough=0.86, mortar_size=0.018, bump=0.22))
    A("granite", make_brick_mat("KB · 花岗岩", srgb(126, 126, 124), srgb(150, 148, 142), srgb(104, 104, 100),
                                brick_w=0.9, row_h=0.6, offset=0.5, scale=1.0, rough=0.8, mortar_size=0.015, bump=0.1))
    A("granite_light", make_noisy_mat("KB · 浅色石材", srgb(176, 174, 166), srgb(204, 200, 190), scale=0.8, rough=0.78))
    A("concrete", make_noisy_mat("KB · 混凝土", srgb(150, 148, 142), srgb(176, 172, 164), scale=0.5, rough=0.9))
    A("gravel_red", make_noisy_mat("KB · 豆沙粒面层", srgb(140, 102, 86), srgb(164, 122, 102), scale=3.0, rough=0.95, bump=0.3))
    A("stone_grey_light", make_noisy_mat("KB · 浅灰石材", srgb(164, 160, 150), srgb(188, 184, 172), scale=0.9, rough=0.85))
    A("stone_dark", make_noisy_mat("KB · 深灰石材", srgb(84, 86, 88), srgb(106, 108, 110), scale=0.9, rough=0.75))
    A("sidewalk", make_noisy_mat("KB · 人行道", srgb(164, 158, 148), srgb(186, 180, 168), scale=0.4, rough=0.88))
    A("asphalt", make_noisy_mat("KB · 沥青路面", srgb(52, 54, 58), srgb(74, 76, 80), scale=0.8, detail=8.0, rough=0.84, bump=0.18))
    A("asphalt_light", make_noisy_mat("KB · 浅色沥青", srgb(78, 80, 84), srgb(100, 102, 106), scale=0.8, detail=8.0, rough=0.86, bump=0.16))
    A("asphalt_sport", make_noisy_mat("KB · 彩色沥青", srgb(60, 84, 110), srgb(82, 108, 134), scale=1.0, rough=0.85))
    A("path", make_noisy_mat("KB · 园路", srgb(150, 136, 120), srgb(172, 156, 138), scale=0.5, rough=0.9))
    A("path_sand", make_noisy_mat("KB · 砂石园路", srgb(168, 154, 130), srgb(188, 174, 148), scale=0.7, rough=0.92))
    A("track_red", make_noisy_mat("KB · 铁红色沥青步道", srgb(172, 56, 36), srgb(204, 84, 52), scale=2.0, rough=0.8, bump=0.25))
    A("track_blue", make_noisy_mat("KB · 蓝色沥青步道", srgb(56, 92, 132), srgb(76, 114, 154), scale=2.0, rough=0.82, bump=0.2))
    A("track_yellow", make_noisy_mat("KB · 黄色沥青", srgb(188, 150, 56), srgb(208, 172, 76), scale=2.0, rough=0.84, bump=0.2))
    A("marking", make_mat("KB · 白色标线", srgb(236, 234, 226), rough=0.6))
    A("marking_yellow", make_mat("KB · 黄色标线", srgb(222, 178, 48), rough=0.6))
    A("white", make_mat("KB · 白漆", srgb(240, 240, 236), rough=0.55))
    A("orange", make_mat("KB · 篮筐", srgb(214, 92, 40), rough=0.5, metal=0.3))
    A("bike_red", make_noisy_mat("KB · 红色自行车道", srgb(150, 62, 48), srgb(178, 80, 60), scale=1.5, rough=0.86))

    # ---- water -------------------------------------------------------------
    wm = bpy.data.materials.new("KB · 湖水")
    wm.use_nodes = True
    nt = wm.node_tree
    b = nt.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = srgb(28, 72, 64)
    b.inputs["Roughness"].default_value = 0.045
    b.inputs["Metallic"].default_value = 0.12
    b.inputs["IOR"].default_value = 1.33
    b.inputs["Transmission Weight"].default_value = 0.10
    try:
        b.inputs["Coat Weight"].default_value = 0.55
        b.inputs["Coat Roughness"].default_value = 0.025
    except Exception:
        pass
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 0.55
    nz.inputs["Detail"].default_value = 4.0
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.09
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    A("water", wm)

    # ---- sports surfaces ---------------------------------------------------
    A("track_run", make_noisy_mat("KB · 塑胶跑道", srgb(150, 54, 42), srgb(180, 74, 56), scale=1.2, rough=0.85, bump=0.1))
    A("pitch_green", make_noisy_mat("KB · 足球场草坪", srgb(54, 108, 46), srgb(76, 126, 56), scale=0.3, rough=0.9, bump=0.15))
    A("pitch_green_light", make_noisy_mat("KB · 球场地块浅条", srgb(68, 122, 54), srgb(92, 140, 66), scale=0.3, rough=0.9, bump=0.15))
    A("court_blue", make_noisy_mat("KB · 球场蓝", srgb(44, 78, 122), srgb(60, 96, 144), scale=0.4, rough=0.8))
    A("court_red", make_noisy_mat("KB · 球场红", srgb(142, 62, 50), srgb(168, 78, 62), scale=0.4, rough=0.82))
    A("court_green", make_noisy_mat("KB · 球场绿", srgb(58, 104, 80), srgb(78, 122, 94), scale=0.4, rough=0.85))
    A("seat_blue", make_mat("KB · 看台座椅", srgb(36, 80, 140), rough=0.55))
    A("seat_white", make_mat("KB · 看台白椅", srgb(220, 222, 224), rough=0.55))
    A("light_panel", make_mat("KB · 灯板", srgb(248, 246, 236), rough=0.3, emission=srgb(255, 246, 220), emission_strength=1.2))

    # ---- walls -------------------------------------------------------------
    A("wall_panel", make_noisy_mat("KB · 浅灰铝板墙", srgb(190, 192, 190), srgb(212, 212, 208), scale=0.35, rough=0.62, metal=0.08))
    A("wall_panel_warm", make_noisy_mat("KB · 暖白铝板墙", srgb(200, 192, 178), srgb(220, 214, 200), scale=0.35, rough=0.65, metal=0.05))
    A("wall_panel_white", make_noisy_mat("KB · 白色铝板墙", srgb(214, 216, 214), srgb(232, 232, 228), scale=0.35, rough=0.58, metal=0.08))
    A("wall_cream", make_noisy_mat("KB · 米白墙面", srgb(204, 192, 172), srgb(224, 214, 196), scale=0.25, rough=0.78))
    A("wall_white", make_noisy_mat("KB · 白色墙面", srgb(216, 216, 212), srgb(232, 230, 224), scale=0.25, rough=0.75))
    A("wall_light", make_noisy_mat("KB · 浅灰墙面", srgb(186, 188, 188), srgb(208, 208, 204), scale=0.3, rough=0.78))
    A("wall_beige", make_brick_mat("KB · 米黄石材墙", srgb(194, 178, 150), srgb(206, 190, 162), srgb(170, 156, 132),
                                   brick_w=1.4, row_h=0.75, offset=0.5, scale=1.0, rough=0.8, mortar_size=0.012, bump=0.12))
    A("wall_beige_plain", make_noisy_mat("KB · 米黄墙面", srgb(196, 178, 148), srgb(218, 200, 170), scale=0.3, rough=0.82))
    A("wall_warm", make_noisy_mat("KB · 暖黄墙面", srgb(200, 172, 136), srgb(222, 194, 158), scale=0.3, rough=0.82))
    A("wall_stone", make_noisy_mat("KB · 基座石材", srgb(138, 132, 122), srgb(164, 156, 144), scale=0.5, rough=0.85))
    A("wall_red", make_noisy_mat("KB · 陶土红墙", srgb(142, 66, 50), srgb(168, 84, 62), scale=0.5, rough=0.82))
    A("wall_terracotta", make_noisy_mat("KB · 陶板暖墙", srgb(168, 96, 66), srgb(190, 116, 82), scale=0.5, rough=0.8))
    A("wall_brick", make_brick_mat("KB · 红砖墙", srgb(142, 68, 52), srgb(158, 80, 62), srgb(112, 104, 94),
                                   brick_w=0.24, row_h=0.08, offset=0.5, scale=1.0, rough=0.86, mortar_size=0.018, bump=0.25))
    A("wall_grey", make_mat("KB · 灰墙", srgb(138, 142, 146), rough=0.78))
    A("wall_darkgrey", make_noisy_mat("KB · 深灰幕墙板", srgb(86, 92, 100), srgb(104, 110, 118), scale=0.4, rough=0.55, metal=0.15))
    A("wall_blue", make_mat("KB · 蓝墙", srgb(96, 124, 156), rough=0.75))
    A("wall_bluegrey", make_noisy_mat("KB · 蓝灰金属墙", srgb(128, 142, 154), srgb(150, 164, 174), scale=0.3, rough=0.58, metal=0.2))
    A("dorm_body", make_noisy_mat("KB · 公寓暖白", srgb(200, 192, 178), srgb(222, 216, 204), scale=0.3, rough=0.84))
    A("trim_white", make_mat("KB · 白色线脚", srgb(232, 230, 222), rough=0.62))
    A("trim_light", make_mat("KB · 浅灰线脚", srgb(208, 208, 204), rough=0.6))
    A("frame_white", make_mat("KB · 白色钢构", srgb(236, 236, 232), rough=0.4, metal=0.15))
    A("steel_white", make_mat("KB · 白色钢构架", srgb(232, 234, 234), rough=0.35, metal=0.45))
    A("steel_silver", make_mat("KB · 银灰金属", srgb(188, 194, 200), rough=0.3, metal=0.75))
    A("metal_railing", make_mat("KB · 浅色栏杆", srgb(206, 208, 208), rough=0.4, metal=0.5))
    A("sign_red", make_mat("KB · 红色字牌", srgb(158, 34, 28), rough=0.5))
    A("sign_blue", make_mat("KB · 蓝底标识", srgb(28, 72, 132), rough=0.5))
    A("sign_text", make_mat("KB · 金色铭牌字", srgb(246, 236, 212), rough=0.32, metal=0.45,
                            emission=srgb(250, 240, 210), emission_strength=0.10))
    A("red_letter", make_mat("KB · 红色发光字", srgb(176, 34, 28), rough=0.42,
                             emission=srgb(210, 40, 32), emission_strength=0.35))
    A("white_letter", make_mat("KB · 白色立体字", srgb(240, 240, 236), rough=0.45))
    A("gold", make_mat("KB · 锻铜金", srgb(206, 160, 66), rough=0.28, metal=0.85))
    A("gold_dark", make_mat("KB · 暗铜金", srgb(150, 112, 46), rough=0.32, metal=0.8))
    A("sculpt_blue", make_mat("KB · 雕塑蓝", srgb(42, 96, 136), rough=0.3, metal=0.55))
    A("orange_sculpt", make_mat("KB · 雕塑橙", srgb(212, 96, 34), rough=0.42))

    # ---- roofs -------------------------------------------------------------
    # ---- R3 第六食堂 & 路面改造新增材质 ----
    A("tile_beige", make_brick_mat("KB · 食堂米黄面砖", srgb(176, 150, 110), srgb(194, 168, 128),
                                   srgb(206, 192, 166), brick_w=0.42, row_h=0.21, offset=0.5,
                                   mortar_size=0.006, rough=0.78, bump=0.22))
    A("stone_ashlar", make_brick_mat("KB · 粗凿花岗岩基座", srgb(104, 100, 92), srgb(132, 126, 114),
                                     srgb(58, 56, 52), brick_w=0.78, row_h=0.34, offset=0.5,
                                     mortar_size=0.028, rough=0.9, bump=0.55))
    A("band_cream", make_noisy_mat("KB · 米白腰线", srgb(214, 202, 176), srgb(232, 222, 198),
                                   scale=0.3, rough=0.68))
    A("plaster_beige", make_noisy_mat("KB · 食堂抹灰米黄", srgb(196, 180, 148), srgb(214, 198, 166),
                                      scale=0.8, rough=0.72))
    A("glass_tint", make_mat("KB · 茶灰反射玻璃", srgb(34, 54, 70), rough=0.055, metal=0.58, spec=0.92))
    A("green_perf", make_mat("KB · 绿色钢梯", srgb(52, 116, 86), rough=0.5, metal=0.35))
    A("asphalt_antislip", make_noisy_mat("KB · 铁红色防滑沥青", srgb(118, 54, 42), srgb(150, 76, 58),
                                         scale=1.4, rough=0.82, bump=0.28))
    A("paint_blue", make_mat("KB · 无障碍车位蓝", srgb(46, 94, 156), rough=0.6))
    A("hump_yellow", make_noisy_mat("KB · 减速带黄", srgb(214, 174, 52), srgb(232, 194, 74),
                                    scale=1.0, rough=0.66, bump=0.15))
    A("roof_white", make_mat("KB · 白色屋面", srgb(228, 230, 230), rough=0.38, metal=0.15))
    A("roof_white_rib", make_noisy_mat("KB · 白色压型屋面", srgb(214, 218, 220), srgb(236, 238, 238), scale=0.9, rough=0.34, metal=0.25, bump=0.25))
    A("metallic_white", make_mat("KB · 白色金属屋面", srgb(204, 208, 212), rough=0.35, metal=0.4))
    A("roof_grey", make_noisy_mat("KB · 灰色屋面", srgb(118, 122, 126), srgb(140, 144, 148), scale=0.2, rough=0.8))
    A("roof_lightgrey", make_noisy_mat("KB · 浅灰屋面", srgb(158, 162, 164), srgb(180, 182, 184), scale=0.2, rough=0.78))
    A("roof_grey_dark", make_mat("KB · 深灰屋面", srgb(74, 78, 84), rough=0.72))
    A("roof_red", make_noisy_mat("KB · 灰红瓦屋面", srgb(124, 76, 62), srgb(148, 94, 76), scale=0.5, rough=0.8))
    A("roof_metal", make_mat("KB · 金属屋面", srgb(132, 140, 148), rough=0.45, metal=0.5))
    A("roof_bluegrey", make_mat("KB · 蓝灰屋面", srgb(118, 132, 146), rough=0.5, metal=0.25))

    # ---- glass -------------------------------------------------------------
    A("glass", make_mat("KB · 窗玻璃", srgb(28, 44, 62), rough=0.04, metal=0.55, spec=0.92))
    A("glass_dark", make_mat("KB · 深色玻璃", srgb(16, 26, 38), rough=0.035, metal=0.55, spec=0.92))
    A("glass_blue", make_mat("KB · 蓝色幕墙玻璃", srgb(56, 106, 156), rough=0.035, metal=0.6, spec=0.96))
    A("glass_blue_light", make_mat("KB · 浅蓝幕墙玻璃", srgb(84, 134, 178), rough=0.035, metal=0.55, spec=0.96))
    A("glass_ribbon", make_mat("KB · 带窗玻璃", srgb(42, 72, 102), rough=0.04, metal=0.62, spec=0.96))
    A("glass_white", make_mat("KB · 白色幕墙板", srgb(212, 222, 230), rough=0.28, metal=0.1, spec=0.7))
    A("glass_teal", make_mat("KB · 青色雨棚玻璃", srgb(52, 168, 178),
                             rough=0.19, spec=0.45, alpha=0.48))
    A("glass_clear", make_mat("KB · 采光玻璃", srgb(140, 192, 208), rough=0.06, metal=0.4, spec=0.92))
    A("glass_dome", make_mat("KB · 穹顶玻璃", srgb(104, 156, 186), rough=0.07, metal=0.5, spec=0.92))

    # ---- metals / misc -----------------------------------------------------
    A("metal_light", make_mat("KB · 浅色金属", srgb(198, 200, 202), rough=0.4, metal=0.6))
    A("metal_dark", make_mat("KB · 深色金属", srgb(58, 62, 68), rough=0.45, metal=0.55))
    A("metal_grey", make_mat("KB · 设备灰", srgb(150, 152, 150), rough=0.55, metal=0.3))
    A("metal_door", make_mat("KB · 卷帘门", srgb(96, 104, 112), rough=0.5, metal=0.5))
    A("railing", make_mat("KB · 栏杆", srgb(96, 100, 104), rough=0.4, metal=0.6))
    A("fence", make_mat("KB · 围网", srgb(38, 62, 52), rough=0.7, metal=0.2, alpha=0.5))
    A("iron_fence", make_mat("KB · 铁艺围栏", srgb(38, 42, 46), rough=0.5, metal=0.5))
    A("red_stripe", make_mat("KB · 道闸红白杆", srgb(212, 60, 48), rough=0.5))
    A("rock", make_noisy_mat("KB · 景石", srgb(106, 100, 92), srgb(142, 134, 122), scale=0.6, rough=0.9, bump=0.45))
    A("rock_light", make_noisy_mat("KB · 浅色景石", srgb(142, 136, 126), srgb(176, 168, 154), scale=0.6, rough=0.9, bump=0.45))
    A("rock_pink", make_noisy_mat("KB · 肉红景石", srgb(152, 122, 110), srgb(184, 152, 136), scale=0.6, rough=0.9, bump=0.4))
    A("name_stone", make_noisy_mat("KB · 校名石", srgb(128, 126, 120), srgb(164, 160, 150), scale=0.5, rough=0.86, bump=0.5))
    A("soil", make_noisy_mat("KB · 种植土", srgb(92, 74, 56), srgb(116, 94, 72), scale=0.5, rough=0.95))
    A("wood", make_noisy_mat("KB · 防腐木", srgb(146, 104, 68), srgb(172, 128, 88), scale=1.2, rough=0.78, bump=0.25))
    A("lily", make_noisy_mat("KB · 睡莲浮叶", srgb(54, 96, 52), srgb(86, 124, 64), scale=2.0, rough=0.7))
    A("lamp_warm", make_mat("KB · 灯头", srgb(250, 244, 226), rough=0.35, emission=srgb(255, 236, 196), emission_strength=0.6))

    # ---- vegetation --------------------------------------------------------
    def leaf(name, c1, c2, scale=0.7, bump=0.45):
        return make_noisy_mat(name, c1, c2, scale=scale, detail=3.5, rough=0.88, bump=bump)

    A("leaf_dark", leaf("KB · 叶深绿", srgb(26, 62, 32), srgb(46, 86, 44)))
    A("leaf_mid", leaf("KB · 叶中绿", srgb(40, 88, 40), srgb(66, 114, 52)))
    A("leaf_light", leaf("KB · 叶亮绿", srgb(64, 112, 46), srgb(98, 140, 62)))
    A("leaf_olive", leaf("KB · 叶橄榄绿", srgb(78, 104, 46), srgb(106, 128, 58)))
    A("leaf_yellow", leaf("KB · 银杏黄绿", srgb(128, 146, 54), srgb(172, 172, 68)))
    A("leaf_lightgreen", leaf("KB · 嫩绿", srgb(96, 144, 60), srgb(132, 176, 78)))
    A("leaf_pine", leaf("KB · 松针绿", srgb(22, 60, 42), srgb(38, 82, 54), scale=1.2))
    A("leaf_pine_dark", leaf("KB · 深松绿", srgb(16, 46, 34), srgb(28, 64, 46), scale=1.2))
    A("leaf_spruce", leaf("KB · 云杉绿", srgb(24, 62, 46), srgb(42, 84, 60), scale=1.4))
    A("leaf_juniper", leaf("KB · 龙柏绿", srgb(28, 66, 46), srgb(48, 90, 62), scale=1.5))
    A("leaf_willow", leaf("KB · 垂柳绿", srgb(92, 136, 62), srgb(130, 168, 82)))
    A("leaf_redmaple", leaf("KB · 红叶李/红枫", srgb(118, 58, 46), srgb(156, 82, 58)))
    A("leaf_peach", make_noisy_mat("KB · 碧桃粉红", srgb(204, 92, 108), srgb(236, 140, 150), scale=1.5, rough=0.85, bump=0.3))
    A("leaf_pinklight", make_noisy_mat("KB · 浅粉花", srgb(230, 160, 172), srgb(248, 200, 204), scale=1.5, rough=0.85, bump=0.3))
    A("leaf_cherry", make_noisy_mat("KB · 樱花白粉", srgb(234, 202, 204), srgb(250, 232, 230), scale=1.5, rough=0.85, bump=0.3))
    A("leaf_cherry_pink", make_noisy_mat("KB · 樱花粉", srgb(228, 164, 178), srgb(246, 204, 210), scale=1.5, rough=0.85, bump=0.3))
    A("leaf_shrub", leaf("KB · 灌木绿", srgb(42, 84, 40), srgb(68, 110, 52), scale=1.2))
    A("leaf_shrub_red", leaf("KB · 红叶石楠", srgb(120, 48, 40), srgb(152, 68, 50), scale=1.2))
    A("bark", make_noisy_mat("KB · 树皮", srgb(72, 54, 42), srgb(100, 78, 58), scale=1.5, rough=0.92))
    A("bark_dark", make_noisy_mat("KB · 深色树皮", srgb(52, 42, 36), srgb(74, 60, 50), scale=1.5, rough=0.92))
    A("flower_purple", make_noisy_mat("KB · 二月兰", srgb(92, 78, 152), srgb(130, 112, 186), scale=1.2, rough=0.9, bump=0.2))
    A("flower_red", make_noisy_mat("KB · 红花", srgb(186, 52, 48), srgb(218, 92, 78), scale=1.5, rough=0.9))
    A("flower_yellow", make_noisy_mat("KB · 连翘黄花", srgb(214, 174, 52), srgb(236, 204, 92), scale=1.5, rough=0.9))
    A("flower_white", make_noisy_mat("KB · 白色花境", srgb(212, 204, 188), srgb(236, 230, 216), scale=1.5, rough=0.9))
    A("shrub", make_noisy_mat("KB · 花坛绿篱", srgb(40, 82, 42), srgb(66, 108, 54), scale=1.0, rough=0.9))
    A("hedge", make_noisy_mat("KB · 黄杨绿篱", srgb(38, 78, 40), srgb(62, 102, 52), scale=1.5, rough=0.9, bump=0.35))
    return M


# ---------------------------------------------------------------------------
def setup_world(scene, strength=0.78):
    world = bpy.data.worlds.new("KB · 晴空")
    world.use_nodes = True
    scene.world = world
    nt = world.node_tree
    bg = nt.nodes["Background"]
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    img = bpy.data.images.load(os.path.join(ROOT, "assets", "sky", "day_sky.png"))
    img.pack()
    img.filepath_raw = "//day_sky.png"
    for entry in img.packed_files:
        entry.filepath = img.filepath_raw
    env.image = img
    env.projection = "EQUIRECTANGULAR"
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    return world


def setup_sun(scene, az_deg=205.0, el_deg=42.0, energy=4.4):
    ld = bpy.data.lights.new("KB · 太阳", type="SUN")
    ld.energy = energy
    ld.color = (1.0, 0.93, 0.82)
    ld.angle = math.radians(1.3)
    ob = bpy.data.objects.new("KB · 太阳", ld)
    scene.collection.objects.link(ob)
    az, el = math.radians(az_deg), math.radians(el_deg)
    d = Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)))
    ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return ob


def setup_render(scene):
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    scene.render.fps = 30
    scene.render.fps_base = 1.0
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 15
    scene.render.film_transparent = False
    scene.render.use_motion_blur = False
    cy = scene.cycles
    cy.device = "CPU" if enable_gpu() == "CPU" else "GPU"
    cy.samples = 32
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.04
    cy.adaptive_min_samples = 8
    cy.use_denoising = True
    cy.denoiser = "OPENIMAGEDENOISE"
    cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cy.max_bounces = 5
    cy.diffuse_bounces = 2
    cy.glossy_bounces = 2
    cy.transmission_bounces = 3
    cy.transparent_max_bounces = 6
    cy.volume_bounces = 0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.use_fast_gi = False
    cy.preview_samples = 8
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.34
    scene.view_settings.gamma = 1.0
    scene.display_settings.display_device = "sRGB"


def setup_compositor(scene):
    """Subtle aerial-perspective haze driven by the Z pass + gentle warm grade."""
    try:
        scene.view_layers[0].use_pass_z = True
        scene.use_nodes = True
        nt = scene.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        rl = nt.nodes.new("CompositorNodeRLayers")
        comp = nt.nodes.new("CompositorNodeComposite")
        mr = nt.nodes.new("CompositorNodeMapRange")
        mr.inputs["From Min"].default_value = 500.0
        mr.inputs["From Max"].default_value = 2800.0
        mr.inputs["To Min"].default_value = 0.0
        mr.inputs["To Max"].default_value = 0.20
        mix = nt.nodes.new("CompositorNodeMixRGB")
        mix.blend_type = "MIX"
        try:
            mix.inputs[2].default_value = (0.60, 0.77, 0.95, 1.0)
            c1i, fai = 1, 0
        except Exception:
            mix.inputs["Color2"].default_value = (0.60, 0.77, 0.95, 1.0)
            c1i, fai = "Color1", "Fac"
        nt.links.new(rl.outputs["Depth"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Value"], mix.inputs[fai])
        nt.links.new(rl.outputs["Image"], mix.inputs[c1i])
        nt.links.new(mix.outputs["Image"], comp.inputs["Image"])
        scene.render.use_compositing = True
        return True
    except Exception as e:
        print("compositor setup skipped:", e)
        return False


def enable_gpu():
    """Only request a GPU when Cycles has enumerated an actual device."""
    if os.environ.get("KB_DEVICE", "").upper() == "CPU":
        return "CPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
        except (TypeError, ValueError, RuntimeError):
            continue
        if any(device.type == backend for device in prefs.devices):
            for device in prefs.devices:
                device.use = device.type == backend
            return backend
    return "CPU"
