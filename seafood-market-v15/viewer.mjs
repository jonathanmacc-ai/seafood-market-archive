import * as T from './three.module.min.js';
import { ambience } from './ambience.mjs?v=15';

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
        vec3 colour = vec3(.057,.062,.058) + reflection*vec3(1.,.94,.76) + pink*vec3(.8,.07,.13);
        gl_FragColor = vec4(colour,.27+.24*reflection+.16*pink);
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
// Footprints in shop coordinates. The two aisles meet at the end of the ice bed.
const obstacles = [
  [0,2.54,-1,.33],[2.56,3.62,-.4,.45],[3.66,4,-.2,.12],
  [3.32,3.91,.85,1.44],[0,1.04,.57,1.78],[.9,2.24,1.23,7.01],
  [0,.74,1.38,7.01],[2.11,6.29,6.31,7.65],
  [.4,1.22,7.37,9.5],[2.47,4.96,8.8,9.6],[5.01,7.15,8.84,9.6],
  [6.55,8.4,9.32,9.6],[6.57,6.83,4.97,5.27],[7,8.4,2.25,6.43],
  [6.37,7.25,2.08,3.89],[6.6,8.4,.96,2.02],[7.63,8.4,7.32,8.58],
  [5.04,5.64,8.5,9.1],[1.34,1.76,8.34,8.88],[7.88,8.28,8.78,9.18],
  [1.46,2.52,9.26,9.6],[2.64,3.26,8.58,9.13],[4.2,4.82,8.58,9.13],
];
function canWalk(x,z,margin=.2) {
  const y = -z;
  if (x<.22 || x>8.18 || y<-.96 || y>9.33 || (x<1.4 && y>7.13)) return false;
  return !obstacles.some(([a,b,c,d]) =>
    Math.hypot(Math.max(a-x,0,x-b), Math.max(c-y,0,y-d)) < margin);
}

function clearPath(from,to) {
  const steps = Math.ceil(from.distanceTo(to)/.05);
  for (let i=1; i<=steps; i++) {
    if (!canWalk(T.MathUtils.lerp(from.x,to.x,i/steps),T.MathUtils.lerp(from.z,to.z,i/steps))) return false;
  }
  return true;
}

