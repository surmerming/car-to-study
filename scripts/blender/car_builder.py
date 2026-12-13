"""用 Blender 程序化建模一台轿车（可复用：改 CARS 字典即可出别的车）。

用法：
  /Applications/Blender.app/Contents/MacOS/Blender --background --python scripts/blender/car_builder.py -- --car sedan
产物：
  assets/models/<car>.glb
  renders/<car>.png
"""
import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ---------------------------------------------------------------- 车型参数
CARS = {
    "sedan": dict(
        name="轿车 Sedan",
        paint=(0.05, 0.20, 0.52),
        # 侧视轮廓：(x 前后, z 高低)，车头在 -x，从车头下沿顺时针到车尾下沿
        profile=[
            (-2.28, 0.16), (-2.33, 0.42), (-2.26, 0.60), (-2.12, 0.68),
            (-1.78, 0.72), (-1.36, 0.78), (-1.22, 0.80),
            (-0.62, 1.33), (-0.46, 1.37), (0.28, 1.37),
            (0.42, 1.35), (0.96, 1.04), (1.42, 1.01),
            (1.96, 0.98), (2.20, 0.94), (2.30, 0.74),
            (2.33, 0.46), (2.26, 0.16), (2.06, 0.14), (-2.06, 0.14),
        ],
        width=1.80,
        wheel_x=[-1.40, 1.40],
        wheel_r=0.335,
        wheel_w=0.225,
        # 侧窗：四点 (x,z)，腰线 0.92
        side_windows=[
            [(-1.00, 0.92), (-0.60, 1.29), (-0.06, 1.30), (-0.06, 0.92)],
            [(0.04, 0.92), (0.04, 1.30), (0.32, 1.30), (0.64, 1.03), (0.70, 0.92)],
        ],
        windshield=[(-1.22, 0.80), (-0.60, 1.33)],
        rear_glass=[(0.42, 1.34), (0.98, 1.04)],
        lights=dict(head=(-2.24, 0.58), tail=(2.30, 0.72)),
    ),
}


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"


def new_material(name, base, metallic=0.0, rough=0.5, emission=None, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*base, alpha)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    try:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    except KeyError:
        pass
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 2.5
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        mat.blend_method = "BLEND"
    return mat


