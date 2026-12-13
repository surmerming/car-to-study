"""救护车（真建模 v2）：白色厢式车身 + 红色十字标识 + 车顶警灯。

可动分件（GLB 节点名，原点都在铰链上）：
  door_FL / door_FR  驾驶室左右门（绕竖直轴）
  hood               前盖（铰链靠车厢，前端抬起）
  trunk              尾门（上缘铰链，向上掀起）

朝向和其它车一致：车头在 -X，z 向上，y 左右。

用法：
  Blender --background --python scripts/blender/ambulance.py -- --view hero [--open]
产物：
  renders/ambulance_<view>[_open].png
  assets/models/ambulance.glb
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

# 驾驶室（车头）区间与后厢区间
CAB_X = (-2.55, -1.10)
BODY_X = (-1.10, 2.55)
HALF = 1.06
Z0, Z1 = 0.55, 2.12
WHEEL_R, WHEEL_W = 0.36, 0.26
AXLES = (-1.70, 1.65)

# 前门
DOOR_FL = dict(x=(-2.35, -1.30), z=(0.95, 1.90), side=-1, hinge="front")
DOOR_FR = dict(x=(-2.35, -1.30), z=(0.95, 1.90), side=1, hinge="front")
# 前盖（驾驶室顶面）
HOOD = dict(x=(-2.50, -1.50), z=(1.88, 1.95), hinge="rear")
# 尾门（车尾端面）
TAIL = dict(z=(0.95, 1.85), half_y=0.85)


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


def cross_mark(cx, cz, side, red, white):
    """在侧厢壁上画红十字：竖条 + 横条，贴在外侧。"""
    y = side * (HALF + 0.012)
    cl.round_box("cross_bg", (cx, y, cz), (0.78, 0.03, 0.78), white, 0.04)
    y = side * (HALF + 0.030)
    cl.round_box("cross_v", (cx, y, cz), (0.22, 0.025, 0.62), red, 0.02)
    cl.round_box("cross_h", (cx, y, cz), (0.62, 0.025, 0.22), red, 0.02)


def build():
    cl.clear_scene()
    white = cl.new_material("paint", (0.90, 0.91, 0.92), metallic=0.30, rough=0.30, coat=0.6)
    red = cl.new_material("red", (0.72, 0.06, 0.06), metallic=0.20, rough=0.38)
    dark = cl.new_material("trim", (0.045, 0.048, 0.052), rough=0.55)
    glass = cl.make_glass()
    steel = cl.new_material("chrome", (0.76, 0.78, 0.81), metallic=1.0, rough=0.22)
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.9)
    lamp = cl.new_material("lamp", (0.85, 0.86, 0.85), rough=0.12, emission=(0.9, 0.9, 0.85))
    beaconR = cl.new_material("beaconR", (0.7, 0.03, 0.03), rough=0.20, emission=(1.0, 0.08, 0.06))
    beaconB = cl.new_material("beaconB", (0.03, 0.10, 0.6), rough=0.20, emission=(0.10, 0.35, 1.0))
    tail = cl.new_material("tail", (0.6, 0.03, 0.03), rough=0.25, emission=(0.9, 0.05, 0.05))

    ox0, ox1 = CAB_X
    bx0, bx1 = BODY_X

    # 底盘
    cl.round_box("chassis", ((ox0 + bx1) / 2, 0, 0.60), (bx1 - ox0 - 0.1, 1.70, 0.26), dark, 0.03)

    # 驾驶室
    cl.round_box("cab", ((ox0 + ox1) / 2, 0, (0.90 + 1.95) / 2),
                 (ox1 - ox0, HALF * 2, 1.95 - 0.90), white, 0.09)
    cl.round_box("windshield", (ox0 + 0.012, 0, 1.55), (0.04, 1.76, 0.58), glass, 0.02)
    for s in (-1, 1):
        cl.round_box("cabwin", ((ox0 + ox1) / 2 + 0.28, s * (HALF + 0.006), 1.52),
                     (0.86, 0.02, 0.46), glass, 0.02)

    # 后厢（方盒子）
    cl.round_box("body", ((bx0 + bx1) / 2, 0, (0.86 + Z1) / 2),
                 (bx1 - bx0, HALF * 2, Z1 - 0.86), white, 0.08)
    # 后厢侧窗（长条深色玻璃带）
    for s in (-1, 1):
        cl.round_box("sideglass", ((bx0 + bx1) / 2, s * (HALF + 0.008), 1.72),
                     (bx1 - bx0 - 0.40, 0.02, 0.46), glass, 0.02)

    # 侧面红十字（两侧各一个，位置偏后厢）
    for s in (-1, 1):
        cross_mark(1.30, 1.30, s, red, white)

    parts = {}

    # ---- 前门
    for name, o in (("door_FL", DOOR_FL), ("door_FR", DOOR_FR)):
        x0, x1 = o["x"]
        z0, z1 = o["z"]
        s = o["side"]
        hx = x0 if o["hinge"] == "front" else x1
        hinge = (hx, s * HALF, z0)
        center = ((x0 + x1) / 2, s * HALF, (z0 + z1) / 2)
        parts[name] = panel(name, hinge, center, (x1 - x0, 0.10, z1 - z0), white, 0.03)
        hx_mid = x0 + 0.12
        handle = cl.round_box("handle", (hx_mid, s * (HALF + 0.06), 1.42),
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
        (hx1 - hx0, HALF * 2 - 0.06, 0.06), white, 0.015)

    # ---- 尾门（车尾端面，上缘铰链上掀）
    tz0, tz1 = TAIL["z"]
    ty = TAIL["half_y"]
    tail_panel = panel(
        "trunk", (bx1, 0, tz1), (bx1 + 0.02, 0, (tz0 + tz1) / 2),
        (0.06, ty * 2, tz1 - tz0), white, 0.03)
    parts["trunk"] = tail_panel
    # 尾门后窗嵌在门板上，跟着一起掀
    rear_glass = cl.round_box("rearglass", (bx1 + 0.055, 0, 1.62), (0.03, ty * 2 - 0.20, 0.56), glass, 0.03)
    bpy.ops.object.select_all(action='DESELECT')
    rear_glass.select_set(True)
    tail_panel.select_set(True)
    bpy.context.view_layer.objects.active = tail_panel
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # 前脸：格栅、大灯、保险杠
    cl.round_box("grille", (ox0 - 0.02, 0, 1.18), (0.06, 1.20, 0.32), dark, 0.03)
    for s in (-1, 1):
        cl.round_box("head", (ox0 - 0.02, s * 0.76, 0.92), (0.06, 0.30, 0.20), lamp, 0.03)
    cl.round_box("bumper", (ox0 - 0.06, 0, 0.72), (0.14, 1.90, 0.26), steel, 0.04)
    for s in (-1, 1):
        cl.round_box("taillight", (bx1 + 0.01, s * 0.82, 1.10), (0.05, 0.18, 0.26), tail, 0.03)

    # 后视镜
    for s in (-1, 1):
        cl.round_box("mirror_arm", (ox0 + 0.16, s * 1.06, 1.42), (0.05, 0.06, 0.02), dark, 0.008)
        cl.round_box("mirror", (ox0 + 0.18, s * 1.12, 1.44), (0.06, 0.08, 0.05), dark, 0.016)

    # 车顶警灯（驾驶室上方）+ 后厢车顶红色警示条
    cl.round_box("beacon_base", ((ox0 + ox1) / 2, 0, 1.99), (0.86, 1.10, 0.06), dark, 0.02)
    cl.round_box("beacon_r", ((ox0 + ox1) / 2, -0.30, 2.08), (0.72, 0.32, 0.13), beaconR, 0.03)
    cl.round_box("beacon_b", ((ox0 + ox1) / 2, 0.30, 2.08), (0.72, 0.32, 0.13), beaconB, 0.03)
    cl.round_box("roof_stripe", ((bx0 + bx1) / 2, 0, Z1 + 0.01), (bx1 - bx0 - 0.30, 0.30, 0.05), red, 0.02)

    # 车轮
    for x in AXLES:
        for s in (-1, 1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, steel, s * (HALF - WHEEL_W * 0.45))

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("van", x0=-1.1, x1=2.55, half=1.06, floor_z=0.3)
    cl.setup_lighting()
    return parts


def set_open(parts, opened=True):
    for name, o in parts.items():
        if not opened:
            o.rotation_euler = (0, 0, 0)
            continue
        if name.startswith("door"):
            left = name.endswith("L")
            o.rotation_euler.z = -0.80 if left else 0.80
        elif name == "hood":
            o.rotation_euler.y = 0.52      # 前盖：前端抬起
        else:
            o.rotation_euler.y = -0.52     # 尾门：上端铰链，门向外掀起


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
    aim.location = (0.10, 0, 1.15)
    cam.location = tuple(v * 2.05 for v in cam.location)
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
    scene.render.filepath = os.path.join(ROOT, "renders", f"ambulance_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "ambulance.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[ambulance] done", view, opened)


if __name__ == "__main__":
    main()
