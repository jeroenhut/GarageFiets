// Domaso – Livo (Lario): plaatsgebonden modellen, het meer met reflectie en animatie. Alleen voor deze rit.
import { lakeTexture, attachLake, projection, weight } from './reflection.js';
// Lario: share immutable geometry and materials, keep instance buffers per tile.
import * as gpu from './gpu.js';
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
const source = new URL('./packs/lario/models/', import.meta.url);
const assets = new Map(),
  time = { value: 0 },
  light = { value: new T.Vector3() };
let ready;
/** Water van het Comomeer in het klassieke beeld. */
function water(panorama) {
  return new T.ShaderMaterial({
    side: T.DoubleSide,
    uniforms: {
      bank: { value: lakeTexture() },
      mirrorVP: { value: projection },
      shore: weight,
      t: time,
      sun: light,
      panorama: { value: panorama },
    },
    vertexShader: `varying vec3 world;
      void main(){world=(modelMatrix*vec4(position,1.)).xyz;
      gl_Position=projectionMatrix*viewMatrix*vec4(world,1.);}`,
    fragmentShader: `uniform mat4 mirrorVP; uniform sampler2D bank; uniform float shore; uniform float t; uniform vec3 sun; uniform sampler2D panorama; varying vec3 world;
      void main(){
        vec3 eye=normalize(cameraPosition-world);
        float dist=length(cameraPosition-world);
        vec2 p=world.xz;
        vec2 slope=.034*vec2(sin(dot(p,vec2(.51,1.92))+t*.93)+cos(dot(p,vec2(1.3,1.9))-t*1.1),
                            sin(dot(p,vec2(-.37,2.2))+t)+sin(p.y*.59-t*.4));
        slope+=.019*vec2(cos(p.x*3.1+p.y*7.3+t*2.),sin(p.x*2.-p.y*9.7+t*2.7))*(1.-smoothstep(20.,230.,dist));
        vec3 n=normalize(vec3(slope.x,1.,slope.y));
        vec3 reflected=reflect(-eye,n);
        float f=pow(1.-clamp(dot(n,eye),0.,1.),4.);
        vec3 col=mix(vec3(.015,.23,.27),vec3(.012,.097,.192),smoothstep(0.,900.,dist));
        col=mix(col,vec3(.135,.37,.54),.65*f);
        float glint=max(dot(reflected,sun),0.);
        col+=vec3(1.,.86,.55)*(2.8*pow(glint,620.)+.24*pow(glint,30.));
        float bands=.49+.47*sin(reflected.x*7.7+reflected.z*3.1)+.14*sin(reflected.x*25.);
        float rim=smoothstep(.09,.29,reflected.y-.12*bands);
        float rot=atan(sun.x,sun.z)-.975;
        vec2 st=vec2(fract(.5-(atan(reflected.z,reflected.x)+rot)*.15915494),.5+asin(clamp(reflected.y,.015,.99))*.31830988);
        vec3 sky=min(texture2D(panorama,st).rgb,vec3(2.));
        float amber=1.-smoothstep(.08,.51,sun.y);
        vec3 reflection=mix(vec3(.029,.095,.105),sky*mix(vec3(.77,.94,1.),vec3(1.,.51,.27),amber),rim);
        reflection+=vec3(.19,.084,.026)*amber;
        vec4 mirror=mirrorVP*vec4(world,1.);
        vec2 stMirror=.5+.5*mirror.xy/max(.001,mirror.w)+slope*vec2(.068,.27);
        vec2 bounds=min(stMirror,1.-stMirror);
        float mask=shore*smoothstep(0.,.04,min(bounds.x,bounds.y));
        reflection=mix(reflection,min(texture2D(bank,stMirror).rgb,vec3(2.)),mask);
        col=mix(col,reflection,.20+.59*f);
        float ripples=sin(p.x*.89+p.y*1.841+slope.y*17.+t*.73)*sin(p.x*3.48-p.y*.48-t);
        col+=.041*ripples*exp(-dist*.006);
        col+=vec3(.55,.65,.6)*smoothstep(.85,1.,ripples)*exp(-dist*.013);
        col+=.011*sin(dot(p,vec2(.19,.27))+slope.y*11.+t*.32)*exp(-dist*.002);
        col=mix(col,vec3(.53,.71,.86),smoothstep(700.,12000.,dist));
        gl_FragColor=vec4(col,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  });
}
/** Laadt de modellen van Domaso, één keer. */
export async function loadLario(bark, panorama) {
  if (!ready)
    ready = (async () => {
      const list = await (await fetch(new URL('catalog.json', source))).json();
      const extra = await (await fetch(new URL('../catalog.json', source))).json();
      for (const a of extra.assets) list[a.id] = { ...list[a.id], ...a };
      const loader = new GLTFLoader();
      await Promise.all(
        [...Object.keys(list), 'Lago'].map(async name => {
          const g = await loader.loadAsync(new URL(name + '.glb', source).href);
          const m = g.scene.children[0];
          m.material.side = list[name]?.doubleSided === false ? T.FrontSide : T.DoubleSide;
          if (name === 'Lago') m.material = gpu.active ? gpu.water(panorama) : water(panorama);
          if (list[name]?.alphaMask) {
            const mat = m.material;
            gpu.wind(mat, 0.011);
            gpu.trunk(mat, bark);
            mat.alphaTest = 0.36;
            mat.roughness = 0.94;
            mat.map.anisotropy = 4;
            mat.shadowSide = T.DoubleSide;
            mat.onBeforeCompile = shader => {
              shader.uniforms.brezza = time;
              shader.uniforms.barkL = { value: bark };
              shader.vertexShader =
                'varying vec3 natura;uniform float brezza;\n' +
                shader.vertexShader.replace(
                  '#include <begin_vertex>',
                  `#include <begin_vertex>
            #ifdef USE_INSTANCING
              natura=position;float peso=smoothstep(.4,8.,position.y);
              float zona=dot(instanceMatrix[3].xz,vec2(.3,.4));
              transformed.x+=peso*.088*sin(brezza*1.16+zona+position.y*.25);
              transformed.z+=peso*.052*sin(brezza*1.41+zona);
            #endif`
                );
              shader.fragmentShader =
                'varying vec3 natura;uniform sampler2D barkL;\n' +
                shader.fragmentShader
                  .replace(
                    '#include <map_fragment>',
                    `#include <map_fragment>
            if(vMapUv.y>.95 && vMapUv.x<.05){
              vec3 fibre=texture2D(barkL,vec2(natura.x+natura.z*.61,natura.y)*.54).rgb;
              diffuseColor.rgb*=vec3(.39)+fibre*4.8;
            }`
                  )
                  .replace(
                    '#include <normal_fragment_begin>',
                    T.ShaderChunk.normal_fragment_begin.replace(
                      'float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;',
                      'float faceDirection = 1.0;'
                    )
                  );
            };
          }
          if (/^(Davanzale|Glicine|Vigna|Fioriera|Gerani)$/.test(name)) {
            const alt = await loader.loadAsync(new URL('../lod/' + name + '.glb', source).href);
            m.userData.low = alt.scene.children[0].geometry;
            alt.scene.children[0].material.dispose();
          }
          assets.set(name, m);
        })
      );
    })().catch(e => {
      ready = null;
      throw e;
    });
  return ready;
}
/** Zet de modellen van Domaso in een tegel. */
export function placeLario(group, instances) {
  const transform = new T.Object3D();
  for (const [name, rows] of Object.entries(instances)) {
    if (!rows.length) continue;
    const asset = assets.get(name);
    if (!asset) continue;
    const nearby = /^(Davanzale|Balcone|Glicine|Vigna|Fioriera|Gerani|Oleandro|Portale|Tenda)/.test(name);
    if (nearby && rows.length > 1) {
      const parts = new Map();
      for (const row of rows) {
        const size = asset.userData.low ? 38 : 85;
        const id = Math.floor(row[0] / size) + ',' + Math.floor(row[2] / size);
        if (!parts.has(id)) parts.set(id, []);
        parts.get(id).push(row);
      }
      if (parts.size > 1) {
        for (const sub of parts.values()) placeLario(group, { [name]: sub });
        continue;
      }
    }
    const mesh = name === 'Lago' ? asset.clone() : new T.InstancedMesh(asset.geometry, asset.material, rows.length);
    mesh.userData.shared = true;
    if (mesh.isInstancedMesh) {
      for (const [i, [x, y, z, angle, size, pitch = 0]] of rows.entries()) {
        transform.position.set(x, y, z);
        transform.rotation.set(0, angle, pitch, 'YXZ');
        transform.scale.setScalar(size);
        if (name === 'Barriera') transform.scale.set(size, 1, 1);
        transform.updateMatrix();
        mesh.setMatrixAt(i, transform.matrix);
      }
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.computeBoundingSphere();
      if (nearby) (group.userData.details ||= []).push({ mesh, high: asset.geometry, low: asset.userData.low });
    }
    mesh.name = 'Lario_' + name;
    group.add(mesh);
    if (name === 'Lago') attachLake(mesh);
  }
}
export function animateLario(now, dir) {
  time.value = now * 0.001;
  light.value.copy(dir);
}

