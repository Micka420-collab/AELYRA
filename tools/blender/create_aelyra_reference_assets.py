"""Create the first Aelyra hero and bestiary reference sheet.

The meshes are controlled procedural references, not final production characters.
The file intentionally contains named armatures/actions so the final sculpt,
skin and retarget pass has a stable animation contract.
"""
import math
import os

import bpy
from mathutils import Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SOURCE = os.path.join(ROOT, "assets", "blender", "source")
RENDERS = os.path.join(ROOT, "assets", "blender", "renders")
EXPORTS = os.path.join(ROOT, "assets", "blender", "exports")
BLEND_PATH = os.path.join(SOURCE, "AELYRA_Creature_Reference_01.blend")
RENDER_PATH = os.path.join(RENDERS, "AELYRA_Creature_Reference_01.png")
GLB_PATH = os.path.join(EXPORTS, "AELYRA_Creature_Reference_01.glb")
for folder in (SOURCE, RENDERS, EXPORTS):
    os.makedirs(folder, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name, color, roughness=0.8, metallic=0.0, emission=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*color, 1)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        socket = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if socket:
            socket.default_value = (*emission, 1)
        if bsdf.inputs.get("Emission Strength"):
            bsdf.inputs["Emission Strength"].default_value = strength
    return m


def col(name):
    result = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(result)
    return result


def move(obj, target):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    target.objects.link(obj)
    return obj


