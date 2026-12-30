"""Procedural, art-directed Aelyra map for the first Unreal vertical slice."""
import math
import os
import random

import bpy
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SOURCE = os.path.join(ROOT, "assets", "blender", "source")
RENDERS = os.path.join(ROOT, "assets", "blender", "renders")
EXPORTS = os.path.join(ROOT, "assets", "blender", "exports")
BLEND_PATH = os.path.join(SOURCE, "AELYRA_Map_01.blend")
RENDER_PATH = os.path.join(RENDERS, "AELYRA_Map_01.png")
GLB_PATH = os.path.join(EXPORTS, "AELYRA_Map_01.glb")
for folder in (SOURCE, RENDERS, EXPORTS):
    os.makedirs(folder, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color, roughness=0.8, metallic=0.0, emission=None, strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1.0)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        socket = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if socket:
            socket.default_value = (*emission, 1.0)
        if bsdf.inputs.get("Emission Strength"):
            bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def relocate(obj, col):
    for old_col in list(obj.users_collection):
        old_col.objects.unlink(obj)
    col.objects.link(obj)
    return obj


def box(name, loc, dims, mat, col, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("soft_edges", "BEVEL")
        mod.width = bevel
        mod.segments = 2
    return relocate(obj, col)


def cylinder(name, loc, radius, depth, mat, col, vertices=24, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return relocate(obj, col)


def sphere(name, loc, scale, mat, col, subdivisions=1):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdivisions, radius=1.0, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    return relocate(obj, col)


def cone(name, loc, r1, r2, depth, mat, col, vertices=16):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=depth, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return relocate(obj, col)


def torus(name, loc, major, minor, mat, col, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=48, minor_segments=12, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    return relocate(obj, col)


def height(x, y):
    raw = 0.65 * math.sin(x * 0.085) + 0.45 * math.cos(y * 0.072) + 0.24 * math.sin((x + y) * 0.16)
    d = math.sqrt((x * 0.65) ** 2 + (y * 0.75) ** 2)
    flatten = min(1.0, max(0.0, (d - 10.0) / 18.0))
    return 0.35 + raw * flatten * 1.65


def local_point(origin, lx, ly, lz, angle):
    c, s = math.cos(angle), math.sin(angle)
    return (origin[0] + lx * c - ly * s, origin[1] + lx * s + ly * c, origin[2] + lz)


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def ribbon(name, points, widths, mat, col, z_offset):
    verts, faces = [], []
    for i, (x, y) in enumerate(points):
        before = Vector(points[max(0, i - 1)])
        after = Vector(points[min(len(points) - 1, i + 1)])
        tangent = (after - before).normalized()
        normal = Vector((-tangent.y, tangent.x))
        left = Vector((x, y)) + normal * widths[i] * 0.5
        right = Vector((x, y)) - normal * widths[i] * 0.5
        z = height(x, y) + z_offset
        verts.extend([(left.x, left.y, z), (right.x, right.y, z + 0.015)])
    for i in range(len(points) - 1):
        p = i * 2
        faces.append((p, p + 1, p + 3, p + 2))
    mesh = bpy.data.meshes.new(name + "_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def marker(name, loc, marker_type, col, beat, route):
    obj = bpy.data.objects.new(name, None)
    obj.empty_display_type = "ARROWS"
    obj.empty_display_size = 1.5
    obj.location = loc
    obj["aelyra_marker_type"] = marker_type
    obj["gameplay_beat"] = beat
    obj["critical_route"] = route
    col.objects.link(obj)
    return obj


def add_surface_variation(mat, dark_color, light_color, scale, detail=3.0):
    """Give proxy materials readable macro variation without external textures."""
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes.get("Principled BSDF")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = detail
    noise.inputs["Roughness"].default_value = 0.72
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.24
    ramp.color_ramp.elements[0].color = (*dark_color, 1.0)
    ramp.color_ramp.elements[1].position = 0.76
    ramp.color_ramp.elements[1].color = (*light_color, 1.0)
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])


# Palette is intentionally readable at overview distance; final scanned materials come later.
terrain_mat = material("M_Aelyra_Terrain", (0.15, 0.25, 0.15), 0.97)
path_mat = material("M_Aelyra_Path", (0.36, 0.29, 0.19), 0.95)
stone_mat = material("M_Aelyra_Stone", (0.30, 0.33, 0.35), 0.90)
dark_stone_mat = material("M_Aelyra_DarkStone", (0.10, 0.12, 0.14), 0.96)
wood_mat = material("M_Aelyra_Wood", (0.25, 0.10, 0.04), 0.86)
wood_light_mat = material("M_Aelyra_WoodLight", (0.45, 0.22, 0.08), 0.82)
roof_mat = material("M_Aelyra_Roof", (0.26, 0.055, 0.045), 0.86)
roof_light_mat = material("M_Aelyra_RoofLight", (0.42, 0.11, 0.06), 0.84)
leaf_mat = material("M_Aelyra_Leaves", (0.045, 0.22, 0.075), 0.94)
leaf_light_mat = material("M_Aelyra_LeavesLight", (0.12, 0.38, 0.13), 0.92)
water_mat = material("M_Aelyra_Water", (0.02, 0.18, 0.28), 0.14, 0.18)
glint_mat = material("M_Aelyra_WaterGlint", (0.04, 0.42, 0.50), 0.10, 0.15, (0.01, 0.12, 0.16), 0.35)
lantern_mat = material("M_Aelyra_Lantern", (0.90, 0.24, 0.025), 0.25, 0.05, (1.0, 0.12, 0.01), 8.0)
rune_mat = material("M_Aelyra_Runes", (0.08, 0.38, 0.95), 0.22, 0.10, (0.02, 0.20, 1.0), 9.0)
gold_mat = material("M_Aelyra_TitanMetal", (0.50, 0.24, 0.05), 0.38, 0.55)

add_surface_variation(terrain_mat, (0.08, 0.14, 0.08), (0.26, 0.40, 0.18), 0.065, 4.0)
add_surface_variation(path_mat, (0.20, 0.15, 0.095), (0.46, 0.38, 0.25), 0.18, 3.0)
add_surface_variation(stone_mat, (0.16, 0.18, 0.20), (0.42, 0.45, 0.46), 0.35, 2.5)

terrain_col = collection("AELYRA_MAP_Terrain")
village_col = collection("AELYRA_MAP_Village")
nature_col = collection("AELYRA_MAP_Nature")
landmark_col = collection("AELYRA_MAP_Landmarks")
gameplay_col = collection("AELYRA_MAP_GameplayMarkers")
lighting_col = collection("AELYRA_MAP_Lighting")


# Terrain: a calm playable bowl with enough relief to read as a real valley.
size_x, size_y = 140.0, 108.0
res_x, res_y = 49, 41
verts, faces = [], []
for iy in range(res_y):
    y = -size_y / 2 + size_y * iy / (res_y - 1)
    for ix in range(res_x):
        x = -size_x / 2 + size_x * ix / (res_x - 1)
        verts.append((x, y, height(x, y) - 0.12))
for iy in range(res_y - 1):
    for ix in range(res_x - 1):
        p = iy * res_x + ix
        faces.append((p, p + 1, p + res_x + 1, p + res_x))
mesh = bpy.data.meshes.new("AELYRA_Map_Terrain_Mesh")
mesh.from_pydata(verts, [], faces)
mesh.update()
terrain = bpy.data.objects.new("SM_AELYRA_Map_Terrain", mesh)
terrain_col.objects.link(terrain)
terrain.data.materials.append(terrain_mat)
terrain["aelyra_asset_role"] = "playable terrain proxy"
terrain["aelyra_scale_m"] = 140

river = [(-68, -49), (-53, -39), (-38, -28), (-22, -15), (-6, -4), (10, 8), (25, 20), (43, 34), (65, 50)]
ribbon("SM_AELYRA_River", river, [5.0, 5.4, 5.6, 5.0, 4.7, 5.0, 5.6, 5.0, 4.3], water_mat, terrain_col, 0.18)
for i, (x, y) in enumerate(river[1:-1]):
    box(f"River_Glint_{i:02d}", (x, y, height(x, y) + 0.21), (2.8, 0.16, 0.025), glint_mat, terrain_col, rot=(0, 0, math.radians(35 + i * 12)), bevel=0.05)
ribbon("SM_AELYRA_Path_VillageToDungeon", [(0, -46), (0, -26), (0, -10), (0, 0), (13, 11), (30, 24), (45, 33)], [4.6, 4.4, 4.1, 4.2, 3.8, 3.5, 3.0], path_mat, terrain_col, 0.22)
ribbon("SM_AELYRA_Path_VillageToRuins", [(0, 0), (-13, 12), (-30, 23), (-46, 31)], [4.2, 3.6, 3.1, 2.8], path_mat, terrain_col, 0.23)
ribbon("SM_AELYRA_Path_VillageToTitan", [(0, 0), (-11, -12), (-26, -23), (-42, -33)], [4.2, 3.7, 3.2, 2.6], path_mat, terrain_col, 0.23)

# Bridge readable from the camera and placed on the first route decision.
bridge_center = (2.0, 1.0, height(2.0, 1.0) + 1.0)
bridge_angle = math.radians(-43)
bridge_axis = Vector((math.cos(math.radians(47)), math.sin(math.radians(47))))
for i in range(-4, 5):
    offset = bridge_axis * (i * 0.90)
    box(f"SM_AELYRA_Bridge_Plank_{i + 5:02d}", (bridge_center[0] + offset.x, bridge_center[1] + offset.y, bridge_center[2]), (4.8, 0.72, 0.24), wood_light_mat, village_col, rot=(0, 0, bridge_angle), bevel=0.07)
for side in (-1, 1):
    offset = bridge_axis * (side * 2.0)
    box(f"SM_AELYRA_Bridge_Railing_{side}", (bridge_center[0] + offset.x, bridge_center[1] + offset.y, bridge_center[2] + 1.0), (4.8, 0.18, 1.4), wood_mat, village_col, rot=(0, 0, bridge_angle), bevel=0.06)


def house(index, x, y, angle, scale=1.0, warm=False):
    base_z = height(x, y)
    width, depth, wall_h = 8.0 * scale, 6.4 * scale, 3.9 * scale
    roof_z = base_z + wall_h + 0.9 * scale
    box(f"SM_AELYRA_House_{index:02d}_Walls", (x, y, base_z + wall_h * 0.5), (width, depth, wall_h), stone_mat, village_col, rot=(0, 0, angle), bevel=0.22 * scale)
    for side in (-1, 1):
        box(f"SM_AELYRA_House_{index:02d}_Roof_{side}", local_point((x, y, roof_z), 0, side * depth * 0.31, 0, angle), (width + 0.8 * scale, depth * 0.60, 0.34 * scale), roof_light_mat if warm else roof_mat, village_col, rot=(math.radians(30) * side, 0, angle), bevel=0.12 * scale)
    box(f"SM_AELYRA_House_{index:02d}_Chimney", local_point((x, y, roof_z), width * 0.24, 0, 0.7 * scale, angle), (0.7 * scale, 0.7 * scale, 1.6 * scale), dark_stone_mat, village_col, rot=(0, 0, angle), bevel=0.08 * scale)
    door = local_point((x, y, base_z), 0, -depth * 0.51, 1.1 * scale, angle)
    box(f"SM_AELYRA_House_{index:02d}_Door", door, (1.35 * scale, 0.15, 2.2 * scale), wood_mat, village_col, rot=(0, 0, angle), bevel=0.08 * scale)
    for side in (-1, 1):
        window = local_point((x, y, base_z), side * width * 0.26, -depth * 0.515, 1.65 * scale, angle)
        box(f"SM_AELYRA_House_{index:02d}_Window_{side}", window, (0.95 * scale, 0.10, 0.80 * scale), lantern_mat if warm else rune_mat, village_col, rot=(0, 0, angle), bevel=0.05 * scale)
        for dx, dz in ((-0.58, 0), (0.58, 0), (0, -0.5), (0, 0.5)):
            frame = local_point((x, y, base_z), side * width * 0.26 + dx * scale, -depth * 0.53, 1.65 * scale + dz * scale, angle)
            dims = (0.10, 0.13, 0.90) if dx else (1.15, 0.13, 0.10)
            box(f"SM_AELYRA_House_{index:02d}_WindowFrame_{side}_{dx}_{dz}", frame, tuple(v * scale for v in dims), wood_light_mat, village_col, rot=(0, 0, angle), bevel=0.025)
    return None


specs = [
    (-10, 8, math.radians(18), 1.05, False),
    (9.5, 9, math.radians(-22), 1.0, True),
    (-10, -9, math.radians(-10), 0.92, True),
    (10, -10.5, math.radians(28), 1.08, False),
    (20, 4, math.radians(-3), 0.82, False),
    (-21, 2, math.radians(15), 0.78, True),
]
for index, spec in enumerate(specs, 1):
    house(index, *spec)

cylinder("SM_AELYRA_Village_Plaza", (0, 0, height(0, 0) + 0.28), 10.0, 0.34, path_mat, village_col, vertices=64)
cylinder("SM_AELYRA_Well_Base", (-1.6, -0.8, 0.8), 1.55, 1.25, stone_mat, village_col, vertices=32)
cylinder("SM_AELYRA_Well_Water", (-1.6, -0.8, 1.46), 1.0, 0.10, water_mat, village_col, vertices=32)
for side in (-1, 1):
    box("SM_AELYRA_Well_Post", (-1.6 + side * 1.2, -0.8, 2.7), (0.22, 0.22, 3.0), wood_mat, village_col, bevel=0.04)
box("SM_AELYRA_Well_Roof", (-1.6, -0.8, 4.2), (3.2, 2.2, 0.22), roof_mat, village_col, rot=(0, 0, math.radians(45)), bevel=0.08)
box("SM_AELYRA_Market_Counter", (3.4, -2.7, 1.4), (4.5, 1.3, 0.25), wood_light_mat, village_col, bevel=0.08)
for side in (-1, 1):
    box("SM_AELYRA_Market_Post", (3.4 + side * 1.9, -2.7, 2.8), (0.18, 0.18, 3.0), wood_mat, village_col, bevel=0.04)
box("SM_AELYRA_Market_Canopy", (3.4, -2.7, 4.1), (5.0, 1.9, 0.16), roof_light_mat, village_col, rot=(0.05, 0, 0), bevel=0.06)
for x in (2.2, 3.2, 4.4):
    cylinder("SM_AELYRA_Market_Barrel", (x, -3.2, 0.8), 0.42, 0.9, wood_mat, village_col, vertices=16)
    box("SM_AELYRA_Market_Crate", (x, -2.15, 0.65), (0.7, 0.7, 0.7), wood_light_mat, village_col, bevel=0.05)

for i, (x, y) in enumerate([(-4.2, -1), (4.9, 0.5), (0, 6.2), (-0.5, -6.5), (14.2, 8.5), (28.8, 22)]):
    z = height(x, y) + 3.4
    cylinder(f"SM_AELYRA_Lantern_Post_{i:02d}", (x, y, z * 0.5), 0.10, z, wood_mat, village_col, vertices=12)
    cylinder(f"SM_AELYRA_Lantern_{i:02d}", (x, y, z + 0.12), 0.28, 0.46, lantern_mat, village_col, vertices=16)
    bpy.ops.object.light_add(type="POINT", location=(x, y, z + 0.15))
    light = bpy.context.object
    light.name = f"L_AELYRA_Lantern_{i:02d}"
    light.data.energy = 85
    light.data.color = (1.0, 0.20, 0.04)
    light.data.shadow_soft_size = 1.2
    relocate(light, lighting_col)


def tree(index, x, y, scale=1.0, bright=False):
    z = height(x, y)
    trunk = 4.8 * scale
    cylinder(f"SM_AELYRA_Tree_{index:02d}_Trunk", (x, y, z + trunk * 0.5), 0.42 * scale, trunk, wood_mat, nature_col, vertices=12)
    foliage = leaf_light_mat if bright else leaf_mat
    for j, (dx, dy, dz, sx, sy, sz) in enumerate(((0, 0, 5.4, 2.7, 2.4, 2.4), (-1.6, 0.2, 4.9, 1.7, 1.6, 1.8), (1.5, 0, 5.0, 1.8, 1.6, 1.7), (0, -1.1, 6.1, 1.7, 1.8, 1.7))):
        sphere(f"SM_AELYRA_Tree_{index:02d}_Canopy_{j}", (x + dx * scale, y + dy * scale, z + dz * scale), (sx * scale, sy * scale, sz * scale), foliage, nature_col)
    cone(f"SM_AELYRA_Tree_{index:02d}_RootFlare", (x, y, z + 0.35 * scale), 0.9 * scale, 0.36 * scale, 0.7 * scale, wood_mat, nature_col, vertices=10)


tree_positions = [
    (-61, 43, 1.25, False), (-50, 43, 0.95, True), (-39, 45, 1.20, False), (-25, 42, 0.90, False),
    (36, 45, 1.20, False), (50, 43, 0.95, True), (62, 31, 1.35, False), (59, 12, 1.05, False),
    (59, -14, 1.10, True), (52, -38, 1.35, False), (35, -45, 0.95, False), (18, -42, 1.25, False),
    (-20, -43, 1.30, True), (-39, -45, 1.00, False), (-56, -30, 1.20, False), (-58, -10, 0.90, False),
    (-46, 15, 1.05, True), (36, 14, 0.82, False), (-28, 18, 0.80, False), (27, -25, 0.78, True),
]
for i, (x, y, scale, bright) in enumerate(tree_positions, 1):
    tree(i, x, y, scale, bright)

rng = random.Random(7)
for i in range(42):
    x, y = rng.uniform(-63, 63), rng.uniform(-46, 46)
    if math.hypot(x, y) < 14 or abs(x - y) < 6:
        continue
    sphere(f"SM_AELYRA_Rock_{i:02d}", (x, y, height(x, y) + rng.uniform(0.2, 0.7)), (rng.uniform(0.35, 1.2), rng.uniform(0.35, 1.0), rng.uniform(0.25, 0.85)), stone_mat, nature_col)


# Optional ruin vista and the dungeon climax landmark.
ruins_x, ruins_y = -46.0, 31.0
for i, (dx, dy, h) in enumerate(((-4.2, 0, 4.5), (4, 0.5, 6.7), (-0.8, 3.5, 3.8), (5.5, -3.2, 3.0))):
    x, y = ruins_x + dx, ruins_y + dy
    box(f"SM_AELYRA_Ruin_Pillar_{i:02d}", (x, y, height(x, y) + h * 0.5), (1.35, 1.35, h), stone_mat, landmark_col, rot=(0, 0, math.radians(i * 9)), bevel=0.10)
box("SM_AELYRA_Ruin_Wall", (ruins_x, ruins_y - 4.5, height(ruins_x, ruins_y) + 2), (13, 1.1, 4), stone_mat, landmark_col, rot=(0, 0, math.radians(-6)), bevel=0.12)
for x, y in [(-49, 29), (-43, 33), (-47, 35)]:
    sphere("SM_AELYRA_Ruin_Stone", (x, y, height(x, y) + 0.7), (1.1, 0.85, 0.7), stone_mat, landmark_col)

dungeon_x, dungeon_y = 45.0, 33.0
dungeon_z = height(dungeon_x, dungeon_y)
box("SM_AELYRA_Dungeon_DarkOpening", (dungeon_x, dungeon_y, dungeon_z + 4.5), (7.4, 1.0, 8.0), dark_stone_mat, landmark_col, bevel=0.30)
box("SM_AELYRA_Dungeon_LeftPillar", (dungeon_x - 4.6, dungeon_y, dungeon_z + 3.8), (1.8, 2.4, 7.6), stone_mat, landmark_col, bevel=0.15)
box("SM_AELYRA_Dungeon_RightPillar", (dungeon_x + 4.6, dungeon_y, dungeon_z + 3.8), (1.8, 2.4, 7.6), stone_mat, landmark_col, bevel=0.15)
torus("SM_AELYRA_Dungeon_Arch", (dungeon_x, dungeon_y - 0.25, dungeon_z + 5.4), 5.0, 0.45, stone_mat, landmark_col, rot=(math.radians(90), 0, 0))
torus("SM_AELYRA_Dungeon_RuneRing", (dungeon_x, dungeon_y - 0.40, dungeon_z + 5.4), 4.25, 0.13, rune_mat, landmark_col, rot=(math.radians(90), 0, 0))
for i in range(3):
    box("SM_AELYRA_Dungeon_Step", (dungeon_x, dungeon_y - 1.7 - i * 0.85, dungeon_z + 0.25 + i * 0.18), (11 - i * 1.2, 2.4, 0.35), stone_mat, landmark_col, bevel=0.10)
for angle in range(0, 360, 45):
    x = dungeon_x + math.cos(math.radians(angle)) * 6.5
    y = dungeon_y + math.sin(math.radians(angle)) * 2.5
    cylinder("SM_AELYRA_Dungeon_RuneStone", (x, y, dungeon_z + 0.6), 0.35, 1.0, rune_mat, landmark_col, vertices=12)

titan_x, titan_y = -42.0, -32.0
titan_z = height(titan_x, titan_y)
cylinder("SM_AELYRA_Titan_LeftLeg", (titan_x - 2.5, titan_y, titan_z + 5), 1.5, 10, stone_mat, landmark_col, vertices=20)
cylinder("SM_AELYRA_Titan_RightLeg", (titan_x + 2.5, titan_y, titan_z + 5), 1.5, 10, stone_mat, landmark_col, vertices=20)
box("SM_AELYRA_Titan_Torso", (titan_x, titan_y, titan_z + 13), (10, 5.5, 7), stone_mat, landmark_col, bevel=0.45)
box("SM_AELYRA_Titan_Shoulder", (titan_x, titan_y, titan_z + 16.8), (14, 4.4, 2), stone_mat, landmark_col, bevel=0.35)
box("SM_AELYRA_Titan_LeftArm", (titan_x - 7, titan_y, titan_z + 12.5), (3, 3, 9), stone_mat, landmark_col, rot=(0, math.radians(-8), 0), bevel=0.3)
box("SM_AELYRA_Titan_RightArm", (titan_x + 7, titan_y, titan_z + 12.5), (3, 3, 9), stone_mat, landmark_col, rot=(0, math.radians(8), 0), bevel=0.3)
sphere("SM_AELYRA_Titan_Head", (titan_x, titan_y, titan_z + 21.3), (3.7, 3, 3.9), stone_mat, landmark_col, subdivisions=2)
box("SM_AELYRA_Titan_Crown", (titan_x, titan_y, titan_z + 24.4), (5.5, 3.1, 1), gold_mat, landmark_col, bevel=0.2)
for eye_x in (titan_x - 1.15, titan_x + 1.15):
    sphere("SM_AELYRA_Titan_Eye", (eye_x, titan_y - 2.7, titan_z + 21.8), (0.42, 0.16, 0.28), rune_mat, landmark_col)


# Gameplay handoff markers carry the authored route into Unreal.
marker("PlayerStart_Village", (0, -14, height(0, -14) + 0.2), "player_start", gameplay_col, "teach", "critical")
marker("SafeRest_Village", (0, 0, height(0, 0) + 0.2), "safe_zone", gameplay_col, "rest", "critical")
marker("Chest_RiverBank", (17, 7, height(17, 7) + 0.2), "reward_chest", gameplay_col, "optional_reward", "optional")
marker("EnemyTeach_Ruins", (-37, 27, height(-37, 27) + 0.2), "first_enemy", gameplay_col, "teach_combat", "critical")
marker("DungeonEntrance", (dungeon_x, dungeon_y - 4, dungeon_z + 0.2), "dungeon_gate", gameplay_col, "climax_gate", "critical")
marker("TitanVista", (titan_x, titan_y - 4, titan_z + 0.2), "world_landmark", gameplay_col, "rest_vista", "optional")
marker("RiskBoundary_Dungeon", (dungeon_x, dungeon_y + 7, dungeon_z + 0.2), "risk_boundary", gameplay_col, "risk_death", "critical")


# Dawn presentation: readable village, cool dungeon, warm practical lights.
bpy.ops.object.light_add(type="SUN", location=(0, -20, 80))
sun = bpy.context.object
sun.name = "L_AELYRA_Sun_Dawn"
sun.data.energy = 2.2
sun.data.angle = math.radians(12)
look_at(sun, (0, 5, 0))
relocate(sun, lighting_col)

bpy.ops.object.light_add(type="AREA", location=(54, -48, 66))
key = bpy.context.object
key.name = "L_AELYRA_Key_Softbox"
key.data.energy = 4200
key.data.shape = "DISK"
key.data.size = 38
look_at(key, (0, 2, 2))
relocate(key, lighting_col)

bpy.ops.object.light_add(type="AREA", location=(-58, 34, 44))
fill = bpy.context.object
fill.name = "L_AELYRA_Fill_Sky"
fill.data.energy = 2600
fill.data.shape = "DISK"
fill.data.size = 48
look_at(fill, (0, 12, 2))
relocate(fill, lighting_col)

bpy.ops.object.camera_add(location=(126, -151, 112))
camera = bpy.context.object
camera.name = "Camera_AELYRA_Map_Overview"
camera.data.lens = 52
camera.data.sensor_width = 36
look_at(camera, (0, 2, 2))
bpy.context.scene.camera = camera
relocate(camera, lighting_col)

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.filepath = RENDER_PATH
scene.render.film_transparent = False
if scene.world is None:
    scene.world = bpy.data.worlds.new("AELYRA_World")
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.015, 0.035, 0.075, 1.0)
background.inputs["Strength"].default_value = 0.38
scene.view_settings.look = "AgX - Medium High Contrast"
scene["aelyra_scene_id"] = "AELYRA_MAP_01"
scene["aelyra_status"] = "art_directed_vertical_slice_map"
scene["aelyra_target_engine"] = "unreal5"
scene["aelyra_scale_note"] = "1 Blender unit = 1 metre"
scene["aelyra_level_design_note"] = "Village teach/rest -> river route -> ruins combat teach -> optional titan vista -> dungeon climax"
scene["aelyra_art_note"] = "Realism AAA presentation proxy; final scanned materials, Nanite meshes and foliage arrive in production pass"

bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
bpy.ops.render.render(write_still=True)
try:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=GLB_PATH, export_format="GLB", use_selection=False)
    print(f"AELYRA GLB exported: {GLB_PATH}")
except Exception as error:
    print(f"AELYRA GLB export skipped: {error}")
print(f"AELYRA map saved: {BLEND_PATH}")
print(f"AELYRA overview rendered: {RENDER_PATH}")

