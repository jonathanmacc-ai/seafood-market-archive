import * as T from 'three';

const host = document.querySelector('main');
const status = document.querySelector('#status');
const caption = document.querySelector('#place');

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

async function model(encoded) {
  const bytes = atob(encoded);
  const raw = new Uint8Array(bytes.length);
  for (let i = 0; i < bytes.length; i++) raw[i] = bytes.charCodeAt(i);
  const header = new DataView(raw.buffer);
  const jsonBytes = header.getUint32(12, true);
  const json = JSON.parse(new TextDecoder().decode(raw.subarray(20, 20 + jsonBytes)));
  const binary = raw.buffer.slice(28 + jsonBytes);
  const filtering = {9728: T.NearestFilter, 9729: T.LinearFilter,
    9984: T.NearestMipmapNearestFilter, 9985: T.LinearMipmapNearestFilter,
    9986: T.NearestMipmapLinearFilter, 9987: T.LinearMipmapLinearFilter};
  const wrapping = {33071: T.ClampToEdgeWrapping, 33648: T.MirroredRepeatWrapping,
    10497: T.RepeatWrapping};
  const images = await Promise.all(json.images.map(async image => {
    const view = json.bufferViews[image.bufferView];
    const buffer = binary.slice(view.byteOffset ?? 0, (view.byteOffset ?? 0) + view.byteLength);
    return createImageBitmap(new Blob([buffer], {type: image.mimeType}), {premultiplyAlpha:'none'});
  }));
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
const views = {
  walk: [pos(4.6,1.1,1.6), pos(4.6,4,1.04), '角色行走', 57],
  portrait: [pos(4.6,3,1.45), pos(4.6,1.1,.9), '睇角色', 54],
  face: [pos(4.6,2,1.5), pos(4.6,1.1,1.5), '面部近鏡', 33],
  front: [pos(5.25,-.48,1.6), pos(3.97,6.8,1.25), '魚部入口', 67],
  counter: [pos(4.32,4.81,1.87), pos(4.32,7.55,1.14), '短冰檯 · 十款魚貨', 63],
  back: [pos(.65,6.64,1.57), pos(1.16,.73,1.06), '冰檯後面望向製冰機', 69],
  prep: [pos(3.6,8.43,1.68), pos(3.65,9.25,1.14), '劏魚枱同洗魚位', 88],
  lobster: [pos(5.56,3.43,1.91), pos(7.74,4.3,1.14), '龍蝦缸同貝類', 63],
  rear: [pos(3.21,8.57,1.68), pos(4.35,.2,1.19), '由工作區望出去', 66],
  cart: [pos(8.14,8.45,1.49), pos(6.84,7.55,.61), '冰檯旁邊嘅手推車', 58],
  floor: [pos(3.67,4.05,1.45), pos(4.3,4.35,0), '方磚同去水位', 58],
  plan: [pos(4.2,4.29,17), pos(4.2,4.29,0), '俯視全場 · 撳上面嘅位置返回地面', 42],
};
const names = ['三文魚頭','三文魚腩','三文魚扒','三文魚柳','三文魚尾','灰馬頭扒','吞拿魚扒','馬交魚扒','金馬頭扒','Tilapia 魚柳（你講嘅金倉魚）'];
const stock = document.querySelector('#stock');
names.forEach((name, i) => {
  const id = 'fish' + (i+1);
  const x = 2.421 + i * .422;
  views[id] = [pos(x,6.78,1.97), pos(x,7.59,1.24), name, 43];
  stock.add(new Option((i+1) + ' · ' + name, id));
});
const obstacles = [
  [0,2.3,0,.81],[.9,2.24,.8,7.1],[2.12,6.55,6.93,8.25],
  [0,1.04,.8,1.34],[0,.58,1.38,3.5],[0,.57,5.44,6.09],
  [.18,1.92,8.84,9.6],[2.47,4.96,8.8,9.6],[5.01,7.15,8.84,9.6],
  [6.27,8.4,8.7,9.6],[6.35,6.67,4.95,5.29],[7.01,8.4,2.69,6.77],
  [6.37,7.25,2.08,3.89],[6.6,8.14,.96,2.02],[6.54,7.1,7.02,8.13],
  [0,2.13,-.88,-.06],[5.34,5.93,8.2,8.8],[1.26,1.84,8.29,8.65],
];
function canWalk(x,z,margin=.09) {
  const y = -z;
  if (x<.16 || x>8.22 || y<-.96 || y>9.33) return false;
  return !obstacles.some(([a,b,c,d]) => x>a-margin && x<b+margin && y>c-margin && y<d+margin);
}

async function main() {
  const renderer = new T.WebGLRenderer({antialias: true, powerPreference: 'low-power'});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.55));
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
    [2.83,7.16,2.32,'#ff1959',24],[4.65,7.2,2.27,'#ff1551',28],
    [6,7.2,2.32,'#ff1543',18],[3.91,8.46,2.67,'#ffe5ad',22],
    [7.61,4.58,2.48,'#ffdd9c',14],[5.2,1.12,2.58,'#e5f2ff',28],
    [4,6.71,.63,'#aedcff',1.5],
  ];
  for (const [x,y,z,c,power] of points) {
    const l = new T.PointLight(c,power*.62,7,2);
    l.position.copy(pos(x,y,z));
    scene.add(l);
  }
  const geometry = await model(document.querySelector('#scene-data').textContent.trim());
  scene.add(geometry);
  const worker = await model(document.querySelector('#worker-data').textContent.trim());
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
  actor.position.copy(pos(4.6,1.1,0));
  actor.rotation.y = Math.PI;
  actor.add(worker);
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
  let following = false;
  let focusHeight = 1.04;
  const offset = new T.Vector3();
  const follow = () => {
    offset.set(0,0,1).applyQuaternion(camera.quaternion);
    camera.position.copy(actor.position);
    camera.position.y += focusHeight;
    // Stop the camera before a wall or counter when orbiting in the narrow aisle.
    const steps = closeup ? 17 : 46;
    for (let i = 0; i < steps; i++) {
      const next = camera.position.clone().addScaledVector(offset,.05);
      if (next.y > 2.48 || next.y < .18 || (next.y < 1.5 && !canWalk(next.x,next.z))) break;
      if (next.x < .22 || next.x > 8.18 || next.z < -9.28 || next.z > 1.09) break;
      camera.position.copy(next);
    }
  };

  const overhead = [];
  geometry.traverse(ob => {
    if (!ob.isMesh) return;
    if (ob.getWorldPosition(new T.Vector3()).y > 2.02 || ob.parent.name.startsWith('Acoustic panels')) overhead.push(ob);
    if (ob.material.transparent) ob.material.side = T.FrontSide;
  });
  let plan = false;
  let closeup = false;
  const camera = new T.PerspectiveCamera(62,1,.035,38);
  camera.rotation.order = 'YXZ';
  let dirty = true;
  let standardFov = 62;
  const keys = new Set();
  const inspection = document.querySelector('#inspect');
  const slowButton = document.querySelector('#slow');
  let inspectEnabled = false;
  let fullscreenOwned = false;
  let slowWalk = false;
  const setInspect = enabled => {
    inspectEnabled = enabled;
    document.body.toggleAttribute('data-inspecting',enabled);
    inspection.textContent = enabled ? '退出檢視' : '全螢幕檢視';
    inspection.setAttribute('aria-pressed',String(enabled));
  };
  async function toggleInspect() {
    if (inspectEnabled) {
      setInspect(false);
      if (document.fullscreenElement) await document.exitFullscreen().catch(() => {});
      return;
    }
    setInspect(true);
    if (document.fullscreenEnabled && !document.fullscreenElement) {
      try {
        await document.documentElement.requestFullscreen();
        fullscreenOwned = true;
      } catch {
        // Browsers that restrict fullscreen still show the expanded inspection layout.
      }
    }
  }
  inspection.addEventListener('click', toggleInspect);
  document.addEventListener('fullscreenchange', () => {
    if (!document.fullscreenElement && fullscreenOwned) {
      fullscreenOwned = false;
      setInspect(false);
    }
  });
  slowButton.addEventListener('click', () => {
    slowWalk = !slowWalk;
    slowButton.setAttribute('aria-pressed',String(slowWalk));
  });
  const updateLens = () => {
    camera.fov = camera.aspect < 1 && plan ? Math.min(105, 42 / camera.aspect) : camera.aspect < 1
      ? Math.min(112,T.MathUtils.radToDeg(2 * Math.atan(Math.tan(T.MathUtils.degToRad(standardFov / 2)) / camera.aspect)))
      : standardFov;
    camera.updateProjectionMatrix();
  };
  const resize = () => {
    camera.aspect = host.clientWidth / host.clientHeight;
    updateLens();
    renderer.setSize(host.clientWidth,host.clientHeight);
    dirty = true;
  };
  const choose = id => {
    const [p,t,label,fov = 62] = views[id];
    plan = id === 'plan';
    closeup = id === 'face';
    following = id === 'walk' || id === 'portrait' || closeup;
    actor.visible = following;
    for (const ob of overhead) ob.visible = !plan;
    standardFov = fov;
    updateLens();
    camera.position.copy(p);
    camera.lookAt(t);
    if (following) {
      focusHeight = closeup ? 1.54 : id === 'portrait' ? .9 : 1.04;
      camera.rotation.y = actor.rotation.y + (id === 'walk' ? Math.PI : 0);
      camera.rotation.x = closeup ? 0 : id === 'portrait' ? -.25 : -.32;
      follow();
      if (id !== 'walk') stand();
    }
    if (plan) camera.rotation.set(-Math.PI/2,0,0);
    document.querySelectorAll('[data-view]').forEach(btn =>
      btn.setAttribute('aria-pressed',String(btn.dataset.view === id)));
    stock.value = id.startsWith('fish') ? id : '';
    caption.textContent = label;
    document.querySelector('.view-controls').style.display = plan ? 'none' : '';
    document.querySelector('.touch').style.display = plan ? 'none' : '';
    dirty = true;
  };
  document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => choose(b.dataset.view)));
  stock.addEventListener('change', () => {
    choose(stock.value || 'counter');
    stock.blur();
  });
  const adjustLens = amount => {
    if (plan) return;
    standardFov = T.MathUtils.clamp(standardFov + amount,20,98);
    updateLens();
    dirty = true;
  };
  document.querySelectorAll('[data-zoom]').forEach(button =>
    button.addEventListener('click', () => adjustLens(Number(button.dataset.zoom))));
  const arrows = {ArrowUp:'w', ArrowDown:'s', ArrowLeft:'a', ArrowRight:'d'};
  const heldKeys = new Set(['w','a','s','d','q','e','shift']);
  window.addEventListener('keydown', event => {
    const k = arrows[event.key] ?? event.key.toLowerCase();
    if (event.metaKey || event.ctrlKey || event.altKey) return;
    if (k === 'f' && !event.repeat) {
      event.preventDefault();
      void toggleInspect();
    }
    if (k === 'escape' && inspectEnabled && !document.fullscreenElement) setInspect(false);
    if (k === '=' || k === '+' || k === '-') {
      event.preventDefault();
      adjustLens(k === '-' ? 4 : -4);
    }
    if (!heldKeys.has(k)) return;
    event.preventDefault();
    keys.add(k);
  });
  window.addEventListener('keyup', event => keys.delete(arrows[event.key] ?? event.key.toLowerCase()));
  window.addEventListener('blur', () => keys.clear());
  const gl = renderer.domElement;
  let drag = null;
  gl.addEventListener('wheel', event => {
    if (event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    adjustLens(Math.sign(event.deltaY) * (event.deltaMode === 0 ? 2.6 : 4));
  }, {passive:false});
  gl.addEventListener('pointerdown', event => {
    if (plan || event.button !== 0 || drag) return;
    drag = [event.clientX,event.clientY,event.pointerId];
    gl.setPointerCapture(event.pointerId);
  });
  gl.addEventListener('pointermove', event => {
    if (!drag || drag[2] !== event.pointerId) return;
    camera.rotation.y -= (event.clientX-drag[0])*.004;
    camera.rotation.x = T.MathUtils.clamp(camera.rotation.x-(event.clientY-drag[1])*.004,-1.42,1.42);
    drag = [event.clientX,event.clientY,event.pointerId];
    dirty = true;
  });
  for (const type of ['pointerup','pointercancel','lostpointercapture']) {
    gl.addEventListener(type, event => {
      if (drag?.[2] === event.pointerId) drag = null;
    });
  }
  document.querySelectorAll('[data-key]').forEach(b => {
    b.addEventListener('pointerdown', event => {
      b.setPointerCapture(event.pointerId);
      keys.add(b.dataset.key);
    });
    for (const type of ['pointerup','pointercancel','lostpointercapture'])
      b.addEventListener(type, () => keys.delete(b.dataset.key));
    b.addEventListener('click', event => {
      if (!['q','e'].includes(b.dataset.key)) return;
      const step = b.dataset.key === 'e' ? .15 : -.15;
      if (following) focusHeight = T.MathUtils.clamp(focusHeight+step,.7,1.55);
      else if (!plan) camera.position.y = T.MathUtils.clamp(camera.position.y+step,.33,2.22);
      dirty = true;
    });
  });

  const observer = new ResizeObserver(resize);
  observer.observe(host);
  status.hidden = true;
  resize();
  choose('walk');
  let last = 0;
  const direction = new T.Vector3();
  const side = new T.Vector3();
  const move = new T.Vector3();
  let moving = false;
  function tick(now) {
    const dt = Math.min((now-last)*.001,.035);
    last = now;
    let stepped = false;
    if (keys.size) {
      camera.getWorldDirection(direction);
      direction.y = 0;
      direction.normalize();
      side.set(-direction.z,0,direction.x);
      move.set(0,0,0);
      move.addScaledVector(direction, Number(keys.has('w'))-Number(keys.has('s')));
      move.addScaledVector(side, Number(keys.has('d'))-Number(keys.has('a')));
      if (plan) move.set(0,0,0);
      const speed = slowWalk || keys.has('shift') ? .38 : 1.09;
      move.normalize().multiplyScalar(dt*speed);
      const location = following ? actor.position : camera.position;
      const {x,y,z} = location;
      const margin = following ? .25 : .09;
      if (!plan && canWalk(x+move.x,z,margin)) location.x += move.x;
      if (!plan && canWalk(location.x,z+move.z,margin)) location.z += move.z;
      const heightStep = Number(keys.has('e'))-Number(keys.has('q'));
      if (following) {
        focusHeight = T.MathUtils.clamp(focusHeight+dt*.68*heightStep,.7,1.55);
        if (location.x !== x || location.z !== z) {
          actor.rotation.y = Math.atan2(location.x-x,location.z-z);
          walk.weight = 1;
          oppositeStep.weight = 0;
          mixer.update(dt*speed/1.09);
          stepped = true;
        }
      } else if (!plan) camera.position.y = T.MathUtils.clamp(y+dt*.68*heightStep,.33,2.22);
      if (location.x !== x || location.z !== z || location.y !== y || heightStep) dirty = true;
    }
    if (moving && !stepped) {
      stand();
      dirty = true;
    }
    moving = stepped;
    if (dirty) {
      if (following) follow();
      renderer.render(scene,camera);
      dirty = false;
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  window.seafoodReady = true;
}

main().catch(error => {
  console.error(error);
  status.textContent = '未能載入 3D。請用支援 WebGL 2 嘅瀏覽器開啟。';
  status.dataset.error = error.message;
});