export function detailRange(group, x, z, range) {
  for (const { mesh: m, high, low } of group.userData.details || []) {
    const s = m.boundingSphere,
      c = s.center;
    const d2 = (x - c.x) ** 2 + (z - c.z) ** 2;
    m.visible = d2 < (range + s.radius) ** 2;
    if (low && m.visible) m.geometry = d2 > (39 + s.radius) ** 2 ? low : high;
  }
}
let cluster;
export function canopy() {
  const m = assets.get('Platano');
  return (cluster ||= [{ parts: [{ geo: m.geometry, mat: m.material }] }]);
}

// The original map stores each 4.2 m retaining wall separately. Join nearby
// section ends, drape the coping over the rise and sink the footing into the bank.
export function retaining(group, inst, stone) {
  if (!inst.wall?.length) return;
  const bank = inst.wall.filter(a => a.length === 6 && a[5] > 0);
  if (!bank.length) return;
  inst.wall = inst.wall.filter(a => a.length !== 6 || !(a[5] > 0));
  const points = [],
    colors = [],
    uv = [],
    ends = [];
  const V = T.Vector3;
  const rows = bank.map(([x, y, z, len, t, h]) => {
    const f = new V(Math.cos(t), 0, -Math.sin(t)),
      n = new V(-f.z, 0, f.x);
    return [-1, 1].map(side => {
      const pos = new V(x, y, z).addScaledVector(f, side * len * 0.5);
      const e = { pos, n: n.clone(), f: f.clone().multiplyScalar(side), base: y - 0.78, top: y + 1.1 * h };
      ends.push(e);
      return e;
    });
  });
  for (const a of ends) {
    if (a.joined) continue;
    let dist = 1.95,
      best;
    for (const b of ends) {
      if (a === b || b.joined || a.f.dot(b.f) > -0.72 || Math.abs(a.base - b.base) > 1.65) continue;
      const d = Math.hypot(a.pos.x - b.pos.x, a.pos.z - b.pos.z);
      if (d < dist) {
        dist = d;
        best = b;
      }
    }
    const b = best;
    if (!b) continue;
    b.pos.copy(a.pos.lerp(b.pos, 0.5));
    a.top = b.top = (a.top + b.top) * 0.5;
    a.base = b.base = (a.base + b.base) * 0.5;
    const flip = a.n.dot(b.n) < 0;
    a.n.addScaledVector(b.n, flip ? -1 : 1).normalize();
    b.n.copy(a.n).multiplyScalar(flip ? -1 : 1);
    a.joined = b.joined = true;
  }
  function quad(a, b, c, d, light) {
    for (const v of [a, b, c, a, c, d]) {
      points.push(v.x, v.y, v.z);
      colors.push(light, light * 0.935, light * 0.807);
      uv.push(v.x + v.z, v.y);
    }
  }
  function ring(e, h, w) {
    return [-w, w].map(side => e.pos.clone().addScaledVector(e.n, side).setY(h));
  }
  for (const [a, b] of rows) {
    for (const cap of [false, true]) {
      const w = cap ? 0.282 : 0.226;
      const [p, q] = ring(a, cap ? a.top - 0.13 : a.base, w),
        [r, s] = ring(b, cap ? b.top - 0.13 : b.base, w);
      const [P, Q] = ring(a, cap ? a.top : a.top - 0.12, w),
        [R, S] = ring(b, cap ? b.top : b.top - 0.12, w);
      const light = cap ? 1.39 : 1.04;
      quad(q, s, S, Q, light);
      quad(r, p, P, R, light);
      quad(P, Q, S, R, light + 0.16);
      if (!a.joined) quad(p, q, Q, P, light);
      if (!b.joined) quad(s, r, R, S, light);
    }
  }
  const geo = new T.BufferGeometry();
  for (const [k, v, n] of [
    ['position', points, 3],
    ['color', colors, 3],
    ['uv', uv, 2],
  ])
    geo.setAttribute(k, new T.Float32BufferAttribute(v, n));
  geo.computeVertexNormals();
  geo.computeBoundingSphere();
  const mesh = new T.Mesh(geo, stone);
  mesh.name = 'Muratura';
  mesh.castShadow = mesh.receiveShadow = true;
  group.add(mesh);
}
