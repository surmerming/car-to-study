"""混凝土搅拌车（真建模 v1）：罐子能转、卸料槽能放下来。

为什么罐子单独做成一个物体：
  罐体是绕自身轴线持续旋转的，所以几何必须建在"局部 X 轴就是罐子里那根轴"的坐标系里，
  倾斜角放到物体的 rotation 上，网页里用 rotateOnAxis(局部 X) 转，才转得正——
  如果用欧拉角直接改 rotation.x，倾斜会被套进复合顺序里，罐子会一边转一边晃。

用法：
  Blender --background --python scripts/blender/mixer_truck.py -- --view hero [--open]
产物：
  renders/mixer_<view>[_open].png
  assets/models/mixer_truck.glb   可动件：drum（旋转）、chute（绕横向轴放下）
"""

import math
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_loft as cl  # noqa: E402

ROOT = cl.ROOT

# 车身尺寸（真车 9 米级）
CAB_X = (-4.55, -2.70)
BODY_X = (-2.70, 4.35)
HALF = 1.22
WHEEL_R = 0.56
WHEEL_W = 0.36
WHEELS = (-3.45, 2.55, 3.72)

DRUM_C = (0.55, 0.0, 2.42)     # 罐体中心
DRUM_TILT = -0.105             # 尾部抬高约 6°
DRUM_R1, DRUM_R2, DRUM_L = 0.58, 1.08, 4.40


def drum_body(name, loc, size, mat, bevel=0.02):
    return cl.round_box(name, loc, size, mat, bevel)


