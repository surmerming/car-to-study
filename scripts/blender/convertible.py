"""敞篷车 v5：可开门版本 —— 在 v2 放样车身的基础上切出门/前盖/后盖，并补上内饰。

和 v2 的区别：
  1. 车身先做 Solidify（向内 5 cm）变成"空壳"，开门后能看见车厢。
  2. 门洞/前后盖用布尔切出来，门板与盖板做成独立物体，物体原点放在铰链处，
     这样 GLB 里每个零件都是一个可独立旋转的节点（three.js 里直接转 rotation 就行）。
  3. 补内饰：地板、四个座椅、仪表台、方向盘，开门后不至于是个空壳。

用法：
  Blender --background --python scripts/blender/car_open.py -- --car sedan --view hero
  Blender --background --python scripts/blender/car_open.py -- --car sedan --view hero --open
产物：
  renders/sedan_open_<view>[_open].png
  assets/models/sedan_open.glb（node 名：door_FL / door_FR / door_RL / door_RR / hood / trunk）
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import car_loft as cl          # 复用 v2 的车身放样、材质、灯光、机位

ROOT = cl.ROOT
CFG = cl.CARS["convertible"]

# 门/盖开口（世界坐标，x 前后，y 左右，z 上下）
OPENINGS = dict(
    door_CL=dict(x=(-0.88, 0.34), z=(0.245, 0.722), side=-1, hinge="front"),
    door_CR=dict(x=(-0.88, 0.34), z=(0.245, 0.722), side=1, hinge="front"),
    trunk=dict(x=(1.30, 2.06), z=(0.580, 0.722), side=0, hinge="front"),
)

OPEN_ANGLE = dict(door=math.radians(62), trunk=math.radians(34))


def boolean(obj, cutter, op="DIFFERENCE"):
    mod = obj.modifiers.new("bool", "BOOLEAN")
    mod.operation = op
    mod.object = cutter
    mod.solver = "EXACT"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def box_cutter(name, x0, x1, y0, y1, z0, z1):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    c = bpy.context.object
    c.name = name
    c.scale = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return c


def make_panel(name, hinge, center, size, mat, bevel=0.012):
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
    paint = cl.new_material("paint", CFG["paint"], metallic=0.42, rough=0.24, coat=1.0)
    glass = cl.new_material("glass", (0.016, 0.021, 0.030), metallic=0.0, rough=0.10)
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.88)
    chrome = cl.new_material("chrome", (0.78, 0.80, 0.84), metallic=1.0, rough=0.16)
    trim = cl.new_material("trim", (0.022, 0.022, 0.024), rough=0.55)
    cabin_mat = cl.new_material("interior", (0.055, 0.06, 0.07), rough=0.8)
    seat_mat = cl.new_material("seat", (0.10, 0.11, 0.13), rough=0.75)
    lamp = cl.new_material("lamp", (0.80, 0.83, 0.86), rough=0.10, emission=(0.85, 0.88, 0.95))
    tail = cl.new_material("tail", (0.55, 0.02, 0.02), rough=0.25, emission=(0.9, 0.05, 0.05))
    ground_mat = cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0)

    # ---- 车身空壳
    body = cl.loft("body", CFG["body"], paint, subsurf=2, r_top=0.15, r_bot=0.05)
    cl.paint_trim(body, trim)
    cl.apply_mods(body)
    sol = body.modifiers.new("shell", "SOLIDIFY")
    sol.thickness = 0.05
    sol.offset = -1.0
    cl.apply_mods(body)
    cl.cut_arches(body, CFG["wheel_x"], CFG["wheel_r"], 2.6)
    # 敞篷车的关键：把座舱顶整块剜掉，露出里面的座位
    boolean(body, box_cutter("cock", -1.02, 0.64, -0.745, 0.745, 0.700, 1.60))
    cl.smooth(body, 46)

    # ---- 敞篷车没有车顶：只立一块挡风玻璃、两根 A 柱、一根上横梁
    ws = cl.round_box("windscreen", (-0.99, 0, 0.960), (0.030, 1.500, 0.540), glass, 0.008)
    ws.rotation_euler.y = math.radians(28)          # 上沿往后仰
    for side in (-1, 1):                            # A 柱
        pil = cl.round_box("apillar", (-1.02, side * 0.752, 0.960), (0.055, 0.055, 0.560), chrome, 0.014)
        pil.rotation_euler.y = math.radians(28)
    bar = cl.round_box("windbar", (-0.865, 0, 1.196), (0.070, 1.560, 0.060), chrome, 0.016)
    bar.rotation_euler.y = math.radians(28)
    for side in (-1, 1):                            # 座椅后面的防滚拱
        cl.round_box("hoop", (0.08, side * 0.360, 0.855), (0.110, 0.420, 0.230), chrome, 0.090)

    # ---- 切门洞 / 盖板洞：零件从车身上直接切出来，保证曲面贴合
    src = body.copy()
    src.data = body.data.copy()
    bpy.context.collection.objects.link(src)

    parts = {}
    for name, o in OPENINGS.items():
        x0, x1 = o["x"]
        z0, z1 = o["z"]
        if o["side"] == 0:
            c1 = box_cutter(name + "_c1", x0, x1, -0.86, 0.86, z0, z1 + 0.06)
            panel = src.copy()
            panel.data = src.data.copy()
            bpy.context.collection.objects.link(panel)
            panel.name = name
            boolean(panel, c1, "INTERSECT")
            c2 = box_cutter(name + "_c2", x0, x1, -0.86, 0.86, z0, z1 + 0.06)
            boolean(body, c2)
            hx = x1 if o["hinge"] == "rear" else x0      # 前盖铰链靠车厢一侧
            hinge = (hx, 0.0, z1)
        else:
            y_in = -0.30 * o["side"]
            c1 = box_cutter(name + "_c1", x0, x1, 1.2 * o["side"], y_in, z0, z1)
            panel = src.copy()
            panel.data = src.data.copy()
            bpy.context.collection.objects.link(panel)
            panel.name = name
            boolean(panel, c1, "INTERSECT")
            c2 = box_cutter(name + "_c2", x0, x1, 1.2 * o["side"], y_in, z0, z1)
            boolean(body, c2)
            hx = x0 if o["hinge"] == "front" else x1
            hinge = (hx, o["side"] * 0.80, z0 + 0.02)

        bpy.context.scene.cursor.location = hinge
        for ob in bpy.context.selected_objects:
            ob.select_set(False)
        panel.select_set(True)
        bpy.context.view_layer.objects.active = panel
        bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        panel.select_set(False)
        cl.smooth(panel, 40)

        if o["side"] != 0:                    # 门内饰板 + 门扶手，开门后才像"门"
            card = bpy.ops.mesh.primitive_cube_add(
                size=1, location=((x0 + x1) / 2, o["side"] * (0.80 - 0.075), (z0 + z1) / 2))
            card = bpy.context.object
            card.name = name + "_card"
            card.scale = ((x1 - x0) * 0.82, 0.05, (z1 - z0) * 0.66)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            cb = card.modifiers.new("bv", "BEVEL")
            cb.width = 0.025
            cb.segments = 2
            cl.apply_mods(card)
            card.data.materials.append(seat_mat)
            card.parent = panel
            card.matrix_parent_inverse = panel.matrix_world.inverted()

            rail = bpy.ops.mesh.primitive_cube_add(
                size=1, location=((x0 + x1) / 2 + 0.10, o["side"] * (0.80 - 0.045), z1 - 0.075))
            rail = bpy.context.object
            rail.name = name + "_rail"
            rail.scale = ((x1 - x0) * 0.62, 0.035, 0.035)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            rail.data.materials.append(trim)
            rail.parent = panel
            rail.matrix_parent_inverse = panel.matrix_world.inverted()

        parts[name] = panel

    bpy.data.objects.remove(src, do_unlink=True)

    # ---- 内饰
    def box(name, x0, x1, y0, y1, z0, z1, mat):
        bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        o = bpy.context.object
        o.name = name
        o.scale = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(mat)
        return o

    box("floor", -1.06, 0.95, -0.800, 0.800, 0.300, 0.340, cabin_mat)
    box("dash", -0.95, -0.80, -0.72, 0.72, 0.560, 0.700, cabin_mat)
    box("console", -0.25, 0.50, -0.14, 0.14, 0.275, 0.430, cabin_mat)
    box("trunk_well", 1.34, 2.02, -0.560, 0.560, 0.480, 0.570, cabin_mat)
    for sy in (-0.34, 0.34):                      # 两张座椅
        box("seat_base", -0.36, 0.06, sy - 0.22, sy + 0.22, 0.340, 0.420, seat_mat)
        box("seat_back", -0.54, -0.40, sy - 0.22, sy + 0.22, 0.420, 0.780, seat_mat)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.15, minor_radius=0.018,
                                     location=(-0.74, -0.34, 0.640),
                                     rotation=(0, math.radians(62), 0))
    wheel = bpy.context.object
    wheel.data.materials.append(trim)

    # ---- 轮子 / 灯 / 细节（沿用 v2 的做法）
    r, w = CFG["wheel_r"], CFG["wheel_w"]
    half = CFG["body"][len(CFG["body"]) // 2][1]
    for x in CFG["wheel_x"]:
        for sgn in (1, -1):
            cl.make_wheel(x, r, w, rubber, chrome, sgn * (half - w * 0.42))

    hx, hy, hz = CFG["lights"]["head"]
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0,
                                             location=(hx, side * hy, hz))
        hl = bpy.context.object
        hl.scale = (0.040, 0.170, 0.032)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        cl.smooth(hl)
        hl.data.materials.append(lamp)

    cl.round_box("grille", (hx - 0.10, 0, hz - 0.075), (0.04, 0.30, 0.058), trim, 0.016)
    cl.round_box("intake", (hx - 0.075, 0, 0.355), (0.045, 0.40, 0.06), trim, 0.018)
    cl.round_box("plate", (hx - 0.03, 0, 0.44), (0.03, 0.15, 0.045), chrome, 0.008)

    tx, ty, tz = CFG["lights"]["tail"]
    for side in (-1, 1):
        cl.round_box("tail", (tx, side * ty, tz), (0.05, 0.14, 0.06), tail, 0.018)

    for side in (-1, 1):
        cl.round_box("mirror_arm", (-0.72, side * 0.915, 0.790), (0.05, 0.06, 0.018), trim, 0.008)
        cl.round_box("mirror", (-0.70, side * 0.975, 0.815), (0.055, 0.080, 0.038), trim, 0.016)

    # 侧裙 + 门把手
    for side in (-1, 1):
        cl.round_box("skirt", (0.05, side * 0.895, 0.205), (1.25, 0.040, 0.055), trim, 0.020)
        cl.round_box("handle", (-0.10, side * 0.930, 0.640), (0.10, 0.030, 0.026), chrome, 0.010)

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(ground_mat)

    cl.setup_lighting()
    return parts


def set_open(parts, opened=True):
    """敞篷车：两扇门绕竖轴平着往外摆，后盖绕横轴掀起。"""
    for name, o in parts.items():
        if not opened:
            o.rotation_euler = (0, 0, 0)
            continue
        if name.startswith("door"):
            o.rotation_euler.z = -OPEN_ANGLE["door"] if name.endswith("L") else OPEN_ANGLE["door"]
        else:
            o.rotation_euler.y = -OPEN_ANGLE["trunk"]


def main():
    argv = sys.argv
    view = "hero"
    opened = False
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if "--view" in rest:
            view = rest[rest.index("--view") + 1]
        opened = "--open" in rest

    parts = build()
    set_open(parts, opened)
    cl.setup_camera(view)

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
    suffix = "_open" if opened else ""
    scene.render.filepath = os.path.join(ROOT, "renders", f"convertible_{view}{suffix}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)                       # 导出时全部闭合
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(ROOT, "assets", "models", "convertible.glb"),
        export_format="GLB", export_apply=True, use_selection=False,
    )
    print("[convertible] done", view, opened)


if __name__ == "__main__":
    main()