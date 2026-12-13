"""轿车精模 v2：放样（loft）+ 细分曲面 + 面级玻璃，替代 v1 的"轮廓挤出 + 倒角"。

为什么换思路：
  v1 的车身是"二维侧视轮廓沿车宽挤出"，侧面必然是一张平板，翼子板/腰线/包围都没有曲面。
  v2 改成沿车身长度放一串横截面（圆角超椭圆环），桥接成壳，再上细分曲面——
  这样肩线是圆的、车头车尾是收的，才有真车那种"鼓起来"的体积感。
  玻璃不再是贴在车外的薄片，而是直接给座舱壳的一圈面指定玻璃材质，跟着曲率走。

用法：
  Blender --background --python scripts/blender/car_loft.py -- --car sedan --view hero
  view: hero / side / front / rear / plan
产物：
  renders/<car>_<view>.png
  assets/models/<car>_loft.glb
"""

import math
import os
import sys

import bmesh
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ------------------------------------------------------------------ 车型参数
CARS = {
    "sedan": dict(
        name="轿车 Sedan",
        paint=(0.045, 0.19, 0.50),
        # 车身下壳：(x, 半宽, 下沿 z, 上沿 z)
        body=[
            (-2.31, 0.400, 0.320, 0.500),
            (-2.27, 0.600, 0.270, 0.585),
            (-2.20, 0.730, 0.220, 0.645),
            (-2.08, 0.810, 0.190, 0.695),
            (-1.90, 0.860, 0.170, 0.735),
            (-1.60, 0.895, 0.160, 0.775),
            (-1.15, 0.900, 0.150, 0.800),
            (-0.60, 0.900, 0.150, 0.818),
            (0.00, 0.900, 0.150, 0.828),
            (0.60, 0.898, 0.150, 0.835),
            (1.15, 0.890, 0.160, 0.840),
            (1.60, 0.875, 0.180, 0.842),
            (1.90, 0.845, 0.210, 0.835),
            (2.10, 0.785, 0.250, 0.815),
            (2.22, 0.665, 0.300, 0.770),
            (2.30, 0.480, 0.360, 0.700),
        ],
        # 座舱上壳：(x, 半宽, 下沿 z, 上沿 z, 侧倾)
        cabin=[
            (-1.34, 0.700, 0.700, 0.760, 0.02),
            (-1.24, 0.840, 0.745, 0.900, 0.05),
            (-1.05, 0.880, 0.790, 1.070, 0.09),
            (-0.80, 0.886, 0.830, 1.230, 0.13),
            (-0.52, 0.884, 0.855, 1.330, 0.14),
            (0.00, 0.884, 0.855, 1.352, 0.14),
            (0.34, 0.880, 0.855, 1.348, 0.14),
            (0.62, 0.868, 0.855, 1.290, 0.13),
            (0.84, 0.848, 0.855, 1.150, 0.10),
            (1.00, 0.815, 0.855, 0.985, 0.06),
            (1.10, 0.790, 0.855, 0.845, 0.02),
        ],
        wheel_x=(-1.390, 1.390),
        wheel_r=0.355,
        wheel_w=0.245,
        lights=dict(head=(-2.215, 0.590, 0.585), tail=(2.275, 0.585, 0.660)),
    ),
    # 跑车：又长、又宽、又矮。车头是一个往下扎的尖，座舱压得很低
    "sports": dict(
        name="跑车 Sports",
        paint=(0.55, 0.05, 0.06),
        body=[
            (-2.28, 0.420, 0.300, 0.395),
            (-2.22, 0.640, 0.255, 0.455),
            (-2.08, 0.800, 0.215, 0.530),
            (-1.86, 0.890, 0.185, 0.590),
            (-1.50, 0.930, 0.170, 0.640),
            (-1.05, 0.945, 0.160, 0.680),
            (-0.50, 0.950, 0.155, 0.705),
            (0.10, 0.950, 0.155, 0.720),
            (0.70, 0.948, 0.160, 0.730),
            (1.25, 0.940, 0.170, 0.735),
            (1.75, 0.915, 0.185, 0.730),
            (2.05, 0.850, 0.215, 0.710),
            (2.20, 0.720, 0.255, 0.660),
            (2.28, 0.520, 0.310, 0.580),
        ],
        cabin=[
            (-1.10, 0.560, 0.700, 0.735, 0.02),
            (-0.98, 0.720, 0.715, 0.810, 0.04),
            (-0.80, 0.800, 0.725, 0.900, 0.08),
            (-0.55, 0.840, 0.735, 0.985, 0.11),
            (-0.25, 0.855, 0.740, 1.045, 0.13),
            (0.10, 0.855, 0.745, 1.070, 0.14),
            (0.45, 0.840, 0.750, 1.055, 0.13),
            (0.75, 0.810, 0.755, 1.000, 0.11),
            (1.00, 0.770, 0.760, 0.910, 0.08),
            (1.18, 0.700, 0.765, 0.820, 0.05),
            (1.28, 0.610, 0.770, 0.780, 0.02),
        ],
        wheel_x=(-1.420, 1.430),
        wheel_r=0.360,
        wheel_w=0.290,
        lights=dict(head=(-2.240, 0.620, 0.470), tail=(2.255, 0.640, 0.520)),
    ),
    # 敞篷车：车顶整块去掉，腰线一路平到车尾
    "convertible": dict(
        name="敞篷车 Convertible",
        paint=(0.86, 0.86, 0.83),
        body=[
            (-2.20, 0.420, 0.300, 0.470),
            (-2.14, 0.640, 0.260, 0.545),
            (-2.00, 0.800, 0.225, 0.600),
            (-1.78, 0.880, 0.195, 0.650),
            (-1.40, 0.915, 0.180, 0.690),
            (-0.95, 0.930, 0.170, 0.720),
            (-0.45, 0.930, 0.165, 0.735),
            (0.10, 0.930, 0.165, 0.740),
            (0.65, 0.925, 0.170, 0.735),
            (1.20, 0.915, 0.180, 0.725),
            (1.70, 0.890, 0.195, 0.710),
            (2.00, 0.830, 0.220, 0.690),
            (2.16, 0.700, 0.255, 0.640),
            (2.22, 0.500, 0.300, 0.560),
        ],
        cabin=[
            (-1.00, 0.600, 0.700, 0.720, 0.02),
            (0.40, 0.620, 0.720, 0.740, 0.02),
        ],
        wheel_x=(-1.400, 1.420),
        wheel_r=0.350,
        wheel_w=0.255,
        lights=dict(head=(-2.160, 0.610, 0.520), tail=(2.200, 0.620, 0.545)),
    ),
    # 皮卡：前半截是双排座驾驶室，后半截是敞开的货斗
    "pickup": dict(
        name="皮卡 Pickup",
        paint=(0.10, 0.26, 0.42),
        body=[
            (-2.52, 0.430, 0.300, 0.560),
            (-2.46, 0.640, 0.270, 0.650),
            (-2.34, 0.790, 0.245, 0.720),
            (-2.16, 0.880, 0.230, 0.790),
            (-1.90, 0.915, 0.225, 0.835),
            (-1.55, 0.925, 0.220, 0.865),
            (-1.10, 0.930, 0.220, 0.880),
            (-0.55, 0.930, 0.220, 0.890),
            (0.10, 0.930, 0.220, 0.895),
            (0.48, 0.925, 0.225, 0.895),
            (0.58, 0.880, 0.240, 0.880),
        ],
        cabin=[
            (-1.30, 0.560, 0.860, 0.900, 0.02),
            (-1.18, 0.760, 0.870, 0.990, 0.05),
            (-1.00, 0.840, 0.880, 1.120, 0.09),
            (-0.70, 0.870, 0.885, 1.310, 0.12),
            (-0.30, 0.870, 0.890, 1.385, 0.13),
            (0.10, 0.865, 0.895, 1.390, 0.13),
            (0.36, 0.840, 0.900, 1.340, 0.12),
            (0.52, 0.790, 0.905, 1.200, 0.08),
            (0.58, 0.700, 0.910, 1.020, 0.04),
        ],
        wheel_x=(-1.620, 1.760),
        wheel_r=0.400,
        wheel_w=0.300,
        lights=dict(head=(-2.420, 0.620, 0.640), tail=(2.760, 0.600, 0.760)),
    ),
}


