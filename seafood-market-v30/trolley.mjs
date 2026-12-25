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
  push.phone=()=>{
    const {arm,elbow,hand}=arms[0];
    aim(arm,elbow,.035,-.24,.105,1);
    aim(elbow,hand,-.12,.17,.21,1);
    aim(hand,worker.getObjectByName('mixamorig:LeftHandMiddle4'),-.04,.1,.034,1);
    return point(hand);
  };
  push.relaxRight=relaxRight;
  return push;
}

// Shop metres: +y runs into the department, positive heading turns right.
// Rear axle .401 m aft of centre. Wheelbase measured on the scaled scan.
export const parked=[7.63,8.15,7.46,8.58];
const rear=.401, base=.911;
export function newCart(){
  return {x:7.89,y:8.02,a:0,v:0,steer:0,held:false,blocked:false,roll:[0,0,0,0]};
}
export function localPoint(q,right,forward){
  const c=Math.cos(q.a),s=Math.sin(q.a);
  return [q.x+c*right+s*forward,q.y-s*right+c*forward];
}
export function overlaps(q,x,y,r){
  const c=Math.cos(q.a),s=Math.sin(q.a),dx=x-q.x,dy=y-q.y;
  return Math.max(0,Math.abs(dx*c-dy*s)-.26)**2+Math.max(0,Math.abs(dx*s+dy*c)-.56)**2<r*r;
}
export function cartFits(q,fixtures,pails){
  const c=Math.cos(q.a),s=Math.sin(q.a),C=Math.abs(c),S=Math.abs(s);
  const w=.26*C+.56*S,h=.56*C+.26*S;
  if(q.x-w< -1.2||q.x+w>8.39||q.y-h< -1.17||q.y+h>10.87)return false;
  // Four separating axes. Do not use the enclosing AABB as a wall on a turn.
  for(const [l,r,b,t] of fixtures){
    if(q.x+w<=l||q.x-w>=r||q.y+h<=b||q.y-h>=t)continue;
    const x=q.x-(l+r)/2,y=q.y-(b+t)/2,u=(r-l)/2,v=(t-b)/2;
    if(Math.abs(x*c-y*s)<.26+u*C+v*S && Math.abs(x*s+y*c)<.56+u*S+v*C)return false;
  }
  return !pails.some(([x,y])=>overlaps(q,x,y,.16));
}
export function canGrip(q,x,y,clear){
  const [hx,hy]=localPoint(q,0,-.92);
  return Math.hypot(x-hx,y-hy)<.54 && (x-q.x)*Math.sin(q.a)+(y-q.y)*Math.cos(q.a)<-.66 && clear(hx,hy);
}
export function drive(q,forward,right,dt,fits){
  const count=Math.max(1,Math.ceil(dt*120)),h=dt/count;
  const power=Math.min(1,Math.hypot(forward,right));
  const onlyTurn=Math.abs(forward)<.025;
  const desired=power>.04?Math.atan2(1.35*right,onlyTurn?0:Math.abs(forward)):q.steer;
  const approach=(a,b,d)=>a+Math.max(-d,Math.min(d,b-a));
  q.blocked=false;
  for(let i=0;i<count;i++){
    q.steer=approach(q.steer,desired,3.9*h);
    const aligned=Math.max(0,Math.cos(q.steer-desired));
    const target=power<.04?0:power*(forward<-.025?-1:1)*aligned**4*
      (onlyTurn?(Math.abs(q.steer)>1.56?.78:0):1.1-.32*Math.abs(Math.sin(q.steer)));
    // Increasing the push takes longer than braking, particularly from rest.
    q.v=approach(q.v,target,(q.v*target<0||Math.abs(target)<Math.abs(q.v)?3.7:1.46)*h);
    if(!q.v)continue;
    const ds=q.v*h,da=ds*Math.sin(q.steer)/base,dr=ds*Math.cos(q.steer),a=q.a+da;
    const x=q.x+Math.sin(q.a+da/2)*dr+rear*(Math.sin(a)-Math.sin(q.a));
    const y=q.y+Math.cos(q.a+da/2)*dr+rear*(Math.cos(a)-Math.cos(q.a));
    const next={x,y,a};
    if(!fits(next,...localPoint(next,0,-.92))){q.v=0;q.blocked=true;continue;}
    q.x=x;q.y=y;q.a=a;
    for(let j=0;j<4;j++){
      const side=j%2?.232:-.232;
      q.roll[j]+=(j<2?ds-side*da*Math.cos(q.steer):dr-side*da)/.04935;
    }
  }
}

// Keep the rack rigid. Swivel the front forks and roll each tyre around its own hub.
export function cartRenderer(T,cart){
  const moving=[];
  const scan=cart.children[0];
  scan.position.sub(new T.Vector3(7.89,0,-8.02));
  scan.traverse(m=>{
    if(!m.isMesh||m.material.name==='Aged tubular steel')return;
    const {position:p,normal:n}=m.geometry.attributes;
    const rubber=m.material.name==='Black wheel tread';
    const groups=[[],[],[],[]];
    for(let i=0;i<p.count;i++){
      if(p.getY(i)>.13)continue;
      const j=(p.getZ(i)<0?0:2)+(p.getX(i)>0?1:0);
      if(rubber||j<2)groups[j].push(i);
    }
    moving.push({p,n,P:p.clone(),N:n.clone(),groups,rubber});
  });
  return q=>{
    cart.position.set(q.x,0,-q.y);cart.rotation.y=-q.a;
    for(const {p,n,P,N,groups,rubber} of moving){
      for(let j=0;j<4;j++){
        const sx=(j%2?1:-1)*.235,sz=j<2?-.524:.399;
        const roll=rubber?q.roll[j]:0,angle=j<2?q.steer:0;
        const c=Math.cos(angle),s=Math.sin(angle),u=Math.cos(roll),v=Math.sin(roll);
        for(const i of groups[j]){
          const x=P.getX(i)-sx,y=P.getY(i)-.05,z=P.getZ(i)-sz,t=z*u-y*v;
          p.setXYZ(i,sx+c*x-s*t,.05+y*u+z*v,sz+s*x+c*t);
          const a=N.getX(i),b=N.getY(i),d=N.getZ(i),e=d*u-b*v;
          n.setXYZ(i,c*a-s*e,b*u+d*v,s*a+c*e);
        }
      }
      p.needsUpdate=n.needsUpdate=true;
    }
  };
}
