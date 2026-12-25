from pathlib import Path
import math
import random
from mathutils import Vector

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent

scene=bpy.context.scene
rng=random.Random(27)
names=['三文魚頭','三文魚腩','三文魚扒','三文魚柳','三文魚尾','灰馬頭扒','吞拿魚扒','馬交魚扒','金馬頭扒','Tilapia 魚柳']
groups=[bpy.data.collections[f'{i+1:02d} · {name}'] for i,name in enumerate(names)]
pitch=.422
start=2.21
center_y=7.60
def make_mesh(name,vertices,faces,mat,uv=None):
    data=bpy.data.meshes.new(name)
    data.from_pydata(vertices,[],faces)
    data.update()
    data.materials.append(mat)
    if uv:
        layer=data.uv_layers.new()
        for loop in data.loops:
            layer.data[loop.index].uv=uv[loop.vertex_index]
    ob=bpy.data.objects.new(name,data)
    group.objects.link(ob)
    ob.parent=anchor
    return ob

def plastic(name,color):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value=(*color,1)
    bsdf.inputs['Roughness'].default_value=.34
    return mat

green=plastic('深綠色膠板',(.004,.173,.079))
light_green=plastic('膠板上沿',(.013,.245,.139))
group=bpy.data.collections.new('冰檯 · 綠色分隔膠板')
scene.collection.children.link(group)
anchor=None
def divider(x):
    # Upright blade with a folded flange at the foot and a rolled top lip.
    profile=[(-.032,-.068),(.032,-.068),(.032,-.063),(.004,-.063),(.004,.084),(.008,.087),(.008,.095),(-.008,.095),(-.008,.087),(-.004,.084),(-.004,-.063),(-.032,-.063)]
    n=len(profile)
    pts=[(x+a,y,1.15+z) for y in [7.11,8.10] for a,z in profile]
    faces=[tuple(range(n)),tuple(reversed(range(n,2*n)))]
    for j in range(n):
        k=(j+1)%n
        faces.append((j,j+n,k+n,k))
    ob=make_mesh('綠色膠隔板',pts,faces,green)
    ob.data.materials.append(light_green)
    ob.data.polygons[8].material_index=1
    bevel=ob.modifiers.new('膠板圓邊','BEVEL')
    bevel.width=.002
    bevel.segments=2
for i in range(1,10):
    divider(start+i*pitch)

