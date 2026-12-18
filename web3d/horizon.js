// Verre omgeving. De rit en het oorspronkelijke terrein blijven onafhankelijk van de lokale fotolaag.
import * as T from 'three';
import * as gpu from './gpu.js';
import { distant } from './luci.js';

const credit = 'EOxCloudless https://cloudless.eox.at by EOX IT Services GmbH (Contains modified Copernicus Sentinel data 2020) · Mapzen';
const mode = new URLSearchParams(location.search).get('bergen');
export const hazeDensity = mode === 'oud' || mode === 'foto' ? 0.000099 : 0.000077;
let active = null;
export let status = 'uit';

function label(visible) {
  const el = document.getElementById('landCredit');
  if (!el) return;
  el.hidden = !visible;
  el.textContent = visible ? credit : '';
}

export function creditedFrame(canvas) {
  if (!active?.photo) return canvas;
  const copy = document.createElement('canvas');
  copy.width = canvas.width;
  copy.height = canvas.height;
  const ctx = copy.getContext('2d');
  ctx.drawImage(canvas, 0, 0);
  ctx.font = Math.max(10, Math.min(16, canvas.width / 74)) + 'px sans-serif';
  ctx.fillStyle = '#091927c9';
  ctx.fillRect(0, copy.height - 23, copy.width, 23);
  ctx.fillStyle = 'white';
  ctx.fillText(credit, 6, copy.height - 6, copy.width - 12);
  return copy;
}

function dispose(group) {
  group.traverse(o => o.geometry?.dispose());
}

function resetHorizon() {
  if (active) {
    active.group.removeFromParent();
    dispose(active.group);
    for (const mat of active.materials) mat.dispose();
    for (const tex of active.images) tex.dispose();
  }
  active = null;
  status = 'uit';
  label(false);
}

async function photo(url, owner) {
  const t = await new T.TextureLoader().loadAsync(url);
  if (owner !== active) {
    t.dispose();
    return null;
  }
  t.colorSpace = T.SRGBColorSpace;
  t.anisotropy = 8;
  t.flipY = false;
  owner.images.push(t);
  const mat = new T.MeshLambertMaterial({ map: t });
  owner.materials.push(mat);
  return mat;
}

export async function loadHorizon(scene, loader, w, slug, rock, grass) {
  resetHorizon();
  if (!w.far) return;
  const owner = { group: new T.Group(), materials: [], images: [], photo: false };
  active = owner;
  status = 'laden';
  const base = '/worlds/' + slug + '/';
  try {
    const { scene: terrain } = await loader.loadAsync(base + 'far.glb');
    if (owner !== active) return dispose(terrain);
    const plain = new T.MeshLambertMaterial({ vertexColors: true, color: w.lario ? 0x8a9ba8 : 0xffffff });
    owner.materials.push(plain);
    if (rock && grass && (w.lario || w.europa?.styles?.includes('Alpen en hoogland')))
      (gpu.active ? gpu.mountains : distant)(plain, rock, grass);
    const meshes = [];
    terrain.traverse(o => {
      if (!o.isMesh) return;
      meshes.push(o);
      o.material = plain;
      o.matrixAutoUpdate = false;
      o.updateMatrix();
    });
    owner.group.add(terrain);
    scene.add(owner.group);
    status = 'terrein';
    const names = Array.isArray(w.far_ortho) ? w.far_ortho : w.far_ortho ? ['far_ortho'] : [];
    if (names.length) {
      // Eigen routes behouden hun eigen plaatsgebonden UV's en beelden.
      let count = 0;
      await Promise.all(names.map(async name => {
        try {
          const mat = await photo(base + name + '.jpg?v=' + w.version, owner);
          if (!mat || owner !== active) return;
          for (const o of meshes) {
            if (name === 'far_ortho' || o.name.startsWith(name) || o.parent?.name.startsWith(name)) o.material = mat;
          }
          status = 'ortho ' + ++count + '/' + names.length;
        } catch (e) {
          console.warn('Bergfoto overgeslagen', name, e);
        }
      }));
      return;
    }
    if (mode === 'oud' || slug !== 'domaso-livo-lario-3d-1' || !w.lario || !w.origin ||
        Math.abs(w.origin.lat - 46.15064) > .00001 || Math.abs(w.origin.lon - 9.331) > .00001) return;
    const { revision } = await (await fetch('/api3d/horizon', { cache: 'no-store' })).json();
    if (owner !== active || !revision) return;
    const mat = await photo('/api3d/horizon/lario.jpg?v=' + revision, owner);
    if (!mat || owner !== active) return;
    for (const mesh of meshes) {
      const g = mesh.geometry, p = g.attributes.position;
      const uv = new Float32Array(p.count * 2);
      for (let i = 0; i < p.count; i++) {
        uv[i * 2] = (p.getX(i) + 12700) / 21800;
        uv[i * 2 + 1] = (p.getZ(i) + 11200) / 20700;
      }
      g.setAttribute('uv', new T.BufferAttribute(uv, 2));
      mesh.material = mat;
    }
    owner.photo = true;
    label(true);
    status = 'Sentinel-2';
    if (mode === 'foto') return;
    const { scene: rim } = await loader.loadAsync('/api3d/horizon/ridges.glb?v=' + revision);
    if (owner !== active) return dispose(rim);
    const distantMat = new T.MeshLambertMaterial({ vertexColors: true });
    owner.materials.push(distantMat);
    rim.traverse(o => { if (o.isMesh) o.material = distantMat; });
    owner.group.add(rim);
    status = 'Sentinel-2 + reliëf';
  } catch (e) {
    if (owner !== active) return;
    if (status === 'laden') status = 'ontbreekt';
    console.warn('Achtergrond onvolledig', slug, e);
  }
}

