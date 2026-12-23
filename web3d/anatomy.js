// All distances in metres, bike local axes. Rings follow the limb centreline.
// A periodic cross section and a cubic spline through successive rings give a
// continuous surface even at deep knee flexion. No per-frame geometry uploads
// other than positions and normals. UV coordinates stay fixed to the fabric.
import * as T from 'three';
const V = (...v) => new T.Vector3(...v),
  pi = Math.PI;
const X = V(1, 0, 0),
  mix = (a, b, t) => a.clone().lerp(b, t),
  C = x => new T.Color(x);
const scaleColor = (c, x) => '#' + C(c).multiplyScalar(x).getHexString();
const gauss = x => Math.exp(-x * x);
const mapCache = new Map();
/* Kleding per jaargetijde (15.4). Het lichaam blijft hetzelfde; arm, scheen en sok krijgen een andere stof en worden een
   paar millimeter dikker (dik, in m). '' = bloot vel of de zomersok. */
export const KLEDING = {
  zomer: { arm: '', been: '', sok: '', hals: '', dik: 0, schoen: '#ffffff' },
  lente: { arm: 'mouw', been: 'kniestuk', sok: '', hals: '', dik: 0.0022, schoen: '#ffffff' },
  herfst: { arm: 'mouw', been: 'beenstuk', sok: '', hals: '', dik: 0.0024, schoen: '#d9dde2' },
  winter: {
    arm: 'jasmouw',
    been: 'beenstuk',
    sok: 'overschoen',
    hals: 'col',
    dik: 0.0036,
    romp: 0.006,
    schoen: '#161b24',
  },
};
function materialFor(part, colors, w) {
  const key = JSON.stringify([part, colors, w]);
  if (!mapCache.has(key)) {
    const [base, dark, bib, skin] = colors,
      accent = w ? '#ffcd90' : '#9af2e4',
      ink = '#f6faf8';
    const can = document.createElement('canvas'),
      S = 1024,
      H = part === 'jersey' ? 1024 : 768;
    can.width = S;
    can.height = H;
    const ctx = can.getContext('2d');
    ctx.scale(S, H);
    function rect(x, y, l, h, c) {
      ctx.fillStyle = c;
      ctx.fillRect(x, y, l, h);
    }
    function band(y, h, c) {
      rect(0, y, 1, h, c);
    }
    function grad(y0, y1, ...arr) {
      const g = ctx.createLinearGradient(0, y0, 0, y1);
      arr.forEach((v, i) => g.addColorStop(i / (arr.length - 1), v));
      return g;
    }
    function text(v, x, y, h, c) {
      ctx.save();
      if (part !== 'jersey') {
        ctx.translate(x, 0);
        ctx.scale(-1, 1);
        ctx.translate(-x, 0);
      }
      ctx.scale(1 / S, 1 / H);
      ctx.fillStyle = c;
      ctx.textAlign = 'center';
      ctx.font = 'italic 900 ' + Math.round(H * h) + 'px Arial, sans-serif';
      ctx.fillText(v, x * S, y * H);
      ctx.restore();
    }
    function line(a, b, c, width = 0.002) {
      ctx.beginPath();
      ctx.moveTo(...a);
      ctx.lineTo(...b);
      ctx.lineWidth = width;
      ctx.strokeStyle = c;
      ctx.stroke();
    }
    // U=0.5 is the back panel on the torso, the outer knee on a flexed leg.
    if (part === 'jersey') {
      band(0, 1, grad(0, 1, dark, base, scaleColor(base, 1.27), dark));
      for (const s of [-1, 1]) {
        ctx.beginPath();
        ctx.moveTo(0.5 + s * 0.18, 1);
        ctx.bezierCurveTo(0.5 + s * 0.12, 0.44, 0.5 + s * 0.28, 0.36, 0.5 + s * 0.1, 0.02);
        ctx.lineTo(0.5 + s * 0.34, 0.02);
        ctx.lineTo(0.5 + s * 0.29, 1);
        ctx.closePath();
        ctx.fillStyle = dark;
        ctx.fill();
        ctx.lineWidth = 0.002;
        ctx.strokeStyle = '#ffffff55';
        ctx.stroke();
      }
      for (let i = 0; i < 30; i++)
        line([0.332, 0.251 + i * 0.003], [0.662, 0.185 + i * 0.003], i % 4 ? '#ffffff1c' : '#ffffff41', 0.0012);
      text('C U B E', 0.5, 0.345, 0.084, ink);
      text('G A R A G E F I E T S', 0.5, 0.4, 0.027, accent);
      for (const x of [0.089, 0.911]) text(x < 0.5 ? 'GF' : 'CUBE', x, 0.339, 0.043, ink);
      for (const x of [0, 0.996]) rect(x, 0, 0.004, 1, '#0e162a');
      for (const x of [0.005, 0.993]) rect(x, 0, 0.0015, 1, '#fffa');
      for (let i = 0; i < 145; i++) for (const x of [0, 0.998]) rect(x, i / 145, 0.002, 0.003, '#8595ac');
      for (let i = 0; i < 3; i++) {
        const x = 0.325 + i * 0.117;
        rect(x, 0.661, 0.116, 0.258, grad(0.661, 0.919, scaleColor(base, 0.88), dark));
        rect(x, 0.658, 0.116, 0.009, '#ffffff81');
        rect(x, 0.667, 0.116, 0.008, '#0004');
        rect(x, 0.676, 0.002, 0.241, '#0005');
        rect(x + 0.002, 0.676, 0.0015, 0.241, '#fff4');
      }
      text('GF', 0.5, 0.824, 0.046, ink);
      for (const x of [0.358, 0.595]) rect(x, 0.87, 0.045, 0.009, accent);
      band(0.938, 0.062, dark);
      band(0.95, 0.008, accent);
    } else if (part === 'bib' || part === 'leg') {
      band(0, 1, scaleColor(bib, 1.22));
      for (const x of [0.25, 0.75]) {
        rect(x - 0.11, 0, 0.22, 1, grad(0.24, 0.91, scaleColor(bib, 1.22), scaleColor(bib, 2.4)));
        for (const s of [-1, 1]) if (part === 'leg') rect(x + s * 0.11, 0.48, 0.003, 0.34, '#ffffff28');
        if (part === 'leg') text('C U B E', x, 0.66, 0.053, '#e1e9ed');
      }
      if (part === 'leg') {
        band(0.795, 0.205, bib);
        band(0.808, 0.016, base);
        band(0.84, 0.008, accent);
      }
    } else if (part === 'sleeve') {
      band(0, 1, grad(0, 0.98, base, base, dark, dark));
      for (let i = 0; i < 180; i++) rect(i / 180, 0.21, 0.002, 0.67, '#fff1');
      band(0.81, 0.021, accent);
      band(0.85, 0.009, ink);
      band(0.89, 0.11, dark);
      for (const x of [0.25, 0.75]) text('GF', x, 0.7, 0.088, ink);
    } else if (part === 'sock') {
      band(0, 1, '#f3f5f4');
      band(0.054, 0.028, dark);
      band(0.104, 0.025, base);
      for (let i = 0; i < 90; i++) rect(i / 90, 0, 0.003, 0.9, '#00112812');
      text('G F', 0.5, 0.31, 0.095, dark);
    } else if (part === 'mouw' || part === 'jasmouw') {
      // losse armstukken (voor- en najaar) of de mouw van het winterjack
      const jas = part === 'jasmouw';
      band(0, 1, jas ? grad(0, 1, dark, dark, scaleColor(dark, 1.25)) : scaleColor(bib, 1.3));
      for (let i = 0; i < 120; i++) rect(i / 120, 0, 0.0016, 1, '#ffffff0c');
      band(0.07, jas ? 0 : 0.02, accent);
      band(0.86, 0.018, jas ? '#e9eef0' : accent);
      for (const x of [0.25, 0.75]) text(jas ? 'CUBE' : 'GF', x, 0.62, 0.07, ink);
      if (jas) for (const x of [0.25, 0.75]) rect(x - 0.012, 0.12, 0.024, 0.34, base);
    } else if (part === 'beenstuk' || part === 'kniestuk') {
      const eind = part === 'kniestuk' ? 0.62 : 1;
      band(0, 1, grad(0, 1, skin, scaleColor(skin, 0.98), scaleColor(skin, 0.86)));
      band(0, eind, grad(0, 1, scaleColor(bib, 1.25), scaleColor(bib, 1.5), scaleColor(bib, 1.2)));
      for (const x of [0.25, 0.75]) rect(x - 0.004, 0, 0.008, eind, '#ffffff1c');
      if (part === 'kniestuk') band(eind - 0.03, 0.03, scaleColor(bib, 2.2));
      else for (const x of [0.25, 0.75]) rect(x - 0.03, 0.72, 0.06, 0.012, '#e9eef0');
    } else if (part === 'overschoen') {
      band(0, 1, scaleColor(bib, 1.15));
      band(0.03, 0.03, accent);
      rect(0.47, 0.1, 0.06, 0.62, '#e9eef0');
      rect(0.485, 0.1, 0.03, 0.62, scaleColor(bib, 1.1));
    } else if (part === 'col') {
      band(0, 1, grad(0, 1, scaleColor(base, 0.7), base));
      for (let i = 0; i < 26; i++) band(i / 26, 0.012, '#0002');
    } else if (part === 'neckband') {
      band(0, 1, dark);
      band(0.036, 0.054, accent);
      text('G F', 0.5, 0.68, 0.38, ink);
    } else {
      band(0, 1, grad(0, 1, scaleColor(skin, 0.77), skin, scaleColor(skin, 0.98), scaleColor(skin, 0.86)));
    }
    const pixels = ctx.getImageData(0, 0, S, H);
    let seed = 17;
    for (let i = 0; i < pixels.data.length; i += 4) {
      seed = (Math.imul(seed, 1664525) + 1013904223) | 0;
      const noise = (seed / 2147483648) * (part === 'skin' ? 2.8 : 5);
      for (let k = 0; k < 3; k++) pixels.data[i + k] += noise;
    }
    ctx.putImageData(pixels, 0, 0);
    const map = new T.CanvasTexture(can);
    map.flipY = false;
    map.colorSpace = T.SRGBColorSpace;
    map.anisotropy = 4;
    map.wrapS = T.RepeatWrapping;
    mapCache.set(key, map);
    if (mapCache.size > 32) {
      const first = mapCache.keys().next().value;
      mapCache.get(first).dispose();
      mapCache.delete(first);
    }
  }
  return new T.MeshStandardMaterial({
    map: mapCache.get(key),
    roughness: part === 'skin' ? 0.66 : 0.83,
    metalness: 0,
    side: T.DoubleSide,
  });
}
function ring(p, t, rx, back, front = back, shape = null) {
  const axis = t.clone().normalize(),
    lat = X.clone().addScaledVector(axis, -axis.x).normalize();
  return { p, lat, n: V().crossVectors(lat, axis), rx, back, front, shape };
}
function loft(group, name, n, mat, segments = 32, sub = 3, dik = 0) {
  const width = segments + 1,
    rows = (n - 1) * sub + 1,
    stride = 3 * width;
  const pos = new T.BufferAttribute(new Float32Array(rows * stride), 3);
  const uv = new T.BufferAttribute(new Float32Array(rows * width * 2), 2);
  const indices = [],
    control = new Float32Array(n * stride),
    samples = [];
  for (let i = 0; i < rows; i++) {
    const t = i / sub,
      k = Math.min(n - 2, Math.floor(t)),
      f = t - k,
      f2 = f * f,
      f3 = f * f2;
    samples.push([
      Math.max(0, k - 1) * stride,
      k * stride,
      (k + 1) * stride,
      Math.min(n - 1, k + 2) * stride,
      0.5 * (-f + 2 * f2 - f3),
      1 - 2.5 * f2 + 1.5 * f3,
      0.5 * (f + 4 * f2 - 3 * f3),
      0.5 * (f3 - f2),
    ]);
    for (let j = 0; j < width; j++) {
      const h = i * width + j;
      uv.setXY(h, j / segments, i / (rows - 1));
      if (j < segments && i < rows - 1) indices.push(h, h + 1, h + width, h + 1, h + width + 1, h + width);
    }
  }
  const geo = new T.BufferGeometry();
  geo.setIndex(indices);
  geo.setAttribute('position', pos);
  geo.setAttribute('uv', uv);
  const mesh = new T.Mesh(geo, mat);
  mesh.name = name;
  mesh.frustumCulled = false;
  mesh.castShadow = mesh.receiveShadow = true;
  mesh.userData.ownGeometry = true;
  group.add(mesh);
  const trig = Array.from({ length: width }, (_, j) => [
    Math.sin((j / segments - 0.5) * 2 * pi),
    Math.cos((j / segments - 0.5) * 2 * pi),
  ]);
  return rings => {
    if (rings.length !== n) throw Error(name + ' rings ' + rings.length + ' / ' + n);
    let k = 0;
    for (const { p, lat, n: normal, rx, back, front, shape } of rings) {
      for (const [x, z] of trig) {
        const l = (rx + dik) * x,
          d = ((z > 0 ? back : front) + dik) * z + (shape ? shape(x, z) : 0);
        control[k++] = p.x + lat.x * l + normal.x * d;
        control[k++] = p.y + lat.y * l + normal.y * d;
        control[k++] = p.z + lat.z * l + normal.z * d;
      }
    }
    let o = 0;
    for (const [a, b, c, d, wa, wb, wc, wd] of samples)
      for (let j = 0; j < stride; j++)
        pos.array[o++] = wa * control[a + j] + wb * control[b + j] + wc * control[c + j] + wd * control[d + j];
    pos.needsUpdate = true;
    geo.computeVertexNormals();
    const normals = geo.attributes.normal.array;
    for (let i = 0; i < rows; i++)
      for (let j = 0; j < 3; j++) {
        const a = i * stride + j,
          b = a + stride - 3;
        normals[a] = normals[b] = 0.5 * (normals[a] + normals[b]);
      }
  };
}
const delta = (a, b) => b.clone().sub(a).normalize();
const tilt = deg => V(0, Math.sin((deg * pi) / 180), -Math.cos((deg * pi) / 180));
export function anatomy(group, c, w) {
  const colors = [
    !c.jersey || c.jersey === '#1f6feb' ? (w ? '#da4943' : '#087b88') : c.jersey,
    !c.jersey2 || c.jersey2 === '#0b2f6b' ? (w ? '#7b203e' : '#143253') : c.jersey2,
    !c.shorts || c.shorts === '#15171a' ? '#19202d' : c.shorts,
    c.skin || '#e2b08c',
  ];
  const stof = KLEDING[c.seizoen] || KLEDING.zomer,
    dik = stof.dik,
    make = (name, n, type, m = 32, extra = 0) => loft(group, name, n, materialFor(type, colors, w), m, 3, extra);
  const pelvis = make('Bib • seat', 9, 'bib', 48),
    body = make('Aero • jersey', 14, 'jersey', 64, stof.romp),
    collar = make('Collar', 4, 'neckband'),
    neck = make('Neck', 5, stof.hals || 'skin', 32, stof.hals ? 0.005 : 0);
  const limbs = [-1, 1].map(s => ({
    s,
    leg: make('Bib • leg ' + s, 9, 'leg', 40),
    shin: make('Knee and calf ' + s, 17, stof.been || 'skin', 40, stof.been === 'beenstuk' ? dik : dik * 0.5),
    sock: make('Sock ' + s, 8, stof.sok || 'sock', 32, stof.sok ? 0.005 : dik),
    cap: make('Sleeve ' + s, 9, 'sleeve', 32, stof.romp),
    arm: make('Arm ' + s, 14, stof.arm || 'skin', 32, dik),
    cuff: make('Glove cuff ' + s, 4, 'bib', 32, dik),
  }));
  const lengths = w ? [0.426, 0.434, 0.275, 0.242] : [0.422, 0.438, 0.291, 0.258];
  function upper(ang) {
    const shift = 0.004 * Math.sin(ang),
      breathe = 0.0028 * Math.sin(ang);
    const at = (y, d, x = 0) => V(x + shift, y, -d);
    const hipY = w ? 1.048 : 1.052,
      hipD = w ? 0.224 : 0.216;
    const back = (y, d, a, rx, r, f, shape) => ring(at(y, d), tilt(a), rx, r, f, shape);
    const crease = (x, z) => -0.008 * gauss(x / 0.14) * Math.max(0, z);
    const hp = w ? 1.052 : 1;
    pelvis([
      back(0.953, 0.203, 90, 0.024, 0.024, 0.034),
      back(0.958, 0.204, 90, 0.066, 0.048, 0.067),
      back(0.971, 0.211, 90, 0.108 * hp, 0.076, 0.085, crease),
      back(1.004, 0.219, 86, 0.139 * hp, 0.098, 0.098, crease),
      back(1.047, 0.232, 76, 0.148 * hp, 0.111, 0.103, crease),
      back(1.082, 0.255, 63, 0.145 * hp, 0.116, 0.105),
      back(1.109, 0.281, 55, 0.139 * hp, 0.112, 0.104),
      back(1.135, 0.3, 51, 0.127, 0.106, 0.091),
      back(1.16, 0.33, 48, 0.09, 0.07, 0.07),
    ]);
    const shY = (w ? 1.351 : 1.389) + breathe,
      shD = w ? 0.565 : 0.583,
      span = w ? 0.153 : 0.176;
    // The lumbar arc flattens toward the shoulders. The pocket panel follows it.
    const chest = (x, z) => (z < 0 ? -(w ? 0.027 : 0.008) * gauss((Math.abs(x) - 0.405) / 0.3) * -z : 0);
    const pocket = (x, z) => (z > 0 ? 0.009 * gauss(x / 0.96) * (1 + 0.22 * Math.cos(Math.asin(x) * 17)) : 0);
    const top = (yd, dd, a, width, b, f, shape) => back(shY + yd, shD + dd, a, width, b, f, shape);
    // Hermite interpolation in the sagittal plane, from pelvis to shoulders.
    const spine = (t, rx, r, f, detail) => {
      const y = 1.099 + (shY - 0.014 - 1.099) * t * (1 + 0.35 * (1 - t));
      const d = 0.27 + (shD - 0.006 - 0.27) * t;
      return back(y, d, (Math.atan2((shY - 1.113) * (1.35 - 0.7 * t), shD - 0.276) * 180) / pi, rx, r, f, detail);
    };
    body([
      top(0.04, 0.075, 19, 0.072, 0.054, 0.072),
      top(0.025, 0.051, 21, span * 0.72, 0.075, 0.088),
      top(0.007, 0.023, 25, span * 0.99, 0.094, 0.101),
      spine(1, span * 1.043, 0.105, 0.114),
      spine(0.862, span * 1.02, 0.111, 0.118, chest),
      spine(0.728, span * 0.978, 0.114, 0.117, chest),
      spine(0.596, span * 0.905, 0.113, 0.113, w ? chest : null),
      spine(0.466, w ? 0.128 : 0.149, 0.114, 0.105),
      spine(0.352, w ? 0.12 : 0.141, 0.112, 0.1, pocket),
      spine(0.252, w ? 0.121 : 0.136, 0.111, 0.099, pocket),
      spine(0.168, w ? 0.129 : 0.136, 0.111, 0.101, pocket),
      spine(0.093, w ? 0.14 : 0.14, 0.116, 0.107, pocket),
      spine(0.035, 0.147 * hp, 0.119, 0.11, pocket),
      spine(0, 0.148 * hp, 0.118, 0.111),
    ]);
    const head = at(shY + 0.086, shD + 0.167);
    const base = at(shY + 0.008, shD + 0.047),
      slope = delta(base, head);
    const nr = w ? 0.044 : 0.049;
    neck([
      ring(base, slope, nr, 0.049),
      ring(mix(base, head, 0.38), slope, nr, 0.057),
      ring(mix(base, head, 0.66), slope, nr * 0.94, 0.056),
      ring(mix(base, head, 0.86), slope, nr * 0.98, 0.059),
      ring(head, slope, nr, 0.053),
    ]);
    collar(
      [0.55, 0.48, 0.31, 0.16].map((t, i) => ring(mix(base, head, t), slope, nr + 0.005 + i * 0.003, 0.065 + i * 0.002))
    );
    return {
      head,
      hip: s => at(hipY, hipD, (w ? 0.089 : 0.082) * s),
      shoulder: s => at(shY - 0.011, shD + 0.001, span * s),
    };
  }
  function lower(i, h, k, a, sh, e, wr) {
    const { s, leg, shin, sock, cap, arm, cuff } = limbs[i];
    const thigh = delta(h, k),
      calf = delta(k, a),
      t = (p, x, b, f, shape) => ring(mix(h, k, p), thigh, x, b, f, shape);
    const fold = thigh.dot(calf),
      bis = thigh.clone().add(calf).normalize();
    const m = w ? 0.965 : 1,
      quad = (x, z) => (z > 0 ? 0.005 * z * gauss((x * s - 0.53) / 0.34) : 0);
    leg([
      t(-0.165, 0.019, 0.016, 0.018),
      t(-0.11, 0.052, 0.054, 0.061),
      t(-0.02, 0.072, 0.084, 0.081),
      t(0.102, 0.082 * m, 0.096 * m, 0.088 * m),
      t(0.25, 0.085 * m, 0.097 * m, 0.089 * m, quad),
      t(0.412, 0.08 * m, 0.091 * m, 0.082 * m, quad),
      t(0.55, 0.073 * m, 0.082 * m, 0.074 * m, quad),
      t(0.614, 0.068 * m, 0.075 * m, 0.07 * m),
      t(0.676, 0.065 * m, 0.071 * m, 0.066 * m),
    ]);
    const c = (p, x, b, f, shape) => ring(mix(k, a, p), calf, x, b, f, shape);
    const patella = (x, z) => (z > 0 ? 0.002 * gauss(x / 0.42) * z : 0);
    const gastro = (x, z) => (z < 0 ? -0.004 * -z * gauss((x * s + 0.43) / 0.41) : 0);
    const joint = (p, rx, outer, inner, q) => ring(p, q, rx * m, outer * m, inner * m);
    const hollow = 0.037 + 0.012 * fold;
    shin([
      t(0.642, 0.061 * m, 0.065 * m, 0.061 * m),
      t(0.694, 0.063 * m, 0.068 * m, 0.064 * m),
      t(0.774, 0.058 * m, 0.063 * m, 0.058 * m, quad),
      t(0.84, 0.052 * m, 0.058 * m, 0.05 * m),
      joint(mix(h, k, 0.907), 0.05, 0.056, 0.046, mix(thigh, bis, 0.134)),
      joint(mix(h, k, 0.968), 0.051, 0.055, hollow, mix(thigh, bis, 0.47)),
      ring(k, bis, 0.051 * m, (0.046 + 0.005 * fold) * m, hollow * m, patella),
      joint(mix(k, a, 0.032), 0.049, 0.052, hollow, mix(calf, bis, 0.47)),
      joint(mix(k, a, 0.093), 0.045, 0.047, 0.041, mix(calf, bis, 0.134)),
      c(0.144, 0.041 * m, 0.042 * m, 0.045 * m),
      c(0.207, 0.044 * m, 0.041 * m, 0.056 * m, gastro),
      c(0.285, 0.049 * m, 0.039 * m, 0.061 * m, gastro),
      c(0.36, 0.05 * m, 0.038 * m, 0.067 * m, gastro),
      c(0.436, 0.049 * m, 0.039 * m, 0.065 * m, gastro),
      c(0.53, 0.043 * m, 0.037 * m, 0.053 * m),
      c(0.62, 0.036 * m, 0.034 * m, 0.042 * m),
      c(0.68, 0.031 * m, 0.03 * m, 0.033 * m),
    ]);
    sock([
      c(0.595, 0.04 * m, 0.037 * m, 0.047 * m),
      c(0.61, 0.04 * m, 0.037 * m, 0.046 * m),
      c(0.665, 0.036 * m, 0.034 * m, 0.04 * m),
      c(0.748, 0.031 * m, 0.032 * m, 0.033 * m),
      c(0.826, 0.029 * m, 0.031 * m, 0.031 * m),
      c(0.922, 0.032 * m, 0.035 * m, 0.034 * m),
      c(1, 0.033 * m, 0.041 * m, 0.037 * m),
      c(1.092, 0.029 * m, 0.046 * m, 0.034 * m),
    ]);
    const upper = delta(sh, e),
      lower = delta(e, wr),
      mid = upper.clone().add(lower).normalize(),
      r = w ? 0.855 : 1;
    const u = (p, x, b, f) => ring(mix(sh, e, p), upper, x * r, b * r, f * r);
    const l = (p, x, b, f) => ring(mix(e, wr, p), lower, x * r, b * r, f * r);
    cap([
      u(-0.174, 0.014, 0.026, 0.026),
      u(-0.132, 0.044, 0.05, 0.05),
      u(-0.047, 0.059, 0.067, 0.067),
      u(0.081, 0.061, 0.071, 0.068),
      u(0.21, 0.057, 0.063, 0.062),
      u(0.349, 0.052, 0.057, 0.057),
      u(0.47, 0.051, 0.056, 0.055),
      u(0.555, 0.049, 0.054, 0.052),
      u(0.633, 0.046, 0.048, 0.05),
    ]);
    arm([
      u(0.59, 0.043, 0.046, 0.046),
      u(0.657, 0.044, 0.047, 0.048),
      u(0.757, 0.04, 0.043, 0.045),
      u(0.865, 0.035, 0.037, 0.04),
      ring(mix(sh, e, 0.952), mix(upper, mid, 0.52), 0.035 * r, 0.034 * r, 0.037 * r),
      ring(e, mid, 0.035 * r, 0.033 * r, 0.036 * r),
      ring(mix(e, wr, 0.079), mix(lower, mid, 0.49), 0.035 * r, 0.035 * r, 0.038 * r),
      l(0.157, 0.036, 0.039, 0.038),
      l(0.258, 0.037, 0.04, 0.039),
      l(0.348, 0.037, 0.039, 0.037),
      l(0.529, 0.034, 0.036, 0.034),
      l(0.714, 0.028, 0.03, 0.029),
      l(0.874, 0.026, 0.026, 0.025),
      l(1.06, 0.029, 0.026, 0.027),
    ]);
    cuff([
      l(0.87, 0.03, 0.03, 0.029),
      l(0.89, 0.031, 0.03, 0.03),
      l(0.99, 0.034, 0.031, 0.03),
      l(1.055, 0.035, 0.031, 0.029),
    ]);
  }
  return { lengths, upper, lower };
}
