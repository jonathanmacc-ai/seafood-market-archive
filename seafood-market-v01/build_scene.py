import math
import os
from pathlib import Path
import random
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
random.seed(1337)
rng = np.random.default_rng(1337)
pi = math.pi

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.world = bpy.data.worlds.new("魚部")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.41,.46,.52,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = .22

def collection(name):
    coll = bpy.data.collections.new(name)
    scene.collection.children.link(coll)
    return coll

def place(obj, name, material=None):
    obj.name = name
    for coll in list(obj.users_collection):
        coll.objects.unlink(obj)
    active.objects.link(obj)
    if material:
        obj.data.materials.append(material)
    return obj

def material(name, rgb, rough=.55, metal=0, image=None, bump=0, alpha=1, emit=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = (*rgb,alpha)
    nt = mat.node_tree
    p = nt.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*rgb,1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Alpha"].default_value = alpha
    if alpha < 1:
        mat.surface_render_method = 'DITHERED'
    if emit:
        p.inputs["Emission Color"].default_value = (*rgb,1)
        p.inputs["Emission Strength"].default_value = emit
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        nt.links.new(tex.outputs["Color"],p.inputs["Base Color"])
    if bump:
        coord = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 95
        noise.inputs["Detail"].default_value = 3
        nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
        normal = nt.nodes.new("ShaderNodeBump")
        normal.inputs["Distance"].default_value = bump
        normal.inputs["Strength"].default_value = .26
        nt.links.new(noise.outputs["Fac"], normal.inputs["Height"])
        nt.links.new(normal.outputs["Normal"], p.inputs["Normal"])
    return mat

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

photos = {}
def photo(name, number, quad, size, gain=1, saturation=1, raw=False):
    """Resample one named patch from a photograph into a local UV tile."""
    if number not in photos:
        path = sources[number[0]] / f"{number[1]}-Photo-{number[1]}.jpg"
        photos[number] = load_pixels(path)
    px = photos[number]
    w,h = size
    A, b = [], []
    scale = max(px.shape[:2])/1000 if number[0] in "af" and number[1]<= (6 if number[0]=="a" else 9) else 1
    for (u,v),(x,y) in zip([(0,0),(1,0),(1,1),(0,1)],quad):
        x,y=x*scale,y*scale
        A += [[u,v,1,0,0,0,-u*x,-v*x],[0,0,0,u,v,1,-u*y,-v*y]]
        b += [x,y]
    a = np.linalg.solve(np.array(A), np.array(b))
    u,v = np.meshgrid(np.linspace(0,1,w),np.linspace(0,1,h))
    d = a[6]*u+a[7]*v+1
    x = np.clip((a[0]*u+a[1]*v+a[2])/d,0,px.shape[1]-1.01)
    y = np.clip((a[3]*u+a[4]*v+a[5])/d,0,px.shape[0]-1.01)
    ix,iy = x.astype(int), y.astype(int)
    fx,fy = (x-ix)[...,None], (y-iy)[...,None]
    rgb = ((1-fx)*px[iy,ix]+fx*px[iy,ix+1])*(1-fy)+((1-fx)*px[iy+1,ix]+fx*px[iy+1,ix+1])*fy
    rgb = rgb.mean(axis=2,keepdims=True)*(1-saturation)+rgb*saturation
    rgb = rgb[::-1]*gain
    return rgb if raw else bitmap(name, rgb)

def face_uv(obj,dimensions):
    """Map each face in its own plane so scratches do not stretch into stripes."""
    mesh = obj.data
    uv = mesh.uv_layers.active or mesh.uv_layers.new()
    for poly in mesh.polygons:
        normal_axis = max(range(3),key=lambda i: abs(poly.normal[i]))
        a,b = ((1,2),(0,2),(0,1))[normal_axis]
        for i in poly.loop_indices:
            point = mesh.vertices[mesh.loops[i].vertex_index].co
            uv.data[i].uv = (point[a]/dimensions[a]+.5,point[b]/dimensions[b]+.5)

def uv_by_axes(obj, axis, metres, offset=(0,0)):
    mesh = obj.data
    uv = mesh.uv_layers.active or mesh.uv_layers.new()
    for i, loop in enumerate(mesh.loops):
        xyz = obj.matrix_world @ mesh.vertices[loop.vertex_index].co
        uv.data[i].uv = ((xyz[axis[0]]+offset[0])/metres[0],(xyz[axis[1]]+offset[1])/metres[1])

def box(name, p, d, mat, bevel=0, uv=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=p)
    obj=place(bpy.context.object,name,mat)
    obj.dimensions=d
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    if mat.get("local_face_uv"):
        face_uv(obj,d)
    elif uv:
        uv_by_axes(obj,*uv)
    if bevel:
        mod=obj.modifiers.new("Rounded worn edges",'BEVEL')
        mod.width=bevel
        mod.segments=2
        mod=obj.modifiers.new("Face normals",'WEIGHTED_NORMAL')
        mod.keep_sharp=True
    return obj

def quad(name, coords, m, uvs=((0,0),(1,0),(1,1),(0,1))):
    me=bpy.data.meshes.new(name)
    me.from_pydata(coords,[],[(0,1,2,3)])
    me.update()
    obj=place(bpy.data.objects.new(name,me),name,m)
    uv=me.uv_layers.new()
    for i, pair in enumerate(uvs): uv.data[i].uv=pair
    return obj

def panel(name,p,w,h,mat,wall='rear'):
    x,y,z=p
    if wall=='rear':
        coords=[(x-w/2,y,z-h/2),(x+w/2,y,z-h/2),(x+w/2,y,z+h/2),(x-w/2,y,z+h/2)]
    elif wall=='right':
        coords=[(x,y+w/2,z-h/2),(x,y-w/2,z-h/2),(x,y-w/2,z+h/2),(x,y+w/2,z+h/2)]
    elif wall=='left':
        coords=[(x,y-w/2,z-h/2),(x,y+w/2,z-h/2),(x,y+w/2,z+h/2),(x,y-w/2,z+h/2)]
    else:
        coords=[(x-w/2,y-h/2,z),(x+w/2,y-h/2,z),(x+w/2,y+h/2,z),(x-w/2,y+h/2,z)]
    return quad(name,coords,mat)

def cylinder(name,p,r,d,m,vertices=24,rotation=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices,radius=r,depth=d,location=p)
    obj=place(bpy.context.object,name,m)
    if rotation: obj.rotation_euler=rotation
    for poly in obj.data.polygons: poly.use_smooth=len(poly.vertices)==4
    return obj

def rod(name,a,b,r,m,vertices=12):
    a,b=Vector(a),Vector(b)
    obj=cylinder(name,(a+b)/2,r,(a-b).length,m,vertices)
    obj.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler()
    return obj

def curve(name, points, r, m):
    data=bpy.data.curves.new(name,'CURVE')
    data.dimensions='3D'
    data.bevel_depth=r
    data.bevel_resolution=2
    data.resolution_u=12
    spline=data.splines.new('BEZIER')
    spline.bezier_points.add(len(points)-1)
    for p,xyz in zip(spline.bezier_points,points):
        p.co=xyz
        p.handle_left_type='AUTO'
        p.handle_right_type='AUTO'
    return place(bpy.data.objects.new(name,data),name,m)

def blob(name,p,scale,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,location=p)
    ob=place(bpy.context.object,name,m)
    ob.scale=scale
    for poly in ob.data.polygons: poly.use_smooth=True
    return ob

def batched_boxes(name, entries, mat, axis=None, repeat=1):
    """Build disconnected tile blocks in one mesh with metre-based UVs."""
    verts,faces=[],[]
    for x,y,z,dx,dy,dz in entries:
        base=len(verts)
        verts.extend([(x+i*dx/2,y+j*dy/2,z+k*dz/2) for i,j,k in
                      [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]])
        faces.extend(tuple(base+t for t in f) for f in [(3,2,1,0),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)])
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    me.update()
    obj=place(bpy.data.objects.new(name,me),name,mat)
    if axis: uv_by_axes(obj,axis,(repeat,repeat))
    return obj

