"""Rebuild the worker's expression in the rest pose, keeping the original skin and walk."""
from copy import deepcopy
from source import *

def ramp(value):
    t = np.clip(value, 0, 1)
    return t*t*(3-2*t)

def sample(im, x, y):
    x = np.clip(x, 0, im.shape[1]-1.01)
    y = np.clip(y, 0, im.shape[0]-1.01)
    u, v = x.astype(int), y.astype(int)
    a, b = (x-u)[...,None], (y-v)[...,None]
    return ((1-a)*im[v,u]+a*im[v,u+1])*(1-b)+((1-a)*im[v+1,u]+a*im[v+1,u+1])*b

# Working coordinates are in the front projection of the original mesh.
# X is centred on the nose, Y increases downwards, relief is in millimetres.
def extent(y):
    return np.interp(y,[110,140,175,218,270,320,390,445,480,515,545,565,585,605,630],
                     [90,112,130,148,162,175,178,170,158,145,135,122,111,107,99])

def contour(x,y):
    x = np.abs(x)
    t = np.clip(x/extent(y),0,1)
    peak=np.interp(y,[110,140,160,180,205,235,260,285,305,330,360,385,415,445,475,510,540,562,581,598,615,630],
                   [39,46,51,55,58,62,64,65,64,62,62,63,63.5,63,63,62,62,61,55,44,36,33])
    edge=np.interp(y,[110,145,180,260,350,410,460,510,550,580,610,630],
                    [28,30,30,31,31,29,26,25,19,16,14,14])
    z=peak-(peak-edge)*(.49*t*t+.51*t**6)
    def oval(cx,cy,w,h):
        return np.exp(-((x-cx)/w)**2-((y-cy)/h)**2)
    z+=4.2*oval(65,566,57,42)
    # Temple, brow ridge, glabella and the slight contraction above the nose.
    z += 2.5*oval(64,288,59,22) + 1.7*oval(0,302,20,34)
    z -= 1.2*oval(110,313,42,30) + .55*oval(13,285,3,20)
    for cy in (218,234,251):
        z -= .22*oval(0,cy+.0009*x*x,93,2.7)
    # Eye sockets, upper lid hood, iris and lower lid. Follow the lowered gaze.
    z -= 4.5*oval(67,332,49,31)
    z += 2.85*oval(68,329,39,16)
    z += 1.4*oval(70,343,33,9)
    z -= .83*oval(67,320,37,3)
    eye_line=340.5-.0036*(x-66)**2
    z -= .72*oval(67,eye_line,33,1.8)
    z += 1.7*oval(67,eye_line+7,39,6)
    z -= .8*oval(61,eye_line+16,38,5)
    z += 1.7*oval(68,369,39,17)
    # Cheek pads and the sloping fold running from each nostril to the mouth.
    z += 3.8*oval(93,395,48,40)+2.1*oval(88,445,55,65)
    z -= 1.35*oval(49+.44*(y-445),467,7,34)
    z += 1.6*oval(106,489,40,39)
    # Bridge, tip, alae and the inset nostrils.
    z += 5.4*oval(0,355,21,48)+7.5*oval(0,401,22,53)
    z += 10.7*oval(0,423,24,24)+5.3*oval(28,436,15,18)
    z -= 3.8*oval(25,447,11,6)+1.3*oval(41,441,5,12)
    z += 2.8*oval(0,448,11,10)
    # Philtrum, closed lips, labiomental crease and chin.
    z += 1.2*oval(11,471,6,19)-.95*oval(0,472,6,18)
    line = 501+ .0018*(x-15)**2 + 1.0*np.exp(-(x/5)**2)
    z += 3.4*oval(13,line-7,30,8)+3.7*oval(0,line+8,39,9)
    z -= 1.7*oval(0,line,48,2.0)+1.25*oval(52,504,10,9)
    z -= 2.3*oval(0,527,41,11)
    z += 3.8*oval(0,550,53,28)
    return z

def facial_texture():
    ref=read(root/'Face-reference.png')[:,:,:3]
    depth, old=render()
    y,x=np.mgrid[0:1024,0:1024]/2
    y+=100
    x-=256
    sy=np.interp(y,[100,142,183,225,260,290,320,339,350,365,394,425,450,480,503,523,558,586,610],
                   [153,217,310,393,481,550,611,663,687,723,790,826,866,931,978,1022,1082,1148,1204])
    sx=x*np.interp(y,[100,230,305,340,370,429,490,552,609],[2.04,2.04,1.98,1.95,1.99,2.05,2.02,2.07,2.16])+650
    skin=sample(ref,sx,sy)
    original=sample(old,x+408,y)
    # Blend to the original temples, the roots of the hair and the neck.
    blend=ramp((y-118)/86)*ramp((605-y)/78)*ramp((extent(y)-np.abs(x))/66)
    blend*=ramp((173-abs(x))/42)
    skin=skin*[1.016,1.012,1.006]+[3,3,3]
    color=original*(1-blend[...,None])+skin*blend[...,None]
    alpha=ramp((y-111)/50)*ramp((610-y)/55)*ramp((extent(y)-abs(x))/51)
    pixels=np.dstack((np.clip(color,0,255)*alpha[...,None],alpha*255)).astype('B')
    write(root/'Face.png',pixels)
    return depth

