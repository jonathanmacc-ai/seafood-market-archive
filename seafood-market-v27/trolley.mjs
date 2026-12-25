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
  // Actor-space two-bone reach. The shoulder still moves with the stride.
  // Only the raised end has a grip. The other three sides use the shelf push.
  const point = bone=>{
    const p=bone.getWorldPosition(new T.Vector3());
    return worker.parent ? worker.parent.worldToLocal(p) : p;
  };
  const palm = new T.Quaternion().setFromAxisAngle(new T.Vector3(1,0,0),Math.PI/2+.21);
  // This rig has no finger joints. Curl the fingertips in hand bind space
  // and blend back to the open glove as the worker releases the rail.
  const gloves=[];
  worker.traverse(mesh=>{
    if(!mesh.isSkinnedMesh)return;
    const g=mesh.geometry, {position,skinIndex}=g.attributes;
    const closed=position.clone();
    let changed=false;
    for(const arm of arms){
      const roll=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),-arm.sign*.82);
      arm.grip=palm.clone().multiply(roll);
      const joint=mesh.skeleton.bones.indexOf(arm.hand);
      if(joint<0)continue;
      const bind=mesh.skeleton.boneInverses[joint].clone().multiply(mesh.bindMatrix);
      const back=bind.clone().invert(),inv=roll.clone().invert(),v=new T.Vector3();
      const scale=worker.scale.x;
      for(let i=0;i<position.count;i++){
        if(skinIndex.getX(i)!==joint)continue;
        v.fromBufferAttribute(position,i).applyMatrix4(bind).multiplyScalar(scale).applyQuaternion(roll);
        if(v.y<=.123 || v.x*arm.sign<-.073)continue;
        const t=(v.y-.123)/.043, r=.043-v.z;
        v.set(v.x,.123+r*Math.sin(t),.043-r*Math.cos(t));
        v.applyQuaternion(inv).divideScalar(scale).applyMatrix4(back);
        closed.setXYZ(i,v.x,v.y,v.z);
        changed=true;
      }
    }
    if(changed){
      g.morphAttributes.position=[closed];
      mesh.updateMorphTargets();
      gloves.push(mesh);
    }
  });
  // Keep the right elbow tucked during the ordinary walk. Preserve the
  // original gait phase and thumb roll, then let the trolley reach override it.
  function relaxRight(){
    const {arm,elbow,hand}=arms[1],end=worker.getObjectByName('mixamorig:RightHandMiddle4');
    const shoulder=point(arm),e=point(elbow),w=point(hand);
    const upper=e.clone().sub(shoulder),lower=w.clone().sub(e);
    aim(arm,elbow,-.218-shoulder.x,-.209,upper.z*.87,1);
    const newElbow=point(elbow);
    aim(elbow,hand,-.267-newElbow.x,-.227,.047+(lower.z-.047)*.77,1);
    aim(hand,end,.009,-.18,.024+(lower.z-.047)*.58,.8);
  }
  const push=(amount,handle=false,lift=0)=>{
    for (const mesh of gloves) mesh.morphTargetInfluences[0]=handle?amount:0;
    if(!amount)return;
    for (const {arm,elbow,hand,sign,grip} of arms) {
      if (handle) {
        const s=point(arm), e=point(elbow), h=point(hand);
        const a=s.distanceTo(e), b=e.distanceTo(h);
        // Bar axis is at y=.991, z=.377 for a worker at the contact margin.
        const wrist=new T.Vector3(sign*.117,1.059+lift,.256);
        const d=wrist.clone().sub(s), length=d.length();
        d.normalize();
        const along=(length*length+a*a-b*b)/(2*length);
        const pole=new T.Vector3(sign*.73,-.4,-.65);
        pole.addScaledVector(d,-pole.dot(d)).normalize();
        const upper=d.multiplyScalar(along).addScaledVector(pole,Math.sqrt(Math.max(0,a*a-along*along)));
        const lower=wrist.sub(s).sub(upper);
        aim(arm,elbow,upper.x,upper.y,upper.z,amount);
        aim(elbow,hand,lower.x,lower.y,lower.z,amount);
        hand.parent.getWorldQuaternion(parentQ).invert();
        if(worker.parent) parentQ.multiply(worker.parent.quaternion);
        hand.quaternion.slerp(parentQ.multiply(grip),amount);
        continue;
      }
      aim(arm,elbow,sign*.085,-.20,.016,amount);
      aim(elbow,hand,-sign*.066,-.125,.19,amount);
    }
  };
  push.relaxRight=relaxRight;
  return push;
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
export function pushCart(box,x,y,dx,dy,fixtures,pails,freeFloor,radius=.21) {
  const [a,b,c,d]=box;
  const nx=Math.max(a-x,0)-Math.max(x-b,0), ny=Math.max(c-y,0)-Math.max(y-d,0);
  if (dx*nx+dy*ny<.21*.15*Math.hypot(dx,dy)) return null;
  for (const [vx,vy] of [[dx,dy],[dx,0],[0,dy]]) {
    if (vx*nx+vy*ny<=0) continue;
    // Advance to first contact before transferring the remaining motion.
    let lo=0,hi=1;
    for(let i=0;i<10;i++){
      const t=(lo+hi)*.5;
      if(overlaps(box,x+t*vx,y+t*vy,radius)) hi=t; else lo=t;
    }
    if (!overlaps(box,x+vx,y+vy,radius)) continue;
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
