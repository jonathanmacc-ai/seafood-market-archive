"""Run in Blender with the v11 shop open. All dimensions are metres."""
from pathlib import Path
import math
import numpy as np
import random
import bpy
from mathutils import Matrix, Vector

root = Path(__file__).resolve().parent
scene = bpy.context.scene
objects = bpy.data.objects
materials = bpy.data.materials
collection = bpy.data.collections.new('工作區 · Preparation')
scene.collection.children.link(collection)

def centre(ob):
    return ob.matrix_world @ (sum((Vector(c) for c in ob.bound_box),Vector())/8)

def move(ob, dx, dy, width=1, length=1, pivot=(0,0)):
    transform = Matrix.Translation((dx,dy,0))
    transform @= Matrix.Translation((*pivot,0)) @ Matrix.Diagonal((width,length,1,1))
    transform @= Matrix.Translation((-pivot[0],-pivot[1],0))
    ob.matrix_world = transform @ ob.matrix_world

def box(name, centre, dimensions, material, bevel=.006):
    x,y,z = (d/2 for d in dimensions)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(-x,-y,-z),(x,-y,-z),(x,y,-z),(-x,y,-z),
                      (-x,-y,z),(x,-y,z),(x,y,z),(-x,y,z)], [],
                     [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh.materials.append(materials[material])
    ob = objects.new(name,mesh)
    collection.objects.link(ob)
    ob.location = centre
    if bevel:
        mod = ob.modifiers.new('Rounded edge','BEVEL')
        mod.width = bevel
        mod.segments = 2
        ob.modifiers.new('Surface normals','WEIGHTED_NORMAL')
    return ob

def finish(name, rgb, roughness=.5, metallic=0, glow=0):
    mat = materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (*rgb,1)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    if glow:
        bsdf.inputs['Emission Color'].default_value = (*rgb,1)
        bsdf.inputs['Emission Strength'].default_value = glow
    return name

def batch(name, parts, material):
    verts, faces = [], []
    for x,y,z,w,l,h in parts:
        start = len(verts)
        verts.extend((x+i*w/2,y+j*l/2,z+k*h/2) for i,j,k in
                     [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)])
        faces.extend(tuple(start+n for n in face) for face in
                     [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.materials.append(materials[material])
    ob = objects.new(name,mesh)
    collection.objects.link(ob)


rng = np.random.default_rng(41)
random.seed(41)
steel = 'Brushed stainless'
trim = 'Chrome'
white = 'Off-white'
black = 'Black enamel'
glass = 'Fogged acrylic'
red = 'Red plastic'
blue = 'Blue panels'
n = 512
v,u = np.mgrid[:n,:n]/n

def noise(w,h):
    field = rng.standard_normal((h,w))
    x,y = u*w,v*h
    i,j = np.floor(x).astype(int),np.floor(y).astype(int)
    fx,fy = x-i,y-j
    a = field[j,i]*(1-fx) + field[j,(i+1)%w]*fx
    b = field[(j+1)%h,i]*(1-fx) + field[(j+1)%h,(i+1)%w]*fx
    return a*(1-fy)+b*fy

def surface(name, colour, rough, metal=0, alpha=1, bump=0):
    mat = materials.get(name) or materials.new(name)
    mat.use_nodes = True
    graph = mat.node_tree
    graph.nodes.clear()
    base = graph.nodes.new('ShaderNodeBsdfPrincipled')
    out = graph.nodes.new('ShaderNodeOutputMaterial')
    out.location = (420,0)
    graph.links.new(base.outputs[0],out.inputs[0])
    base.inputs['Roughness'].default_value = rough
    base.inputs['Metallic'].default_value = metal
    base.inputs['Alpha'].default_value = alpha
    if alpha < 1:
        mat.surface_render_method = 'DITHERED'
    if isinstance(colour,tuple):
        base.inputs['Base Color'].default_value = (*colour,1)
    else:
        img = bpy.data.images.new(name+' · surface',width=n,height=n,alpha=False)
        rgba = np.ones((n,n,4),dtype=np.float32)
        rgba[:,:,:3] = np.clip(colour,0,1)
        img.pixels.foreach_set(rgba.ravel())
        img.pack()
        tex = graph.nodes.new('ShaderNodeTexImage')
        tex.location = (-590,100)
        tex.image = img
        graph.links.new(tex.outputs['Color'],base.inputs['Base Color'])
        if bump:
            node = graph.nodes.new('ShaderNodeBump')
            node.location = (-280,-240)
            node.inputs['Strength'].default_value = .24
            node.inputs['Distance'].default_value = bump
            graph.links.new(tex.outputs['Color'],node.inputs['Height'])
            graph.links.new(node.outputs['Normal'],base.inputs['Normal'])
    return name

def tint(rgb,pattern):
    return np.asarray(rgb)*np.maximum(.02,pattern[...,None])

def finishes():
    grain = noise(512,512)
    soft = noise(7,7)
    mid = noise(42,42)
    stone = 1+.045*soft+.07*mid+.12*grain
    flecks = noise(192,192)
    stone += np.where(flecks>1.16,-.41,0) + np.where(flecks<-1.25,.21,0)
    surface('Speckled ceramic',tint((.53,.49,.43),stone),.37,0,bump=.00035)
    veins = noise(70,4)*.6+noise(220,7)*.36+noise(28,3)*.8
    wood = 1+.1*veins+.08*grain+.046*soft+.045*np.sin(85*u+soft*.36)
    surface('Wood effect porcelain',tint((.48,.284,.125),wood),.33,0,bump=.00035)
    surface('Glazed wall tile',tint((.73,.705,.655),1+.018*soft+.035*grain+.018*mid),.32)
    surface('Grey tile',tint((.375,.36,.342),1+.03*mid+.04*grain),.36)
    surface('Back panel',tint((.59,.54,.48),1+.025*soft+.06*grain+.026*mid),.54)
    surface('Ceiling board',tint((.69,.674,.63),1+.025*soft+.06*grain),.74)
    brushed = 1+.04*noise(5,300)+.052*grain+.025*soft+.032*mid
    scratched = np.maximum(0,noise(3,512)-1.75)
    surface(steel,tint((.48,.49,.5),brushed+.08*scratched),.32,.74,bump=.00012)
    surface(trim,tint((.54,.56,.59),1+.05*grain+.04*mid),.23,.82)
    surface(blue,tint((.025,.148,.258),1+.085*soft+.06*mid+.04*grain),.4,.14)
    surface('Dark wood',tint((.112,.055,.024),wood),.41,bump=.001)
    radius = np.hypot(u-.5,v-.5)
    rings = .93+.14*np.sin(240*radius+soft*.43)+.11*noise(4,140)+.12*grain+.085*mid
    for name in ('Block','Block.001'):
        surface(name,tint((.42,.275,.115),rings),.42,bump=.0014)
    surface('Crushed ice',tint((.71,.82,.88),.92+.05*soft+.09*mid+.12*grain),.22,.09)
    surface('Ice chips',(.72,.865,.94),.18,.2,.45)
    surface(glass,(.39,.61,.63),.19,.11,.095)
    surface('Dark tank',(.034,.056,.064),.27,.34)
    surface('Glass water',(.125,.24,.248),.21,.12,.27)
    surface('Olive water',tint((.19,.235,.084),.97+.075*soft+.04*grain),.23,.08,.78)
    surface('Blue water',tint((.11,.262,.292),.96+.07*soft+.04*grain),.22,.13,.48)
    surface('Water line',(.4,.49,.265),.21,.17)
    surface('Condensation',(.68,.77,.73),.21,.15,.11)
    surface('Damp porcelain',(.27,.26,.24),.12,.26,.24)
    surface('Contact shadow',(.031,.027,.021),.87,0,.32)
    surface('Water glints',(.84,.87,.87),.13,.22,.23)
    surface('Dull silver',(.24,.265,.28),.4,.48)
    surface('Royal blue',(.009,.035,.248),.34,.11)
    surface('Tank seals',(.018,.036,.035),.34,.2)
    surface('Fish silver',(.43,.54,.56),.28,.35)
    surface('Fish scales',(.072,.142,.157),.26,.27)
    surface('Shell',(.265,.174,.102),.41,.16)
    surface('Lobster carapace',(.099,.044,.023),.31,.14)
    surface('Claw band',(.86,.51,.08),.43)
    surface('Ice bin',(.26,.27,.266),.46,.48)
    surface('Wet floor',(.76,.48,.012),.38)
    surface('Phone',(.08,.087,.082),.42)
    surface('Mat',(.76,.65,.39),.48)
    surface('Behind lobster tank',(.52,.488,.454),.62)
    # Use clean, repeated material detail on the existing cut surfaces and their skin.
    for i,name in enumerate(('三文魚頭','三文魚腩','三文魚扒','三文魚柳','三文魚尾',
                            '灰馬頭扒','吞拿魚扒','馬交魚扒','金馬頭扒','Tilapia 魚柳')):
        rgb = [( .33,.38,.36),(.84,.407,.25),(.81,.225,.09),(.85,.27,.12),(.71,.225,.103),
               (.51,.35,.31),(.36,.039,.052),(.52,.346,.314),(.65,.437,.315),(.77,.59,.53)][i]
        texture = 1+.04*grain+.052*mid+.04*soft+.045*noise(5,90)
        flesh = tint(rgb,texture)
        if i != 0:
            phase = (v+np.abs(u-.5)*.55+.012*soft+.005*mid)*(11 if i<5 else 18)
            stripes = np.exp(-np.square(np.sin(np.pi*phase)*5))
            flesh += (np.array([.93,.74,.57])-flesh)*stripes[...,None]*(.5 if i<5 else .19)
        else:
            flesh *= (1-.42*(noise(90,90)>.7))[...,None]
        surface(name,flesh,.29,.04,bump=.00025)
        scales = 1+.11*soft+.1*grain+.18*mid+.21*np.sin(160*u+np.sin(165*v))
        skin = (.158,.19,.201) if i in (0,2,4,5,7,8) else rgb
        surface(name+' · 側面',tint(skin,scales),.27,.14)

def rod(name, points, radius, material):
    data = bpy.data.curves.new(name,'CURVE')
    data.dimensions = '3D'
    data.bevel_depth = radius
    data.bevel_resolution = 2
    data.resolution_u = 2
    path = data.splines.new('POLY')
    path.points.add(len(points)-1)
    for p,xyz in zip(path.points,points):
        p.co = (*xyz,1)
    data.materials.append(materials[material])
    ob = objects.new(name,data)
    collection.objects.link(ob)

def shape(name,vertices,faces,material):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices,[],faces)
    mesh.materials.append(materials[material])
    ob = objects.new(name,mesh)
    collection.objects.link(ob)
    return ob

def clear_old():
    drop = {'Aisle beyond','Worn pillar','Tank wear','Blue partition','Lobsters','Tilapia','Dark glass',
            'Wet tiles','Slotted basket old','Tree rings','Ice maker rear side','Side of maker'}
    for ob in list(scene.objects):
        if ob.type not in {'MESH','CURVE'}: continue
        name = ob.name.split('.')[0]
        p = centre(ob)
        if name in drop or (name in {'Tank stand','Aquarium','Front pane','Frame','Rim','Filter cabinet','Supply','Strip'}
                           and p.y>8.85 and (p.x<1.95 or p.x>4.98)):
            objects.remove(ob,do_unlink=True)
            continue
        if name == 'Slotted basket' and p.x<2 and p.y>8:
            objects.remove(ob,do_unlink=True)
            continue
        if name in {'Door window','Swing door','Storage door','Ice maker','Ice bin','Cutting mat','Phone','Wet floor','Hairtail tray'}:
            if ob.data.materials[0].name in {'Swing door','Store door','Hoshizaki','Ice bin','Mat','Phone','Wet floor','Hairtail'}:
                objects.remove(ob,do_unlink=True)
                continue
        if name == 'Ice surface':
            for poly in ob.data.polygons:
                poly.material_index = 0
        if name == 'Seafood':
            objects.remove(ob,do_unlink=True)
            continue
        if name == 'Rinse hose':
            objects.remove(ob,do_unlink=True)
            continue
        if name == 'Chopping block':
            ob.data.materials[0] = materials['Dark wood']
        if name == 'Mop strands':
            ob.data.materials[0] = materials['Dull silver']
        if name == 'Door window':
            move(ob,0,-.023)
        if name == 'Ice maker' and p.z>1:
            ob.data.materials[0] = materials[blue]
    bpy.context.view_layer.update()

def tanks():
    # The green tank faces along the work aisle. Its long side runs down the end wall.
    for left in (True,False):
        w,depth = (2.04,.73) if left else (2.1,.63)
        water = 'Olive water' if left else 'Blue water'
        def coord(a,b,z):
            return (.83-b,8.43+a,z) if left else (6.09+a,9.19+b,z)
        def part(name,a,b,z,dx,dy,dz,mat,edge=.003):
            return box(name,coord(a,b,z),(dy,dx,dz) if left else (dx,dy,dz),mat,edge)
        front = -depth/2
        for a in (-w/2,w/2):
            for b in (front,-front):
                part('Square tube',a,b,1.012,.05,.05,2.024,steel)
                part('Foot',a,b,.02,.072,.072,.04,black)
        for z in (.1,.8,1.57):
            for b in (front,-front):
                part('Steel beam',0,b,z,w,.055,.058,steel)
            for a in (-w/2,w/2):
                part('Cross brace',a,0,z,.055,depth,.058,steel)
        part('Filter compartment',0,0,.35,w-.09,depth-.08,.48,'Dull silver')
        for offset in (-1,1):
            part('Insulated cover',offset*w/4,0,.68,w/2-.054,depth-.075,.16,white,.016)
        part('Tank skirt',0,front+.036,.35,w-.075,.021,.52,'Dull silver')
        for z in (.83,1.6):
            part('Glass base',0,0,z,w-.048,depth-.034,.028,glass)
            for b in (front+.011,-front-.011):
                part('Glass pane',0,b,z+.216,w-.049,.012,.415,glass)
                part('Glass edge',0,b,z+.424,w-.045,.012,.009,trim)
                part('Dark seal',0,b,z+.025,w-.04,.019,.022,'Tank seals')
            for a in (-w/2+.02,w/2-.02):
                part('Side pane',a,0,z+.216,.013,depth-.036,.415,glass)
                part('Silicone joint',a,front+.015,z+.21,.014,.017,.42,'Tank seals')
            level = .292 if left else .24
            part('Water',0,0,z+level/2+.017,w-.084,depth-.072,level,water,.004)
            part('Waterline',0,front+.031,z+level+.018,w-.078,.009,.009,'Water line' if left else trim)
            part('Surface',0,0,z+level+.022,w-.09,depth-.074,.005,'Glass water')
            marks=[]
            for _ in range(32):
                a = random.uniform(-w/2+.05,w/2-.05)
                length = random.uniform(.02,.17)
                xyz=coord(a,front+.002,z+.42-length/2)
                marks.append((*xyz,.002,.002+random.random()*.003,length))
            batch('Condensation streaks',marks,'Condensation')
            bubbles=[]
            for _ in range(82):
                a = random.uniform(-w/2+.05,w/2-.05)
                b = random.uniform(front+.06,-front-.06)
                r = random.uniform(.003,.012)
                bubbles.append((*coord(a,b,z+level+.026),r,r,.003))
            batch('Bubbles',bubbles,'Water glints')
        if left:
            rod('White supply pipe',[coord(*p) for p in [(-1.04,-.19,.08),(-1.04,-.19,2.02),
                (-1.04,-.12,2.08),(-.88,-.12,2.08),(-.88,-.12,1.96)]],.025,white)
            part('Water valve',-.93,-.12,2.107,.16,.048,.035,red)
            rod('Return pipe',[coord(*p) for p in [(.89,.16,1.55),(.89,.16,1.2),(.89,.04,1.16)]],.028,white)
            rod('Scoop handle',[coord(*p) for p in [(-.8,front-.05,1.22),(-.58,front-.092,.8)]],.014,steel)
            rod('Scoop grip',[coord(*p) for p in [(-.8,front-.05,1.22),(-.715,front-.065,1.065)]],.022,red)
            rod('Hanging lead',[coord(*p) for p in [(-.38,front+.07,1.19),(-.38,front-.03,1.18),(-.38,front-.03,.47)]],.006,black)
            part('Air stone',-.38,front-.04,.45,.16,.025,.04,steel)
            part('Drain valve',-.83,.12,1.48,.045,.08,.1,red)
        else:
            part('Under shelf light',0,front+.046,1.506,w-.13,.047,.04,'Tube')
            part('White work board',-.44,0,1.29,.74,depth-.052,.05,white,.008)
            part('Drain pipe',.8,.06,1.084,.062,.062,.47,white)
            for a in (-.46,.46):
                for i in range(5):
                    part('Foam cartons',a,0,2.07+i*.078,.83,.54,.074,white,.011)
    # Nest the blue slotted baskets beside the service door.
    slats=[]
    for i in range(7):
        x,y,z=1.55,8.61,.045+i*.083
        for s in (-1,1):
            slats.extend([(x+s*.2,y,z,.016,.52,.03),(x,y+s*.26,z,.4,.016,.03)])
            for j in range(14):
                slats.append((x+s*.193,y-.234+j*.036,z-.042,.008,.018,.065))
            for j in range(10):
                slats.append((x-.18+j*.04,y+s*.253,z-.042,.018,.008,.065))
            if i==0:
                slats.append((x+s*.19,y,.021,.016,.5,.04))
        if i==0:
            slats.append((x,y,.012,.38,.49,.021))
    batch('Nested blue baskets',slats,'Royal blue')
    box('Door pull',(2.34,9.285,1.03),(.037,.047,.22),trim,.009)
    for z in (.93,1.13):
        box('Handle socket',(2.34,9.31,z),(.04,.058,.04),trim)
    box('Door inset',(2.01,9.26,1.46),(.42,.008,.43),'Smoked glass')
    box('Service door threshold',(2.01,9.3,.028),(.98,.13,.03),trim)
    box('Sloped sink back',(3.75,9.44,1.22),(2.4,.19,.052),steel)
    for x in (2.57,4.93):
        box('Side splash',(x,9.16,1.068),(.025,.66,.22),steel)
    for x in (2.95,4.51):
        box('Chop block base',(x,9.1,.978),(.63,.6,.018),steel,.004)
    box('Under bench crate',(3.76,9.14,.18),(.52,.35,.2),red,.02)
    box('Crate interior',(3.76,9.14,.282),(.48,.31,.009),black)
    rod('Rinse hose',[(3.75,9.12,1.23),(3.7,8.87,1.02),(3.75,8.65,.74),(3.83,8.53,.36),
        (3.91,8.45,.065),(4.25,8.36,.032),(4.67,8.42,.03),(4.94,8.51,.09),(5.03,9.1,.33)],.016,'Yellow plastic')

def puddles():
    # Separate water film follows the tile relief, with broken edges and droplets.
    for i,(x,y,w,d) in enumerate([(3.28,3.58,.31,.13),(4.71,5.49,.34,.11),(5.59,5.98,.38,.19),
        (6.46,6.68,.16,.3),(6.83,7.2,.18,.28),(5.83,8.12,.29,.11),(3.83,8.32,.48,.18),
        (2.45,8.22,.3,.12),(1.76,7.66,.18,.13),(3.96,1.16,.26,.08),(6.14,4.02,.12,.28)]):
        verts=[]
        faces=[]
        for k in range(20):
            a = k*math.tau/20
            r=1+.17*math.cos(3*a+i)+.09*math.sin(7*a+i)
            cx,cy = x+math.cos(a)*w*r,y+math.sin(a)*d*r
            for j in range(3 if k%4==0 else 1):
                px=cx+random.uniform(-.057,.057)
                py=cy+random.uniform(-.048,.048)
                rr=random.uniform(.004,.017)
                start=len(verts)
                verts.extend([(px+rr*math.cos(l*math.pi/4),py+rr*.69*math.sin(l*math.pi/4),.0022) for l in range(8)])
                faces.append(tuple(range(start,start+8)))
        start=len(verts)
        verts.append((x,y,.002))
        for k in range(75):
            a=k*math.tau/75
            r=1+.17*math.cos(3*a+i)+.09*math.sin(7*a+i)+random.uniform(-.023,.023)
            verts.append((x+math.cos(a)*w*r,y+math.sin(a)*d*r,.002+random.uniform(0,.00065)))
            faces.append((start,start+1+k,start+1+(k+1)%75))
        shape('Water on tile',verts,faces,'Damp porcelain')
    for x,y in [(6.15,6.1),(4.24,8.17),(2.65,8.32),(3.41,3.45),(6.72,6.9)]:
        glints=[]
        for _ in range(22):
            glints.append((x+random.uniform(-.075,.075),y+random.uniform(-.027,.027),.0032,random.uniform(.004,.027),.003,.001))
        batch('Broken reflections',glints,'Water glints')

def displays():
    # Actual shelf depth behind the entrance and open-front display cabinets.
    box('Grocery back',(4.2,-2.35,1.49),(8.5,.08,3.1),'Dull silver')
    shelves=[]
    groceries={m:[] for m in ('Red plastic','Off-white','Green plastic','Blue panels','Cardboard','Yellow plastic')}
    for i in range(6):
        z=.25+i*.365
        shelves.extend([(4.2,-2.13,z),(4.2,-1.97,z+.016)])
        for j in range(42):
            x=.1+j*.198
            if j%7==0: continue
            mat=list(groceries)[(j//3+i*2)%6]
            h=random.uniform(.16,.295)
            groceries[mat].append((x,-2.106,z+.03+h/2,.18,.18,h))
    batch('Aisle shelves',[(*p,8.42,.32,.037) for p in shelves],black)
    for name,rows in groceries.items():
        batch('Grocery stock',rows,name)
    batch('Shelf labels',[(.15+j*.33,-1.95,.26+i*.365,.135,.011,.034) for i in range(6) for j in range(25)],white)
    for x in (.18,2.05,3.93,5.81,7.69):
        box('Aisle upright',(x,-1.97,1.25),(.046,.28,2.5),black)
    box('Aisle fascia',(4.2,-2.09,2.52),(8.42,.36,.32),black)
    box('Aisle light',(4.2,-1.98,2.33),(8.38,.06,.03),'Cabinet strip')
    for y in (1.03,1.38):
        box('Metal door',(1.01,y,.385),(.022,.34,.56),'Dull silver')
    box('Bin lip',(1.04,1.19,.69),(.065,1.18,.035),trim)
    for z in (1.44,1.88):
        box('Vent frame',(1.015,1.44,z),(.038,.54,.36),black)
        batch('Vent slats',[(1.046,1.44,z+.018*i,.023,.51,.007) for i in range(-8,9)],steel)
    box('Column trim',(6.7,5.12,.07),(.285,.325,.14),trim)
    box('Service handset',(.16,5.14,1.575),(.052,.215,.16),black,.016)
    box('Handset screen',(.19,5.15,1.615),(.01,.119,.04),'Smoked glass')
    for z in (.21,.84):
        box('Short tank frame',(4.19,6.45,z),(4.18,.046,.05),trim)
    for x in (2.16,4.19,6.22):
        box('Glass support',(x,6.45,.52),(.045,.04,.67),steel)
    box('Under display water',(4.19,6.48,.53),(4.06,.02,.59),'Glass water')
    batch('Aerator bubbles',[(2.21+random.random()*3.94,6.424,.24+random.random()*.54,.009,.003,.012) for _ in range(140)],'Water glints')
    box('Under display lighting',(4.19,6.467,.81),(4.02,.023,.018),'Cabinet strip')
    box('Long tank glass',(2.129,3.16,.49),(.016,3.74,.64),'Dark tank')
    for y in (1.31,2.55,3.8,5.02):
        box('Long tank mullion',(2.14,y,.49),(.03,.046,.67),steel)
    box('Glass cap',(2.142,3.16,.84),(.033,3.74,.02),trim)
    box('Lobster splashback',(8.35,4.57,1.945),(.026,4.2,1.07),'Back panel')
    box('Lobster glass',(7.656,4.57,1.19),(.016,3.59,.47),'Glass water')
    box('Lobster pipe',(7.48,4.57,1.485),(.054,3.56,.052),white)
    for j in range(4):
        y=3.15+j*.94
        box('Water feed',(7.48,y,1.51),(.072,.047,.07),red)
    for y in (2.79,3.94,5.13,6.37):
        box('Lobster case seam',(7.031,y,.43),(.025,.014,.79),steel)
    for x in (2.38,5.96):
        box('Counter support',(x,7.65,.51),(.035,.032,.7),trim)
    for x in (2.72,3.54,4.36,5.18):
        box('Counter panels',(x,7.636,.47),(.794,.03,.72),'Dull silver')
    for x in (2.6,5.96):
        box('Service panel handle',(x,7.61,.67),(.19,.032,.029),black)
    box('Packing station side',(3.06,-.33,1.1),(1.02,.052,.53),'Cardboard')
    box('Bag dispenser',(2.46,.29,1.11),(.085,.085,.44),white,.014)
    box('Side glass',(2.51,.06,1.14),(.017,.51,.74),glass)
    for x in (3.02,3.45,3.97,4.54,5.03,5.55):
        box('Steel seam',(x,9.468,1.83),(.006,.012,1.16),steel)
    for y in (2.12,3.49,4.81,6.12):
        box('Wall panel line',(8.39,y,1.56),(.018,.009,3.02),steel)
    for x,y,w,d,z in [(1.52,8.71,.54,.63,.13),(3.68,9.12,2.49,.72,.105),(5.95,9.16,2.13,.68,.17),
                       (4.23,7.12,4.12,1.19,.088),(1.58,4.1,1.23,5.66,.111),(7.65,4.57,1.4,3.81,.14)]:
        box('Shadow at base',(x,y,.001),(w,d,.002),'Contact shadow',0)
    # Each piece has its own geometry, including the tapered bodies and tails.
    verts,faces=[],[]
    def fish(x,y,z,length,angle,swimming=False):
        c,s=math.cos(angle),math.sin(angle)
        first=len(verts)
        for a,r in [(-.44,.12),(-.34,.64),(-.13,1),(.17,.8),(.36,.39),(.42,.16)]:
            for i in range(10):
                b=math.tau*i/10
                dy=math.cos(b)*r*.12
                dz=math.sin(b)*r*(.16 if swimming else .079)
                verts.append((x+length*(a*c-dy*s),y+length*(a*s+dy*c),z+dz*length))
        for j in range(5):
            for i in range(10):
                f=first+j*10
                faces.append((f+i,f+(i+1)%10,f+(i+1)%10+10,f+i+10))
        faces.append(tuple(range(first+9,first-1,-1)))
        first=len(verts)
        for a,b in [(.38,0),(.56,-.12),(.51,0),(.56,.12)]:
            verts.append((x+length*(a*c-b*s),y+length*(a*s+b*c),z))
            if swimming:
                verts[-1]=(x+length*a,y,z+length*b)
        faces.append(tuple(range(first,first+4)))
        faces.append(tuple(range(first+3,first-1,-1)))
    for i in range(11):
        x=2.42+i*.354
        z=.32+(i%3)*.106
        fish(x,6.432,z,.31,0,True)
        box('Fish eye',(x-.078,6.397,z+.012),(.015,.009,.015),black,.004)
    for i in range(12):
        fish(1.38+random.uniform(-.05,.04),2.03+i*.065,1.208,.52,random.uniform(-.1,.1))
    for i in range(7):
        fish(1.52,4.28+i*.127,1.22,.67,random.uniform(-.18,.18))
    for i in range(8):
        fish(1.52,5.63+i*.151,1.22,.69,random.uniform(-.1,.1))
    for y in (2.46,3.46):
        for i in range(5):
            fish(6.66+i*.075,y,.996,.27,1.57+random.uniform(-.16,.16))
    for i in range(7):
        fish(1.17+i*.115,1.435,1.175,.23,1.57)
    fishmesh=shape('Market fish',verts,faces,'Fish silver')
    fishmesh.data.materials.append(materials['Fish scales'])
    for face in fishmesh.data.polygons:
        face.use_smooth=True
        if face.normal.z>.53: face.material_index=1
    for x,y in [(2.84,.02),(3.32,.02)]+[(7.22,3.1+i*.49) for i in range(7)]:
        shells=[]
        for i in range(28):
            shells.append((x+random.uniform(-.15,.15),y+random.uniform(-.121,.121),.993 if x<4 else 1.04,
                            random.uniform(.04,.08),.055,random.uniform(.025,.065)))
        batch('Shellfish',shells,'Shell')
    for i in range(9):
        y=2.98+i*.386
        for j in range(3):
            box('Lobster shell',(7.71+j*.074,y,1.09),(.078,.126,.095),'Lobster carapace',.033)
        for s in (-1,1):
            box('Claw',(7.715,y+s*.085,1.14),(.124,.075,.09),'Lobster carapace',.028)
            box('Claw band',(7.71,y+s*.09,1.14),(.129,.025,.097),'Claw band',.009)

def preview(name,location,target,lens):
    data=bpy.data.cameras.new(name)
    cam=objects.new(name,data)
    collection.objects.link(cam)
    cam.location=location
    cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    data.lens=lens
    scene.camera=cam
    scene.render.filepath=str(root/(name+'.jpg'))
    bpy.ops.render.render(write_still=True)

finishes()
clear_old()
tanks()
puddles()
displays()
scene.render.resolution_x=1050
scene.render.resolution_y=710
scene.cycles.samples=6
scene.view_settings.exposure=-.65
scene.render.image_settings.file_format='JPEG'
scene.render.image_settings.quality=95
bpy.context.preferences.filepaths.save_version=0
bpy.ops.file.pack_all()
bpy.ops.export_scene.gltf(filepath=str(root/'Shop.glb'),export_format='GLB',export_apply=True,
                         export_cameras=False,export_lights=False,export_animations=False,export_extras=True)
preview('Tank',(3.42,8.04,1.56),(1.18,8.56,1.04),21)
preview('Worktop',(3.24,7.36,1.71),(3.7,9.11,1.06),18)
preview('Aisle',(6.87,7.72,1.62),(1.9,8.37,.98),19)
preview('Market',(4.32,2.14,1.68),(4.29,6.34,1.11),19)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'Seafood.blend'),compress=True)

