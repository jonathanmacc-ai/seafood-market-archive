"""Run in Blender with the v14 shop open. All dimensions are metres."""
from pathlib import Path
import math
import numpy as np
import random
import bpy
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parent
scene = bpy.context.scene
objects = bpy.data.objects
materials = bpy.data.materials
collection = bpy.data.collections.new('通道 · Display aisle')
scene.collection.children.link(collection)

def centre(ob):
    return ob.matrix_world @ (sum((Vector(c) for c in ob.bound_box),Vector())/8)

def move(ob, dx, dy, width=1, length=1, pivot=(0,0)):
    transform = Matrix.Translation((dx,dy,0))
    transform @= Matrix.Translation((*pivot,0)) @ Matrix.Diagonal((width,length,1,1))
    transform @= Matrix.Translation((-pivot[0],-pivot[1],0))
    ob.matrix_world = transform @ ob.matrix_world

def box(name, centre, dimensions, material, bevel=.006):
    x,y,z = (d/2 for d in dimensions)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
                      (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)], [],
                     [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.materials.append(materials[material])
    ob = objects.new(name,mesh)
    collection.objects.link(ob)
    ob.location = centre
    if bevel:
        mod = ob.modifiers.new('Rounded edge','BEVEL')
        mod.width = bevel
        mod.segments = 2
        ob.modifiers.new('Surface normals','WEIGHTED_NORMAL')
    return ob

def rod(name, points, radius, material):
    data = bpy.data.curves.new(name,'CURVE')
    data.dimensions = '3D'
    data.bevel_depth = radius
    data.bevel_resolution = 2
    data.resolution_u = 2
    path = data.splines.new('POLY')
    path.points.add(len(points)-1)
    for p,xyz in zip(path.points,points):
        p.co = (*xyz,1)
    data.materials.append(materials[material])
    ob = objects.new(name,data)
    collection.objects.link(ob)

def shape(name,vertices,faces,material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.materials.append(materials[material])
    ob = objects.new(name,mesh)
    collection.objects.link(ob)
    return ob


# The long display remains indexed to the short one. Pull the customer floor
# and both counters four tile widths away from the service wall, using the
# display as world origin so that existing stock and lights remain registered.
gap = 4*.305
wall = {'Left wall','left wall','Wall sockets','Red decoration','Decoration','Hand basin',
        'Basin lid','Tap','Dispenser','Phone','Service handset','Handset screen','Wash poster',
        'Outlet','Conduit','Wire shelf','Shelf pole','Packaging','Wrapper','Wrapper base','Film','Cutting mat'}
maker = {'Air vents','Ice maker','Ice bin','Bin opening','Bin edge','Metal door','Vent frame','Vent slats'}
extend = {'Subfloor','Rear wall','back wall','Blue soffit','Transom','Transom glass',
          'Drop ceiling','Acoustic panels','Grocery back'}
for ob in list(scene.objects):
    if ob.parent or ob.type not in {'MESH','CURVE'}: continue
    n = ob.name.split('.')[0]
    p = centre(ob)
    if n in {'Pail','Ridge','Handle','Lid'}:
        objects.remove(ob,do_unlink=True)
    elif n in extend:
        move(ob,0,0,1+gap/ob.dimensions.x,1,(p.x+ob.dimensions.x/2,0))
    elif n in wall or ob.name=='Slotted basket.028':
        move(ob,-gap,0)
    elif n in {'Grate','Ring','Drain'} and p.x<.7:
        move(ob,-.76,0)
    elif n in maker or ob.name in {'Bin lip.006','Ice bed.006','Ice surface.006','Ice chips.006'}:
        # The ice bin opens towards staff at the end of the run.
        ob.matrix_world = Matrix.Translation((.23,1.02,0)) @ Matrix.Rotation(math.pi/2,4,'Z') @ Matrix.Translation((-.53,-1.18,0)) @ ob.matrix_world
    elif n in {'Nested blue baskets','Shadow at base'} and p.x<1.8 and p.y>8:
        move(ob,-.93,0)
    elif p.x<1.34 and p.y>7.36 and ob.users_collection[0].name.startswith('工作區'):
        move(ob,-gap,0)
    elif ob.name in {'Rim.020','Rim.021','Rim.022','Rim.023'}:
        # Correct stray tray edges inherited from the entrance refit.
        i=int(ob.name[-1])
        x,y,w,d=[(2.555,.03,.026,.78),(3.08,-.36,1.05,.026),(3.605,.03,.026,.78),(3.08,.42,1.05,.026)][i]
        move(ob,x-p.x,y-p.y,w/ob.dimensions.x,d/ob.dimensions.y,(p.x,p.y))
    elif n in {'Leg','Tray','Ice bed','Ice chips','Ice surface','Hairtail tray','Slotted basket','Divider','Rim','Splash guard'} and .95<p.x<2.19 and 1.19<p.y<1.8 and ob.users_collection[0].name.startswith('02') and ob.name not in {'Rim.001','Splash guard.001'}:
        move(ob,0,-.62)
    elif ob.name in {'Rim.008','Splash guard.008'}:
        move(ob,0,-.215,1,.49,(p.x,p.y))
    elif n=='Market fish':
        for v in ob.data.vertices:
            if 1<v.co.x<2.1 and v.co.y<1.65 and v.co.z>1.1: v.co.y-=.62
    elif n in {'Price card','Card back','Cable'} and 1.6<p.x<1.8 and p.y>7:
        move(ob,0,-.22)

# Continue the same tile grid behind the display, without changing the grout spacing.
import bmesh
floor=objects['Shop floor']
addition=floor.copy()
addition.data=floor.data.copy()
collection.objects.link(addition)
bm=bmesh.new()
bm.from_mesh(addition.data)
bmesh.ops.delete(bm,geom=[v for v in bm.verts if (floor.matrix_world@v.co).x>gap],context='VERTS')
bm.to_mesh(addition.data)
bm.free()
move(addition,-gap,0)
# Small continuation outside the wall line for the third-person cutaway.
border=floor.copy()
border.data=floor.data.copy()
collection.objects.link(border)
bm=bmesh.new()
bm.from_mesh(border.data)
bmesh.ops.delete(bm,geom=[v for v in bm.verts if (border.matrix_world@v.co).x>1.525 or (border.matrix_world@v.co).y>7.93],context='VERTS')
bm.to_mesh(border.data)
bm.free()
for dx,dy,rot in [(-2.745,0,False),(-2.745,9.76,False),(8.54,0,False),(8.54,9.76,False),
                  (5.49,-3.355,True),(15.25,-3.355,True),(5.49,9.76,True),(15.25,9.76,True)]:
    extension=border.copy()
    collection.objects.link(extension)
    extension.matrix_world=Matrix.Translation((dx,dy,0)) @ Matrix.Rotation(math.pi/2 if rot else 0,4,'Z') @ border.matrix_world
objects.remove(border,do_unlink=True)
box('Extended grout',(4.2,4,-.036),(15,16,.04),'Dull silver',0)
box('Refrigeration housing',(7.81,2.33,.43),(1.09,.78,.86),'Brushed stainless')
box('Rear pier',(-1.02,8.52,1.51),(.4,2.15,3.02),'Dull silver')
box('End wall',(-.59,.31,1.51),(1.27,.11,3.02),'Dull silver')
box('End return',(-.6,-.85,1.51),(1.22,2.29,3.02),'Dull silver')
box('Maker return',(-.79,.94,1.17),(.79,1.14,2.34),'Brushed stainless')
box('Bagging ledge',(-.74,1.1,2.36),(.84,.78,.05),'Chrome')
# A light above the working aisle, and a few small damp patches.
box('Aisle panel',(-.09,4.2,3.01),(.59,1.19,.045),'Fluorescent')
for x,y,i in [(.1,2.93,1),(.24,5.23,2),(-.026,6.5,3)]:
    drop=objects['Water on tile.00'+str(i)]
    copy=drop.copy()
    collection.objects.link(copy)
    p=centre(drop)
    move(copy,x-p.x,y-p.y,.72,.94,(p.x,p.y))

# Turned plastic profiles keep open pails hollow, including the ribs below the lip.
def turned(name,x,y,z,points,mat):
    verts=[]; faces=[]
    for r,h in points:
        for k in range(32):
            a=k*math.pi/16
            verts.append((x+r*math.cos(a),y+r*math.sin(a),z+h))
    for j in range(len(points)-1):
        for k in range(32):
            i=32*j+k
            b=32*j+(k+1)%32
            faces.append((i,b,b+32,i+32))
    return shape(name,verts,faces,mat)

def pail(x,y,z=0,r=.15,h=.38,capped=False):
    bucket=[(.001,0),(.82,0),(.96,.79),(1.025,.8),(1.025,.82),(.96,.82),
            (.97,.86),(1.035,.86),(1.035,.88),(.98,.88),(1,.94),(1.05,.95),
            (1.05,1),(.965,1),(.78,.03),(.001,.03)]
    turned('White pail',x,y,z,[(u*r,v*h) for u,v in bucket],'Off-white')
    if capped:
        turned('Snap lid',x,y,z,[(.001,h-.008),(1.07*r,h-.009),(1.07*r,h+.006),
              (r,h+.009),(.94*r,h+.004),(.001,h+.004)],'Red plastic')
    else:
        rod('Wire handle',[(x+r*math.cos(t),y-r*math.sin(t),z+.83*h-r*math.sin(t))
                         for t in [math.pi*i/14 for i in range(15)]],.003,'Chrome')
    if not z:
        turned('Pail contact',x,y,.002,[(r,.001),(.001,.001)],'Contact shadow')

# Two outer corners and one tucked behind on the in-store side of the prawn table.
for x,y in [(3.61,-.485),(3.61,.545),(3.255,.545),(1.91,.855),
            (6.32,3.56),(-.58,5.86),(8.08,8.98)]:
    pail(x,y)
# Small red-lid retail tubs stand in stepped rows on the steel cabinet.
box('Chilled well',(7.33,1.45,.44),(1.37,.95,.82),'Brushed stainless',.025)
box('Tub riser',(7.33,1.7,.91),(1.37,.45,.115),'Brushed stainless',.012)
box('Steel display rail',(7.33,1.47,.958),(1.37,.048,.098),'Chrome')
box('Well edge',(7.33,.968,.868),(1.37,.035,.079),'Chrome')
for col,count in enumerate([3,4,3,4,4,4]):
    x=6.775+col*.222
    for i in range(count):
        z=.968+i*.18
        pail(x,1.693,z,.101,.174,True)
        if (col+i)%3:
            box('Tub label',(x,1.594,z+.078),(.105,.008,.077),'Off-white',.001)
            box('Label band',(x,1.588,z+.102),(.102,.004,.016),'Blue panels',0)
            box('Label detail',(x,1.588,z+.062),(.071,.004,.006),'Chrome',0)
for i in range(2): pail(8.21,.91,i*.383,.151,.377,True)
pail(8.21,1.29,0,.151,.377,True)
bpy.context.view_layer.update()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Seafood.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(root/'Shop.glb'),export_format='GLB',export_apply=True,
                         export_cameras=False,export_lights=False,export_animations=False,export_extras=True)
