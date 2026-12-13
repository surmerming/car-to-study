"""消防车 v1：可开门 + 可开器材舱（侧面卷帘门改成上翻板）。

结构（Blender 坐标：车头朝 -x，z 向上，y 左右）：
  底盘 / 驾驶室（双排）/ 器材箱体 / 车顶云梯 / 警灯 / 六个轮子
可动零件（GLB 节点名，原点都在铰链上）：
  door_FL / door_FR          驾驶室左右门（前缘铰链，绕竖直轴）
  lock_L1..L4 / lock_R1..R4  左右各 4 个器材舱门（上缘铰链，向上翻）

用法：
  Blender --background --python scripts/blender/fire_truck.py -- --view hero --open
产物：renders/firetruck_<view>[_open].png、assets/models/fire_truck.glb
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import car_loft as cl

ROOT = cl.ROOT
RED = (0.62, 0.055, 0.045)
WHITE = (0.90, 0.91, 0.92)
DARK = (0.035, 0.037, 0.042)

CAB_X = (-4.48, -2.22)
BODY_X = (-2.06, 4.55)
HALF = 1.24
WHEELS = ((-3.34, 0.0), (2.28, 0.0), (3.52, 0.0))
WHEEL_R, WHEEL_W = 0.55, 0.36

LOCKS = ((-1.96, -0.86), (-0.72, 0.38), (0.54, 1.64), (1.80, 2.90))
LOCK_Z = (1.14, 2.56)


def boolean(obj, cutter, op="DIFFERENCE"):
    m = obj.modifiers.new("bool", "BOOLEAN")
    m.operation = op
    m.object = cutter
    m.solver = "EXACT"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def cutter(x0, x1, y0, y1, z0, z1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    c = bpy.context.object
    c.scale = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return c


def panel(name, hinge, center, size, mat, bevel=0.02):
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


def build():
    cl.clear_scene()
    red = cl.new_material("paint", RED, metallic=0.35, rough=0.30, coat=0.7)
    white = cl.new_material("white", WHITE, rough=0.40)
    dark = cl.new_material("trim", DARK, rough=0.55)
    glass = cl.make_glass()
    chrome = cl.new_material("chrome", (0.80, 0.82, 0.85), metallic=1.0, rough=0.18)
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.9)
    lamp = cl.new_material("lamp", (0.85, 0.86, 0.85), rough=0.12, emission=(0.9, 0.9, 0.85))
    beaconR = cl.new_material("beaconR", (0.7, 0.03, 0.03), rough=0.20, emission=(1.0, 0.08, 0.06))
    beaconB = cl.new_material("beaconB", (0.03, 0.10, 0.6), rough=0.20, emission=(0.10, 0.35, 1.0))

    ox0, ox1 = CAB_X
    bx0, bx1 = BODY_X

    # 底盘
    cl.round_box("chassis", ((ox0 + bx1) / 2, 0, 0.62), (bx1 - ox0 - 0.2, 2.02, 0.30), dark, 0.03)

    # 驾驶室（箱体 + 前挡风 + 侧窗）
    cab = cl.round_box("cab", ((ox0 + ox1) / 2, 0, (1.20 + 2.66) / 2),
                       (ox1 - ox0, HALF * 2, 2.66 - 1.20), red, 0.09)
    cl.round_box("windshield", (ox0 + 0.012, 0, 2.14), (0.04, 1.78, 0.60), glass, 0.02)
    for s in (-1, 1):
        cl.round_box("cabwin", ((ox0 + ox1) / 2 + 0.34, s * (HALF + 0.005), 2.10),
                     (0.98, 0.02, 0.50), glass, 0.02)
    cl.round_box("beltline", ((ox0 + ox1) / 2, 0, 1.24), (ox1 - ox0 + 0.02, HALF * 2 + 0.03, 0.10), white, 0.02)

    # 器材箱体
    body = cl.round_box("body", ((bx0 + bx1) / 2, 0, (0.98 + 2.86) / 2),
                        (bx1 - bx0, HALF * 2, 2.86 - 0.98), red, 0.07)
    cl.round_box("stripe", ((bx0 + bx1) / 2, 0, 1.06), (bx1 - bx0 + 0.01, HALF * 2 + 0.02, 0.13), white, 0.02)

    # 器材舱挖槽（等会儿用上翻板盖住）
    for i, (x0, x1) in enumerate(LOCKS, start=1):
        for s in (-1, 1):
            c = cutter(x0, x1, s * HALF, s * (HALF - 0.26), LOCK_Z[0], LOCK_Z[1])
            boolean(body, c)
    # 驾驶室门挖浅槽
    for s in (-1, 1):
        c = cutter(ox0 + 0.10, ox1 - 0.05, s * HALF, s * (HALF - 0.16), 1.28, 2.52)
        boolean(cab, c)

    # 轮拱：沿横向的圆柱挖进去，车轮才不是贴在下沿
    def arch(target, wx):
        bpy.ops.mesh.primitive_cylinder_add(radius=WHEEL_R + 0.16, depth=HALF * 2 + 0.6,
                                            location=(wx, 0, WHEEL_R),
                                            rotation=(math.pi / 2, 0, 0))
        boolean(target, bpy.context.object)

    for wx, _ in WHEELS:
        arch(body, wx)
        if wx < -2.0:
            arch(cab, wx)

    parts = {}
    # 驾驶室门（前缘铰链）
    for s, tag in ((-1, "L"), (1, "R")):
        name = "door_F" + tag
        parts[name] = panel(name, (ox0 + 0.10, s * HALF, 0), ((ox0 + 0.10 + ox1 - 0.05) / 2, s * (HALF - 0.06), 1.90),
                            (ox1 - ox0 - 0.17, 0.10, 2.52 - 1.30), red, 0.03)
        # 门上的窗不做独立物体，否则开门时窗会留在原地（已改为只在门板内嵌）

    # 器材舱门（上缘铰链，向上翻）
    for i, (x0, x1) in enumerate(LOCKS, start=1):
        for s, tag in ((-1, "L"), (1, "R")):
            name = f"lock_{tag}{i}"
            hinge = ((x0 + x1) / 2, s * (HALF + 0.02), LOCK_Z[1])
            parts[name] = panel(name, hinge, ((x0 + x1) / 2, s * (HALF + 0.02), (LOCK_Z[0] + LOCK_Z[1]) / 2),
                                (x1 - x0 - 0.05, 0.07, LOCK_Z[1] - LOCK_Z[0] - 0.03), red, 0.02)
            # 卷帘横纹：贴在舱门表面，跟着门一起翻
            ribs = []
            z = LOCK_Z[0] + 0.22
            while z < LOCK_Z[1] - 0.05:
                ribs.append(cl.round_box(f"{name}_rib", ((x0 + x1) / 2, s * (HALF + 0.075), z),
                                         (x1 - x0 - 0.14, 0.05, 0.035), dark, 0.008))
                z += 0.26
            bpy.ops.object.select_all(action='DESELECT')
            for r in ribs:
                r.select_set(True)
            parts[name].select_set(True)
            bpy.context.view_layer.objects.active = parts[name]
            bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
            bpy.ops.object.select_all(action='DESELECT')

    # 车尾两个水管接口（法兰 + 深色口）
    for sy in (-0.42, 0.42):
        cl.round_box("hose_flange", (bx1 + 0.02, sy, 1.52), (0.06, 0.34, 0.34), chrome, 0.10)
        cl.round_box("hose_port", (bx1 + 0.05, sy, 1.52), (0.04, 0.22, 0.22), dark, 0.08)
    # 车身左侧一个水带接口 + 一个小舱盖
    cl.round_box("hose_flange", ((bx1 + 3.60) / 2 + 0.3, -HALF - 0.01, 1.95), (0.30, 0.06, 0.30), chrome, 0.10)
    cl.round_box("hose_port", ((bx1 + 3.60) / 2 + 0.3, -HALF - 0.03, 1.95), (0.20, 0.04, 0.20), dark, 0.07)

    # 车顶云梯：pivot 在车头一侧，整梯可抬起；内梯可沿梯身伸出
    LZ = 3.52                                # 云梯安装高度（车顶 2.86 之上）
    cl.round_box("turntable_base", (-1.30, 0, 3.17), (0.62, 1.12, 0.66), red, 0.10)
    cl.round_box("turntable_ring", (-1.30, 0, 3.50), (0.78, 1.28, 0.10), dark, 0.04)

    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(-1.30, 0, LZ))
    yaw = bpy.context.object
    yaw.name = "ladder_yaw"                 # 转台：绕竖直轴左右转

    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(-1.30, 0, LZ))
    pivot = bpy.context.object
    pivot.name = "ladder_pivot"             # 俯仰：抬起云梯
    pivot.select_set(True)
    yaw.select_set(True)
    bpy.context.view_layer.objects.active = yaw
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    def rail(x0, x1, y, z, name):
        return cl.round_box(name, ((x0 + x1) / 2, y, z), (x1 - x0, 0.09, 0.10), chrome, 0.02)

    def rungs(x0, x1, y, z, step, name, r=0.025):
        out = []
        x = x0
        while x <= x1 + 1e-6:
            out.append(cl.round_box(name, (x, 0, z), (0.05, y * 2, 0.05), chrome, r))
            x += step
        return out

    ladder_objs = []
    for yy in (-0.34, 0.34):
        ladder_objs.append(rail(-1.25, 2.60, yy, 3.52, "ladder_rail"))
    ladder_objs += rungs(-1.20, 2.58, 0.34, 3.52, 0.42, "ladder_rung")

    cl.round_box("ladder_base", (-1.38, 0, 3.44), (0.26, 0.86, 0.16), dark, 0.02)

    for o in ladder_objs:
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
    bpy.ops.object.select_all(action='DESELECT')
    for o in ladder_objs:
        o.select_set(True)
    pivot.select_set(True)
    bpy.context.view_layer.objects.active = pivot
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # 内梯（细一号，藏在外面两轨之间，伸出时向车头滑）
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(-1.25, 0, 3.52))
    inner = bpy.context.object
    inner.name = "ladder_inner"
    inner_objs = []
    for yy in (-0.28, 0.28):
        inner_objs.append(rail(-1.25, 2.05, yy, 3.52, "ladder_in_rail"))
    inner_objs += rungs(-1.18, 2.02, 0.28, 3.52, 0.40, "ladder_in_rung", 0.02)

    bpy.ops.object.select_all(action='DESELECT')
    for o in inner_objs:
        o.select_set(True)
    inner.select_set(True)
    bpy.context.view_layer.objects.active = inner
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')
    # 让内梯跟着 pivot 一起抬（必须走 parent_set，直接赋 parent 会把 pivot 的位移
    # 重复算一遍，内梯会飞到天上）
    inner.select_set(True)
    pivot.select_set(True)
    bpy.context.view_layer.objects.active = pivot
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # 工作斗：挂在云梯顶端，随梯走但保持水平（网页里对俯仰角做反向补偿）
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(2.05, 0, 3.52))
    basket = bpy.context.object
    basket.name = "basket_level"

    basket_objs = [
        cl.round_box("basket_floor", (2.05, 0, 3.00), (0.90, 1.30, 0.06), dark, 0.03),
        cl.round_box("basket_arm", (2.05, 0, 3.46), (0.12, 0.92, 0.12), chrome, 0.02),
        cl.round_box("basket_side", (2.05, 0, 3.28), (0.07, 1.26, 0.52), white, 0.02),
    ]
    for sx in (-0.40, 0.40):
        basket_objs.append(cl.round_box("basket_post", (2.05 + sx, -0.60, 3.30), (0.07, 0.07, 0.60), white, 0.012))
        basket_objs.append(cl.round_box("basket_post", (2.05 + sx, 0.60, 3.30), (0.07, 0.07, 0.60), white, 0.012))
    for sx in (-0.40, 0.40):
        basket_objs.append(cl.round_box("basket_rail", (2.05 + sx, 0, 3.56), (0.06, 1.26, 0.06), white, 0.012))
    for sy in (-0.60, 0.60):
        basket_objs.append(cl.round_box("basket_rail", (2.05, sy, 3.56), (0.86, 0.06, 0.06), white, 0.012))

    # 斗里的小消防员（简笔小人：深色战斗服 + 黄色头盔）
    suit = cl.new_material("suit", (0.10, 0.13, 0.22), rough=0.55)
    skin = cl.new_material("skin", (0.86, 0.66, 0.52), rough=0.60)
    helm = cl.new_material("helmet", (0.95, 0.72, 0.06), rough=0.30, coat=0.5)
    basket_objs += [
        cl.round_box("doll_body", (2.02, 0, 3.28), (0.26, 0.32, 0.46), suit, 0.06),
        cl.round_box("doll_head", (2.02, 0, 3.60), (0.22, 0.22, 0.22), skin, 0.09),
        cl.round_box("doll_helmet", (2.02, 0, 3.69), (0.28, 0.28, 0.12), helm, 0.05),
        cl.round_box("doll_visor", (1.88, 0, 3.64), (0.06, 0.24, 0.07), helm, 0.03),
        cl.round_box("doll_arm", (2.02, -0.22, 3.34), (0.11, 0.11, 0.30), suit, 0.04),
        cl.round_box("doll_arm", (2.02, 0.22, 3.34), (0.11, 0.11, 0.30), suit, 0.04),
        cl.round_box("doll_stripe", (2.02, 0, 3.19), (0.28, 0.34, 0.10), white, 0.03),
    ]

    bpy.ops.object.select_all(action='DESELECT')
    for o in basket_objs:
        o.select_set(True)
    basket.select_set(True)
    bpy.context.view_layer.objects.active = basket
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')
    basket.select_set(True)
    inner.select_set(True)
    bpy.context.view_layer.objects.active = inner
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # 警灯（红蓝各一条）+ 水炮
    cl.round_box("beacon_r", ((ox0 + ox1) / 2, -0.42, 2.74), (1.10, 0.34, 0.14), beaconR, 0.03)
    cl.round_box("beacon_b", ((ox0 + ox1) / 2, 0.42, 2.74), (1.10, 0.34, 0.14), beaconB, 0.03)
    cl.round_box("cannon_base", (-2.30, 0, 2.80), (0.30, 0.30, 0.16), dark, 0.03)
    cl.round_box("cannon", (-2.55, 0, 2.95), (0.55, 0.14, 0.14), chrome, 0.05)

    # 前脸：格栅、大灯、保险杠
    cl.round_box("grille", (ox0 - 0.02, 0, 1.62), (0.06, 1.44, 0.38), dark, 0.03)
    for gz in (1.50, 1.74):
        cl.round_box("grille_bar", (ox0 - 0.045, 0, gz), (0.04, 1.40, 0.05), chrome, 0.012)
    for s in (-1, 1):
        cl.round_box("head", (ox0 - 0.02, s * 0.86, 1.30), (0.06, 0.34, 0.24), lamp, 0.04)
    cl.round_box("bumper", (ox0 - 0.06, 0, 0.86), (0.16, 2.30, 0.34), chrome, 0.05)
    for s in (-1, 1):
        cl.round_box("taillight", (bx1 + 0.01, s * 0.92, 1.42), (0.05, 0.20, 0.30),
                     cl.new_material("tail", (0.6, 0.03, 0.03), rough=0.25, emission=(0.9, 0.05, 0.05)), 0.03)

    half = HALF
    for x, _ in WHEELS:
        for s in (-1, 1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, chrome, s * (half - WHEEL_W * 0.42))

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    g = bpy.context.object
    g.name = "ground"
    g.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("car", x0=-4.48, x1=-2.22, half=1.24, floor_z=1.2)
    cl.setup_lighting()
    return parts


def set_open(parts, opened=True):
    ly = bpy.data.objects.get("ladder_yaw")
    lp = bpy.data.objects.get("ladder_pivot")
    li = bpy.data.objects.get("ladder_inner")
    if ly:
        ly.rotation_euler = (0, 0, 0) if not opened else (0, 0, 0.90)
    if lp:
        lp.rotation_euler = (0, 0, 0) if not opened else (0, -0.34, 0)
    if li:
        li.location = (-1.25, 0, 3.52) if not opened else (-1.25 + 1.20, 0, 3.52)
    bk = bpy.data.objects.get("basket_level")
    if bk:
        bk.rotation_euler = (0, 0, 0) if not opened else (0, 0.34, 0)
    for name, o in parts.items():
        if not opened:
            o.rotation_euler = (0, 0, 0)
            continue
        if name == "ladder_yaw":
            o.rotation_euler.z = 0.90           # 转台向侧面转
        elif name == "ladder_pivot":
            o.rotation_euler.y = -0.34          # 车头一侧抬起
        elif name == "ladder_inner":
            o.location.x = -1.25 + 1.20         # 内梯向车尾滑出（工作斗在那一端）
        elif name.startswith("door"):
            o.rotation_euler.z = -0.95 if name.endswith("L") else 0.95
        else:
            # 侧舱门的上缘是前后方向的，铰链轴是 X（车长方向），绕错轴会前后甩
            o.rotation_euler.x = 1.15 if name.endswith("L") else -1.15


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
    # 消防车 9 米长，把机位往外推、镜头收一点，不然只能拍到车门
    cam = bpy.context.scene.camera
    aim = bpy.data.objects["aim"]
    aim.location = (0.0, 0, 1.45 if not opened else 2.15)
    cam.location = tuple(v * (2.35 if not opened else 3.05) for v in cam.location)
    cam.data.lens = 68 if not opened else 60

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
    scene.render.filepath = os.path.join(ROOT, "renders", f"firetruck_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "fire_truck.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[fire_truck] done", view, opened)


if __name__ == "__main__":
    main()