// Find a route via the open corners of the aisle, checking each leg against the same
// footprints as the directional controls.
function walkRoute(start,end) {
  const corners = [[4.5,3],[4.5,5.5],[6.14,5.7],[6.6,6.05],[6.6,6.93],
    [6.6,8.05],[5.98,8.05],[4,8.05],[2.13,7.95],[1.7,7.6],[2.12,8.7],
    [2.78,1.8],[2.78,.7],[4.4,.68],[4.25,-.77],[5.8,1.9],[6.1,4.5]]
    .map(([x,y]) => pos(x,y,0));
  const queue = [[start]];
  const visited = new Set();
  for (const path of queue) {
    const last = path[path.length-1];
    if (clearPath(last,end)) return [...path.slice(1),end];
    for (const corner of corners) {
      if (visited.has(corner) || !clearPath(last,corner)) continue;
      visited.add(corner);
      queue.push([...path,corner]);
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
    [1.54,2.5,2.51,'#e2edff',18],[1.54,5.44,2.55,'#c3d7ff',17],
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
  const geometry = await model('./Seafood.glb?v=14');
  scene.add(geometry);
  status.textContent = '載入角色…';
  const worker = await model('./Worker.glb');
  const height = new T.Box3().setFromObject(worker, true).getSize(new T.Vector3()).y;
  worker.scale.setScalar(1.70 / height);
  const mixer = new T.AnimationMixer(worker);
  const clip = worker.animations.find(clip => clip.name === 'Walking');
  const walk = mixer.clipAction(clip).play();
  const oppositeStep = mixer.clipAction(clip.clone()).play();
  oppositeStep.paused = true;
  const stand = () => {
    // Blend opposite steps to keep both boots on the ground when stationary.
    walk.time = .04;
    oppositeStep.time = walk.time + clip.duration / 2;
    walk.weight = oppositeStep.weight = .5;
    mixer.update(0);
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
  let moveYaw = 0;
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
  let cameraDistance = 2.3;
  let gaze = 0;
  let previous = 0;
  let moving = false;
  const current = () => orders[receipt.length];
  const grams = () => selected.grams * quantity;
  const bill = () => Math.round(grams() * selected.price / 10) / 100;
  const total = () => receipt.reduce((sum, entry) => sum + entry.price, 0);
  const destination = () => pos(...stations[stage].at, 0);
  const explore = byId('explore');
  const inside = () => actor.position.z < -6.65;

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

  function updatePrompt() {
    const next = stations[stage];
    explore.textContent = inside() ? '返出嚟' : '入工作區';
    arrived = actor.position.distanceTo(destination()) < .95;
    marker.textContent = next.name;
    const label = arrived ? next.action : '行去' + next.name;
    action.innerHTML = label + ' <kbd>E</kbd>';
    byId('hint').textContent = arrived ? '已到' + next.name :
      stage === 'pick' ? '去短冰檯揀客人要嘅魚' : stage === 'weigh' ? '將魚放上電子磅，對啱重量' : '將包好嘅魚交畀' + current().customer;
  }

  function setMode(next) {
    mode = next;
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
    target.visible = walking;
    highlight.visible = false;
    marker.hidden = !walking;
    portions.clear();
    parcel.visible = stage === 'deliver' && mode !== 'done' && mode !== 'face';
    updateTicket();
    if (walking) {
      target.position.copy(destination());
      target.position.y = .015;
      const distance = destination().sub(actor.position);
      yaw = Math.atan2(-distance.x, -distance.z);
      actor.rotation.y = yaw + Math.PI;
      pitch = -.31;
      cameraDistance = 2.3;
      gaze = yaw;
      updatePrompt();
    } else if (mode === 'station') {
      actor.position.copy(destination());
      actor.rotation.y = stage === 'pick' ? Math.PI : stage === 'weigh' ? -Math.PI/2 : 0;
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
    actor.position.copy(pos(4.6,3.2,0));
    actor.rotation.y = Math.PI;
    setMode('walk');
  }

  function selectFish(index) {
    selected = products[index];
    quantity = 1;
    highlight.box.setFromObject(items[index]);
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
    if (arrived) return openStation();
    stopInput();
    route = walkRoute(actor.position,destination());
  }
  explore.addEventListener('click', () => {
    stopInput();
    route = walkRoute(actor.position,inside() ? pos(4.6,3.2,0) : pos(4.1,8.08,0));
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

  const arrows = {ArrowUp:'w', ArrowDown:'s', ArrowLeft:'a', ArrowRight:'d'};
  window.addEventListener('keydown', event => {
    if (event.ctrlKey || event.metaKey || event.altKey) return;
    const key = arrows[event.key] ?? event.key.toLowerCase();
    if (mode === 'walk' && ['w','a','s','d','shift'].includes(key)) {
      event.preventDefault();
      if (!keys.size && stickPointer === null) moveYaw = yaw;
      route = [];
      keys.add(key);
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

  window.addEventListener('blur', () => { stopInput(); route = []; });
  function moveStick(event) {
    if (event.pointerId !== stickPointer) return;
    const rect = stick.getBoundingClientRect();
    const radius = (rect.width - thumb.offsetWidth)/2;
    input.set(event.clientX-rect.left-rect.width/2, event.clientY-rect.top-rect.height/2);
    input.clampLength(0,radius);
    thumb.style.transform = `translate(${input.x}px,${input.y}px)`;
    const strength = Math.max(0,(input.length()/radius-.12)/.88);
    input.setLength(strength);
  }
  stick.addEventListener('pointerdown', event => {
    if (mode !== 'walk' || stickPointer !== null) return;
    route = [];
    stickPointer = event.pointerId;
    // Keep the steering axes stable while the camera turns during a gesture.
    moveYaw = yaw;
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
    if ((mode !== 'walk' && mode !== 'face') || drag) return;
    gl.setPointerCapture(event.pointerId);
    drag = [event.clientX,event.clientY,event.pointerId];
  });
  gl.addEventListener('pointermove', event => {
    if (!drag || drag[2] !== event.pointerId) return;
    yaw -= (event.clientX-drag[0])*.005;
    pitch = T.MathUtils.clamp(pitch-(event.clientY-drag[1])*.004, -.66, .02);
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
    if (!point || point.z > -6.5 || point.z < -7.5) return;
    const index = Math.floor((point.x-2.212)/.397);
    if (products[index]) selectFish(index);
  });

  // Keep the camera above low counters, but out of the taller fittings and walls.
  const tall = [[.16,2.54,-.47,.33],[0,1.04,.57,1.78],[6.57,6.83,4.97,5.27],
    [6.6,8.4,.96,2.02],[.4,1.22,7.37,9.5],[5.01,7.15,8.84,9.6]];
  function clearance(angle, slope) {
    const dx = Math.sin(angle);
    const dz = Math.cos(angle);
    for (let distance=0.1; distance<=2.3; distance+=.1) {
      const x = actor.position.x + dx*distance;
      const z = actor.position.z + dz*distance;
      const height = 1.06 + distance*slope;
      if (x<.17 || x>8.23 || z< -9.21 || z>1.02 || height>2.48 ||
          (height<1.42 && !canWalk(x,z,.06)) ||
          tall.some(([a,b,c,d]) => x>a-.10 && x<b+.10 && -z>c-.10 && -z<d+.10)) {
        return distance-.1;
      }
    }
    return 2.3;
  }

  function followCamera(dt) {
    // Only actual travel turns the camera. A released stick holds the last view.
    if (moving && !drag) {
      const turn = Math.atan2(Math.sin(gaze-yaw),Math.cos(gaze-yaw));
      yaw += T.MathUtils.clamp(turn*(1-Math.exp(-8*dt)),-3.8*dt,3.8*dt);
      pitch = T.MathUtils.damp(pitch,-.31,6,dt);
    }
    const slope = Math.tan(-pitch);
    let room = clearance(yaw,slope);
    if (room < 1.45 && moving && !drag) {
      // Follow an open side gradually instead of flipping to the other side of the actor.
      const left = clearance(yaw+.38,slope);
      const right = clearance(yaw-.38,slope);
      if (Math.max(left,right)>room+.25) {
        yaw += Math.sign(left-right)*Math.min(.38,2.4*dt);
        room = clearance(yaw,slope);
      }
    }
    if (moving || drag) {
      cameraDistance = Math.min(room,T.MathUtils.damp(cameraDistance,2.3,6,dt));
    }
    const distance = Math.max(.15,Math.min(room,cameraDistance));
    const rise = Math.max(distance*slope,1.32*(1-distance/1.85));
    camera.position.set(actor.position.x+Math.sin(yaw)*distance,
      1.06+rise,actor.position.z+Math.cos(yaw)*distance);
    camera.lookAt(actor.position.x,1.06,actor.position.z);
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
      if (cameraDistance < 1.6) fov = 72;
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
        if (next.x < .22 || next.x > 8.18 || next.z < -9.28 || next.z > 1.09) break;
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
      marker.hidden = point.z >= 1 || Math.abs(point.x) > .82 || Math.abs(point.y) > .77 || arrived;
      marker.style.left = (point.x+1)*50+'%';
      marker.style.top = Math.max(16,(1-point.y)*50)+'%';
    }
    return settling;
  }

  const movement = new T.Vector3();
  function step(dt) {
    if (mode !== 'walk') return false;
    const automatic = route.length > 0;
    const speed = automatic ? 2.6 : keys.has('shift') ? 2.4 : 1.65;
    if (automatic) {
      movement.subVectors(route[0],actor.position);
      if (movement.length() < .001) {
        route.shift();
        return false;
      }
    } else {
      const forward = Number(keys.has('w'))-Number(keys.has('s'))-input.y;
      const right = Number(keys.has('d'))-Number(keys.has('a'))+input.x;
      movement.set(right,0,-forward).applyAxisAngle(T.Object3D.DEFAULT_UP,moveYaw);
      if (!movement.lengthSq()) return false;
    }
    const length = movement.length();
    movement.setLength(automatic ? Math.min(dt*speed,length) : dt*speed*Math.min(1,length));
    const {x,z} = actor.position;
    if (canWalk(x+movement.x,z+movement.z)) {
      actor.position.add(movement);
    } else {
      if (canWalk(x+movement.x,z)) actor.position.x += movement.x;
      if (canWalk(actor.position.x,z+movement.z)) actor.position.z += movement.z;
    }
    if (actor.position.x === x && actor.position.z === z) {
      route = [];
      return false;
    }
    const travelled = Math.hypot(actor.position.x-x,actor.position.z-z);
    actor.rotation.y = Math.atan2(actor.position.x-x,actor.position.z-z);
    gaze = actor.rotation.y-Math.PI;
    walk.weight = 1;
    oppositeStep.weight = 0;
    mixer.update(travelled/1.35);
    if (arrived !== (actor.position.distanceTo(destination()) < .95) ||
        inside() !== (z < -6.65)) updatePrompt();
    return true;
  }

  function tick(now) {
    const dt = Math.min((now-previous)*.001,.08);
    previous = now;
    const stepped = step(dt);
    if (moving && !stepped && mode === 'walk') stand();
    const wasMoving = moving;
    moving = stepped;
    if (dirty || stepped || wasMoving) {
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
