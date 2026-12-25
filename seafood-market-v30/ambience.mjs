// The listener follows the worker. Shop coordinates are in metres.
const tanks = [
  [7.05,8.4,2.72,6.42],  // Lobster tank
  [2.12,6.27,6.44,7.64], // Short counter
  [-.78,.08,7.4,9.46],   // Green tank
  [5.04,7.14,8.86,9.52], // Preparation tank
];

function levels({x,z}) {
  const y = -z;
  let distance = Infinity;
  for (const [left,right,front,back] of tanks) {
    const dx = Math.max(left-x,0,x-right);
    const dy = Math.max(front-y,0,y-back);
    distance = Math.min(distance,Math.hypot(dx,dy));
  }
  const near = 1/(1+distance*distance*.76);
  return {
    air: .61,
    electric: .4 + .23/(1+Math.hypot(x-1.35,y+.1)),
    pump: .14 + .62*near,
    water: .055 + .68*near,
  };
}

export function ambience(position,button) {
  const Audio = window.AudioContext || window.webkitAudioContext;
  const tracks = new Map();
  let context, master;
  let enabled = true;
  try { enabled = localStorage.getItem('seafood-muted') !== '1'; } catch {}

  function display() {
    button.setAttribute('aria-pressed',String(enabled));
    button.textContent = enabled ? '聲音開' : '靜音';
  }
  display();
  if (!Audio) {
    button.disabled = true;
    button.textContent = '無聲音';
    return () => {};
  }

  function update() {
    if (!tracks.size) return;
    const mix = levels(position);
    for (const [name,volume] of tracks) {
      volume.gain.setTargetAtTime(mix[name],context.currentTime,.14);
    }
  }

  async function load(name) {
    const response = await fetch('./'+name+'.wav?v=15');
    if (!response.ok) throw new Error('Audio '+response.status);
    const buffer = await context.decodeAudioData(await response.arrayBuffer());
    const source = context.createBufferSource();
    source.buffer = buffer;
    source.loop = true;
    const volume = context.createGain();
    volume.gain.value = 0;
    source.connect(volume).connect(master);
    tracks.set(name,volume);
    source.start();
    update();
  }

  function activate() {
    if (!enabled || document.hidden) return;
    if (!context) {
      context = new Audio();
      master = context.createGain();
      master.gain.value = 0;
      master.connect(context.destination);
      for (const name of Object.keys(levels(position))) {
        load(name).catch(error => console.warn('Ambience unavailable',name,error));
      }
    }
    if (context.state !== 'running') context.resume().catch(() => {});
    master.gain.setTargetAtTime(1,context.currentTime,.1);
  }

  // Safari needs the audio context to start during a real user gesture.
  function gesture(event) {
    if (event.target !== button) activate();
  }
  document.addEventListener('pointerdown',gesture,{capture:true,passive:true});
  document.addEventListener('touchend',gesture,{capture:true,passive:true});
  document.addEventListener('keydown',gesture,true);
  button.addEventListener('click',() => {
    enabled = !enabled;
    display();
    try { localStorage.setItem('seafood-muted',enabled ? '0' : '1'); } catch {}
    if (enabled) activate();
    else if (master) master.gain.setTargetAtTime(0,context.currentTime,.018);
  });
  document.addEventListener('visibilitychange',() => {
    if (!context) return;
    if (document.hidden) context.suspend().catch(() => {});
    else activate();
  });
  let tap;
  update.capture=()=>{
    if(!enabled||!context?.createMediaStreamDestination)return;
    if(!tap){tap=context.createMediaStreamDestination();master.connect(tap);}
    return tap.stream.getAudioTracks()[0]?.clone();
  };
  return update;
}
