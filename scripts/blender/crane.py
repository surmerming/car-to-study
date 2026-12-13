"""汽车吊车（真建模 v2）：卡车底盘 + 回转平台 + 伸缩吊臂 + 吊钩。

可动零件（GLB 节点名，原点都在铰链上）：
  door_FL / door_FR        驾驶室左右门（绕竖直轴）
  hood                     前盖（铰链靠车厢，前端抬起）
  lock_L1 / lock_R1        两侧器材舱门（上缘铰链，向上翻）
  boom_pivot               吊臂俯仰（网页里绕局部横向轴抬起）

朝向和其它车一致：车头在 -X，z 向上，y 左右。

用法：
  Blender --background --python scripts/blender/crane.py -- --view hero [--open]
产物：
  renders/crane_<view>[_open].png
  assets/models/crane.glb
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

CAB_X = (-3.30, -1.70)
BODY_X = (-1.70, 3.10)
HALF = 1.18
WHEEL_R, WHEEL_W = 0.50, 0.34
AXLES = (-2.45, 1.35, 2.55)

# 吊臂安装高度（回转平台顶面之上）
BOOM_Z = 2.55

# 前门 / 前盖 / 器材舱
DOOR_FL = dict(x=(-3.10, -1.90), z=(1.05, 2.10), side=-1, hinge="front")
DOOR_FR = dict(x=(-3.10, -1.90), z=(1.05, 2.10), side=1, hinge="front")
HOOD = dict(x=(-3.20, -2.00), z=(2.22, 2.30), hinge="rear")
LOCK = dict(x=(-0.45, 0.85), z=(0.95, 1.45))


def panel(name, hinge, center, size, mat, bevel=0.02):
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


def build():
    cl.clear_scene()
    yellow = cl.new_material("paint", (0.92, 0.62, 0.06), metallic=0.32, rough=0.30, coat=0.6)
    dark = cl.new_material("trim", (0.055, 0.058, 0.062), rough=0.55)
    glass = cl.make_glass()
    steel = cl.new_material("chrome", (0.62, 0.64, 0.68), metallic=1.0, rough=0.26)
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.9)
    lamp = cl.new_material("lamp", (0.85, 0.86, 0.85), rough=0.12, emission=(0.9, 0.9, 0.85))
    hook_mat = cl.new_material("hook", (0.16, 0.17, 0.19), metallic=0.8, rough=0.35)
    tail = cl.new_material("tail", (0.6, 0.03, 0.03), rough=0.25, emission=(0.9, 0.05, 0.05))

    ox0, ox1 = CAB_X
    bx0, bx1 = BODY_X

    # 底盘大梁
    cl.round_box("chassis", ((ox0 + bx1) / 2, 0, 0.66), (bx1 - ox0 - 0.1, 1.90, 0.30), dark, 0.03)

    # ---- 驾驶室
    cl.round_box("cab", ((ox0 + ox1) / 2, 0, (1.00 + 2.30) / 2),
                 (ox1 - ox0, HALF * 2, 2.30 - 1.00), yellow, 0.09)
    cl.round_box("windshield", (ox0 + 0.012, 0, 1.86), (0.04, 1.76, 0.62), glass, 0.02)
    for s in (-1, 1):
        cl.round_box("cabwin", ((ox0 + ox1) / 2 + 0.34, s * (HALF + 0.006), 1.84),
                     (0.92, 0.02, 0.48), glass, 0.02)
    # 前脸
    cl.round_box("grille", (ox0 - 0.02, 0, 1.34), (0.06, 1.30, 0.36), dark, 0.03)
    for s in (-1, 1):
        cl.round_box("head", (ox0 - 0.02, s * 0.84, 1.06), (0.06, 0.32, 0.22), lamp, 0.03)
    cl.round_box("bumper", (ox0 - 0.06, 0, 0.82), (0.16, 2.10, 0.30), steel, 0.05)
    for s in (-1, 1):
        cl.round_box("mirror_arm", (ox0 + 0.20, s * 1.18, 1.70), (0.05, 0.06, 0.02), dark, 0.008)
        cl.round_box("mirror", (ox0 + 0.22, s * 1.24, 1.72), (0.06, 0.08, 0.05), dark, 0.016)

    # ---- 底盘后侧：工具箱 / 配重块
    cl.round_box("counterweight", (bx1 - 0.20, 0, 1.30), (0.40, 1.96, 0.90), dark, 0.05)
    for s in (-1, 1):
        cl.round_box("toolbox", (0.20, s * 0.86, 1.20), (1.30, 0.42, 0.62), yellow, 0.04)

    parts = {}

    # ---- 前门
    for name, o in (("door_FL", DOOR_FL), ("door_FR", DOOR_FR)):
        x0, x1 = o["x"]
        z0, z1 = o["z"]
        s = o["side"]
        hx = x0 if o["hinge"] == "front" else x1
        hinge = (hx, s * HALF, z0)
        center = ((x0 + x1) / 2, s * HALF, (z0 + z1) / 2)
        parts[name] = panel(name, hinge, center, (x1 - x0, 0.10, z1 - z0), yellow, 0.03)
        hx_mid = x0 + 0.14
        handle = cl.round_box("handle", (hx_mid, s * (HALF + 0.06), 1.55),
                              (0.075, 0.012, 0.017), dark, 0.006)
        bpy.ops.object.select_all(action='DESELECT')
        handle.select_set(True)
        parts[name].select_set(True)
        bpy.context.view_layer.objects.active = parts[name]
        bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
        bpy.ops.object.select_all(action='DESELECT')

    # ---- 前盖（驾驶室顶面盖板）
    hx0, hx1 = HOOD["x"]
    hz0, hz1 = HOOD["z"]
    hhinge = hx1 if HOOD["hinge"] == "rear" else hx0
    parts["hood"] = panel(
        "hood", (hhinge, 0, hz1), ((hx0 + hx1) / 2, 0, (hz0 + hz1) / 2),
        (hx1 - hx0, HALF * 2 - 0.06, 0.06), yellow, 0.015)

    # ---- 两侧器材舱门（上缘铰链，向上翻）
    lx0, lx1 = LOCK["x"]
    lz0, lz1 = LOCK["z"]
    for s, tag in ((-1, "L"), (1, "R")):
        name = f"lock_{tag}1"
        hinge = ((lx0 + lx1) / 2, s * (HALF + 0.02), lz1)
        parts[name] = panel(
            name, hinge,
            ((lx0 + lx1) / 2, s * (HALF + 0.02), (lz0 + lz1) / 2),
            (lx1 - lx0 - 0.05, 0.07, lz1 - lz0 - 0.03), yellow, 0.02)

    # ---- 回转平台（上车）
    cl.round_box("turntable_base", (0.90, 0, 2.10), (1.10, 1.70, 0.50), yellow, 0.06)
    cl.round_box("turntable_ring", (0.90, 0, 2.38), (1.24, 1.86, 0.10), dark, 0.04)

    # ---- 伸缩吊臂：俯仰 pivot 在根部（平台靠前），两段臂 + 臂头滑轮 + 吊钩
    boom_root = (0.35, 0, BOOM_Z)
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=boom_root)
    pivot = bpy.context.object
    pivot.name = "boom_pivot"

    boom_objs = []
    # 主臂（粗）：从根部向车头方向前伸，箱型截面
    boom_objs.append(cl.round_box("boom_main", (-0.85, 0, BOOM_Z), (2.60, 0.62, 0.56), yellow, 0.05))
    # 副臂（细一号，套在主臂前端，向车头方向伸出）
    boom_objs.append(cl.round_box("boom_inner", (-2.05, 0, BOOM_Z), (1.70, 0.44, 0.40), yellow, 0.04))
    # 臂端头架 + 滑轮
    boom_objs.append(cl.round_box("boom_head", (-2.90, 0, BOOM_Z), (0.22, 0.50, 0.46), dark, 0.03))
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.14, depth=0.10,
                                       location=(-2.92, 0, BOOM_Z), rotation=(math.pi / 2, 0, 0))
    pulley = bpy.context.object
    pulley.data.materials.append(steel)
    cl.smooth(pulley)
    boom_objs.append(pulley)

    # 卷扬滚筒（平台上）
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.26, depth=0.70,
                                       location=(1.10, 0, 2.62), rotation=(math.pi / 2, 0, 0))
    drum = bpy.context.object
    drum.name = "winch_drum"
    drum.data.materials.append(dark)
    cl.smooth(drum)
    boom_objs.append(drum)

    # 钢丝绳（从臂头垂下的细线）+ 吊钩
    cable = cl.round_box("cable", (-2.92, 0, 1.55), (0.03, 0.03, 1.20), steel, 0.008)
    boom_objs.append(cable)
    # 吊钩：U 形简化（横柄 + 钩身）
    boom_objs.append(cl.round_box("hook_block", (-2.92, 0, 0.88), (0.18, 0.16, 0.22), hook_mat, 0.03))
    boom_objs.append(cl.round_box("hook_jaw", (-2.86, 0, 0.70), (0.10, 0.12, 0.22), hook_mat, 0.03))

    bpy.ops.object.select_all(action='DESELECT')
    for o in boom_objs:
        o.select_set(True)
    pivot.select_set(True)
    bpy.context.view_layer.objects.active = pivot
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # ---- 四个液压支腿（平台两侧前后各一，收起时贴在底盘边）
    for sx in (-0.10, 2.10):
        for s in (-1, 1):
            cl.round_box("outrigger_beam", (sx, s * 1.30, 0.95), (0.28, 1.00, 0.20), yellow, 0.03)
            cl.round_box("outrigger_leg", (sx, s * 1.72, 0.62), (0.22, 0.16, 0.62), dark, 0.02)
            cl.round_box("outrigger_pad", (sx, s * 1.72, 0.30), (0.40, 0.34, 0.08), dark, 0.02)

    # ---- 车轮
    for x in AXLES:
        for s in (-1, 1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, steel, s * (HALF - WHEEL_W * 0.42))

    # 尾部示宽灯
    for s in (-1, 1):
        cl.round_box("taillight", (bx1 + 0.01, s * 0.92, 1.05), (0.05, 0.20, 0.26), tail, 0.03)

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("truck", x0=-3.3, x1=-1.7, half=1.18, floor_z=0.4)
    cl.setup_lighting()
    return {"boom_pivot": pivot, **parts}


def set_open(parts, opened=True):
    pivot = parts.get("boom_pivot")
    if pivot:
        pivot.rotation_euler = (0, 0, 0) if not opened else (0, -math.radians(24), 0)
    for name, o in parts.items():
        if name == "boom_pivot":
            continue
        if not opened:
            o.rotation_euler = (0, 0, 0)
            continue
        if name.startswith("door"):
            left = name.endswith("L")
            o.rotation_euler.z = -0.80 if left else 0.80
        elif name == "hood":
            o.rotation_euler.y = 0.52
        else:  # lock_L1 / lock_R1：上缘铰链，绕车长轴 x 向上翻
            o.rotation_euler.x = 1.15 if name.endswith("L1") else -1.15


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
    aim.location = (0.20, 0, 1.60)
    cam.location = tuple(v * 2.30 for v in cam.location)
    cam.data.lens = 64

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
    scene.render.filepath = os.path.join(ROOT, "renders", f"crane_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "crane.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[crane] done", view, opened)


if __name__ == "__main__":
    main()
