"""Build the v28 fitted return and entrance from the v27 market. Metres, shop x/depth/up."""
from pathlib import Path
import json,struct,random,math
from math import cos,sin,pi,sqrt,hypot
base=Path(__file__).resolve().parent
src=(base.parent/'seafood-market-v27'/'Seafood.glb').read_bytes()
l=struct.unpack_from('<I',src,12)[0]
doc=json.loads(src[20:20+l]); blob=bytearray(src[28+l:])
rng=random.Random(12522)
def item(name):return next(n for n in doc['nodes'] if n['name']==name)
def append(key,obj):
    doc[key].append(obj)
    return len(doc[key])-1
def attr(data):
    dims=len(data[0])
    off=len(blob)
    blob.extend(b''.join(struct.pack('<'+'f'*dims,*v) for v in data))
    view=append('bufferViews',dict(buffer=0,byteOffset=off,byteLength=len(blob)-off,target=34962))
    return append('accessors',dict(bufferView=view,componentType=5126,count=len(data),
        type='VEC'+str(dims),min=list(map(min,zip(*data))),max=list(map(max,zip(*data)))))
def root(**kwargs):
    idx=append('nodes',kwargs)
    doc['scenes'][doc.get('scene',0)]['nodes'].append(idx)
    return idx
def sub(a,b):return tuple(x-y for x,y in zip(a,b))
def norm(p):
    r=hypot(*p)
    return tuple(x/r for x in p)
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def gl(p):return (p[0],p[2],-p[1])
def default_uv(p):return (p[0]*2,p[1]*2+p[2])
batches={}
convert=lambda p:p
def face(mat,*ps,uv=default_uv,ns=None):
    pts=list(map(convert,ps))
    if ns is None:
        n=norm(cross(sub(pts[1],pts[0]),sub(pts[2],pts[0])))
        ns=[n]*len(ps)
    pos,normal,tex=batches.setdefault(mat,([],[],[]))
    for j in range(2,len(ps)):
        for k in [0,j-1,j]:
            pos.append(gl(pts[k]));normal.append(gl(ns[k]));tex.append(uv(ps[k]))
