"""警车（真建模 v2）：黑色涂装 + 黑白棋盘条纹 + 车顶红蓝警灯。

可动分件（GLB 节点名，原点都在铰链上）：
  door_FL / door_FR / door_RL / door_RR  四门（绕竖直轴）
  hood                                   前盖（铰链靠车厢，前端抬起）
  trunk                                  后盖（铰链靠车厢，后端抬起）

朝向和其它车一致：车头在 -X，z 向上，y 左右。
复用 car_loft 的放样车身、玻璃、轮子、灯光与摄影棚工具。

用法：
  Blender --background --python scripts/blender/police.py -- --view hero [--open]
产物：
  renders/police_<view>[_open].png
  assets/models/police.glb
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_loft as cl  # noqa: E402

ROOT = cl.ROOT

# 车身下壳：(x, 半宽, 下沿 z, 上沿 z)
BODY = [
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
]
# 座舱上壳：(x, 半宽, 下沿 z, 上沿 z, 侧倾)
CABIN = [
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
]
WHEEL_X = (-1.390, 1.390)
WHEEL_R, WHEEL_W = 0.355, 0.245
LIGHTS = dict(head=(-2.215, 0.590, 0.585), tail=(2.275, 0.585, 0.660))

# 门/盖开口（世界坐标）
DOORS = dict(
    door_FL=dict(x=(-0.62, 0.10), z=(0.32, 0.82), side=-1, hinge="front"),
    door_FR=dict(x=(-0.62, 0.10), z=(0.32, 0.82), side=1, hinge="front"),
    door_RL=dict(x=(0.16, 0.84), z=(0.32, 0.82), side=-1, hinge="rear"),
    door_RR=dict(x=(0.16, 0.84), z=(0.32, 0.82), side=1, hinge="rear"),
)
HOOD = dict(x=(-2.08, -1.38), z=(0.70, 0.80), hinge="rear")
TRUNK = dict(x=(1.16, 2.08), z=(0.72, 0.78), hinge="front")


def panel(name, hinge, center, size, mat, bevel=0.012):
    """以 hinge 为原点建一块板：几何相对原点偏移，物体位置=铰链点。"""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    off = Vector((center[0] - hinge[0], center[1] - hinge[1], center[2] - hinge[2]))
    for v in bm.verts:
        v.co.x = v.co.x * size[0] + off.x
        v.co.y = v.co.y * size[1] + off.y
        v.co.z = v.co.z * size[2] + off.z
    bm.to_mesh(mesh)
    bm.free()

    obj.location = hinge
    b = obj.modifiers.new("Bevel", "BEVEL")
    b.width = bevel
    b.segments = 2
    obj.data.materials.append(mat)
    cl.smooth(obj, 40)
    return obj


def checker_stripe(body, paint, white, black):
    """车身侧面黑白棋盘条纹：一条深色压条 + 交错方块，贴着两侧曲面。"""
    for s in (-1, 1):
        cl.round_box("stripe_base", (-0.55, s * 0.905, 0.720), (1.18, 0.03, 0.16), black, 0.012)
        cells = 8
        x0, x1 = -1.10, 0.05
        step = (x1 - x0) / cells
        for i in range(cells):
            x = x0 + step * (i + 0.5)
            mat = white if i % 2 == 0 else black
            cl.round_box("stripe_cell", (x, s * 0.908, 0.720),
                         (step - 0.012, 0.035, 0.155), mat, 0.010)


def build():
    cl.clear_scene()
    paint = cl.new_material("paint", (0.90, 0.91, 0.92), metallic=0.20, rough=0.28, coat=1.0)
    glass = cl.make_glass()
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.88)
    chrome = cl.new_material("chrome", (0.78, 0.80, 0.84), metallic=1.0, rough=0.16)
    trim = cl.new_material("trim", (0.022, 0.022, 0.024), rough=0.55)
    white = cl.new_material("white", (0.90, 0.91, 0.92), rough=0.35)
    lamp = cl.new_material("lamp", (0.80, 0.83, 0.86), rough=0.10, emission=(0.85, 0.88, 0.95))
    tail = cl.new_material("tail", (0.55, 0.02, 0.02), rough=0.25, emission=(0.9, 0.05, 0.05))
    beaconR = cl.new_material("beaconR", (0.7, 0.03, 0.03), rough=0.20, emission=(1.0, 0.08, 0.06))
    beaconB = cl.new_material("beaconB", (0.03, 0.10, 0.6), rough=0.20, emission=(0.10, 0.35, 1.0))

    # ---- 车身 + 座舱
    body = cl.loft("body", BODY, paint, subsurf=2, r_top=0.15, r_bot=0.05)
    cl.paint_trim(body, trim)
    cl.apply_mods(body)
    cl.cut_arches(body, WHEEL_X, WHEEL_R, 2.6)
    cl.smooth(body, 46)

    cabin = cl.loft("cabin", CABIN, paint, subsurf=2, r_top=0.075, r_bot=0.03, tumble_key=4)
    cl.paint_glass(cabin, glass)
    cl.apply_mods(cabin)
    cl.smooth(cabin, 44)

    # ---- 侧面棋盘条纹（留在车身，不跟随门板）
    checker_stripe(body, paint, white, trim)

    parts = {}

    # ---- 四门
    for name, o in DOORS.items():
        x0, x1 = o["x"]
        z0, z1 = o["z"]
        s = o["side"]
        hx = x0 if o["hinge"] == "front" else x1
        hinge = (hx, s * 0.885, z0)
        center = ((x0 + x1) / 2, s * 0.885, (z0 + z1) / 2)
        parts[name] = panel(name, hinge, center, (x1 - x0, 0.10, z1 - z0), paint, 0.02)
        # 门把手贴在门板上，跟着门一起转
        hx_mid = x0 + 0.10 if o["hinge"] == "front" else x1 - 0.10
        handle = cl.round_box("handle", (hx_mid, s * 0.945, 0.792), (0.075, 0.012, 0.017), chrome, 0.006)
        bpy.ops.object.select_all(action='DESELECT')
        handle.select_set(True)
        parts[name].select_set(True)
        bpy.context.view_layer.objects.active = parts[name]
        bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
        bpy.ops.object.select_all(action='DESELECT')

    # ---- 前盖 / 后盖
    hx0, hx1 = HOOD["x"]
    hz0, hz1 = HOOD["z"]
    hhinge = hx1 if HOOD["hinge"] == "rear" else hx0
    parts["hood"] = panel(
        "hood", (hhinge, 0, hz1), ((hx0 + hx1) / 2, 0, (hz0 + hz1) / 2),
        (hx1 - hx0, 1.56, 0.06), paint, 0.015)

    tx0, tx1 = TRUNK["x"]
    tz0, tz1 = TRUNK["z"]
    thinge = tx0 if TRUNK["hinge"] == "front" else tx1
    parts["trunk"] = panel(
        "trunk", (thinge, 0, tz1), ((tx0 + tx1) / 2, 0, (tz0 + tz1) / 2),
        (tx1 - tx0, 1.46, 0.06), paint, 0.015)

    # ---- 轮子
    half = BODY[len(BODY) // 2][1]
    for x in WHEEL_X:
        for sgn in (1, -1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, chrome, sgn * (half - WHEEL_W * 0.40))

    # ---- 大灯 / 格栅 / 保险杠 / 尾灯
    hx, hy, hz = LIGHTS["head"]
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0,
                                             location=(hx, side * hy, hz))
        hl = bpy.context.object
        hl.scale = (0.045, 0.155, 0.048)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        cl.smooth(hl)
        hl.data.materials.append(lamp)
    cl.round_box("grille", (hx - 0.10, 0, hz - 0.075), (0.04, 0.30, 0.058), trim, 0.016)
    cl.round_box("bumper", (hx - 0.06, 0, 0.42), (0.14, 1.70, 0.20), trim, 0.02)
    tx, ty, tz = LIGHTS["tail"]
    for side in (-1, 1):
        cl.round_box("tail", (tx, side * ty, tz), (0.05, 0.14, 0.06), tail, 0.018)

    # ---- 后视镜
    for side in (-1, 1):
        cl.round_box("mirror_arm", (-0.62, side * 0.885, 0.905), (0.05, 0.05, 0.018), trim, 0.008)
        cl.round_box("mirror", (-0.60, side * 0.955, 0.925), (0.055, 0.075, 0.042), trim, 0.016)

    # ---- 车顶警灯：底座 + 红蓝两条灯组（前红后蓝，左右并排）
    cl.round_box("beacon_base", (-0.55, 0, 1.372), (0.92, 1.16, 0.06), trim, 0.02)
    cl.round_box("beacon_r", (-0.55, -0.32, 1.46), (0.80, 0.34, 0.14), beaconR, 0.03)
    cl.round_box("beacon_b", (-0.55, 0.32, 1.46), (0.80, 0.34, 0.14), beaconB, 0.03)

    # ---- 引擎盖 / 车尾上的深色方格标识（简笔警徽块，白车身上用黑色）
    cl.round_box("hood_badge", (-1.86, 0, 0.760), (0.22, 0.30, 0.03), trim, 0.01)
    cl.round_box("tail_badge", (2.16, 0, 0.720), (0.10, 0.34, 0.03), trim, 0.01)

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("car", x0=-1.34, x1=1.1, half=0.88, floor_z=0.3)
    cl.setup_lighting()
    return parts


def set_open(parts, opened=True):
    for name, o in parts.items():
        if not opened:
            o.rotation_euler = (0, 0, 0)
            continue
        if name.startswith("door"):
            left = name.endswith("L")
            front_hinge = DOORS[name]["hinge"] == "front"
            sign = -1 if left else 1
            if not front_hinge:
                sign = -sign
            o.rotation_euler.z = sign * 0.80
        elif name == "hood":
            o.rotation_euler.y = 0.52      # 前盖：前端抬起
        else:
            o.rotation_euler.y = -0.52     # 后盖：后端抬起


def main():
    argv = sys.argv
    view, opened = "hero", False
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if "--view" in rest:
            view = rest[rest.index("--view") + 1]
        opened = "--open" in rest

    parts = build()
    set_open(parts, opened)
    cl.setup_camera(view)
    cam = bpy.context.scene.camera
    aim = bpy.data.objects["aim"]
    aim.location = (0.0, 0, 0.85)
    cam.location = tuple(v * 1.55 for v in cam.location)
    cam.data.lens = 62

    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 1000
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass

    os.makedirs(os.path.join(ROOT, "renders"), exist_ok=True)
    scene.render.filepath = os.path.join(ROOT, "renders", f"police_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "police.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[police] done", view, opened)


if __name__ == "__main__":
    main()
