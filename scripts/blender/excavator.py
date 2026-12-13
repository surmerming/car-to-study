"""挖掘机（真建模 v1）：履带底盘 + 可回转的上车 + 大臂/小臂/铲斗三节。

层级很关键（网页里一层套一层地转）：
  house（上车，绕竖直轴回转）
    └ boom（大臂，绕横向轴抬落）
        └ arm（小臂，绕横向轴折伸）
            └ bucket（铲斗，绕横向轴挖倒）

用法：
  Blender --background --python scripts/blender/excavator.py -- --view hero [--open]
产物：
  renders/excavator_<view>[_open].png
  assets/models/excavator.glb
"""

import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_loft as cl  # noqa: E402

ROOT = cl.ROOT

P1 = (1.55, 0.0, 1.72)      # 大臂铰点
A_BOOM = 0.60               # 大臂仰角
L_BOOM = 2.75
A_ARM = -1.30               # 小臂下折角
L_ARM = 2.05

P2 = (P1[0] + L_BOOM * math.cos(A_BOOM), 0, P1[2] + L_BOOM * math.sin(A_BOOM))
P3 = (P2[0] + L_ARM * math.cos(A_ARM), 0, P2[2] + L_ARM * math.sin(A_ARM))


def link(name, p_from, p_to, thick, wide, mat, taper=0.55):
    """从 p_from 到 p_to 的一节臂：一条扁盒子，末端收窄一点。"""
    import mathutils
    a = mathutils.Vector(p_from)
    b = mathutils.Vector(p_to)
    d = b - a
    length = d.length
    mid = (a + b) / 2
    ang = math.atan2(d.z, d.x)
    obj = cl.round_box(name, (mid.x, mid.y, mid.z), (length, wide, thick), mat, 0.05)
    obj.rotation_euler = (0, -ang, 0)
    return obj


