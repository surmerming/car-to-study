"""城市公交车（真建模 v1）：车身带门洞，两扇车门能向外开。

朝向和其它车一致：车头在 -X。

用法：
  Blender --background --python scripts/blender/bus.py -- --view hero [--open]
产物：
  renders/bus_<view>[_open].png
  assets/models/bus.glb   可动件：busdoor_F / busdoor_R（绕竖直轴外开）
"""

import math
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_loft as cl  # noqa: E402

ROOT = cl.ROOT

X0, X1 = -5.75, 5.75          # 车身前后
HALF = 1.26                   # 半宽
Z0, Z1 = 0.92, 3.05           # 车身下沿 / 上沿
WHEEL_R, WHEEL_W = 0.55, 0.34
AXLES = (-3.50, 3.60)

# 两扇门：(x0, x1, 名字, 铰链在哪一端)
DOORS = ((-5.32, -4.36, "busdoor_F", "front"), (0.55, 1.90, "busdoor_R", "rear"))
DOOR_Z = (0.98, 2.74)


def boolean(obj, cutter, op="DIFFERENCE"):
    m = obj.modifiers.new("bool", "BOOLEAN")
    m.operation = op
    m.object = cutter
    cl.apply_mods(obj)
    bpy.data.objects.remove(cutter, do_unlink=True)


def cutter(x0, x1, y0, y1, z0, z1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    c = bpy.context.object
    c.scale = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return c


def build():
    cl.clear_scene()
    yellow = cl.new_material("paint", (0.95, 0.72, 0.08), metallic=0.35, rough=0.28, coat=0.7)
    white = cl.new_material("white", (0.92, 0.93, 0.94), rough=0.38)
    dark = cl.new_material("trim", (0.045, 0.048, 0.052), rough=0.55)
    glass = cl.make_glass()
    steel = cl.new_material("chrome", (0.76, 0.78, 0.81), metallic=1.0, rough=0.22)
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.9)
    lamp = cl.new_material("lamp", (0.88, 0.86, 0.76), rough=0.12, emission=(1.0, 0.95, 0.8))

    # 车身
    body = cl.round_box("body", ((X0 + X1) / 2, 0, (Z0 + Z1) / 2),
                        (X1 - X0, HALF * 2, Z1 - Z0), yellow, 0.14)
    # 白色腰线
    cl.round_box("beltline", ((X0 + X1) / 2, 0, 1.86), (X1 - X0 + 0.01, HALF * 2 + 0.02, 0.12), white, 0.02)
    # 裙边
    cl.round_box("skirt", ((X0 + X1) / 2, 0, 1.02), (X1 - X0 - 0.10, HALF * 2 + 0.02, 0.24), dark, 0.04)

    # 门洞：两侧都开（快速公交 BRT 就是这么上下客的），顺带保证不管从哪边看都看得到门
    SIDES = ((1, ""), (-1, "L"))
    for x0, x1, _n, _h in DOORS:
        for sd, _suf in SIDES:
            boolean(body, cutter(x0, x1, sd * (HALF - 0.30), sd * (HALF + 0.10), DOOR_Z[0], DOOR_Z[1]))

    # 侧窗（一整条深色玻璃带，被门洞自然断开）
    for s in (-1, 1):
        cl.round_box("sideglass", ((X0 + X1) / 2, s * (HALF + 0.008), 2.34),
                     (X1 - X0 - 0.30, 0.02, 0.62), glass, 0.02)
        # 窗框分割条
        for i in range(6):
            x = X0 + 1.05 + i * 1.62
            cl.round_box("winpost", (x, s * (HALF + 0.02), 2.34), (0.07, 0.03, 0.64), white, 0.01)
    # 前挡风 + 后窗
    cl.round_box("windshield", (X0 - 0.008, 0, 2.30), (0.05, 2.24, 0.94), glass, 0.04)
    cl.round_box("rearglass", (X1 + 0.008, 0, 2.32), (0.05, 2.10, 0.78), glass, 0.04)
    # 车顶空调
    cl.round_box("roof_ac", (-1.20, 0, 3.14), (2.10, 1.40, 0.22), white, 0.06)
    cl.round_box("roof_ac2", (2.60, 0, 3.12), (1.40, 1.20, 0.16), white, 0.05)

    # 前脸：保险杠、大灯、线路牌
    cl.round_box("front_sign", (X0 - 0.012, 0, 2.86), (0.05, 1.50, 0.20), dark, 0.02)
    cl.round_box("bumper", (X0 + 0.02, 0, 0.86), (0.22, 2.40, 0.34), dark, 0.05)
    for s in (-1, 1):
        cl.round_box("head", (X0 - 0.02, s * 0.92, 1.28), (0.06, 0.34, 0.22), lamp, 0.03)
        cl.round_box("tail", (X1 + 0.02, s * 0.92, 1.30), (0.06, 0.28, 0.30),
                     cl.new_material("tail", (0.6, 0.03, 0.03), rough=0.25, emission=(0.9, 0.05, 0.05)), 0.03)

    # 车门：原点挪到铰链，门才能绕边开
    doors = {}
    for sd, suf in SIDES:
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
            d.data.materials.append(yellow)
            g = cl.round_box(f"{full}_glass", ((x0 + x1) / 2, cy + sd * 0.055, 2.30),
                             (x1 - x0 - 0.20, 0.03, 0.72), glass, 0.02)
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

    # 车轮
    for x in AXLES:
        for s in (-1, 1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, steel, s * (HALF - WHEEL_W * 0.5))
        # 轮眉
        for s in (-1, 1):
            cl.round_box("wheel_arch", (x, s * (HALF + 0.005), 1.28), (1.30, 0.02, 0.16), dark, 0.02)

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    g = bpy.context.object
    g.name = "ground"
    g.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("bus", x0=-5.6, x1=5.62, half=1.26, floor_z=0.4)
    cl.setup_lighting()
    return doors


def set_open(doors, opened=True):
    for name, d in doors.items():
        if not opened:
            d.rotation_euler = (0, 0, 0)
            continue
        # 前门铰在前缘、后门铰在后缘，符号相反；左右两侧再翻一次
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
    aim.location = (0.0, 0, 1.60)
    cam.location = tuple(v * 2.60 for v in cam.location)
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
    scene.render.filepath = os.path.join(ROOT, "renders", f"bus_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(doors, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "bus.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[bus] done", view, opened)


if __name__ == "__main__":
    main()