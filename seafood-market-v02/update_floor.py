from pathlib import Path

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

base=ROOT / 'reference-photos'
sources={k:next(base.glob(prefix+'*')) for k,prefix in zip('abcdef',['0FF','867','548','8AE','0C9','170'])}

scene=bpy.context.scene
field=bpy.data.objects['Shop floor']
staff=bpy.data.objects['Preparation floor']
base_slab=bpy.data.objects['Subfloor']
ceramic=field.data.materials[0]
timber=staff.data.materials[0]
grout=base_slab.data.materials[0]
# A single estimated grid spans the entrance, customer area and work aisle.
pitch=.305
joint=.009
height=.014
base_slab.location.z=-.07
base_slab.dimensions.z=.112
grout.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.055,.049,.041,1)
grout.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.83

# Isolate a tile in the original image, leaving the seams to the geometry.
grain=photo('Single wood tile',('b',5),[(663,639),(701,639),(727,745),(684,745)],(240,240),.84,.72)
next(n for n in timber.node_tree.nodes if n.type=='TEX_IMAGE').image=grain
image=photo('Speckled tile face',('a',3),[(488,639),(565,643),(570,684),(485,680)],(320,320),.87,.73)
next(n for n in ceramic.node_tree.nodes if n.type=='TEX_IMAGE').image=image
ceramic.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.39

def rebuild(ob,cells,wood=False):
    verts,faces=[],[]
    uv=[]
    for col,row in cells:
        x0,y0=col*pitch+joint/2,row*pitch+joint/2
        x1,y1=x0+pitch-joint,y0+pitch-joint
        start=len(verts)
        for z,inset in [(-height,0),(-.0015,0),(0,.0015)]:
            verts.extend([(x0+inset,y0+inset,z),(x1-inset,y0+inset,z),
                          (x1-inset,y1-inset,z),(x0+inset,y1-inset,z)])
        for ring in (0,4):
            for i in range(4):
                j=(i+1)%4
                faces.append(tuple(start+ring+k for k in (i,j,j+4,i+4)))
                uv.extend([(0,0),(.01,0),(.01,.01),(0,.01)])
        faces.append(tuple(start+k for k in (8,9,10,11)))
        corners=[(.02,.02),(.98,.02),(.98,.98),(.02,.98)]
        rotation=(col+row)%2*2 if wood else (col*3+row*7+col*row)%4
        uv.extend(corners[rotation:]+corners[:rotation])
    mesh=ob.data
    mesh.clear_geometry()
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    layer=mesh.uv_layers.active or mesh.uv_layers.new(name='Tile faces')
    for loop,coords in zip(layer.data,uv):
        loop.uv=coords
    ob['Grid pitch in metres']=pitch
    ob['Joint width in metres']=joint
    ob['Tile count']=len(cells)

cells={(i,j) for i in range(28) for j in range(-6,32)}
work={(i,j) for i,j in cells if 6<=i<24 and j>=26}
rebuild(field,sorted(cells-work))
rebuild(staff,sorted(work),True)
assert len(cells)==field['Tile count']+staff['Tile count']
scene['Floor']='Aligned square tiles, 305 mm pitch, 9 mm joint. Dimensions estimated from the photos.'
scene.camera=bpy.data.objects['01 入口']
bpy.ops.file.pack_all()
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Seafood.blend'))
bpy.ops.export_scene.gltf(filepath=str(ROOT/'Seafood.glb'),export_format='GLB',export_apply=True,export_cameras=False,export_lights=False,export_animations=False)
scene.cycles.samples=8
scene.render.resolution_x=1080
scene.render.resolution_y=810
for cam,name in [('02 魚部全景','02-Entrance'),('06 俯視','06-Plan')]:
    scene.camera=bpy.data.objects[cam]
    if name=='06-Plan':
        for ob in scene.objects:
            if ob.type=='MESH' and (ob.location.z>2.02 or ob.name.startswith('Acoustic panels')):
                ob.hide_render=True
    scene.render.filepath=str(ROOT/(name+'.jpg'))
    bpy.ops.render.render(write_still=True)
scene.camera.data.ortho_scale=1.44
scene.camera.location=(1.83,8.36,12)
scene.render.filepath=str(ROOT/'07-Floor.jpg')
bpy.ops.render.render(write_still=True)