def finish(name):
    primitives=[]
    for mat,(p,n,uv) in batches.items():
        primitives.append(dict(material=mat,attributes=dict(POSITION=attr(p),NORMAL=attr(n),TEXCOORD_0=attr(uv))))
    print(name,sum(len(vals[0])//3 for vals in batches.values()),'triangles')
    batches.clear()
    return append('meshes',dict(name=name,primitives=primitives))
def prism(outline,h1,h2,m):
    low=[(*p,h1) for p in outline];up=[(*p,h2) for p in outline]
    face(m,*low[::-1]);face(m,*up)
    for j in range(len(low)):
        k=(j+1)%len(low)
        face(m,low[j],low[k],up[k],up[j],uv=lambda p:(p[0]+.4*p[1],p[2]*2))
def beam(a,b,w,z,t,m):
    dx,dy=norm(sub(b,a));x,y=-dy*w/2,dx*w/2
    prism([(a[0]-x,a[1]-y),(b[0]-x,b[1]-y),(b[0]+x,b[1]+y),(a[0]+x,a[1]+y)],z,t,m)

scene=doc['scenes'][doc.get('scene',0)]['nodes']
def remove(name):
    scene.remove(doc['nodes'].index(item(name)))
def slide(n,dx,dy):
    t=n.setdefault('translation',[0,0,0])
    t[0]+=dx;t[2]-=dy
# Take out the remaining chest freezer including its fittings.
import re
def family(k):return re.sub(r'\.\d{3}$','',k)
for k in [doc['nodes'][i]['name'] for i in list(scene)]:
    if family(k) in ('Island freezer','Chilled display','Cooling slots','Panel joints','Plinth','Raised edge','Sliding lids','Island glass','Glass divider','Wrapped stock') or k in ('Upper rail.002','Upper rail.003','Lower rail.002','Lower rail.003'):
        remove(k)
# Align the right end with the pail under the end tray. Keep the two units together.
parts=['Back panel','Bag dispenser','Bagged fish','Basket sides','Black front','Box liner',
      'Canopy','Chiller base','Chiller lip','Chiller strip','Clear wrap','End panel','Foam tray','Glass end',
      'Packing basket','Packing station side','Price label','Shelf','Shelf edge','Shelf light','Side glass',
      'Vent grille','Wrapped fish']
for i in scene:
    o=doc['nodes'][i];k=o['name']
    if (family(k) in parts and o.get('translation',[0,0,0])[2]>.68) or k in [
      'Bin.002','Bin lip.004','Bin lip.005','Ice bed.005','Ice chips.005','Ice surface.005',
      'Tray.005','Rim.020','Rim.021','Rim.022','Rim.023','Shellfish.001','Shellfish.002',
      'Slotted basket.012','Slotted basket.013']:
        slide(o,-1.59,1.77)
    if family(k) in ['White pail','Wire handle','Pail contact']:
        suffix=k[len(family(k)):]
        if suffix in ('','.001','.002'):
            slide(o,-1.59,1.77)
            if not suffix:slide(o,.18,.18)
# Single floor-to-transom pane. Use the same frame and glazing as the side window.
window=item('Left window')
window['scale']=[5.60/2.43,2.425/2.4,1]
window['translation']=[2.86,1.2125,-.08]
remove('Glazing upright.001')
for name,x in [('Glazing upright',.06),('Glazing upright.002',5.66)]:
    item(name)['translation']=[x,1.23,-.08]
for z in [.035,2.412]:
    prism([(.06,.055),(5.66,.055),(5.66,.105),(.06,.105)],z-.023,z+.023,36)
# Subtle reflected strips of ceiling light above the counter.
for x in [1.15,3.48,4.7]:
    face(40,(x,.091,2.245),(x+.78,.091,2.245),(x+.63,.091,2.325),(x+.05,.091,2.325))
root(mesh=finish('Window trim'),name='Entrance glazing trim')

# Only bridge the empty right triangle behind the counters.
# Long tray ends at y=7.000 and the short one starts at x=2.1176.
A=(1.06,7.0); B=(2.1176,7.64); D=(B[0],7.0); C=(B[0],6.50)
for k in ['Rim.003','Splash guard.003']:
    o=item(k);o['translation'][0]=1.01
    o['scale']=[.10/1.20,1,1]
for k in ['Rim.004','Splash guard.004','Ice divider.002']:remove(k)
# Stop the old carcass at the tray end instead of leaving a 75 mm fin.
for name in ['Frame.002','Frame.003','Long counter.001']:
    o=item(name);o['translation'][2]=-6.0325
    o.setdefault('scale',[1,1,1])[2]*=1.935/2.01
def inset(d):
    # Miter each end against the adjoining cabinet, leaving nothing proud.
    return [(A[0]+d*(B[0]-A[0])/.64,7.),D,(B[0],B[1]-d)]
# Flush return, faced to match the short case. Close the narrow gap to the tank too.
for bottom,top,material in [(.05,.11,23),(.11,.132,36),(.132,.83,46),(.83,.9225,36)]:
    prism(inset(0),bottom,top,material)
    prism([(2.1176,7.),(2.174,7.),(2.174,7.61),(2.1176,7.64)],bottom,top,material)
prism(inset(0),.9225,1.105,36)
prism(inset(.018),1.105,1.15,60)
def band(width,z1,z2,m):
    a,_,b=inset(width)
    prism([A,a,b,B],z1,z2,m)

band(.018,1.105,1.203,40)
band(.018,1.203,1.205,70)
# The upper, V-shaped fish bed is flush with the neighbouring flake ice.
prism([A,C,B],1.146,1.167,60)
def lerp(p,q,t):return tuple(a+(b-a)*t for a,b in zip(p,q))
for a,b in [(A,C),(C,B)]:
    for w,z,h,m in [(.013,1.15,1.232,107),(.017,1.232,1.239,108)]:
        beam(lerp(a,b,.008),lerp(a,b,.992),w,z,h,m)
# No slit at the nose of the two dividers.
prism([(C[0]-.012,C[1]+.001),(C[0]+.008,C[1]+.001),(C[0]+.008,C[1]+.012),(C[0]-.012,C[1]+.012)],1.15,1.239,107)
def ice(u,v):
    return tuple(A[i]*(1-u-v)+C[i]*u+B[i]*v for i in (0,1))
grid={};N=35
for j in range(N+1):
    for i in range(N-j+1):
        grid[i,j]=(*ice(i/N,j/N),rng.uniform(1.17,1.185))
for (i,j),pt in grid.items():
    if i+j<N:face(60,pt,grid[i+1,j],grid[i,j+1])
    if i+j<N-1:face(60,grid[i+1,j],grid[i+1,j+1],grid[i,j+1])
for i in range(1070):
    u,v=rng.random(),rng.random()
    if u+v>1:u,v=1-u,1-v
    x,y=ice(.035+.91*u,.026+.91*v)
    r=rng.uniform(.006,.018);a=rng.random()*pi
    ring=[(x+r*cos(a+k*pi/2),y+r*sin(a+k*pi/2),rng.uniform(1.169,1.183)) for k in range(4)]
    for j in range(4):face(59,ring[j-1],ring[j],(x+r*.2,y,1.183+r))
o=item('Equilateral salmon display')
old=o['mesh']
finish('Flush corner')
doc['meshes'][old]=doc['meshes'].pop()
o.clear();o.update(mesh=old,name='Fitted salmon display',extras=dict(bed=[A,C,B]))
group=item('Corner salmon heads')
group.pop('rotation');group.pop('translation')
places=[(1.938,7.338),(1.69,7.185),(1.431,7.025),(1.938,7.065),(1.70,6.908),(1.946,6.78)]
for idx,(x,y) in zip(group['children'],places):
    h=doc['nodes'][idx]
    h['translation']=gl((x,y,1.224))
    a,b,c,d=h['rotation']
    h['rotation']=[c,d,-a,-b]
    h['scale']=[.925*s for s in h['scale']]
# Prune discarded fixtures from the scene.
used=set(scene)|{c for o in doc['nodes'] for c in o.get('children',[])}
ids={k:i for i,k in enumerate(sorted(used))}
doc['nodes']=[doc['nodes'][k] for k in ids]
for o in doc['nodes']:
    if 'children' in o:o['children']=[ids[k] for k in o['children']]
scene[:]=[ids[k] for k in scene]
doc['buffers'][0]['byteLength']=len(blob)
meta=json.dumps(doc,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
meta+=b' '*(-len(meta)%4)
(base/'Seafood.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(blob),len(meta),b'JSON')
    +meta+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
