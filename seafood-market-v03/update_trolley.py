from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent

import math
import random
from mathutils import Vector
import bmesh

scene=bpy.context.scene
for ob in list(scene.objects):
    if ob.name.split('.')[0] in ('Trolley','Trolley post','Caster','Cart handle'):
        bpy.data.objects.remove(ob,do_unlink=True)
cart=bpy.data.collections.new('手推車 · Stainless trolley')
scene.collection.children.link(cart)
rng=random.Random(15)
def material(name,color,rough,metal):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    p=mat.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value=(*color,1)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    return mat

rust=material('Oxidised steel',(.106,.046,.03),.56,.38)
dark=material('Dark worn tubing',(.052,.028,.021),.51,.41)
silver=material('Polished edges',(.28,.29,.31),.32,.69)
tyre=material('Wheel rubber',(.018,.019,.02),.71,.05)
tie=material('Plastic binding',(.62,.59,.49),.55,.05)
lime=material('Green grip',(.21,.55,.018),.38,.03)
sheet=material('Polythene',(.72,.73,.74),.37,.03)
sheet.node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value=.64

def object_for(name,data,mat):
    ob=bpy.data.objects.new(name,data)
    cart.objects.link(ob)
    data.materials.append(mat)
    return ob

def tube(name,points,radius,mat,rounding=0):
    data=bpy.data.curves.new(name,'CURVE')
    data.dimensions='3D'
    data.bevel_depth=radius
    data.bevel_resolution=3
    data.use_fill_caps=True
    spline=data.splines.new('POLY')
    coordinates=[Vector(p) for p in points]
    if rounding:
        rounded=coordinates[:1]
        for a,b,c in zip(coordinates,coordinates[1:],coordinates[2:]):
            offset=min(rounding,(a-b).length/2,(c-b).length/2)
            start=b+(a-b).normalized()*offset
            end=b+(c-b).normalized()*offset
            for i in range(9):
                t=i/8
                rounded.append((1-t)**2*start+2*(1-t)*t*b+t*t*end)
        coordinates=rounded+coordinates[-1:]
    spline.points.add(len(coordinates)-1)
    for p,v in zip(spline.points,coordinates):
        p.co=(*v,1)
    return object_for(name,data,mat)

def disc(name,p,r,w,mat,side=False):
    mesh=bpy.data.meshes.new(name)
    bm=bmesh.new()
    bmesh.ops.create_cone(bm,cap_ends=True,cap_tris=False,segments=32,radius1=r,radius2=r,depth=w)
    bm.to_mesh(mesh)
    bm.free()
    ob=object_for(name,mesh,mat)
    ob.location=p
    if side: ob.rotation_euler.y=math.pi/2
    bevel=ob.modifiers.new('Edge','BEVEL')
    bevel.width=min(.002,w*.18)
    bevel.segments=2
    return ob

# Two continuous bent side frames, the handle facing the sales floor.
left,right=6.594,7.061
front,back=7.106,8.075
top,low=.725,.155
for x in [left,right]:
    tube('Bent side frame',[(x,front,top),(x,front,low),(x,back,low),(x,back,top),(x,front,top)],.017,rust,.065)
    tube('Upper rail',[(x,front+.06,top+.036),(x,back-.06,top+.036)],.014,dark)
    tube('Lower rail',[(x,front+.03,low+.034),(x,back-.04,low+.034)],.012,dark)
    tube('Handle rise',[(x,front,top),(x,front,top+.105),(x,front-.106,1.018)],.016,rust,.049)
tube('Grip',[(left,front-.06,.942),(left,front-.106,1.018),(right,front-.106,1.018),(right,front-.06,.942)],.016,rust,.064)
for z in [low,top]:
    for y in [front,back]:
        tube('Cross tube',[(left,y,z),(right,y,z)],.017,rust)
tube('Bare steel corner',[(right,back-.14,top),(right,back-.065,top),(right,back,top-.065),(right,back,top-.11)],.018,silver,.045)
for i in range(22):
    x=left+.022+i*(right-left-.044)/21
    tube('Fine rack',[(x,front+.017,top+.027),(x,back-.017,top+.027)],.0055,dark if i%4 else rust)
for i in range(4):
    y=front+.042+i*(back-front-.084)/3
    tube('Rack brace',[(left,y,top+.014),(right,y,top+.014)],.008,dark)
for i in range(7):
    x=left+.043+i*.063
    tube('Lower slat',[(x,front+.01,low+.012),(x,back-.01,low+.012)],.012,rust if i%3 else dark)
