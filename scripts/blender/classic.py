"""老爷车（真建模 v1）：长车头 + 圆挡泥板 + 侧踏板，双门 + 长前盖 + 尾箱盖。

可动分件（GLB 节点名，原点都在铰链上）：
  door_FL / door_FR  左右双门（绕竖直轴）
  hood               长前盖（铰链靠车厢，前端抬起）
  trunk              尾箱盖（铰链靠车厢，后端抬起）

朝向：车头在 -X，z 向上，y 左右。

用法：
  Blender --background --python scripts/blender/classic.py -- --view hero [--open]
产物：
  renders/classic_<view>[_open].png
  assets/models/classic.glb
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

# 车身下壳站表 (x, 半宽, 下沿 z, 上沿 z)
BODY = [
    (-2.28, 0.42, 0.34, 0.55),
    (-2.20, 0.62, 0.30, 0.66),
    (-2.00, 0.72, 0.26, 0.76),
    (-1.50, 0.76, 0.24, 0.84),
    (-0.90, 0.78, 0.24, 0.90),
    (-0.30, 0.79, 0.25, 0.94),
    (0.30, 0.79, 0.25, 0.94),
    (0.90, 0.77, 0.26, 0.92),
    (1.50, 0.74, 0.28, 0.86),
    (1.90, 0.66, 0.31, 0.76),
    (2.20, 0.50, 0.35, 0.62),
]
CABIN = [
    (-0.72, 0.60, 0.86, 0.94, 0.03),
    (-0.55, 0.72, 0.92, 1.16, 0.07),
    (-0.20, 0.74, 0.95, 1.34, 0.10),
    (0.20, 0.74, 0.95, 1.36, 0.10),
    (0.55, 0.70, 0.94, 1.18, 0.07),
    (0.72, 0.62, 0.92, 0.96, 0.03),
]
WHEEL_X = (-1.55, 1.55)
WHEEL_R, WHEEL_W = 0.42, 0.18

DOORS = dict(
    door_FL=dict(x=(-0.90, 0.55), z=(0.36, 0.95), side=-1, hinge="front"),
    door_FR=dict(x=(-0.90, 0.55), z=(0.36, 0.95), side=1, hinge="front"),
)
HOOD = dict(x=(-2.18, -0.80), z=(0.76, 0.88), hinge="rear")
TRUNK = dict(x=(1.20, 2.12), z=(0.74, 0.84), hinge="front")


def panel(name, hinge, center, size, mat, bevel=0.015):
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
    paint = cl.new_material("paint", (0.42, 0.22, 0.13), metallic=0.30, rough=0.30, coat=0.8)
    glass = cl.make_glass()
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.88)
    chrome = cl.new_material("chrome", (0.78, 0.80, 0.84), metallic=1.0, rough=0.16)
    dark = cl.new_material("trim", (0.03, 0.03, 0.034), rough=0.55)
    lamp = cl.new_material("lamp", (0.85, 0.82, 0.70), rough=0.12, emission=(0.95, 0.9, 0.7))

    body = cl.loft("body", BODY, paint, subsurf=2, r_top=0.15, r_bot=0.05)
    cl.paint_trim(body, dark)
    cl.apply_mods(body)
    cl.cut_arches(body, WHEEL_X, WHEEL_R, 2.4)
    cl.smooth(body, 46)

    cabin = cl.loft("cabin", CABIN, paint, subsurf=2, r_top=0.07, r_bot=0.03, tumble_key=4)
    cl.paint_glass(cabin, glass)
    cl.apply_mods(cabin)
    cl.smooth(cabin, 44)

    parts = {}

    # ---- 双门
    for name, o in DOORS.items():
        x0, x1 = o["x"]
        z0, z1 = o["z"]
        s = o["side"]
        hx = x0 if o["hinge"] == "front" else x1
        hinge = (hx, s * 0.78, z0)
        center = ((x0 + x1) / 2, s * 0.78, (z0 + z1) / 2)
        parts[name] = panel(name, hinge, center, (x1 - x0, 0.10, z1 - z0), paint, 0.025)
        hx_mid = x0 + 0.12
        handle = cl.round_box("handle", (hx_mid, s * 0.845, 0.80), (0.075, 0.012, 0.017), chrome, 0.006)
        bpy.ops.object.select_all(action='DESELECT')
        handle.select_set(True)
        parts[name].select_set(True)
        bpy.context.view_layer.objects.active = parts[name]
        bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
        bpy.ops.object.select_all(action='DESELECT')

    # ---- 长前盖
    hx0, hx1 = HOOD["x"]
    hz0, hz1 = HOOD["z"]
    hhinge = hx1 if HOOD["hinge"] == "rear" else hx0
    parts["hood"] = panel(
        "hood", (hhinge, 0, hz1), ((hx0 + hx1) / 2, 0, (hz0 + hz1) / 2),
        (hx1 - hx0, 1.34, 0.06), paint, 0.015)
    # 前盖中央镀铬饰条
    cl.round_box("hood_strip", ((hx0 + hx1) / 2, 0, hz1 + 0.035), (hx1 - hx0 - 0.20, 0.05, 0.02), chrome, 0.008)

    # ---- 尾箱盖
    tx0, tx1 = TRUNK["x"]
    tz0, tz1 = TRUNK["z"]
    thinge = tx0 if TRUNK["hinge"] == "front" else tx1
    parts["trunk"] = panel(
        "trunk", (thinge, 0, tz1), ((tx0 + tx1) / 2, 0, (tz0 + tz1) / 2),
        (tx1 - tx0, 1.26, 0.06), paint, 0.015)

    # ---- 四轮 + 圆挡泥板
    half = BODY[len(BODY) // 2][1]
    for x in WHEEL_X:
        for sgn in (1, -1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, chrome, sgn * (half - WHEEL_W * 0.40))
            # 半圆挡泥板（圆角盒罩在轮上方外侧）
            cl.round_box("fender", (x, sgn * (half - 0.02), 0.62), (1.05, 0.20, 0.34), paint, 0.12)

    # ---- 侧踏板（门下方深色长条）
    for s in (-1, 1):
        cl.round_box("running_board", (-0.18, s * 0.86, 0.30), (1.55, 0.18, 0.06), dark, 0.02)

    # ---- 前后圆灯 + 保险杠
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0,
                                             location=(-2.16, side * 0.58, 0.62))
        hl = bpy.context.object
        hl.scale = (0.10, 0.13, 0.13)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        cl.smooth(hl)
        hl.data.materials.append(lamp)
    cl.round_box("front_bumper", (-2.24, 0, 0.44), (0.14, 1.50, 0.12), chrome, 0.04)
    cl.round_box("rear_bumper", (2.20, 0, 0.46), (0.14, 1.40, 0.12), chrome, 0.04)

    # 前后小翼子板徽标
    cl.round_box("badge", (-1.50, 0, 0.90), (0.16, 0.10, 0.05), chrome, 0.01)

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("car", x0=-0.72, x1=0.72, half=0.74, floor_z=0.3)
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
            o.rotation_euler.y = 0.52
        else:
            o.rotation_euler.y = -0.52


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
    cam.location = tuple(v * 1.70 for v in cam.location)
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
    scene.render.filepath = os.path.join(ROOT, "renders", f"classic_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "classic.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[classic] done", view, opened)


if __name__ == "__main__":
    main()
