"""Run in Blender with the v05 shop open. All dimensions are metres."""
from pathlib import Path
import math
import bpy
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parent
scene = bpy.context.scene
objects = bpy.data.objects
materials = bpy.data.materials
collection = bpy.data.collections.new('入口 · Refrigeration')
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

def finish(name, rgb, roughness=.5, metallic=0, glow=0):
    mat = materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*rgb,1)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    if glow:
        bsdf.inputs['Emission Color'].default_value = (*rgb,1)
        bsdf.inputs['Emission Strength'].default_value = glow
    return name

def batch(name, parts, material):
    verts, faces = [], []
    for x,y,z,w,l,h in parts:
        start = len(verts)
        verts.extend((x+i*w/2,y+j*l/2,z+k*h/2) for i,j,k in
                     [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)])
        faces.extend(tuple(start+n for n in face) for face in
                     [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(materials[material])
    ob = objects.new(name,mesh)
    collection.objects.link(ob)

def adjust():
    # Move the full fish display with its stock, weigh pan and price rail.
    short = {'Fish tank','Tank plinth','Tilapia','Tank frame','Tank glass','Tray','Rim',
             'Splash guard','Ice bed','Ice chips','Ice surface','Trolley rail','Foot','Mount',
             'Price card','Card back','Sign rail','Scale','Scale arm','Top','Hanger','Weighing pan',
             'Operator side','Cable','Track','Track fitting','Shade','Lamp face','Display lights',
             'Tank lights','碎冰','綠色膠隔板'}
    for ob in list(scene.objects):
        if ob.parent or ob.type not in {'MESH','CURVE','LIGHT','EMPTY'}:
            continue
        name = ob.name.split('.')[0]
        p = centre(ob) if ob.type in {'MESH','CURVE'} else ob.location
        if ob.users_collection[0].name.startswith('手推車'):
            if name in {'Hanging bags','Ice guard'}:
                move(ob,-.125,-.6,.94,1,(4.32,7.64))
            else:
                move(ob,1.06,.48)
        elif name in {'Open refrigerated case','Case base','Case front','Shelf','Glazed top','Island freezer'}:
            bpy.data.objects.remove(ob,do_unlink=True)
        elif name in {'Glazing upright','Left window'}:
            move(ob,0,-.57)
        elif name in {'Column','Worn pillar'}:
            move(ob,.19,0)
        elif name in {'Rubbish bin','Bin collar'}:
            move(ob,-.28,.31)
        elif name in {'Ice maker','Ice maker rear side','Side of maker','Bin edge','Bin opening','Ice bin'}:
            move(ob,0,.45)
        elif name=='Divider' and p.y<1:
            move(ob,0,.78)
        elif name in {'Rim','Splash guard','Ice bed','Ice surface','Ice chips'} and p.x<1.06 and p.y<1.1:
            move(ob,0,.45)
        elif name in {'Rim','Splash guard'} and p.y<.18 and p.x<2:
            move(ob,0,1.25)
        elif name in {'Pail','Ridge','Handle'} and p.y>8:
            move(ob,1.55,.36)
        elif name in {'Pail','Ridge','Handle'} and p.y<1.25 and 2.2<p.x<3:
            move(ob,1.15,.18)
        elif name in {'Pail','Ridge','Handle'} and 6.1<p.x<6.4 and 2<p.y<3:
            move(ob,-.12,-.25)
        elif p.y<.1 and 1<p.x<2.05 and name in {'Bin','Bin lip','Tray','Rim','Ice bed','Ice surface','Ice chips','Slotted basket'}:
            move(ob,1.61,.48)
        elif name in {'Cable','Sign rail','Price card','Card back','Lobster tank base','Tank end','Worn panel seams',
                      'Upper chamber','Lobsters','Tank water','Overflow','Splash screen','Cascade','Tank wear',
                      'Blue partition','Slotted basket','Shellfish'} and p.x>6.9 and 2.65<p.y<6.9:
            move(ob,0,0,1,.915,(7.72,2.74))
        elif name in short and p.x>2.05 and 6.45<p.y<8.4 or ob.type=='EMPTY' and ' · ' in ob.name:
            move(ob,-.125,-.6,.94,1,(4.32,7.64))
        elif name in {'Rim','Splash guard','Ice surface','Ice bed','Ice chips','Tray','Leg','Hairtail tray','Slotted basket'} and .18<p.y<1.24 and 1.1<p.x<2.2:
            move(ob,0,.54,1,.48,(1.56,1.24))
    bpy.context.view_layer.update()

def entrance():
    enamel,trim = 'Black enamel','Chrome'
    cream = finish('Freezer ivory',(.64,.55,.41),.46)
    smoke = finish('Smoked glass',(.12,.17,.18),.19,.24)
    light = finish('Cabinet strip',(.99,.92,.78),.35,glow=2.4)
    board = finish('Cardboard',(.3,.155,.064),.83)
    flesh = finish('Salmon packs',(.74,.27,.12),.35)
    # Open black freezer at the end of the long counter, facing the sales floor.
    x,y=1.35,-.1
    box('Chiller base',(x,y,.25),(2.35,.72,.46),enamel,.032)
    box('Black front',(x,.27,.53),(2.38,.09,.48),enamel,.034)
    box('Back panel',(x,-.392,1.12),(2.31,.115,1.36),enamel,.025)
    box('Canopy',(x,-.21,1.79),(2.37,.56,.13),enamel,.03)
    box('Chiller lip',(x,.305,.76),(2.3,.035,.023),trim)
    box('Box liner',(x,-.02,.696),(2.21,.55,.018),board)
    box('Chiller strip',(x,.053,1.71),(2.17,.025,.017),light)
    for z in [1.08,1.39]:
        box('Shelf',(x,-.156,z),(2.25,.38,.04),enamel)
        box('Shelf edge',(x,.033,z),(2.24,.018,.026),trim)
        box('Shelf light',(x,.018,z-.026),(2.16,.024,.012),light)
    for side in [-1,1]:
        box('End panel',(x+side*1.13,-.25,1.11),(.075,.38,1.39),enamel,.02)
        box('Glass end',(x+side*1.13,.085,1.11),(.019,.33,.72),'Fogged acrylic')
    batch('Vent grille',[(x-1.06+i*.034,.272,.145,.012,.012,.18) for i in range(63)],'Dark worn tubing')
    for i in range(8):
        px=x-.92+i*.25
        box('Foam tray',(px,-.11,1.118),(.215,.205,.039),'Off-white',.016)
        box('Wrapped fish',(px,-.115,1.146),(.18,.17,.046),flesh,.021)
        box('Price label',(px,-.13,1.172),(.062,.057,.005),'Off-white')
        box('Bagged fish',(px,.11,.752),(.215,.208,.115),flesh if i>1 else smoke,.046)
        box('Clear wrap',(px,.11,.755),(.22,.215,.123),'Fogged acrylic',.05)
    for i,mat in enumerate(['Red plastic','Off-white']):
        box('Packing basket',(x-.29+i*.54,-.21,1.897),(.44,.34,.08),mat,.018)
        batch('Basket sides',[(x-.29+i*.54+dx,-.21,1.956,.014,.34,.113) for dx in [-.215,.215]]+
              [(x-.29+i*.54,-.21+dy,1.956,.44,.014,.113) for dy in [-.165,.165]],mat)
    # Two glass-topped islands continue the grocery aisle across the entrance.
    for cx in [2.2,5.6]:
        box('Island freezer',(cx,-1.53,.4),(2.66,.64,.72),cream,.035)
        box('Plinth',(cx,-1.53,.07),(2.59,.58,.14),enamel)
        box('Raised edge',(cx,-1.53,.76),(2.68,.68,.07),cream)
        box('Chilled display',(cx,-1.53,.81),(2.56,.57,.06),smoke)
        for i in range(9):
            box('Wrapped stock',(cx-1.1+i*.275,-1.52,.85),(.25,.4,.06),flesh if i%2 else board,.018)
        for side in [-1,1]:
            box('Island glass',(cx,-1.53+side*.31,.922),(2.62,.014,.237),'Fogged acrylic')
            box('Upper rail',(cx,-1.53+side*.31,1.046),(2.67,.038,.026),trim)
            box('Lower rail',(cx,-1.53+side*.329,.679),(2.67,.028,.04),trim)
        for px in [cx-1.31,cx,cx+1.31]:
            box('Glass divider',(px,-1.53,.92),(.023,.646,.245),trim)
        box('Sliding lids',(cx,-1.53,1.046),(2.61,.6,.012),'Fogged acrylic')
        batch('Panel joints',[(cx+i*.65,-1.2,.39,.012,.02,.53) for i in [-1,0,1]],'Off-white')
        batch('Cooling slots',[(cx-1.12+i*.037,-1.196,.16,.014,.015,.079) for i in range(61)],enamel)

def preview(name, location, target, lens):
    data = bpy.data.cameras.new(name)
    cam = objects.new(name,data)
    collection.objects.link(cam)
    cam.location = location
    cam.rotation_euler = (Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    data.lens = lens
    scene.camera = cam
    scene.render.filepath = str(root/(name+'.jpg'))
    bpy.ops.render.render(write_still=True)

adjust()
entrance()
scene.render.resolution_x=1100
scene.render.resolution_y=720
scene.cycles.samples=6
scene.view_settings.exposure=-.65
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=95
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.export_scene.gltf(filepath=str(root/'Shop.glb'),export_format='GLB',export_apply=True,
                         export_cameras=False,export_lights=False,export_animations=False,export_extras=True)
preview('Entrance',(4.36,2.76,1.58),(2.7,-.24,.91),20)
preview('Passage',(5.6,5.6,1.65),(7.24,7.48,.81),18)
preview('Prep',(7.18,7.7,1.68),(4.1,8.45,1.06),18)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Seafood.blend'),compress=True)
