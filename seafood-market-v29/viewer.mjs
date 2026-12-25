import {replaceCart, newCart, overlaps, localPoint, canGrip, drive, cartFits, cartRenderer, pushPose} from './trolley.mjs?v=29';
import {tankFish,swimSchool} from './swim.mjs?v=18';
import * as T from './three.module.min.js';
import { ambience } from './ambience.mjs?v=16';

const host = document.querySelector('main');
const status = document.querySelector('#status');
const byId = id => document.getElementById(id);
const products = [
  ['三文魚頭', 450, 9.8], ['三文魚腩', 150, 19.8], ['三文魚扒', 300, 24.8],
  ['三文魚柳', 250, 28.8], ['三文魚尾', 350, 16.8], ['灰馬頭扒', 200, 18.8],
  ['吞拿魚扒', 250, 32.8], ['馬交魚扒', 200, 21.8], ['金馬頭扒', 250, 26.8],
  ['Tilapia 魚柳', 200, 14.8],
].map(([name, grams, price]) => ({name, grams, price}));
const stations = {
  pick: {name:'短冰檯', action:'揀魚', at:[4.3,5.58], sign:[4.3,6.55,2.03]},
  weigh: {name:'電子磅', action:'磅重', at:[2.88,4.69], sign:[1.88,4.69,2.02]},
  deliver: {name:'交貨位', action:'交貨', at:[4.6,1.75], sign:[4.6,1.1,1.98]},
};
const money = amount => '$' + amount.toFixed(2);
const weight = grams => (grams / 1000).toFixed(2) + ' kg';

// Reflect the rectangular ceiling panels only where the floor has a water film.
function wetTileMaterial() {
  return new T.ShaderMaterial({
    transparent: true, depthWrite: false,
    vertexShader: `
      varying vec3 world;
      void main() {
        world = (modelMatrix * vec4(position,1.)).xyz;
        gl_Position = projectionMatrix * viewMatrix * vec4(world,1.);
      }`,
    fragmentShader: `
      varying vec3 world;
      float panel(vec2 p, vec2 centre) {
        vec2 d = abs(p-centre);
        return (1.-smoothstep(.38,.78,d.x))*(1.-smoothstep(.14,.52,d.y));
      }
      void main() {
        vec3 eye = normalize(cameraPosition-world);
        vec2 p = world.xz - eye.xz * (3. / max(.18,eye.y));
        vec2 ripple = vec2(sin(world.x*251.+world.z*87.),sin(world.z*188.+world.x*56.));
        p += ripple*.072;
        float reflection = panel(p,vec2(1.8,-8.4)) + panel(p,vec2(4.8,-8.4))
          + panel(p,vec2(7.2,-8.4)) + panel(p,vec2(4.8,-2.4)) + panel(p,vec2(7.2,-3.6));
        float pink = (1.-smoothstep(.06,.42,abs(p.y+6.69))) * (1.-smoothstep(2.,2.5,abs(p.x-4.36)));
        vec3 colour = vec3(.057,.062,.058) + reflection*vec3(.27,.25,.21) + pink*vec3(.22,.032,.055);
        gl_FragColor = vec4(colour,.115+.075*reflection+.045*pink);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`
  });
}