def lathe(name, center, profile, mat, n=48):
    verts=[(center[0]+r*math.cos(2*pi*j/n),center[1]+r*math.sin(2*pi*j/n),center[2]+z) for r,z in profile for j in range(n)]
    faces=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(len(profile)-1) for j in range(n)]
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    me.update()
    obj=place(bpy.data.objects.new(name,me),name,mat)
    for poly in me.polygons: poly.use_smooth=True
    if mat.get("local_face_uv"):
        layer=me.uv_layers.new()
        for i,loop in enumerate(me.loops):
            v=me.vertices[loop.vertex_index].co
            layer.data[i].uv=(.5+(v.x-center[0])/(2*max(r for r,z in profile)),
                             .5+(v.y-center[1])/(2*max(r for r,z in profile)))
    return obj

def light(name, kind, p, target, color, power, width, height=None):
    d=bpy.data.lights.new(name,kind)
    d.energy=power
    d.color=color
    if kind=='AREA':
        d.shape='RECTANGLE' if height else 'DISK'
        d.size=width
        if height: d.size_y=height
    else:
        d.shadow_soft_size=width
    obj=place(bpy.data.objects.new(name,d),name)
    obj.location=p
    if target: obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
    return obj

def camera(name,p,target,lens):
    data=bpy.data.cameras.new(name)
    ob=place(bpy.data.objects.new(name,data),name)
    ob.location=p
    ob.rotation_euler=(Vector(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    data.lens=lens
    data.clip_start=.035
    return ob
base=ROOT / 'reference-photos'
sources={k:next(base.glob(prefix+'*')) for k,prefix in zip('abcdef',['0FF','867','548','8AE','0C9','170'])}
def sample(name,ref,points,size=(512,512),gain=1,sat=1,**kwargs):
    if len(points)==4 and isinstance(points[0],int):
        x,y,u,v=points
        points=[(x,y),(u,y),(u,v),(x,v)]
    img=photo(name,(ref[0],int(ref[1:])),points,size,gain,sat)
    return material(name,(1,1,1),image=img,**kwargs)

def plane(name,p,w,h,m,side='front'):
    x,y,z=p
    dx,dy,dz={'front':(w/2,0,h/2),'left':(0,w/2,h/2),'right':(0,-w/2,h/2),'top':(w/2,0,0)}[side]
    v=Vector((dx,dy,0))
    u=Vector((0,h/2,dz)) if side=='top' else Vector((0,0,dz))
    c=Vector(p)
    return quad(name,[c-v-u,c+v-u,c+v+u,c-v+u],m)

def paint(name,p,d,m,side):
    x,y,z=p
    w,l,h=d
    if side=='front': plane(name,(x,y-l/2-.002,z),w,h,m)
    if side=='left': plane(name,(x+w/2+.002,y,z),l,h,m,side)
    if side=='right': plane(name,(x-w/2-.002,y,z),l,h,m,side)
    if side=='top': plane(name,(x,y,z+h/2+.002),w,l,m,side)

def panelbox(name,p,d,m,texture,side='front'):
    box(name,p,d,m,.009)
    paint(name,p,d,texture,side)

active=collection("01 建築 · Walls and floors")
steel=sample('Brushed stainless','b9',(216,594,536,620),(512,128),.6,.12,metal=.6,rough=.43)
steel['local_face_uv']=True
chrome=material("Chrome",(.43,.46,.48),.28,.79)
black=material("Black enamel",(.021,.023,.027),.42,.24)
rubber=material("Rubber",(.009,.01,.011))
white=material("Off-white",(.73,.69,.59),.57,0,bump=.0004)
blue=material("Blue panels",(.025,.14,.25),.44,.25)
red=material("Red plastic",(.76,.018,.012),.31)
orange=material("Orange plastic",(.92,.073,.008),.35)
ivory=material("Ceiling",(.66,.66,.61),.78)
grout=material("Grout",(.105,.087,.067))
glass=material("Fogged acrylic",(.38,.52,.57),.23,.06,alpha=.065)
green=material("Green plastic",(.012,.19,.085),.34)
wood=material("Dark wood",(.15,.064,.029),.57,bump=.001)
yellow=material("Yellow plastic",(.93,.51,.01),.37)
card=material("Cardboard",(.39,.22,.102),.79)
water=material("Water surface",(.17,.29,.28),.18,.28,bump=.002,alpha=.5)
floor=sample('Speckled ceramic','a3',[(489,642),(561,646),(565,684),(487,681)],(256,256),.82,.72,rough=.43,bump=.00035)
plank=sample('Wood effect porcelain','b5',[(523,596),(588,596),(575,756),(491,756)],(192,512),.84,.72,rough=.3)
tile=sample('Glazed wall tile','c9',[(179,382),(299,370),(299,393),(179,407)],(320,128),1,.24,rough=.37)
grey=sample('Grey tile','c9',[(181,188),(301,168),(301,188),(181,207)],(320,128),.52,.23,rough=.4)
wall=sample('Back panel','b9',(265,154,489,499),(448,672),.9,.55)
ceiling=sample("Ceiling board","a3",(350,32,397,62),(320,128),1.16,.2)
def tiles(name,entries,mat,axes):
    ob=batched_boxes(name,entries,mat)
    me=ob.data
    uv=me.uv_layers.new()
    for i,entry in enumerate(entries):
        a,b=axes
        flip=random.choice([-1,1])
        for poly in me.polygons[i*6:i*6+6]:
            for loop in poly.loop_indices:
                p=me.vertices[me.loops[loop].vertex_index].co
                uv.data[loop].uv=(.5+flip*(p[a]-entry[a])/entry[3+a],.5+flip*(p[b]-entry[b])/entry[3+b])

box('Subfloor',(4.2,3.8,-.075),(8.5,11.7,.13),grout)
tiles('Shop floor',[(i*.305+.1525,j*.305+.1525,-.006,.3,.3,.012) for i in range(28) for j in range(-6,32) if j<26 or i<6 or i>=24],floor,(0,1))
tiles('Preparation floor',[(1.83+i*.18+.09,7.93+j*.61+.305,-.006,.176,.606,.012) for i in range(30) for j in range(3)],plank,(0,1))
for x,y in [(4.3,4.35),(.49,5.25),(3.45,8.47),(5.24,8.47),(7.19,8.47),(1.86,9.02)]:
    cylinder("Drain",(x,y,.003),.078,.008,black,40)
    for r in [.039,.062]:
        lathe("Ring",(x,y,.007),[(r,0),(r+.004,.003)],steel)
    for i in range(-4,5):
        box('Grate',(x+i*.012,y,.008),(.005,2*math.sqrt(.062**2-(i*.012)**2),.003),steel)
for x,y in [(3.1,3.5),(6,5.6),(.5,3.8),(4.5,8.55),(7.6,6.8)]:
    verts=[(x+math.cos(i*pi/24)*(.39+.065*math.sin(i*pi/6)+.03*math.cos(i*pi/4)),y+math.sin(i*pi/24)*(.25+.04*math.cos(i*pi/5)),.001) for i in range(48)]
    me=bpy.data.meshes.new('Wet tiles')
    me.from_pydata(verts,[],[list(range(48))])
    place(bpy.data.objects.new('Wet tiles',me),'Wet tiles',material('Thin water film',(.36,.33,.26),.11,.08,alpha=.12))
box("Left wall",(-.06,4.8,1.55),(.12,9.6,3.1),grout)
box("Rear wall",(4.2,9.66,1.55),(8.4,.12,3.1),grout)
box("Right wall",(8.47,4.8,1.55),(.14,9.6,3.1),wall)
for side in ['left','back']:
    for m in (tile,grey):
        entries=[]
        for j in range(21):
            for i in range(22):
                a=(i+.5+.5*(j%2))*.45
                if a> (9.6 if side=='left' else 8.4): continue
                if (j in (11,12,13) and (i*5+j*3)%9<7) != (m==grey): continue
                entries.append((.01,a,.075+j*.15,.02,.446,.147) if side=='left' else (a,9.59,.075+j*.15,.446,.02,.147))
        tiles(side+' wall',entries,m,(1,2) if side=='left' else (0,2))
box("Drop ceiling",(4.2,3.9,3.14),(8.5,11.6,.14),grout)
tiles('Acoustic panels',[(i*.6+.3,j*1.2+.6,3.05,.597,1.196,.036) for i in range(14) for j in range(-2,8)],ceiling,(0,1))
box('Blue soffit',(4.2,5.12,2.86),(8.42,.34,.37),material('Blue fascia',(.043,.084,.12)))
box('Column',(6.51,5.12,1.29),(.26,.3,2.58),steel,.01)
paint('Worn pillar',(6.51,5.12,1.29),(.26,.3,2.58),sample('Column','a4',[(7,97),(48,95),(90,648),(49,656)],(96,680)),'front')
for x in [0.08,1.28,2.48,3.68,4.88,6.08,7.28,8.38]:
    box("Glass partition frame",(x,.08,2.74),(.048,.065,.61),steel)
    if x<2.5: box("Glazing upright",(x,.08,1.23),(.048,.06,2.46),steel)
box('Transom',(4.2,.08,2.45),(8.4,.06,.06),steel)
box('Transom glass',(4.2,.08,2.72),(8.4,.015,.54),glass)
box('Left window',(1.25,.08,1.2),(2.43,.018,2.4),glass)
# Distant grocery aisle through the entrance
aisle=sample('Grocery aisle','e2',(744,375,1186,535),(896,320),1.35,emit=.18)
plane('Aisle beyond',(4.2,-2,1.52),8.5,3.05,aisle,'front')
for x in [2.2,5.6]:
    box('Island freezer',(x,-1.53,.42),(2.66,.64,.84),white,.04)
    box('Glazed top',(x,-1.53,.91),(2.62,.63,.15),glass,.01)
box('Rinse wall',(4.35,9.53,1.5),(3.7,.075,3),wall)
box("Service door frame",(2.01,9.46,1.08),(1.02,.17,2.16),black,.015)
panelbox("Swing door",(2.01,9.35,1.04),(.94,.06,2.06),steel,sample('Swing door','c1',[(864,237),(1103,168),(1068,745),(851,783)],(384,792)) )
box('Door window',(2.01,9.31,1.46),(.43,.035,.44),black,.012)
box('Rear storage wall',(7.26,9.51,1.52),(2.27,.1,3.04),wall)
panelbox('Storage door',(7.25,9.4,1.11),(1.41,.12,2.22),white,sample('Store door','b4',[(447,106),(720,114),(673,529),(461,524)],(400,650)))
cylinder('Alarm',(7.25,9.29,2.39),.097,.08,red,32,(pi/2,0,0))
for y in [2.7,4.7]:
    cylinder('Red decoration',(.05,y,2.18),.09,.035,red,36,(0,pi/2,0))
active=collection("02 魚檔 · Display counters")
ice=sample('Crushed ice','e5',[(136,659),(540,601),(566,755),(230,864)],(640,512),1.02,.61,rough=.29,metal=.12,bump=.004)
fish=sample("Fish in ice","c6",[(40,751),(500,568),(637,697),(270,946)],(800,512),1.12,.77,rough=.28)
live=sample("Live fish","a3",[(366,347),(719,356),(719,431),(366,421)],(1400,320),1.24,.77,emit=.13,rough=.25)
tankdark=sample('Dark tank','f3',[(321,393),(506,388),(507,426),(322,443)],(800,200),1.1,.5,rough=.24)
frost=material("Ice chips",(.54,.63,.69),.16,.21,alpha=.23)
def icebed(x,y,w,l,z,texture=ice):
    box('Ice bed',(x,y,z-.058),(w,l,.104),white)
    nx,ny=round(w*22),round(l*22)
    mesh=bpy.data.meshes.new('Ice surface')
    verts=[(x-w/2+w*i/nx,y-l/2+l*j/ny,z+random.uniform(-.018,.022)+.034*math.sin(i*pi/nx)*math.sin(j*pi/ny)) for j in range(ny+1) for i in range(nx+1)]
    faces=[(k,k+1,k+nx+2,k+nx+1) for j in range(ny) for i in range(nx) for k in [j*(nx+1)+i]]
    mesh.from_pydata(verts,[],faces)
    ob=place(bpy.data.objects.new('Ice surface',mesh),'Ice surface',texture)
    if l>5:
        mesh.materials.append(fish)
        for poly in mesh.polygons:
            if poly.center.y>5.45 or 3.53<poly.center.y<4.12:
                poly.material_index=1
    uv=mesh.uv_layers.new()
    for loop in mesh.loops:
        j,i=divmod(loop.vertex_index,nx+1)
        uv.data[loop.index].uv=(i/nx*max(1,w/1.18),j/ny*max(1,l/1.18))
    verts,faces=[],[]
    for _ in range(round(w*l*365)):
        cx,cy=random.uniform(-.48,.48)*w,random.uniform(-.48,.48)*l
        cz=z+.016+.034*math.cos(cx*pi/w)*math.cos(cy*pi/l)
        r=random.uniform(.012,.035)
        k=len(verts)
        theta=random.random()*pi
        for i in range(5):
            t=theta+i*2*pi/5
            verts.append((x+cx+r*math.cos(t),y+cy+r*math.sin(t),cz+random.uniform(-.013,.01)))
        verts.extend([(x+cx,y+cy,cz-.028),(x+cx+r*.38,y+cy,cz+random.uniform(.01,.033))])
        for i in range(5):
            a,b=k+i,k+(i+1)%5
            faces.extend([(a,b,k+6),(b,a,k+5)])
    me=bpy.data.meshes.new('Chips')
    me.from_pydata(verts,[],faces)
    place(bpy.data.objects.new('Ice chips',me),'Ice chips',frost)
def tray(x,y,w,l,z,guard=True):
    box("Tray",(x,y,z-.19),(w,l,.075),steel,.012)
    for a in [-1,1]:
        box('Rim',(x+a*w/2,y,z-.115),(.026,l,.14),steel,.005)
        box('Rim',(x,y+a*l/2,z-.115),(w,.026,.14),steel,.005)
        if guard:
            box('Splash guard',(x+a*w/2,y,z-.019),(.012,l,.144),glass,.004)
            box('Splash guard',(x,y+a*l/2,z-.019),(w,.012,.144),glass,.004)
    icebed(x,y,w-.034,l-.034,z)
def rail(a,b):
    rod('Trolley rail',a,b,.044,chrome)
    for t in [0,.33,.66,1]:
        p=Vector(a).lerp(Vector(b),t)
        cylinder('Foot',(p.x,p.y,.09),.025,.18,steel)
        box('Mount',(p.x,p.y,.009),(.12,.12,.016),black)
for y,l,m in [(3.16,3.8,black),(6.07,2.01,blue)]:
    box('Long counter',(1.56,y,.49),(1.12,l,.88),m,.025)
    for z in [.12,.88]:
        box('Frame',(2.12,y,z),(.05,l,.068),steel,.006)
paint('Dark glass',(1.56,3.16,.50),(1.12,3.72,.69),tankdark,'left')
tray(1.56,4.12,1.2,5.76,1.15)
rail((2.26,1.3,.18),(2.26,6.95,.18))
rail((2.26,6.95,.18),(6.52,6.95,.18))
box("Fish tank",(4.34,7.64,.5),(4.34,1.14,.84),steel,.018)
box('Tank plinth',(4.34,7.64,.06),(4.21,1.01,.12),black)
paint('Tilapia',(4.34,7.64,.51),(4.12,1.14,.67),live,'front')
box('Tank glass',(4.34,7.057,.51),(4.12,.01,.67),glass)
for z in [.15,.87]:
    box('Tank frame',(4.34,7.04,z),(4.34,.05,.06),chrome,.006)
tray(4.32,7.64,4.42,1.2,1.15)
for y in [1.7,4.9,6.1]:
    curve('Waste pipe',[(1.01,y,.59),(.91,y,.56),(.89,y,.13),(.92,y,.08)],.026,white)
    box('Valve',(.92,y,.54),(.13,.045,.035),red)

for x in [1.26,1.86]:
    for y in [.25,1.12]:
        box('Leg',(x,y,.43),(.042,.042,.86),steel)
tray(1.56,.68,1.18,1.12,1.07)
ribbon=sample('Hairtail','a2',[(223,672),(371,673),(148,871),(5,854)],(480,860),1.05,.77)
panelbox('Hairtail tray',(1.59,.48,1.112),(.96,.48,.074),white,ribbon,'top')
def bucket(x,y,z=0,r=.15,cap=False):
    lathe('Pail',(x,y,z),[(.01,0),(.83*r,0),(r,.35),(r+.009,.36),(r+.009,.374),(r-.005,.374),(.82*r,.01),(.01,.01)],white,32)
    for h in [.32,.341]:
        cylinder('Ridge',(x,y,z+h),r+.005,.009,white,32)
    if cap:
        cylinder('Lid',(x,y,z+.38),r+.015,.018,red,32)
    else:
        curve('Handle',[(x-r,y,z+.31),(x-r*.7,y-r*.85,z+.15),(x,y-r,z+.11),(x+r*.7,y-r*.85,z+.15),(x+r,y,z+.31)],.004,white)
for x,y in [(2.35,.83),(2.6,1.1),(2.68,-.22),(6.22,2.5),(.5,5.9)]:
    bucket(x,y)
def basket(x,y,z,w=.45,l=.33,m=red,contents=None,angle=0):
    parts=[(0,0,.012,w,l,.024)]
    for s in [-1,1]:
        for h in [.03,.149,.166]:
            parts.extend([(0,s*l/2,h,w,.014,.014),(s*w/2,0,h,.014,l,.014)])
        for h in [.067,.107]:
            parts.extend([(0,s*l/2,h,w,.005,.005),(s*w/2,0,h,.005,l,.005)])
        for i in range(19):
            parts.append(((i/18-.5)*w,s*l/2,.093,.011,.009,.115))
        for i in range(13):
            parts.append((s*w/2,(i/12-.5)*l,.093,.009,.012,.115))
        parts.append((0,s*l/2,.09,.077,.012,.12))
    ob=batched_boxes("Slotted basket",parts,m)
    ob.location=(x,y,z)
    ob.rotation_euler.z=angle
    if contents:
        item=plane("Seafood",(0,0,.144),w-.027,l-.027,contents,'top')
        item.parent=ob
    return ob

prawn=sample('Prawns','f6',[(137,580),(391,433),(534,560),(233,766)],(620,450))
squid=sample('Squid','a1',[(432,412),(589,381),(617,478),(405,462)],(480,360))
mackerel=sample('Mackerel','a4',[(626,510),(737,550),(701,602),(590,567)],(400,310))
bags=sample('Bagged fish','c3',[(592,555),(675,533),(724,600),(623,619)],(384,306),1.05,.55)
basket(1.56,.95,1.09,.47,.35,red,squid)
box('Divider',(1.6,.72,1.13),(1.06,.016,.14),green)
for i in range(9):
    x=2.57+i*.454
    basket(x,7.49+random.uniform(-.05,.09),1.17,.424,.36,red,bags if i<8 else None,random.uniform(-.11,.11))
for y in [1.7,3.95,6.65]:
    box('Ice divider',(1.58,y,1.17),(1.1,.018,.13),green)
for x,y,w,l in [(7.32,1.45,1.36,.95),(6.85,2.99,.8,1.75),(1.47,-.45,1.05,.78)]:
    box('Bin',(x,y,.35),(w-.18,l-.17,.68),black,.035)
    for z in [.28,.63]:
        box('Bin lip',(x,y,z),(w-.12,l-.11,.068),black,.01)
    tray(x,y,w,l,.86,False)
for y in [2.46,3.46]:
    basket(6.82,y,.88,.48,.34,red,mackerel)
for x in [1.23,1.71]:
    basket(x,-.46,.88,.43,.36,orange,prawn)
for i in range(4):
    for j in range(3):
        bucket(7.21+i*.3,1.41,.91+j*.39,.135,True)
case=sample('Black chilled case','f8',[(178,148),(789,178),(807,610),(161,597)],(1200,800),1.1)
box('Open refrigerated case',(1.16,.38,.88),(2.18,.7,1.76),black,.03)
box('Case base',(1.43,.42,.41),(2.7,.78,.82),black,.025)
paint('Case front',(1.16,.38,.88),(2.18,.7,1.76),case,'left')
for z in [.86,1.29,1.71]:
    box('Shelf',(2.27,.38,z),(.09,.65,.024),chrome,.006)

box('Caution base',(7.1,.58,.035),(.35,.35,.07),yellow,.023)
warning=sample('Wet floor','f2',[(679,575),(709,584),(701,650),(664,643)],(144,280))
box('Caution sign',(7.1,.58,.34),(.2,.18,.56),yellow,.025)
paint('Wet floor',(7.1,.58,.34),(.2,.18,.56),warning,'front')
active=collection("03 活海鮮 · Live tanks")
lobsters=sample('Lobsters','a7',(287,297,1110,381),(1250,160),1.65)
shellfish=sample('Shells','a8',[(407,586),(531,553),(566,648),(436,688)],(384,400))
oysters=sample('Oysters','a8',[(476,695),(582,668),(626,796),(507,772)],(384,400))
box("Lobster tank base",(7.72,4.74,.48),(1.33,4.05,.94),blue,.035)
for y in [2.74,6.74]:
    box('Tank end',(7.72,y,1.15),(1.36,.047,.61),blue,.01)
for y in [3.41,4.08,4.75,5.42,6.09]:
    box('Worn panel seams',(7.048,y,.41),(.012,.012,.8),steel)
box('Upper chamber',(8.01,4.74,1.165),(.69,3.98,.54),black,.01)
paint('Lobsters',(8.01,4.74,1.165),(.69,3.94,.45),lobsters,'right')
box('Tank water',(7.74,4.74,.965),(.88,3.95,.024),water)
box('Overflow', (7.91,4.74,1.445),(.91,4,.03),steel)
box('Splash screen',(7.037,4.74,1.15),(.014,3.95,.4),glass,.006)
for i in range(7):
    basket(7.24,3.13+i*.535,.93,.5,.35,orange,shellfish if i<6 else oysters,pi/2)
for i in range(26):
    y=4.7+random.uniform(-.2,.2)
    curve("Cascade",[(7.45,y,1.45),(7.36,y,1.405),(7.31,y+.02,1.29),(7.26,y+.04,1.06)],random.uniform(.002,.009),glass)
for x,y in [(1.05,9.23),(6.09,9.19)]:
    tint=material("Tank water",(.082,.12,.026) if x<2 else (.15,.29,.29),.28,.11,alpha=.77)
    w=1.66 if x<2 else 2.11
    for i in [-1,1]:
        for j in [-1,1]:
            box('Tank stand',(x+i*w/2,y+j*.31,1.03),(.05,.05,2.06),steel)
    for z in [.83,1.62]:
        box('Frame',(x,y,z),(w,.65,.051),steel)
        box('Aquarium',(x,y,z+.2),(w-.029,.615,.37),tint,.014)
        box('Front pane',(x,y-.319,z+.215),(w,.016,.42),glass)
        box('Rim',(x,y-.32,z+.43),(w,.018,.019),steel)
    box('Filter cabinet',(x,y,.36),(w-.04,.58,.68),steel)
    curve('Supply',[(x-w/2-.039,y,.18),(x-w/2-.039,y,2.1),(x-w/2+.1,y,2.12)],.026,white)
    if x>2:
        box('Strip',(x,y-.28,1.55),(1.92,.05,.044),material('Tube',(.77,.89,1),emit=4))
        for i in range(2):
            for j in range(6):
                box('Fish boxes',(x-.48+i*.9,y,2.12+j*.074),(.85,.54,.072),white,.013)
        light('Tank tube','AREA',(x,y-.44,1.49),(x,y,1.07),(.6,.82,1),22,1.72,.11)
for i in range(7):
    basket(1.56,8.47,.08*i,.48,.34,blue)
paint('Tank wear',(7.72,4.74,.48),(1.33,4.05,.94),sample('Tank front','a7',[(105,550),(1135,574),(1051,795),(166,724)],(1024,256),1.1),'right')
plane('Blue partition',(8.38,4.73,1.96),4.4,1.25,sample('Behind lobster tank','a7',(505,158,737,242),(800,240),.75,.24),'right')
active=collection("04 工作區 · Preparation and ice")
machine=sample("Hoshizaki","e9",[(130,1),(801,186),(787,548),(174,617)],(840,640),1.06)
binface=sample("Ice bin","e10",[(209,659),(742,560),(719,832),(292,895)],(620,360))
box('Ice maker',(0.53,.73,1.61),(.91,1.19,1.18),blue,.014)
paint('Ice maker',(0.53,.73,1.61),(.91,1.19,1.18),machine,'left')
paint('Side of maker',(.53,.73,1.61),(.91,1.19,1.18),sample('Blue enamel','a2',(91,394,246,550),(400,480),1.12),'front')
plane('Ice maker rear side',(.53,1.331,1.61),.91,1.18,machine)
box('Ice bin',(.53,.73,.52),(.93,1.2,.94),steel,.02)
paint('Ice bin',(.53,.73,.365),(.93,1.19,.58),binface,'left')
box('Bin opening',(1.003,.73,.82),(.024,1.11,.32),blue)
icebed(.84,.73,.28,1.04,.72)
for z in [.68,.98]:
    box('Bin edge',(1.02,.73,z),(.044,1.2,.052),steel,.006)
for z in [1.44,1.88]:
    batched_boxes('Air vents',[(1.005,.99,z+.019*i,.029,.48,.009) for i in range(-8,9)],black)
box('Wrapper',(.32,1.83,.89),(.61,.7,.13),steel,.012)
box('Wrapper base',(.32,1.83,.42),(.49,.55,.81),black,.009)
cylinder('Film',(.14,1.83,1.06),.075,.62,material("Film roll",(.17,.3,.043),.19),48,(pi/2,0,0))
panelbox('Cutting mat',(.54,1.83,.974),(.22,.52,.039),white,sample('Mat','d2',[(460,590),(680,466),(749,503),(544,660)],(320,540)),'top')
for z in [.2,.58,1.01]:
    batched_boxes('Wire shelf',[(.3,2.24+i*.031,z,.52,.007,.009) for i in range(39)],chrome)
for x in [.06,.54]:
    for y in [2.23,3.43]:
        cylinder('Shelf pole',(x,y,.55),.014,1.1,steel)
for i in range(5):
    box('Packaging',(.3,2.53+(i%2)*.55,.35+(i//2)*.364),(.47,.5,.29),card,.01)
basket(.3,3.15,1.045,.42,.29,orange)
box('Hand basin',(.285,5.78,.84),(.54,.59,.19),steel,.02)
box('Basin lid',(.285,5.78,.955),(.56,.59,.025),white,.01)
curve("Tap",[(.09,5.78,.97),(.09,5.78,1.17),(.28,5.78,1.17),(.29,5.78,1.07)],.016,chrome)
box("Dispenser",(.105,5.83,1.49),(.17,.28,.3),white,.01)
panelbox('Phone',(.09,5.16,1.57),(.11,.23,.22),black,sample('Phone','c9',[(394,196),(532,171),(535,318),(389,328)],(300,300)),'left')
plane('Wash poster',(.04,5.9,1.91),.3,.37,sample('Poster','c9',[(912,81),(1079,59),(1047,276),(874,297)],(252,320)),'left')
plane('Decoration',(.04,3.68,1.67),.31,.42,sample("Decoration",'d1',[(521,68),(585,70),(617,220),(530,230)],(224,320)),'left')
for y in [2.26,2.92,3.62,4.11,4.55]:
    box('Outlet',(.057,y,1.28),(.073,.093,.13),white,.01)
curve('Conduit',[(.078,2.26,1.28),(.078,3.41,1.28),(.078,4.04,1.09),(.078,4.55,1.28)],.01,steel)
box('Prep sink',(3.75,9.2,.89),(2.39,.72,.17),steel,.011)
box('Splashback',(3.75,9.51,1.08),(2.39,.1,.29),steel,.015)
for x in [2.59,4.91]:
    for y in [8.88,9.48]:
        box('Leg',(x,y,.41),(.045,.048,.82),steel)
    box('Brace',(x,9.18,.18),(.031,.62,.04),steel)
for x in [2.95,4.51]:
    cylinder('Chopping block',(x,9.1,1.047),.295,.146,wood,64)
    ob=plane('End grain',(x,9.1,1.122),.58,.58,sample('Block','b9',[(187,662),(409,642),(464,694),(210,742)],(512,512)),'top')
    # Circular end grain follows the contour of the block
    ob.data.clear_geometry()
    ob.data.from_pydata([(x+.293*math.cos(i*pi/32),9.1+.293*math.sin(i*pi/32),1.122) for i in range(64)],[],[list(range(64))])
    uv=ob.data.uv_layers.new()
    for i in range(64): uv.data[i].uv=(.5+.5*math.cos(i*pi/32),.5+.5*math.sin(i*pi/32))
    for r in np.arange(.04,.29,.012):
        lathe("Tree rings",(x,9.1,1.125),[(r,0),(r+.003,0)],wood,64)
    box('Footboard',(x,8.86,.05),(.62,.55,.1),wood,.01)
    for i in range(6):
        box('Slats',(x,8.63+.091*i,.109),(.62,.079,.022),wood,.004)
for x in [2.94,3.75,4.55]:
    for a in [-1,1]:
        cylinder('Spigot',(x+a*.095,9.395,1.15),.02,.11,chrome)
        box('Tap handle',(x+a*.095,9.395,1.205),(.081,.023,.018),chrome,.005)
    curve('Mixer',[(x-.1,9.48,1.11),(x,9.39,1.11),(x+.1,9.48,1.11)],.019,chrome)
    curve('Spout',[(x,9.39,1.11),(x,9.35,1.32),(x,9.12,1.32),(x,9.12,1.23)],.017,chrome)
curve('Rinse hose',[(3.75,9.12,1.23),(3.7,8.78,.86),(3.7,8.43,.065),(4.47,8.26,.033),(4.94,8.5,.095),(5.03,9.1,.33)],.019,yellow)
curve("Sprayer",[(4.55,9.39,1.12),(4.55,9.39,2.02),(4.68,9.17,2.18),(4.8,8.98,1.98),(4.8,8.98,1.67)],.017,steel)
for i in range(36):
    cylinder('Spring',(4.55,9.39,1.37+.018*i),.034,.008,chrome)
for i in range(6):
    x=3.12+i*.235
    rod('Cleaver handle',(x,9.49,1.2),(x+.03,9.49,1.39),.021,wood if i%2 else steel)
    box('Blade',(x,9.49,1.225),(.18,.016,.07),steel)
for i in range(4):
    curve('Drain hose',[(2.58,9.44,.23),(3.03,9.41,.1+i*.034),(4.23,9.34,.15+i*.036),(4.85,9.42,.21)],.02,white if i%2 else rubber)
box('Scaler motor',(3.71,9.45,2.62),(.26,.23,.36),black,.025)
curve('Scaler cable',[(3.71,9.33,2.56),(3.66,9.36,1.78),(3.34,9.32,1.4),(2.9,9.3,1.27)],.023,black)
bucket(6.53,8.62,0,.19)
cylinder('Rubbish bin',(5.62,8.49,.36),.29,.72,black,48)
lathe('Bin collar',(5.62,8.49,.72),[(.27,0),(.3,.01),(.3,.044),(.275,.044)],black)
box('Mop bucket',(6.48,8.93,.21),(.43,.32,.42),yellow,.06)
rod('Mop',(6.48,8.93,.36),(6.51,9.25,1.78),.018,wood)
for i in range(30):
    x=6.36+i*.008
    curve('Mop strands',[(x,8.9,.43),(x,8.73,.39),(x,8.72,random.uniform(.05,.18))],.009,grey)
for z in [.08,.66]:
    batched_boxes('Trolley',[(6.69,7.12+i*.032,z,.62,.014,.014) for i in range(20)],wood)
for x in [6.4,6.99]:
    for y in [7.12,7.73]:
        box('Trolley post',(x,y,.39),(.025,.025,.65),wood)
        cylinder('Caster',(x,y,.05),.049,.035,black,16,(pi/2,0,0))
curve('Cart handle',[(6.4,7.12,.66),(6.39,7.05,.94),(6.97,7.05,.94),(6.99,7.12,.66)],.019,wood)
active=collection("05 價牌及磅 · Signs and scales")
special=sample('Squid price','a2',[(401,210),(577,187),(574,328),(398,342)],(672,512),.91)
hair=sample('Hairtail price','a2',[(110,245),(238,229),(239,350),(112,359)],(512,448),1.1)
price=sample('Mackerel price','a4',[(513,394),(618,400),(602,476),(505,465)],(448,336),1.24)
butter=sample('Butterfish price','a4',[(365,379),(449,386),(441,457),(361,447)],(448,336),1.38)
small=sample('Mussels','a4',[(311,96),(352,91),(354,131),(312,134)],(320,260))
greenprice=sample('Clams','a4',[(134,109),(166,105),(166,140),(133,140)],(320,260))
lobsterprice=sample('Lobster price','a7',[(867,68),(1004,63),(984,179),(858,182)],(400,320),.89)
def sign(x,y,z,w,h,m,side):
    plane('Price card',(x,y,z),w,h,m,side)
    if side=='front': box('Card back',(x,y+.006,z),(w,.006,h),white)
    else: box('Card back',(x+(.006 if side=='right' else -.006),y,z),(.006,w,h),white)
for y,m in [(2.45,price),(3.46,butter)]:
    box('Board',(7.18,y,1.03),(.045,.4,.49),white)
    sign(7.152,y,1.158,.37,.26,m,'right')
box('Sign rail',(1.72,4.09,2.12),(.037,6.9,.05),steel)
box('Sign rail',(4.35,7.32,2.12),(4.35,.036,.05),steel)
box('Sign rail',(7.44,4.76,2.1),(.038,4,.05),green)
for x,y in [(1.72,.67),(1.72,4),(1.72,7.32),(6.52,7.32),(7.44,2.79),(7.44,6.68)]:
    cylinder('Cable',(x,y,2.54),.004,.89,steel)
for i in range(14):
    m=[hair,special,small,greenprice,small,greenprice,small,greenprice,small,price,greenprice,small,butter,hair][i]
    w=.38 if m in (hair,special,butter,price) else .29
    sign(1.742,.83+i*.48,2.12-w*.37,w,w*.76,m,'left')
for i in range(11):
    x=2.46+i*.38
    a,b=[(299,326),(342,370),(406,433),(450,476),(487,515),(525,566),(587,613),(624,649),(656,684),(690,718),(730,772)][i]
    m=sample('Counter card '+str(i),'a3',[(a,170),(b,170),(b,189),(a,189)],(200,140),1.08) if i not in (5,10) else [special,price][i==10]
    sign(x,7.298,2.013,.29,.23,m,'front')
for i,m in enumerate([small,greenprice,lobsterprice,small,greenprice,small,greenprice]):
    sign(7.416,3.02+i*.56,1.99,.4 if i==2 else .31,.26 if i==2 else .2,m,'right')
scale1=sample('DIGI','e2',[(399,206),(733,213),(735,508),(410,513)],(560,490),1.26)
scale2=sample('Scale panel','c4',[(152,192),(1076,203),(1084,793),(161,783)],(720,512),1.08)
operator=sample('Scale keypad','c4',[(170,185),(820,195),(811,806),(165,803)],(600,540),1.13)
def scale(x,y,side,m):
    box('Hanger',(x,y,2.64),(.045,.048,.76),steel)
    w,l=(.24,.45) if side=='left' else (.45,.24)
    panelbox('Scale',(x,y,2.02),(w,l,.493),steel,m,side)
    box('Top',(x,y,2.3),(w+.018,l+.018,.08),black,.013)
    if side=='front':
        back=plane('Operator side',(x,y+l/2+.003,2.02),w,.493,operator)
        back.data.transform(Matrix.Translation((-x,-y-l/2-.003,0)))
        back.location=(x,y+l/2+.003,0)
        back.rotation_euler.z=pi
    curve('Scale arm',[(x,y,1.78),(x-.15,y,1.66),(x-.15,y,1.35),(x,y,1.29)],.018,chrome)
    lathe('Weighing pan',(x,y,1.31),[(.01,0),(.16,.016),(.223,.068),(.22,.077),(.15,.025),(.01,.01)],chrome)
scale(1.6,4.69,'left',scale1)
scale(3.45,7.75,'front',scale2)
active=collection("06 燈光 · Lighting")
fluor=material('Fluorescent',(.92,.91,.78),emit=1.9)
for x,y in [(1.8,2.4),(4.8,2.4),(7.2,3.6),(1.8,8.4),(4.8,8.4),(7.2,8.4),(3,-.6),(6,-.6)]:
    box('Light panel',(x,y,3.012),(1.19,.59,.052),fluor)
    light('Fluorescent','AREA',(x,y,2.957),(x,y,1.1),(1,.92,.77) if y>6 else (.86,.93,1),68,1.14,.55)
pink=material('Pink bulb',(1,.02,.06),emit=7)
cool=material('Cool lamp',(.57,.72,1),emit=4)
for x,y,w,l in [(1.54,3.38,.06,6.69),(4.36,6.69,4.6,.06)]:
    box('Track',(x,y,2.99),(w,l,.05),steel)
for i in range(19):
    x,y=(1.54,.6+i*.63) if i<10 else (2.24+(i-10)*.52,6.69)
    m=pink if i>=10 and i%3!=1 else cool
    cylinder('Track fitting',(x,y,2.865),.055,.2,black if i%2 else ivory)
    lathe('Shade',(x,y,2.68),[(.117,0),(.119,.025),(.058,.114),(.058,.16)],black if i%2 else ivory)
    cylinder('Lamp face',(x,y,2.67),.108,.023,m)
    if i%2==0 or m==pink:
        light('Display lights','AREA',(x,y,2.59),(x,y+.6,1), (1,.012,.08) if m==pink else (.62,.74,1),68 if m==pink else 35,.25)
light('Tank lights','AREA',(4.2,6.54,.58),(4.2,7.1,.53),(.51,.83,1),2,3.2,.21)
light('Shellfish','AREA',(6.86,4.81,2.6),(7.76,4.76,1.11),(1,.73,.35),64,1.68,.25)
active=collection("07 鏡頭 · Cameras")
front=camera("01 入口",(4.66,.28,1.65),(4.12,7.43,1.15),24)
wide=camera("02 魚部全景",(5.86,-1.06,1.61),(3.56,5.51,1.24),18)
back=camera("03 員工通道",(.65,6.64,1.57),(1.16,.73,1.06),18)
prep=camera("04 劏魚枱",(3.58,8.39,1.68),(3.64,9.21,1.09),13)
lobster=camera("05 龍蝦缸",(5.56,3.43,1.91),(7.74,4.3,1.14),24)
overview=camera("06 俯視",(4.2,4.3,13),(4.2,4.3,0),35)
overview.data.type='ORTHO'
overview.data.ortho_scale=15.6
scene.camera=front
scene.render.engine="CYCLES"
scene.cycles.samples=9
scene.cycles.use_denoising=True
scene.cycles.max_bounces=4
scene.cycles.transparent_max_bounces=10
scene.render.resolution_x=1080
scene.render.resolution_y=810
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=95
scene.view_settings.view_transform="AgX"
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=-.58
scene['Source']='Seafood department, 53 reference photographs. Dimensions estimated in metres.'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
            area.spaces.active.clip_start=.025
            area.spaces.active.shading.color_type='TEXTURE'
            area.spaces.active.overlay.show_overlays=False
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Seafood.blend'))
bpy.ops.export_scene.gltf(filepath=str(ROOT/'Seafood.glb'),export_format='GLB',export_apply=True,export_cameras=False,export_lights=False,export_animations=False)
for cam,name in [(front,'01-Counter'),(wide,'02-Entrance'),(back,'03-Aisle'),(lobster,'04-Lobster'),(prep,'05-Prep'),(overview,'06-Plan')]:
    if cam==overview:
        for obj in scene.objects:
            if obj.type=='MESH' and (obj.location.z>2.02 or obj.name.startswith('Acoustic panels')): obj.hide_render=True
    scene.camera=cam
    scene.render.filepath=str(ROOT/(name+'.jpg'))
    bpy.ops.render.render(write_still=True)

