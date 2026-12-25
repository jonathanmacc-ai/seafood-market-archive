"""Rebuild just the wood-look preparation aisle in the adjacent Seafood.glb."""
import json
import math
from pathlib import Path
import random
import struct

path = Path(__file__).with_name("Seafood.glb")
source = path.read_bytes()
assert source[:4] == b'glTF'
size, = struct.unpack_from('<I', source, 12)
doc = json.loads(source[20:20+size])
data = bytearray(source[28+size:])
floor = next(o for o in doc['nodes'] if o['name'] == 'Preparation floor')
primitive, = doc['meshes'][floor['mesh']]['primitives']
assert doc['materials'][primitive['material']]['name'] == 'Wood effect porcelain'

# Coordinates in metres. Retain the exact boundaries of the old 18 x 6 field.
pitch = .305
length, width = 3*pitch, pitch/2
gap, bevel = .003, .00125
rows, columns = 12, 6
left, front = pitch*6, pitch*26
rng = random.Random(8497)
positions, normals, uv, indices = [], [], [], []

def quad(corners, uvs):
    a,b,c = corners[:3]
    x,y,z = [v-u for u,v in zip(a,b)]
    X,Y,Z = [v-u for u,v in zip(a,c)]
    n = (y*Z-z*Y, z*X-x*Z, x*Y-y*X)
    normal = tuple(k/math.hypot(*n) for k in n)
    base = len(positions)
    positions.extend(corners)
    normals.extend([normal]*4)
    uv.extend(uvs)
    indices.extend([base+i for i in (0,1,2,0,2,3)])

def board(x, end, z, start):
    # Vertical grain in the source photograph runs along the length of the board.
    u0 = rng.uniform(.04,.56)
    du = rng.uniform(.24,.39)
    v0,v1 = rng.choice([(.03,.97),(.97,.03)])
    def coords(pt):
        return u0 + du*(-pt[2]-z)/width, v0+(v1-v0)*(pt[0]-start)/length
    def ring(y, inset):
        l,r = x+inset, end-inset
        f,b = z+inset, z+width-inset
        return [(l,y,-f),(r,y,-f),(r,y,-b),(l,y,-b)]
    low = ring(-.014,gap/2)
    mid = ring(-bevel,gap/2)
    top = ring(0,gap/2+bevel)
    for lower,upper in [(low,mid),(mid,top)]:
        for i in range(4):
            j=(i+1)%4
            points=[lower[i],lower[j],upper[j],upper[i]]
            quad(points,list(map(coords,points)))
    quad(top,list(map(coords,top)))
    assert normals[-1][1]>.999

count = 0
for row in range(rows):
    offset = (row%2)*.5
    for col in range(columns+row%2):
        start = left+(col-offset)*length
        board(max(start,left),min(start+length,left+columns*length),front+row*width,start)
        count+=1
assert count == 78
floor['extras']={'Pattern':'Running bond','Tile count':count,'Length':length,'Width':width,
                 'Joint width in metres':gap,'Row offset':length/2}

def replace(index, fmt, values):
    acc = doc['accessors'][index]
    view = doc['bufferViews'][acc['bufferView']]
    assert 'byteStride' not in view and not acc.get('byteOffset')
    start,old = view['byteOffset'],view['byteLength']
    buf = b''.join(struct.pack('<'+fmt,*v) for v in values)
    assert len(buf)<=old
    data[start:start+old]=buf.ljust(old,b'\0')
    view['byteLength']=len(buf)
    acc['count']=len(values)
    if 'min' in acc:
        acc['min']=[min(col) for col in zip(*values)]
        acc['max']=[max(col) for col in zip(*values)]

for key,fmt,values in [('POSITION','3f',positions),('NORMAL','3f',normals),('TEXCOORD_0','2f',uv)]:
    replace(primitive['attributes'][key],fmt,values)
replace(primitive['indices'],'H',[(i,) for i in indices])
meta=json.dumps(doc,ensure_ascii=False,separators=(',',':')).encode()
meta+=b' '*(-len(meta)%4)
path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(meta)+len(data),len(meta),b'JSON')
                 +meta+struct.pack('<I4s',len(data),b'BIN\0')+data)
print(count, 'planks, including end cuts,', len(indices)//3,'triangles')
