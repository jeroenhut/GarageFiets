async () => {
  // De renner moet in elke kruk- en stuurstand met de schoenplaatjes op de pedalen en de handen aan het stuur zitten.
  const g = atelier.rider,
    u = g.userData,
    m = u.model;
  const V = (...a) => g.position.clone().set(...a);
  const { updateLegs } = await import('./rider.js');
  const orig = g.position.clone(),
    rot = g.rotation.clone();
  g.position.set(1230, 190, 420);
  g.rotation.set(0.16, -1.7, -0.12, 'YXZ');
  let errorFoot = 0,
    errorGrip = 0,
    leg = 0,
    arm = 0,
    minKnee = 180,
    maxKnee = 0,
    minElbow = 180;
  const p = k => m.bot[k].getWorldPosition(V(0, 0, 0));
  const graden = (a, b, c) => (a.clone().sub(b).angleTo(c.clone().sub(b)) * 180) / Math.PI;
  for (let i = 0; i < 72; i++) {
    const a = (i * Math.PI) / 36;
    updateLegs(g, a, a * 3.48, 0.18 * Math.sin(a), 0.3 * Math.cos(a), 0.2 * Math.sin(a));
    g.updateMatrixWorld(true);
    for (const s of [-1, 1]) {
      const k = s > 0 ? 'R' : 'L',
        voet = m.bot['Voet' + k],
        plaat = u.plaatje.clone();
      plaat.x *= s;
      const foot = voet.localToWorld(plaat.sub(m.rust['Voet' + k]));
      errorFoot = Math.max(errorFoot, foot.distanceTo(u.pedals[s > 0 ? 1 : 0].localToWorld(V(0, 0.012, s * 0.044))));
      const greep = m.rust['Hand' + k].clone().applyMatrix4(u.stuur0.clone().premultiply(u.controls.matrixWorld));
      errorGrip = Math.max(errorGrip, p('Hand' + k).distanceTo(greep));
      const [heup, knie, enkel] = ['Dij', 'Scheen', 'Voet'].map(n => p(n + k)),
        [schouder, elleboog, hand] = ['Bovenarm', 'Onderarm', 'Hand'].map(n => p(n + k));
      leg = Math.max(
        leg,
        Math.abs(heup.distanceTo(knie) - m.lengte[0]),
        Math.abs(enkel.distanceTo(knie) - m.lengte[1])
      );
      arm = Math.max(
        arm,
        Math.abs(schouder.distanceTo(elleboog) - m.lengte[2]),
        Math.abs(hand.distanceTo(elleboog) - m.lengte[3])
      );
      const ang = graden(heup, knie, enkel);
      maxKnee = Math.max(maxKnee, ang);
      minKnee = Math.min(minKnee, ang);
      minElbow = Math.min(minElbow, graden(schouder, elleboog, hand));
    }
  }
  g.position.copy(orig);
  g.rotation.copy(rot);
  let meshes = 0;
  m.root.traverse(o => (meshes += o.isMesh ? 1 : 0));
  return { errorFoot, errorGrip, leg, arm, minKnee, maxKnee, minElbow, meshes };
};