def box(name, loc, dims, material, target, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    if bevel:
        modifier = obj.modifiers.new("edge_softening", "BEVEL")
        modifier.width = bevel
        modifier.segments = 2
    return move(obj, target)


def cyl(name, loc, radius, depth, material, target, rot=(0, 0, 0), vertices=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material)
    return move(obj, target)


def ico(name, loc, scale, material, target, subdivisions=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdivisions, radius=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    return move(obj, target)


def cone(name, loc, r1, r2, depth, material, target, vertices=24, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=r1, radius2=r2, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material)
    return move(obj, target)


def torus(name, loc, major, minor, material, target, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=48, minor_segments=12, location=loc, rotation=rot)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material)
    return move(obj, target)


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def build_rig(name, origin, bone_names, target):
    bpy.ops.object.armature_add(enter_editmode=True, location=origin)
    armature = bpy.context.object
    armature.name = f"RIG_{name}"
    armature.data.name = f"SKEL_{name}"
    edit_bones = armature.data.edit_bones
    for bone_name, head, tail, parent_name in bone_names:
        bone = edit_bones.new(bone_name)
        bone.head = head
        bone.tail = tail
        if parent_name:
            bone.parent = edit_bones.get(parent_name)
    bpy.ops.object.mode_set(mode="POSE")
    move(armature, target)
    armature["aelyra_asset_role"] = "reference game rig"
    armature["aelyra_export_contract"] = "root motion on root; locomotion in place; explicit named clips"
    return armature


def add_clip(armature, clip_name, frames, pose_map):
    action = bpy.data.actions.new(f"{armature.name}|{clip_name}")
    action.use_fake_user = True
    armature.animation_data_create()
    armature.animation_data.action = action
    for frame, pose in frames:
        bpy.context.scene.frame_set(frame)
        for bone_name, rotation in pose.items():
            bone = armature.pose.bones.get(bone_name)
            if bone:
                bone.rotation_mode = "XYZ"
                bone.rotation_euler = rotation
                bone.keyframe_insert(data_path="rotation_euler", frame=frame)
    armature.animation_data.action = None
    # glTF/Unreal delivery sees explicit NLA clips reliably across Blender versions.
    track = armature.animation_data.nla_tracks.new()
    track.name = action.name
    strip = track.strips.new(action.name, 1, action)
    strip.frame_start = 1
    strip.frame_end = max(frame for frame, _ in frames)
    strip.action_frame_start = 1
    strip.action_frame_end = max(frame for frame, _ in frames)
    strip.extrapolation = "NOTHING"


def add_reference_clips(armature, prefix, bones):
    idle = [(1, {bones[0]: (0.0, 0.0, 0.0)}), (13, {bones[0]: (0.0, 0.04, 0.0)}), (25, {bones[0]: (0.0, 0.0, 0.0)})]
    walk = [
        (1, {bones[1]: (0.12, 0.0, 0.0), bones[2]: (-0.12, 0.0, 0.0)}),
        (7, {bones[1]: (-0.12, 0.0, 0.0), bones[2]: (0.12, 0.0, 0.0)}),
        (13, {bones[1]: (0.12, 0.0, 0.0), bones[2]: (-0.12, 0.0, 0.0)}),
        (19, {bones[1]: (-0.12, 0.0, 0.0), bones[2]: (0.12, 0.0, 0.0)}),
        (25, {bones[1]: (0.12, 0.0, 0.0), bones[2]: (-0.12, 0.0, 0.0)}),
    ]
    attack = [
        (1, {bones[0]: (0.0, 0.0, -0.30)}),
        (6, {bones[0]: (0.0, 0.0, 0.40)}),
        (12, {bones[0]: (0.0, 0.0, -0.55)}),
        (20, {bones[0]: (0.0, 0.0, 0.0)}),
    ]
    hit = [(1, {bones[0]: (0.0, 0.0, 0.20)}), (8, {bones[0]: (0.0, 0.0, -0.18)}), (16, {})]
    for clip, frames in (("Idle", idle), ("Walk", walk), ("Attack", attack), ("Hit", hit)):
        add_clip(armature, clip, frames, {})


world_col = col("AELYRA_REFERENCE_World")
hero_col = col("AELYRA_REFERENCE_Hero")
creature_col = col("AELYRA_REFERENCE_Creatures")
rig_col = col("AELYRA_REFERENCE_Rigs")
lighting_col = col("AELYRA_REFERENCE_Lighting")

skin = mat("M_Aelyra_Skin", (0.44, 0.20, 0.12), 0.62)
cloth = mat("M_Aelyra_Cloth", (0.055, 0.09, 0.16), 0.80)
leather = mat("M_Aelyra_Leather", (0.17, 0.055, 0.025), 0.78)
metal = mat("M_Aelyra_Metal", (0.22, 0.26, 0.30), 0.34, 0.80)
gold = mat("M_Aelyra_Gold", (0.55, 0.25, 0.055), 0.32, 0.70)
bark = mat("M_Aelyra_Bark", (0.16, 0.075, 0.025), 0.90)
moss = mat("M_Aelyra_Moss", (0.08, 0.25, 0.08), 0.94)
ash = mat("M_Aelyra_Ash", (0.10, 0.11, 0.12), 0.92)
lava = mat("M_Aelyra_HeatCore", (0.85, 0.17, 0.025), 0.22, 0.10, (1.0, 0.06, 0.005), 10.0)
spectral = mat("M_Aelyra_Spectral", (0.08, 0.18, 0.30), 0.30, 0.15, (0.02, 0.16, 0.70), 4.0)
rune = mat("M_Aelyra_Rune", (0.08, 0.35, 1.0), 0.24, 0.20, (0.02, 0.25, 1.0), 12.0)
eye_mat = mat("M_Aelyra_Eyes", (0.012, 0.018, 0.022), 0.22, 0.05)
ground = mat("M_Aelyra_ReferenceGround", (0.08, 0.12, 0.10), 0.96)

box("Reference_Ground", (0, 0, -0.2), (25, 12, 0.4), ground, world_col, bevel=0.18)


# Hero: a readable traveler silhouette with equipment and a game skeleton contract.
hx = -8.0
ico("SK_AELYRA_Hero_Torso", (hx, 0, 3.8), (1.15, 0.62, 1.65), cloth, hero_col)
ico("SK_AELYRA_Hero_Head", (hx, 0, 6.25), (0.62, 0.57, 0.72), skin, hero_col)
for side in (-1, 1):
    ico("SK_AELYRA_Hero_Eye", (hx + side * 0.22, -0.53, 6.36), (0.075, 0.035, 0.095), eye_mat, hero_col, subdivisions=1)
cyl("SK_AELYRA_Hero_Neck", (hx, 0, 5.55), 0.28, 0.45, skin, hero_col)
for side in (-1, 1):
    x = hx + side * 0.78
    cyl("SK_AELYRA_Hero_UpperArm", (x, 0, 4.25), 0.23, 1.35, leather, hero_col, rot=(0, math.radians(side * 10), 0))
    cyl("SK_AELYRA_Hero_Forearm", (x + side * 0.12, -0.02, 3.45), 0.20, 1.15, skin, hero_col, rot=(0, math.radians(side * 18), 0))
    ico("SK_AELYRA_Hero_Glove", (x + side * 0.22, -0.03, 2.82), (0.25, 0.22, 0.28), leather, hero_col)
    box("SK_AELYRA_Hero_ShoulderGuard", (x - side * 0.05, 0, 4.95), (0.55, 0.75, 0.30), metal, hero_col, rot=(0, math.radians(side * 8), 0), bevel=0.08)
for side in (-1, 1):
    x = hx + side * 0.46
    cyl("SK_AELYRA_Hero_Leg", (x, 0, 1.82), 0.28, 2.15, cloth, hero_col, rot=(0, math.radians(side * 4), 0))
    box("SK_AELYRA_Hero_Boot", (x, -0.12, 0.48), (0.55, 1.0, 0.70), leather, hero_col, bevel=0.10)
box("SK_AELYRA_Hero_Belt", (hx, -0.02, 3.0), (1.8, 1.0, 0.20), gold, hero_col, bevel=0.05)
box("SK_AELYRA_Hero_Cloak", (hx, 0.36, 3.6), (2.1, 0.18, 2.8), cloth, hero_col, rot=(math.radians(5), 0, 0), bevel=0.10)
cyl("SK_AELYRA_Hero_Sword", (hx + 1.35, -0.16, 3.10), 0.055, 2.7, metal, hero_col, rot=(0, math.radians(14), math.radians(-18)), vertices=12)
box("SK_AELYRA_Hero_SwordGrip", (hx + 1.12, -0.16, 1.78), (0.15, 0.15, 0.75), gold, hero_col, bevel=0.03)

hero_bones = [
    ("root", (0, 0, 0), (0, 0, 1), None),
    ("pelvis", (0, 0, 1), (0, 0, 2), "root"),
    ("spine", (0, 0, 2), (0, 0, 4), "pelvis"),
    ("head", (0, 0, 4), (0, 0, 5), "spine"),
    ("leg_l", (-0.3, 0, 1), (-0.3, 0, 0), "pelvis"),
    ("leg_r", (0.3, 0, 1), (0.3, 0, 0), "pelvis"),
    ("arm_l", (-0.8, 0, 3.7), (-1.3, 0, 2.6), "spine"),
    ("arm_r", (0.8, 0, 3.7), (1.3, 0, 2.6), "spine"),
]
hero_rig = build_rig("Hero", (hx, 0, 0), hero_bones, rig_col)
add_reference_clips(hero_rig, "Hero", ["spine", "leg_l", "leg_r"])


# Sylvarque: heavy forest guardian with antler crown and moss clusters.
sx = -2.0
ico("SK_AELYRA_Sylvarque_Body", (sx, 0, 2.5), (2.25, 0.90, 1.25), bark, creature_col)
ico("SK_AELYRA_Sylvarque_ChestMoss", (sx - 0.5, -0.83, 2.65), (0.82, 0.18, 0.65), moss, creature_col)
ico("SK_AELYRA_Sylvarque_Head", (sx + 1.75, 0, 3.10), (0.95, 0.68, 0.80), bark, creature_col)
for side in (-1, 1):
    ico("SK_AELYRA_Sylvarque_Eye", (sx + 2.45, side * 0.48, 3.30), (0.11, 0.06, 0.12), rune, creature_col, subdivisions=1)
for side in (-1, 1):
    for y in (-0.58, 0.58):
        leg_x = sx - 0.85 + side * 0.82
        cyl("SK_AELYRA_Sylvarque_Leg", (leg_x, y, 1.35), 0.28, 2.1, bark, creature_col, rot=(0, math.radians(side * 7), 0))
        ico("SK_AELYRA_Sylvarque_Hoof", (leg_x + 0.18, y, 0.25), (0.40, 0.34, 0.22), dark_stone if False else bark, creature_col)
for side in (-1, 1):
    cyl("SK_AELYRA_Sylvarque_Antler", (sx + 1.90 + side * 0.38, 0, 4.05), 0.10, 1.7, bark, creature_col, rot=(0, math.radians(side * 28), 0), vertices=12)
    cyl("SK_AELYRA_Sylvarque_Branch", (sx + 1.90 + side * 0.62, 0, 4.45), 0.07, 0.85, bark, creature_col, rot=(0, math.radians(side * 55), 0), vertices=12)
ico("SK_AELYRA_Sylvarque_MossMantle", (sx - 0.8, 0, 3.55), (1.4, 0.82, 0.45), moss, creature_col)
sylvarque_bones = [
    ("root", (0, 0, 0), (0, 0, 1), None),
    ("spine", (0, 0, 1), (0, 0, 3), "root"),
    ("head", (1.8, 0, 2.8), (2.3, 0, 3.5), "spine"),
    ("front_leg_l", (1.0, -0.55, 1.7), (1.0, -0.55, 0), "spine"),
    ("front_leg_r", (1.0, 0.55, 1.7), (1.0, 0.55, 0), "spine"),
    ("rear_leg_l", (-1.0, -0.55, 1.7), (-1.0, -0.55, 0), "spine"),
    ("rear_leg_r", (-1.0, 0.55, 1.7), (-1.0, 0.55, 0), "spine"),
]
sylvarque_rig = build_rig("Sylvarque", (sx, 0, 0), sylvarque_bones, rig_col)
add_reference_clips(sylvarque_rig, "Sylvarque", ["spine", "front_leg_l", "rear_leg_l"])


# Mèche-Cendres: low volcanic predator with heat core and ash mane.
mx = 4.2
ico("SK_AELYRA_MecheCendres_Body", (mx, 0, 1.75), (2.1, 0.72, 0.82), ash, creature_col)
ico("SK_AELYRA_MecheCendres_Head", (mx + 1.65, 0, 2.10), (0.78, 0.58, 0.62), ash, creature_col)
ico("SK_AELYRA_MecheCendres_HeatCore", (mx + 0.25, -0.72, 1.85), (0.50, 0.13, 0.40), lava, creature_col)
for side in (-1, 1):
    for y in (-0.48, 0.48):
        lx = mx - 0.95 + side * 0.75
        cyl("SK_AELYRA_MecheCendres_Leg", (lx, y, 0.83), 0.20, 1.3, ash, creature_col, rot=(0, math.radians(side * 8), 0))
        cone("SK_AELYRA_MecheCendres_Claw", (lx + 0.18, y, 0.18), 0.25, 0.03, 0.55, metal, creature_col, vertices=12, rot=(0, math.radians(-65), 0))
for i in range(5):
    angle = math.radians(-55 + i * 27)
    x = mx - 0.20 + math.cos(angle) * 1.25
    z = 2.35 + math.sin(angle) * 0.65
    cone("SK_AELYRA_MecheCendres_AshMane", (x, 0, z), 0.38, 0.05, 1.05, lava if i == 2 else ash, creature_col, vertices=12, rot=(0, math.radians(75), 0))
for side in (-1, 1):
    ico("SK_AELYRA_MecheCendres_Eye", (mx + 2.16, side * 0.34, 2.28), (0.12, 0.08, 0.10), lava, creature_col, subdivisions=1)
meche_bones = [
    ("root", (0, 0, 0), (0, 0, 1), None),
    ("spine", (0, 0, 1), (0, 0, 2), "root"),
    ("head", (1.7, 0, 1.8), (2.3, 0, 2.5), "spine"),
    ("front_leg_l", (1.0, -0.45, 1.2), (1.2, -0.45, 0), "spine"),
    ("front_leg_r", (1.0, 0.45, 1.2), (1.2, 0.45, 0), "spine"),
    ("rear_leg_l", (-1.0, -0.45, 1.2), (-1.2, -0.45, 0), "spine"),
    ("rear_leg_r", (-1.0, 0.45, 1.2), (-1.2, 0.45, 0), "spine"),
]
meche_rig = build_rig("MecheCendres", (mx, 0, 0), meche_bones, rig_col)
add_reference_clips(meche_rig, "MecheCendres", ["spine", "front_leg_l", "rear_leg_l"])


# Veilleur d'Oubli: levitating mask, cloth volume, memory core and ritual rings.
vx = 10.5
cone("SK_AELYRA_VeilBody", (vx, 0, 3.1), 1.20, 0.42, 3.9, spectral, creature_col, vertices=32)
ico("SK_AELYRA_VeilMask", (vx, -0.30, 5.2), (0.84, 0.25, 0.98), dark_stone if False else metal, creature_col)
for side in (-1, 1):
    ico("SK_AELYRA_VeilEye", (vx + side * 0.28, -0.57, 5.32), (0.10, 0.05, 0.14), rune, creature_col, subdivisions=1)
torus("SK_AELYRA_VeilRing_Lower", (vx, 0, 2.25), 1.75, 0.08, rune, creature_col)
torus("SK_AELYRA_VeilRing_Upper", (vx, 0, 4.05), 1.15, 0.06, rune, creature_col)
ico("SK_AELYRA_VeilMemoryCore", (vx, -0.12, 3.45), (0.30, 0.30, 0.45), rune, creature_col)
for i in range(6):
    angle = math.radians(i * 60)
    ico("SK_AELYRA_VeilShard", (vx + math.cos(angle) * 1.65, math.sin(angle) * 0.7, 3.2 + math.sin(angle) * 1.1), (0.18, 0.10, 0.55), metal, creature_col, subdivisions=1)
veil_bones = [
    ("root", (0, 0, 0), (0, 0, 1), None),
    ("spine", (0, 0, 1), (0, 0, 3), "root"),
    ("mask", (0, 0, 3), (0, 0, 5), "spine"),
    ("ring_control", (0, 0, 2), (0, 0, 2.5), "root"),
]
veil_rig = build_rig("VeilleurOubli", (vx, 0, 0), veil_bones, rig_col)
add_reference_clips(veil_rig, "VeilleurOubli", ["spine", "mask", "ring_control"])


# Presentation.
bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="DESELECT")
bpy.ops.object.light_add(type="AREA", location=(0, -10, 16))
key = bpy.context.object
key.name = "L_AELYRA_Reference_Key"
key.data.energy = 1600
key.data.shape = "DISK"
key.data.size = 10
look_at(key, (0, 0, 3))
move(key, lighting_col)