def build():
    cl.clear_scene()
    white = cl.new_material("paint", (0.90, 0.91, 0.92), metallic=0.30, rough=0.30, coat=0.6)
    band = cl.new_material("band", (0.60, 0.06, 0.07), metallic=0.20, rough=0.38)
    # 罐体单独一个材质名：网页只给 paint 换色，罐体保留浅色，和驾驶室拉开层次
    drumw = cl.new_material("drum_paint", (0.93, 0.94, 0.95), metallic=0.30, rough=0.28, coat=0.6)
    dark = cl.new_material("trim", (0.055, 0.058, 0.062), rough=0.55)
    steel = cl.new_material("chrome", (0.76, 0.78, 0.81), metallic=1.0, rough=0.22)
    glass = cl.make_glass()
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.9)
    lamp = cl.new_material("lamp", (0.85, 0.86, 0.85), rough=0.12, emission=(0.9, 0.9, 0.85))

    ox0, ox1 = CAB_X
    bx0, bx1 = BODY_X

    # 底盘
    cl.round_box("chassis", ((ox0 + bx1) / 2, 0, 0.64), (bx1 - ox0, 2.00, 0.32), dark, 0.03)

    # 驾驶室
    cl.round_box("cab", ((ox0 + ox1) / 2, 0, 1.92), (ox1 - ox0, HALF * 2, 1.86), white, 0.10)
    cl.round_box("cab_roof", ((ox0 + ox1) / 2, 0, 2.84), (ox1 - ox0 - 0.10, HALF * 2 - 0.06, 0.10), white, 0.05)
    cl.round_box("windshield", (ox0 + 0.014, 0, 2.32), (0.04, 1.76, 0.76), glass, 0.02)
    for s in (-1, 1):
        cl.round_box("cabwin", ((ox0 + ox1) / 2 + 0.42, s * (HALF + 0.006), 2.34),
                     (1.00, 0.02, 0.56), glass, 0.02)
    cl.round_box("stripe", ((ox0 + ox1) / 2, 0, 1.30), (ox1 - ox0 + 0.01, HALF * 2 + 0.02, 0.13), band, 0.02)

    # 前脸
    cl.round_box("grille", (ox0 - 0.02, 0, 1.60), (0.06, 1.40, 0.40), dark, 0.03)
    for gz in (1.48, 1.72):
        cl.round_box("grille_bar", (ox0 - 0.045, 0, gz), (0.04, 1.34, 0.05), steel, 0.012)
    for s in (-1, 1):
        cl.round_box("head", (ox0 - 0.02, s * 0.84, 1.10), (0.06, 0.34, 0.24), lamp, 0.04)
    cl.round_box("bumper", (ox0 - 0.07, 0, 0.88), (0.16, 2.26, 0.34), steel, 0.05)

    # 罐体支架：前后两个 A 形托架（两根立柱 + 横梁，别做成整块板挡视线）
    for fx, fw in ((-1.40, 0.34), (2.98, 0.38)):
        for s_ in (-1, 1):
            cl.round_box("drum_leg", (fx, s_ * 0.82, 1.62), (fw, 0.20, 1.34), white, 0.05)
        cl.round_box("drum_saddle", (fx, 0, 2.26), (fw + 0.04, 1.74, 0.20), dark, 0.06)

    # ---- 罐体：几何建在"局部 X 就是罐轴"的坐标系里，再给物体一个倾斜
    bpy.ops.mesh.primitive_cone_add(vertices=64, radius1=DRUM_R1, radius2=DRUM_R2,
                                    depth=DRUM_L, location=(0, 0, 0),
                                    rotation=(0, math.pi / 2, 0))
    cone = bpy.context.object
    cone.name = "drum_shell"
    # 关键：先把旋转烘进网格，物体自身旋转归零；否则 join 之后再把 rotation 改成倾斜，
    # 罐体会被"补偿"成竖直立起来（第一版就是翻在这个坑里）
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    cl.apply_mods(cone)
    cone.data.materials.append(drumw)
    cl.smooth(cone)

    # 螺旋带：用一条真正的网格带（bmesh）贴着锥面绕，比一堆小方块干净得多
    strips = []
    turns, steps = 2.2, 140
    for k in (0.0, math.pi):
        rows = []
        for i in range(steps + 1):
            t = i / steps
            ang = k + t * turns * math.tau
            x = -DRUM_L / 2 + t * DRUM_L
            r = DRUM_R1 + (DRUM_R2 - DRUM_R1) * t + 0.035
            # 带宽换算成角度；注意条带是平的弦，中点会比圆面低一个"弧高"，
            # 抬升量必须大于弧高（r·(1-cos(half))），否则罐面会从中间透出来
            half = 0.145 / max(r, 0.3)
            rows.append([(x, r * math.sin(ang - half), r * math.cos(ang - half)),
                         (x, r * math.sin(ang), r * math.cos(ang)),
                         (x, r * math.sin(ang + half), r * math.cos(ang + half))])
        me = bpy.data.meshes.new("drum_spiral_mesh")
        bm = bmesh.new()
        grid = [[bm.verts.new(v) for v in row] for row in rows]
        bm.verts.ensure_lookup_table()
        for i in range(len(grid) - 1):
            for j in range(2):
                bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("drum_spiral", me)
        bpy.context.collection.objects.link(ob)
        ob.data.materials.append(band)
        cl.smooth(ob)
        strips.append(ob)

    # 罐口（尾部法兰）+ 端盖
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=DRUM_R2 + 0.02, depth=0.10,
                                        location=(DRUM_L / 2, 0, 0), rotation=(0, math.pi / 2, 0))
    flange = bpy.context.object
    flange.name = "drum_flange"
    flange.data.materials.append(dark)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    cl.smooth(flange)
    strips.append(flange)

    # 合并成一个物体：原点保持在几何中心（世界原点），罐轴 = 局部 X
    bpy.ops.object.select_all(action='DESELECT')
    cone.select_set(True)
    for s in strips:
        s.select_set(True)
    bpy.context.view_layer.objects.active = cone
    bpy.ops.object.join()
    drum = bpy.context.object
    drum.name = "drum"
    drum.location = DRUM_C
    drum.rotation_euler = (0, DRUM_TILT, 0)     # 尾部抬高：罐子斜着转才顺
    cl.smooth(drum)

    # 进料斗（尾部上方的大漏斗，跟着车不转）
    cl.round_box("hopper", (3.95, 0, 3.30), (0.86, 1.70, 0.86), white, 0.05)
    cl.round_box("hopper_mouth", (3.95, 0, 3.74), (0.66, 1.30, 0.10), dark, 0.03)
    cl.round_box("hopper_post", (3.62, 0, 2.88), (0.14, 0.14, 0.86), steel, 0.02)

    # 卸料槽：铰在上缘，放下来才能倒料
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(4.30, 0, 2.30))
    chute = bpy.context.object
    chute.name = "chute"
    chute_objs = [
        cl.round_box("chute_tray", (4.72, 0, 2.02), (0.86, 0.44, 0.42), band, 0.04),
        cl.round_box("chute_lip", (5.16, 0, 1.94), (0.10, 0.52, 0.10), steel, 0.02),
        cl.round_box("chute_arm", (4.34, 0, 2.22), (0.30, 0.16, 0.16), steel, 0.02),
    ]
    bpy.ops.object.select_all(action='DESELECT')
    for o in chute_objs:
        o.select_set(True)
    chute.select_set(True)
    bpy.context.view_layer.objects.active = chute
    bpy.ops.object.parent_set(type='OBJECT', keep_transform=True)
    bpy.ops.object.select_all(action='DESELECT')

    # 罐体后面的护罩 + 尾灯
    cl.round_box("rear_guard", (4.20, 0, 1.35), (0.24, 2.10, 0.16), dark, 0.04)
    for s in (-1, 1):
        cl.round_box("taillight", (bx1 + 0.01, s * 0.90, 1.05), (0.05, 0.20, 0.26),
                     cl.new_material("tail", (0.6, 0.03, 0.03), rough=0.25, emission=(0.9, 0.05, 0.05)), 0.03)

    # 车轮：前 1 后 2
    for x in WHEELS:
        for s in (-1, 1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, steel, s * (HALF - WHEEL_W * 0.42))
    for x in (-3.45, 2.55, 3.72):
        for s in (-1, 1):
            arch = None
            pass

    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    g = bpy.context.object
    g.name = "ground"
    g.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.add_interior("truck", x0=-4.55, x1=-2.7, half=1.22, floor_z=1.2)
    cl.setup_lighting()
    return {}


def set_open(opened=True):
    c = bpy.data.objects.get("chute")
    if c:
        c.rotation_euler = (0, 0, 0) if not opened else (0, 0.62, 0)


def main():
    argv = sys.argv
    view, opened = "hero", False
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if "--view" in rest:
            view = rest[rest.index("--view") + 1]
        opened = "--open" in rest

    build()
    set_open(opened)
    cl.setup_camera(view)
    cam = bpy.context.scene.camera
    aim = bpy.data.objects["aim"]
    aim.location = (0.10, 0, 1.60)
    cam.location = tuple(v * 2.20 for v in cam.location)
    cam.data.lens = 66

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
    scene.render.filepath = os.path.join(ROOT, "renders", f"mixer_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "mixer_truck.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[mixer_truck] done", view, opened)


if __name__ == "__main__":
    main()