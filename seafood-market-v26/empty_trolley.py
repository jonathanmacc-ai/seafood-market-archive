"""Extract the empty v23 chassis. Keep all positions, normals and indices verbatim."""
from pathlib import Path
import json, math, random, struct, zlib

base=Path(__file__).resolve().parent
raw=(base.parent/'seafood-market-v23'/'Trolley.glb').read_bytes()
n=struct.unpack_from('<I',raw,12)[0]
src=json.loads(raw[20:20+n])
payload=raw[28+n:]
# NumPy is also bundled with the Blender 5.2 Python runtime.
import numpy as np
rng=np.random.default_rng(2311)

def png(rgb):
    H,W=rgb.shape[:2]
    pixels=np.clip(rgb+.5,0,255).astype('u1').reshape(H,-1)
    data=np.pad(pixels,((0,0),(1,0))).tobytes()
    def chunk(tag,b):
        return struct.pack('>I',len(b))+tag+b+struct.pack('>I',zlib.crc32(tag+b))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',W,H,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data,8))+chunk(b'IEND',b'')

def ramp(t):return np.clip(t,0,1)
def mix(a,b,t):
    t=t[...,None]
    return a*(1-t)+b*t

def noise(w,h,sx,sy):
    x=np.arange(w)/sx;y=np.arange(h)[:,None]/sy
    i=x.astype(int);j=y.astype(int)
    u=x-i;v=y-j
    u=u*u*(3-2*u);v=v*v*(3-2*v)
    f=rng.normal(size=(j.max()+2,i.max()+2))
    return ((1-u)*f[j,i]+u*f[j,i+1])*(1-v)+((1-u)*f[j+1,i]+u*f[j+1,i+1])*v

def steel(P):
    # Each welded tube gets a dedicated strip. Locate welds and feet using
    # actual distances measured along its centreline, including the bends.
    tex=np.zeros((1024,1024,3))
    uvs=np.zeros((len(P),2),dtype='<f4')
    offset=0
    for row,count in enumerate([20,2,2,20,2,2]+[2]*43+[38,2]):
        size=12*(count+2)
        tube=P[offset:offset+size]
        rings=np.concatenate([tube[:24:2],tube[24:-24],tube[-24::2]]).reshape(-1,12,3)
        centres=rings.mean(1)
        axis=rings[:,0]-centres
        radius=np.linalg.norm(axis,axis=1)
        assert np.max(np.abs(radius-radius.mean()))<.00001
        arc=np.r_[0,np.linalg.norm(np.diff(centres,axis=0),axis=1).cumsum()]
        L=arc[-1]
        # Mirror the far side to avoid splitting the original welded mesh.
        reps=[24]+[12]*(count-2)+[24]
        phase=1.84 if row in (0,3,49) else 2.50 if row==50 else .62
        strip=np.cos(np.arange(12)*np.pi/6+phase)
        uvs[offset:offset+size,0]=(6+1012*np.repeat(arc/L,reps))/1024
        uvs[offset:offset+size,1]=(20*row+10+6*np.concatenate(
            [np.repeat(strip,2),np.tile(strip,count-2),np.repeat(strip,2)]))/1024
        offset+=size
        w,h=1024,20
        t=np.clip((np.arange(w)+.5-6)/1012,0,1)*L
        x,y,z=[np.interp(t,arc,col) for col in centres.T]
        v=(np.arange(h)[:,None]-9.5)/6
        mm=1.012/L
        patch=noise(w,h,49*mm,5)
        mid=noise(w,h,13*mm,2.8)
        fine=noise(w,h,3*mm,1.7)
        dust=rng.normal(size=(h,w))
        line=noise(w,h,23*mm,.82)
        variation=.5*mid+.32*fine+.14*dust
        end=np.exp(-np.minimum(t,L-t)/.034)
        joint=np.maximum(end,np.exp(-np.abs(y-.162)/.028))
        low=ramp((.46-y)/.30)
        if 18<=row<49:
            for crossbar in [.326,.083,-.18,-.436]:
                joint=np.maximum(joint,.56*np.exp(-np.abs(z-crossbar)/.019))
        # Shared drip locations across neighboring slats; each patch has
        # a broken chalky tide mark and residual brown staining inside.
        spill=np.zeros((h,w))
        for X,Z,A,B in [(-.14,.24,.138,.078),(.085,-.328,.128,.105),(-.057,-.111,.081,.046),(-.227,-.385,.046,.077),(.186,.374,.079,.1)]:
            r=np.hypot((x-X)/A,(z-Z)/B)
            spill=np.maximum(spill,ramp(2.15-1.41*r))
        grip=row>=49
        tone=96+8*patch+6*mid+7*line+5*dust+17*low
        color=tone[...,None]*np.array([1,.77,.65])
        if grip:
            # Silver where hands rub the handle, darker at the sockets.
            rub=ramp((y-.77)*5.4)+.18*patch
            color=mix(color,[193,180,164],ramp(rub)*.86)
        dirt=patch*.35+variation*.59+joint*1.32+low*.41+spill*.37
        if grip:dirt-=.27
        color=mix(color,[43,31,24],ramp((dirt-.43)*1.29)*.82)
        oxid=ramp((.68*mid+.35*fine+joint+low*.36-.98)*1.7)
        color=mix(color,[151,76,42],oxid*.48)
        crust=spill*.92+low*.28+.23*patch+.45*variation+.31*joint
        if grip:crust-=.25
        rim=ramp(1-np.abs(crust-1.01)*7)
        color=mix(color,[194,176,143],ramp(crust-.78)*.64+rim*.43)
        wear=ramp((line*.68+variation-.98)*2.1)
        color=mix(color,[191,163,132] if not grip else [221,210,199],wear*.67)
        pits=ramp((dust+fine*.44-1.67)*1.6)
        color=mix(color,[33,25,20],pits*.78)
        tex[20*row:20*row+20]=color+3*dust[...,None]
    assert offset==len(P)
    tex[1020:]=tex[1019]
    return uvs,png(tex)