# Clear the packing baskets from the serving surface and retain the individual fish materials.
for i,group in enumerate(groups):
    old=next(ob for ob in group.objects if ob.name.startswith('紅籃'))
    old_mat=bpy.data.materials[names[i]]
    for ob in list(group.objects):
        bpy.data.objects.remove(ob,do_unlink=True)
    anchor=bpy.data.objects.new(f'{i+1:02d} · {names[i]}',None)
    anchor.location=(start+(i+.5)*pitch,center_y,1.177)
    anchor['Item']=names[i]
    anchor['Photo']=i+1
    if i==9: anchor['User reference']='金倉魚'
    group.objects.link(anchor)
    mat=old_mat
    mat.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.33
    mat.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.24

    side_mat=mat.copy()
    side_mat.name=names[i]+' · 側面'
    side_bsdf=side_mat.node_tree.nodes['Principled BSDF']
    side_tex=next(n for n in side_mat.node_tree.nodes if n.type=='TEX_IMAGE')
    side_tex.extension='REPEAT'
    if i in (0,2,4,5,7,8):
        side_bsdf.inputs['Roughness'].default_value=.44
        side_bsdf.inputs['Metallic'].default_value=.17
        side_tex.image=next(n for n in bpy.data.materials['三文魚尾'].node_tree.nodes if n.type=='TEX_IMAGE').image
    def piece(name,outline,center,size,angle,high,texture,region=(0,0,1,1),tilt=0):
        u0,v0,u1,v1=region
        verts,uv,faces=[],[],[]
        n=len(outline)
        for scale,z in [(.88,-.5),(1,-.32),(1,.32),(.95,.47),(.83,.5)]:
            for u,v in outline:
                verts.append(((u-.5)*size[0]*scale,(v-.5)*size[1]*scale,z*high))
                uv.append((u0+(u1-u0)*u,v0+(v1-v0)*v))
        for ring in range(4):
            for j in range(n):
                a=ring*n+j
                b=ring*n+(j+1)%n
                faces.append((a,b,b+n,a+n))
        faces.extend([tuple(reversed(range(n))),tuple(range(4*n,5*n))])
        ob=make_mesh(name,verts,faces,texture,uv)
        ob.location=(center[0]+rng.uniform(-.006,.006),center[1]+rng.uniform(-.009,.009),center[2])
        ob.rotation_euler.z=angle+rng.uniform(-.092,.092)
        ob.rotation_euler.x=tilt+rng.uniform(-.075,.075)
        ob.scale=(rng.uniform(.94,1.04),rng.uniform(.92,1.06),rng.uniform(.88,1.03))
        ob.data.materials.append(side_mat)
        layer=ob.data.uv_layers.active
        for poly in ob.data.polygons[:3*n]:
            poly.material_index=1
            j=poly.index%n
            ring=poly.index//n
            u=j/n
            v=.13+ring*.11
            if i in (0,2,4,5,7,8):
                u=.14+u*.24
                v=.52+ring*.09
            for loop,coords in zip(poly.loop_indices,[(u,v),(u+.035,v),(u+.035,v+.1),(u,v+.1)]):
                layer.data[loop].uv=coords
        for f in ob.data.polygons: f.use_smooth=True
        ob.data.polygons[-1].use_smooth=False
        ob.modifiers.new('切面','WEIGHTED_NORMAL').keep_sharp=True
        return ob

    head=[(.09,.24),(.22,.07),(.43,.016),(.57,.02),(.71,.15),(.9,.36),(.98,.61),(.95,.82),(.75,.96),(.47,1),(.25,.86),(.11,.65)]
    fillet=[(.02,.29),(.06,.08),(.48,.01),(.83,.08),(.96,.24),(.91,.52),(.78,.76),(.47,.97),(.17,.83),(.05,.6)]
    steak=[(.04,.45),(.12,.19),(.3,.05),(.63,.02),(.9,.16),(.95,.42),(.86,.84),(.7,.95),(.58,.72),(.54,.53),(.39,.52),(.29,.87),(.18,.9),(.07,.69)]
    tail=[(.05,.08),(.94,.04),(.87,.32),(.68,.59),(.74,.81),(.95,.95),(.55,.89),(.12,.99),(.27,.79),(.3,.64),(.14,.4)]
    block=[(.03,.16),(.18,.06),(.8,.05),(.94,.15),(.97,.82),(.84,.95),(.12,.9),(.04,.72)]
    if i==0:
        for j in range(3):
            for side in [-1,1]:
                x=side*.089
                y=-.275+j*.25
                piece('三文魚頭',head,(x,y,.054),(.177,.232),side*.10,.094,mat,(0,.02,.48,.84) if side<0 else (.48,.04,1,.94),.12)
    elif i==1:
        for j in range(10):
            for side in [-1,1]:
                x=side*.088
                y=-.322+j*.069
                piece('三文魚腩',fillet,(x,y,.029+j%2*.009),(.191,.075),side*(.3+.11*math.cos(j)),.033,mat,(.12,.24+.07*(j%4),.76,.68+.07*(j%4)),.18)
    elif i in (3,9):
        for j in range(5):
            for side in [-1,1]:
                x=side*.083
                y=-.275+j*.14
                piece(names[i],fillet,(x,y,.036),(.176,.229),side*.32,.038,mat,(.04,.04,.92,.96),.23)
    elif i==4:
        for j in range(3):
            for side in [-1,1]:
                x=side*.089
                y=-.259+j*.252
                piece('三文魚尾',tail,(x,y,.04),(.157,.243),side*.14,.078,mat,(.07,.07,.48,.94),.14)
    elif i==6:
        for j in range(3):
            for side in [-1,1]:
                x=side*.087
                y=-.248+j*.239
                piece('吞拿魚扒',block,(x,y,.045),(.162,.217),side*.13,.066,mat,(.42,.06,.92,.69),.09)
    else:
        for j in range(7):
            for side in [-1,1]:
                x=side*.087
                y=-.30+j*.097
                # A staggered row shows each cut face between the skin edges.
                rot=side*.19+.05*math.sin(j)
                region=(.42,.34,.84,.79) if i==2 else (.12,.09,.51,.47)
                piece(names[i],steak,(x,y,.041),(.178,.138),rot,.041,mat,region,.31)
        if i in (5,7,8):
            piece('魚頭',head,(-.079,.33,.076),(.174,.166),.28,.077,mat,(.02,.54,.55,1),.16)
