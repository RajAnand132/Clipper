// Real models from the library (studio/anim3d/models.py): loaded once before the place is built, then copied as
// often as the place needs (copies share their shapes and colours, so a forest of them stays light).
// The render helper serves them at /models/<pack>/<file>. A model that is missing or fails to load is simply not
// there: the place is then built from shapes, as before.
import * as THREE from "three";
import { GLTFLoader } from "./vendor/addons/loaders/GLTFLoader.js";

const loaded = new Map();   // id -> { scene, size: [w, h, d] }

// Some packs mark their models "unlit" (flat colour, no light or shadow) and store plain colours the way pictures
// store them. In a lit scene they then look pale and flat, so they get a normal lit surface with the colour read
// the right way. Textured models (most packs) are already right.
function lit(m) {
  const color = m.color ? m.color.clone() : new THREE.Color(0xffffff);
  if (!m.map) color.convertSRGBToLinear();
  const s = new THREE.MeshStandardMaterial({ color, map: m.map || null, roughness: 0.85, metalness: 0,
                                             transparent: m.transparent, opacity: m.opacity, side: m.side });
  s.name = m.name;
  return s;
}

export async function loadModels(list) {
  loaded.clear(); tints.clear();
  if (!list || !list.length) return;
  const loader = new GLTFLoader();
  await Promise.all(list.map(async m => {
    try {
      const g = await loader.loadAsync("/models/" + m.file);
      const fixed = new Map();
      g.scene.traverse(o => {
        if (!o.isMesh) return;
        o.castShadow = true; o.receiveShadow = true;
        const fix = mm => { if (!mm.isMeshBasicMaterial) return mm; if (!fixed.has(mm)) fixed.set(mm, lit(mm)); return fixed.get(mm); };
        o.material = Array.isArray(o.material) ? o.material.map(fix) : fix(o.material);
      });
      loaded.set(m.id, { scene: g.scene, size: m.size || [1, 1, 1] });
    } catch (e) { /* left out: shapes are used instead */ }
  }));
}

export const hasModel = id => loaded.has(id);
export const modelSize = id => (loaded.get(id) || {}).size || null;   // [w, h, d] as made (before any scaling)

// a copy of a model, `height` units tall (its base on the ground), or null
export function model(id, height) {
  const m = loaded.get(id);
  if (!m) return null;
  const o = m.scene.clone(true);
  if (height) o.scale.setScalar(height / Math.max(0.01, m.size[1] || 1));
  return o;
}

// a copy of a model inside a wrapper, its longest side `maxDim` units, sitting on the ground: the wrapper can be
// moved and sized freely (a story thing's entrance does that every frame) without losing the model's own scale
export function modelFit(id, maxDim) {
  const m = loaded.get(id);
  if (!m) return null;
  const o = m.scene.clone(true);
  o.scale.setScalar(maxDim / Math.max(0.01, ...m.size));
  const g = new THREE.Group(); g.add(o);
  return g;
}

// one model from a group, chosen by r (0..1), or null when none of the group loaded
export function fromGroup(ids, r) {
  const ok = (ids || []).filter(hasModel);
  return ok.length ? ok[Math.floor(r * ok.length) % ok.length] : null;
}

// Paint the parts of a copy whose material name matches: [[/leaf/i, 0x4f9a3a], [/grass/i, 0x5a9a3a]].
// Painted materials are shared by every copy with the same paint, so a forest still costs a few materials.
const tints = new Map();
export function paint(obj, rules) {
  obj.traverse(o => {
    if (!o.isMesh || Array.isArray(o.material)) return;
    const m = o.material, rule = rules.find(([rx]) => rx.test(m.name || ""));
    if (!rule) return;
    const key = m.uuid + "|" + rule[1];
    if (!tints.has(key)) { const t = m.clone(); t.color.set(rule[1]); tints.set(key, t); }
    o.material = tints.get(key);
  });
  return obj;
}