# ------------------------------------------------------------------ 基础工具
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"


def new_material(name, base, metallic=0.0, rough=0.5, emission=None, coat=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*base, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    if coat:
        try:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.04
        except KeyError:
            pass
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 0.35
    return mat


def ring(w, zb, zt, seg=36, r_top=0.10, r_bot=0.05, tumble=0.0, belt=0.0):
    """一圈横截面：圆角矩形，并按"每段配额"布点。

    侧边、圆角、顶面各自分配固定数量的点，避免"顶面很长把侧边挤得只剩一排"，
    这样侧面才是一整片垂直面，车窗才有足够的面可以贴玻璃。
    """
    rt = min(r_top, (zt - zb) * 0.45)
    rb = min(r_bot, (zt - zb) * 0.35)
    w = max(w, rt + 1e-4)
    zb2 = zb + rb
    zt2 = zt - rt

    n_side = max(3, seg // 9)          # 侧边
    n_tr = max(4, seg // 6)            # 上圆角
    n_top = max(4, seg // 4 - 1)       # 顶面
    n_bl = max(2, seg // 12)           # 下圆角
    n_flat = seg - (2 * n_side + 2 * n_tr + n_top + 2 * n_bl)
    n_flat = max(1, n_flat)

    pts = []

    def line(a, b, n):
        for i in range(n):
            f = i / n
            pts.append((a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f))

    def arc(cy, cz, r, a0, a1, n):
        for i in range(n):
            a = a0 + (a1 - a0) * i / n
            pts.append((cy + r * math.cos(a), cz + r * math.sin(a)))

    line((w, zb2), (w, zt2), n_side)                       # 右侧竖直面
    arc(w - rt, zt2, rt, 0.0, math.pi / 2, n_tr)           # 右上圆角
    line((w - rt, zt), (-(w - rt), zt), n_top)             # 顶面
    arc(-(w - rt), zt2, rt, math.pi / 2, math.pi, n_tr)    # 左上圆角
    line((-w, zt2), (-w, zb2), n_side)                     # 左侧竖直面
    arc(-(w - rb), zb2, rb, math.pi, math.pi * 1.5, n_bl)  # 左下圆角
    line((-(w - rb), zb), ((w - rb), zb), n_flat)          # 底面
    arc(w - rb, zb2, rb, math.pi * 1.5, math.pi * 2, n_bl) # 右下圆角

    pts = pts[:seg]
    while len(pts) < seg:
        pts.append(pts[-1])

    if tumble:
        base = belt or zb
        span = max(zt - base, 1e-6)
        out = []
        for y, z in pts:
            k = max(0.0, min(1.0, (z - base) / span))
            out.append((y * (1.0 - tumble * (k ** 1.3)), z))
        pts = out
    return pts


def loft(name, stations, mat, seg=36, subsurf=2, r_top=0.10, r_bot=0.05, tumble_key=None):
    """把一串横截面桥接成壳，两端用扇形收口。"""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    rings = []
    for st in stations:
        x, w, zb, zt = st[0], st[1], st[2], st[3]
        tum = st[4] if (tumble_key is not None and len(st) > 4) else 0.0
        rt = st[5] if len(st) > 5 else 0.10
        rb = st[6] if len(st) > 6 else 0.05
        pts = ring(w, zb, zt, seg=seg, r_top=rt, r_bot=rb, tumble=tum, belt=0.86)
        rings.append([bm.verts.new((x, y, z)) for y, z in pts])

    for a, b in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((a[i], a[j], b[j], b[i]))

    for r, st in ((rings[0], stations[0]), (rings[-1], stations[-1])):
        x, w, zb, zt = st[0], st[1], st[2], st[3]
        hub = bm.verts.new((x, 0.0, (zb + zt) / 2.0))
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((r[i], r[j], hub) if r is rings[0] else (r[j], r[i], hub))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat)
    if subsurf:
        sub = obj.modifiers.new("Subsurf", "SUBSURF")
        sub.levels = subsurf
        sub.render_levels = subsurf
    return obj


def apply_mods(obj):
    bpy.context.view_layer.objects.active = obj
    for m in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=m.name)
        except RuntimeError:
            pass


def smooth(obj, angle=52):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    except Exception:
        bpy.ops.object.shade_smooth()
    obj.select_set(False)


def cut_arches(body, wheel_x, radius, depth):
    for x in wheel_x:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=64, radius=radius + 0.045, depth=depth,
            location=(x, 0, radius), rotation=(math.radians(90), 0, 0))
        cutter = bpy.context.object
        mod = body.modifiers.new("arch", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = cutter
        mod.solver = "EXACT"
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter, do_unlink=True)


def paint_glass(cabin, glass_mat, seg=36, col_max=10):
    """给座舱壳贴玻璃：按"行列号"选面，边界正好落在网格环上。

    环上配额：右侧直 0–3 / 右上圆角 4–9 / 顶面 10–17 / 左上圆角 18–23 /
             左侧直 24–27 / 左下 28–30 / 底面 31–32 / 右下 33–35
    侧窗取两侧竖直面 + 一圈肩圆角；前后挡取顶面（前 0–4 列、后 7–9 列）。
    """
    cabin.data.materials.append(glass_mat)
    gi = len(cabin.data.materials) - 1
    side = set(range(0, 5)) | set(range(23, 28))
    top = set(range(10, 18))
    for poly in cabin.data.polygons:
        col, row = divmod(poly.index, seg)
        if col > col_max:
            continue
        if row in side or (row in top and (col <= 4 or 7 <= col <= 9)):
            poly.material_index = gi


def paint_trim(body, trim_mat, z_max=0.235):
    """车身最下面一圈涂成黑色塑料护板（下包围），替换之前会悬空的压条。"""
    body.data.materials.append(trim_mat)
    gi = len(body.data.materials) - 1
    for poly in body.data.polygons:
        if poly.center.z <= z_max:
            poly.material_index = gi


def make_wheel(x, r, w, tire_mat, rim_mat, y_center):
    bpy.ops.mesh.primitive_cylinder_add(vertices=56, radius=r, depth=w,
                                        location=(x, y_center, r),
                                        rotation=(math.radians(90), 0, 0))
    tire = bpy.context.object
    tire.data.materials.append(tire_mat)
    b = tire.modifiers.new("Bevel", "BEVEL")
    b.width = 0.05
    b.segments = 4
    apply_mods(tire)
    smooth(tire)

    side = 1.0 if y_center > 0 else -1.0
    face_y = y_center + side * (w / 2 + 0.002)

    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=r * 0.63, depth=0.03,
                                        location=(x, face_y, r),
                                        rotation=(math.radians(90), 0, 0))
    disc = bpy.context.object
    disc.data.materials.append(rim_mat)
    bpy.ops.object.modifier_add(type="BEVEL")
    disc.modifiers["Bevel"].width = 0.012
    apply_mods(disc)
    smooth(disc)

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=r * 0.72, depth=0.012,
                                        location=(x, face_y - side * 0.012, r),
                                        rotation=(math.radians(90), 0, 0))
    lip = bpy.context.object
    lip.data.materials.append(tire_mat)

    for k in range(5):
        ang = math.radians(k * 72)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(x, face_y + side * 0.014, r))
        spoke = bpy.context.object
        spoke.scale = (r * 0.50, 0.014, 0.035)
        spoke.rotation_euler = (0, ang, 0)
        spoke.location = (x + math.cos(ang) * r * 0.26, face_y + side * 0.014,
                          r + math.sin(ang) * r * 0.26)
        spoke.data.materials.append(rim_mat)

    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=r * 0.16, depth=0.03,
                                        location=(x, face_y + side * 0.02, r),
                                        rotation=(math.radians(90), 0, 0))
    hub = bpy.context.object
    hub.data.materials.append(rim_mat)
    smooth(hub)


