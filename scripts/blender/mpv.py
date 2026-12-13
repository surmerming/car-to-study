"""MPV 面包客车（真建模 v1）：短车头 + 高方厢，双侧四门 + 前盖 + 尾门。

可动分件（GLB 节点名，原点都在铰链上）：
  door_FL / door_FR / door_RL / door_RR  四门（绕竖直轴）
  hood                                   前盖（铰链靠车厢，前端抬起）
  trunk                                  尾门（上缘铰链，向上掀起）

朝向：车头在 -X，z 向上，y 左右。

用法：
  Blender --background --python scripts/blender/mpv.py -- --view hero [--open]
产物：
  renders/mpv_<view>[_open].png
  assets/models/mpv.glb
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

CAB_X = (-2.40, -1.05)
BODY_X = (-1.05, 2.40)
HALF = 0.96
Z0, Z1 = 0.55, 1.92
WHEEL_R, WHEEL_W = 0.34, 0.24
AXLES = (-1.58, 1.62)

# 四门
DOORS = dict(
    door_FL=dict(x=(-2.25, -1.20), z=(0.90, 1.75), side=-1, hinge="front"),
    door_FR=dict(x=(-2.25, -1.20), z=(0.90, 1.75), side=1, hinge="front"),
    door_RL=dict(x=(-0.90, 0.90), z=(0.90, 1.75), side=-1, hinge="front"),
    door_RR=dict(x=(-0.90, 0.90), z=(0.90, 1.75), side=1, hinge="front"),
)
HOOD = dict(x=(-2.30, -1.30), z=(1.74, 1.84), hinge="rear")
TAIL = dict(z=(0.90, 1.75), half_y=0.80)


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
    paint = cl.new_material("paint", (0.91, 0.92, 0.93), metallic=0.25, rough=0.30, coat=0.6)
    dark = cl.new_material("trim", (0.045, 0.048, 0.052), rough=0.55)
    glass = cl.make_glass()
    steel = cl.new_material("chrome", (0.76, 0.78, 0.81), metallic=1.0, rough=0.22)
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.9)
    lamp = cl.new_material("lamp", (0.85, 0.86, 0.85), rough=0.12, emission=(0.9, 0.9, 0.85))
    tail = cl.new_material("tail", (0.6, 0.03, 0.03), rough=0.25, emission=(0.9, 0.05, 0.05))

    ox0, ox1 = CAB_X
    bx0, bx1 = BODY_X

    # 底盘
    cl.round_box("chassis", ((ox0 + bx1) / 2, 0, 0.60), (bx1 - ox0 - 0.1, 1.60, 0.26), dark, 0.03)

    # 驾驶室
    cl.round_box("cab", ((ox0 + ox1) / 2, 0, (0.90 + 1.80) / 2),
                 (ox1 - ox0, HALF * 2, 1.80 - 0.90), paint, 0.09)
    cl.round_box("windshield", (ox0 + 0.012, 0, 1.50), (0.04, 1.70, 0.56), glass, 0.02)
    for s in (-1, 1):
        cl.round_box("cabwin", ((ox0 + ox1) / 2 + 0.26, s * (HALF + 0.006), 1.48),
                     (0.78, 0.02, 0.44), glass, 0.02)

    # 后厢
    cl.round_box("body", ((bx0 + bx1) / 2, 0, (0.86 + Z1) / 2),
                 (bx1 - bx0, HALF * 2, Z1 - 0.86), paint, 0.08)
    for s in (-1, 1):
        cl.round_box("sideglass", ((bx0 + bx1) / 2, s * (HALF + 0.008), 1.66),
                     (bx1 - bx0 - 0.36, 0.02, 0.46), glass, 0.02)
    cl.round_box("rearglass", (bx1 + 0.008, 0, 1.58), (0.05, 1.60, 0.54), glass, 0.03)

    parts = {}

    # ---- 四门
    for name, o in DOORS.items():
        x0, x1 = o["x"]
        z0, z1 = o["z"]
        s = o["side"]
        hx = x0 if o["hinge"] == "front" else x1
        hinge = (hx, s * HALF, z0)
        center = ((x0 + x1) / 2, s * HALF, (z0 + z1) / 2)
        parts[name] = panel(name, hinge, center, (x1 - x0, 0.10, z1 - z0), paint, 0.03)
        # 门上小窗跟随门板
        win = cl.round_box("doorwin", ((x0 + x1) / 2, s * (HALF + 0.055), 1.48),
                           (x1 - x0 - 0.18, 0.03, 0.42), glass, 0.02)
        bpy.ops.object.select_all(action='DESELECT')
        win.select_set(True)
        parts[name].select_set(True)
        bpy.context.view_layer.objects.active = parts[name]
        bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
        bpy.ops.object.select_all(action='DESELECT')
        hx_mid = x0 + 0.12
        handle = cl.round_box("handle", (hx_mid, s * (HALF + 0.06), 1.20),
                              (0.075, 0.012, 0.017), dark, 0.006)
        bpy.ops.object.select_all(action='DESELECT')
        handle.select_set(True)
        parts[name].select_set(True)
        bpy.context.view_layer.objects.active = parts[name]
        bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
        bpy.ops.object.select_all(action='DESELECT')

    # ---- 前盖
    hx0, hx1 = HOOD["x"]
    hz0, hz1 = HOOD["z"]
    hhinge = hx1 if HOOD["hinge"] == "rear" else hx0
    parts["hood"] = panel(
        "hood", (hhinge, 0, hz1), ((hx0 + hx1) / 2, 0, (hz0 + hz1) / 2),
        (hx1 - hx0, HALF * 2 - 0.06, 0.06), paint, 0.015)

    # ---- 尾门
    tz0, tz1 = TAIL["z"]
    ty = TAIL["half_y"]
    tail_panel = panel(
        "trunk", (bx1, 0, tz1), (bx1 + 0.02, 0, (tz0 + tz1) / 2),
        (0.06, ty * 2, tz1 - tz0), paint, 0.03)
    parts["trunk"] = tail_panel
    rear_glass = cl.round_box("rearglass_door", (bx1 + 0.055, 0, 1.58), (0.03, ty * 2 - 0.20, 0.54), glass, 0.03)
    bpy.ops.object.select_all(action='DESELECT')
    rear_glass.select_set(True)
    tail_panel.select_set(True)
    bpy.context.view_layer.objects.active = tail_panel
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # 前脸
    cl.round_box("grille", (ox0 - 0.02, 0, 1.16), (0.06, 1.16, 0.30), dark, 0.03)
    for s in (-1, 1):
        cl.round_box("head", (ox0 - 0.02, s * 0.72, 0.92), (0.06, 0.28, 0.18), lamp, 0.03)
    cl.round_box("bumper", (ox0 - 0.06, 0, 0.72), (0.14, 1.80, 0.24), steel, 0.04)
    for s in (-1, 1):
        cl.round_box("taillight", (bx1 + 0.01, s * 0.78, 1.10), (0.05, 0.16, 0.24), tail, 0.03)

    # 后视镜
    for s in (-1, 1):
        cl.round_box("mirror_arm", (ox0 + 0.16, s * 1.00, 1.40), (0.05, 0.06, 0.02), dark, 0.008)
        cl.round_box("mirror", (ox0 + 0.18, s * 1.06, 1.42), (0.06, 0.08, 0.05), dark, 0.016)

    # 车轮
    for x in AXLES:
        for s in (-1, 1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, steel, s * (HALF - WHEEL_W * 0.45))

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("van", x0=-1.05, x1=2.4, half=0.96, floor_z=0.3)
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
    aim.location = (0.0, 0, 1.10)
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
    scene.render.filepath = os.path.join(ROOT, "renders", f"mpv_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "mpv.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[mpv] done", view, opened)


if __name__ == "__main__":
    main()
