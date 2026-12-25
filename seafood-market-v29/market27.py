import json,struct,numpy as np,sys
from pathlib import Path
b=Path('../seafood-market-v26/Seafood.glb').read_bytes()
n=struct.unpack_from('<I',b,12)[0]
g=json.loads(b[20:20+n]);payload=bytearray(b[28+n:])
def arr(i):
 a=g['accessors'][i];v=g['bufferViews'][a['bufferView']];w={'VEC2':2,'VEC3':3,'SCALAR':1,'VEC4':4}[a['type']]
 assert not v.get('byteStride')
 return np.frombuffer(payload,{5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']],a['count']*w,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,w)
nodes={o['name']:o for o in g['nodes']}

import subprocess
scene=g['scenes'][0]['nodes']
def drop(name):
    scene.remove(g['nodes'].index(nodes[name]))
def shift(o,x,y):
    t=o.setdefault('translation',[0,0,0])
    t[0]+=x;t[2]-=y
def bm(i):
    a=g['accessors'][i];p=arr(i)
    a.update(min=p.min(0).tolist(),max=p.max(0).tolist())
def view(data):
    v=len(g['bufferViews'])
    g['bufferViews'].append(dict(buffer=0,byteOffset=len(payload),byteLength=len(data)))
    payload.extend(data);payload.extend(b'\0'*(-len(payload)%4))
    return v
# Camera at the entrance looks down shop -Y. Left in the reference is +X.
import re
for k,o in nodes.items():
    name=re.sub(r'\.\d{3}$','',k)
    if k in ['Island freezer.001','Chilled display.001','Cooling slots.001','Panel joints.001',
             'Plinth.001','Raised edge.001','Sliding lids.001','Island glass.002','Island glass.003',
             'Upper rail.004','Upper rail.005','Lower rail.004','Lower rail.005',
             'Glass divider.003','Glass divider.004','Glass divider.005'] or (name=='Wrapped stock' and k>='Wrapped stock.009'):
        drop(k)
    if name in ['Back panel','Bag dispenser','Bagged fish','Basket sides','Black front','Box liner',
      'Canopy','Chiller base','Chiller lip','Chiller strip','Clear wrap','End panel','Foam tray','Glass end',
      'Packing basket','Packing station side','Price label','Shelf','Shelf edge','Shelf light','Side glass',
      'Vent grille','Wrapped fish'] and (o.get('translation',[0,0,0])[0]<3.8 and abs(o.get('translation',[0,0,0])[2])<.65) or k in [
      'Bin.002','Bin lip.004','Bin lip.005','Ice bed.005','Ice chips.005','Ice surface.005',
      'Tray.005','Rim.020','Rim.021','Rim.022','Rim.023','Shellfish.001','Shellfish.002',
      'Slotted basket.012','Slotted basket.013']:
        shift(o,3.60,-1.125)
    if name in ['White pail','Wire handle','Pail contact'] and k in [name,name+'.001',name+'.002']:
        shift(o,3.60,-1.125)
# Turn the entire equilateral insert around. Its point faces the customer.
for k in ('Equilateral salmon display','Corner salmon heads'):
    nodes[k].update(rotation=[0,1,0,0],translation=[4.0625,0,-13.2375])
# After the turn, incline the cheeks back toward shoppers so the eyes stay visible.
for idx in nodes['Corner salmon heads']['children']:
    head=g['nodes'][idx]
    x,y,z,w=head['rotation']
    a=np.arctan2(y,w)
    c,s=np.cos(a),np.sin(a)
    v,t=np.sin(-.26),np.cos(-.26)
    head['rotation']=[c*v,s*t,-s*v,c*t]
nodes['Equilateral salmon display']['extras']['front']=[[1.9025,7.6375,1.203],[1.0625,6.7975,1.203]]
def segment(k,axis,mid,length,old):
    o=nodes[k];o['translation'][axis]=mid
    o.setdefault('scale',[1,1,1])[axis]*=length/old
segment('Splash guard.002',2,-3.84,5.20,4.36)
segment('Splash guard.005',0,4.2162,4.1124,3.2724)
segment('Splash guard.003',0,1.114, .308,1.20)
segment('Splash guard.004',2,-7.337,.606,1.20)
segment('Ice divider.002',0,1.33,.60,.852)
# Keep the last row of whole fish below the new green edge.
for p in g['meshes'][nodes['Market fish']['mesh']]['primitives']:
    i=p['attributes']['POSITION'];P=arr(i)
    mask=(P[:,0]<2.18)&(P[:,2]<-5.4)
    P[mask,2]= -5.34+(P[mask,2]+5.50)*.85
    bm(i)
del P
# Deterministic recessed mineral chips and cloudy ceramic, sixteen separate dies.
rng=np.random.default_rng(2726)
def noise(n,size):
    grid=rng.normal(size=(size,size))
    v=np.arange(n)*size/n;j=v.astype(int);f=v-j;f=f*f*(3-2*f)
    a=grid[:,j]*(1-f)+grid[:,(j+1)%size]*f
    return (a[j]*(1-f[:,None])+a[(j+1)%size]*f[:,None]).astype('f')
def rgb(a):return np.clip(a+.5,0,255).astype('uint8')
def texture(img,name):
    n=len(img)
    encoded=subprocess.check_output(['ffmpeg','-v','error','-f','rawvideo','-pixel_format','rgb24','-video_size',f'{n}x{n}','-i','-','-frames:v','1','-pix_fmt','yuvj444p','-c:v','mjpeg','-q:v','3','-f','image2pipe','-'],input=rgb(img).tobytes())
    t=len(g['textures']);g['textures'].append(dict(source=len(g['images']),sampler=0))
    g['images'].append(dict(bufferView=view(encoded),name=name,mimeType='image/jpeg'))
    return {'index':t}
N=320
ceramic=np.zeros((4*N,4*N,3),'f');normal=ceramic.copy()
for j in range(16):
    cloud=noise(N,4)*3.8+noise(N,12)*3.5+noise(N,37)*3.5
    stipple=noise(N,106)*.65+noise(N,207)*.65+noise(N,291)*.31
    pits=np.clip((-stipple-1.25)*1.45,0,1)
    sparkle=np.clip((stipple-1.2)*1.2,0,1)
    grit=rng.normal(size=(N,N))
    u=np.arange(N);d=np.minimum(u,N-1-u)
    edge=np.exp(-np.minimum(d[:,None],d[None,:])/10)*(9+noise(N,13)*4)
    dye=np.array([180,175,164])+rng.uniform(-4,4)*np.array([1,.45,-.65])+((j*7)%16-7.5)*1.65
    value=cloud+grit*5.6+stipple*6.4-pits*(39+3*(j%5))+sparkle*19-edge
    y,x=divmod(j,4);sl=np.s_[y*N:(y+1)*N,x*N:(x+1)*N]
    ceramic[sl]=dye+value[:,:,None]
    dy,dx=np.gradient(.085*stipple+.028*grit-.115*pits)
    normal[sl]=np.stack([128-126*dx,128+126*dy,255-61*(dx*dx+dy*dy)],axis=2)
def pbr(i):return g['materials'][i]['pbrMetallicRoughness']
pbr(97)['baseColorTexture']=texture(ceramic,'Unglazed porcelain · mineral aggregate')
g['materials'][97]['normalTexture']=dict(texture(normal,'Pitted porcelain'),scale=.78)
used=set()
for k,o in nodes.items():
    if not k.startswith('Shop floor') or o['mesh'] in used:continue
    used.add(o['mesh'])
    attributes=g['meshes'][o['mesh']]['primitives'][0]['attributes']
    P=arr(attributes['POSITION']).copy()
    U=arr(attributes['TEXCOORD_0']).copy()
    cells=np.floor(P[:,[0,2]]/.305).astype(int)
    dies={}
    for a,b in sorted(set(map(tuple,cells))):
        excluded={dies.get((a-1,b)),dies.get((a,b-1))}
        j=rng.choice([i for i in range(16) if i not in excluded]);dies[a,b]=j
        mask=(cells[:,0]==a)&(cells[:,1]==b)
        local=P[mask][:,[0,2]]/.305-[a+.5,b+.5]
        P[mask,0]+=.0018*np.sign(local[:,0]);P[mask,2]+=.0018*np.sign(local[:,1])
        if rng.integers(2):local=local[:,::-1]
        U[mask]=(local*rng.choice([-1,1],2)*.97+.5+[j%4,j//4])/4
    arr(attributes['TEXCOORD_0'])[:]=U;arr(attributes['POSITION'])[:]=P
    for key in ['POSITION','TEXCOORD_0']:bm(attributes[key])
    print(k,len(dies),'tiles',len(set(dies.values())),'dies')
# Material response. Keep glass, fish and water shinier than the shop fittings.
for i,r in {20:.89,21:.28,22:.54,23:.62,26:.51,28:.55,29:.61,30:.65,31:.25,32:.44,33:.32,34:.42,36:.54,37:.59,38:.65,39:.91,40:.34,41:.53,42:.67,46:.59,48:.59,50:.53,51:.83,52:.95,53:.68,54:.68,55:.39,57:.56,58:.48,59:.32,60:.42,61:.56,62:.34,66:.64,70:.34,71:.54,74:.79,91:.64,92:.86,95:.88,97:.93,98:.52,101:.54,104:.81,107:.55,108:.47}.items():
    pbr(i)['roughnessFactor']=r
for i in [31,37,40,45,48,57,59,60,65,71,96,99,104,105,106]:pbr(i)['metallicFactor']=0
pbr(104)['baseColorFactor']=[.084,.08,.073,.115]
for i in [22,36,101]:pbr(i)['metallicFactor']=.63
# Scuffs in baked enamel, moulded plastic and kraft board.
n=512
fine=rng.normal(0,1,(n,n)); cloudy=noise(n,9)*4+noise(n,38)*3
for group,pattern,title in [
    ([23,27,34,35,46],231+cloudy*1.6+fine*7+noise(n,149)*5+rng.normal(0,3,(n,1)),'Scuffed painted metal'),
    ([26,30,38,41,50,71,98,107,108],242+cloudy+fine*3-13*np.maximum(0,noise(n,74)-1.32),'Injection moulded polymer'),
    ([39],236+cloudy+fine*10+5*np.sin(np.arange(n)*.73),'Kraft fibres')]:
    surface=texture(np.repeat(pattern[:,:,None],3,axis=2),title)
    for i in group:pbr(i)['baseColorTexture']=surface
    for mesh in g['meshes']:
        for p in mesh['primitives']:
            a=p['attributes']
            if p['material'] not in group or 'TEXCOORD_0' in a:continue
            P=arr(a['POSITION']).copy();N=arr(a['NORMAL']).copy()
            face=np.argmax(abs(N),axis=1);u=np.zeros((len(P),2),dtype='<f4')
            for axis,axes in enumerate([[2,1],[0,2],[0,1]]):u[face==axis]=P[face==axis][:,axes]*1.75
            a['TEXCOORD_0']=len(g['accessors'])
            g['accessors'].append(dict(bufferView=view(u.tobytes()),componentType=5126,type='VEC2',count=len(u)))
# Omit retired cabinet nodes from the file, not just its scene graph.
dead=set(range(len(g['nodes'])))-set(scene)-{c for node in g['nodes'] for c in node.get('children',[])}
assert len(dead)==25,len(dead)
remap={old:new for new,old in enumerate(i for i in range(len(g['nodes'])) if i not in dead)}
g['nodes']=[g['nodes'][i] for i in remap]
for node in g['nodes']:
    if 'children' in node:node['children']=[remap[i] for i in node['children']]
scene[:]=[remap[i] for i in scene]
g['buffers'][0]['byteLength']=len(payload)
meta=json.dumps(g,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
meta+=b' '*(-len(meta)%4)
Path('Seafood.glb').write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(payload),len(meta),b'JSON')+meta+struct.pack('<I4s',len(payload),b'BIN\0')+payload)
