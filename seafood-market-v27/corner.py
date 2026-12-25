"""Build the v22 equilateral display from the v21 market. Metres, shop x/depth/up."""
from pathlib import Path
import json,struct,random,math
from math import cos,sin,pi,sqrt,hypot
base=Path(__file__).resolve().parent
src=(base.parent/'seafood-market-v21'/'Seafood.glb').read_bytes()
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
L=.84; W=L*sqrt(2); H=W*sqrt(3)/2
def tray(p):
    s,d,h=p
    return (2.16+L/2+(s-d)/sqrt(2),6.44-L/2+(s+d)/sqrt(2),h)
convert=tray
A,B,C=(-W/2,0),(W/2,0),(0,H)
assert all(abs(math.dist(a,b)-W)<1e-9 for a,b in ((A,B),(B,C),(C,A)))
# Stop the old transparent guard at either end of the new diagonal.
for name,axis,mid,old,new in [('Splash guard.002',2,-3.42,5.76,4.36),('Splash guard.005',0,4.6362,4.1548,3.2724)]:
    o=item(name);o['translation'][axis]=mid
    o.setdefault('scale',[1,1,1])[axis]*=new/old
def prism(outline,h1,h2,m):
    low=[(*p,h1) for p in outline];up=[(*p,h2) for p in outline]
    face(m,*low[::-1]);face(m,*up)
    for j in range(len(low)):
        k=(j+1)%len(low)
        face(m,low[j],low[k],up[k],up[j],uv=lambda p:(p[0]+.4*p[1],p[2]*2))
def beam(a,b,w,z,t,m):
    dx,dy=norm(sub(b,a));x,y=-dy*w/2,dx*w/2
    prism([(a[0]-x,a[1]-y),(b[0]-x,b[1]-y),(b[0]+x,b[1]+y),(a[0]+x,a[1]+y)],z,t,m)
# Corner cabinet, recessed plinth, steel lips, black gasket and a clear splash screen.
def wedge(d):return [(-W/2+d,d),(W/2-d,d),(0,W/2)]
prism(wedge(.066),.046,.15,23)
prism(wedge(.033),.145,.938,37)
beam((-W/2+.032,.031),(W/2-.032,.031),.008,.19,.84,67)
for h in [.152,.846,.897]:beam((-W/2+.024,.025),(W/2-.024,.025),.026,h,h+.024,36)
for s in [-1,1]:
    u=s*(W/2-.043)
    beam((u,.021),(u,.075),.033,.145,.925,36)
prism(wedge(0),.922,1.145,36)
beam(A,B,.021,.987,1.039,23)
beam(A,B,.026,1.042,1.106,36)
beam(A,B,.012,1.106,1.203,40)
beam(A,B,.012,1.201,1.205,33)
prism([A,B,C],1.144,1.188,60)
for a,b in [(A,C),(C,B)]:
    beam(a,b,.013,1.158,1.244,107)
    beam(a,b,.017,1.242,1.249,108)
# Return the existing low steel bumper along the corner.
for i in range(18):
    def rim(x,j):
        t=j*pi/9
        return (x,-.092+.044*cos(t),.18+.044*sin(t))
    face(70,rim(-.550,i),rim(-.550,i+1),rim(.550,i+1),rim(.550,i),
         uv=lambda p:(p[0]+.56,p[2]*8))
# Butt the two intersecting green boards against the insert.
o=item('Ice divider.002')
o['scale']=[.852/1.1,1,1];o['translation'][0]=1.456
o=item('綠色膠隔板')
o['scale'][2]=.955;o['translation'][2]-=.045*8.10
# Irregular granular ice, with the same crushed ice surface and chips as the cases.
N=38
grid={}
for j in range(N+1):
    for i in range(N-j+1):
        s=W*((i+j/2)/N-.5);d=H*j/N
        grid[i,j]=(s,d,1.189+rng.uniform(.002,.019))
for (i,j),pt in grid.items():
    if i+j<N:face(60,pt,grid[i+1,j],grid[i,j+1])
    if i+j<N-1:face(60,grid[i+1,j],grid[i+1,j+1],grid[i,j+1])
for i in range(1240):
    u,v=rng.random(),rng.random()
    if u+v>1:u,v=1-u,1-v
    s=W*(u+v/2-.5)*.953;d=.015+H*v*.95
    sz=rng.uniform(.006,.019);a=rng.random()*pi
    ring=[(s+sz*cos(a+k*pi/2),d+sz*sin(a+k*pi/2),1.2+rng.uniform(-.008,.006)) for k in range(4)]
    tip=(s+sz*.2,d,1.204+sz)
    for k in range(4):face(59,ring[k-1],ring[k],tip)
root(mesh=finish('Ice bridge'),name='Equilateral salmon display',extras=dict(sideMetres=W,front=[tray((*p,1.203)) for p in (A,B)]))

# Side-up Atlantic salmon heads. A narrow snout widens into the cheek and collar.
convert=lambda p:p
profile=[(-.123,.004,.010,.007),(-.117,.002,.019,.014),(-.101,-.003,.023,.024),
    (-.076,-.002,.034,.035),(-.045,.001,.052,.047),(-.017,.002,.068,.053),
    (.019,.001,.078,.059),(.056,.0,.083,.062),(.080,.0,.082,.061),(.098,.0,.083,.060),
    (.112,0,.08,.059),(.119,0,.078,.057)]
def section(x):
    for (a,*l),(b,*r) in zip(profile,profile[1:]):
        if x<=b:return tuple(v+(w-v)*(x-a)/(b-a) for v,w in zip(l,r))
    return profile[-1][1:]
