"""Resize just the friction sleeve on the existing bent push bar. All units in metres."""
from pathlib import Path
import json, struct

path=Path(__file__).resolve().parent/'Trolley.glb'
raw=path.read_bytes()
n=struct.unpack_from('<I',raw,12)[0]
doc=json.loads(raw[20:20+n])
payload=bytearray(raw[28+n:])
steel=doc['meshes'][0]['primitives'][0]
a=doc['accessors'][steel['attributes']['POSITION']]
assert a['count']==3312 and a['type']=='VEC3'
start=doc['bufferViews'][a['bufferView']]['byteOffset']
points=list(struct.iter_unpack('<fff',payload[start:start+a['count']*12]))
for i in range(len(points)-48,len(points)):
    x,y,z=points[i]
    assert abs(abs(x)-.143)<.0001
    points[i]=(.163 if x>0 else -.163,1.004+(y-1.004)*19/16,.540+(z-.540)*19/16)
    struct.pack_into('<fff',payload,start+12*i,*points[i])
a['max']=[max(c) for c in zip(*struct.iter_unpack('<fff',payload[start:start+a['count']*12]))]
meta=json.dumps(doc,separators=(',',':')).encode()
meta+=b' '*(-len(meta)%4)
path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(meta)+28+len(payload),len(meta),b'JSON')+meta+struct.pack('<I4s',len(payload),b'BIN\0')+payload)
