// Each wall travels with its own finishes and fittings. Floor fixtures are not
// in these lists. Coordinates are across and along the shop, in metres.
const ceiling = new Set(['Drop ceiling','Acoustic panels','Blue soffit','Light panel','Aisle panel',
  'Track','Shade','Lamp face','Track fitting']);
const groups = [
  [[-1.35,-1.01,0,9.68], 'Left wall|left wall|Conduit|Decoration|Red decoration|Dispenser|Handset screen|Outlet|Phone|Service handset|Wash poster|Hand basin|Basin lid|Tap'],
  [[-1.24,4.99,9.23,9.74], 'Rear wall|back wall|Rinse wall|Door inset|Door window|Door pull|Service door frame|Swing door|Service door threshold|Steel seam|Scaler cable|Scaler motor|Blade|Cleaver handle'],
  [[8.33,8.55,0,11.18], 'Right wall|Right return|Lobster splashback|Wall panel line'],
  [[.03,5.7,.04,.12], 'Left window|Entrance glazing trim|Glass partition frame|Glazing upright|Transom|Transom glass'],
  [[-1.23,.06,-2,.38], 'End return|End wall'],
  [[-1.23,-.39,.36,1.52], 'Maker return|Bagging ledge'],
  [[-1.23,-.81,7.44,9.61], 'Rear pier'],
  [[-1.27,8.46,-2.4,-2.3], 'Grocery back'],
  [[4.88,4.99,9.58,11.18], 'Rear return'],
  [[4.99,8.41,10.87,11.18], 'Rear storage wall|Storage door|Alarm'],
  [[-1.22,-.80,6.09,6.23], 'Tiled divider']
];
export const bounds=groups.map(([box])=>box);
const layer=new Map(groups.flatMap(([,names],i)=>names.split('|').map(name=>[name,i+1])));
export function wallId(name) {
  const base=name.replace(/\.\d+$/,'');
  return ceiling.has(base)?-1:layer.get(base)??0;
}
// Intersect the line to the worker with each wall. Allow for shoulders,
// and wait a little longer to restore a wall when skimming past an edge.
export function crosses([a,b,c,d],x,y,u,v,hidden=false) {
  const pad=hidden?.23:.16;
  let lo=0,hi=1;
  for (const [l,r,p,delta] of [[a,b,x,u-x],[c,d,y,v-y]]) {
    if(Math.abs(delta)<1e-7){
      if(p<l-pad||p>r+pad)return false;
    } else {
      const near=(l-pad-p)/delta,far=(r+pad-p)/delta;
      lo=Math.max(lo,Math.min(near,far));
      hi=Math.min(hi,Math.max(near,far));
      if(lo>hi)return false;
    }
  }
  return true;
}
export function cutaway(shop) {
  const walls=bounds.map(()=>[]);
  shop.traverse(node=>{
    const id=wallId(node.name);
    if(id<0)node.visible=false;
    if(id>0)walls[id-1].push(node);
  });
  return (eye,player)=>{
    walls.forEach((nodes,i)=>{
      const visible=!crosses(bounds[i],eye.x,-eye.z,player.x,-player.z,!nodes[0].visible);
      if(visible!==nodes[0].visible)for(const n of nodes)n.visible=visible;
    });
  };
}