for x in [left+.038,right-.038]:
    for y in [front+.058,back-.058]:
        disc('Swivel plate',(x,y,.133),.036,.014,silver)
        disc('Caster pivot',(x,y,.111),.018,.036,dark)
        for d in [-1,1]:
            tube('Fork',[(x+d*.021,y,.119),(x+d*.021,y-.013,.048)],.008,silver)
        disc('Rubber wheel',(x,y-.013,.048),.047,.03,tyre,True)
        for d in [-1,1]:
            disc('Wheel hub',(x+d*.016,y-.013,.048),.031,.004,silver,True)
            disc('Axle',(x+d*.023,y-.013,.048),.011,.012,dark,True)
# Ties weave over and under the bottom rack, with loose ends at the knots.
for j in range(3):
    x0=left+.066+j*.155
    path=[]
    for i in range(9):
        y=front+.072+i*.103
        x=x0+.048*math.sin(i*1.1+j)+rng.uniform(-.011,.011)
        path.append((x,y,.191))
    tube('Woven ties',path,.004,tie,.01)
for j in [1,3,5,7]:
    y=front+.072+j*.103
    path=[(left+.013,y,.175)]
    for i in range(7):
        x=left+.043+i*.063
        offset=.029*math.sin(i*1.4+j)
        path.extend([(x-.02,y+offset,.178),(x,y+offset,.191 if i%2 else .144),(x+.02,y+offset,.178)])
    path.append((right,y,.161))
    tube('Cross tie',path,.004,tie,.023)
    knot=path[11]
    tube('Loose tie end',[knot,(knot[0]+.04,knot[1]-.02,.222),(knot[0]+.09,knot[1]-.07,.179)],.003,tie,.011)
    tube('Loop',[(right-.017,y,.182),(right+.018,y,.175),(right+.018,y,.139),(right-.018,y,.142),(right-.015,y,.181)],.004,tie,.01)
for i in range(190):
    x=rng.choice([left,right])
    y=rng.uniform(front+.057,back-.057)
    z=rng.choice([top,low])
    a=rng.uniform(0,math.pi*2)
    dx,dz=.017*math.cos(a),.017*math.sin(a)
    tube('Pitted metal',[(x+dx,y,z+dz),(x+dx,y+rng.uniform(.003,.027),z+dz)],rng.uniform(.001,.003),rng.choice([dark,silver,rust]))
for i in range(8):
    x=right-.007
    y=front+.04+i*.12
    tube('Oxidation',[(x,y,top+.016),(x+.012,y+.014,top+.012),(x+.012,y+.041,top+.01)],.003,dark,.007)
tube('Green tool grip',[(6.65,7.82,.78),(6.66,7.78,.786),(6.71,7.73,.782)],.018,lime,.025)
# A short acrylic guard and the folded plastic bags on the end of the ice tray.
guard=bpy.data.materials['Fogged acrylic']
mesh=bpy.data.meshes.new('Acrylic guard')
mesh.from_pydata([(6.55,7.095,1.08),(6.55,8.17,1.08),(6.55,8.15,1.27),(6.55,7.98,1.44),(6.55,7.095,1.44)],[],[(0,1,2,3,4)])
ob=object_for('Ice guard',mesh,guard)
ob.modifiers.new('Thickness','SOLIDIFY').thickness=.008
for i in range(3):
    mesh=bpy.data.meshes.new('Bag')
    verts=[]
    for j in range(12):
        y=7.94+j*.021
        x=6.58+i*.005+.008*math.sin(j*1.8)
        verts+= [(x,y,1.157),(x+.006,y,1.04),(x+.026,y,.84),(x+.02,y,.465+.03*math.sin(j*.46))]
    mesh.from_pydata(verts,[],[(j*4+k,j*4+k+1,j*4+k+5,j*4+k+4) for j in range(11) for k in range(3)])
    object_for('Hanging bags',mesh,sheet)
camdata=bpy.data.cameras.new('手推車')
cam=bpy.data.objects.new('07 手推車',camdata)
cart.objects.link(cam)
cam.location=(8.16,8.45,1.49)
cam.rotation_euler=(Vector((6.84,7.55,.61))-cam.location).to_track_quat('-Z','Y').to_euler()
camdata.lens=22
camdata.sensor_fit='VERTICAL'
camdata.sensor_height=24
scene.camera=cam
scene.render.resolution_x=840
scene.render.resolution_y=1120
scene.cycles.samples=12
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Seafood.blend'))
bpy.ops.export_scene.gltf(filepath=str(ROOT/'Seafood.glb'),export_format='GLB',export_apply=True,export_cameras=False,export_lights=False,export_animations=False)
scene.render.filepath=str(ROOT/'08-Trolley.jpg')
bpy.ops.render.render(write_still=True)
