from pathlib import Path
import math
import random
from mathutils import Vector

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent

def bitmap(name, data):
    h,w = data.shape[:2]
    has_alpha = data.shape[2] == 4
    img = bpy.data.images.new(name, width=w, height=h, alpha=has_alpha)
    rgba = np.ones((h,w,4),dtype=np.float32)
    rgba[:,:,:data.shape[2]] = np.clip(data,0,1)
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img

def load_pixels(path):
    img = bpy.data.images.load(str(path))
    w,h = img.size
    px = np.empty(w*h*4,dtype=np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    return px.reshape(h,w,4)[::-1,:,:3].copy()


scene=bpy.context.scene
source=ROOT / 'reference-photos'
names=['三文魚頭','三文魚腩','三文魚扒','三文魚柳','三文魚尾','灰馬頭扒','吞拿魚扒','馬交魚扒','金馬頭扒','Tilapia 魚柳']
baskets=sorted([ob for ob in scene.objects if ob.name.startswith('Slotted basket') and ob.location.z>1.15 and 7.3<ob.location.y<7.7],key=lambda ob: ob.location.x)
assert len(baskets)==9, len(baskets)
template=baskets[-1]
last=template.copy()
template.users_collection[0].objects.link(last)
baskets.append(last)
rng=random.Random(27)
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
    ob.parent=basket
    return ob

# Map each photo to a separate pile and remove the coloured lighting cast before relighting.
regions=[
    (230,755,1430,1770),(222,170,1490,1810),(245,441,1180,1880),
    (310,662,1250,1530),(228,541,1199,1650),(213,479,1213,1700),
    (276,640,1320,1760),(290,559,1480,1590),(353,626,1315,1840),(360,283,1294,1279)]
def fish_material(i):
    pixels=load_pixels(source/f'{i+1}-Photo-{i+1}.jpg')
    x,y,x2,y2=regions[i]
    factor=pixels.shape[1]/1536
    crop=pixels[round(y*factor):round(y2*factor),round(x*factor):round(x2*factor)]
    rows=np.linspace(0,len(crop)-1,580).astype(int)
    cols=np.linspace(0,crop.shape[1]-1,670).astype(int)
    data=crop[rows[:,None],cols[None,:]][::-1].copy()
    if i>=2:
        lum=np.sum(data*[.43,.37,.2],axis=2,keepdims=True)
        tint=[1.1,.47,.25] if i<5 else ([.72,.113,.14] if i==6 else [.94,.76,.65])
        data=lum*tint*.72+data*.28
        if i==6: data*=.64
    else:
        data*=([.97,1.03,.88] if i==0 else [.91,1.2,.97])
    img=bitmap(names[i]+' · 原相',data)
    mat=bpy.data.materials.new(names[i])
    mat.use_nodes=True
    p=mat.node_tree.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value=.31
    p.inputs['Specular IOR Level'].default_value=.27
    tex=mat.node_tree.nodes.new('ShaderNodeTexImage')
    tex.image=img
    mat.node_tree.links.new(tex.outputs['Color'],p.inputs['Base Color'])
    return mat

def pile(i,mat):
    n=32
    m=28
    verts,uv,faces=[],[],[]
    for y in range(m+1):
        v=y/m
        for x in range(n+1):
            u=x/n
            edge=min(1,8*min(u,v,1-u,1-v))
            relief=.012*math.sin(3*math.pi*u+2*v+i)+.009*math.cos(5*math.pi*v+3*u)
            z=.084+edge*(.031+relief+.008*math.sin(6*math.pi*u+v*4))
            verts.append(((u-.5)*.385,(v-.5)*.326,z))
            uv.append((u,v))
            if x and y:
                k=len(verts)-1
                faces.append((k-n-2,k-n-1,k,k-1))
    ob=make_mesh('魚貨底層',verts,faces,mat,uv)
    for poly in ob.data.polygons: poly.use_smooth=True
    ob.modifiers.new('Thickness','SOLIDIFY').thickness=.055

def piece(name,outline,center,size,angle,high,mat,region=(0,0,1,1)):
    u0,v0,u1,v1=region
    verts,uv,faces=[],[],[]
    n=len(outline)
    for scale,z in [(1,-.5),(1,.1),(.94,.38),(.72,.5)]:
        for u,v in outline:
            verts.append(((u-.5)*size[0]*scale,(v-.5)*size[1]*scale,z*high))
            uv.append((u0+(u1-u0)*u,v0+(v1-v0)*v))
    for ring in range(3):
        for j in range(n):
            a=ring*n+j
            b=ring*n+(j+1)%n
            faces.append((a,b,b+n,a+n))
    faces.extend([tuple(reversed(range(n))),tuple(range(3*n,4*n))])
    ob=make_mesh(name,verts,faces,mat,uv)
    ob.location=center
    ob.rotation_euler.z=angle
    ob.rotation_euler.x=rng.uniform(-.14,.14)
    for f in ob.data.polygons: f.use_smooth=True
    bevel=ob.modifiers.new('Rounded cut','BEVEL')
    bevel.width=.003
    bevel.segments=2
    return ob
head=[(.05,.28),(.13,.14),(.38,.04),(.61,.04),(.8,.18),(.98,.4),(.94,.72),(.7,.97),(.51,.88),(.32,.73),(.14,.56)]
fillet=[(.02,.29),(.06,.08),(.48,.01),(.83,.08),(.96,.24),(.91,.52),(.78,.76),(.47,.97),(.17,.83),(.05,.6)]
steak=[(.04,.45),(.12,.19),(.3,.05),(.63,.02),(.9,.16),(.95,.42),(.86,.84),(.7,.95),(.58,.72),(.54,.53),(.39,.52),(.29,.87),(.18,.9),(.07,.69)]
tail=[(.05,.08),(.94,.04),(.87,.32),(.68,.59),(.74,.81),(.95,.95),(.55,.89),(.12,.99),(.27,.79),(.3,.64),(.14,.4)]
block=[(.03,.16),(.18,.06),(.8,.05),(.94,.15),(.97,.82),(.84,.95),(.12,.9),(.04,.72)]
for i,basket in enumerate(baskets):
    for ob in list(basket.children): bpy.data.objects.remove(ob,do_unlink=True)
    group=bpy.data.collections.new(str(i+1).zfill(2)+' · '+names[i])
    scene.collection.children.link(group)
    basket.name='紅籃 '+str(i+1)+' · '+names[i]
    for coll in list(basket.users_collection): coll.objects.unlink(basket)
    group.objects.link(basket)
    basket.location=(2.42+i*.422,7.52+rng.uniform(-.025,.025),1.17)
    basket.rotation_euler.z=rng.uniform(-.03,.03)
    basket.scale.x=.93
    basket['Item']=names[i]
    basket['Photo']=i+1
    if i==9: basket['User reference']='金倉魚'
    mat=fish_material(i)
    pile(i,mat)
    if i==0:
        piece('左邊魚頭',head,(-.088,-.012,.128),(.18,.256),-.16,.111,mat,(0,.02,.48,.84))
        piece('右邊魚頭',head,(.09,.019,.128),(.192,.255),.14,.12,mat,(.48,.04,1,.94))
    elif i==1:
        for j in range(6):
            a=1.08+j*.73
            center=(.101*math.cos(a)+.038*(j%2-.5),.102*math.sin(a),.134+.017*math.cos(a*3))
            piece('魚腩',fillet,center,(.145,.045),j*.74,.027,mat,(.12,.16,.78,.72))
    elif i in (3,9):
        for j in range(3):
            piece('魚柳',fillet,(-.086+j*.086,.025*math.sin(j*2),.134+j*.009),(.167,.257),-.46+j*.24,.046,mat)
    elif i==4:
        for j in range(3):
            piece('魚尾',tail,(-.106+j*.106,.018*math.sin(j),.135),(.134,.256),.13-j*.22,.078,mat,(.16,.05,.48,.92))
        piece('連尾鰭',tail,(-.037,.016,.171),(.154,.28),.35,.068,mat,(.015,.45,.52,.99))
    elif i==6:
        for j in range(3):
            piece('吞拿魚肉',block,(-.115+j*.115,.008,.135),(.116,.268),.1-j*.1,.077,mat,(.22,.15,.94,.95))
    else:
        for j in range(6):
            piece('魚扒',steak,(-.094+(j%2)*.188,-.095+(j//2)*.093,.129+j*.005),(.165,.112),-.2+j*.13,.055,mat,(.11,.03,.9,.88))
    if i in (5,7,8):
        piece('魚頭',head,(-.084,.07,.162),(.174,.163),.28,.075,mat,(.02,.51,.54,1))
    if i in (0,2,4,5,6,8):
        film=bpy.data.materials['Fogged acrylic']
        verts=[]
        for v in range(8):
            for u in range(14):
                verts.append((-.19+u*.029,-.03+v*.029,.205+.015*math.cos(u*1.1+v*.43)+rng.uniform(-.012,.012)))
        faces=[(a,a+1,a+15,a+14) for v in range(7) for u in range(13) for a in [v*14+u]]
        make_mesh('透明膠袋',verts,faces,film)

def view(label,p,t,lens):
    data=bpy.data.cameras.new(label)
    ob=bpy.data.objects.new(label,data)
    scene.collection.objects.link(ob)
    ob.location=p
    ob.rotation_euler=(Vector(t)-ob.location).to_track_quat('-Z','Y').to_euler()
    data.lens=lens
    return ob
scene.camera=view('08 紅籃全排',(4.32,5.62,2.5),(4.32,7.5,1.28),18)
scene.render.resolution_x=1600
scene.render.resolution_y=760
scene.cycles.samples=7
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Seafood.blend'))
bpy.ops.export_scene.gltf(filepath=str(ROOT/'Seafood.glb'),export_format='GLB',export_apply=True,export_cameras=False,export_lights=False,export_animations=False,export_extras=True)
scene.render.filepath=str(ROOT/'09-Display.jpg')
bpy.ops.render.render(write_still=True)
scene.camera=view('09 魚貨俯視',(4.32,7.52,5),(4.32,7.52,1.32),35)
scene.camera.data.type='ORTHO'
scene.camera.data.ortho_scale=4.4
scene.render.resolution_x=2000
scene.render.resolution_y=425
for ob in scene.objects:
    if ob.type in ('MESH','CURVE') and (ob.location.z>1.5 or ob.name.startswith(('Acoustic panels','Weighing pan','Scale arm','Lamp face','Shade'))):
        ob.hide_render=True
scene.view_settings.exposure=-1.1
scene.render.filepath=str(ROOT/'10-Stock.jpg')
bpy.ops.render.render(write_still=True)
