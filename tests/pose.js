async ()=>{
 const g=atelier.rider,u=g.userData,{root,B,suit}=u.model;
 const V=(...a)=>g.position.clone().set(...a);
 const {updateLegs}=await import('./rider.js');
 const orig=g.position.clone(),rot=g.rotation.clone();
 g.position.set(1230,190,420);g.rotation.set(.16,-1.7,-.12,'YXZ');
 let errorFoot=0,errorGrip=0,leg=0,arm=0,minKnee=180,maxKnee=0;
 const lengths=suit.lengths;
 const p=b=>b.getWorldPosition(V(0,0,0));
 for(let i=0;i<72;i++){
   const a=i*Math.PI/36;
   updateLegs(g,a,a*3.48,.18*Math.sin(a));
   g.updateMatrixWorld(true);
   for(const s of [-1,1]){
     const prefix=s>0?'R_':'L_';
     const ankle=B[prefix+'Foot'],hand=B[prefix+'Hand'];
     const foot=p(ankle).add(u.offsets[s].clone().applyQuaternion(ankle.getWorldQuaternion(g.quaternion.clone())));
     errorFoot=Math.max(errorFoot,foot.distanceTo(u.pedals[s>0?1:0].localToWorld(V(0,.012,s*.044))));
     errorGrip=Math.max(errorGrip,p(hand).distanceTo(u.controls.localToWorld(u.grips[s].clone())));
     const knee=p(B[prefix+'Calf']),hip=p(B[prefix+'Thigh']),elbow=p(B[prefix+'Forearm']),shoulder=p(B[prefix+'Upperarm']);
     leg=Math.max(leg,Math.abs(hip.distanceTo(knee)-lengths[0]),Math.abs(p(ankle).distanceTo(knee)-lengths[1]));
     arm=Math.max(arm,Math.abs(shoulder.distanceTo(elbow)-lengths[2]),Math.abs(p(hand).distanceTo(elbow)-lengths[3]));
     const ang=hip.sub(knee).angleTo(p(ankle).sub(knee))*180/Math.PI;
     maxKnee=Math.max(maxKnee,ang);minKnee=Math.min(minKnee,ang);
   }
   for(const o of root.children)if(o.isMesh){
    if(!o.geometry.attributes.position.array.every(Number.isFinite))throw Error('Nonfinite: '+o.name);
   }
 }
 g.position.copy(orig);g.rotation.copy(rot);
 return {errorFoot,errorGrip,leg,arm,minKnee,maxKnee};
}