def build():
    cl.clear_scene()
    yellow = cl.new_material("paint", (0.92, 0.68, 0.06), metallic=0.30, rough=0.32, coat=0.6)
    dark = cl.new_material("trim", (0.055, 0.058, 0.062), rough=0.62)
    steel = cl.new_material("chrome", (0.74, 0.76, 0.79), metallic=1.0, rough=0.26)
    glass = cl.make_glass()
    track = cl.new_material("track", (0.045, 0.045, 0.05), rough=0.85)
    lamp = cl.new_material("lamp", (0.88, 0.86, 0.70), rough=0.15, emission=(1.0, 0.95, 0.75))

    # ---------------- 履带底盘（不跟着上车转）
    for s in (-1, 1):
        cl.round_box("track", (0.0, s * 1.02, 0.62), (5.60, 0.62, 1.24), track, 0.22)
        # 履带花纹：几道横条
        for i in range(11):
            x = -2.55 + i * 0.51
            cl.round_box("track_lug", (x, s * 1.02, 0.02), (0.26, 0.66, 0.10), track, 0.03)
        for x in (-2.05, 0.0, 2.05):
            bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.36, depth=0.70,
                                               location=(x, s * 1.02, 0.62),
                                               rotation=(math.pi / 2, 0, 0))
            w = bpy.context.object
            w.data.materials.append(steel)
            cl.smooth(w)
    cl.round_box("deck", (0.0, 0, 1.18), (4.20, 2.30, 0.22), dark, 0.05)
    # 回转支承
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=1.18, depth=0.26,
                                       location=(0, 0, 1.34))
    ring = bpy.context.object
    ring.data.materials.append(steel)
    cl.smooth(ring)

    # ---------------- 上车：以 (0,0,1.42) 为回转中心
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 1.42))
    house = bpy.context.object
    house.name = "house"

    house_objs = [
        cl.round_box("house_floor", (-0.10, 0, 1.52), (3.70, 2.20, 0.24), yellow, 0.05),
        cl.round_box("cab", (0.55, -0.52, 2.32), (1.86, 1.14, 1.44), yellow, 0.08),
        cl.round_box("cab_glass_f", (1.47, -0.52, 2.44), (0.05, 1.00, 1.00), glass, 0.02),
        cl.round_box("cab_glass_s", (0.55, -1.09, 2.44), (1.70, 0.03, 1.00), glass, 0.02),
        cl.round_box("counterweight", (-1.62, 0, 1.98), (1.30, 2.10, 0.96), yellow, 0.10),
        cl.round_box("engine_hood", (-0.55, 0.62, 2.10), (2.10, 0.90, 1.00), yellow, 0.09),
        cl.round_box("exhaust", (-0.15, 0.72, 2.76), (0.14, 0.14, 0.42), steel, 0.02),
        cl.round_box("lamp", (1.42, -0.10, 3.02), (0.10, 0.34, 0.20), lamp, 0.03),
        cl.round_box("boom_mount", (P1[0] - 0.15, 0, P1[2] - 0.10), (0.70, 0.86, 0.62), yellow, 0.06),
    ]
    bpy.ops.object.select_all(action='DESELECT')
    for o in house_objs:
        o.select_set(True)
    house.select_set(True)
    bpy.context.view_layer.objects.active = house
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # 驾驶室内饰（跟着上车一起转）
    cl.add_interior("truck", x0=-0.38, x1=1.48, half=0.57, floor_z=1.64, yc=-0.52)
    for o in list(bpy.context.scene.objects):
        if o.parent is None and o.name in ("floor", "dash", "seat_base", "seat_back", "steering", "steering_col"):
            o.parent = house

    # ---------------- 大臂
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=P1)
    boom = bpy.context.object
    boom.name = "boom"
    boom_objs = [
        link("boom_link", P1, P2, 0.46, 0.62, yellow),
    ]
    # 液压缸：贴着大臂下侧，必须跟着大臂一起转，否则横杆会戳出臂外
    hb = cl.round_box("boom_hyd", ((P1[0] + P2[0]) / 2 - math.sin(A_BOOM) * 0.36,
                                   0, (P1[2] + P2[2]) / 2 - math.cos(A_BOOM) * 0.36),
                      (1.60, 0.24, 0.24), steel, 0.03)
    hb.rotation_euler = (0, -A_BOOM, 0)
    boom_objs.append(hb)

    bpy.ops.object.select_all(action='DESELECT')
    for o in boom_objs:
        o.select_set(True)
    boom.select_set(True)
    bpy.context.view_layer.objects.active = boom
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')
    boom.select_set(True)
    house.select_set(True)
    bpy.context.view_layer.objects.active = house
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # ---------------- 小臂
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=P2)
    arm = bpy.context.object
    arm.name = "arm"
    arm_objs = [
        link("arm_link", P2, P3, 0.34, 0.44, yellow),
    ]
    ha = cl.round_box("arm_hyd", ((P2[0] + P3[0]) / 2 - math.sin(A_ARM) * 0.24,
                                 0, (P2[2] + P3[2]) / 2 - math.cos(A_ARM) * 0.24),
                      (1.00, 0.18, 0.18), steel, 0.03)
    ha.rotation_euler = (0, -A_ARM, 0)
    arm_objs.append(ha)

    bpy.ops.object.select_all(action='DESELECT')
    for o in arm_objs:
        o.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    boom.select_set(True)
    bpy.context.view_layer.objects.active = boom
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # ---------------- 铲斗
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=P3)
    bucket = bpy.context.object
    bucket.name = "bucket"
    bx = P3[0]
    bz = P3[2]
    bucket_objs = [
        cl.round_box("bucket_back", (bx + 0.10, 0, bz - 0.42), (0.18, 1.10, 0.94), dark, 0.04),
        cl.round_box("bucket_floor", (bx + 0.52, 0, bz - 0.86), (0.94, 1.10, 0.20), dark, 0.05),
        cl.round_box("bucket_side", (bx + 0.52, -0.52, bz - 0.44), (0.94, 0.10, 0.84), yellow, 0.04),
        cl.round_box("bucket_side", (bx + 0.52, 0.52, bz - 0.44), (0.94, 0.10, 0.84), yellow, 0.04),
        cl.round_box("bucket_lip", (bx + 0.96, 0, bz - 0.80), (0.14, 1.10, 0.14), steel, 0.03),
    ]
    for sy in (-0.38, -0.13, 0.13, 0.38):
        bucket_objs.append(cl.round_box("bucket_tooth", (bx + 1.04, sy, bz - 0.86),
                                        (0.22, 0.13, 0.12), steel, 0.02))
    bpy.ops.object.select_all(action='DESELECT')
    for o in bucket_objs:
        o.select_set(True)
    bucket.select_set(True)
    bpy.context.view_layer.objects.active = bucket
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')
    bucket.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    g = bpy.context.object
    g.name = "ground"
    g.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.setup_lighting()
    return {"house": house, "boom": boom, "arm": arm, "bucket": bucket}


def set_open(parts, opened=True):
    h, b, a, k = parts["house"], parts["boom"], parts["arm"], parts["bucket"]
    if not opened:
        h.rotation_euler = (0, 0, 0)
        b.rotation_euler = (0, 0, 0)
        a.rotation_euler = (0, 0, 0)
        k.rotation_euler = (0, 0, 0)
        return
    h.rotation_euler = (0, 0, 0.80)      # 上车转个身
    b.rotation_euler = (0, -0.26, 0)     # 大臂举一点
    a.rotation_euler = (0, 0.42, 0)      # 小臂折回来
    k.rotation_euler = (0, -0.62, 0)     # 铲斗往上兜住土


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
    aim.location = (0.60, 0, 1.70)
    cam.location = tuple(v * (2.10 if not opened else 2.55) for v in cam.location)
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
    scene.render.filepath = os.path.join(ROOT, "renders", f"excavator_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "excavator.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[excavator] done", view, opened)


if __name__ == "__main__":
    main()