def skin(x,a):
    y,r,t=section(x)
    return (x,y+r*cos(a),t*sin(a))
def sn(x,a):
    return norm(cross(sub(skin(x,a+.001),skin(x,a-.001)),sub(skin(x+.001,a),skin(x-.001,a))))
def surface(x,y,h=0):
    c,r,t=section(x)
    return (x,y,t*sqrt(max(0,1-((y-c)/r)**2))+h)
def flank(p):return (.5+p[0]*3.85,.48-p[1]*4+p[2]*2)
M=32
for i,((x,*_),(X,*_)) in enumerate(zip(profile,profile[1:])):
    for k in range(M):
        a,b=k*2*pi/M,(k+1)*2*pi/M
        f=cos((a+b)/2)
        mat=1 if f>.84 else 0 if f>.36 else 69 if f>.09 else 68 if f>-.73 else 30
        if i==10:mat=2
        params=[(x,a),(x,b),(X,b),(X,a)]
        face(mat,*(skin(*p) for p in params),ns=[sn(*p) for p in params],uv=flank)
for k in range(M):
    a,b=k*2*pi/M,(k+1)*2*pi/M
    face(1,(-.123,.004,0),skin(-.123,b),skin(-.123,a))
    def cut(r,t):return (.119,.078*r*cos(t),.057*r*sin(t))
    def meat(p):return (.5+5*p[1],.5+7*p[2])
    for r,R,m in [(.13,.25,43),(.25,.91,4),(.91,1,30)]:
        face(m,cut(r,a),cut(R,a),cut(R,b),cut(r,b),uv=meat)
    face(30,cut(0,0),cut(.13,a),cut(.13,b))
# Iridescent gill edge, jaw and mouth follow the curved cheek.
def stripe(points,w,m,z):
    edges=[]
    for i,(x,y) in enumerate(points):
        dx,dy=norm(sub(points[min(i+1,len(points)-1)],points[max(0,i-1)]))
        q=w*(.19+.81*sin(pi*i/(len(points)-1))**.55)
        edges.append((surface(x+dy*q,y-dx*q,z),surface(x-dy*q,y+dx*q,z)))
    for (a,b),(c,d) in zip(edges,edges[1:]):face(m,a,c,d,b,uv=flank)
ts=[i/20 for i in range(21)]
stripe([(.022+.061*sin(t*pi*.96),.059-.123*t) for t in ts],.005,1,.0018)
stripe([(.017+.060*sin(t*pi*.96),.059-.122*t) for t in ts],.0028,30,.0023)
stripe([(.001+.049*sin(t*pi),.035-.094*t) for t in ts],.002,46,.002)
stripe([(-.122+.113*t,-.006-.023*t-.006*sin(pi*t)) for t in ts],.0033,23,.0016)
stripe([(-.117+.106*t,-.012-.024*t-.006*sin(pi*t)) for t in ts],.0025,30,.0023)
def oval(x,y,rx,ry,levels,n):
    def loop(t,z,a):return surface(x+t*rx*cos(a),y+t*ry*sin(a),z)
    for k in range(n):
        a,b=k*2*pi/n,(k+1)*2*pi/n
        for (r,h,_),(R,H,m) in zip(levels,levels[1:]):
            if r:face(m,loop(r,h,a),loop(R,H,a),loop(R,H,b),loop(r,h,b))
            else:face(m,loop(r,h,a),loop(R,H,a),loop(R,H,b))
oval(-.047,.008,.019,.018,[(0,.009,0),(.48,.007,23),(.66,.006,41),(.82,.0045,30),(1,.002,1)],20)
oval(-.051,.012,.003,.003,[(0,.011,0),(1,.01,30)],8)
oval(-.091,.012,.004,.002,[(0,.002,0),(1,.001,23)],8)
for k in range(18):
    x=rng.uniform(-.023,.099);y=section(x)[1]*rng.uniform(.32,.83)
    oval(x,y,rng.uniform(.001,.003),.0015,[(0,.0025,0),(1,.002,23)],5)
mesh=finish('Salmon collar and head')
def pose(x,y,z,a,scale):
    c,s=cos(a/2),sin(a/2)
    v,w=sin(.174),cos(.174)
    return dict(mesh=mesh,translation=gl((x,y,z)),rotation=[c*v,s*w,-s*v,c*w],scale=[scale]*3)
heads=[]
for row,(count,d,pitch) in enumerate([(3,.169,.286),(2,.390,.262),(1,.619,0)]):
    for i in range(count):
        s=(i-(count-1)*.5)*pitch
        angle=pi/4-.25+s*.23+rng.uniform(-.042,.042)
        k=rng.uniform(.925,1.02)
        p=tray((s,d,1.247+rng.uniform(-.003,.004)))
        heads.append(append('nodes',dict(name='Salmon on corner '+str(len(heads)+1),**pose(*p,angle,k))))
root(name='Corner salmon heads',children=heads)
# Match the adjacent salmon bay, maintaining the six selectable portions and their pivots.
group=item('01 · 三文魚頭')
for j,idx in enumerate(group['children']):
    node=doc['nodes'][idx]
    node.update(pose((j%2-.5)*.183,-.261+.252*(j//2),.048,-pi/2+.045*(j-2),.91))
doc['buffers'][0]['byteLength']=len(blob)
meta=json.dumps(doc,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
meta+=b' '*(-len(meta)%4)
(base/'Seafood.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(blob),len(meta),b'JSON')
    +meta+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
print('Triangle',W,H,'front',tray((*A,1.203)),tray((*B,1.203)))
