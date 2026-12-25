// The GLB also contains rails on fixed fixtures. Only select the cart's rails.
export function replaceCart(T, shop, scan) {
  const parts = new Set(['Axle','Bare steel corner','Bent side frame','Caster pivot',
    'Cross tie','Cross tube','Fine rack','Fork','Green tool grip','Grip','Handle rise',
    'Loop','Loose tie end','Lower slat','Oxidation','Pitted metal','Rack brace',
    'Rubber wheel','Swivel plate','Wheel hub','Woven ties']);
  const cart = new T.Group();
  cart.name = 'Trolley';
  for (const part of [...shop.children]) {
    const name = part.name.replace(/\.\d+$/, '');
    if (parts.has(name) || (['Upper rail','Lower rail'].includes(name) &&
        Math.abs(part.position.x-1.06)<.001 && Math.abs(part.position.z+.48)<.001))
      shop.remove(part);
  }
  // Fit the full scan including swivel wheels to the existing physical envelope.
  const bounds = new T.Box3().setFromObject(scan,true);
  const center = bounds.getCenter(new T.Vector3());
  const size = bounds.getSize(new T.Vector3());
  const [left,right,front,back] = parked;
  const scale = Math.min((right-left-.002)/size.x,(back-front-.002)/size.z);
  scan.scale.setScalar(scale);
  scan.position.set((left+right)/2-center.x*scale,-bounds.min.y*scale,
                    -(front+back)/2-center.z*scale);
  cart.add(scan);
  return cart;
}

// Bend elbows forward while retaining the sampled stride and shoulder motion.
export function pushPose(T,worker) {
  const arms = ['Left','Right'].map((side,i)=>{
    const bone = key=>worker.getObjectByName('mixamorig:'+side+key);
    return {sign:i?-1:1,arm:bone('Arm'),elbow:bone('ForeArm'),hand:bone('Hand')};
  });
  const parentQ = new T.Quaternion(),rot = new T.Quaternion();
  const from = new T.Vector3(), to = new T.Vector3();
  function aim(bone,child,x,y,z,amount) {
    bone.parent.getWorldQuaternion(parentQ).invert();
    from.copy(child.position).normalize().applyQuaternion(bone.quaternion);
    to.set(x,y,z).normalize();
    if (worker.parent) to.applyQuaternion(worker.parent.quaternion);
    to.applyQuaternion(parentQ);
    rot.setFromUnitVectors(from,to).multiply(bone.quaternion);
    bone.quaternion.slerp(rot,amount);
  }
  return amount=>{
    for (const {arm,elbow,hand,sign} of arms) {
      aim(arm,elbow,sign*.085,-.20,.016,amount);
      aim(elbow,hand,-sign*.066,-.125,.19,amount);
    }
  };
}

// Shop coordinates, in metres. Include the handle projecting past the front bars.
export const parked = [7.63,8.15,7.46,8.58];
export function overlaps([a,b,c,d],x,y,r) {
  return Math.max(a-x,0,x-b)**2+Math.max(c-y,0,y-d)**2 < r*r;
}
export function cartFits([a,b,c,d],fixtures,pails) {
  // Keep a 73 cm walking lane beside the short counter, even after a push.
  return a>=6.29+.73 && b<=8.39 && c>=-1.17 && d<=9.54 &&
    !fixtures.some(([l,r,f,h])=>b>l && a<r && d>f && c<h) &&
    !pails.some(([x,y])=>overlaps([a,b,c,d],x,y,.16));
}
// Called only on manual contact. A glancing walk must not drag the cart.
export function pushCart(box,x,y,dx,dy,fixtures,pails,freeFloor) {
  const [a,b,c,d]=box;
  const nx=Math.max(a-x,0)-Math.max(x-b,0), ny=Math.max(c-y,0)-Math.max(y-d,0);
  if (dx*nx+dy*ny<.21*.15*Math.hypot(dx,dy)) return null;
  for (const [vx,vy] of [[dx,dy],[dx,0],[0,dy]]) {
    if (vx*nx+vy*ny<=0) continue;
    // Advance to first contact before transferring the remaining motion.
    let lo=0,hi=1;
    for(let i=0;i<10;i++){
      const t=(lo+hi)*.5;
      if(overlaps(box,x+t*vx,y+t*vy,.21)) hi=t; else lo=t;
    }
    if (!overlaps(box,x+vx,y+vy,.21)) continue;
    const length=Math.hypot(vx,vy),n=Math.ceil(length/.01);
    lo=Math.max(0,lo-.00001/length);
    let moved=0;
    for (let i=1;i<=n;i++) {
      const t=(1-lo)*.68*i/n;
      if (!cartFits([a+vx*t,b+vx*t,c+vy*t,d+vy*t],fixtures,pails) ||
          !freeFloor(x+vx*(lo+t),y+vy*(lo+t))) break;
      moved=t;
    }
    if (!moved) continue;
    const qx=x+vx*(lo+moved),qy=y+vy*(lo+moved);
    const next=[a+vx*moved,b+vx*moved,c+vy*moved,d+vy*moved];
    if(overlaps(next,qx,qy,.21))continue;
    box.splice(0,4,...next);
    return [qx,qy];
  }
  return null;
}