def extrude_profile(name, profile, width, mat):
    """侧视轮廓 → 沿 Y 挤出成车身。"""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    verts = [bm.verts.new((x, -width / 2, z)) for x, z in profile]
    bm.faces.new(verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    geom = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    verts_new = [e for e in geom["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, width, 0), verts=verts_new)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(mat)
    bevel = obj.modifiers.new("Bevel", "BEVEL")
    bevel.width = 0.085
    bevel.segments = 3
    bevel.limit_method = "ANGLE"
    bevel.angle_limit = math.radians(35)
    try:
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_auto_smooth(angle=math.radians(42))
    except Exception:
        pass
    obj.modifiers.new("Weighted", "WEIGHTED_NORMAL")
    return obj


def cut_arches(body, wheel_x, radius, width):
    """用圆柱在车身上挖出轮拱，轮子就不会陷进车身里。"""
    bpy.context.view_layer.objects.active = body
    for x in wheel_x:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=48, radius=radius + 0.042, depth=width + 0.5,
            location=(x, 0, radius), rotation=(math.radians(90), 0, 0))
        cutter = bpy.context.object
        mod = body.modifiers.new("arch", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = cutter
        mod.solver = "EXACT"
        bpy.context.view_layer.objects.active = body
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter, do_unlink=True)


def panel(name, pts, y, mat, flip=False):
    """贴在车身侧面的一片多边形（车窗、玻璃）。"""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm = bmesh.new()
    vs = [bm.verts.new((x, y, z)) for x, z in pts]
    f = bm.faces.new(vs)
    bmesh.ops.recalc_face_normals(bm, faces=[f])
    if (f.normal.y > 0) != flip:
        bmesh.ops.reverse_faces(bm, faces=[f])
    bm.to_mesh(mesh)
    bm.free()
    obj.data.materials.append(mat)
    return obj


def slope_panel(name, edge, width, mat, lift=0.012):
    """把两个轮廓点之间的斜面做成挡风/后窗（沿斜面法线微微外移，避免和车身打架）。"""
    (x1, z1), (x2, z2) = edge
    w = width / 2 - 0.012
    dx, dz = x2 - x1, z2 - z1
    nx, nz = dz, -dx                      # 斜面的 xz 法线
    ln = math.hypot(nx, nz) or 1.0
    nx, nz = nx / ln, nz / ln
    mx, mz = (x1 + x2) / 2, (z1 + z2) / 2
    if (mx - 0.0) * nx + (mz - 0.70) * nz < 0:   # 保证朝车外
        nx, nz = -nx, -nz
    ox, oz = nx * lift, nz * lift
    verts = [(x1 + ox, -w, z1 + oz), (x2 + ox, -w, z2 + oz),
             (x2 + ox, w, z2 + oz), (x1 + ox, w, z1 + oz)]
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.from_pydata(verts, [], [(0, 1, 2, 3)])
    obj.data.materials.append(mat)
    return obj


def make_wheel(name, x, r, w, mat_tire, mat_rim):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=r, depth=w,
                                       location=(x, 0, r), rotation=(math.radians(90), 0, 0))
    tire = bpy.context.object
    tire.name = name
    tire.data.materials.append(mat_tire)
    b = tire.modifiers.new("Bevel", "BEVEL")
    b.width = 0.045
    b.segments = 3
    tire.modifiers.new("Weighted", "WEIGHTED_NORMAL")

    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=r * 0.62, depth=w * 1.02,
                                       location=(x, 0, r), rotation=(math.radians(90), 0, 0))
    rim = bpy.context.object
    rim.name = name + "_rim"
    rim.data.materials.append(mat_rim)
    b2 = rim.modifiers.new("Bevel", "BEVEL")
    b2.width = 0.02
    b2.segments = 2
    rim.modifiers.new("Weighted", "WEIGHTED_NORMAL")
    return tire, rim


def build(car_key):
    cfg = CARS[car_key]
    clear_scene()

    paint = new_material("paint", cfg["paint"], metallic=0.38, rough=0.30)
    glass = new_material("glass", (0.020, 0.026, 0.036), metallic=0.0, rough=0.32)
    rubber = new_material("tire", (0.02, 0.02, 0.022), rough=0.85)
    chrome = new_material("rim", (0.72, 0.74, 0.78), metallic=1.0, rough=0.22)
    dark = new_material("trim", (0.03, 0.03, 0.032), rough=0.6)
    lamp = new_material("lamp", (1.0, 0.97, 0.88), rough=0.1, emission=(1.0, 0.95, 0.82))
    red = new_material("tail", (0.6, 0.02, 0.02), rough=0.2, emission=(0.85, 0.05, 0.05))
    ground_mat = new_material("ground", (0.26, 0.27, 0.29), rough=1.0)

    body = extrude_profile("body_" + car_key, cfg["profile"], cfg["width"], paint)
    cut_arches(body, cfg["wheel_x"], cfg["wheel_r"], cfg["width"])

    # 车窗 + 挡风 + 后窗
    hw = cfg["width"] / 2
    for i, poly in enumerate(cfg["side_windows"]):
        panel(f"win_L_{i}", poly, -hw - 0.012, glass, flip=True)
        panel(f"win_R_{i}", poly, hw + 0.012, glass, flip=False)
    slope_panel("windshield", cfg["windshield"], cfg["width"], glass)
    slope_panel("rear_glass", cfg["rear_glass"], cfg["width"], glass)

    # B 柱：一小块车身色，压住两片侧窗之间
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.045, 0, 1.10))
    pillar = bpy.context.object
    pillar.scale = (0.045, hw, 0.25)
    pillar.data.materials.append(dark)

    # 轮子
    for i, x in enumerate(cfg["wheel_x"]):
        for side in (-1, 1):
            tire, rim = make_wheel(f"wheel_{i}_{side}", x, cfg["wheel_r"], cfg["wheel_w"],
                                   rubber, chrome)
            tire.location.y = side * (hw - cfg["wheel_w"] * 0.42)
            rim.location.y = side * (hw - cfg["wheel_w"] * 0.42)

    # 灯
    hx, hz = cfg["lights"]["head"]
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(hx - 0.05, side * 0.56, hz))
        hl = bpy.context.object
        hl.scale = (0.06, 0.30, 0.085)
        hl.data.materials.append(lamp)
        # 中网
    bpy.ops.mesh.primitive_cube_add(size=1, location=(hx - 0.03, 0, hz - 0.10))
    grille = bpy.context.object
    grille.scale = (0.05, 0.62, 0.14)
    grille.data.materials.append(dark)
    tx, tz = cfg["lights"]["tail"]
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(tx + 0.03, side * 0.58, tz))
        tl = bpy.context.object
        tl.scale = (0.045, 0.28, 0.10)
        tl.data.materials.append(red)

    # 后视镜
    for side in (-1, 1):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.92, side * (hw + 0.055), 0.98))
        mirror = bpy.context.object
        mirror.scale = (0.075, 0.085, 0.048)
        mirror.data.materials.append(dark)

    # 门把手
    for side in (-1, 1):
        for hx0 in (-0.30, 0.42):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(hx0, side * (hw + 0.012), 0.82))
            handle = bpy.context.object
            handle.scale = (0.11, 0.014, 0.022)
            handle.data.materials.append(chrome)

    # 地面
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.data.materials.append(ground_mat)

    setup_lighting()
    return cfg