function attribute(json, binary, index) {
  const a = json.accessors[index];
  const v = json.bufferViews[a.bufferView];
  const types = {5120: Int8Array, 5121: Uint8Array, 5122: Int16Array,
    5123: Uint16Array, 5125: Uint32Array, 5126: Float32Array};
  const lengths = {SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16};
  const size = lengths[a.type];
  const C = types[a.componentType];
  const offset = (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
  if (v.byteStride && v.byteStride !== size * C.BYTES_PER_ELEMENT) {
    throw new Error('Unsupported interleaved buffer');
  }
  return new T.BufferAttribute(new C(binary, offset, a.count * size), size, a.normalized);
}

async function model(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error('HTTP ' + response.status + ' ' + path);
  const raw = new Uint8Array(await response.arrayBuffer());
  const header = new DataView(raw.buffer);
  const jsonBytes = header.getUint32(12, true);
  const json = JSON.parse(new TextDecoder().decode(raw.subarray(20, 20 + jsonBytes)));
  const binary = raw.buffer.slice(28 + jsonBytes);
  const filtering = {9728: T.NearestFilter, 9729: T.LinearFilter,
    9984: T.NearestMipmapNearestFilter, 9985: T.LinearMipmapNearestFilter,
    9986: T.NearestMipmapLinearFilter, 9987: T.LinearMipmapLinearFilter};
  const wrapping = {33071: T.ClampToEdgeWrapping, 33648: T.MirroredRepeatWrapping,
    10497: T.RepeatWrapping};
  const images = [];
  for (const image of json.images) {
    const view = json.bufferViews[image.bufferView];
    const buffer = binary.slice(view.byteOffset ?? 0, (view.byteOffset ?? 0) + view.byteLength);
    const url = URL.createObjectURL(new Blob([buffer], {type: image.mimeType}));
    try {
      const element = new Image();
      element.src = url;
      await element.decode();
      images.push(element);
    } finally {
      URL.revokeObjectURL(url);
    }
  }
  const textures = json.textures.map(data => {
    const tex = new T.Texture(images[data.source]);
    const sampler = json.samplers?.[data.sampler] ?? {};
    tex.flipY = false;
    tex.colorSpace = T.SRGBColorSpace;
    tex.wrapS = wrapping[sampler.wrapS] ?? T.RepeatWrapping;
    tex.wrapT = wrapping[sampler.wrapT] ?? T.RepeatWrapping;
    tex.minFilter = filtering[sampler.minFilter] ?? T.LinearMipmapLinearFilter;
    tex.magFilter = filtering[sampler.magFilter] ?? T.LinearFilter;
    tex.anisotropy = 4;
    tex.needsUpdate = true;
    return tex;
  });
  const mats = json.materials.map(mat => {
    if (mat.name === 'Damp porcelain') return wetTileMaterial();
    const p = mat.pbrMetallicRoughness ?? {};
    const rgba = p.baseColorFactor ?? [1, 1, 1, 1];
    const m = new T.MeshStandardMaterial({
      color: new T.Color().setRGB(...rgba.slice(0, 3)),
      map: textures[p.baseColorTexture?.index] ?? null,
      roughness: p.roughnessFactor ?? 1,
      metalness: p.metallicFactor ?? 1,
      transparent: mat.alphaMode === 'BLEND',
      opacity: rgba[3],
      side: mat.doubleSided ? T.DoubleSide : T.FrontSide,
      depthWrite: mat.alphaMode !== 'BLEND',
      alphaTest: mat.alphaMode === 'MASK' ? (mat.alphaCutoff ?? .5) : 0,
      emissive: new T.Color().setRGB(...(mat.emissiveFactor ?? [0, 0, 0])),
      emissiveIntensity: mat.extensions?.KHR_materials_emissive_strength?.emissiveStrength ?? 1,
      envMapIntensity: .60,
    });
    if(mat.name==='Speckled ceramic'){
      m.normalMap=textures[mat.normalTexture.index];
      m.normalMap.colorSpace=T.NoColorSpace;
      m.normalScale.set(.78,.78);
      m.envMapIntensity=.11;
    }
    if(mat.name==='Wood effect porcelain')m.envMapIntensity=.22;
    m.name = mat.name ?? '';
    return m;
  });
  const attribs = {POSITION: 'position', NORMAL: 'normal', TEXCOORD_0: 'uv', TEXCOORD_1: 'uv1',
    COLOR_0: 'color', JOINTS_0: 'skinIndex', WEIGHTS_0: 'skinWeight'};
  const meshes = json.meshes.map(data => {
    const group = new T.Group();
    for (const primitive of data.primitives) {
      const geo = new T.BufferGeometry();
      for (const [key, val] of Object.entries(primitive.attributes)) {
        if (attribs[key]) geo.setAttribute(attribs[key], attribute(json, binary, val));
      }
      if (primitive.indices !== undefined) geo.setIndex(attribute(json, binary, primitive.indices));
      if (!geo.attributes.normal) geo.computeVertexNormals();
      const Mesh = geo.attributes.skinIndex ? T.SkinnedMesh : T.Mesh;
      group.add(new Mesh(geo, mats[primitive.material]));
    }
    return group;
  });
  const joints = new Set(json.skins?.flatMap(skin => skin.joints));
  const nodes = json.nodes.map((data, index) => {
    const ob = joints.has(index) ? new T.Bone() : data.mesh === undefined ? new T.Group() : meshes[data.mesh].clone();
    ob.name = data.name ?? '';
    if (data.translation) ob.position.fromArray(data.translation);
    if (data.rotation) ob.quaternion.fromArray(data.rotation);
    if (data.scale) ob.scale.fromArray(data.scale);
    if (data.matrix) new T.Matrix4().fromArray(data.matrix).decompose(ob.position, ob.quaternion, ob.scale);
    return ob;
  });
  json.nodes.forEach((data, i) => data.children?.forEach(j => nodes[i].add(nodes[j])));
  const group = new T.Group();
  for (const i of json.scenes[json.scene ?? 0].nodes) group.add(nodes[i]);
  group.updateMatrixWorld();
  json.nodes.forEach((data, index) => {
    if (data.skin === undefined) return;
    const skin = json.skins[data.skin];
    const matrices = attribute(json, binary, skin.inverseBindMatrices).array;
    const inverses = skin.joints.map((_, i) => new T.Matrix4().fromArray(matrices, i * 16));
    const skeleton = new T.Skeleton(skin.joints.map(i => nodes[i]), inverses);
    for (const mesh of nodes[index].children) {
      mesh.bind(skeleton, mesh.matrixWorld);
      mesh.frustumCulled = false;
    }
  });
  group.animations = (json.animations ?? []).map(clip => {
    const tracks = clip.channels.map(({target, sampler}) => {
      const {input, output} = clip.samplers[sampler];
      const rotation = target.path === 'rotation';
      const Track = rotation ? T.QuaternionKeyframeTrack : T.VectorKeyframeTrack;
      const property = rotation ? 'quaternion' : 'position';
      return new Track(nodes[target.node].uuid + '.' + property,
        attribute(json, binary, input).array, attribute(json, binary, output).array);
    });
    return new T.AnimationClip(clip.name, -1, tracks);
  });
  return group;
}

const pos = (x, y, z) => new T.Vector3(x, z, -y);
// Shop metres. Keep both staff aisles continuous around the L-shaped ice bed.
const obstacles = [
  [-1.22,.04,-1,.30],[.04,5.69,.05,.11],[2.17,4.55,.15,.98],[4.55,5.63,.26,1.08],
  [-1.22,.83,.3,1.57],[-1.22,-.55,1.47,2.2],[-1.22,-.65,2.2,3.45],
  [-1.22,-.99,5.02,5.3],[-1.22,-.64,5.46,6.1],[-1.22,.08,7.36,9.6],
  [.94,2.3,.6,7.08],[2.11,6.29,6.31,7.65],
  [.82,.95,1.62,1.78],[.82,.95,4.82,4.98],[.82,.95,6.02,6.18],
  [.41,.83,8.34,8.88],[2.47,4.96,8.8,9.6],[5.01,7.15,8.84,9.6],
  [6.55,8.4,9.32,9.6],[6.55,6.85,4.95,5.29],[7,8.4,1.94,6.43],
  [6.44,7.26,2.1,3.89],[6.62,8.02,.96,1.96],[6.92,7.28,.4,.75],
  [5.04,5.64,8.5,9.1],
  [1.46,2.52,9.26,9.6],[2.64,3.26,8.58,9.13],[4.2,4.82,8.58,9.13],
  [6.26,6.7,8.68,9.1],
];
const pails = [[5.8,.34],[5.62,1.19],[5.265,1.19],[6.32,3.56],[-.58,5.86],
               [8.08,8.98],[8.21,.91],[8.21,1.29]];
const cartBox = newCart();
function canWalk(x,z,margin=.21) {
  return freeFloor(x,-z,margin) && !overlaps(cartBox,x,-z,margin);
}
function freeFloor(x,y,margin=.21) {
  if (x< -1 || x>8.18 || y<-.96 || y>9.33) return false;
  if (x>1.06 && x<2.11 && y>7.08 && y<7.64+margin && (y-7)*1.0576-(x-1.06)*.64<margin*Math.hypot(1.0576,.64)) return false;
  return !obstacles.some(([a,b,c,d]) =>
    Math.max(a-x,0,x-b)**2+Math.max(c-y,0,y-d)**2 < margin*margin) &&
    !pails.some(([a,b]) => (x-a)**2+(y-b)**2 < (margin+.16)**2);
}

// Use the same swept circle for joystick movement, automatic travel and shortcuts.
function clearPath(from,to) {
  const steps = Math.max(1,Math.ceil(from.distanceTo(to)/.035));
  for (let i=1; i<=steps; i++) {
    if (!canWalk(T.MathUtils.lerp(from.x,to.x,i/steps),T.MathUtils.lerp(from.z,to.z,i/steps))) return false;
  }
  return true;
}

const corners = [[4.5,3],[4.5,5.5],[6.14,5.7],[6.63,6.02],[6.63,6.93],
  [6.63,8.04],[5.98,8.04],[4,8.04],[1.78,8.14],[1.23,7.71],[.48,7.51],
  [.22,6.92],[.12,5.8],[.12,4.23],[.12,2.15],[1.22,9.03],[2.12,8.7],
  [2.78,1.8],[2.67,1.31],[4.46,1.38],[5.24,1.65],[6.21,-.36],[5.8,1.9],[6.1,4.5],
  [1.16,9.1],[2.80,-.73],[3.42,-.48],[7.36,7.04],[7.37,8.92],[6.22,.32],[7.86,.28],[5.92,3.21],[5.94,3.97]]
  .map(([x,y]) => pos(x,y,0));
function walkRoute(start,end) {
  if (clearPath(start,end)) return [end];
  const nodes = corners.slice();
  for(const u of [-.49,.49])for(const v of [-.79,.79]){
    const [x,y]=localPoint(cartBox,u,v);
    if(canWalk(x,-y))nodes.push(pos(x,y,0));
  }
  const queue = new Set([start]), distance = new Map([[start,0]]), parent = new Map();
  while (queue.size) {
    let a;
    for (const b of queue) if (!a || distance.get(b)<distance.get(a)) a=b;
    if (a===end) {
      const path=[];
      for (let p=end;p!==start;p=parent.get(p)) path.unshift(p);
      return path;
    }
    queue.delete(a);
    const next = nodes.filter(b=>a!==b && clearPath(a,b));
    for (const b of clearPath(a,end) ? [...next,end] : next) {
      const cost=distance.get(a)+a.distanceTo(b);
      if (cost >= (distance.get(b) ?? Infinity)) continue;
      parent.set(b,a);
      distance.set(b,cost);
      queue.add(b);
    }
  }
  return [];
}

async function main() {
  const renderer = new T.WebGLRenderer({antialias: true, powerPreference: 'low-power'});
  renderer.setPixelRatio(Math.min(devicePixelRatio, matchMedia('(pointer:coarse)').matches ? 1.1 : 1.55));
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = .70;
  host.prepend(renderer.domElement);
  renderer.domElement.setAttribute('aria-label', '可探索的魚部三維場景');

  const scene = new T.Scene();
  scene.background = new T.Color('#151715');
  scene.add(new T.HemisphereLight('#e2ecfb','#8c7861', .78));
  const area = new T.Scene();
  area.background = new T.Color(.15,.16,.17);
  for (const [p, s, gain] of [[pos(0,1.4,3),[2.1,.11,.17],4],[pos(0,-1,2.8),[2.4,.2,.5],2.5]]) {
    const b = new T.Mesh(new T.BoxGeometry(...s), new T.MeshBasicMaterial({color: new T.Color(gain,gain,gain)}));
    b.position.copy(p);
    area.add(b);
  }
  const pmrem = new T.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(area, .13).texture;
  pmrem.dispose();
  const points = [
    [-.1,4.2,2.78,'#fff3da',14],[1.54,2.5,2.51,'#e2edff',18],[1.54,5.44,2.55,'#c3d7ff',17],
    [2.83,6.56,2.32,'#ff1959',24],[4.65,6.6,2.27,'#ff1551',28],
    [6,6.6,2.32,'#ff1543',18],[3.91,8.46,2.67,'#ffe5ad',22],
    [7.61,4.58,2.48,'#ffdd9c',14],[5.2,1.12,2.58,'#e5f2ff',28],
    [4,6.11,.63,'#aedcff',1.5],
  ];
  for (const [x,y,z,c,power] of points) {
    const l = new T.PointLight(c,power*.62,7,2);
    l.position.copy(pos(x,y,z));
    scene.add(l);
  }
  status.textContent = '載入魚檔場景…';
  const [geometry,scan] = await Promise.all([model('./Seafood.glb?v=28'),model('./Trolley.glb?v=25')]);
  const live=tankFish(T,geometry),swim=swimSchool(T,live);
  let lastSwim=-100;
  const tankBounds=new T.Sphere(new T.Vector3(4.19,.51,-6.835),2.1);
  const frustum=new T.Frustum(),matrix=new T.Matrix4();
  const cart = replaceCart(T,geometry,scan);
  const drawCart=cartRenderer(T,cart);
  scene.add(geometry,live,cart);
  status.textContent = '載入角色…';
  const worker = await model('./Worker.glb');
  const height = new T.Box3().setFromObject(worker, true).getSize(new T.Vector3()).y;
  worker.scale.setScalar(1.70 / height);
  const posePush = pushPose(T,worker);
  let pushing=false, gripping=false, pushBlend=0;
  const mixer = new T.AnimationMixer(worker);
  const clip = worker.animations.find(clip => clip.name === 'Walking');
  const walk = mixer.clipAction(clip).play();
  walk.paused = true;
  const oppositeStep = mixer.clipAction(clip.clone()).play();
  oppositeStep.paused = true;
  const stand = () => {
    // Blend opposite steps to keep both boots on the ground when stationary.
    walk.time = .04;
    oppositeStep.time = walk.time + clip.duration / 2;
    walk.weight = oppositeStep.weight = .5;
    mixer.update(0);posePush.relaxRight();
  };
  stand();
  const actor = new T.Group();
  actor.position.copy(pos(4.6,3.2,0));
  actor.rotation.y = Math.PI;
  actor.add(worker);
  const updateSound = ambience(actor.position,byId('sound'));
  const fill = new T.PointLight(0xfff5ec, .35, 1.45, 2);
  fill.position.set(0,1.55,.67);
  actor.add(fill);
  scene.add(actor);
  const shadow = new T.Mesh(new T.CircleGeometry(.33, 32),
    new T.MeshBasicMaterial({color:0x181410, transparent:true, opacity:.25, depthWrite:false}));
  shadow.rotation.x = -Math.PI/2;
  shadow.scale.y = .68;
  shadow.position.y = .012;
  actor.add(shadow);
  const camera = new T.PerspectiveCamera(58, 1, .035, 38);
  camera.rotation.order = 'YXZ';
  const gl = renderer.domElement;
  const keys = new Set();
  const stick = byId('stick');
  const thumb = byId('thumb');
  const input = new T.Vector2();
  let stickPointer = null;
  let drag = null;
  const station = byId('station');
  const marker = byId('marker');
  const action = byId('action');
  const fish = byId('fish');
  const notice = byId('notice');
  const items = products.map((_, i) => geometry.children.find(ob => ob.name.startsWith(String(i+1).padStart(2,'0')+' · ')));
  if (items.some(item => !item)) throw new Error('Missing fish display');
  const portions = new T.Group();
  scene.add(portions);
  const parcel = new T.Group();
  const hand = worker.getObjectByName('mixamorig:RightHand');
  const plastic = new T.MeshStandardMaterial({color:0xe5f1f4, transparent:true, opacity:.42,
    roughness:.3, depthWrite:false, side:T.DoubleSide});
  const bag = new T.Mesh(new T.CylinderGeometry(.09,.12,.25,12),plastic);
  bag.scale.z = .65;
  bag.position.y = -.22;
  parcel.add(bag);
  const tie = new T.Mesh(new T.CylinderGeometry(.016,.09,.1,12),plastic);
  tie.scale.z = .65;
  tie.position.y = -.045;
  parcel.add(tie);
  const label = new T.Mesh(new T.BoxGeometry(.106,.062,.006), new T.MeshStandardMaterial({color:0xfff8eb}));
  label.position.set(0,-.17,.064);
  parcel.add(label);
  const contents = new T.Group();
  contents.position.y = -.26;
  parcel.add(contents);
  scene.add(parcel);
  const target = new T.Mesh(new T.RingGeometry(.42, .46, 64),
    new T.MeshBasicMaterial({color:0xffb744, side:T.DoubleSide}));
  target.rotation.x = -Math.PI / 2;
  scene.add(target);
  const highlight = new T.Box3Helper(new T.Box3(), 0xffc750);
  scene.add(highlight);
  let orders, receipt, selected, quantity, stage, mode, route, arrived;
  let dirty = true;
  let yaw = 0;
  let pitch = -.31;
  let savedView, stride = 0;
  let gaze = 0;
  let previous = 0;
  let moving = false;
  const current = () => orders[receipt.length];
  const grams = () => selected.grams * quantity;
  const bill = () => Math.round(grams() * selected.price / 10) / 100;
  const total = () => receipt.reduce((sum, entry) => sum + entry.price, 0);
  const destination = () => pos(...stations[stage].at, 0);
  const explore = byId('explore');
  const inside = () => actor.position.z < -6.65 || actor.position.x < .94;

  function updateTicket() {
    byId('count').textContent = receipt.length + ' / ' + orders.length + ' 單';
    byId('sales').querySelector('b').textContent = money(total());
    document.querySelectorAll('#dots i').forEach((dot,i) => dot.classList.toggle('done', i < receipt.length));
    if (!current()) return;
    byId('customer').textContent = current().customer;
    byId('number').textContent = '客單 ' + String(receipt.length+1).padStart(2,'0');
    byId('item').textContent = current().product.name;
    byId('request').textContent = '要 ' + weight(current().target) + ' · ' + money(current().product.price) + '/kg';
    byId('held').hidden = !selected || stage === 'pick';
    if (selected) byId('held').textContent = (stage === 'deliver' ? '已包好 ' : '手上有 ') + selected.name + ' × ' + quantity;
  }

  let nearBar=false, latch=0, gripStride=0;
  function inReach(){
    return canGrip(cartBox,actor.position.x,-actor.position.z,(x,y)=>
      canWalk(x,-y)&&clearPath(actor.position,pos(x,y,0)));
  }
  function toggleGrip(){
    stopInput();
    route=[];
    cartBox.v=0;cartBox.blocked=false;
    cartBox.held=!cartBox.held;
    latch=cartBox.held ? .21 : 0;
    if(cartBox.held)gripping=true;
    pushing=cartBox.held;
    parcel.visible=!cartBox.held&&stage==='deliver';
    dirty=true;
    updatePrompt();
  }
  function updatePrompt() {
    const next = stations[stage];
    explore.textContent = inside() ? '返出嚟' : '入工作區';
    arrived = actor.position.distanceTo(destination()) < .95;
    nearBar=inReach();
    explore.disabled=cartBox.held;
    byId('face').disabled=cartBox.held;
    target.visible=!cartBox.held;
    if(cartBox.held||nearBar){
      action.innerHTML=(cartBox.held?'放手':'握住扶手')+' <kbd>E</kbd>';
      byId('hint').textContent=!cartBox.held?'手推車':cartBox.blocked?'頂住咗，試吓退後轉軚':
        touchMode?'上推下拉 · 左右轉軚':'W 推 · S 拉 · A / D 轉軚';
      return;
    }
    marker.textContent = next.name;
    const label = arrived ? next.action : '行去' + next.name;
    action.innerHTML = label + ' <kbd>E</kbd>';
    byId('hint').textContent = arrived ? '已到' + next.name :
      stage === 'pick' ? '去短冰檯揀客人要嘅魚' : stage === 'weigh' ? '將魚放上電子磅，對啱重量' : '將包好嘅魚交畀' + current().customer;
  }

  function setMode(next) {
    if (mode === 'walk') savedView = {yaw,pitch};
    mode = next;
    if(mode!=='walk')releaseMouse();
    pauseLook(false);
    moving = false;
    stride = 0;
    pushBlend = 0;
    posePush(0);
    stopInput();
    route = [];
    stand();
    const walking = mode === 'walk';
    const atStation = mode === 'station';
    station.hidden = !atStation;
    byId('controls').hidden = !walking;
    explore.hidden = !walking;
    byId('help').hidden = !walking;
    stick.hidden = !walking;
    byId('face').hidden = atStation || mode === 'done';
    byId('face').textContent = mode === 'face' ? '返去行路' : '睇角色';
    byId('summary').hidden = mode !== 'done';
    byId('ticket').hidden = mode === 'done' || mode === 'face';
    actor.visible = !atStation || stage==='deliver';
    target.visible = walking;
    highlight.visible = false;
    marker.hidden = !walking;
    portions.clear();
    parcel.visible = stage === 'deliver' && mode !== 'done' && mode !== 'face';
    updateTicket();
    if (walking) {
      target.position.copy(destination());
      target.position.y = .015;
      if (savedView) ({yaw,pitch} = savedView);
      gaze = yaw;
      updatePrompt();
    } else if (mode === 'face') {
      yaw = actor.rotation.y;
      pitch = 0;
    }
    dirty = true;
  }

  function start() {
    const choices = [2,6,3,1,4,8,9,0,5,7];
    if (orders) {
      for (let i=choices.length-1; i>0; i--) {
        const j = Math.floor(Math.random()*(i+1));
        [choices[i],choices[j]] = [choices[j],choices[i]];
      }
    }
    const customers = ['陳太','何先生','林小姐'];
    const amounts = [2,3,2];
    orders = customers.map((customer,i) => {
      const product = products[choices[i]];
      return {customer, product, target:product.grams*amounts[i]};
    });
    receipt = [];
    selected = null;
    quantity = 1;
    stage = 'pick';
    Object.assign(cartBox,newCart());
    drawCart(cartBox);
    actor.position.copy(pos(4.6,3.2,0));
    mode = null;
    savedView = null;
    pitch = -.43;
    yaw = 0;
    actor.rotation.y = yaw + Math.PI;
    setMode('walk');
  }

  function selectFish(index,corner=false) {
    selected = products[index];
    quantity = 1;
    highlight.box.setFromObject(corner?geometry.getObjectByName('Corner salmon heads'):items[index]);
    highlight.visible = true;
    for (const [i, button] of Array.from(fish.children).entries()) {
      button.setAttribute('aria-pressed', String(i === index));
    }
    notice.textContent = selected.name + ' · 每件約 ' + selected.grams + ' g';
    byId('confirm').disabled = false;
    dirty = true;
  }

  products.forEach((product,index) => {
    const button = document.createElement('button');
    button.innerHTML = product.name + '<span>' + money(product.price) + '/kg</span>';
    button.addEventListener('click', () => selectFish(index));
    fish.append(button);
  });

  function showPortions() {
    portions.clear();
    const display = items[products.indexOf(selected)];
    for (let i=0; i<quantity; i++) {
      const piece = display.children[i].clone();
      piece.position.set((i%2-.5)*.16, Math.floor(i/2)*.038, 0);
      piece.rotation.set(0, i%2 ? .23 : -.23, 0);
      portions.add(piece);
    }
    portions.position.copy(pos(1.6,4.69,1.38));
    byId('quantity').textContent = quantity + ' 件';
    byId('weight').textContent = weight(grams()) + ' · ' + money(bill());
    notice.textContent = grams() === current().target ? '重量啱喇，可以包裝' :
      (grams() < current().target ? '仲差 ' : '多咗 ') + Math.abs(grams()-current().target) + ' g';
    updateTicket();
    dirty = true;
  }

  function changeQuantity(delta) {
    quantity = T.MathUtils.clamp(quantity+delta, 1, 4);
    showPortions();
  }

  function openStation() {
    setMode('station');
    fish.hidden = stage !== 'pick';
    byId('readout').hidden = stage !== 'weigh';
    byId('stationTitle').textContent = stations[stage].action;
    byId('cancel').textContent = stage === 'weigh' ? '返去揀魚' : '返回';
    byId('confirm').textContent = {pick:'拎去磅', weigh:'包裝', deliver:'收錢交貨'}[stage];
    byId('confirm').disabled = false;
    if (stage === 'pick') {
      selected = null;
      for (const button of fish.children) button.setAttribute('aria-pressed','false');
      notice.textContent = '撳冰檯上嘅魚，或者揀下面嘅魚名';
      byId('confirm').disabled = true;
    } else if (stage === 'weigh') {
      showPortions();
    } else {
      notice.textContent = current().customer + ' · ' + selected.name + ' ' + weight(grams()) + ' · ' + money(bill());
    }
  }

  function confirm() {
    if (mode !== 'station' || !selected) return;
    if (stage === 'pick') {
      if (selected !== current().product) {
        notice.textContent = '呢款係' + selected.name + '，客人要' + current().product.name + '。再揀過。';
        return;
      }
      stage = 'weigh';
    } else if (stage === 'weigh') {
      if (grams() !== current().target) {
        notice.textContent = '要 ' + weight(current().target) + '，請加減件數。';
        return;
      }
      contents.clear();
      for (const part of portions.children) {
        const piece = part.clone();
        piece.scale.multiplyScalar(.52);
        piece.position.multiplyScalar(.44);
        piece.rotation.x = Math.PI/2;
        contents.add(piece);
      }
      stage = 'deliver';
    } else {
      receipt.push({name:selected.name, price:bill()});
      selected = null;
      if (!current()) {
        setMode('done');
        byId('result').textContent = '完成 ' + receipt.length + ' 張客單 · 營業額 ' + money(total());
        byId('receipt').replaceChildren(...receipt.map(entry => {
          const row = document.createElement('li');
          row.innerHTML = '<span>' + entry.name + '</span><strong>' + money(entry.price) + '</strong>';
          return row;
        }));
        return;
      }
      stage = 'pick';
    }
    setMode('walk');
  }

  function cancel() {
    if (stage !== 'deliver') {
      selected = null;
      stage = 'pick';
    }
    setMode('walk');
  }

  function interact() {
    if (mode === 'station') return confirm();
    if (mode !== 'walk') return;
    if(cartBox.held||inReach())return toggleGrip();
    if (arrived) return openStation();
    stopInput();
    route = walkRoute(actor.position,destination());
    if (!route.length) byId('hint').textContent='條路唔通，試吓推開架車';
  }
  explore.addEventListener('click', () => {
    stopInput();
    route = walkRoute(actor.position,inside() ? pos(4.6,3.2,0) : pos(.12,2.44,0));
    if (!route.length) byId('hint').textContent='條路唔通，試吓推開架車';
  });
  action.addEventListener('click', interact);
  marker.addEventListener('click', interact);
  byId('confirm').addEventListener('click', confirm);
  byId('cancel').addEventListener('click', cancel);
  byId('restart').addEventListener('click', start);
  byId('minus').addEventListener('click', () => changeQuantity(-1));
  byId('plus').addEventListener('click', () => changeQuantity(1));
  byId('face').addEventListener('click', () => setMode(mode === 'face' ? 'walk' : 'face'));
  byId('fullscreen').hidden = !document.fullscreenEnabled;
  byId('fullscreen').addEventListener('click', async () => {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen?.();
  });
  document.addEventListener('fullscreenchange', () => {
    byId('fullscreen').textContent = document.fullscreenElement ? '退出全螢幕' : '全螢幕';
  });

  // Free look starts on hover. A movement key allows continuous rotation
  // across the edge of the display on browsers supporting pointer lock.
  const coarse=matchMedia('(pointer:coarse)');
  const help=byId('help'), normalHelp=help.textContent;
  let touchMode=coarse.matches, paused=false, lastMouse=null, locked=false;
  const lockedHere=()=>document.pointerLockElement===gl;
  function releaseMouse() {
    lastMouse=null;
    if(lockedHere()) document.exitPointerLock();
  }
  function pauseLook(value) {
    paused=value;
    lastMouse=null;
    help.textContent=value ? 'WASD 繼續行路同轉鏡頭 · E 互動' : normalHelp;
  }
  function useTouch(value){
    touchMode=value;
    if(mode==='walk') updatePrompt();
    document.documentElement.classList.toggle('touch',value);
    if(value)releaseMouse();
    else releaseStick();
    pauseLook(false);
  }
  useTouch(coarse.matches || (navigator.maxTouchPoints>0 && !matchMedia('(pointer:fine)').matches));
  coarse.addEventListener?.('change',e=>useTouch(e.matches));
  document.addEventListener('pointerdown',e=>{
    if(e.pointerType==='touch'&&!touchMode)useTouch(true);
    if(e.pointerType==='mouse'&&touchMode)useTouch(false);
  },true);
  document.addEventListener('pointerlockchange',()=>{
    const hadLock=locked;
    locked=lockedHere();
    lastMouse=null;
    if(locked && (mode!=='walk'||touchMode||paused))releaseMouse();
    if(hadLock&&!locked&&mode==='walk'&&!touchMode)pauseLook(true);
  });
  async function captureMouse(){
    if(touchMode)useTouch(false);
    if(paused)pauseLook(false);
    if(lockedHere()||!gl.requestPointerLock)return;
    try { await gl.requestPointerLock(); }
    catch { lastMouse=null; } // Hover remains available when capture is denied.
  }
  function look(dx,dy){
    if(!dx&&!dy)return;
    yaw-=dx*.005;
    pitch=T.MathUtils.clamp(pitch-dy*.004,-.66,.02);
    dirty=true;
  }
  document.addEventListener('mousemove',event=>{
    if(lockedHere()&&mode==='walk'&&!paused)look(event.movementX,event.movementY);
  });
  gl.addEventListener('pointerleave',()=>{lastMouse=null;});
  gl.addEventListener('pointermove',event=>{
    if(event.pointerType!=='mouse'||lockedHere()||paused||drag||
        (mode!=='walk'&&mode!=='face'))return;
    if(touchMode){
      if(!event.movementX&&!event.movementY)return;
      useTouch(false);
    }
    if(lastMouse)look(event.clientX-lastMouse[0],event.clientY-lastMouse[1]);
    lastMouse=[event.clientX,event.clientY];
  });

  const arrows = {ArrowUp:'w', ArrowDown:'s', ArrowLeft:'a', ArrowRight:'d'};
  window.addEventListener('keydown', event => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const key = arrows[event.key] ?? event.key.toLowerCase();
    if (mode === 'walk' && ['w','a','s','d','shift'].includes(key)) {
      event.preventDefault();
      route = [];
      keys.add(key);
      if(!event.repeat&&key!=='shift')captureMouse();
    } else if(mode==='walk'&&key==='escape'&&!touchMode){
      pauseLook(true);
      releaseMouse();
    } else if (!event.repeat && (key === 'e' || key === ' ' || key === 'enter')) {
      event.preventDefault();
      interact();
    } else if (key === 'escape' && mode === 'station') cancel();
    else if (key === 'escape' && mode === 'face') setMode('walk');
    else if (mode === 'station' && stage === 'weigh' && ['a','d','-','+','='].includes(key)) {
      changeQuantity(['a','-'].includes(key) ? -1 : 1);
    } else if (mode === 'station' && stage === 'pick' && /^[0-9]$/.test(key)) {
      selectFish((Number(key)+9)%10);
    }
  });
  window.addEventListener('keyup', event => keys.delete(arrows[event.key] ?? event.key.toLowerCase()));
  function releaseStick() {
    stickPointer = null;
    input.set(0,0);
    thumb.style.transform = '';
  }

  function stopInput() {
    keys.clear();
    releaseStick();
    drag = null;
    dirty = true;
  }

  window.addEventListener('blur', () => { stopInput(); route = []; releaseMouse(); });
  function moveStick(event) {
    if (event.pointerId !== stickPointer) return;
    const rect = stick.getBoundingClientRect();
    const radius = (rect.width - thumb.offsetWidth)/2;
    input.set(event.clientX-rect.left-rect.width/2, event.clientY-rect.top-rect.height/2);
    input.clampLength(0,radius);
    thumb.style.transform = `translate(${input.x}px,${input.y}px)`;
    const strength = Math.max(0,(input.length()/radius-.12)/.88);
    // Suppress sideways drift from a thumb a few pixels off the axis.
    if (Math.abs(input.x)<.16*Math.abs(input.y)) input.x=0;
    if (Math.abs(input.y)<.16*Math.abs(input.x)) input.y=0;
    input.setLength(strength);
  }
  stick.addEventListener('pointerdown', event => {
    if (mode !== 'walk' || stickPointer !== null) return;
    route = [];
    stickPointer = event.pointerId;
    stick.setPointerCapture(stickPointer);
    moveStick(event);
  });
  stick.addEventListener('pointermove',moveStick);
  for (const event of ['pointerup','pointercancel','lostpointercapture']) {
    stick.addEventListener(event, e => {
      if (e.pointerId === stickPointer) releaseStick();
    });
  }
  gl.addEventListener('pointerdown', event => {
    if (event.pointerType==='mouse'||(mode !== 'walk' && mode !== 'face') || drag) return;
    gl.setPointerCapture(event.pointerId);
    drag = [event.clientX,event.clientY,event.pointerId];
  });
  gl.addEventListener('pointermove', event => {
    if (!drag || drag[2] !== event.pointerId) return;
    look(event.clientX-drag[0],event.clientY-drag[1]);
    drag = [event.clientX,event.clientY,event.pointerId];
    dirty = true;
  });
  for (const event of ['pointerup','pointercancel','lostpointercapture']) {
    gl.addEventListener(event, e => {
      if (drag?.[2] !== e.pointerId) return;
      drag = null;
      dirty = true;
    });
  }
  gl.addEventListener('click', event => {
    if (mode !== 'station' || stage !== 'pick') return;
    const rect = gl.getBoundingClientRect();
    const pointer = new T.Vector2((event.clientX-rect.left)/rect.width*2-1, 1-(event.clientY-rect.top)/rect.height*2);
    const ray = new T.Raycaster();
    ray.setFromCamera(pointer,camera);
    const point = ray.ray.intersectPlane(new T.Plane(new T.Vector3(0,1,0),-1.23),new T.Vector3());
    if (point) {
      // Use the exact three edges of the fitted bed, without the adjoining salmon bay.
      const t=(point.x-1.06)/1.0576, y=-point.z;
      if(t>=0 && t<=1 && y>=7-.5*t && y<=7+.64*t) {
        selectFish(0,true);
        return;
      }
    }
    if (!point || point.z > -6.5 || point.z < -7.5) return;
    const index = Math.floor((point.x-2.212)/.397);
    if (products[index]) selectFish(index);
  });

  let boom = 2.68;
  gl.addEventListener('wheel',event=>{
    if(mode!=='walk'||!event.altKey||event.ctrlKey||event.metaKey)return;
    event.preventDefault();
    // Trackpads report pixels, some mouse wheels report lines or pages.
    const unit=event.deltaMode===1 ? 32 : event.deltaMode===2 ? host.clientHeight : 1;
    const distance=T.MathUtils.clamp(event.deltaY*unit,-240,240);
    boom=T.MathUtils.clamp(boom*Math.exp(distance*.001),1.65,3.8);
    dirty=true;
  },{passive:false});

  function followCamera(dt) {
    // Manual travel is always relative to the visible frame. The camera
    // tracks position. Only touch navigation steers the view automatically.
    if (touchMode && moving && route.length && !drag) {
      const turn = Math.atan2(Math.sin(gaze-yaw),Math.cos(gaze-yaw));
      yaw += T.MathUtils.clamp(turn*(1-Math.exp(-4.2*dt)),-2.25*dt,2.25*dt);
      pitch = T.MathUtils.damp(pitch,-.43,3.2,dt);
    }
    const distance = boom*Math.cos(pitch);
    camera.position.set(actor.position.x+Math.sin(yaw)*distance,
      1.02-boom*Math.sin(pitch),actor.position.z+Math.cos(yaw)*distance);
    camera.lookAt(actor.position.x,1.02,actor.position.z);
  }

  function placeCamera(dt) {
    const aspect = camera.aspect;
    let fov = 58;
    let settling = false;
    if (mode === 'done') return;
    if (mode === 'station') {
      if (stage === 'pick') {
        camera.position.copy(pos(4.85,4.47,2.54));
        camera.lookAt(pos(4.195,6.6,1.21));
        fov = 55;
      } else if (stage === 'weigh') {
        camera.position.copy(pos(3.46,3.12,2.13));
        camera.lookAt(pos(2.27,4.69,1.24));
        fov = 52;
      } else {
        const at = actor.position;
        camera.position.set(at.x,1.52,at.z+1.75);
        camera.lookAt(at.x,1.18,at.z);
        fov = 55;
      }
      camera.setViewOffset(host.clientWidth,host.clientHeight,0,station.offsetHeight*.5,host.clientWidth,host.clientHeight);
    } else if (mode === 'walk') {
      camera.clearViewOffset();
      followCamera(dt);

    } else {
      camera.clearViewOffset();
      camera.rotation.set(pitch,yaw,0);
      fov = 34;
      camera.position.copy(actor.position);
      camera.position.y += 1.54;
      const offset = new T.Vector3(0,0,.05).applyQuaternion(camera.quaternion);
      for (let i=0; i<17; i++) {
        const next = camera.position.clone().add(offset);
        if (next.y > 2.52 || next.y < .16 || (next.y < 1.5 && !canWalk(next.x,next.z,.09))) break;
        if (next.x < -1.01 || next.x > 8.18 || next.z < -9.28 || next.z > 1.09) break;
        camera.position.copy(next);
      }
    }
    const horizontal = mode === 'station' && stage === 'pick' ? 1.08 : .56;
    camera.fov = Math.min(126,T.MathUtils.radToDeg(2*Math.atan(Math.max(
      Math.tan(T.MathUtils.degToRad(fov/2)),horizontal/aspect))));
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    if (mode === 'walk') {
      const point = pos(...stations[stage].sign).project(camera);
      marker.hidden = cartBox.held || nearBar || point.z >= 1 || Math.abs(point.x) > .82 || Math.abs(point.y) > .77 || arrived;
      marker.style.left = (point.x+1)*50+'%';
      marker.style.top = Math.max(16,(1-point.y)*50)+'%';
    }
    return settling;
  }

  const movement = new T.Vector3();
  function step(dt) {
    pushing=false;
    if (mode !== 'walk') return false;
    if(cartBox.held){
      const q=cartBox,oldAngle=q.a,oldSteer=q.steer,oldBlocked=q.blocked;
      const x=actor.position.x,z=actor.position.z;
      const t=latch>0?Math.min(1,dt/latch):1;
      if(latch>0)latch=Math.max(0,latch-dt);
      else drive(q,Number(keys.has('w'))-Number(keys.has('s'))-input.y,
        Number(keys.has('d'))-Number(keys.has('a'))+input.x,dt,
        (pose,hx,hy)=>cartFits(pose,obstacles,pails)&&freeFloor(hx,hy));
      const [hx,hy]=localPoint(q,0,-.92);
      actor.position.lerp(pos(hx,hy,0),t);
      const align=Math.PI-q.a-actor.rotation.y;
      actor.rotation.y+=Math.atan2(Math.sin(align),Math.cos(align))*t;

      gaze=-q.a;
      if(oldSteer!==q.steer||oldAngle!==q.a||cart.position.x!==q.x||cart.position.z!==-q.y){
        drawCart(q);
        dirty=true;
      }
      pushing=gripping=true;
      const d=Math.hypot(actor.position.x-x,actor.position.z-z);
      // Short, quicker steps keep boots clear of the bottom shelf when pushing.
      gripStride=Math.min(.63,.22+.39*d/Math.max(.001,dt));
      walk.time=(walk.time+clip.duration+(q.v<0?-d:d)/(1.35*gripStride))%clip.duration;
      if(oldBlocked!==q.blocked||(z< -6.65||x<.94)!==inside())updatePrompt();
      return d>.00005;
    }
    const automatic = route.length > 0;
    const speed = automatic ? 2.6 : keys.has('shift') ? 2.4 : 1.65;
    if (automatic) {
      movement.subVectors(route[0],actor.position);
      while (movement.length()<.001) {
        route.shift();
        if (!route.length) return false;
        movement.subVectors(route[0],actor.position);
      }
    } else {
      const forward = Number(keys.has('w'))-Number(keys.has('s'))-input.y;
      const right = Number(keys.has('d'))-Number(keys.has('a'))+input.x;
      movement.set(right,0,-forward).applyAxisAngle(T.Object3D.DEFAULT_UP,yaw);
      if (!movement.lengthSq()) return false;
    }
    const length = movement.length();
    movement.setLength(automatic ? Math.min(dt*speed,length) : dt*speed*Math.min(1,length));
    const {x,z} = actor.position;
    const wasInside = inside();
    if (automatic && !clearPath(actor.position,actor.position.clone().add(movement))) {
      route=[];
      return false;
    }
    if (canWalk(x+movement.x,z+movement.z)) {
      actor.position.add(movement);
    } else if (!automatic) {
      // Advance to contact, then allow intentional glancing movement only.
      // Head-on collisions must not turn into sideways travel along the case.
      let lo=0,hi=1;
      for(let n=0;n<9;n++) {
        const t=(lo+hi)/2;
        if (canWalk(x+t*movement.x,z+t*movement.z)) lo=t;
        else hi=t;
      }
      actor.position.addScaledVector(movement,lo);
      const minSlide=.42*movement.length();
      for(const axis of ['x','z']) {
        if (Math.abs(movement[axis])<minSlide) continue;
        const end=actor.position.clone();
        end[axis]+=(1-lo)*movement[axis];
        if (canWalk(end.x,end.z)) actor.position.copy(end);
      }
    }
    if (Math.hypot(actor.position.x-x,actor.position.z-z)<.00005) {
      route = [];
      return false;
    }
    const travelled = Math.hypot(actor.position.x-x,actor.position.z-z);
    // Smooth the worker's turn separately from the camera. Sliding along a
    // fixture cannot reverse the camera because of a tiny lateral correction.
    const facing = Math.atan2(movement.x,movement.z);
    const turn = facing - actor.rotation.y;
    actor.rotation.y += T.MathUtils.clamp(Math.atan2(Math.sin(turn),Math.cos(turn)),-8*dt,8*dt);
    gaze = actor.rotation.y-Math.PI;
    walk.time = (walk.time + travelled/1.35) % clip.duration;
    if (arrived !== (actor.position.distanceTo(destination()) < .95) ||
        inside() !== wasInside || nearBar!==inReach()) updatePrompt();
    return travelled>.00005;
  }

  function tick(now) {
    const dt = Math.min((now-previous)*.001,.06);
    previous = now;
    const stepped = step(dt);
    // Blend the last stride back to a balanced stance instead of resetting the pose.
    const blending = mode === 'walk' && (stepped||stride>0||pushBlend!==(pushing?1:0));
    if (blending) {
      const goal=stepped?(pushing?gripStride:1):0;
      stride+=T.MathUtils.clamp(goal-stride,-6*dt,7*dt);
      oppositeStep.time=(walk.time+clip.duration/2)%clip.duration;
      walk.weight=.5+.5*stride;
      oppositeStep.weight=1-walk.weight;
      mixer.update(0);posePush.relaxRight();
      pushBlend=T.MathUtils.clamp(pushBlend+(pushing ? 9 : -9)*dt,0,1);
      posePush(pushBlend,gripping);
    }
    const wasMoving = moving;
    moving = stepped;
    const changed=dirty||stepped||wasMoving||blending;
    const updateTank=now-lastSwim>=1000/24 && mode==='walk'
      && frustum.setFromProjectionMatrix(matrix.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse)).intersectsSphere(tankBounds);
    if (changed||updateTank) {
      swim(now*.001);lastSwim=now;
      updateSound();
      dirty = placeCamera(dt);
      if (parcel.visible) {
        hand.getWorldPosition(parcel.position);
        parcel.rotation.y = actor.rotation.y;
        parcel.translateZ(.06);
        parcel.position.y -= .025;
      }
      renderer.render(scene,camera);
    }
    requestAnimationFrame(tick);
  }
  new ResizeObserver(() => {
    camera.aspect = host.clientWidth/host.clientHeight;
    renderer.setSize(host.clientWidth,host.clientHeight);
    dirty = true;
  }).observe(host);
  status.hidden = true;
  start();
  requestAnimationFrame(tick);
  window.seafoodReady = true;
}

main().catch(error => {
  console.error(error);
  status.textContent = '載入失敗，請重新整理。' + (error.message.startsWith('HTTP') ? ' ' + error.message : '');
  status.dataset.error = error.message;
});
