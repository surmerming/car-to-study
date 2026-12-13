"""F1 赛车（真建模 v1）：低窄单体壳 + 外露四轮 + 前后翼，后发动机盖可掀。

可动分件（GLB 节点名，原点都在铰链上）：
  engine  后发动机盖（后缘铰链，向上掀起）

朝向：车头在 -X，z 向上，y 左右。

用法：
  Blender --background --python scripts/blender/f1.py -- --view hero [--open]
产物：
  renders/f1_<view>[_open].png
  assets/models/f1.glb
"""

import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car_loft as cl  # noqa: E402

ROOT = cl.ROOT

WHEEL_R, WHEEL_W = 0.42, 0.36
AXLES = (-1.75, 1.75)
TRACK = 0.92

# 后发动机盖（铰链在后缘 +X）
ENGINE = dict(x=(0.40, 1.50), z=(0.66, 0.76), hinge="rear")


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
    paint = cl.new_material("paint", (0.78, 0.82, 0.88), metallic=0.45, rough=0.26, coat=0.6)
    dark = cl.new_material("trim", (0.03, 0.03, 0.034), rough=0.5)
    glass = cl.make_glass()
    rubber = cl.new_material("tire", (0.016, 0.016, 0.018), rough=0.9)
    chrome = cl.new_material("chrome", (0.70, 0.72, 0.76), metallic=1.0, rough=0.22)

    # 底盘单体壳（低窄）
    cl.round_box("chassis", (0.10, 0, 0.42), (2.20, 0.74, 0.34), paint, 0.10)
    # 鼻锥（向车头 -X 收窄）
    cl.round_box("nose", (-1.20, 0, 0.46), (1.30, 0.40, 0.24), paint, 0.08)
    # 座舱隆起 + 开口
    cl.round_box("cockpit_hump", (0.10, 0, 0.66), (0.80, 0.50, 0.20), paint, 0.07)
    cl.round_box("cockpit", (0.10, 0, 0.77), (0.46, 0.30, 0.08), glass, 0.03)
    # 头盔位（深色圆包）
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0,
                                         location=(0.18, 0, 0.82))
    helm = bpy.context.object
    helm.scale = (0.16, 0.15, 0.16)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cl.smooth(helm)
    helm.data.materials.append(dark)

    # 前翼（车头 -X，宽翼片 + 端板）
    cl.round_box("front_wing", (-2.45, 0, 0.30), (0.50, 1.90, 0.06), paint, 0.02)
    cl.round_box("front_wing_mid", (-2.40, 0, 0.36), (0.40, 1.10, 0.05), dark, 0.02)
    for s in (-1, 1):
        cl.round_box("front_endplate", (-2.45, s * 0.95, 0.36), (0.50, 0.05, 0.22), dark, 0.02)

    # 尾翼（车尾 +X，高翼片 + 端板）
    cl.round_box("rear_wing", (2.30, 0, 0.86), (0.40, 1.15, 0.06), paint, 0.02)
    cl.round_box("rear_wing_low", (2.26, 0, 0.72), (0.30, 0.95, 0.05), dark, 0.02)
    for s in (-1, 1):
        cl.round_box("rear_endplate", (2.30, s * 0.57, 0.78), (0.40, 0.05, 0.36), dark, 0.02)
        cl.round_box("rear_support", (1.90, s * 0.30, 0.62), (0.10, 0.08, 0.34), dark, 0.02)

    # 侧箱
    for s in (-1, 1):
        cl.round_box("sidepod", (0.55, s * 0.52, 0.46), (1.10, 0.30, 0.26), paint, 0.06)

    parts = {}

    # ---- 后发动机盖（可掀）
    ex0, ex1 = ENGINE["x"]
    ez0, ez1 = ENGINE["z"]
    ehinge = ex1 if ENGINE["hinge"] == "rear" else ex0
    parts["engine"] = panel(
        "engine", (ehinge, 0, ez1), ((ex0 + ex1) / 2, 0, (ez0 + ez1) / 2),
        (ex1 - ex0, 0.70, 0.06), paint, 0.015)

    # ---- 外露四轮
    for x in AXLES:
        for s in (-1, 1):
            cl.make_wheel(x, WHEEL_R, WHEEL_W, rubber, chrome, s * TRACK)

    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "ground"
    ground.data.materials.append(cl.new_material("ground", (0.255, 0.265, 0.285), rough=1.0))

    cl.setup_lighting()
    return parts


def set_open(parts, opened=True):
    for name, o in parts.items():
        if not opened:
            o.rotation_euler = (0, 0, 0)
            continue
        if name == "engine":
            o.rotation_euler.y = 0.56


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
    aim.location = (0.0, 0, 0.55)
    cam.location = tuple(v * 1.90 for v in cam.location)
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
    scene.render.filepath = os.path.join(ROOT, "renders", f"f1_{view}{'_open' if opened else ''}.png")
    bpy.ops.render.render(write_still=True)

    set_open(parts, False)
    g = bpy.data.objects.get("ground")
    if g:
        bpy.data.objects.remove(g, do_unlink=True)
    os.makedirs(os.path.join(ROOT, "assets", "models"), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "assets", "models", "f1.glb"),
                              export_format="GLB", export_apply=True, use_selection=False)
    print("[f1] done", view, opened)


if __name__ == "__main__":
    main()
