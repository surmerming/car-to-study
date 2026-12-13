"""SUV v7：可开门版本 —— 在 v2 放样车身的基础上切出门/前盖/后盖，并补上内饰。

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
CFG = cl.CARS["suv"]

# 门/盖开口（世界坐标，x 前后，y 左右，z 上下）
OPENINGS = dict(
    door_FL=dict(x=(-1.48, -0.30), z=(0.340, 1.020), side=-1, hinge="front"),
    door_FR=dict(x=(-1.48, -0.30), z=(0.340, 1.020), side=1, hinge="front"),
    door_RL=dict(x=(-0.22, 0.92), z=(0.340, 1.020), side=-1, hinge="rear"),
    door_RR=dict(x=(-0.22, 0.92), z=(0.340, 1.020), side=1, hinge="rear"),
    hood=dict(x=(-2.24, -1.62), z=(0.960, 1.030), side=0, hinge="rear"),
    tailgate_up=dict(x=(2.28, 2.46), z=(0.420, 1.020), side=0, hinge="rear"),
)

OPEN_ANGLE = dict(door=math.radians(52), hood=math.radians(34), tailgate=math.radians(52))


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
    glass = cl.make_glass()
    rubber = cl.new_material("tire", (0.018, 0.018, 0.020), rough=0.88)
    chrome = cl.new_material("chrome", (0.78, 0.80, 0.84), metallic=1.0, rough=0.16)
    trim = cl.new_material("trim", (0.022, 0.022, 0.024), rough=0.55)
    cabin_mat = cl.new_material("interior", (0.120, 0.125, 0.140), rough=0.8)
    seat_mat = cl.new_material("seat", (0.200, 0.210, 0.230), rough=0.75)
    lamp = cl.new_material("lamp", (0.80, 0.83, 0.86), rough=0.10, emission=(0.85, 0.88, 0.95))
    tail = cl.new_material("tail", (0.55, 0.02, 0.02), rough=0.25, emission=(0.9, 0.05, 0.05))
    tail_light_mat = tail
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
    cl.smooth(body, 46)

    # ---- 座舱（玻璃）
    cabin = cl.loft("cabin", CFG["cabin"], paint, subsurf=2, r_top=0.075, r_bot=0.03, tumble_key=4)
    cl.paint_glass(cabin, glass)
    cl.apply_mods(cabin)
    cl.smooth(cabin, 44)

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

    box("floor", -1.55, 2.15, -0.86, 0.86, 0.340, 0.380, cabin_mat)
    box("cargo", 1.05, 2.24, -0.86, 0.86, 0.380, 0.760, cabin_mat)   # 后备箱平整地板
    box("dash", -1.02, -0.88, -0.82, 0.82, 0.900, 1.030, cabin_mat)
    for sy in (-0.40, 0.40):
        box("seat_base_f", -0.70, -0.26, sy - 0.26, sy + 0.26, 0.380, 0.510, seat_mat)
        box("seat_back_f", -0.86, -0.72, sy - 0.26, sy + 0.26, 0.510, 1.010, seat_mat)
    box("seat_base_r", 0.24, 0.72, -0.76, 0.76, 0.380, 0.510, seat_mat)
    box("seat_back_r", 0.10, 0.24, -0.76, 0.76, 0.510, 1.020, seat_mat)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.15, minor_radius=0.018,
                                     location=(-0.94, -0.40, 0.960),
                                     rotation=(0, math.radians(62), 0))
    wheel = bpy.context.object
    wheel.data.materials.append(trim)

    # ---- 轮子 / 灯 / 细节（沿用 v2 的做法）
    r, w = CFG["wheel_r"], CFG["wheel_w"]
    half = CFG["body"][len(CFG["body"]) // 2][1]
    for x in CFG["wheel_x"]:
        for sgn in (1, -1):
            cl.make_wheel(x, r, w, rubber, chrome, sgn * (half - w * 0.40))

    hx, hy, hz = CFG["lights"]["head"]
    for side in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0,
                                             location=(hx, side * hy, hz))
        hl = bpy.context.object
        hl.scale = (0.045, 0.155, 0.048)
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
        cl.round_box("mirror_arm", (-0.62, side * 0.885, 0.905), (0.05, 0.05, 0.018), trim, 0.008)
        cl.round_box("mirror", (-0.60, side * 0.955, 0.925), (0.055, 0.075, 0.042), trim, 0.016)

    # ---- 车顶行李架：贴着车顶弧面走，两根横杆 + 四个小支脚
    for side in (-1, 1):
        cl.round_box("roofrail", (0.62, side * 0.520, 1.742), (1.90, 0.055, 0.028), trim, 0.010)
        for fx in (-0.22, 1.44):
            cl.round_box("railfoot", (fx, side * 0.520, 1.712), (0.10, 0.050, 0.040), chrome, 0.010)

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(ground_mat)

    cl.setup_lighting()
    return parts


def set_open(parts, opened=True):
    for name, o in parts.items():
        if not opened:
            o.rotation_euler = (0, 0, 0)
            continue
        if name == "tailgate_up":
            o.rotation_euler.y = -OPEN_ANGLE["tailgate"]     # 尾门整扇上掀
        elif name.startswith("door"):
            sign = -1 if name.endswith("L") else 1
            if OPENINGS[name]["hinge"] != "front":
                sign = -sign
            o.rotation_euler.z = sign * OPEN_ANGLE["door"]
        else:
            o.rotation_euler.y = OPEN_ANGLE["hood"]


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
    scene.render.filepath = os.path.join(ROOT, "renders", f"suv_{view}{suffix}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)                       # 导出时全部闭合
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(ROOT, "assets", "models", "suv.glb"),
        export_format="GLB", export_apply=True, use_selection=False,
    )
    print("[suv] done", view, opened)


if __name__ == "__main__":
    main()