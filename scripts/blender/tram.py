"""有轨电车（真建模 v1）：长方红车身 + 两扇客室门 + 车顶受电弓。

可动分件（GLB 节点名，原点都在铰链上）：
  busdoor_F / busdoor_FL  前门（绕竖直轴外开）
  busdoor_R / busdoor_RL  后门（绕竖直轴外开）

朝向：车头在 -X，z 向上，y 左右。

用法：
  Blender --background --python scripts/blender/tram.py -- --view hero [--open]
产物：
  renders/tram_<view>[_open].png
  assets/models/tram.glb
"""

import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_loft as cl  # noqa: E402

ROOT = cl.ROOT

X0, X1 = -5.60, 5.62
HALF = 1.20
Z0, Z1 = 0.70, 3.05
WHEEL_R, WHEEL_W = 0.40, 0.26
AXLES = (-3.40, 3.40)

DOORS = ((-5.30, -4.30, "busdoor_F", "front"), (4.30, 5.30, "busdoor_R", "rear"))
DOOR_Z = (1.00, 2.80)


def build():
    cl.clear_scene()
    paint = cl.new_material("paint", (0.72, 0.20, 0.17), metallic=0.25, rough=0.34, coat=0.5)
    dark = cl.new_material("trim", (0.045, 0.048, 0.052), rough=0.55)
    glass = cl.make_glass()
    steel = cl.new_material("chrome", (0.62, 0.64, 0.68), metallic=1.0, rough=0.26)
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.9)
    lamp = cl.new_material("lamp", (0.88, 0.86, 0.76), rough=0.12, emission=(1.0, 0.95, 0.8))

    # 车身
    cl.round_box("body", ((X0 + X1) / 2, 0, (Z0 + Z1) / 2),
                 (X1 - X0, HALF * 2, Z1 - Z0), paint, 0.14)
    # 上下饰条
    cl.round_box("skirt", ((X0 + X1) / 2, 0, 0.86), (X1 - X0 - 0.10, HALF * 2 + 0.02, 0.26), dark, 0.04)
    cl.round_box("roof", ((X0 + X1) / 2, 0, Z1 + 0.02), (X1 - X0 - 0.20, HALF * 2 - 0.06, 0.12), dark, 0.04)

    # 侧窗带（两扇门之间与两端各一段）
    for s in (-1, 1):
        cl.round_box("sideglass", ((X0 + X1) / 2, s * (HALF + 0.008), 2.20),
                     (X1 - X0 - 0.60, 0.02, 0.70), glass, 0.02)
        for i in range(6):
            x = X0 + 1.10 + i * 1.62
            cl.round_box("winpost", (x, s * (HALF + 0.02), 2.20), (0.07, 0.03, 0.72), paint, 0.01)
    # 前后挡风
    cl.round_box("windshield", (X0 - 0.008, 0, 2.12), (0.05, 2.00, 1.00), glass, 0.04)
    cl.round_box("rearglass", (X1 + 0.008, 0, 2.12), (0.05, 2.00, 1.00), glass, 0.04)

    # 前脸灯 / 保险杠
    cl.round_box("bumper", (X0 + 0.02, 0, 0.80), (0.22, 2.20, 0.30), dark, 0.05)
    for s in (-1, 1):
        cl.round_box("head", (X0 - 0.02, s * 0.82, 1.10), (0.06, 0.28, 0.20), lamp, 0.03)

    # 受电弓：底座 + 双斜杆 + 顶横条
    cl.round_box("panto_base", (-2.60, 0, Z1 + 0.10), (0.55, 0.55, 0.10), dark, 0.02)
    rod1 = bpy.data.meshes.new("panto_rod1")
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12, radius1=0.03, radius2=0.03, depth=0.90)
    bm.to_mesh(rod1)
    bm.free()
    r1 = bpy.data.objects.new("panto_rod1", rod1)
    bpy.context.collection.objects.link(r1)
    r1.location = (-2.60, 0, Z1 + 0.55)
    r1.rotation_euler = (0, math.radians(28), 0)
    r1.data.materials.append(steel)
    cl.round_box("panto_top", (-2.60, 0, Z1 + 1.02), (0.70, 0.12, 0.08), dark, 0.02)

    # 车门（两侧，原点在铰链）
    doors = {}
    sides = ((1, ""), (-1, "L"))
    for sd, suf in sides:
        for x0, x1, name, hinge in DOORS:
            hx = x0 if hinge == "front" else x1
            full = name + suf
            cy = sd * (HALF + 0.02)
            bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, cy, (DOOR_Z[0] + DOOR_Z[1]) / 2))
            d = bpy.context.object
            d.name = full
            d.scale = (x1 - x0 - 0.04, 0.08, DOOR_Z[1] - DOOR_Z[0] - 0.03)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            b = d.modifiers.new("Bevel", "BEVEL")
            b.width = 0.03
            b.segments = 3
            cl.apply_mods(d)
            cl.smooth(d)
            d.data.materials.append(paint)
            g = cl.round_box(f"{full}_glass", ((x0 + x1) / 2, cy + sd * 0.055, 2.16),
                             (x1 - x0 - 0.20, 0.03, 0.76), glass, 0.02)
            bpy.ops.object.select_all(action='DESELECT')
            g.select_set(True)
            d.select_set(True)
            bpy.context.view_layer.objects.active = d
            bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
            bpy.ops.object.select_all(action='DESELECT')
            bpy.context.scene.cursor.location = (hx, cy, (DOOR_Z[0] + DOOR_Z[1]) / 2)
            d.select_set(True)
            bpy.context.view_layer.objects.active = d
            bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
            bpy.ops.object.select_all(action='DESELECT')
            doors[full] = d
    bpy.context.scene.cursor.location = (0, 0, 0)

    # 车轮（半藏在车身下）
    for x in AXLES:
        for s in (-1, 1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, steel, s * (HALF - WHEEL_W * 0.5))

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("tram", x0=-5.6, x1=5.62, half=1.2, floor_z=0.4)
    cl.setup_lighting()
    return doors


def set_open(doors, opened=True):
    for name, d in doors.items():
        if not opened:
            d.rotation_euler = (0, 0, 0)
            continue
        front = name.startswith("busdoor_F")
        left = name.endswith("L")
        ang = 1.05 if front else -1.05
        d.rotation_euler = (0, 0, ang if not left else -ang)


def main():
    argv = sys.argv
    view, opened = "hero", False
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if "--view" in rest:
            view = rest[rest.index("--view") + 1]
        opened = "--open" in rest

    doors = build()
    set_open(doors, opened)
    cl.setup_camera(view)
    cam = bpy.context.scene.camera
    aim = bpy.data.objects["aim"]
    aim.location = (0.0, 0, 1.70)
    cam.location = tuple(v * 2.80 for v in cam.location)
    cam.data.lens = 60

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
    scene.render.filepath = os.path.join(ROOT, "renders", f"tram_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(doors, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "tram.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[tram] done", view, opened)


if __name__ == "__main__":
    main()