def caster(P,rubber):
    # Separate islands for each end of the cart and both upper sockets.
    x,y,z=P.T
    iz=np.where(z>0,.411,-.512)
    ix=np.sign(x)*.235
    u=.5+(z-iz-.42*(x-ix))/.21
    v=np.where(y>.50,(.8-y)/.18,(.20-y)/.24)
    uv=np.column_stack(((ramp(u)+(x>0))/2,(ramp(v)+(z>0)+2*(y>.5))/4))
    w,h=256,512
    blob=noise(w,h,23,33); speck=noise(w,h,4,6)
    grain=rng.standard_normal((h,w))
    dirt=blob*.43+speck*.37+grain*.2
    if rubber:
        tone=37+5*grain+3*speck
        color=mix(tone[...,None]*np.array([1,.93,.86]),[133,111,87],ramp((dirt-.52)*1.36)*.78)
    else:
        tone=164+13*blob+11*grain
        color=mix(tone[...,None]*np.array([1,.94,.86]),[63,43,30],ramp(dirt+.48))
        color=mix(color,[145,78,37],ramp((speck+.48*grain-1)*1.7)*.74)
    return uv.astype('<f4'),png(color)

dest=bytearray()
views=[];accs=[];materials=[];prims=[]
def view(data,target=0):
    v=dict(buffer=0,byteOffset=len(dest),byteLength=len(data))
    if target:v['target']=target
    views.append(v)
    dest.extend(data);dest.extend(b'\0'*(-len(dest)%4))
    return len(views)-1
def source(i):
    a=src['accessors'][i];v=src['bufferViews'][a['bufferView']]
    assert not a.get('byteOffset') and not v.get('byteStride')
    off=v.get('byteOffset',0)
    return payload[off:off+v['byteLength']]
def add(i,uv=None):
    a=src['accessors'][i].copy()
    a['bufferView']=view(source(i) if uv is None else uv,34963 if a['type']=='SCALAR' else 34962)
    if uv is not None:
        for key in ('min','max'):a.pop(key,None)
    accs.append(a)
    return len(accs)-1
images=[]
names=['Aged tubular steel','Caster hardware','Black wheel tread']
for name in names:
    p,=[p for p in src['meshes'][0]['primitives'] if src['materials'][p['material']]['name']==name]
    mat=src['materials'][p['material']]
    at=p['attributes']
    P=np.frombuffer(source(at['POSITION']),dtype='<f4').reshape(-1,3)
    i=len(materials)
    coords,img=steel(P) if i==0 else caster(P,i==2)
    uv=coords.tobytes()
    props=mat['pbrMetallicRoughness']
    props.pop('baseColorFactor',None)
    props.update(baseColorTexture={'index':i},metallicFactor=[.43,.59,.025][i],roughnessFactor=[.48,.46,.76][i])
    images.append(dict(bufferView=view(img),mimeType='image/png',name=name+' patina'))
    data={k:add(i,uv if k=='TEXCOORD_0' else None) for k,i in at.items()}
    prims.append(dict(attributes=data,indices=add(p['indices']),material=len(materials)))
    materials.append(mat)
    print(name,accs[data['POSITION']]['count'],'vertices')

doc=dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],
         nodes=[dict(mesh=0,name='Empty two-tier trolley')],meshes=[dict(primitives=prims)],
         images=images,
         textures=[dict(source=i,sampler=0) for i in range(3)],samplers=[dict(wrapS=33071,wrapT=33071)],
         materials=materials,buffers=[dict(byteLength=len(dest))],bufferViews=views,accessors=accs)
meta=json.dumps(doc,separators=(',',':')).encode()
meta+=b' '*(-len(meta)%4)
out=struct.pack('<4sIII4s',b'glTF',2,len(meta)+28+len(dest),len(meta),b'JSON')+meta+struct.pack('<I4s',len(dest),b'BIN\0')+dest
assert len(out)<5200000
(base/'Trolley.glb').write_bytes(out)
print('Empty trolley',len(out),'bytes')
