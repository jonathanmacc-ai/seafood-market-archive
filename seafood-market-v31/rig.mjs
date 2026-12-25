import {pushPose} from './trolley.mjs?v=30';
export function rig(T,worker,metres) {
  const clip=worker.animations.find(c=>c.name==='Walking')??worker.animations[0];
  const mixer=new T.AnimationMixer(worker);
  const walk=mixer.clipAction(clip).play(), oppositeStep=mixer.clipAction(clip.clone()).play();
  walk.paused=oppositeStep.paused=true;
  function neutral(){
    walk.time=.04;
    oppositeStep.time=walk.time+clip.duration/2;
    walk.weight=oppositeStep.weight=.5;
    mixer.update(0);
    worker.updateMatrixWorld(true);
  }
  neutral();
  const box=new T.Box3().setFromObject(worker,true);
  const scale=metres/(box.max.y-box.min.y);
  worker.scale.setScalar(scale);
  worker.position.y=.006-box.min.y*scale;
  worker.updateMatrixWorld(true);
  const push=pushPose(T,worker);
  // Restore both arms even if the animation mixer has cached an unchanged idle sample.
  const rest=[];
  worker.traverse(b=>{if(b.isBone)rest.push([b,b.quaternion.clone()]);});
  const stand=()=>{
    push(0);neutral();
    for(const [b,q] of rest)b.quaternion.copy(q);
    push.relaxRight();worker.updateMatrixWorld(true);
  };
  stand();
  return {worker,clip,mixer,walk,oppositeStep,stand,push,hand:worker.getObjectByName('mixamorig:RightHand')};
}