def position(x,y,z):
    return np.stack([(-x-8)/4000,.96-y/4000,z/1000],axis=-1).astype('f')

def skin_weights(y):
    joints=np.tile(np.array([5,7,4,0],dtype='B'),(len(y),1))
    front=np.interp(y,[110,170,240,280,320,360,400,440,480,520,560,595,610],
                      [.08,.14,.17,.26,.35,.4,.47,.56,.62,.66,.58,.45,.34])
    neck=ramp((y-430)/178)*.29
    weights=np.stack([1-front-neck,front,neck,np.zeros_like(front)],1)
    return joints,weights.astype('f')

def sculpt(depth):
    x,y=project(vertices).T
    x-=408
    # Retain the original head under the sculpt, including its ears, nape and hair.
    frame=ramp((y-113)/43)*ramp((620-y)/29)*ramp((extent(y)+5-abs(x))/25)
    frame*=ramp((vertices[:,2]-.012)/.022)
    frame=np.maximum(frame,ramp((y-279)/24)*ramp((456-y)/38)*ramp((184-abs(x))/28)*ramp((vertices[:,2]-.05)/.012))
    temples=(abs(x)>112)&(abs(x)<168)&(y>204)&(y<320)
    frame[temples]*=ramp((y[temples]-262)/37)
    frame *= 1-ramp((abs(x)-118)/18)*ramp((y-220)/30)*ramp((340-y)/40)
    vertices[:,2]-=frame*np.maximum(0,vertices[:,2]-(contour(x,y)-4)*.001)
    old_joints,old_weights=skin_weights(y)
    inner=(frame>.7)&(y<590)&(vertices[:,2]>.026)
    att(4)[inner]=old_joints[inner]
    att(5)[inner]=old_weights[inner]
    normals=att(1)
    soft=ramp((y-172)/50)*ramp((580-y)/55)*ramp((183-abs(x))/37)*ramp((vertices[:,2]-.014)/.014)
    smoothed=np.stack([contour(x+8,y)-contour(x-8,y),contour(x,y+8)-contour(x,y-8),np.full_like(x,4)],1)
    smoothed/=np.linalg.norm(smoothed,axis=1)[:,None]
    normals[:]=normals*(1-soft[:,None])+smoothed*soft[:,None]
    normals[:]/=np.linalg.norm(normals,axis=1)[:,None]
    rows,cols=251,231
    y,x=np.mgrid[110:612:2,-230:232:2]
    x=x/230*extent(y)
    target=contour(x,y)
    edge=np.clip(depth[y,np.rint(x+408).astype(int)]*1000,target-15,target+9)
    for _ in range(9):
        edge=(edge*4+np.roll(edge,1,0)+np.roll(edge,-1,0)+np.roll(edge,1,1)+np.roll(edge,-1,1))/8
    fade=ramp((y-110)/56)*ramp((605-y)/78)*ramp((extent(y)-abs(x))/42)
    surface=target*fade+edge*(1-fade)+.75
    surface-=2*ramp((.1-fade)/.1)
    surface+=1.1*ramp((y-494)/44)*ramp((598-y)/35)*ramp((extent(y)-abs(x))/42)
    # Taper the temples into the existing skin before the hairline.
    surface-=2.4*ramp((abs(x)-111)/30)*ramp((y-208)/30)*ramp((307-y)/29)
    for _ in range(4):
        surface[1:-1,1:-1]=(surface[1:-1,1:-1]*4+surface[1:-1,:-2]+surface[1:-1,2:]+surface[:-2,1:-1]+surface[2:,1:-1])/8
    xyz=position(x,y,surface)
    dy,dx=np.gradient(xyz,axis=(0,1))
    normals=np.cross(dx,dy)
    normals/=np.linalg.norm(normals,axis=2)[...,None]
    coords=np.stack([(x+256)/512,(y-100)/512],axis=2)
    ids=np.arange(x.size,dtype='H').reshape(rows,cols)[:-1,:-1].ravel()
    faces=np.stack([ids,ids+1,ids+cols,ids+1,ids+cols+1,ids+cols],1).ravel()
    return xyz.reshape(-1,3),normals.reshape(-1,3),coords.reshape(-1,2).astype('f'),*skin_weights(y.ravel()),faces

