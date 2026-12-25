"""Extract the empty v22 chassis. Keep all positions, normals and indices verbatim."""
from pathlib import Path
import json, math, random, struct, zlib

base=Path(__file__).resolve().parent
raw=(base.parent/'seafood-market-v22'/'Trolley.glb').read_bytes()
n=struct.unpack_from('<I',raw,12)[0]
src=json.loads(raw[20:20+n])
payload=raw[28+n:]
# Reference sRGB percentiles measured on the OBJ, with saturated basket pixels excluded.
palette=[
 [(36,23,15),(43,30,21),(70,49,35),(85,66,49),(98,78,63),(107,87,71)],
 [(32,24,19),(51,37,30),(63,48,39),(91,72,59),(134,108,90),(155,127,106)],
 [(40,28,21),(51,37,30),(58,45,36),(69,56,46),(124,101,81),(191,157,122)],
 [(52,39,30),(66,53,44),(93,80,72),(150,139,131),(193,184,175),(215,207,199)]]
# Tile the wear along each tube. Favor midtones because scene lights supply shading.
def finish():
    rng=random.Random(17023)
    def field(w,h):
        cells=[rng.uniform(-1,1) for _ in range(w*h)]
        def sample(x,y):
            u=x*w/512;v=y*h/128
            a,b=int(u),int(v);s,t=u-a,v-b
            i=a+w*b;j=(a+1)%w+w*b
            return ((1-s)*cells[i]+s*cells[j])*(1-t)+((1-s)*cells[(i+w)%(w*h)]+s*cells[(j+w)%(w*h)])*t
        return sample
    data=bytearray()
    for band,p in enumerate(palette):
        broad,grain,fine=field(19,5),field(89,20),field(31,90)
        for y in range(128):
            data.append(0)
            for x in range(512):
                noise=grain(x,y)
                tone=(2.62 if band!=3 else 3.13)+.71*broad(x,y)+.53*noise+.35*fine(x,y)+rng.uniform(-.18,.18)
                if noise>.70 and rng.random()>.53:tone+=1.2
                tone=max(0,min(4.999,tone))
                k=int(tone)
                for a,b in zip(p[k],p[k+1]):
                    data.append(round(a+(b-a)*(tone-k)))
    def chunk(tag,b):
        return struct.pack('>I',len(b))+tag+b+struct.pack('>I',zlib.crc32(tag+b))
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',512,512,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(data,9))+chunk(b'IEND',b'')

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
def steel_uv(positions):
    for x,y,z in struct.iter_unpack('<fff',positions):
        if y>.776 or (y>.70 and z>.425):band,t=3,x+.64*y+.39*z
        elif y>.68:band,t=2,z+.56*x
        elif y<.215:band,t=1,z+.69*x
        else:band,t=0,y+.46*x
        # Periodic U, padded V within each of four strips.
        yield struct.pack('<ff',t*2.6,(band+.5+.415*math.sin(44*x+25*y-26*z))*.25)
names=['Aged tubular steel','Caster hardware','Black wheel tread']
for name in names:
    p,=[p for p in src['meshes'][0]['primitives'] if src['materials'][p['material']]['name']==name]
    mat=src['materials'][p['material']]
    at=p['attributes']
    uv=None
    if name==names[0]:
        uv=b''.join(steel_uv(source(at['POSITION'])))
        props=mat['pbrMetallicRoughness']
        props.pop('baseColorFactor')
        props.update(baseColorTexture={'index':0},metallicFactor=.47,roughnessFactor=.405)
    data={k:add(i,uv if k=='TEXCOORD_0' else None) for k,i in at.items()}
    prims.append(dict(attributes=data,indices=add(p['indices']),material=len(materials)))
    materials.append(mat)
    print(name,accs[data['POSITION']]['count'],'vertices')
image=view(finish())
doc=dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],
         nodes=[dict(mesh=0,name='Empty two-tier trolley')],meshes=[dict(primitives=prims)],
         images=[dict(bufferView=image,mimeType='image/png',name='Worn steel')],
         textures=[dict(source=0,sampler=0)],samplers=[dict(wrapS=10497,wrapT=33071)],
         materials=materials,buffers=[dict(byteLength=len(dest))],bufferViews=views,accessors=accs)
meta=json.dumps(doc,separators=(',',':')).encode()
meta+=b' '*(-len(meta)%4)
out=struct.pack('<4sIII4s',b'glTF',2,len(meta)+28+len(dest),len(meta),b'JSON')+meta+struct.pack('<I4s',len(dest),b'BIN\0')+dest
assert len(out)<1500000
(base/'Trolley.glb').write_bytes(out)
print('Empty trolley',len(out),'bytes')