# Leave the original ice surface visible around the pieces, and put loose chips in gaps.
group=bpy.data.collections.new('冰檯 · 碎冰')
scene.collection.children.link(group)
anchor=None
ice=bpy.data.materials['Ice chips']
verts,faces=[],[]
for i in range(10):
    for j in range(115):
        x=start+(i+.5)*pitch+rng.uniform(-.19,.19)
        y=center_y+rng.uniform(-.47,.48)
        z=1.18+rng.uniform(-.008,.014)
        r=rng.uniform(.008,.022)
        k=len(verts)
        for a in range(5):
            angle=a*math.tau/5
            verts.append((x+r*math.cos(angle),y+r*math.sin(angle),z+rng.uniform(-.01,.01)))
        verts.extend([(x,y,z-.021),(x,y,z+.018)])
        for a in range(5):
            b=(a+1)%5
            faces.extend([(k+a,k+b,k+6),(k+b,k+a,k+5)])
make_mesh('碎冰',verts,faces,ice)
# Keep the pan clear of the seafood; the weighing arm stays on the staff side.
for ob in scene.objects:
    if ob.name.startswith('Weighing pan') and ob.location.y>7:
        ob.location.z+=.19
        ob.location.y+=.22
    if ob.name.startswith('Scale arm') and ob.type=='CURVE':
        points=ob.data.splines[0].bezier_points
        if points[0].co.y>7:
            for j,pt in enumerate(points):
                pt.co.y+=.22*j/3
                pt.co.z+=.19*j/3
def view(label,p,t,lens):
    data=bpy.data.cameras.new(label)
    ob=bpy.data.objects.new(label,data)
    scene.collection.objects.link(ob)
    ob.location=p
    ob.rotation_euler=(Vector(t)-ob.location).to_track_quat('-Z','Y').to_euler()
    data.lens=lens
    return ob
scene.camera=bpy.data.objects['08 紅籃全排']
scene.camera.name='08 短冰檯'
scene.camera.location=(4.32,4.95,2.08)
scene.camera.rotation_euler=(Vector((4.32,7.6,1.26))-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.camera.data.lens=19
scene.render.resolution_x=1580
scene.render.resolution_y=820
scene.cycles.samples=6
scene.view_settings.exposure=-.85
scene['Display']='10 portions on ice, 9 green separators. Customer view from left to right.'
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Seafood.blend'))
bpy.ops.export_scene.gltf(filepath=str(ROOT/'Seafood.glb'),export_format='GLB',export_apply=True,export_cameras=False,export_lights=False,export_animations=False,export_extras=True)
scene.render.filepath=str(ROOT/'11-Display.jpg')
bpy.ops.render.render(write_still=True)
scene.camera=view('09 冰檯俯視',(4.32,7.6,5),(4.32,7.6,1.23),35)
scene.camera.data.type='ORTHO'
scene.camera.data.ortho_scale=4.6
scene.render.resolution_x=2000
scene.render.resolution_y=560
for ob in scene.objects:
    if ob.type in ('MESH','CURVE') and (ob.location.z>1.5 or ob.name.startswith(('Acoustic panels','Weighing pan','Scale arm','Lamp face','Shade'))):
        ob.hide_render=True
scene.view_settings.exposure=-1.1
scene.render.filepath=str(ROOT/'12-Stock.jpg')
bpy.ops.render.render(write_still=True)
scene.camera=view('10 三文魚',(3.12,6.47,2.03),(3.04,7.49,1.21),32)
scene.render.resolution_x=1200
scene.render.resolution_y=820
scene.render.filepath=str(ROOT/'13-Salmon.jpg')
bpy.ops.render.render(write_still=True)