def setup_lighting():
    def area(loc, rot, energy, size):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lt = bpy.context.object
        lt.data.energy = energy
        lt.data.size = size
        lt.rotation_euler = [math.radians(a) for a in rot]
        return lt

    area((-3.8, -5.4, 5.2), (30, 4, 32), 420, 8.5)    # 主光（大面光，柔和高光条）
    area((6.0, -2.6, 3.0), (54, 0, -52), 200, 7.0)    # 侧补
    area((0.8, 6.2, 4.0), (60, 0, 184), 480, 5.0)     # 轮廓光

    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.10, 0.115, 0.135, 1)
    bg.inputs[1].default_value = 0.75
    bpy.context.scene.world = world



VIEWS = {
    "hero": (-6.6, -5.2, 2.30),
    "side": (0.0, -10.6, 1.02),
    "front": (-10.6, 0.0, 1.02),
    "rear": (8.6, 5.0, 2.10),
}


def setup_camera(view="hero"):
    bpy.ops.object.camera_add(location=VIEWS.get(view, VIEWS["hero"]))
    cam = bpy.context.object
    cam.data.lens = 60 if view in ("side", "front") else 58
    target = bpy.data.objects.new("aim", None)
    bpy.context.collection.objects.link(target)
    target.location = (0.0, 0, 0.70)
    c = cam.constraints.new("TRACK_TO")
    c.target = target
    c.track_axis = "TRACK_NEGATIVE_Z"
    c.up_axis = "UP_Y"
    bpy.context.scene.camera = cam


def render_and_export(car_key, view="hero"):
    scene = bpy.context.scene
    for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "CYCLES"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = 64
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 1000
    scene.render.film_transparent = False
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass

    os.makedirs(os.path.join(ROOT, "renders"), exist_ok=True)
    scene.render.filepath = os.path.join(ROOT, "renders", f"{car_key}_{view}.png")
    bpy.ops.render.render(write_still=True)

    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.join(ROOT, "assets", "models", f"{car_key}.glb"),
        export_format="GLB",
        export_apply=True,
        use_selection=False,
    )


def main():
    argv = sys.argv
    car_key = "sedan"
    view = "hero"
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if "--car" in rest:
            car_key = rest[rest.index("--car") + 1]
        if "--view" in rest:
            view = rest[rest.index("--view") + 1]
    build(car_key)
    setup_camera(view)
    render_and_export(car_key, view)
    print(f"[car_builder] done: {car_key}")


if __name__ == "__main__":
    main()