def round_box(name, loc, scale, mat, bevel=0.02):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b = obj.modifiers.new("Bevel", "BEVEL")
    b.width = bevel
    b.segments = 3
    apply_mods(obj)
    smooth(obj)
    obj.data.materials.append(mat)
    return obj


# ------------------------------------------------------------------ 组装
def build(car_key):
    cfg = CARS[car_key]
    clear_scene()

    paint = new_material("paint", cfg["paint"], metallic=0.42, rough=0.24, coat=1.0)
    glass = new_material("glass", (0.016, 0.021, 0.030), metallic=0.0, rough=0.10)
    rubber = new_material("tire", (0.018, 0.018, 0.020), rough=0.88)
    chrome = new_material("chrome", (0.78, 0.80, 0.84), metallic=1.0, rough=0.16)
    trim = new_material("trim", (0.022, 0.022, 0.024), rough=0.55)
    lamp = new_material("lamp", (0.80, 0.83, 0.86), rough=0.10, emission=(0.85, 0.88, 0.95))
    tail = new_material("tail", (0.55, 0.02, 0.02), rough=0.25, emission=(0.9, 0.05, 0.05))
    ground_mat = new_material("ground", (0.255, 0.265, 0.285), rough=1.0)

    body = loft("body", cfg["body"], paint, subsurf=2, r_top=0.15, r_bot=0.05)
    paint_trim(body, trim)
    apply_mods(body)
    cut_arches(body, cfg["wheel_x"], cfg["wheel_r"], 2.6)
    smooth(body, 46)

    cabin = loft("cabin", cfg["cabin"], paint, subsurf=2, r_top=0.075, r_bot=0.03,
                 tumble_key=4)
    paint_glass(cabin, glass)          # 必须先选面，再应用细分，否则面号对不上
    apply_mods(cabin)
    smooth(cabin, 44)

    r = cfg["wheel_r"]
    w = cfg["wheel_w"]
    half = cfg["body"][len(cfg["body"]) // 2][1]
    for x in cfg["wheel_x"]:
        for sgn in (1, -1):
            make_wheel(x, r, w, rubber, chrome, sgn * (half - w * 0.40))

    hx, hy, hz = cfg["lights"]["head"]
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0,
                                             location=(hx, side * hy, hz))
        hl = bpy.context.object
        hl.scale = (0.045, 0.155, 0.048)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        smooth(hl)
        hl.data.materials.append(lamp)

    round_box("grille", (hx - 0.10, 0, hz - 0.075), (0.04, 0.30, 0.058), trim, 0.016)
    round_box("intake", (hx - 0.075, 0, 0.355), (0.045, 0.40, 0.06), trim, 0.018)
    round_box("plate", (hx - 0.03, 0, 0.44), (0.03, 0.15, 0.045), chrome, 0.008)

    tx, ty, tz = cfg["lights"]["tail"]
    for side in (-1, 1):
        round_box("tail", (tx, side * ty, tz), (0.05, 0.14, 0.06), tail, 0.018)

    # 后视镜（带连接臂，别悬空）
    for side in (-1, 1):
        round_box("mirror_arm", (-0.62, side * 0.885, 0.905), (0.05, 0.05, 0.018), trim, 0.008)
        round_box("mirror", (-0.60, side * 0.955, 0.925), (0.055, 0.075, 0.042), trim, 0.016)

    # 门把手
    for side in (-1, 1):
        for hx0 in (-0.34, 0.30):
            round_box("handle", (hx0, side * 0.902, 0.792), (0.075, 0.012, 0.017), chrome, 0.006)

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(ground_mat)

    setup_lighting()
    return cfg