def glasses():
    # A thin wire frame follows the reading glasses in the reference, with an actual bridge and temples.
    paths=[]
    for side in (-1,1):
        a=np.linspace(0,2*np.pi,96,endpoint=False)
        x=side*(72+54*np.cos(a)*(1+.14*np.sin(a)**2))
        y=373+29*np.sin(a)*(1+.14*np.cos(a)**2)-3*np.cos(a)
        z=76.2-.00056*x*x-.024*(y-375)
        paths.append((position(x,y,z),.34,True))
        x=np.array([125,135,142,145,151,158,164,169,174])*side
        y=np.array([370,370,367,363,351,340,328,317,310])
        z=np.array([67.5,66.5,65,62,57,49,41,30,14])
        paths.append((position(x,y,z),.4,False))
        x=np.array([18,22,25,26,25])*side
        y=np.array([368,369,371,375,378])
        z=np.array([75,74,72,70,69])
        paths.append((position(x,y,z),.34,False))
    x=np.linspace(-20,20,25)
    paths.append((position(x,365+2*np.cos(x*np.pi/40),76.2+.7*np.cos(x*np.pi/40)),.42,False))
    positions,normals,indices=[],[],[]
    for points,radius,closed in paths:
        tangent=np.roll(points,-1,axis=0)-np.roll(points,1,axis=0)
        if not closed:
            tangent[0]=points[1]-points[0]
            tangent[-1]=points[-1]-points[-2]
        tangent/=np.linalg.norm(tangent,axis=1)[:,None]
        u=np.cross(tangent,[0,0,1])
        u/=np.linalg.norm(u,axis=1)[:,None]
        v=np.cross(tangent,u)
        start=len(positions)
        for k,p in enumerate(points):
            for i in range(8):
                a=i*np.pi/4
                normal=u[k]*np.cos(a)+v[k]*np.sin(a)
                positions.append(p+normal*radius/1000)
                normals.append(normal)
                if k<len(points)-1 or closed:
                    b=start+k*8+i
                    c=start+k*8+(i+1)%8
                    d=start+((k+1)%len(points))*8+i
                    e=start+((k+1)%len(points))*8+(i+1)%8
                    indices.extend([b,c,d,c,e,d])
    pos=np.array(positions,dtype='f')
    return pos,np.array(normals,dtype='f'),None,*skin_weights((.96-pos[:,1])*4000),np.array(indices,dtype='H')

def append(data, target=None):
    start=len(binary)
    binary.extend(data)
    binary.extend(bytes(-len(binary)%4))
    item={'buffer':0,'byteOffset':start,'byteLength':len(data)}
    if target:
        item['target']=target
    j['bufferViews'].append(item)
    return len(j['bufferViews'])-1

def accessor(data, source):
    a=deepcopy(j['accessors'][source])
    a['bufferView']=append(data.tobytes(),j['bufferViews'][source]['target'])
    a['count']=len(data)
    if source==0:
        a['max']=data.max(0).tolist()
        a['min']=data.min(0).tolist()
    j['accessors'].append(a)
    return len(j['accessors'])-1

def add_mesh(mesh,material):
    pos,normals,coords,joints,weights,indices=mesh
    attrs={'POSITION':accessor(pos,0),'NORMAL':accessor(normals,1),
           'JOINTS_0':accessor(joints,4),'WEIGHTS_0':accessor(weights,5)}
    if coords is not None:
        attrs['TEXCOORD_0']=accessor(coords,2)
    j['meshes'][0]['primitives'].append({'indices':accessor(indices,6),'attributes':attrs,'material':material})

def save():
    global binary
    # Rebuild the folded triangle fan at the temple as a single outward-facing surface.
    fan=(tri==2353).any(axis=1)
    triangles=np.vstack((tri[~fan],np.array([[1866,2205,2319]],dtype='H')))
    face=sculpt(facial_texture())
    # Preserve the head pitch from the approved version, and keep the walk keys intact.
    q=att(15)
    x,y,z,w=q.copy().T
    s,c=np.sin(np.radians(4)),np.cos(np.radians(4))
    q[:]=np.stack([c*x+s*w,c*y+s*z,c*z-s*y,c*w-s*x],1)
    binary=bytearray(binary)
    j['meshes'][0]['primitives'][0]['indices']=accessor(triangles.ravel(),6)
    add_mesh(face,1)
    add_mesh(glasses(),2)
    j['images'].append({'bufferView':append((root/'Face.png').read_bytes()),'mimeType':'image/png','name':'Face'})
    j['textures'].append({'source':1,'sampler':0})
    j['materials'].append({'name':'Face','alphaMode':'BLEND','pbrMetallicRoughness':{'baseColorTexture':{'index':1},'metallicFactor':0,'roughnessFactor':.7}})
    j['materials'].append({'name':'Silver','pbrMetallicRoughness':{'baseColorFactor':[.58,.54,.48,1],'metallicFactor':.76,'roughnessFactor':.27}})
    j['buffers'][0]['byteLength']=len(binary)
    header=json.dumps(j,separators=(',',':')).encode()
    header+=b' '*(-len(header)%4)
    asset=struct.pack('<4sIIII',b'glTF',2,28+len(header)+len(binary),len(header),0x4e4f534a)+header+struct.pack('<II',len(binary),0x4e4942)+binary
    (root/'Worker.glb').write_bytes(asset)

if __name__=='__main__':
    save()
