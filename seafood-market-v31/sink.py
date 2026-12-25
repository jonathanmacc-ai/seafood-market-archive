"""Add the twin wash station to the v29 layout."""
from pathlib import Path
import json,struct,random,math
from math import cos,sin,pi,sqrt,hypot
base=Path(__file__).resolve().parent
src=(base.parent/'seafood-market-v29'/'Seafood.glb').read_bytes()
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
def box(x1,x2,y1,y2,z1,z2,m):
    prism([(x1,y1),(x2,y1),(x2,y2),(x1,y2)],z1,z2,m)
def tube(ps,r,m,n=14):
    a=(0,1,0)
    for i,p in enumerate(ps):
        t=norm(sub(ps[min(len(ps)-1,i+1)],ps[max(0,i-1)]))
        if abs(sum(x*y for x,y in zip(t,a)))>.999:a=(1,0,0)
        b=norm(cross(t,a));a=cross(b,t)
        ns=[tuple(u*cos(j*2*pi/n)+v*sin(j*2*pi/n) for u,v in zip(a,b)) for j in range(n)]
        ring=[tuple(x+r*y for x,y in zip(p,v)) for v in ns]
        if i:
            for j in range(n):
                face(m,last[j-1],last[j],ring[j],ring[j-1],ns=[prev[j-1],prev[j],ns[j],ns[j-1]])
        else:face(m,*ring[::-1])
        last,prev=ring,ns
    face(m,*ring)
def pipe(a,b,r,m):tube([a,b],r,m)
# Tile courses match the existing 450 by 150 mm wall.
box(-1.216,-.814,6.105,6.22,0,3,52)
for i in range(20):
    z=.15*i
    mat=29 if i in [11,12,13] else 28
    box(-.814,-.805,6.106,6.219,z+.0015,z+.1485,mat)
    for a in [6.095,6.22]:
        box(-1.206,-.806,a,a+.01,z+.0015,z+.1485,mat)
root(mesh=finish('Tiled divider'),name='Tiled divider')
# Two formed stainless bowls. Rolled upper lips, recessed rounded corners and basket drains.
def rim(y,w,d,r,z):
    return [(-.853+sx*(w-r)+r*cos(a),y+sy*(d-r)+r*sin(a),z)
        for k,(sx,sy) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)])
        for a in [(k+j/6)*pi/2 for j in range(7)]]
for y in (6.505,7.045):
    rows=[rim(y,*s) for s in [(.251,.228,.054,.621),(.301,.263,.036,.897),(.309,.27,.032,.909),(.307,.27,.032,.927),(.299,.27,.03,.934),(.269,.235,.043,.934),(.26,.226,.047,.927),(.245,.215,.052,.68),(.235,.205,.064,.655),(.21,.18,.068,.647)]]
    face(46,*rows[0][::-1])
    for k,(a,b) in enumerate(zip(rows,rows[1:])):
        for j in range(len(a)):face(33 if k in (1,3,5,8) else 22,a[j-1],a[j],b[j],b[j-1],uv=lambda p:(p[0]*1.8+p[1],p[2]+p[1]*.14))
    face(22,*rows[-1])
    for z,r,m in [(.65,.046,33),(.652,.033,23),(.654,.024,46)]:
        pipe((-.89,y,.646),(-.89,y,z),r,m)
    for i in range(8):
        x,b=-.89+.015*cos(i*pi/4),y+.015*sin(i*pi/4)
        pipe((x,b,.654),(x,b,.655),.0036,51)
    for z,r,m in [(.61,.045,46),(.55,.026,33),(.51,.035,23),(.36,.023,23)]:
        pipe((-.89,y,z),(-.89,y,z+.07 if z>.37 else .52),r,m)
box(-1.195,-1.151,6.235,7.315,.88,1.119,22)
box(-1.196,-1.135,6.232,7.318,1.11,1.123,33)
box(-1.152,-.548,6.76,6.79,.902,.935,22)
box(-.561,-.544,6.239,7.311,.865,.913,22)
box(-.55,-.538,6.233,7.317,.913,.927,33)
for x in [-1.072,-.61]:
    for y in [6.295,7.255]:
        pipe((x,y,.018),(x,y,.72),.024,22)
        pipe((x,y,.002),(x,y,.045),.036,46)
        pipe((x,y,.542),(x,y,.625),.03,33)
    pipe((x,6.3,.17),(x,7.25,.17),.013,46)
