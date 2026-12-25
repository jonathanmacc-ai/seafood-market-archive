import numpy as np, json, struct, OpenImageIO as oiio
from tempfile import TemporaryDirectory
from pathlib import Path
root=Path(__file__).resolve().parent
data=(root.parent/'seafood-market-v06/Worker.glb').read_bytes()
size=struct.unpack_from('<I',data,12)[0]
j=json.loads(data[20:20+size])
binary=bytearray(data[28+size:])
def view(i):
    v=j['bufferViews'][i]
    return memoryview(binary)[v.get('byteOffset',0):][:v['byteLength']]
def att(i):
    a=j['accessors'][i]
    return np.frombuffer(view(a['bufferView']),{5126:'f',5123:'H',5125:'I',5121:'B'}[a['componentType']]).reshape(a['count'],-1)
def read(path):
    return oiio.ImageInput.open(str(path)).read_image(format=oiio.UINT8)
def write(path,img):
    h,w,n=img.shape
    out=oiio.ImageOutput.create(str(path))
    out.open(str(path),oiio.ImageSpec(w,h,n,oiio.UINT8))
    out.write_image(np.ascontiguousarray(img))
    out.close()
def read_map(buffer):
    with TemporaryDirectory() as path:
        filename=Path(path)/'original.png'
        filename.write_bytes(buffer)
        return read(filename)
image=read_map(bytes(view(7)))
vertices=att(0)
tri=att(6).reshape(-1,3)
uv=att(2)
def project(points):
    return np.stack([400-points[:,0]*4000,(.96-points[:,1])*4000],axis=1)
def raster(points,faces,shape,callback):
    for t in faces:
        a,b,c=points[t]
        low=np.maximum(0,np.ceil(np.min([a,b,c],axis=0)).astype(int))
        high=np.minimum(shape[::-1],np.floor(np.max([a,b,c],axis=0)).astype(int)+1)
        if np.any(high<=low): continue
        ab,ac=b-a,c-a
        area=ab[0]*ac[1]-ab[1]*ac[0]
        if abs(area)<1e-6: continue
        y,x=np.mgrid[low[1]:high[1],low[0]:high[0]]
        u=((x-a[0])*ac[1]-(y-a[1])*ac[0])/area
        v=((y-a[1])*ab[0]-(x-a[0])*ab[1])/area
        good=(u>=-1e-5)&(v>=-1e-5)&(u+v<=1.00001)
        if good.any(): callback(y[good],x[good],t,np.stack([1-u[good]-v[good],u[good],v[good]],1))
def render():
    depth=np.full((800,800),-1.)
    preview=np.full((800,800,3),180,dtype='B')
    def draw(y,x,t,w):
        z=w@vertices[t,2]
        keep=z>depth[y,x]
        y,x=y[keep],x[keep]
        depth[y,x]=z[keep]
        u,v=(w[keep]@uv[t]*image.shape[:2][::-1]).astype(int).T
        preview[y,x]=image[v,u,:3]
    raster(project(vertices),tri[vertices[tri,1].max(1)>.76],depth.shape,draw)
    return depth, preview
if __name__=='__main__':
    print(image.shape,vertices.shape,uv.min(),uv.max(),j['bufferViews'][7])
    render()