bpy.ops.object.light_add(type="AREA", location=(-12, 8, 10))
fill = bpy.context.object
fill.name = "L_AELYRA_Reference_Fill"
fill.data.energy = 900
fill.data.size = 12
look_at(fill, (0, 0, 3))
move(fill, lighting_col)

bpy.ops.object.camera_add(location=(21, -35, 16))
camera = bpy.context.object
camera.name = "Camera_AELYRA_Creature_Reference"
camera.data.lens = 55
look_at(camera, (1, 0, 3.0))
bpy.context.scene.camera = camera
move(camera, lighting_col)

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 1600
scene.render.resolution_y = 900
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = RENDER_PATH
scene.world = bpy.data.worlds.new("AELYRA_Reference_World")
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.008, 0.012, 0.025, 1)
background.inputs["Strength"].default_value = 0.25
scene.view_settings.look = "AgX - Medium High Contrast"
scene["aelyra_scene_id"] = "AELYRA_CREATURE_REFERENCE_01"
scene["aelyra_status"] = "reference_rig_and_silhouette_pass"
scene["aelyra_note"] = "Procedural reference only; final sculpt, retopology, skinning, PBR and engine QA are required"

bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
bpy.ops.render.render(write_still=True)
try:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=GLB_PATH, export_format="GLB", use_selection=False)
    print(f"AELYRA creature GLB exported: {GLB_PATH}")
except Exception as error:
    print(f"AELYRA creature GLB export skipped: {error}")
print(f"AELYRA creature reference saved: {BLEND_PATH}")
print(f"AELYRA creature reference rendered: {RENDER_PATH}")