def setup_lighting():
    def area(loc, rot, energy, size):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lt = bpy.context.object
        lt.data.energy = energy
        lt.data.size = size
        lt.rotation_euler = [math.radians(a) for a in rot]
        return lt

    area((-3.8, -5.4, 5.2), (30, 4, 32), 420, 8.5)     # 主光
    area((6.0, -2.6, 3.0), (54, 0, -52), 200, 7.0)     # 侧补
    area((0.8, 6.2, 4.0), (60, 0, 184), 480, 5.0)      # 轮廓光

    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.10, 0.115, 0.135, 1)
    bg.inputs[1].default_value = 0.75
    bpy.context.scene.world = world


VIEWS = {
    "hero": (-6.3, -5.0, 2.20),
    "side": (0.0, -10.6, 1.02),
    "front": (-10.6, 0.0, 1.02),
    "rear": (8.6, 5.0, 2.10),
    "plan": (0.0, -0.001, 11.0),
}


def setup_camera(view="hero"):
    bpy.ops.object.camera_add(location=VIEWS.get(view, VIEWS["hero"]))
    cam = bpy.context.object
    cam.data.lens = 58 if view in ("side", "front") else 62
    target = bpy.data.objects.new("aim", None)
    bpy.context.collection.objects.link(target)
    target.location = (0.0, 0, 0.72)
    c = cam.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    bpy.context.scene.camera = cam


def render_and_export(car_key, view="hero"):
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = 96
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 1000
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass

    os.makedirs(os.path.join(ROOT, "renders"), exist_ok=True)
    scene.render.filepath = os.path.join(ROOT, "renders", f"{car_key}_loft_{view}.png")
    bpy.ops.render.render(write_still=True)

    # 导出前移除摄影棚地面，否则它会跟着车进 GLB、在网页里投出大面积阴影
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)

    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(ROOT, "assets", "models", f"{car_key}_loft.glb"),
        export_format="GLB",
        export_apply=True,
        use_selection=False,
    )


def main():
    argv = sys.argv
    car_key, view = "sedan", "hero"
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if "--car" in rest:
            car_key = rest[rest.index("--car") + 1]
        if "--view" in rest:
            view = rest[rest.index("--view") + 1]
    build(car_key)
    setup_camera(view)
    render_and_export(car_key, view)
    print(f"[car_loft] done: {car_key} / {view}")


if __name__ == "__main__":
    main()