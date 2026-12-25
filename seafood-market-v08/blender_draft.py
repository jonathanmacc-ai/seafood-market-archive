from pathlib import Path
import os
from math import radians
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
scene = bpy.context.scene
scene.render.fps = 30
previous = set(scene.objects)
bpy.ops.import_scene.gltf(filepath=str(ROOT / 'Worker.glb'))
worker = set(scene.objects) - previous
rig = next(ob for ob in worker if ob.type == 'ARMATURE')
mesh = next(ob for ob in worker if ob.parent == rig)
collection = bpy.data.collections.new('魚部員工')
scene.collection.children.link(collection)
for obj in (rig, mesh):
    for old in list(obj.users_collection):
        old.objects.unlink(obj)
    collection.objects.link(obj)
rig.name = '魚部員工 · 骨架'
mesh.name = '魚部員工 · 迷彩衫及圍裙'
for material in mesh.data.materials:
    material.use_backface_culling = False
rig.hide_set(True)
rig.hide_render = True
rig.scale = (1.70 / .949708,) * 3
rig.location = (4.16, 3.95, 0)
rig.rotation_mode = 'XYZ'
rig.rotation_euler.z = radians(202)
walk = rig.animation_data.action
walk.name = '行路'
walk.use_fake_user = True
scene.frame_start, scene.frame_end = 1, 31
scene.frame_set(1)
first = {bone.name: bone.matrix_basis.copy() for bone in rig.pose.bones}
scene.frame_set(16)
second = {bone.name: bone.matrix_basis.copy() for bone in rig.pose.bones}
rig.animation_data.action = None
for bone in rig.pose.bones:
    bone.matrix_basis = first[bone.name].lerp(second[bone.name], .5)
bpy.context.view_layer.update()
evaluated = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
floor = min((evaluated.matrix_world @ v.co).z for v in evaluated.data.vertices)
rig.location.z -= floor
rig.animation_data.action = walk
scene.frame_start = 0
for bone in rig.pose.bones:
    bone.keyframe_insert(data_path='rotation_quaternion', frame=0)
    bone.keyframe_insert(data_path='location', frame=0)
scene.frame_set(0)
print('Ground', floor, flush=True)
print('Rig rotation', rig.matrix_world, flush=True)
def aim(obj, location, target):
    obj.location = location
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()

def camera(name, location, target, lens):
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    aim(obj, location, target)
    data.lens = lens
    data.clip_start = .02
    data.dof.use_dof = True
    data.dof.focus_distance = (Vector(target) - obj.location).length
    data.dof.aperture_fstop = 3.5
    return obj

def softbox(name, location, target, power, size, color):
    data = bpy.data.lights.new(name, 'AREA')
    data.energy = power
    data.size = size
    data.color = color
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    aim(obj, location, target)

head = (4.11, 4.06, 1.52)
portrait = camera('11 面部近鏡', (3.66, 5.06, 1.49), head, 88)
angle = camera('13 側面近鏡', (3.03, 4.44, 1.48), head, 88)
angle.data.dof.aperture_fstop = 8
portrait.data.dof.aperture_fstop = 6.3
full = camera('12 全身', (3.88, 6.51, 1.20), (4.16, 3.95, .86), 33)
full.data.dof.aperture_fstop = 6.3
softbox('面部補光', (3.33, 4.85, 2.04), head, 15, .68, (1, .93, .83))
softbox('右側補光', (4.92, 4.75, 1.64), head, 6, .85, (.84, .93, 1))
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 96
scene.view_settings.exposure = -.93
scene.cycles.samples = 10
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 3
scene.render.resolution_percentage = 100
scene.render.resolution_x = 900
scene.render.resolution_y = 1120
scene.camera = portrait
scene.render.filepath = '//Portrait.jpg'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
            area.spaces.active.shading.color_type = 'TEXTURE'
            area.spaces.active.overlay.show_overlays = False
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version = 0
draft = os.environ.get('SCULPT_DRAFT') == '1'
if not draft:
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / 'Seafood-Worker.blend'), compress=True)
shots = [(portrait, 'Portrait', (900, 1120)), (angle, 'Profile', (900, 1120))]
if not draft:
    shots.append((full, 'Full-body', (1100, 1060)))
for cam, name, size in shots:
    scene.cycles.samples = 4 if draft else 12
    scene.render.resolution_percentage = 62 if draft else 100
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.filepath = str((ROOT if draft else ROOT) / (name + '.jpg'))
    bpy.ops.render.render(write_still=True)