tube([(-.89,6.2,.36),(-.89,6.32,.36),(-.89,6.35,.30),(-.89,6.38,.29),(-.89,6.41,.30),(-.89,6.44,.36),(-.89,7.045,.36),(-.89,7.045,.45)],.026,23)
for y in [6.305,6.505,7.045]:pipe((-.89,y,.34),(-.89,y,.39),.033,23)
# Deck mixer and bent spout.
pipe((-1.121,6.671,.977),(-1.121,6.879,.977),.022,33)
for y,m in [(6.68,26),(6.87,37)]:
    pipe((-1.121,y,.927),(-1.121,y,1.034),.024,33)
    box(-1.134,-1.04,y-.012,y+.012,1.026,1.044,33)
    pipe((-1.115,y,1.044),(-1.115,y,1.046),.008,m)
tube([(-1.121,6.775,.968)]+[(-1.061-.06*cos(i*pi/16),6.775,1.18+.06*sin(i*pi/16)) for i in range(9)]+[(-.9+.045*sin(i*pi/16),6.775,1.195+.045*cos(i*pi/16)) for i in range(9)],.013,33)
pipe((-.855,6.775,1.166),(-.855,6.775,1.202),.018,46)
root(mesh=finish('Twin wash basin'),name='Twin wash basin')
# Return the mop to the tank end and recess the service corridor behind the tank.
for o in doc['nodes']:
    if o['name'].split('.')[0] in ('Mop','Mop bucket','Mop strands'):
        t=o.setdefault('translation',[0,0,0]);t[0]+=.94;t[2]-=.89
    if o['name'] in ('Storage door','Alarm'):
        o['translation'][2]-=1.65
for name,x0,x1,original in [('Rear wall',-1.22,4.99,8.4),('Rinse wall',2.5,4.99,3.70),('Rear storage wall',4.99,8.4,2.27)]:
    o=item(name);o['translation'][0]=(x0+x1)/2;o['scale']=[(x1-x0)/original,1,1]
item('Rear storage wall')['translation'][2]-=1.65
for o in doc['nodes']:
    if o['name'].split('.')[0]=='back wall':
        o['scale'][0]=(4.99+1.22)/8.548
    if o['name'].split('.')[0]=='Steel seam' and o['translation'][0]>4.97:o['translation'][0]=4.97
box(4.88,4.99,9.58,11.18,0,3.04,66)
root(mesh=finish('Rear return'),name='Rear return')
box(8.4,8.54,9.60,11.18,0,3.04,66)
root(mesh=finish('Right return'),name='Right return')
# Stainless scale hangers. One continuous load path with the upright outside the bowl.
for i,(x,y,dx,dy) in enumerate([(1.6,4.69,1,0),(3.3772,7.15,0,-1)]):
    def at(d,h):return x+dx*d,y+dy*d,h
    pipe(at(0,1.738),at(0,1.784),.023,46)
    pipe(at(0,1.728),at(0,1.751),.017,33)
    r=.036
    path=[at(0,1.747),at(0,1.731)]
    for cx,cz,angle in [(r,1.731,pi),(.245-r,1.659,pi/2),(.245-r,1.319,0)]:
        for j in range(1 if angle==pi else 0,11):
            a=angle+(1 if angle==pi else -1)*pi*j/20
            path.append(at(cx+r*cos(a),cz+r*sin(a)))
    path.append(at(-.105,1.283))
    tube(path,.0105,33,16)
    pipe(at(0,1.275),at(0,1.313),.034,46)
    pipe(at(0,1.303),at(0,1.315),.075,33)
    pipe(at(.245,1.609),at(.245,1.638),.012,46)
    name='Scale arm'+('.001' if i else '')
    node=item(name)
    node.pop('translation',None);node.pop('scale',None)
    node['mesh']=finish(name)
# Keep the old work wall width of the courses where possible.
doc['buffers'][0]['byteLength']=len(blob)
meta=json.dumps(doc,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
meta+=b' '*(-len(meta)%4)
(base/'Seafood.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(blob),len(meta),b'JSON')
    +meta+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
