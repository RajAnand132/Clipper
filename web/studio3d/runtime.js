// PeakCut 3D runtime: builds a world and toon characters from a scene spec (studio/anim3d/director.py) and
// renders any moment of it exactly: renderAt(t). Used by the render worker (headless Chrome) and, later, by the
// live preview in the app. Everything is a function of t and the spec's seed, so a frame always looks the same.
import * as THREE from "three";
import { buildStory, updateStory, storyLook, storyCamera, fromRecipe, rideYaw, PROPS } from "./story.js";
import { applyParts, animateParts } from "./parts.js";
import { KITS, buildSky, TIMES, weatherize, dressBritish } from "./sets.js";
import { makePost, skyLight, contactShadow, weave } from "./post.js";
import { loadModels, model, modelFit, fromGroup, paint, hasModel } from "./models.js";
import { playMotion, styledWalk } from "./motion.js";
import { loadPhoto, photoSky, photoSurfaces, updatePhotoSky } from "./photo.js";
import { loadAnimals } from "./animals.js";
import { buildLife, updateLife, characterLife, eyesLife, swayLife } from "./life.js";

// ====================================================================== small helpers
const clamp01 = x => Math.max(0, Math.min(1, x));
const ease = x => { x = clamp01(x); return x * x * (3 - 2 * x); };
const lerp = (a, b, u) => a + (b - a) * u;
const col = c => new THREE.Color(c);
function rng(seed) { let s = (seed >>> 0) % 2147483646 + 1; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
const matCache = new Map();
function mat(c, r = 0.62, extra = null) {
  const key = extra ? null : `${c}|${r}`;
  if (key && matCache.has(key)) return matCache.get(key);
  const m = new THREE.MeshStandardMaterial({ color: col(c), roughness: r, ...(extra || {}) });
  if (key) matCache.set(key, m);
  return m;
}
function sph(r, m, x = 0, y = 0, z = 0, sx = 1, sy = 1, sz = 1) {
  const o = new THREE.Mesh(new THREE.SphereGeometry(r, 28, 20), m);
  o.position.set(x, y, z); o.scale.set(sx, sy, sz); o.castShadow = true; return o;
}
function cap(r, len, m) { const o = new THREE.Mesh(new THREE.CapsuleGeometry(r, len, 6, 14), m); o.castShadow = true; return o; }
function limb(r, len, m, end = null) {
  const g = new THREE.Group(), half = len / 2;
  const upper = cap(r, half, m); upper.position.y = -(half / 2 + r * 0.6); g.add(upper);
  const joint = new THREE.Group(); joint.position.y = -(half + r * 0.6); g.add(joint);   // the elbow or the knee
  const lower = cap(r, half, m); lower.position.y = -(half / 2); joint.add(lower);
  joint.add(sph(r * 0.98, m));   // a round joint, so a bend has no gap
  const tip = new THREE.Group(); tip.position.y = -(half + r * 0.5); joint.add(tip);   // where the hand (or foot) is
  if (end) { end.position.y = -(half + r * 0.5); joint.add(end); }
  g.userData.joint = joint; g.userData.tip = tip; g.userData.jointY = joint.position.y; g.userData.r = r;
  return g;
}
// bend an elbow (forward, negative) or a knee (back, positive); radians
const bend = (l, v) => { if (l && l.userData.joint) l.userData.joint.rotation.x = v; };
function eye(x, y, z, r, iris = 0x1c120c) {
  const g = new THREE.Group(); g.position.set(x, y, z);
  g.add(sph(r, mat(0xffffff, 0.25)));
  g.add(sph(r * 0.6, mat(iris, 0.2), 0, -r * 0.05, r * 0.52));
  g.add(sph(r * 0.2, new THREE.MeshBasicMaterial({ color: 0xffffff }), r * 0.2, r * 0.2, r * 0.92));
  const lid = new THREE.Mesh(new THREE.SphereGeometry(r * 1.07, 20, 10, 0, Math.PI * 2, 0, Math.PI / 2), mat(0xe9b48a, 0.6));
  lid.userData.lid = true; lid.rotation.x = -1.75; g.add(lid);   // (open)
  return g;
}
function brow(x, y, z, len, m, side) {
  const b = cap(0.024, len, m); b.rotation.z = Math.PI / 2; b.position.set(x, y, z); b.userData.side = side; return b;
}
function finish(c) { c.root.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = false; } }); return c; }

// ====================================================================== toon characters
// Every builder returns the same rig: root > body > head(eyes, brows, mouth), arms[2], legs[2].
function rigBase() { const root = new THREE.Group(), body = new THREE.Group(); root.add(body); return { root, body }; }

function buildHuman(d) {
  const { root, body } = rigBase();
  const child = d.age === "child", old = d.age === "old", fem = d.gender === "f";
  const skin = mat(d.skin || 0xe9b48a, 0.6), top = mat(d.top || 0x2f7fe0, 0.7), bottom = mat(d.bottom || 0x394058, 0.8);
  const hairM = mat(old ? 0xd9d9d9 : (d.hair || 0x2a180e), 0.75), dark = mat(0x2a180e, 0.35), shoe = mat(d.shoes || 0x5a3a24, 0.6);
  const P = child ? { hr: 0.42, tr: 0.3, tl: 0.34, ty: 0.98, hy: 1.68, hip: 0.58, ll: 0.2, lr: 0.1, sh: 1.3, al: 0.34, ar: 0.085 }
                  : { hr: 0.36, tr: 0.33, tl: 0.62, ty: 1.3, hy: 2.12, hip: 0.92, ll: 0.5, lr: 0.12, sh: 1.74, al: 0.56, ar: 0.095 };
  // the body's build (plan 21 part 2): slim, round, tall, short or broad — the torso, the limbs and the head change,
  // not only the size
  const B = { slim: [0.84, 1.06, 1.04, 0.85, 0.97], round: [1.3, 0.95, 0.92, 1.3, 1.04], tall: [0.95, 1.14, 1.16, 0.95, 0.97],
              short: [1.06, 0.88, 0.84, 1.05, 1.05], broad: [1.2, 1.0, 1.0, 1.22, 1.0] }[d.build] || null;
  if (B) {   // [torso width, torso length, leg length, limb thickness, head size]
    const [fw, ft, fl, fk, fh] = B, hip0 = P.hip;
    P.hip = hip0 * fl; P.ll *= fl;
    for (const k of ["ty", "sh", "hy"]) P[k] = P.hip + (P[k] - hip0) * ft;
    P.tl *= ft; P.tr *= fw; P.lr *= fk; P.ar *= fk; P.al *= (fl + ft) / 2; P.hr *= fh;
  }
  const torso = cap(P.tr, P.tl, top); torso.position.y = P.ty; body.add(torso);
  if (d.build === "round") torso.scale.set(1.08, 1, 1.12);   // a round tummy
  if (d.emblem !== false) { const e = new THREE.Mesh(new THREE.CircleGeometry(P.tr * 0.35, 5), mat(d.accent || 0xffd23f, 0.5)); e.position.set(0, P.ty + 0.05, P.tr + 0.005); body.add(e); }
  let sk = null;
  if (fem && d.dress !== false) {   // a skirt over the hips
    sk = new THREE.Mesh(new THREE.ConeGeometry(P.tr * 1.65, P.tl * 0.62, 24, 1, true), bottom);
    sk.position.y = P.ty - P.tl * 0.36; body.add(sk);
  }
  const head = new THREE.Group(); head.position.set(0, P.hy, 0); body.add(head);
  head.add(sph(P.hr, skin));
  const hs = d.hairStyle || (fem ? "long" : (old ? "short" : "short"));
  const R = P.hr;
  if (hs === "oiled") hairM.roughness = 0.25;   // oiled and combed flat: it shines
  if (hs === "bald_fringe") {   // bald on top, a ring of hair round the back and the sides
    const ring = new THREE.Mesh(new THREE.TorusGeometry(R * 0.9, R * 0.2, 10, 28, Math.PI * 1.3), hairM);
    ring.rotation.set(Math.PI / 2, 0, Math.PI * -0.15 + Math.PI); ring.position.set(0, -R * 0.05, -R * 0.08); head.add(ring);
  } else if (hs !== "bald") head.add(sph(R * 1.03, hairM, 0, R * (hs === "oiled" ? 0.1 : 0.14), -R * 0.12, 1, hs === "oiled" ? 0.86 : 0.92, 0.95));
  if (hs === "long") { const back = sph(R * 0.95, hairM, 0, -R * 0.55, -R * 0.42, 1.05, 1.35, 0.6); head.add(back); }
  if (hs === "bun") head.add(sph(R * 0.42, hairM, 0, R * 0.95, -R * 0.45));
  if (hs === "topknot") head.add(sph(R * 0.3, hairM, 0, R * 1.12, -R * 0.05));
  if (hs === "spiky") for (let i = -2; i <= 2; i++) { const s = new THREE.Mesh(new THREE.ConeGeometry(R * 0.18, R * 0.5, 6), hairM); s.position.set(i * R * 0.3, R * 0.95, -0.05); s.rotation.z = -i * 0.25; head.add(s); }
  if (hs === "curly") for (let i = 0; i < 11; i++) {   // small curls all over the top
    const a = (i / 11) * Math.PI * 2, rr = i % 2 ? 0.55 : 0.3;
    head.add(sph(R * 0.26, hairM, Math.cos(a) * R * rr, R * (0.8 + (i % 3) * 0.06), Math.sin(a) * R * rr - R * 0.12));
  }
  if (hs === "side_part") { head.add(sph(R * 0.5, hairM, -R * 0.45, R * 0.62, R * 0.25, 1.1, 0.5, 0.9));   // a sweep over one side
    const line = new THREE.Mesh(new THREE.BoxGeometry(0.012, 0.01, R * 1.1), mat(d.skin || 0xe9b48a, 0.6)); line.position.set(R * 0.28, R * 0.98, -R * 0.1); head.add(line); }
  if (hs === "pigtails" || hs === "plaits") for (const s of [-1, 1]) {   // two bunches at the sides, or two plaits down the back
    if (hs === "pigtails") { head.add(sph(R * 0.32, hairM, s * R * 1.05, R * 0.15, -R * 0.25, 0.8, 1.2, 0.8));
      if (d.accColor) head.add(sph(R * 0.12, mat(d.accColor, 0.5), s * R * 0.9, R * 0.3, -R * 0.2)); }
    else for (let k = 0; k < 4; k++) head.add(sph(R * (0.19 - k * 0.02), hairM, s * R * 0.42, -R * (0.55 + k * 0.32), -R * 0.62));
  }
  if (d.hat === "cap") {
    const c = mat(d.hatColor || 0xff8a1f, 0.6);
    head.add(sph(P.hr * 1.05, c, 0, P.hr * 0.50, 0, 1, 0.52, 1));
    const brim = new THREE.Mesh(new THREE.CylinderGeometry(P.hr * 0.72, P.hr * 0.72, 0.04, 24), c);
    brim.position.set(0, P.hr * 0.52, P.hr * 0.9); brim.scale.set(1, 1, 0.75); brim.rotation.x = 0.12; head.add(brim);
  } else if (d.hat === "turban") {
    head.add(sph(P.hr * 1.1, mat(d.hatColor || 0xe8a02a, 0.7), 0, P.hr * 0.42, -0.02, 1.05, 0.72, 1.05));
  } else if (d.hat === "crown") {
    const cr = new THREE.Mesh(new THREE.CylinderGeometry(P.hr * 0.6, P.hr * 0.66, P.hr * 0.42, 10, 1, true), mat(0xf6c431, 0.3, { metalness: 0.6, side: THREE.DoubleSide }));
    cr.position.y = P.hr * 0.98; head.add(cr);
  } else if (d.hat === "fedora") {
    const c = mat(d.hatColor || 0x4a3b2e, 0.7);
    const top2 = new THREE.Mesh(new THREE.CylinderGeometry(P.hr * 0.7, P.hr * 0.78, P.hr * 0.55, 20), c); top2.position.y = P.hr * 0.9; head.add(top2);
    const brim = new THREE.Mesh(new THREE.CylinderGeometry(P.hr * 1.25, P.hr * 1.25, 0.04, 24), c); brim.position.y = P.hr * 0.65; head.add(brim);
  }
  const earK = { small: 0.75, big: 1.35 }[d.earSize] || 1;
  for (const s of [-1, 1]) { head.add(sph(P.hr * 0.2 * earK, skin, s * P.hr * 0.98, -0.02, 0));
    if (d.cheeks !== false) head.add(sph(P.hr * 0.17, mat(0xff8f8f, 0.6), s * P.hr * 0.57, -P.hr * 0.29, P.hr * 0.78, 1, 0.6, 0.4)); }
  const er = child ? 0.1 : 0.075;
  const eyes = [eye(-P.hr * 0.36, P.hr * 0.05, P.hr * 0.84, er), eye(P.hr * 0.36, P.hr * 0.05, P.hr * 0.84, er)]; eyes.forEach(e => head.add(e));
  // the eyes' shape: round (as drawn), almond (longer, narrower) or sleepy (half shut); the parts inside the eye are
  // shaped, since the eye itself is scaled every frame to blink
  const es = { almond: [1.15, 0.72], sleepy: [1.05, 0.6] }[d.eyeShape];
  if (es) eyes.forEach(e => e.children.forEach(ch => { ch.scale.x *= es[0]; ch.scale.y *= es[1]; ch.position.y *= es[1]; }));
  const by = P.hr * 0.42;
  const brows = [brow(-P.hr * 0.36, by, P.hr * 0.94, P.hr * 0.22, old ? hairM : dark, -1), brow(P.hr * 0.36, by, P.hr * 0.94, P.hr * 0.22, old ? hairM : dark, 1)]; brows.forEach(b => head.add(b));
  const bk = { thick: 1.8, thin: 0.6 }[d.brows];
  if (bk) brows.forEach(b => { b.scale.x *= bk; b.scale.z *= bk; });
  if (d.brows === "arched") brows.forEach(b => { b.scale.y *= 1.15; b.position.y += P.hr * 0.05; });
  // a nose: button (small and round), long, or broad
  const nose = { button: [0.11, 1, 1, 1], long: [0.1, 0.85, 1.5, 1.35], broad: [0.13, 1.45, 0.9, 0.9] }[d.nose || "button"];
  head.add(sph(P.hr * nose[0], skin, 0, -P.hr * 0.15, P.hr * 0.98, nose[1], nose[2], nose[3]));
  if (d.freckles) { const fm = mat(0xa8603a, 0.7), R2 = rng(13);
    for (const s of [-1, 1]) for (let k = 0; k < 4; k++) head.add(sph(P.hr * 0.025, fm, s * P.hr * (0.42 + R2() * 0.2), -P.hr * (0.12 + R2() * 0.14), P.hr * 0.86, 1, 1, 0.4)); }
  if (d.tilak) { const tk = new THREE.Mesh(new THREE.BoxGeometry(P.hr * 0.07, P.hr * 0.3, 0.01), mat(0xe8541f, 0.5)); tk.position.set(0, P.hr * 0.55, P.hr * 0.9); tk.rotation.x = -0.45; head.add(tk); }
  if (d.glasses) for (const s of [-1, 1]) { const g = new THREE.Mesh(new THREE.TorusGeometry(er * 1.35, 0.012, 8, 20), mat(0x222222, 0.3)); g.position.set(s * P.hr * 0.36, P.hr * 0.05, P.hr * 0.95); head.add(g); }
  const mouth = sph(child ? 0.06 : 0.05, mat(0x7a2a22, 0.5), 0, -P.hr * 0.43, P.hr * 0.9, 1.5, 0.12, 0.6); head.add(mouth);
  if (old && !fem) head.add(sph(P.hr * 0.55, hairM, 0, -P.hr * 0.62, P.hr * 0.45, 1, 0.8, 0.6));   // beard
  if (d.accessory === "scarf") { const sc = new THREE.Mesh(new THREE.TorusGeometry(P.tr * 0.95, 0.07, 12, 28), mat(d.accColor || 0xd8343c, 0.7)); sc.rotation.x = Math.PI / 2; sc.position.y = P.hy - P.hr * 0.95; body.add(sc); }
  if (d.accessory === "bow") { const bw = mat(d.accColor || 0xff4f9a, 0.5); head.add(sph(P.hr * 0.2, bw, -P.hr * 0.2, P.hr * 0.92, -0.05, 1.2, 0.8, 0.6)); head.add(sph(P.hr * 0.2, bw, P.hr * 0.2, P.hr * 0.92, -0.05, 1.2, 0.8, 0.6)); }
  const arms = [-1, 1].map(s => { const a = limb(P.ar, P.al, top, sph(P.ar * 1.05, skin)); a.position.set(s * (P.tr + P.ar * 0.7), P.sh, 0); a.userData.rest = s * 0.18; a.userData.handY = -(P.al + P.ar * 1.1); body.add(a); return a; });
  const of = d.outfit || "";
  const bareLegs = (fem && d.dress !== false) || of === "shorts" || d.shorts;
  const legs = [-1, 1].map(s => { const l = limb(P.lr, P.ll, bareLegs ? skin : bottom, sph(P.lr * 1.2, shoe, 0, 0, 0, 1, 0.6, 1.5)); l.position.set(s * P.tr * 0.45, P.hip, 0); root.add(l); return l; });
  // clothes that fit the show's world (plan 21 part 2)
  const legTop = (l, len, m, wide = 1.25) => { const c2 = new THREE.Mesh(new THREE.CylinderGeometry(P.lr * wide, P.lr * wide * 1.05, len, 12), m); c2.position.y = -len / 2; l.add(c2); return c2; };
  if (of === "shorts" || d.shorts) legs.forEach(l => legTop(l, P.ll * 0.45, bottom));   // half pants: bare below the knee
  if (of === "kurta" || of === "salwar_kameez") {   // a long top down to the knees, a little flared
    const hem = new THREE.Mesh(new THREE.CylinderGeometry(P.tr * 1.02, P.tr * 1.22, P.tl * 0.75, 20, 1, true), top);
    hem.material = top.clone(); hem.material.side = THREE.DoubleSide; hem.position.y = P.ty - P.tl * 0.55; body.add(hem);
    for (let k = 0; k < 3; k++) body.add(sph(P.tr * 0.06, mat(d.accent || 0xf2c12e, 0.4), 0, P.ty + P.tl * 0.25 - k * P.tl * 0.15, P.tr * 0.99));   // buttons
    if (of === "salwar_kameez") { legs.forEach(l => { legTop(l, P.ll * 0.55, bottom, 1.55);   // loose trousers (both halves, so the
        const lo = new THREE.Mesh(new THREE.CylinderGeometry(P.lr * 1.55, P.lr * 1.3, P.ll * 0.5, 12), bottom); lo.position.y = -P.ll * 0.25; l.userData.joint.add(lo); });   // knee bends them), and a dupatta
      const dp = new THREE.Mesh(new THREE.TorusGeometry(P.tr * 0.95, 0.06, 10, 26), mat(d.accColor || d.accent || 0xff6fa5, 0.7)); dp.rotation.set(Math.PI / 2 + 0.25, 0, 0); dp.position.y = P.hy - P.hr * 1.05; body.add(dp); }
  }
  if (of === "dhoti") {   // white cloth wrapped from the waist to the shins, loose round the legs
    const dm = mat(d.bottom && d.bottom !== "#394058" ? d.bottom : 0xf7f3e8, 0.85); dm.side = THREE.DoubleSide;
    const dh = new THREE.Mesh(new THREE.CylinderGeometry(P.tr * 1.05, P.tr * 1.4, P.ll * 0.85, 20, 1, true), dm); dh.position.y = P.hip - P.ll * 0.3; body.add(dh);
  }
  if (of === "overalls") {   // a bib on the chest with two straps, in the trousers' colour
    const bib = new THREE.Mesh(new THREE.BoxGeometry(P.tr * 1.1, P.tl * 0.6, 0.03), bottom); bib.position.set(0, P.ty - P.tl * 0.05, P.tr * 0.98); body.add(bib);
    for (const s of [-1, 1]) { const st = new THREE.Mesh(new THREE.BoxGeometry(P.tr * 0.16, P.tl * 0.75, 0.03), bottom); st.position.set(s * P.tr * 0.42, P.ty + P.tl * 0.4, P.tr * 0.9); st.rotation.x = -0.25; body.add(st); }
  }
  if (of === "jacket") for (const s of [-1, 1]) {   // an open jacket over the top: two front panels and the sleeves
    const pn = new THREE.Mesh(new THREE.BoxGeometry(P.tr * 0.62, P.tl * 1.05, 0.05), mat(d.accent || 0x394058, 0.7)); pn.position.set(s * P.tr * 0.55, P.ty, P.tr * 0.9); pn.rotation.y = s * 0.35; body.add(pn);
  }
  if (of === "dress" && sk) { sk.scale.y = 1.5; sk.position.y -= P.tl * 0.12; }   // a longer skirt
  if (of === "uniform") {   // a school uniform: a tie (and its colours: white shirt, navy trousers, set by the design)
    const tie = new THREE.Mesh(new THREE.BoxGeometry(P.tr * 0.2, P.tl * 0.7, 0.03), mat(d.accColor || 0xd8343c, 0.5)); tie.position.set(0, P.ty + P.tl * 0.05, P.tr + 0.02); body.add(tie);
  }
  // small things worn: a satchel across the body, a watch, bangles
  if (d.satchel) { const sm = mat(d.satchelColor || 0x8a5a2b, 0.7);
    const strap = new THREE.Mesh(new THREE.TorusGeometry(P.tr * 1.15, 0.025, 6, 30), sm); strap.rotation.set(Math.PI / 2, 0.55, 0); strap.position.y = P.ty + P.tl * 0.1; body.add(strap);
    const bag = new THREE.Mesh(new THREE.BoxGeometry(P.tr * 0.7, P.tr * 0.55, P.tr * 0.25), sm); bag.position.set(P.tr * 0.95, P.ty - P.tl * 0.45, P.tr * 0.2); body.add(bag); }
  const wrist = (a, m, r, y = 0.85) => { const w = new THREE.Mesh(new THREE.TorusGeometry(P.ar * r, 0.018, 6, 16), m); w.rotation.x = Math.PI / 2;
    w.position.y = -(P.al / 2) * y; (a.userData.joint || a).add(w); };   // (on the forearm: it bends with the elbow)
  if (d.watch) wrist(arms[0], mat(0x2a2a2a, 0.4), 1.15);
  if (d.bangles) for (const a of arms) for (let k = 0; k < 2; k++) wrist(a, mat(k ? 0xf2c14e : 0xd8343c, 0.3, { metalness: 0.5 }), 1.2, 0.78 + k * 0.12);
  if (old) body.rotation.x = 0.06;
  return finish({ root, body, head, eyes, brows, mouth, arms, legs, skirt: sk, browY: by, mouthBase: 0.12, headY: P.hy, top: P.hy + P.hr,
                  headR: P.hr, torso: { y: P.ty, r: P.tr, h: P.tl }, hipY: P.hip, neckY: P.hy - P.hr * 0.85, legLen: P.ll, legR: P.lr, armR: P.ar });
}

function buildAnimal(d) {
  const { root, body } = rigBase();
  const fur = mat(d.fur || 0x9a6431, 0.85), light = mat(d.belly || 0xf0cf95, 0.8), dark = mat(0x2a180e, 0.35);
  const bird = d.kind === "bird";
  body.add(sph(0.8, fur, 0, 1.12, 0, 1, 1.12, 0.92));
  body.add(sph(0.56, light, 0, 1.02, 0.38, 1, 1.12, 0.6));
  const head = new THREE.Group(); head.position.set(0, 2.15, 0.06); body.add(head);
  head.add(sph(0.58, fur, 0, 0, 0, 1.06, 0.95, 1));
  const ears = d.ears || "round", earsFrom = head.children.length;
  for (const s of [-1, 1]) {
    if (ears === "round") { head.add(sph(0.18, fur, s * 0.42, 0.44, -0.02)); head.add(sph(0.1, light, s * 0.42, 0.44, 0.08, 1, 1, 0.5)); }
    if (ears === "big_round") { head.add(sph(0.3, fur, s * 0.5, 0.45, -0.05, 1, 1, 0.45)); head.add(sph(0.2, mat(0xf3a7b5, 0.7), s * 0.5, 0.45, 0.04, 1, 1, 0.3)); }
    if (ears === "long") { const e = cap(0.12, 0.62, fur); e.position.set(s * 0.22, 0.85, -0.05); e.rotation.z = -s * 0.15; head.add(e); const i = cap(0.06, 0.5, mat(0xf3a7b5, 0.7)); i.position.set(s * 0.22, 0.85, 0.05); i.rotation.z = -s * 0.15; head.add(i); }
    if (ears === "pointy") { const e = new THREE.Mesh(new THREE.ConeGeometry(0.17, 0.38, 4), fur); e.position.set(s * 0.33, 0.55, 0); e.rotation.z = -s * 0.25; head.add(e); }
    if (ears === "floppy") { const e = sph(0.22, mat(d.earColor || d.fur || 0x7a4a26, 0.85), s * 0.58, 0.02, -0.02, 0.55, 1.25, 0.8); e.rotation.z = s * 0.3; head.add(e); }
    if (ears === "elephant") { const e = sph(0.48, fur, s * 0.66, 0.05, -0.1, 0.25, 1.1, 1); head.add(e); }
    if (ears === "small") head.add(sph(0.1, fur, s * 0.36, 0.48, 0));
    if (ears === "horns") { head.add(sph(0.13, fur, s * 0.5, 0.28, 0)); const h = new THREE.Mesh(new THREE.ConeGeometry(0.07, 0.25, 8), mat(0xf3ead6, 0.5)); h.position.set(s * 0.28, 0.58, 0); h.rotation.z = -s * 0.3; head.add(h); }
  }
  if (!["horns"].includes(ears)) head.children.slice(earsFrom).forEach(o => { o.userData.sway = "ear"; });
  const sn = d.snout || "bear";
  let mouthZ = 0.53, mouthY = -0.29;
  if (sn === "bear" || sn === "dog") {
    head.add(sph(0.27, light, 0, -0.12, 0.46, 1.18, 0.85, sn === "dog" ? 1.25 : 0.9));
    head.add(sph(0.095, dark, 0, -0.02, sn === "dog" ? 0.78 : 0.71, 1.35, 1, 1));
    if (sn === "dog") mouthZ = 0.6;
  } else if (sn === "cat" || sn === "small") {
    head.add(sph(0.13, light, -0.1, -0.16, 0.5)); head.add(sph(0.13, light, 0.1, -0.16, 0.5));
    head.add(sph(0.06, mat(0xf07a8a, 0.5), 0, -0.06, 0.58, 1.3, 0.8, 1));
    mouthZ = 0.55; mouthY = -0.3;
    if (d.whiskers !== false && sn === "cat") for (const s of [-1, 1]) for (const k of [-1, 1]) { const w = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.42), dark); w.rotation.z = Math.PI / 2 + k * 0.12; w.position.set(s * 0.3, -0.14 + k * 0.04, 0.5); head.add(w); }
  } else if (sn === "pig") {
    const s = new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.19, 0.16, 20), mat(d.belly || 0xf4a6b0, 0.6)); s.rotation.x = Math.PI / 2; s.position.set(0, -0.1, 0.6); head.add(s);
    for (const x of [-0.06, 0.06]) head.add(sph(0.035, dark, x, -0.1, 0.68));
  } else if (sn === "trunk") {
    let y = -0.15, z = 0.5;
    for (let i = 0; i < 4; i++) { const t = sph(0.14 - i * 0.02, fur, 0, y, z); head.add(t); y -= 0.16; z += 0.06 - i * 0.03; }
    mouthY = -0.32; mouthZ = 0.42;
  } else if (sn === "beak") {
    const b = new THREE.Mesh(new THREE.ConeGeometry(0.12, 0.3, 12), mat(0xffa21f, 0.45)); b.rotation.x = Math.PI / 2; b.position.set(0, -0.1, 0.66); head.add(b);
    mouthY = -0.2; mouthZ = 0.6;
  } else if (sn === "croc") {   // a long flat snout with teeth
    head.add(sph(0.3, fur, 0, -0.16, 0.62, 0.95, 0.42, 1.7));
    for (const s of [-1, 1]) for (let k = 0; k < 5; k++) { const tt = new THREE.Mesh(new THREE.ConeGeometry(0.025, 0.07, 4), mat(0xffffff, 0.4)); tt.position.set(s * 0.2, -0.24, 0.45 + k * 0.1); tt.rotation.x = Math.PI; head.add(tt); }
    for (const s of [-1, 1]) head.add(sph(0.035, dark, s * 0.07, -0.08, 1.1));
    mouthY = -0.26; mouthZ = 0.95;
  } else if (sn === "long") {   // horse, donkey, camel
    head.add(sph(0.3, light, 0, -0.24, 0.5, 0.9, 0.85, 1.4));
    for (const s of [-1, 1]) head.add(sph(0.04, dark, s * 0.09, -0.2, 0.9));
    mouthY = -0.42; mouthZ = 0.72;
  } else if (sn === "monkey") {
    head.add(sph(0.4, light, 0, -0.08, 0.3, 1.1, 0.95, 0.8));
    head.add(sph(0.05, dark, -0.05, -0.05, 0.62)); head.add(sph(0.05, dark, 0.05, -0.05, 0.62));
  }
  if (d.mane) { const m = mat(d.mane, 0.9); for (let i = 0; i < 14; i++) { const a = (i / 14) * Math.PI * 2; head.add(sph(0.24, m, Math.cos(a) * 0.62, Math.sin(a) * 0.6, -0.12)); } }
  const er = d.bigEyes ? 0.13 : 0.105;
  const eyes = [eye(-0.2, 0.14, 0.45, er), eye(0.2, 0.14, 0.45, er)]; eyes.forEach(e => head.add(e));
  const brows = [brow(-0.2, 0.31, 0.5, 0.12, dark, -1), brow(0.2, 0.31, 0.5, 0.12, dark, 1)]; brows.forEach(b => head.add(b));
  const mouth = sph(0.085, mat(0x5c1c14, 0.5), 0, mouthY, mouthZ, 1.5, 0.12, 0.6); head.add(mouth);
  if (d.accessory === "scarf") { const s = new THREE.Mesh(new THREE.TorusGeometry(0.44, 0.11, 14, 36), mat(d.accColor || 0xd8343c, 0.7)); s.rotation.x = Math.PI / 2; s.position.y = 1.78; body.add(s); }
  if (d.accessory === "bow") { const bw = mat(d.accColor || 0xff4f9a, 0.5); head.add(sph(0.13, bw, -0.14, 0.52, 0.12, 1.2, 0.8, 0.6)); head.add(sph(0.13, bw, 0.14, 0.52, 0.12, 1.2, 0.8, 0.6)); }
  if (d.accessory === "bandana") { const s = new THREE.Mesh(new THREE.TorusGeometry(0.44, 0.08, 10, 30), mat(d.accColor || 0xf2c12e, 0.6)); s.rotation.x = Math.PI / 2; s.position.y = 1.8; body.add(s); }
  if (d.accessory === "hat") { const c = mat(d.accColor || 0x2f7fe0, 0.6); head.add(sph(0.6, c, 0, 0.3, 0, 1, 0.5, 1)); }
  if (d.pattern === "stripes") for (let k = 0; k < 4; k++) { const b = new THREE.Mesh(new THREE.TorusGeometry(0.78 - Math.abs(k - 1.5) * 0.06, 0.05, 6, 24), mat(d.patternColor || 0x2a1a10, 0.8)); b.rotation.x = Math.PI / 2; b.position.y = 0.72 + k * 0.28; b.scale.set(1, 0.92, 1); body.add(b); }
  if (d.pattern === "spots") { const R2 = rng(7); for (let k = 0; k < 12; k++) { const a = R2() * Math.PI * 2, y = 0.7 + R2() * 0.9; const sp = sph(0.1 + R2() * 0.06, mat(d.patternColor || 0x5a3a1a, 0.8), Math.sin(a) * 0.78, y, Math.cos(a) * 0.72, 1, 1, 0.3); sp.lookAt(0, y, 0); body.add(sp); } }
  if (d.pattern === "scales") { const R2 = rng(9); for (let k = 0; k < 18; k++) { const a = Math.PI * (0.6 + R2() * 0.8), y = 0.7 + R2() * 0.9; body.add(sph(0.07, mat(d.patternColor || 0x2f6a2a, 0.5), Math.sin(a) * 0.8, y, Math.cos(a) * 0.74)); } }
  const tail = d.tail || "short", tailFrom = body.children.length;
  if (tail === "short") body.add(sph(0.16, fur, 0, 0.75, -0.82));
  if (tail === "bushy") { const t = sph(0.32, fur, 0, 1.15, -0.95, 0.8, 1.4, 0.8); t.rotation.x = 0.4; body.add(t); body.add(sph(0.16, light, 0, 1.6, -1.05)); }
  if (tail === "long") { const t = cap(0.07, 0.9, fur); t.position.set(0, 0.9, -0.95); t.rotation.x = -0.9; body.add(t); }
  if (tail === "curly") { const t = new THREE.Mesh(new THREE.TorusGeometry(0.12, 0.04, 8, 16), fur); t.position.set(0, 0.85, -0.85); body.add(t); }
  if (tail === "dragon") { for (let k = 0; k < 5; k++) { body.add(sph(0.26 - k * 0.045, fur, 0, 0.7 - k * 0.1, -0.85 - k * 0.3)); const sp = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.16, 4), mat(d.patternColor || 0xd8343c, 0.5)); sp.position.set(0, 0.95 - k * 0.12, -0.85 - k * 0.3); body.add(sp); } }
  if (tail === "fish") { const t = sph(0.3, fur, 0, 0.9, -0.95, 0.25, 1, 0.8); body.add(t); }
  if (tail === "flat") { const t = sph(0.32, mat(d.patternColor || 0x5a3a22, 0.7), 0, 0.5, -0.95, 0.9, 0.18, 1.3); t.rotation.x = 0.3; body.add(t); }
  body.children.slice(tailFrom).forEach(o => { o.userData.sway = "tail"; });
  const armM = bird ? fur : fur;
  const arms = [-1, 1].map(s => {
    const a = bird ? (() => { const g = new THREE.Group(); const w = sph(0.42, armM, 0, -0.38, 0, 0.35, 1, 0.85); g.add(w); return g; })()
                   : limb(0.18, 0.58, armM, sph(0.16, light));
    a.position.set(s * 0.8, 1.62, 0.05); a.userData.rest = s * (bird ? 0.12 : 0.28); a.userData.handY = -(0.58 + 0.18 * 1.1); body.add(a);
    if (d.arms === false) a.visible = false;
    return a;
  });
  const footM = bird ? mat(0xffa21f, 0.5) : light;
  const legs = [-1, 1].map(s => { const l = limb(bird ? 0.07 : 0.21, 0.24, bird ? footM : fur, sph(0.18, footM, 0, 0, 0.08, 1, 0.55, 1.3)); l.position.set(s * 0.37, 0.62, 0); root.add(l); if (d.legs === false) l.visible = false; return l; });
  if (d.legs === false) body.position.y = -0.45;   // a snake or a fish rests on the ground
  return finish({ root, body, head, eyes, brows, mouth, arms, legs, browY: 0.31, mouthBase: 0.12, headY: 2.15, top: 2.75,
                  headR: 0.58, torso: { y: 1.12, r: 0.8, h: 0.9 }, hipY: 0.62, neckY: 1.78, legLen: 0.24, legR: 0.21, armR: 0.18, noLegs: d.legs === false });
}

function buildRobot(d) {
  const { root, body } = rigBase();
  const m = mat(d.body || 0x9fb4c8, 0.35, { metalness: 0.5 }), acc = mat(d.accent || 0x2fb7ff, 0.4), dark = mat(0x1d2430, 0.4);
  const torso = new THREE.Mesh(new THREE.BoxGeometry(1.1, 1.1, 0.8), m); torso.position.y = 1.15; body.add(torso);
  const panel = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.35, 0.02), acc); panel.position.set(0, 1.2, 0.41); body.add(panel);
  const head = new THREE.Group(); head.position.set(0, 2.1, 0); body.add(head);
  head.add(new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.75, 0.75), m));
  const screen = new THREE.Mesh(new THREE.BoxGeometry(0.78, 0.55, 0.02), dark); screen.position.z = 0.38; head.add(screen);
  const glow = new THREE.MeshBasicMaterial({ color: col(d.accent || 0x2fb7ff) });
  const mkEye = x => { const g = new THREE.Group(); g.position.set(x, 0.07, 0.4); g.add(new THREE.Mesh(new THREE.CircleGeometry(0.09, 20), glow)); return g; };
  const eyes = [mkEye(-0.18), mkEye(0.18)]; eyes.forEach(e => head.add(e));
  const brows = [-1, 1].map(s => { const b = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.03, 0.01), glow); b.position.set(s * 0.18, 0.22, 0.4); b.userData.side = s; head.add(b); return b; });
  const mouth = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.2, 0.01), glow); mouth.position.set(0, -0.14, 0.4); head.add(mouth);
  const ant = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.3), dark); ant.position.y = 0.52; head.add(ant); head.add(sph(0.07, acc, 0, 0.7, 0));
  const arms = [-1, 1].map(s => { const a = limb(0.12, 0.6, m, sph(0.15, acc)); a.position.set(s * 0.68, 1.6, 0); a.userData.rest = s * 0.15; a.userData.handY = -(0.6 + 0.12 * 1.1); body.add(a); return a; });
  const legs = [-1, 1].map(s => { const l = limb(0.15, 0.25, m, new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.14, 0.42), dark)); l.position.set(s * 0.3, 0.62, 0); root.add(l); return l; });
  return finish({ root, body, head, eyes, brows, mouth, arms, legs, browY: 0.22, mouthBase: 0.25, headY: 2.1, top: 2.6, robot: true,
                  headR: 0.48, torso: { y: 1.15, r: 0.55, h: 1.1 }, hipY: 0.62, neckY: 1.72, legLen: 0.25, legR: 0.15, armR: 0.12 });
}

// a living thing (plan 21 part 2): a talking kite, lamp, pot or ball made from that thing's own design (the library
// thing, or one designed for the show and kept in its Things vault), with eyes, a mouth and small arms and legs.
// Before, every one came out as the same round ball.
function buildObjectBeing(d) {
  let made = null;
  try { made = d.objectRecipe ? fromRecipe(d.objectRecipe, 1.4) : PROPS[d.object] ? PROPS[d.object]() : null; } catch (e) { made = null; }
  if (!made || !made.g) return null;
  const { root, body } = rigBase(), dark = mat(0x2a180e, 0.35), thing = made.g;
  if (d.body && d.object === "kite") thing.traverse(o => { if (o.isMesh && o.geometry.type === "ShapeGeometry") o.material = mat(d.body, 0.5, { side: THREE.DoubleSide }); });
  // its main part (not a kite's long tail) about 1.5 tall, its middle at chest height
  const main = d.object === "kite" ? (thing.children[0] || thing) : thing;   // (a kite without its tail)
  const box = new THREE.Box3().setFromObject(main), size = box.getSize(new THREE.Vector3());
  const k = 1.5 / Math.max(0.3, size.y, size.x * 0.9);
  thing.scale.setScalar(k);
  const mid = box.getCenter(new THREE.Vector3()).multiplyScalar(k);
  const cy = 1.25;
  thing.position.set(-mid.x, cy - mid.y, -mid.z);
  body.add(thing);
  const w = size.x * k, h = size.y * k, front = box.max.z * k - mid.z + 0.03;
  const head = new THREE.Group(); head.position.set(0, cy, Math.max(0.03, front)); body.add(head);
  const er = Math.min(0.16, w * 0.12);
  const eyes = [eye(-w * 0.17, h * 0.1, 0, er), eye(w * 0.17, h * 0.1, 0, er)]; eyes.forEach(e => head.add(e));
  const brows = [brow(-w * 0.17, h * 0.1 + er * 2, 0.02, er * 1.1, dark, -1), brow(w * 0.17, h * 0.1 + er * 2, 0.02, er * 1.1, dark, 1)]; brows.forEach(b => head.add(b));
  const mouth = sph(er * 0.8, mat(0x7a2a22, 0.5), 0, -h * 0.12, 0.02, 1.5, 0.12, 0.6); head.add(mouth);
  const limbM = mat(d.accent || 0x2a2a2a, 0.6);
  const arms = [-1, 1].map(s => { const a = limb(0.05, 0.42, limbM, sph(0.07, limbM)); a.position.set(s * w * 0.48, cy, 0); a.userData.rest = s * 0.6; a.userData.handY = -(0.42 + 0.05 * 1.1); body.add(a); return a; });
  const legs = [-1, 1].map(s => { const l = limb(0.05, cy - h / 2 - 0.05 > 0.2 ? cy - h / 2 - 0.05 : 0.3, limbM, sph(0.08, dark, 0, 0, 0.04, 1, 0.6, 1.3)); l.position.set(s * w * 0.15, cy - h / 2, 0); root.add(l); return l; });
  return finish({ root, body, head, eyes, brows, mouth, arms, legs, browY: h * 0.1 + er * 2, mouthBase: 0.12, headY: cy, top: cy + h / 2,
                  headR: Math.max(w, h) / 2, torso: { y: cy, r: w / 2, h }, hipY: cy - h / 2, neckY: cy, legLen: 0.3, legR: 0.05, armR: 0.05, object: true });
}

function buildCritter(d) {
  if (d.object || d.objectRecipe) { const o = buildObjectBeing(d); if (o) return o; }
  const { root, body } = rigBase();
  const m = mat(d.body || 0xf4f1ea, 0.6), acc = mat(d.accent || 0x2c4a2a, 0.7), dark = mat(0x2a180e, 0.35);
  const head = new THREE.Group(); head.position.set(0, 1.05, 0); body.add(head);
  head.add(sph(0.85, m, 0, 0, 0, 1, 0.95, 0.9));
  if (d.band !== false) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.66, 0.72, 0.5, 28, 1, true), acc); b.position.y = -0.48; head.add(b); }
  if (d.ears) for (const s of [-1, 1]) { const e = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.34, 10), m); e.position.set(s * 0.45, 0.78, 0); e.rotation.z = -s * 0.3; head.add(e); }
  const eyes = [eye(-0.27, 0.15, 0.7, 0.14), eye(0.27, 0.15, 0.7, 0.14)]; eyes.forEach(e => head.add(e));
  const brows = [brow(-0.27, 0.38, 0.74, 0.14, dark, -1), brow(0.27, 0.38, 0.74, 0.14, dark, 1)]; brows.forEach(b => head.add(b));
  for (const s of [-1, 1]) head.add(sph(0.1, mat(0xff8f8f, 0.6), s * 0.48, -0.08, 0.6, 1, 0.6, 0.4));
  const mouth = sph(0.09, mat(0x7a2a22, 0.5), 0, -0.16, 0.76, 1.5, 0.12, 0.6); head.add(mouth);
  const arms = [-1, 1].map(s => { const a = limb(0.09, 0.28, m); a.position.set(s * 0.8, 1.0, 0.1); a.userData.rest = s * 0.5; a.userData.handY = -(0.28 + 0.09 * 1.1); body.add(a); return a; });
  const legs = [-1, 1].map(s => { const l = limb(0.1, 0.12, m, sph(0.13, dark, 0, 0, 0.05, 1, 0.6, 1.3)); l.position.set(s * 0.32, 0.3, 0); root.add(l); return l; });
  return finish({ root, body, head, eyes, brows, mouth, arms, legs, browY: 0.38, mouthBase: 0.12, headY: 1.05, top: 1.9,
                  headR: 0.85, torso: { y: 0.95, r: 0.78, h: 0.8 }, hipY: 0.3, neckY: 1.15, legLen: 0.12, legR: 0.1, armR: 0.09 });
}

function buildCharacter(d) {
  const c = d.type === "human" ? buildHuman(d) : d.type === "robot" ? buildRobot(d) : (d.type === "critter" || d.type === "blob") ? buildCritter(d) : buildAnimal(d);
  applyParts(c, d);   // costumes, features, held item, pose, effect (parts.js)
  const s = d.scale || 1;
  c.root.scale.setScalar(s); c.scale = s;
  // how this character moves: a robot stiff and exact, an old one slower and smaller, a child quick and big,
  // an animal lively (plan 20 part B)
  c.moveStyle = d.type === "robot" ? { spd: 0.85, amp: 0.8 } : d.age === "old" ? { spd: 0.78, amp: 0.75 }
    : d.age === "child" ? { spd: 1.15, amp: 1.08 } : d.type !== "human" ? { spd: 1.1, amp: 1.0 } : { spd: 1, amp: 0.95 };
  return c;
}

// ====================================================================== worlds
function skyTexture(top, mid, bottom) {
  const cv = document.createElement("canvas"); cv.width = 4; cv.height = 512;
  const g = cv.getContext("2d"), gr = g.createLinearGradient(0, 0, 0, 512);
  gr.addColorStop(0, top); gr.addColorStop(0.55, mid); gr.addColorStop(1, bottom);
  g.fillStyle = gr; g.fillRect(0, 0, 4, 512);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}
const MOODS = {
  day:    { sky: ["#5aa8f0", "#a9d6ff", "#ffe6bf"], fog: 0xe9e2c8, hemi: [0xdfefff, 0x6b5a2e, 1.15], sun: [0xffe2b8, 2.8], sunPos: [-7, 13, 9], exp: 1.05 },
  sunset: { sky: ["#3f4f9a", "#f08a5d", "#ffd39a"], fog: 0xf0b48a, hemi: [0xffd2b0, 0x5a3a2e, 1.0], sun: [0xffa860, 2.6], sunPos: [-12, 5, 6], exp: 1.0 },
  night:  { sky: ["#0b1233", "#22306a", "#46508a"], fog: 0x1f2a55, hemi: [0x8fa4ff, 0x1c2238, 1.1], sun: [0xb8c8ff, 2.0], sunPos: [6, 12, 7], exp: 1.45 },
  dark:   { sky: ["#10131c", "#262c3e", "#4a5064"], fog: 0x2a3040, hemi: [0x9aa8c4, 0x18181c, 0.95], sun: [0xc8d4ec, 1.7], sunPos: [5, 10, 6], exp: 1.45 },
  space:  { sky: ["#000004", "#0a0628", "#26103a"], fog: 0x1a0d2e, hemi: [0xb0a0ff, 0x201030, 0.7], sun: [0xffffff, 2.2], sunPos: [-6, 9, 8], exp: 1.05 },
};

function buildWorld(scene, w, seed) {
  const R = rng(seed || 7);
  const preset = w.preset || "forest_green";
  const kit = KITS[preset];   // the set kits (sets.js); the older worlds below stay as they were
  // light from the time of day (dawn … midnight) and the weather; horror "dark" and space keep their own looks
  const useTime = w.time && TIMES[w.time] && !["dark", "space"].includes(w.mood);
  const mood = weatherize(useTime ? TIMES[w.time] : (MOODS[w.mood] || MOODS.day), w.weather || "clear");
  const indoor = preset === "room" || !!(kit && kit.indoor);
  scene.background = skyTexture(...mood.sky);
  scene.fog = new THREE.Fog(mood.fog, indoor ? 30 : (mood.fogNear ?? (w.mood === "dark" ? 10 : 22)), indoor ? 80 : (mood.fogFar ?? (w.mood === "dark" ? 38 : 70)));
  if (kit && kit.backdrop) {   // a plain studio: one soft colour behind, the floor fading into it
    scene.background = new THREE.Color(kit.backdrop);
    scene.fog = new THREE.Fog(kit.backdrop, 14, 40);
  }
  // indoors by day a room is lit all round (lamps, windows): more soft light, so faces never sit in gloom (plan 20 part I)
  const roomLit = indoor && !["night", "dark", "space"].includes(w.mood);
  scene.add(new THREE.HemisphereLight(mood.hemi[0], mood.hemi[1], mood.hemi[2] * (roomLit ? 1.3 : 1)));
  const sun = new THREE.DirectionalLight(mood.sun[0], mood.sun[1]);
  sun.position.set(...mood.sunPos); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0004; sun.shadow.radius = 4;
  Object.assign(sun.shadow.camera, { left: -14, right: 14, top: 14, bottom: -14, near: 1, far: 60 });
  scene.add(sun);
  const fill = new THREE.DirectionalLight(roomLit ? 0xfff3e2 : 0xffffff, w.mood === "night" || w.mood === "dark" ? 0.5 : roomLit ? 0.6 : 0.35); fill.position.set(4, 4, 12); scene.add(fill);
  const particles = [], trees = [];
  let sea = null, foam = null;
  const addParticles = (n, colors, kind) => {
    const geo = kind === "snow" ? new THREE.SphereGeometry(0.035, 6, 4) : kind === "firefly" ? new THREE.SphereGeometry(0.03, 6, 4) : new THREE.PlaneGeometry(0.14, 0.1);
    for (let i = 0; i < n; i++) {
      const m = kind === "firefly" ? new THREE.MeshBasicMaterial({ color: 0xfff27a }) : kind === "snow" ? new THREE.MeshBasicMaterial({ color: 0xffffff }) :
        mat(colors[i % colors.length], 0.8, { side: THREE.DoubleSide });
      const p = new THREE.Mesh(geo, m);
      p.userData = { kind, x: (R() - 0.5) * 24, z: (R() - 0.5) * 12 - 2, y0: R() * 7, sp: 0.3 + R() * 0.5, ph: R() * 6 };
      scene.add(p); particles.push(p);
    }
  };
  const groundColor = (kit && kit.ground) || { forest_autumn: 0x8aab4a, forest_green: 0x6fae4a, village: 0x8fb35a, beach: 0xf0d9a0, snow: 0xf4f7fb, stadium: 0x5aa63f,
                        night: 0x2c4a33, room: 0xb07a4a, space: 0x6c4a8a, farm: 0x86b04c }[preset] || 0x6fae4a;
  if (!indoor) {
    const ground = new THREE.Mesh(new THREE.CircleGeometry(95, 64), mat(groundColor, 0.95));
    ground.rotation.x = -Math.PI / 2; ground.receiveShadow = true; ground.userData.surface = "ground"; scene.add(ground);   // (a real surface: photo.js)
  }
  // where the characters act (and a journey's road): nothing big stands there. m: a margin for wide things (a rock)
  const keepClear = (x, z, m = 0) => (Math.abs(x) < 7 + m && z > -4.5 - m && z < 6 + m) || (!!w.road && z < 8 && Math.abs(x - roadX(z)) < 3.4 + m);
  // real models from the library when the scene has them (models.js): the same places, real-shaped nature
  const lib = w.lib || {};
  const libTree = (s, palette, pine) => {
    if (preset === "snow") return null;   // snowy pines keep their snow caps
    let g;
    if (pine) g = "pine";
    else if (preset === "beach") g = R() < 0.8 ? "palm" : "tree";
    else {
      const hsl = c => { const o = {}; new THREE.Color(c).getHSL(o); return o; };
      const warm = palette.some(c => { const o = hsl(c); return o.h < 0.14 && o.s > 0.4; });
      const dark = palette.reduce((a, c) => a + hsl(c).l, 0) / palette.length < 0.3;
      g = warm ? "tree_fall" : dark ? "tree_dark" : "tree";
      if (preset === "jungle" && R() < 0.3) g = "palm";
    }
    const id = fromGroup(lib[g], R());
    if (!id) return null;
    const o = model(id, (pine ? 4.8 : 4.4) * s * (0.85 + R() * 0.3));
    o.rotation.y = R() * Math.PI * 2;
    // leaves in the place's own colours (green, autumn, dark jungle), brown bark
    const leaf = palette[Math.floor(R() * palette.length)];
    return paint(o, [[/^leafs/i, leaf], [/^wood(Bark|Birch)/i, R() < 0.5 ? 0x6e4224 : 0x7a5232], [/^grass$/i, 0x4f8f34]]);
  };
  const libThing = (group, height, rules) => { const id = fromGroup(lib[group], R()); const o = id ? model(id, height) : null; return o && rules ? paint(o, rules) : o; };
  const tree = (x, z, s, palette, pine = false) => {
    const real = libTree(s, palette, pine);
    if (real) { real.position.set(x, 0, z); scene.add(real); trees.push({ t: real, ph: R() * 6.28 }); return; }
    const t = new THREE.Group();
    if (pine) {
      const tr = new THREE.Mesh(new THREE.CylinderGeometry(0.14 * s, 0.2 * s, 0.9 * s, 10), mat(0x5a3a22, 0.9)); tr.position.y = 0.45 * s; t.add(tr);
      for (let k = 0; k < 3; k++) { const c = new THREE.Mesh(new THREE.ConeGeometry((1.2 - k * 0.3) * s, 1.3 * s, 14), mat(palette[k % palette.length], 0.85)); c.position.y = (1.3 + k * 0.75) * s; t.add(c); }
      if (preset === "snow") { const sc = new THREE.Mesh(new THREE.ConeGeometry(0.55 * s, 0.5 * s, 14), mat(0xffffff, 0.8)); sc.position.y = 3.05 * s; t.add(sc); }
    } else {
      const tr = new THREE.Mesh(new THREE.CylinderGeometry(0.16 * s, 0.26 * s, 2.2 * s, 12), mat(0x6e4224, 0.9)); tr.position.y = 1.1 * s; t.add(tr);
      const c0 = palette[Math.floor(R() * palette.length)];
      for (let k = 0; k < 4; k++) { const c = sph((0.8 + R() * 0.5) * s, mat(c0, 0.8), (R() - 0.5) * 1.1 * s, (2.6 + R() * 0.9) * s, (R() - 0.5) * 1.0 * s); t.add(c); }
    }
    t.position.set(x, 0, z); t.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } }); scene.add(t);
    trees.push({ t, ph: R() * 6.28 });
  };
  const forest = (palette, n = 55, pine = false) => {
    for (let i = 0; i < n; i++) { const x = (R() - 0.5) * 60, z = -5 - R() * 35; if (!keepClear(x, z)) tree(x, z, 0.8 + R() * 0.7, palette, pine); }
    for (const [x, z, s] of [[-8.6, -6.0, 1.1], [8.4, -6.4, 1.2], [9.5, 1.5, 1.0], [-10, 1.2, 0.9]]) tree(x, z, s, palette, pine);   // framing trees: outside where the characters act, behind the path they walk in on
  };
  // grass, rocks, flowers, mushrooms: real models when the scene has them, else the simple shapes
  // n real models of a group, or false when it did not load. clear: a margin to keep them out of where the characters
  // act (rocks and bushes are big: a character standing in one looks wrong); a spot there is tried again elsewhere
  const scatter = (group, n, height, spread, rules, clear = null) => {
    if (!(lib[group] || []).length) return false;
    for (let i = 0; i < n; i++) {
      const o = libThing(group, height(), rules);
      if (!o) return false;
      let at = spread();
      for (let k = 0; clear != null && k < 8 && keepClear(at[0], at[2], clear); k++) at = spread();
      if (clear != null && keepClear(at[0], at[2], clear)) continue;
      o.position.set(...at); o.rotation.y = R() * Math.PI * 2;
      if (w.road && Math.abs(o.position.x - roadX(o.position.z)) < 2.0) continue;   // never on a journey's road
      scene.add(o);
    }
    return true;
  };
  const tufts = (n, c = 0x4f8f34) => {
    if (scatter("grass", Math.ceil(n / 2), () => 0.22 + R() * 0.18, () => [(R() - 0.5) * 26, 0, (R() - 0.5) * 12 - 1],
                [[/^grass$/i, c]])) return;   // the place's own grass colour (dry, green, dark)
    for (let i = 0; i < n; i++) { const g = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.32, 5), mat(c, 0.9)); g.position.set((R() - 0.5) * 26, 0.15, (R() - 0.5) * 12 - 1); g.rotation.z = (R() - 0.5) * 0.4; scene.add(g); }
  };
  const rocks = n => {
    // beside and behind where the characters act, never under them (with a margin: a rock is wider than its middle)
    const spot = () => [(R() - 0.5) * 30, 0, -3 - R() * 9];
    if (scatter("rock", n, () => 0.45 + R() * 0.7, spot,
                [[/^grass$/i, 0x5f8f3a], [/^stone/i, R() < 0.5 ? 0xa9a49a : 0x979288]], 1.6)) return;   // grey stone, green moss on top
    for (let i = 0; i < n; i++) {
      let [x, , z] = spot();
      for (let k = 0; k < 8 && keepClear(x, z, 0.6); k++) [x, , z] = spot();
      if (keepClear(x, z, 0.6)) continue;
      const r = new THREE.Mesh(new THREE.DodecahedronGeometry(0.25 + R() * 0.3), mat(0x9a9488, 0.9)); r.position.set(x, 0.1, z); r.castShadow = r.receiveShadow = true; scene.add(r);
    }
  };
  const flowers = n => {
    if (scatter("flower", n, () => 0.3 + R() * 0.15, () => [(R() - 0.5) * 20, 0, (R() - 0.5) * 10 - 1],
                [[/^(grass|leafs)/i, 0x4f9a3a]])) {
      scatter("bush", Math.ceil(n / 3), () => 0.55 + R() * 0.35, () => [(R() - 0.5) * 24, 0, -3 - R() * 6],
              [[/^(leafs|grass)/i, 0x4f9a3a]], 0.8); return;   // (bushes too stay out of where the characters act)
    }
    for (let i = 0; i < n; i++) { const f = sph(0.08, mat([0xff5c8a, 0xffd23f, 0xffffff, 0xb57bff][i % 4], 0.6), (R() - 0.5) * 20, 0.12, (R() - 0.5) * 10 - 1); scene.add(f); }
  };
  const mushrooms = n => {
    // around where the characters act, never under their feet (a big mushroom cluster looks wrong there)
    if (scatter("mushroom", n, () => 0.3 + R() * 0.2, () => [(R() - 0.5) * 20, 0, (R() - 0.2) * 5], undefined, 0.2)) return;
    for (let i = 0; i < n; i++) { const m = new THREE.Group(); const st = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.07, 0.22, 10), mat(0xf5ecd8)); st.position.y = 0.11; const cp = new THREE.Mesh(new THREE.SphereGeometry(0.15, 16, 10, 0, Math.PI * 2, 0, Math.PI / 2), mat(0xd23a2e, 0.5)); cp.position.y = 0.2; m.add(st, cp); m.position.set((R() - 0.5) * 14, 0, (R() - 0.2) * 4); m.traverse(o => { if (o.isMesh) o.castShadow = true; }); scene.add(m); }
  };
  const hills = c => { for (let i = 0; i < 7; i++) { const h = sph(9 + R() * 6, mat(c, 1), -40 + i * 13, -5, -42 - R() * 8, 1, 0.6, 1); h.castShadow = false; scene.add(h); } };
  const house = (x, z, rot, wall, roof) => {
    const g = new THREE.Group();
    const b = new THREE.Mesh(new THREE.BoxGeometry(2.6, 2, 2.2), mat(wall, 0.85)); b.position.y = 1; g.add(b);
    const r = new THREE.Mesh(new THREE.ConeGeometry(2.1, 1.3, 4), mat(roof, 0.7)); r.position.y = 2.65; r.rotation.y = Math.PI / 4; g.add(r);
    const door = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.1, 0.05), mat(0x6e4224, 0.7)); door.position.set(0, 0.55, 1.11); g.add(door);
    for (const s of [-1, 1]) { const wdw = new THREE.Mesh(new THREE.BoxGeometry(0.45, 0.45, 0.05), mat(0x9fd3ff, 0.2)); wdw.position.set(s * 0.85, 1.25, 1.11); g.add(wdw); }
    g.position.set(x, 0, z); g.rotation.y = rot; g.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } }); scene.add(g);
  };

  // a library model placed in the set: `h` units tall at (x, y, z), turned by rot; null when it did not load, so a
  // place can build its shapes instead
  const place = (id, x, z, h, rot = 0, y = 0, rules = null) => {
    const o = model(id, h);
    if (!o) return null;
    o.position.set(x, y, z); o.rotation.y = rot;
    if (rules) paint(o, rules);
    scene.add(o); return o;
  };
  // the same, sized by its longest side (for long, low things: a market stall, a cart, a dock)
  const placeFit = (id, x, z, maxDim, rot = 0, y = 0) => {
    const o = modelFit(id, maxDim);
    if (!o) return null;
    o.position.set(x, y, z); o.rotation.y = rot; scene.add(o); return o;
  };
  const K = { scene, R, mat, sph, w, tree, forest, tufts, rocks, flowers, mushrooms, hills, house, addParticles, keepClear,
              place, placeFit, has: hasModel };
  if (kit) {
    kit.build(K);
  } else if (preset === "forest_autumn" || preset === "forest_green" || preset === "night" || preset === "farm") {
    const pal = preset === "forest_autumn" ? [0xe8742c, 0xf2a23a, 0xd8542b, 0xf0c24a, 0x6fa33f]
      : preset === "night" ? [0x1f3d2a, 0x24452f, 0x2f5a3a] : [0x4f9a3a, 0x6cb648, 0x3f8a34, 0x8cc35a];
    hills(preset === "night" ? 0x1e3326 : 0x9bbf63);
    forest(pal, preset === "farm" ? 25 : 55);
    tufts(preset === "night" ? 90 : 160, preset === "night" ? 0x2a5a30 : 0x4f8f34);
    rocks(8); mushrooms(preset === "night" ? 4 : 9);
    if (preset !== "night") flowers(20);
    if (preset === "farm") { house(-8, -6, 0.4, 0xc0392b, 0x6e2c1f); for (let i = -6; i <= 6; i++) { const p = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.9, 0.1), mat(0xd9b98a)); p.position.set(i * 1.2, 0.45, -4.6); scene.add(p); } const rail = new THREE.Mesh(new THREE.BoxGeometry(14.6, 0.08, 0.06), mat(0xd9b98a)); rail.position.set(0, 0.7, -4.6); scene.add(rail); }
    const log = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.36, 2.6, 18), mat(0x7a4b28, 0.9)); log.rotation.z = Math.PI / 2; log.rotation.y = 0.35; log.position.set(8.8, 0.32, -3.4);   /* beside where the characters act, not in it */ log.castShadow = true; scene.add(log);
    if (preset === "forest_autumn") addParticles(140, [0xe8742c, 0xf2a23a, 0xd8542b, 0xf0c24a], "leaf");
    if (preset === "forest_green" || preset === "farm") addParticles(40, [0x9fdc6a, 0xc8f08a], "leaf");
    if (preset === "night") {
      addParticles(60, [], "firefly");
      const moon = sph(2.2, new THREE.MeshBasicMaterial({ color: 0xfff6d8 }), -18, 22, -60); moon.castShadow = false; scene.add(moon);
    }
  } else if (preset === "stadium") {
    // a cricket ground: mown field, pitch with stumps, boundary rope, stands full of people, floodlights
    for (let k = 0; k < 7; k++) { const ring = new THREE.Mesh(new THREE.RingGeometry(4 + k * 4, 6 + k * 4, 64), mat(k % 2 ? 0x5aa63f : 0x67b84a, 0.95)); ring.rotation.x = -Math.PI / 2; ring.position.y = 0.006; ring.receiveShadow = true; scene.add(ring); }
    const pitch = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 18), mat(0xcdb98a, 1)); pitch.rotation.x = -Math.PI / 2; pitch.position.set(0, 0.014, -11); pitch.receiveShadow = true; scene.add(pitch);
    for (const z of [-3.2, -18.8]) {
      const crease = new THREE.Mesh(new THREE.PlaneGeometry(2.6, 0.06), mat(0xffffff, 0.6)); crease.rotation.x = -Math.PI / 2; crease.position.set(0, 0.02, z + (z > -10 ? -1.2 : 1.2)); scene.add(crease);
      for (const x of [-0.2, 0, 0.2]) { const st = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.72, 8), mat(0xf4e9c8, 0.5)); st.position.set(x, 0.36, z); st.castShadow = true; scene.add(st); }
      const bail = new THREE.Mesh(new THREE.BoxGeometry(0.46, 0.03, 0.04), mat(0xf4e9c8, 0.5)); bail.position.set(0, 0.73, z); scene.add(bail);
    }
    const rope = new THREE.Mesh(new THREE.TorusGeometry(30, 0.08, 6, 96), mat(0xffffff, 0.6)); rope.rotation.x = Math.PI / 2; rope.position.y = 0.08; scene.add(rope);
    const crowdM = [0x2f7fe0, 0xd8343c, 0xf2c12e, 0xffffff, 0x1d4fa0, 0xff8a1f, 0x3f9a3a].map(c => mat(c, 0.8));
    for (let tier = 0; tier < 4; tier++) {
      const r0 = 34 + tier * 2.4, h = 0.9 + tier * 1.4;
      const step = new THREE.Mesh(new THREE.CylinderGeometry(r0 + 2.4, r0 + 2.4, 1.2, 64, 1, true, Math.PI * 0.05, Math.PI * 1.9), mat(0x8a94a6, 0.9, { side: THREE.DoubleSide })); step.position.y = h - 0.6; scene.add(step);
      for (let k = 0; k < 120; k++) { const a = Math.PI * (0.55 + 0.9 * (k / 120)) + Math.PI * 0.5, rr = r0 + 1.2 + (R() - 0.5) * 1.2; const fan = sph(0.32, crowdM[(k + tier) % crowdM.length], Math.cos(a) * rr, h + 0.3, Math.sin(a) * rr * -1, 1, 1.3, 1); fan.castShadow = false; fan.position.z = -Math.abs(fan.position.z); scene.add(fan); }
    }
    const pav = new THREE.Group(); pav.add(new THREE.Mesh(new THREE.BoxGeometry(14, 6, 4), mat(0xb7553a, 0.8))); const proof = new THREE.Mesh(new THREE.BoxGeometry(15, 0.5, 4.6), mat(0x3a4a5a, 0.7)); proof.position.y = 3.2; pav.add(proof);
    for (let k = -2; k <= 2; k++) { const win = new THREE.Mesh(new THREE.PlaneGeometry(1.6, 1.4), mat(0xf3e3c3, 0.4)); win.position.set(k * 2.6, 0.6, 2.01); pav.add(win); }
    pav.position.set(0, 3, -46); scene.add(pav);
    for (const [x, z] of [[-30, -30], [30, -30], [-38, 4], [38, 4]]) {
      const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.45, 22, 10), mat(0x9aa4b4, 0.5)); pole.position.set(x, 11, z); scene.add(pole);
      const lamp = new THREE.Mesh(new THREE.BoxGeometry(4, 2.2, 0.5), new THREE.MeshBasicMaterial({ color: 0xfffbe0 })); lamp.position.set(x, 22.5, z); lamp.lookAt(0, 0, 0); scene.add(lamp);
    }
  } else if (preset === "village") {
    hills(0x9bbf63);
    const walls = [0xf3d7a6, 0xf0b9a0, 0xd9e7f5, 0xfff1c9], roofs = [0xc0392b, 0x8e4a2c, 0x2e6fb0, 0xd35400];
    [[-9, -6, 0.3], [-4, -9, 0.1], [3.5, -9.5, -0.1], [9, -6, -0.35], [-14, -2, 0.7], [14, -2, -0.7]].forEach(([x, z, r], i) => house(x, z, r, walls[i % 4], roofs[i % 4]));
    forest([0x4f9a3a, 0x6cb648, 0xe8a23a], 30);
    const path = new THREE.Mesh(new THREE.PlaneGeometry(3, 40), mat(0xd9c08a, 1)); path.rotation.x = -Math.PI / 2; path.position.set(0, 0.012, -10); path.receiveShadow = true; scene.add(path);
    const well = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.8, 18), mat(0x9a9488, 0.9)); well.position.set(-5, 0.4, -2.5); well.castShadow = true; scene.add(well);
    tufts(80); flowers(30); addParticles(25, [0xffffff, 0xfff0a0], "leaf");
  } else if (preset === "beach") {
    sea = new THREE.Mesh(new THREE.PlaneGeometry(200, 60), mat(0x2fa7d6, 0.25, { metalness: 0.1 })); sea.rotation.x = -Math.PI / 2; sea.position.set(0, 0.03, -38); sea.userData.sea = true; scene.add(sea);
    foam = new THREE.Mesh(new THREE.PlaneGeometry(200, 1.2), mat(0xffffff, 0.6)); foam.rotation.x = -Math.PI / 2; foam.position.set(0, 0.04, -8.4); foam.userData.foam = true; scene.add(foam);
    for (const [x, z, s] of [[-8, -3, 1.2], [8.5, -4, 1.1], [-12, 0, 1.0], [12, 1, 1.3]]) {
      const g = new THREE.Group();
      for (let k = 0; k < 6; k++) { const seg = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.2, 0.6, 10), mat(0x9a6a3a, 0.9)); seg.position.set(k * 0.07, 0.3 + k * 0.55, 0); g.add(seg); }
      for (let k = 0; k < 7; k++) { const lf = sph(0.9, mat(0x3f9a3a, 0.7), 0.4, 3.5, 0, 1.3, 0.12, 0.38); lf.rotation.y = (k / 7) * Math.PI * 2; lf.position.set(0.4 + Math.cos((k / 7) * Math.PI * 2) * 0.8, 3.35, Math.sin((k / 7) * Math.PI * 2) * 0.8); g.add(lf); }
      g.position.set(x, 0, z); g.scale.setScalar(s); g.traverse(o => { if (o.isMesh) o.castShadow = true; }); scene.add(g);
    }
    for (let i = 0; i < 10; i++) { const sh = sph(0.1, mat([0xffc2d1, 0xffffff, 0xf2d0a0][i % 3], 0.5), (R() - 0.5) * 18, 0.05, (R() - 0.5) * 8, 1, 0.5, 1); scene.add(sh); }
    rocks(5);
  } else if (preset === "snow") {
    hills(0xe9eef5);
    forest([0x2f6b46, 0x3a7a52], 50, true);
    rocks(6);
    const sm = new THREE.Group(); sm.add(sph(0.6, mat(0xffffff, 0.8), 0, 0.55, 0)); sm.add(sph(0.42, mat(0xffffff, 0.8), 0, 1.4, 0)); sm.add(sph(0.3, mat(0xffffff, 0.8), 0, 2.05, 0));
    const nose = new THREE.Mesh(new THREE.ConeGeometry(0.06, 0.3, 10), mat(0xff8a1f, 0.5)); nose.rotation.x = Math.PI / 2; nose.position.set(0, 2.05, 0.38); sm.add(nose);
    sm.position.set(-5.5, 0, -2.5); sm.traverse(o => { if (o.isMesh) o.castShadow = true; }); scene.add(sm);
    addParticles(220, [], "snow");
  } else if (preset === "space") {
    for (let i = 0; i < 300; i++) { const s = sph(0.08 + R() * 0.1, new THREE.MeshBasicMaterial({ color: 0xffffff }), (R() - 0.5) * 160, 5 + R() * 60, -60 - R() * 30); s.castShadow = false; scene.add(s); }
    const planet = sph(9, mat(0xf08a5d, 0.7), 26, 20, -70); planet.castShadow = false; scene.add(planet);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(13, 0.6, 8, 60), mat(0xffd39a, 0.6)); ring.position.copy(planet.position); ring.rotation.x = 1.2; scene.add(ring);
    for (let i = 0; i < 18; i++) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.9 + R() * 1.4, 1.2 + R() * 1.6, 0.25, 18, 1, true), mat(0x4e3468, 0.9)); c.position.set((R() - 0.5) * 50, 0.08, -6 - R() * 30); scene.add(c); }
    rocks(10);
    const rocket = new THREE.Group(); const b = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.7, 3.2, 20), mat(0xf4f4f4, 0.4)); b.position.y = 2.1; rocket.add(b);
    const n = new THREE.Mesh(new THREE.ConeGeometry(0.6, 1.2, 20), mat(0xe74c3c, 0.4)); n.position.y = 4.3; rocket.add(n);
    for (let k = 0; k < 3; k++) { const f = new THREE.Mesh(new THREE.BoxGeometry(0.1, 1, 0.8), mat(0xe74c3c, 0.4)); f.position.set(Math.cos(k * 2.1) * 0.65, 0.8, Math.sin(k * 2.1) * 0.65); f.rotation.y = -k * 2.1; rocket.add(f); }
    rocket.position.set(-7.5, 0, -4); rocket.traverse(o => { if (o.isMesh) o.castShadow = true; }); scene.add(rocket);
    addParticles(50, [], "firefly");
  } else if (indoor) {
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(30, 30), mat(0xb07a4a, 0.8)); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
    const wallM = mat(w.wall || 0xf3e3c3, 0.95);
    const back = new THREE.Mesh(new THREE.PlaneGeometry(30, 9), wallM); back.position.set(0, 4.5, -5); back.receiveShadow = true; scene.add(back);
    for (const s of [-1, 1]) { const side = new THREE.Mesh(new THREE.PlaneGeometry(20, 9), wallM); side.position.set(s * 11, 4.5, 3); side.rotation.y = -s * Math.PI / 2; scene.add(side); }
    const win = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 2.2), new THREE.MeshBasicMaterial({ color: w.mood === "night" ? 0x1b2650 : 0x9fd3ff })); win.position.set(-3.5, 3.6, -4.98); scene.add(win);
    const frame = new THREE.Mesh(new THREE.BoxGeometry(3.4, 0.12, 0.1), mat(0xffffff)); frame.position.set(-3.5, 3.6, -4.9); scene.add(frame);
    const rug = new THREE.Mesh(new THREE.CircleGeometry(3.2, 40), mat(0xd8543b, 0.9)); rug.rotation.x = -Math.PI / 2; rug.position.set(0, 0.01, 0.5); rug.receiveShadow = true; scene.add(rug);
    const sofa = new THREE.Group(); const seat = new THREE.Mesh(new THREE.BoxGeometry(3.6, 0.6, 1.2), mat(0x2f7fe0, 0.8)); seat.position.y = 0.5; sofa.add(seat);
    const backr = new THREE.Mesh(new THREE.BoxGeometry(3.6, 1.0, 0.35), mat(0x2f7fe0, 0.8)); backr.position.set(0, 1.1, -0.45); sofa.add(backr);
    sofa.position.set(4.5, 0, -3.6); sofa.traverse(o => { if (o.isMesh) { o.castShadow = o.receiveShadow = true; } }); scene.add(sofa);
    const table = new THREE.Mesh(new THREE.CylinderGeometry(0.8, 0.8, 0.08, 24), mat(0x7a4b28, 0.6)); table.position.set(-4.5, 1.0, -2.5); table.castShadow = true; scene.add(table);
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.1, 1, 10), mat(0x7a4b28, 0.6)); leg.position.set(-4.5, 0.5, -2.5); scene.add(leg);
    const lamp = new THREE.PointLight(0xffd8a0, 1.2, 14); lamp.position.set(-4.5, 3.2, -2); scene.add(lamp);
    for (let i = 0; i < 3; i++) { const pic = new THREE.Mesh(new THREE.PlaneGeometry(1, 0.8), mat([0xf2a23a, 0x6cb648, 0xb57bff][i], 0.6)); pic.position.set(1.5 + i * 1.6, 3.6, -4.97); scene.add(pic); }
  }
  if (w.road) journeyRoad(scene, w, R);   // setting off somewhere: the road there and the place far away (roadmap Step 2)
  // a new kind of place, designed once (studio/anim3d/places.py): the things that dress it, around the stage
  for (const it of w.design || []) {
    const o = it.model && hasModel(it.model) ? placeFit(it.model, it.x, it.z, it.size, it.rot) : null;
    if (!o && it.parts) { const r = fromRecipe(it.parts, it.size); r.g.position.set(it.x, 0, it.z); r.g.rotation.y = it.rot; scene.add(r.g); }
  }
  if (!indoor && preset !== "space") buildSky(K, mood, !!w._photoSky);   // clouds, sun or moon, stars (sets.js); with a photo sky only the moon
  if (!kit && w.culture === "british") {   // the older built-in worlds (the village, the woods) in Britain too
    try { dressBritish({ scene, w, R, mat: (c, r) => mat(c, r) }, preset); } catch (e) { console.warn("british dressing", e); }
  }
  return { particles, trees, sea, foam, sun, preset, exp: mood.exp, sky: mood.sky, ground: indoor ? 0x8a7a6a : groundColor, indoor };
}

// ---------------------------------------------------------------- journeys: a road to a far place (roadmap Step 2)
const roadX = z => 2.4 * Math.sin(z * 0.055);   // the road's middle at depth z (the same in director.py road_x)
function journeyRoad(scene, w, R) {
  const look = { desert: [0xd9b27a, 0xc49a5e], snow: [0xdfe6ee, 0xb9c3cf], mountain: [0x9a8f80, 0x7a7064],
    village: [0xc9a46f, 0xa8844f] }[w.preset] || [0xb08a5a, 0x8a6a40];
  const pts = [];
  for (let z = 14; z >= -90; z -= 2) pts.push(new THREE.Vector3(roadX(z), 0.025, z));
  const curve = new THREE.CatmullRomCurve3(pts), n = 160, half = 1.35;
  const pos = [], idx = [];
  for (let i = 0; i <= n; i++) {
    const p = curve.getPoint(i / n), tg = curve.getTangent(i / n), side = new THREE.Vector3(-tg.z, 0, tg.x).normalize();
    pos.push(p.x + side.x * half, 0.025, p.z + side.z * half, p.x - side.x * half, 0.025, p.z - side.z * half);
    if (i < n) idx.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1, 2 * i + 3, 2 * i + 2);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx); g.computeVertexNormals();
  const rm = mat(look[0], 0.95).clone(); rm.side = THREE.DoubleSide;   // (seen whichever way its triangles face)
  const road = new THREE.Mesh(g, rm); road.receiveShadow = true; road.position.y = 0.02; scene.add(road);
  for (let z = 10; z > -80; z -= 1.7) for (const s of [-1, 1]) {   // stones along both edges
    if (R() < 0.35) continue;
    const st = new THREE.Mesh(new THREE.DodecahedronGeometry(0.12 + R() * 0.12, 0), mat(look[1], 0.9));
    st.position.set(roadX(z) + s * (half + 0.2 + R() * 0.3), 0.06, z + R()); st.rotation.set(R(), R(), R()); scene.add(st);
  }
  // the place at the road's end, far away and big (seen through the haze)
  const far = new THREE.Group(), m = c => { const x = mat(c, 0.85); x.fog = false; return x; };
  const dest = (w.road && w.road.dest) || "mountain";
  if (dest === "mountain" || dest === "forest") {
    far.add(Object.assign(new THREE.Mesh(new THREE.ConeGeometry(26, 30, 7), m(dest === "forest" ? 0x3f7a3a : 0x7f8a98))));
    far.children[0].position.y = 15;
    if (dest === "mountain") { const cap = new THREE.Mesh(new THREE.ConeGeometry(9.5, 11, 7), m(0xf4f7fb)); cap.position.y = 25; far.add(cap); }
    for (const s of [-1, 1]) { const hill = new THREE.Mesh(new THREE.ConeGeometry(17, 18, 7), m(dest === "forest" ? 0x4f8a3f : 0x8f98a4)); hill.position.set(s * 24, 9, 8); far.add(hill); }
  } else if (dest === "river") {   // the road ends at the water, hills on the far side
    const wtr = new THREE.Mesh(new THREE.PlaneGeometry(140, 26), m(0x3f9fd8)); wtr.rotation.x = -Math.PI / 2; wtr.position.set(0, 0.05, -4); far.add(wtr);
    for (const s of [-1, 0, 1]) { const hill = new THREE.Mesh(new THREE.ConeGeometry(16, 12, 7), m(0x5f9a4a)); hill.position.set(s * 26, 6, -24); far.add(hill); }
  } else if (dest === "temple") {
    for (let k = 0; k < 3; k++) { const b = new THREE.Mesh(new THREE.BoxGeometry(18 - k * 5, 4, 14 - k * 4), m(0xe8c08a)); b.position.y = 2 + k * 4; far.add(b); }
    const sp = new THREE.Mesh(new THREE.ConeGeometry(4, 14, 8), m(0xd9a35a)); sp.position.y = 19; far.add(sp);
  } else if (dest === "castle") {
    const keep = new THREE.Mesh(new THREE.BoxGeometry(20, 12, 10), m(0xb8b0a4)); keep.position.y = 6; far.add(keep);
    for (const [x, z] of [[-11, 5], [11, 5], [-11, -5], [11, -5]]) { const tw = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 2.6, 18, 12), m(0xa8a094)); tw.position.set(x, 9, z); far.add(tw);
      const rf = new THREE.Mesh(new THREE.ConeGeometry(3, 5, 12), m(0x8a3a3a)); rf.position.set(x, 20.5, z); far.add(rf); }
  } else {   // a village or a city: rooftops at the end of the road
    const city = dest === "city";
    for (let k = 0; k < 9; k++) { const h = city ? 8 + R() * 16 : 4 + R() * 2, b = new THREE.Mesh(new THREE.BoxGeometry(5 + R() * 3, h, 5), m(city ? 0x9aa6b8 : 0xe8d2b0));
      b.position.set((k - 4) * 6.5, h / 2, R() * 6); far.add(b);
      if (!city) { const r = new THREE.Mesh(new THREE.ConeGeometry(4.4, 3, 4), m(0xb5563a)); r.position.set((k - 4) * 6.5, h + 1.5, b.position.z); r.rotation.y = Math.PI / 4; far.add(r); } }
  }
  far.position.set(roadX(-95), 0, -105); scene.add(far);
}

function updateWorld(world, t) {
  for (const tr of world.trees || []) tr.t.rotation.z = Math.sin(t * 0.45 + tr.ph) * 0.025;
  if (world.sea) world.sea.position.y = 0.03 + Math.sin(t * 1.1) * 0.015;
  if (world.foam) world.foam.position.z = -8.4 + Math.sin(t * 1.1) * 0.35;
  for (const p of world.particles) {
    const d = p.userData;
    if (d.kind === "firefly") {
      p.position.set(d.x + Math.sin(t * 0.6 + d.ph) * 1.2, 0.6 + (d.y0 % 3) + Math.sin(t * 0.9 + d.ph) * 0.4, d.z + Math.cos(t * 0.5 + d.ph) * 0.8);
      p.visible = Math.sin(t * 2 + d.ph * 3) > -0.3;
    } else {
      const y = 7 - ((d.y0 + t * d.sp * (d.kind === "snow" ? 0.8 : 1)) % 7);
      p.position.set(d.x + Math.sin(t * 0.9 + d.ph) * 0.6, y, d.z + Math.cos(t * 0.7 + d.ph) * 0.3);
      if (d.kind === "leaf") p.rotation.set(t * 2 + d.ph, t * 1.3, t * 1.7 + d.ph);
    }
  }
}

// ====================================================================== performance (actions, faces, camera)
// blinking like a person (plan 20 part N): not on a clock but every 1.5 to 7 s, now and then twice in a row; the lids
// close fast and open a little slower. (It was one blink every 2.7 s exactly: it looked mechanical.) 1 = eyes open
const cellRand = (n, seed, k) => { const x = Math.sin(n * 12.9898 + seed * 78.233 + k * 37.719) * 43758.5453; return x - Math.floor(x); };
function oneBlink(ph) { return ph < 0 || ph > 0.17 ? 1 : ph < 0.05 ? 1 - 0.95 * ph / 0.05 : 0.05 + 0.95 * (ph - 0.05) / 0.12; }
function blinkAmt(t, seed) {
  const CELL = 4.5, n = Math.floor(t / CELL);
  let v = 1;
  for (const m of [n - 1, n]) {   // (a blink late in the cell before can still be closing)
    const at = m * CELL + cellRand(m, seed, 1) * 3.2;
    v = Math.min(v, oneBlink(t - at));
    if (cellRand(m, seed, 2) < 0.2) v = Math.min(v, oneBlink(t - at - 0.3));   // a double blink
  }
  return v;
}

let S = null;   // the live scene

window.setup = async (spec) => {
  matCache.clear();
  const W = spec.w || 1920, H = spec.h || 1080;
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(W, H, false);
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.outputColorSpace = THREE.SRGBColorSpace;
  document.body.innerHTML = ""; document.body.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  await loadModels(spec.models);   // the real models this place uses (models.js), before it is built
  const photo = await loadPhoto(spec.world, spec.render_style);   // real sky and ground, when downloaded (photo.js)
  if (photo && photo.sky && spec.world) spec.world._photoSky = true;
  const world = buildWorld(scene, spec.world || {}, (spec.world && spec.world.seed) || spec.seed || 1);   // a named place keeps its layout
  for (const path of (spec.world || {}).paths || []) footpath(scene, path, (spec.world || {}).preset);
  photoSurfaces(scene, photo, renderer);
  const photoDome = photoSky(scene, photo, world, spec.world || {}, [W, H]);
  const life = buildLife(scene, spec.world || {}, world, spec);   // grass in the wind, rays, lanterns, passers-by (life.js)
  renderer.toneMappingExposure = world.exp || (MOODS[(spec.world || {}).mood] || MOODS.day).exp;
  const cast = {};
  (spec.cast || []).forEach((c, i) => {
    const ch = buildCharacter(c.design || {});
    const clones = new Map();   // their own copies of the shared materials, with a subtle surface
    const toonMode = (spec.render_style || "cinematic") === "toon";
    ch.root.traverse(o => {
      if (!o.isMesh || !o.material || !o.material.isMeshStandardMaterial || o.material.roughness < 0.64) return;
      if (!clones.has(o.material)) { const m = o.material.clone(); if (!toonMode) { m.bumpMap = weave(); m.bumpScale = 0.55; } m.roughness = Math.min(1, m.roughness + 0.08); clones.set(o.material, m); }
      o.material = clones.get(o.material);
    });
    contactShadow(ch.root, 0.95);
    characterLife(ch);   // eyelids, eyes that follow, parts that sway (life.js)
    ch.id = c.id; ch.x = c.x; ch.z = c.z || 0; ch.restYaw = c.yaw || 0; ch.seed = 0.2 + i * 0.7;
    // how they move: walk segments {t0, t1, pts: [[x, z], ...], kind: in|move|out} (studio/anim3d/blocking.py)
    ch.walk = (c.walk || []).map(w => routeOf(w));
    ch.walkStyles = c.walk_styles || null;   // real people's walks by name (walks.py; each walk names its style)
    ch.show = c.show ?? null; ch.hide = c.hide ?? null;
    if (c.enter && !ch.walk.length) {   // older scene files: one walk in from the side
      ch.walk = [routeOf({ t0: c.enter.t0, t1: c.enter.t1, pts: [[c.enter.from_x, ch.z], [c.x, ch.z]], kind: "in" })]; ch.show = c.enter.t0;
    }
    ch.root.position.set(ch.x, 0, ch.z);
    if (c.night_rim) {   // moonlit rim from behind + a soft key from the front, so faces read in the dark
      const rim = new THREE.PointLight(0xa8c0ff, 6, 7, 1.6); rim.position.set(0, 3.2, -1.6); ch.root.add(rim);
      const key = new THREE.PointLight(0xffe2c0, 3.5, 7, 1.6); key.position.set(0.8, 2.4, 2.6); ch.root.add(key);
    }
    scene.add(ch.root); cast[c.id] = ch;
  });
  const camera = new THREE.PerspectiveCamera(spec.fov || 36, W / H, 0.1, 300);
  // what the narration talks about (story.js); it can build a small figure of an absent character for a bubble
  await loadAnimals(spec.story);   // the story's real animals (animals.js), when downloaded
  const story = buildStory(scene, spec, cast, world, d => buildCharacter(d || {}));
  const sky = world.sky || ["#9fd3ff", "#cfe8ff", "#e8f4ff"];
  skyLight(renderer, scene, sky[0], sky[1] || sky[0], world.ground || 0x6fae4a);   // light and reflections from the sky
  const post = makePost(renderer, W, H, spec.render_style || "cinematic");
  S = { spec, renderer, scene, world, cast, camera, W, H, story, post, life, photoDome, look: { focus: 8, aperture: 0 } };
  renderer.render(scene, camera);
  return { ok: true, gpu: (() => { const gl = renderer.getContext(); const x = gl.getExtension("WEBGL_debug_renderer_info"); return x ? gl.getParameter(x.UNMASKED_RENDERER_WEBGL) : ""; })() };
};

// a worn footpath on the ground along the way someone walked in, so they come from somewhere
function footpath(scene, pts, preset) {
  const col = { snow: 0xdfe6ee, desert: 0xd4b070, temple: 0xc9b089, castle: 0xb8ad98, palace: 0xc9b089, graveyard: 0x8a7a5a }[preset] || 0xa88e62;
  const m = mat(col, 1);
  for (let i = 0; i + 1 < pts.length; i++) {
    const [ax, az] = pts[i], [bx, bz] = pts[i + 1], L = Math.hypot(bx - ax, bz - az);
    if (L < 0.3) continue;
    const seg = new THREE.Mesh(new THREE.PlaneGeometry(1.25, L + 1.1), m);
    seg.rotation.x = -Math.PI / 2; seg.rotation.z = Math.atan2(bx - ax, bz - az);   // lie flat, long side along the walk
    seg.rotation.order = "XYZ";
    seg.position.set((ax + bx) / 2, 0.015 + i * 0.001, (az + bz) / 2); seg.receiveShadow = true; scene.add(seg);
    const end = new THREE.Mesh(new THREE.CircleGeometry(0.9, 20), m); end.rotation.x = -Math.PI / 2; end.position.set(bx, 0.016, bz); scene.add(end);
  }
}

// the mouth's shape from the voice itself (studio/lipsync.py, Rhubarb): how open and how wide each of its shapes is;
// each shape is eased into from the one before over 60 ms (a mouth never snaps)
const MOUTH = { A: [0, 0.95], B: [0.22, 1.1], C: [0.5, 1.2], D: [0.9, 1.1], E: [0.6, 0.8], F: [0.3, 0.62], G: [0.15, 1.0],
                H: [0.45, 1.0], X: [0, 1.0] };
function mouthAt(t, who) {
  const cues = S.spec.mouth;
  if (!cues || !cues.length) return null;
  const l = (S.spec.lines || []).find(l => t >= l.s - 0.02 && t <= l.e + 0.05);
  if (!l || l.who !== who) return null;   // (the voice track is everyone's: the shape goes to whoever is speaking)
  let lo = 0, hi = cues.length - 1;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (cues[m][0] <= t) lo = m; else hi = m - 1; }
  const cur = cues[lo], prev = cues[lo - 1];
  const a = MOUTH[cur[2]] || MOUTH.X, b = prev ? (MOUTH[prev[2]] || MOUTH.X) : MOUTH.X;
  const k = ease(clamp01((t - cur[0]) / 0.06));
  return { open: lerp(b[0], a[0], k), wide: lerp(b[1], a[1], k) };
}
function speaking(t, who) {
  const m = mouthAt(t, who);
  if (m) return m.open;
  for (const w of S.spec.words || []) if (w.who === who && t >= w.s && t <= w.e) {
    const u = (t - w.s) / Math.max(0.05, w.e - w.s), syl = Math.max(1, Math.round([...w.w].length / 2.4));
    return 0.3 + 0.7 * Math.abs(Math.sin(Math.PI * syl * u));
  }
  return 0;
}
const active = (t, who, type) => (S.spec.actions || []).find(a => a.who === who && a.type === type && t >= a.t0 && t <= a.t1);
const emotionSpan = (t, who) => (S.spec.emotions || []).find(a => a.who === who && t >= a.t0 && t <= a.t1);
const emotionAt = (t, who) => { const e = emotionSpan(t, who); return e ? e.emo : ""; };
// how far into a feeling's pose they are (0..1): it comes on and goes off over about half a second, never in one frame;
// the same feeling over several lines in a row is one stretch (it does not dip between them)
function feelK(t, who) {
  const e = emotionSpan(t, who);
  if (!e) return 0;
  const same = (S.spec.emotions || []).filter(a => a.who === who && a.emo === e.emo);
  let t0 = e.t0, t1 = e.t1, grew = true;
  while (grew) {
    grew = false;
    for (const a of same) {
      if (a.t0 < t0 && a.t1 >= t0 - 0.3) { t0 = a.t0; grew = true; }
      if (a.t1 > t1 && a.t0 <= t1 + 0.3) { t1 = a.t1; grew = true; }
    }
  }
  return ease(clamp01(Math.min((t - t0) / 0.5, (t1 - t) / 0.5)));
}
const speakerAt = t => { const l = (S.spec.lines || []).find(l => t >= l.s - 0.05 && t <= l.e + 0.2); return l ? l.who : null; };

function resetPose(c) {
  c.body.position.set(0, 0, 0); c.body.rotation.set(c.robot ? 0 : c.body.rotation.x * 0, 0, 0); c.head.rotation.set(0, 0, 0);
  c.arms.forEach(a => a.rotation.set(0, 0, a.userData.rest)); c.legs.forEach(l => l.rotation.set(0, 0, 0));
  [...c.arms, ...c.legs].forEach(l => { if (l.userData.joint) l.userData.joint.rotation.set(0, 0, 0); });
  c.root.position.y = 0; c.body.scale.set(1, 1, 1); c.root.rotation.x = 0; c.root.rotation.z = 0;
}
// sitting (and sleeping, crouching, riding): the legs come forward and the body goes down
// where people sit in each vehicle (story.js draws them, front towards +x): their seats (x along it, z across,
// in its own units, the first one is the driver's) and how high the seats are
const SEATS = {
  car: { y: 0.42, at: [[0.25, -0.22], [-0.55, -0.22], [-0.55, 0.24], [0.25, 0.24]] },
  auto: { y: 0.45, at: [[0.5, 0], [-0.45, -0.22], [-0.45, 0.24]] },
  bus: { y: 0.42, at: [[1.75, 0], [0.9, 0.25], [0.05, 0.25], [-0.8, 0.25], [-1.65, 0.25]] },
  tractor: { y: 0.8, at: [[-0.32, 0], [0.1, 0.42]] },
  cart: { y: 0.77, at: [[0.1, 0], [-0.7, 0], [-0.3, 0.1]] },   // one behind the other (side by side they sat inside each other)
  scooter: { y: 0.66, at: [[-0.2, 0], [-0.55, 0]] },
  bicycle: { y: 0.95, at: [[-0.25, 0]] },
  // things to sit on: facing the camera, side by side along it
  bench: { y: 0.44, at: [[-0.32, 0.02], [0.32, 0.02], [0, 0.02]] },
  sofa: { y: 0.42, at: [[-0.37, 0.04], [0.37, 0.04], [0, 0.04]] },
  charpai: { y: 0.45, at: [[-0.4, 0.05], [0.4, 0.05], [0, 0.05]] },
  log: { y: 0.4, at: [[-0.35, 0], [0.35, 0], [0, 0]] },
  chair: { y: 0.47, at: [[0, 0.02]] },
  stool: { y: 0.5, at: [[0, 0]] },
};
// sitting on the ground: legs stretched out in front, hips resting on the ground (each lowered by their own hip
// height, so nobody sinks in); crouching (hiding): knees bent right back, feet under them
// (the body goes down to the ground in restOnGround, once the whole pose is set: measured, so every shape rests right)
function groundSit(c, k) {
  if (k <= 0) return;
  c.legs.forEach(l => { l.rotation.x = -1.45 * k; bend(l, 0.12 * k); });
  c._ground = Math.max(c._ground || 0, k);
}
function crouchPose(c, k) {
  if (k <= 0) return;
  c.legs.forEach(l => { l.rotation.x = -1.25 * k; bend(l, 2.2 * k); });
  c._ground = Math.max(c._ground || 0, k);
}
// sitting, lying or crouching on the ground: the lowest point of the posed body rests on the ground (not sunk in, not
// hovering), whatever the character's shape
const _lowBox = new THREE.Box3();
// a long skirt (a gown, a saree) hangs to the feet while standing; when the legs come forward (sitting, sitting on
// the ground, crouching) it folds up to the lap and leans over the thighs, so the legs come out at the knees, not
// through the cloth
function drapeSkirts(c) {
  if (!c.drapes) return;
  const lift = Math.max(0, ...c.legs.map(l => -l.rotation.x));
  const k = Math.min(1, lift / 1.2);
  for (const g of c.drapes) {
    const d = g.userData.drape, sy = 1 - 0.68 * k;
    g.scale.set(1 - 0.38 * k, sy, 1 - 0.1 * k);   // (left full width, folded up it lay round her like a red plate)
    g.position.y = d.y + d.h / 2 * (1 - sy);   // the top stays at the waist
    g.position.z = d.z + d.h * 0.12 * k;
  }
}
function restOnGround(c) {
  const k = c._ground || 0;
  c._ground = 0;
  if (k <= 0) return;
  c.root.updateMatrixWorld(true);
  _lowBox.setFromObject(c.root, true);
  if (isFinite(_lowBox.min.y)) c.root.position.y -= _lowBox.min.y * k;
}
// sitting on a seat (a bench, a sofa, in a vehicle): thighs forward, shins hanging down
function sitPose(c, k) {
  if (k <= 0) return;
  c.legs.forEach(l => { l.rotation.x = -1.4 * k; bend(l, 1.25 * k); });
  c.root.position.y -= 0.32 * (c.scale || 1) * k;
}
// squash and stretch (k > 0 stretched tall and thin, k < 0 squashed low and wide; knees bend when squashed)
// every movement eased in and out, never the same twice, in the character's own style (plan 20 part B):
// the movement is worked out at its own (varied) speed, then blended from the pose before it, so nothing snaps
const POSE_KEYS = ["x", "y", "z"];
function snapPose(c) {
  const r = o => o ? [o.rotation.x, o.rotation.y, o.rotation.z] : null;
  return { arms: c.arms.map(r), joints: c.arms.concat(c.legs).map(l => l && l.userData.joint ? l.userData.joint.rotation.x : null),
           legs: c.legs.map(r), head: r(c.head), body: r(c.body), bodyPos: c.body.position.toArray(),
           scale: c.body.scale.toArray(), y: c.root.position.y };
}
function blendPose(c, pre, k) {
  const mix = (o, v) => { if (o && v) POSE_KEYS.forEach((key, i) => { o.rotation[key] = v[i] + (o.rotation[key] - v[i]) * k; }); };
  c.arms.forEach((o, i) => mix(o, pre.arms[i])); c.legs.forEach((o, i) => mix(o, pre.legs[i]));
  mix(c.head, pre.head); mix(c.body, pre.body);
  c.arms.concat(c.legs).forEach((l, i) => { const j = l && l.userData.joint; if (j && pre.joints[i] != null) j.rotation.x = pre.joints[i] + (j.rotation.x - pre.joints[i]) * k; });
  ["x", "y", "z"].forEach((key, i) => { c.body.position[key] = pre.bodyPos[i] + (c.body.position[key] - pre.bodyPos[i]) * k;
    c.body.scale[key] = pre.scale[i] + (c.body.scale[key] - pre.scale[i]) * k; });
  c.root.position.y = pre.y + (c.root.position.y - pre.y) * k;
}
const vary = (a, c, n) => { const x = Math.sin((a.t0 * 12.9898 + (c.seed || 0) * 78.233 + n * 37.719)) * 43758.5453; return x - Math.floor(x); };
// timed: a move with its own timing built in (a jump's crouch, take-off and landing): never sped up or slowed, and
// not eased in (it would land in the air); only its size varies
function eased(c, a, t, fn, timed = false) {
  const st = c.moveStyle || { spd: 1, amp: 1 };
  const spd = timed ? 1 : st.spd * (0.85 + 0.3 * vary(a, c, 1)), amp = st.amp * (0.82 + 0.3 * vary(a, c, 2));   // each use a little different
  const pre = snapPose(c);
  fn(a.t0 + (t - a.t0) * spd);
  const d = Math.max(0.05, a.t1 - a.t0), r = Math.min(0.3, d * 0.3);
  const k = (timed ? 1 : Math.min(ease(clamp01((t - a.t0) / r)), ease(clamp01((a.t1 - t) / r)))) * Math.min(1.15, Math.max(timed ? 0.9 : 0, amp));
  if (Math.abs(k - 1) > 0.002) blendPose(c, pre, k);
}

function squash(c, k) {
  c.body.scale.y *= 1 + k; c.body.scale.x *= 1 - k * 0.5; c.body.scale.z *= 1 - k * 0.5;
  if (k < 0) c.legs.forEach(l => bend(l, -k * 5));
}
function walkPose(c, ph, amt, style) {
  const legK = c.skirt || c.drapes ? 0.45 : 1;   // small steps under a skirt or a long gown
  // a walk from real people when this walk has a style (Step 6 part A5); else the cartoon walk, as before
  const st = style && c.walkStyles && c.walkStyles[style];
  if (st && styledWalk(c, st, ph, amt, legK)) return;
  c.legs[0].rotation.x = Math.sin(ph) * 0.75 * amt * legK; c.legs[1].rotation.x = -Math.sin(ph) * 0.75 * amt * legK;
  bend(c.legs[0], Math.max(0, Math.sin(ph + 1.2)) * 0.75 * amt * legK); bend(c.legs[1], Math.max(0, -Math.sin(ph + 1.2)) * 0.75 * amt * legK);
  if (c.skirt) c.skirt.rotation.z = Math.sin(ph) * 0.04 * amt;
  c.arms[0].rotation.x = -Math.sin(ph) * 0.7 * amt; c.arms[1].rotation.x = Math.sin(ph) * 0.7 * amt;
  bend(c.arms[0], -0.35 * amt); bend(c.arms[1], -0.35 * amt);
  c.body.position.y = Math.abs(Math.sin(ph)) * 0.07 * amt; c.body.rotation.z = Math.sin(ph) * 0.05 * amt;
}
function faceFor(c, t, emo) {
  const open = speaking(t, c.id);
  const sur = emo === "surprised" || emo === "scared", happy = emo === "happy" || emo === "excited", sad = emo === "sad", angry = emo === "angry";
  // the face goes into a feeling and out of it over about half a second, with the body (feelK), never in one frame
  const k = emo ? feelK(t, c.id) : 0;
  const s = 1 + ((sur ? 1.22 : sad ? 0.9 : 1) - 1) * k, b = blinkAmt(t, c.seed);
  const lids = (c.lids || []).length > 0;   // with eyelids, a blink is the lids closing, not the eye squashing
  c.eyes.forEach(e => e.scale.set(s, s * (angry && !lids ? 1 - 0.25 * k : 1) * (lids ? 1 : b), s));
  c._feelK = k;
  if (lids || (c.eyes[0] && c.eyes[0].userData.iris)) eyesLife(c, t, emo, b, !!(active(t, c.id, "sleep") || active(t, c.id, "pray")), gazeOf(c, t));
  c.brows.forEach(br => {
    const side = br.userData.side || 1;
    br.position.y = c.browY + (sur ? 0.07 : happy ? 0.03 : sad ? 0.01 : angry ? -0.03 : 0) * k;
    if (!c.robot) br.rotation.z = Math.PI / 2 + side * lerp(0.08, sur ? 0.2 : sad ? -0.3 : angry ? 0.35 : 0.08, k);
  });
  const o = sur ? Math.max(open, 0.5 * k) : open;
  if (c.robot) c.mouth.scale.set(1 + (happy ? 0.2 : 0) * k, c.mouthBase + o * 1.6, 1);
  else c.mouth.scale.set(lerp(1.5 - o * 0.4, sur ? 0.9 : happy && !open ? 1.8 : 1.5 - o * 0.4, k) * ((mouthAt(t, c.id) || {}).wide ?? 1), c.mouthBase + o * 0.95, 0.6);
  return open;
}
// where a character's eyes look: whoever is talking (when it is not them), else at whoever they talk to
const _gaze = new THREE.Vector3();
function gazeOf(c, t) {
  const spk = speakerAt(t);
  let o = spk && spk !== c.id ? S.cast[spk] : null;
  if (!o) {   // talking, or nobody is: the nearest other character who is on the set
    let best = Infinity;
    for (const id in S.cast) { const x = S.cast[id]; if (x === c || !x.root.visible) continue;
      const d = Math.hypot(x.root.position.x - c.root.position.x, x.root.position.z - c.root.position.z); if (d < best) { best = d; o = x; } }
  }
  if (!o) return null;
  return o.head.getWorldPosition(_gaze);
}
function yawTo(c, x, z) { return Math.atan2(x - c.root.position.x, z - c.root.position.z); }

// ---------------------------------------------------------------- walking: along a path of floor points
// a path's corners rounded (a person curves round a corner, they do not stop and pivot on the spot): each corner
// becomes a short curve that starts and ends at most 0.35 m from it, so a way through a door still goes through it
function roundCorners(pts) {
  if (!pts || pts.length < 3) return pts;
  const out = [pts[0]];
  for (let i = 1; i + 1 < pts.length; i++) {
    const a = pts[i - 1], p = pts[i], b = pts[i + 1];
    const la = Math.hypot(p[0] - a[0], p[1] - a[1]), lb = Math.hypot(b[0] - p[0], b[1] - p[1]);
    const r = Math.min(0.35, la / 2.5, lb / 2.5);
    if (r < 0.05) { out.push(p); continue; }
    const s = [p[0] + (a[0] - p[0]) * r / la, p[1] + (a[1] - p[1]) * r / la], e = [p[0] + (b[0] - p[0]) * r / lb, p[1] + (b[1] - p[1]) * r / lb];
    for (let k = 0; k <= 6; k++) {   // a quadratic curve from s to e, bent towards the corner
      const u = k / 6, m = 1 - u;
      out.push([m * m * s[0] + 2 * m * u * p[0] + u * u * e[0], m * m * s[1] + 2 * m * u * p[1] + u * u * e[1]]);
    }
  }
  out.push(pts[pts.length - 1]);
  return out;
}
function routeOf(w) {
  w = { ...w, pts: roundCorners(w.pts) };
  const pts = w.pts || [], lens = [];
  let L = 0;
  for (let i = 0; i + 1 < pts.length; i++) { const d = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]); lens.push(d); L += d; }
  return { ...w, lens, len: L };
}
// how far along the path at u (0..1): picking up speed over the first step, an even walking pace, slowing into the
// last step; short steps ease in and out. (It started at full speed from standing: a jolt at every walk's start)
function pace(u, len) {
  if (len < 2) return ease(u);
  const a = 0.1, d = 0.15, V = 1 / (1 - (a + d) / 2);
  if (u < a) return V * u * u / (2 * a);
  if (u <= 1 - d) return V * (a / 2 + (u - a));
  const w = u - (1 - d);
  return V * (a / 2 + (1 - d - a) + w - w * w / (2 * d));
}
function pointOn(w, f) {
  let d = f * w.len;
  for (let i = 0; i < w.lens.length; i++) {
    if (d <= w.lens[i] || i === w.lens.length - 1) {
      const a = w.pts[i], b = w.pts[i + 1], k = w.lens[i] ? Math.min(1, d / w.lens[i]) : 1;
      return { x: lerp(a[0], b[0], k), z: lerp(a[1], b[1], k), dir: Math.atan2(b[0] - a[0], b[1] - a[1]) };
    }
    d -= w.lens[i];
  }
  const p = w.pts[w.pts.length - 1]; return { x: p[0], z: p[1], dir: 0 };
}
// where a character is at time t, which way the walk points them, and whether they are walking
function whereAt(c, t) {
  let cur = null;
  for (const w of c.walk) { if (t >= w.t0) cur = w; else break; }
  if (!cur) {
    if (!c.walk.length) return { x: c.x, z: c.z, moving: false };
    const p = c.walk[0].pts[0]; return { x: p[0], z: p[1], moving: false };
  }
  if (t >= cur.t1) { const p = pointOn(cur, 1); return { ...p, moving: false, since: t - cur.t1, last: cur }; }
  const u = clamp01((t - cur.t0) / Math.max(0.05, cur.t1 - cur.t0));
  return { ...pointOn(cur, clamp01(pace(u, cur.len))), moving: true, u, last: cur };
}

function animateCharacter(c, t) {
  resetPose(c);
  const emo = emotionAt(t, c.id), spk = speakerAt(t);
  // where, and which way it faces: walking turns them along the path (a long walk), then back to the others
  let yaw = c.restYaw;
  const P = whereAt(c, t);
  c.root.position.x = P.x; c.root.position.z = P.z;
  c.root.visible = (c.show == null || t >= c.show) && (c.hide == null || t < c.hide);
  c.leaving = !!(P.last && P.last.kind === "out" && t >= P.last.t0);
  c.frameX = P.moving && P.last.kind === "in" ? P.last.pts[P.last.pts.length - 1][0] : P.x;   // the camera frames where they are going
  const ride = (S.spec.rides || []).find(r => r.who === c.id && t >= r.t0 && (r.t1 == null || t < r.t1 + 0.6));
  const boat = ride && S.story && S.story.props.find(p => p.id === ride.prop);
  if (boat) {   // into the boat: walk from where they stood to the bank beside it, hop in, sit, and go where it goes
    const bp = boat.g.position, P0 = whereAt(c, ride.t0);
    let sx = bp.x + (ride.seat - 0.5) * 1.2, sy = bp.y + 0.12, sz = bp.z, face = 0.5;
    const seat = SEATS[boat.name];
    if (seat) {   // a vehicle: its seats (front first), turned the way it faces and as big as it is drawn
      const k = seat.at[Math.min(ride.seat, seat.at.length - 1)], sc = boat.scale || 1, yw = rideYaw(boat);
      const cs = Math.cos(yw), sn = Math.sin(yw);   // its seats turned the way it faces
      sx = bp.x + (k[0] * cs + k[1] * sn) * sc; sz = bp.z + (-k[0] * sn + k[1] * cs) * sc; sy = bp.y + seat.y * sc;
      face = Math.atan2(cs, -sn);   // facing the way it goes
      if (!boat.away) face *= 0.75;   // driving across: turned a little to the camera
      if (boat.seat_thing) face = 0;   // a bench, chair or sofa: sitting facing us
    }
    // how long the walk to it takes: measured to where it stood (once it drives or sails off, the riders go with it)
    const ex = sx, ez = sz + 1.4, dist = Math.hypot(ex - (bp.x - (boat.x ?? bp.x)) - P0.x, ez - (bp.z - (boat.z ?? bp.z)) - P0.z), dw = dist / 1.7;
    const tw = t - ride.t0;
    if (tw < dw) {   // walking to the water's edge
      const u = tw / dw;
      c.root.position.x = lerp(P0.x, ex, u); c.root.position.z = lerp(P0.z, ez, u);
      c.riding = { y: 0, seated: false, walk: tw, yaw: Math.atan2(ex - P0.x, ez - P0.z) };
    } else if (ride.t1 != null && t >= ride.t1) {   // getting up from the seat, back to where they go next
      const u = ease(clamp01((t - ride.t1) / 0.6)), Pn = whereAt(c, t);
      c.root.position.x = lerp(sx, Pn.x, u); c.root.position.z = lerp(sz, Pn.z, u);
      c.riding = { y: sy * (1 - u), seated: false, sitK: 1 - u, yaw: face };
    } else {   // the hop in (onto a seat: just sitting down), then sitting in it
      const u = clamp01((tw - dw) / 0.8);
      c.root.position.x = lerp(ex, sx, ease(u)); c.root.position.z = lerp(ez, sz, ease(u));
      const hop = boat.seat_thing ? 0.12 : 0.6;
      c.riding = { y: sy * ease(u) + Math.sin(Math.PI * u) * hop, seated: u >= 1, sitK: boat.seat_thing ? ease(u) : null,
                   yaw: u < 1 && !boat.seat_thing ? Math.PI : face };
    }
    c.frameX = c.root.position.x;
  } else c.riding = null;
  const turns = w => w && w.len >= 1.2;
  let walkK = 0;   // how much they are walking (0..1): the tail, ears and hair swing with it, never switching in one frame
  if (c.riding) {   // in (or getting into) a boat: their walks on land do not count now
    yaw = c.riding.yaw;
    if (c.riding.walk != null) walkPose(c, c.riding.walk * 10, 1);
  } else if (P.moving) {
    const amt = Math.min(1, P.last.len / 1.4) * (P.u < 0.88 ? 1 : (1 - P.u) / 0.12) * ease(clamp01((t - P.last.t0) / 0.3));   // (strides grow from standing)
    walkK = clamp01(amt);
    // a run the narrator tells of (director.py _narrated_walk): quicker, bigger strides, leaning into it
    // the legs step as far as the body moves: the step's phase comes from the distance walked so far (at one fixed
    // pace whatever the speed, the feet slid on slow road walks; 4 December). Bigger bodies take longer steps.
    const walked = P.last.len * clamp01(pace(P.u, P.last.len));
    const stride = (P.last.run ? 0.31 : 0.24) * (c.scale || 1) * (c.skirt || c.drapes ? 0.75 : 1);
    walkPose(c, walked / Math.max(0.08, stride), P.last.run ? Math.min(1.35, amt * 1.35) : amt,
      P.last.run || P.last.len < 1.5 ? null : P.last.style);   // (a narrated run keeps its run; a step or two is a plain step)
    if (P.last.run) c.body.rotation.x += 0.16 * amt;
    if (turns(P.last)) {   // turning into the walk over a third of a second (it spun round in one frame)
      let d = P.dir - c.restYaw; d = Math.atan2(Math.sin(d), Math.cos(d));
      yaw = c.restYaw + d * ease(clamp01((t - P.last.t0) / 0.35));
    }
  } else if (P.last && turns(P.last) && P.since < 0.5) {
    let d = c.restYaw - P.dir; d = Math.atan2(Math.sin(d), Math.cos(d));   // the short way round
    yaw = P.dir + d * ease(P.since / 0.5);
  }
  if (!P.moving && !c.riding) {   // listening: turn the whole body a little towards whoever talks (the head does the rest)
    // people in a talk face each other (plan 20 part O): a listener turns to whoever speaks and stays turned until
    // someone else speaks (no swinging back after every line); the speaker turns a little to the one they talk to.
    // The narrator does not count: they keep facing the last one who spoke.
    const said = (S.spec.lines || []).filter(l => l.who && S.cast[l.who] && l.s - 0.05 <= t);
    const turnTo = (l) => {
      if (!l) return 0;
      let to = S.cast[l.who], most = 0.45, part = 0.35;
      if (to === c) {   // speaking: towards the nearest one listening
        to = Object.values(S.cast).filter(o => o !== c && o.root.visible)
          .sort((a, b) => Math.abs(a.root.position.x - P.x) - Math.abs(b.root.position.x - P.x))[0];
        most = 0.3; part = 0.25;
      }
      if (!to || !to.root.visible) return 0;
      let d = Math.atan2(to.root.position.x - P.x, to.root.position.z - P.z) - yaw; d = Math.atan2(Math.sin(d), Math.cos(d));
      return Math.max(-most, Math.min(most, d * part));
    };
    const cur = said[said.length - 1], before = said[said.length - 2];
    if (cur) yaw += lerp(turnTo(before), turnTo(cur), ease(clamp01((t - cur.s) / 0.5)));
    c.body.rotation.z += Math.sin(t * 0.8 + c.seed * 3) * 0.022;   // standing: a slow shift of weight
  }
  c.root.rotation.y = yaw;
  c.body.scale.y = 1 + Math.sin(t * 2.2 + c.seed) * 0.012;   // breathing
  if (c.riding) { c.root.position.y = c.riding.y; if (c.riding.seated) sitPose(c, 1); else if (c.riding.sitK) sitPose(c, c.riding.sitK); }
  swayLife(c, t, c.riding && c.riding.walk != null ? 1 : P.moving ? walkK : 0);
  const open = faceFor(c, t, emo);
  // listening: turn head smoothly toward whoever is speaking (never snap between speakers)
  const saidLines = (S.spec.lines || []).filter(l => l.who && S.cast[l.who] && l.s - 0.05 <= t);
  const headTarget = (l) => {
    if (!l || l.who === c.id || !S.cast[l.who]) return 0;
    const o = S.cast[l.who];
    const want = yawTo(c, o.root.position.x, o.root.position.z) - c.root.rotation.y;
    return Math.max(-0.55, Math.min(0.55, want));
  };
  const hCur = saidLines[saidLines.length - 1], hPrev = saidLines[saidLines.length - 2];
  if (hCur) c.head.rotation.y = lerp(headTarget(hPrev), headTarget(hCur), ease(clamp01((t - hCur.s) / 0.45)));
  // talking: smooth left/right hand gestures and gentle head motion (eased at line start/end, no word-flipping snaps)
  const talkLine = (S.spec.lines || []).find(l => l.who === c.id && t >= l.s - 0.15 && t <= l.e + 0.25);
  if (talkLine) {
    // talking (plan 20 part B): the hands and head move on the stressed words — a gesture that rises and settles —
    const st = c.moveStyle || { spd: 1, amp: 1 };
    const lineEnv = clamp01((t - (talkLine.s - 0.15)) / 0.25) * clamp01(((talkLine.e + 0.25) - t) / 0.25);
    let gL = 0, gR = 0, bias = 0;
    for (const w of S.spec.words || []) {
      if (w.who !== c.id || w.s > t || t - w.s > 1.0) continue;
      const h = Math.sin(w.s * 91.7 + (c.seed || 0) * 13.1);
      if (w.e - w.s < 0.26 && h < 0.4) continue;
      const env = Math.sin(Math.PI * clamp01((t - w.s) / (0.95 / st.spd)));
      if (h > 0) { if (env > gL) gL = env; } else { if (env > gR) gR = env; }
      bias += h * env * 0.2;
    }
    // the hand holding something (a pot, a bat) gestures only a little: a full gesture lifted the pot up in front of
    // the face (2 December); the free hand does the talking
    const kL = gL * st.amp * lineEnv, kR = gR * st.amp * lineEnv * (c.holding ? 0.3 : 1), g = Math.max(kL, kR);
    c.arms[0].rotation.x = -0.14 * lineEnv - kL * 0.58; bend(c.arms[0], -0.28 * lineEnv - kL * 0.55);
    c.arms[1].rotation.x = -0.14 * lineEnv - kR * 0.58; bend(c.arms[1], -0.28 * lineEnv - kR * 0.55);
    c.head.rotation.x = -g * 0.06 + Math.sin(t * 1.3 + (c.seed || 0)) * 0.015 * lineEnv * (open > 0 ? 1 : 0.5);
    c.head.rotation.z = Math.max(-0.07, Math.min(0.07, bias * st.amp * 0.15)) * lineEnv;
    c.body.rotation.x = (0.03 + g * 0.02) * lineEnv;
  }
  let a;
  if ((a = active(t, c.id, "wave"))) eased(c, a, t, (t) => { const u = t - a.t0; c.arms[1].rotation.z = 2.5 + Math.sin(u * 11) * 0.35; c.arms[1].rotation.x = 0; });
  if ((a = active(t, c.id, "jump"))) eased(c, a, t, (t) => {
    const jt = (t - a.t0) % 0.62, up = Math.max(0, Math.sin(Math.PI * jt / 0.5));
    c.root.position.y = up * 0.45; c.arms[0].rotation.z = -2.4; c.arms[1].rotation.z = 2.4;
    squash(c, jt < 0.5 ? 0.13 * Math.sin(Math.PI * jt / 0.5) : -0.16 * Math.sin(Math.PI * (jt - 0.5) / 0.12));
  }, true);
  if ((a = active(t, c.id, "bounce"))) eased(c, a, t, (t) => {
    const ph = (t - a.t0) * 7, h = Math.abs(Math.sin(ph));
    c.root.position.y = h * 0.12; squash(c, h > 0.25 ? 0.06 * h : -0.08 * (1 - h / 0.25));
  }, true);
  if ((a = active(t, c.id, "nod"))) eased(c, a, t, (t) => { c.head.rotation.x = Math.sin((t - a.t0) * 9) * 0.16; });
  if ((a = active(t, c.id, "point"))) eased(c, a, t, (t) => { c.arms[1].rotation.x = -1.45; c.arms[1].rotation.z = 0.15; });
  if ((a = active(t, c.id, "look_around"))) eased(c, a, t, (t) => { c.head.rotation.y = Math.sin((t - a.t0) * 1.8) * 0.6; });
  if ((a = active(t, c.id, "dance"))) eased(c, a, t, (t) => { const u = t - a.t0; c.body.rotation.z = Math.sin(u * 6) * 0.15; c.arms[0].rotation.z = -1.6 + Math.sin(u * 6) * 0.6; c.arms[1].rotation.z = 1.6 + Math.sin(u * 6) * 0.6; c.root.position.y = Math.abs(Math.sin(u * 6)) * 0.1; });
  // what a stage direction asks of the body (studio/anim3d/director.py DIR_GESTURES, plan 20 parts F and G)
  if ((a = active(t, c.id, "wag"))) eased(c, a, t, (t) => {   // a happy tail: fast and wide, the body wiggling with it
    const u = t - a.t0;
    for (const o of c.swayers || []) if (o.userData.sway === "tail") { o.rotation.y = o.userData.r0.y + Math.sin(u * 15) * 0.7; o.position.x = o.userData.p0.x + Math.sin(u * 15) * 0.09; }
    c.body.rotation.y = Math.sin(u * 15) * 0.08; c.body.position.y += Math.abs(Math.sin(u * 7.5)) * 0.03;
  });
  if ((a = active(t, c.id, "sniff"))) eased(c, a, t, (t) => {   // nose down, small quick dips
    const u = t - a.t0; c.head.rotation.x = 0.38 + Math.abs(Math.sin(u * 11)) * 0.08; c.body.rotation.x = 0.14;
    c.head.rotation.y = Math.sin(u * 1.6) * 0.3;
  });
  if ((a = active(t, c.id, "laugh"))) eased(c, a, t, (t) => {   // shoulders shaking, head back, a hand to the belly
    const u = t - a.t0; c.body.position.y = Math.abs(Math.sin(u * 16)) * 0.025; c.head.rotation.x = -0.22 + Math.sin(u * 16) * 0.04;
    c.arms[0].rotation.x = -0.6; bend(c.arms[0], -1.4); c.body.rotation.x = -0.05;
  });
  if ((a = active(t, c.id, "scratch"))) eased(c, a, t, (t) => {   // a hand up to the head, scratching
    const u = t - a.t0; c.arms[1].rotation.x = -2.5; c.arms[1].rotation.z = 0.5 + Math.sin(u * 14) * 0.12; bend(c.arms[1], -1.6);
    c.head.rotation.z = 0.12;
  });
  if ((a = active(t, c.id, "tremble"))) eased(c, a, t, (t) => {   // shaking with fear, hunched
    const u = t - a.t0; c.body.rotation.z = Math.sin(u * 25) * 0.035; c.body.rotation.x = 0.12;   // (4 a second: faster shows as jerks at 24 frames a second) c.head.rotation.x = 0.15;
    c.arms.forEach((ar, i) => { ar.rotation.x = -0.5; bend(ar, -1.2); ar.rotation.z = (i ? -1 : 1) * 0.3; });
  });
  if ((a = active(t, c.id, "bow"))) eased(c, a, t, (t) => {   // a polite bow, and up again
    const u = clamp01((t - a.t0) / Math.max(0.4, a.t1 - a.t0)); c.body.rotation.x = Math.sin(Math.PI * u) * 0.5; c.head.rotation.x = Math.sin(Math.PI * u) * 0.2;
  });
  if ((a = active(t, c.id, "think"))) eased(c, a, t, (t) => { c.arms[1].rotation.x = -0.9; c.arms[1].rotation.z = 0.35; bend(c.arms[1], -2.1); c.head.rotation.z = 0.12; });
  // holding something (story.js "hand"): the arm comes forward, so the thing is shown in front of them
  // (3 December) it is shown for a moment, then carried lower, as people do (held out all scene it looked stiff); in
  // the left hand when the right already holds the character's own thing (story.js freeHand)
  const shown = (S.story?.props || []).find(p => p.how === "hand" && p.who === c.id && t >= p.t0 && t <= p.t1);
  if (shown) {
    const own = c.holding && c.holdName && c.holdName !== shown.name && !String(shown.name || "").split(/[\s_]+/).includes(c.holdName);
    const ar = (own ? c.arms[0] : c.arms[1]) || c.arms[1], dt = t - shown.t0;
    const up = dt < 2.6 ? ease(clamp01(dt / 0.35)) : 1 - 0.65 * ease(clamp01((dt - 2.6) / 0.6));
    // shown out in front, then carried at the side, clear of the body (4 December: it went through the chest)
    const rest = ar.userData.rest || 0.18;
    ar.rotation.x = -1.15 * up - 0.2 * (1 - up); ar.rotation.z = rest * 0.4 * up + (rest + Math.sign(rest) * 0.3) * (1 - up);
    if (up < 1) bend(ar, -0.9 * (1 - up));
  }
  // with things and the body (plan 14, Stage 5; director._with_things_after decides when)
  const kin = a2 => ease(clamp01((t - a2.t0) / 0.35)) * ease(clamp01((a2.t1 - t) / 0.35));
  if ((a = active(t, c.id, "reach_up"))) eased(c, a, t, (t) => { const k = kin(a); c.arms[1].rotation.x = -2.9 * k; c.arms[1].rotation.z = 0.1; c.root.position.y += 0.14 * k; c.head.rotation.x = -0.3 * k; });
  if ((a = active(t, c.id, "reach_down"))) eased(c, a, t, (t) => { const k = kin(a); c.body.rotation.x = 0.55 * k; c.arms[1].rotation.x = -0.9 * k; c.head.rotation.x = 0.3 * k; });
  if ((a = active(t, c.id, "give"))) eased(c, a, t, (t) => { const k = kin(a); c.arms[1].rotation.x = -1.45 * k; });
  if ((a = active(t, c.id, "throw"))) eased(c, a, t, (t) => { const u = clamp01((t - a.t0) / Math.max(0.2, a.t1 - a.t0)); c.arms[1].rotation.x = u < 0.45 ? -3.0 * (u / 0.45) : -3.0 + (u - 0.45) / 0.55 * 2.6; c.body.rotation.x = u > 0.45 ? 0.15 : -0.1; });
  if ((a = active(t, c.id, "eat"))) eased(c, a, t, (t) => { const u = t - a.t0, k = kin(a); c.arms[1].rotation.x = (-0.9 + Math.sin(u * 5) * 0.15) * k; c.arms[1].rotation.z = 0.35 * k; bend(c.arms[1], (-1.9 + Math.sin(u * 5) * 0.3) * k); c.head.rotation.x = Math.sin(u * 9) * 0.05; });
  if ((a = active(t, c.id, "peel"))) eased(c, a, t, (t) => { const u = t - a.t0, k = kin(a); c.arms[0].rotation.x = -1.25 * k; c.arms[1].rotation.x = (-1.3 + Math.sin(u * 7) * 0.2) * k; c.arms[0].rotation.z = -0.35 * k; c.arms[1].rotation.z = 0.35 * k; c.head.rotation.x = 0.25 * k; });
  if ((a = active(t, c.id, "push"))) eased(c, a, t, (t) => { const k = kin(a); c.arms[0].rotation.x = -1.5 * k; c.arms[1].rotation.x = -1.5 * k; c.body.rotation.x = 0.22 * k; });
  if ((a = active(t, c.id, "clap"))) eased(c, a, t, (t) => { const u = t - a.t0, g = 0.3 + 0.3 * Math.abs(Math.sin(u * 11)); c.arms[0].rotation.x = -1.0; c.arms[1].rotation.x = -1.0; bend(c.arms[0], -0.7); bend(c.arms[1], -0.7); c.arms[0].rotation.z = -g; c.arms[1].rotation.z = g; });
  // everyday actions (added 30 November)
  if ((a = active(t, c.id, "kick"))) eased(c, a, t, (t) => {   // back-swing, then the foot swings through (the thing flies: story.js)
    const u = clamp01((t - a.t0) / Math.max(0.3, a.t1 - a.t0));
    c.legs[0].rotation.x = u < 0.35 ? 0.55 * ease(u / 0.35) : 0.55 - 1.9 * ease((u - 0.35) / 0.3) * (u < 0.8 ? 1 : 1 - (u - 0.8) / 0.2);
    c.body.rotation.x = -0.12 * kin(a); c.arms[0].rotation.z = -0.5 * kin(a); c.arms[1].rotation.z = 0.5 * kin(a);
  });
  if ((a = active(t, c.id, "read"))) eased(c, a, t, (t) => {   // both hands holding it in front, looking down at it
    const k = kin(a); c.arms[0].rotation.x = -1.05 * k; c.arms[1].rotation.x = -1.05 * k;
    c.arms[0].rotation.z = 0.3 * k; c.arms[1].rotation.z = -0.3 * k; bend(c.arms[0], -0.9 * k); bend(c.arms[1], -0.9 * k);
    c.head.rotation.x = 0.3 * k + Math.sin(t * 0.9) * 0.03;
  });
  if ((a = active(t, c.id, "stir"))) eased(c, a, t, (t) => {   // stirring the pot round and round
    const k = kin(a), u = t - a.t0;
    c.arms[0].rotation.x = (-0.85 + Math.sin(u * 6) * 0.15) * k; c.arms[0].rotation.z = (0.2 + Math.cos(u * 6) * 0.2) * k;
    bend(c.arms[0], -0.6 * k); c.body.rotation.x = 0.12 * k; c.head.rotation.x = 0.28 * k;
  });
  if ((a = active(t, c.id, "bat"))) eased(c, a, t, (t) => {   // the bat up behind, then the swing through
    const u = clamp01((t - a.t0) / Math.max(0.4, a.t1 - a.t0)), k = kin(a);
    const sw = u < 0.45 ? 0 : ease((u - 0.45) / 0.25);
    c.arms[0].rotation.x = (-1.6 + sw * 0.9) * k; c.arms[1].rotation.x = (-1.6 + sw * 0.9) * k;
    c.arms[0].rotation.z = 0.5 * k; c.arms[1].rotation.z = -0.5 * k;
    c.body.rotation.y = (0.7 - sw * 1.5) * k;
  });
  for (const kind of ["high_five", "shake_hands", "hug"]) {   // two characters meet: each steps half the gap, they face, hands meet
    if (!(a = active(t, c.id, kind))) continue;
    const o = S.cast[a.at_who];
    if (!o) continue;
    const k = ease(clamp01((t - a.t0) / 0.8)) * ease(clamp01((a.t1 - t) / 0.6));
    if (k <= 0) continue;
    const Pc = whereAt(c, t), Po = whereAt(o, t);   // where both stand without this step (the same for both of them)
    const dx = Po.x - Pc.x, dz = Po.z - Pc.z, d = Math.max(0.01, Math.hypot(dx, dz));
    const want = (kind === "hug" ? 0.72 : 1.05) * Math.max(c.scale || 1, o.scale || 1), step = Math.max(0, (d - want) / 2) * k;
    c.root.position.x += dx / d * step; c.root.position.z += dz / d * step;
    let dy = Math.atan2(dx, dz) - c.root.rotation.y; dy = Math.atan2(Math.sin(dy), Math.cos(dy));
    c.root.rotation.y += dy * k;   // turned to face each other
    if (step > 0.02 && k < 1) walkPose(c, (t - a.t0) * 9, 0.6);
    // the hand on the side of the other one: facing them, that is the right hand (arms[0]) for both
    const arm = c.arms[0];
    if (kind === "hug") {   // both arms round each other
      for (const [ar, sd] of [[c.arms[0], 1], [c.arms[1], -1]]) { ar.rotation.x = -1.35 * k; ar.rotation.z = sd * 0.55 * k; bend(ar, -0.9 * k); }
      c.body.rotation.x = 0.08 * k; c.head.rotation.z = 0.15 * k;
      continue;
    }
    if (kind === "high_five") { const u = t - a.t0; arm.rotation.x = -2.6 * k; arm.rotation.z = 0.15 * k; bend(arm, -0.2 * k); c.root.position.y += Math.max(0, Math.sin(u * 9)) * 0.03 * k; }
    else { arm.rotation.x = (-1.3 + Math.sin(t * 14) * 0.14) * k; arm.rotation.z = 0.25 * k; bend(arm, -0.35 * k); }
  }
  if ((a = active(t, c.id, "fly"))) eased(c, a, t, (t) => {   // up, arms out like wings, a slow glide, and down again
    const u = clamp01((t - a.t0) / Math.max(0.5, a.t1 - a.t0));
    const h = ease(clamp01(u / 0.25)) * ease(clamp01((1 - u) / 0.22));
    c.root.position.y += 2.1 * h * (c.scale || 1) + Math.sin(t * 2.2) * 0.12 * h;
    c.root.position.x += Math.sin((t - a.t0) * 0.9) * 0.5 * h;
    c.arms[0].rotation.z = (-1.35 + Math.sin(t * 6) * 0.18) * h; c.arms[1].rotation.z = (1.35 - Math.sin(t * 6) * 0.18) * h;
    c.legs[0].rotation.x = 0.35 * h; c.legs[1].rotation.x = 0.25 * h; c.body.rotation.x = 0.15 * h;
  });
  for (const kind of ["namaste", "pray"]) {   // folded hands at the chest (a small bow; praying: head bowed, eyes shut)
    if (!(a = active(t, c.id, kind))) continue;
    const k = kin(a);
    c.arms[0].rotation.x = -0.75 * k; c.arms[1].rotation.x = -0.75 * k;
    c.arms[0].rotation.z = 0.55 * k; c.arms[1].rotation.z = -0.55 * k; bend(c.arms[0], -1.7 * k); bend(c.arms[1], -1.7 * k);
    c.body.rotation.x = (kind === "pray" ? 0.08 : 0.16 * Math.sin(Math.PI * clamp01((t - a.t0) / 1.2))) * k;
    c.head.rotation.x = (kind === "pray" ? 0.32 : 0.12) * k;
  }
  if ((a = active(t, c.id, "salute"))) eased(c, a, t, (t) => {   // right hand up to the forehead
    const k = kin(a); c.arms[0].rotation.x = -2.25 * k; c.arms[0].rotation.z = 0.75 * k; bend(c.arms[0], -1.9 * k);
  });
  if ((a = active(t, c.id, "sing"))) eased(c, a, t, (t) => {   // arms open, swaying to the tune
    const k = kin(a), u = t - a.t0;
    c.arms[0].rotation.x = -0.7 * k; c.arms[1].rotation.x = -0.7 * k;
    c.arms[0].rotation.z = (-0.75 + Math.sin(u * 2.4) * 0.12) * k; c.arms[1].rotation.z = (0.75 + Math.sin(u * 2.4) * 0.12) * k;
    c.body.rotation.z = Math.sin(u * 2.4) * 0.07 * k; c.head.rotation.z = Math.sin(u * 2.4 + 0.4) * 0.08 * k; c.head.rotation.x = -0.1 * k;
  });
  if ((a = active(t, c.id, "sit")) && !c.riding) groundSit(c, kin(a));   // (on a seat: the ride above sits them)
  if ((a = active(t, c.id, "sleep"))) eased(c, a, t, (t) => { const k = kin(a); groundSit(c, k); c.head.rotation.x = 0.5 * k; c.head.rotation.z = 0.25 * k; c.body.rotation.x = 0.2 * k; });
  if ((a = active(t, c.id, "hide"))) eased(c, a, t, (t) => { const k = kin(a); crouchPose(c, k); c.head.rotation.x = 0.35 * k; c.arms[0].rotation.x = -1.6 * k; c.arms[1].rotation.x = -1.6 * k; });
  if ((a = active(t, c.id, "fall"))) eased(c, a, t, (t) => { const u = clamp01((t - a.t0) / Math.max(0.3, a.t1 - a.t0)), f = u < 0.3 ? ease(u / 0.3) : u < 0.7 ? 1 : 1 - ease((u - 0.7) / 0.3); c.root.rotation.x = 1.3 * f; c.root.position.y += 0.18 * f; c.arms[0].rotation.x = -2.2 * f; c.arms[1].rotation.x = -2.2 * f; });
  if ((a = active(t, c.id, "climb"))) eased(c, a, t, (t) => { const u = t - a.t0, k = kin(a); c.root.position.y += Math.min(1.6, u * 0.8) * k; c.arms[0].rotation.x = (-2.6 + Math.sin(u * 6) * 0.4) * k; c.arms[1].rotation.x = (-2.6 - Math.sin(u * 6) * 0.4) * k; c.legs[0].rotation.x = Math.sin(u * 6) * 0.5 * k; c.legs[1].rotation.x = -Math.sin(u * 6) * 0.5 * k; });
  if ((a = active(t, c.id, "row"))) eased(c, a, t, (t) => { const u = t - a.t0; c.arms[0].rotation.x = -1.0 + Math.sin(u * 3) * 0.6; c.arms[1].rotation.x = -1.0 + Math.sin(u * 3) * 0.6; c.body.rotation.x = Math.sin(u * 3) * 0.12; });
  // learned movements (the Motion Vault): any action the script named that is not hand-made
  for (const m of S.spec.actions || []) {
    if (m.type === "motion" && m.who === c.id && t >= m.t0 && t <= m.t1 && S.spec.motions && S.spec.motions[m.name])
      playMotion(c, S.spec.motions[m.name], m.t0, m.t1, t, m.only);
  }
  if ((a = active(t, c.id, "shrug"))) eased(c, a, t, (t) => { c.arms[0].rotation.z = -0.9; c.arms[1].rotation.z = 0.9; c.body.position.y += 0.03; });
  const fk = emo ? feelK(t, c.id) : 0;   // (each feeling's pose comes on and goes off smoothly)
  if (emo === "sad") { c.head.rotation.x += 0.28 * fk; c.body.rotation.x += 0.08 * fk; }
  // feelings move the body, never where the character stands: the camera aims at where they stand, and a shake there
  // shook the whole picture (2 December: "scared" shook everyone 6 times a second for as long as it lasted, which at
  // 24 frames a second came out as jerky jumps of the whole frame, for most of a spooky scene)
  if (emo === "angry") { c.arms[0].rotation.z = lerp(c.arms[0].rotation.z, -0.55, fk); c.arms[1].rotation.z = lerp(c.arms[1].rotation.z, 0.55, fk);
    c.body.rotation.x += 0.1 * fk; c.body.position.y += Math.abs(Math.sin(t * 9)) * 0.02 * fk; }
  if (emo === "scared") {   // a shiver as the fright comes (about a second, fading), then a tense, held pose
    const e = emotionSpan(t, c.id), since = e ? t - e.t0 : 9, left = e ? e.t1 - t : 9;
    const k = fk;   // the arms come up and go down, never snap
    const shiver = Math.max(0, 1 - since / 1.3) * clamp01(since / 0.15);
    c.body.position.x += Math.sin(since * Math.PI * 2 * 4) * 0.012 * shiver;
    c.body.rotation.x += -0.08 * k;
    c.arms[0].rotation.x = lerp(c.arms[0].rotation.x, -1.2, k); c.arms[1].rotation.x = lerp(c.arms[1].rotation.x, -1.2, k);
  }
  if (emo === "surprised" && spk !== c.id) c.body.rotation.x += -0.08 * fk;
  animateParts(c, t, (S.spec.actions || []).some(x => x.who === c.id && t >= x.t0 && t <= x.t1));
  const L = storyLook(S.story, t, c);   // looking at what the story shows: a thing, or up at the sky
  if (L) {
    const want = Math.max(-0.9, Math.min(0.9, L.yaw - c.root.rotation.y));
    c.head.rotation.y = lerp(c.head.rotation.y, want, L.u);
    c.head.rotation.x = lerp(c.head.rotation.x, L.pitch, L.u);
    if (L.pitch < -0.3) c.body.rotation.x = lerp(c.body.rotation.x, -0.12, L.u);
  }
}

function headPos(c) { return new THREE.Vector3(c.camX ?? c.root.position.x, (c.headY * c.scale) + c.root.position.y, c.camZ ?? c.root.position.z); }
// where the camera thinks each character is: their walk averaged over a moment either side (a camera operator eases
// after someone, never jerks with every step or turn); anything else that moves them (a jump, a ride) is kept as it is.
// Every frame is still worked out from its own time alone (the frames are drawn in pieces by several browsers)
const STEADY = [-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3], STEADY_W = STEADY.map(d => Math.cos(d / 0.3 * Math.PI / 2) + 0.05);
function frameAtPath(c, P) { return P.moving && P.last.kind === "in" ? P.last.pts[P.last.pts.length - 1][0] : P.x; }
function steadyCamera(c, t) {
  if (c.riding) { c.camX = c.root.position.x; c.camZ = c.root.position.z; c.camFrameX = c.frameX; return; }
  let x = 0, z = 0, f = 0, w = 0;
  STEADY.forEach((d, i) => { const P = whereAt(c, t + d), k = STEADY_W[i]; x += P.x * k; z += P.z * k; f += frameAtPath(c, P) * k; w += k; });
  const P0 = whereAt(c, t);
  c.camX = c.root.position.x + (x / w - P0.x); c.camZ = c.root.position.z + (z / w - P0.z);
  c.camFrameX = (c.frameX ?? c.root.position.x) + (f / w - frameAtPath(c, P0));
}

// a smooth, never-repeating wobble from a few slow waves: the hand of a camera operator
function wobble(t, k) { return Math.sin(t * 0.71 + k * 1.3) * 0.5 + Math.sin(t * 1.37 + k * 2.1) * 0.3 + Math.sin(t * 2.63 + k * 0.7) * 0.2; }
const APERTURE = { close: 0.95, medium: 0.8, ots: 0.85, two: 0.55, wide: 0.28, establish: 0.2, pull: 0.22 };

// the light changing as the narration says (director._time_events): night falls, evening, morning; "a few days later"
// goes up into the sky and back (director.py), never a fade
function timeLight(t) {
  const evs = (S.spec.time_events || []).slice().sort((a, b) => a.t - b.t);
  if (!evs.length) return;
  if (!S.light0) {   // how the place looked at the start: the sky, fog, sun and sky light
    const hemi = S.scene.children.find(o => o.isHemisphereLight), sun = S.world && S.world.sun;
    S.light0 = { exp: S.renderer.toneMappingExposure, sky: (S.world.sky || MOODS.day.sky).map(c => new THREE.Color(c)),
      fog: S.scene.fog ? S.scene.fog.color.clone() : null, hemi, hemiI: hemi ? hemi.intensity : 1,
      sun, sunI: sun ? sun.intensity : 1, sunC: sun ? sun.color.clone() : null, key: "" };
  }
  const L = S.light0;
  // each change blends from how it looked to the new look: night, evening (sunset), morning (day)
  const DAWN = { sky: ["#5d6fb8", "#f4a08a", "#ffd9a6"], fog: 0xf2c4a8, sun: [0xffb27a] };   // first light: pink and gold
  const LOOKS = { night: [MOODS.night, 0.62, 0.35], evening: [MOODS.sunset, 0.9, 0.75], dawn: [DAWN, 0.85, 0.7], day: [MOODS.day, 1, 1] };
  let sky = L.sky.map(c => c.clone()), fog = L.fog && L.fog.clone(), sunC = L.sunC && L.sunC.clone(), expK = 1, lightK = 1, fade = 1, photo = 1;
  for (const e of evs) {
    const d = t - e.t; if (d < 0) continue;
    // (a few days later: the camera goes up into the sky and back, director.py; never a fade to black)
    const look = LOOKS[e.to]; if (!look) continue;
    const u = ease(clamp01(d / 2.5)), [m, ek, lk] = look;
    sky = sky.map((c, i) => c.lerp(new THREE.Color(m.sky[i]), u));
    if (fog) fog.lerp(new THREE.Color(m.fog), u);
    if (sunC) sunC.lerp(new THREE.Color(m.sun[0]), u);
    expK = lerp(expK, ek, u); lightK = lerp(lightK, lk, u);
    photo *= 1 - u;   // a photo sky (photo.js) fades out to the changing sky
  }
  S.photoFade = photo;
  const key = sky.map(c => c.getHexString()).join("");
  if (key !== L.key) {   // a new sky only when its colours changed
    L.key = key;
    if (S.scene.background && S.scene.background.dispose) S.scene.background.dispose();
    S.scene.background = skyTexture(...sky.map(c => "#" + c.getHexString()));
  }
  if (fog) S.scene.fog.color.copy(fog);
  if (L.sun) { L.sun.intensity = L.sunI * lightK; if (sunC) L.sun.color.copy(sunC); }
  if (L.hemi) L.hemi.intensity = L.hemiI * (0.5 + 0.5 * lightK);
  S.nightK = Math.max(0, Math.min(1, (1 - lightK) / 0.65));   // 0 day .. 1 night (life.js lanterns)
  S.renderer.toneMappingExposure = L.exp * expK * fade;
}

function placeCamera(t) {
  const sh = placeShot(t);
  const cam = S.camera;
  const jolt = (S.spec.time_events || []).find(e => e.to === "sudden" && t >= e.t && t < e.t + 0.5);
  if (jolt) { const u = (t - jolt.t) / 0.5; cam.position.x += Math.sin(t * 60) * 0.09 * (1 - u); cam.position.y += Math.cos(t * 55) * 0.06 * (1 - u); }
  // focus: on whoever the shot is about (their face), else the middle of the group
  const tgt = sh && S.cast[sh.target], oth = sh && S.cast[sh.other];
  let fp = null;
  // (a medium shot of one character went to the middle of everyone on the set: on a busy street that is far behind
  // them, and the one the shot is about was blurred while the background was sharp)
  if (tgt && oth && sh.kind === "two") fp = headPos(tgt).add(headPos(oth)).multiplyScalar(0.5);
  else if (tgt && tgt.root.visible) fp = headPos(tgt);
  else {
    const vis = Object.values(S.cast).filter(c => c.root.visible && !c.leaving);
    if (vis.length) fp = new THREE.Vector3(vis.reduce((a, c) => a + (c.camX ?? c.root.position.x), 0) / vis.length, 1.2, vis.reduce((a, c) => a + (c.camZ ?? c.root.position.z), 0) / vis.length);
  }
  const story = sh && !(sh.kind in APERTURE);   // a story shot (the sky, a thing, a place): keep it all sharp
  S.look.focus = fp ? cam.position.distanceTo(fp) : 10;
  S.look.fp = fp; S.look.shot = sh;   // (for clearView and the fog: what the shot is about)
  const dofScale = (S.spec.render_style || "cinematic") === "toon" ? 0.0 : 1.0;
  S.look.aperture = story || !fp ? 0.06 : APERTURE[sh.kind] * dofScale;
  // others of the scene standing well in front of the focus: a lighter blur, so they stay people in the picture and
  // not shapeless smears (3 December: two boys in front of the tea-stall man were blurred past recognising)
  if (fp && !story && sh.kind !== "ots") {
    const fd = S.look.focus;
    const front = Object.values(S.cast).some(c => c !== tgt && c !== oth && c.root.visible &&
      cam.position.distanceTo(c.root.position) < fd - 2.0);
    if (front) S.look.aperture *= 0.4;
  }
  // handheld: a slight, slow drift of aim and a little roll; a touch more on close shots, like a real operator
  const k = (sh && sh.kind === "close" ? 1.25 : sh && sh.kind === "establish" ? 0.6 : 1) * (sh && sh.move === "handheld" ? 2.6 : 1);
  cam.rotateY(wobble(t, 1) * 0.0045 * k); cam.rotateX(wobble(t, 2) * 0.0035 * k); cam.rotateZ(wobble(t, 3) * 0.003 * k);
}

// the shot's move and height (studio/anim3d/director.py _camera_moves, plan 20 part A): from where the shot's own
// framing puts the camera, a real operator's move over the shot — in, out, sideways, around, up — and an eye-level,
// low or high camera; then it looks at the point the framing chose
function aimMove(sh, u, cam, x, y, z) {
  const look = new THREE.Vector3(x, y, z), p = cam.position, e = ease(u);
  const off = p.clone().sub(look), dist = Math.max(0.5, off.length());
  switch (sh.move) {
    case "push": p.copy(look.clone().add(off.multiplyScalar(1 - 0.14 * e))); break;
    case "creep": p.copy(look.clone().add(off.multiplyScalar(1 - 0.09 * e))); break;
    case "pull": p.copy(look.clone().add(off.multiplyScalar(1 + 0.14 * e))); break;
    case "drift": { const side = new THREE.Vector3(-off.z, 0, off.x).normalize(); p.addScaledVector(side, (u - 0.5) * Math.min(1.4, dist * 0.18)); break; }
    case "arc": { const a = (u - 0.5) * 0.32 * ((Math.floor(sh.t0 * 5.3) % 2) ? 1 : -1), c = Math.cos(a), s = Math.sin(a);
      p.set(look.x + off.x * c - off.z * s, p.y, look.z + off.x * s + off.z * c); break; }
    case "rise": p.y += 0.9 * e; break;
    case "follow": { const side = new THREE.Vector3(-off.z, 0, off.x).normalize(); p.addScaledVector(side, Math.sin(u * Math.PI) * 0.35); break; }
    default: break;   // "hold" and "handheld" stay where the framing put them (handheld sways in placeCamera)
  }
  if (sh.angle === "low") p.y = Math.max(0.45, p.y - Math.min(0.9, dist * 0.16));   // a little below the eyes, looking up
  else if (sh.angle === "high") p.y += Math.min(1.6, dist * 0.28);                    // above, looking down
  if (p.y < 0.35) p.y = 0.35;
  cam.lookAt(look);
}

// a close shot keeps the whole head (4 December: the tops of heads were cut): the camera aims no lower than leaves
// the top of the hair, ears or hat a little room under the picture's top edge, even at the end of a push in
function headRoom(c, hp, d, vfov, y) {
  const sc = c.scale || 1, top = hp.y + Math.max(0.35, ((c.top || 2.1) - (c.headY || 1.5))) * sc + 0.12 * sc;
  const half = d * 0.84 * Math.tan(vfov / 2);
  return Math.max(y, top - half * 0.92);
}

function placeShot(t) {
  const cam = S.camera, shots = S.spec.shots || [];
  const sh = shots.find(s => t >= s.t0 && t < s.t1) || shots[shots.length - 1] || { kind: "wide", t0: 0, t1: 1 };
  const u = clamp01((t - sh.t0) / Math.max(0.1, sh.t1 - sh.t0));
  const ids = Object.keys(S.cast).filter(id => S.cast[id].root.visible && !S.cast[id].leaving);   // walking off: let them go
  const chars = (ids.length ? ids : Object.keys(S.cast)).map(id => S.cast[id]);
  const vfov = THREE.MathUtils.degToRad(cam.fov);
  const hfov = 2 * Math.atan(Math.tan(vfov / 2) * cam.aspect);
  const fitDist = halfW => halfW / Math.tan(hfov / 2);
  const fitV = halfH => halfH / Math.tan(vfov / 2);
  const fitBoth = (halfW, halfH) => Math.max(fitDist(halfW), fitV(halfH));
  if (!chars.length) { cam.position.set(0, 2.5, 9); cam.lookAt(0, 1.5, 0); return sh; }
  const xs = chars.map(c => c.camFrameX ?? c.frameX ?? c.root.position.x), minX = Math.min(...xs), maxX = Math.max(...xs);
  const cx = (minX + maxX) / 2, topY = Math.max(...chars.map(c => c.top * c.scale));
  if (sh.kind && sh.kind.startsWith("track_")) {   // a journey (roadmap Step 2)
    const gx = chars.reduce((s, c) => s + c.root.position.x, 0) / chars.length, gz = chars.reduce((s, c) => s + c.root.position.z, 0) / chars.length;
    const gy = Math.max(...chars.map(c => (c.headY || 1.6) * (c.scale || 1)));
    // as far back as the group is wide and deep (in two rows when more than three; 4 December)
    const xs = chars.map(c => c.root.position.x), zs = chars.map(c => c.root.position.z);
    const wide = Math.max(...xs) - Math.min(...xs), deep = Math.max(...zs) - Math.min(...zs), far = Math.max(0, Math.max(wide, deep) - 2) * 1.3;
    if (sh.kind === "track_side") { cam.position.set(gx + 6.2 + far, gy * 0.75 + 0.6, gz + 2.2); cam.lookAt(gx, gy * 0.6, gz - 1.2); }
    else if (sh.kind === "track_lead") { cam.position.set(gx + 0.9, gy * 0.95 + 0.5, Math.min(...zs) - 5.6 - far); cam.lookAt(gx, gy * 0.62, gz); }   // (a little above them: the row ahead does not hide the faces behind)
    else {   // from behind, down the road at where they go: higher and further back, so they stand whole in the lower
      // part of the picture (looking out at the horizon cut their heads off at the bottom edge; 4 December)
      cam.position.set(gx + 1.4, gy + 1.6, Math.max(...zs) + 7.5 + far); cam.lookAt(roadX(gz - 14), gy * 0.5, gz - 14);
    }
    return sh;
  }
  if (storyCamera(S.story, sh, u, cam, cx, S.cast)) return sh;
  const tgt = S.cast[sh.target], oth = S.cast[sh.other];
  const arc = ((Math.floor(sh.t0 * 7.3) % 2) ? 1 : -1) * (u - 0.5);   // -0.5..0.5 across the shot
  if (sh.kind === "medium" && tgt) {   // from the chest up: the face and the hands (someone holding something)
    const hp = headPos(tgt), sc = tgt.scale || 1, d = Math.max(3.2, fitBoth(1.3 * sc + 0.6, 1.05 * sc + 0.4));
    cam.position.set(hp.x + arc * 0.4 + 0.5, hp.y - 0.1 * sc, hp.z + d + 0.3 - u * 0.25);
    aimMove(sh, u, cam, hp.x, headRoom(tgt, hp, d, vfov, hp.y - 0.55 * sc), hp.z);
    return sh;
  }
  if ((sh.kind === "close" || sh.kind === "ots") && tgt) {
    const hp = headPos(tgt), sc = tgt.scale || 1;
    const headH = Math.max(0.85, ((tgt.top || 2.1) - (tgt.headY || 1.5)) + 0.55) * sc;
    const side = oth ? Math.sign(oth.root.position.x - tgt.root.position.x) || 1 : (tgt.root.position.x <= cx ? 1 : -1);
    if (sh.kind === "close") {
      const d = Math.max(3.6, fitBoth(1.05 * sc + 0.45, headH));
      cam.position.set(hp.x + side * d * 0.36 + u * side * 0.12 + arc * 0.3, hp.y + 0.08 * sc, hp.z + d * 0.92 - u * 0.32);
      aimMove(sh, u, cam, hp.x, headRoom(tgt, hp, d, vfov, hp.y - 0.12 * sc), hp.z);
    } else {
      // (a little further out and to the side than before 2 December: the shoulder is an edge of the picture, not
      // half of it)
      const op = headPos(oth || tgt), dOts = Math.max(3.2, fitBoth(1.1 * sc + 0.5, headH)) + 0.6;
      cam.position.set(op.x + side * 1.3 + (op.x - hp.x) * 0.35 + arc * 0.25, op.y + 0.22 * sc, op.z + dOts - u * 0.35);
      aimMove(sh, u, cam, hp.x, headRoom(tgt, hp, dOts, vfov, hp.y - 0.12 * sc), hp.z);
    }
  } else if (sh.kind === "two" && tgt && oth) {
    const a = headPos(tgt), b = headPos(oth), mx = (a.x + b.x) / 2, half = Math.abs(a.x - b.x) / 2 + 1.4;
    const d = fitDist(half);
    cam.position.set(mx + arc * 1.2, Math.max(a.y, b.y) * 0.8 + 0.4, d - u * 0.7);
    aimMove(sh, u, cam, mx, Math.max(a.y, b.y) * 0.62, 0);
  } else {
    const half = (maxX - minX) / 2 + 2.5;
    let d = Math.max(7.8, fitDist(half) * 1.15);
    let y = topY * 0.45 + 0.95, dz = -u * 1.0, dx = arc * 1.6;
    if (sh.kind === "establish") { d *= 1.38; y += 0.55; dz = -u * 1.6; dx = lerp(-1.2, 0, ease(u)); }
    if (sh.kind === "pull") { dz = u * 3.5; y += u * 1.0; }
    // joining scenes with movement, never a fade (studio/anim3d/director.py, plan 20 part L)
    if (sh.kind === "sky_up" || sh.kind === "sky_down") {   // time passes: up into the sky, or down from it
      const e = ease(sh.kind === "sky_up" ? u : 1 - u);
      cam.position.set(cx + dx * 0.3, y + e * 0.6, d * 0.95);
      cam.lookAt(cx, lerp(topY * 0.72, 22, e), lerp(0, -30, e));
      return sh;
    }
    if (sh.kind === "crane_up") {   // to another place: rising high and away over the scene
      const e = ease(u);
      cam.position.set(cx + dx * 0.5, y + e * 7.5, d + e * 5.5);
      cam.lookAt(cx, lerp(topY * 0.72, 0, e), lerp(0, -10, e));
      return sh;
    }
    if (sh.kind === "establish" && sh.move === "descend") {   // arriving: coming down into the new place
      const e = ease(u);
      cam.position.set(cx + lerp(-1.2, 0, e), y + (1 - e) * 7.5, d * 1.38 + (1 - e) * 5.5);
      cam.lookAt(cx, lerp(0, topY * 0.72, e), lerp(-10, 0, e));
      return sh;
    }
    if (sh.kind === "scenic") {   // the narrator: a slow sweep across the place, looking past the cast into the set
      // far back and to one side, so the place fills the picture and the cast is small in it
      const dir = (Math.floor(sh.t0 * 3.1) % 2) ? 1 : -1, e = ease(u);
      cam.position.set(cx + dir * lerp(-7, 7, e), 3.4, d * 2.0 + 2);
      cam.lookAt(cx + dir * lerp(-6, 6, e), 2.2, -12);
      return sh;
    }
    if (sh.kind === "high") {     // the narrator: the camera rises high over the place and looks down on it
      const e = ease(u);
      cam.position.set(cx + arc * 3.0, lerp(5.5, 11, e), d * 1.7 + e * 3.0);
      cam.lookAt(cx, 0.2, lerp(-4, -8, e));
      return sh;
    }
    cam.position.set(cx + dx, y, d + dz);
    if (sh.move && (sh.kind !== "establish" || sh.reveal) && sh.kind !== "pull") aimMove(sh, u, cam, cx, topY * 0.72, 0);   // (a "reveal" opening: the camera arcs round to them)
    else cam.lookAt(cx, topY * 0.72, 0);
  }
  return sh;
}

// The view is never blocked (2 December: a cart filled the picture in front of Bhooton's close-up, a ghost's back
// covered a whole shot). Whatever stands between the camera and who the shot is about, or that the camera is
// practically inside, is left out. Who the shot is about (and the shoulder of an over-the-shoulder shot) is never
// left out; in a wide shot only what is right against the camera is.
// It is decided once for the whole shot, like an editor cheats it (3 December): decided frame by frame, someone who
// stepped into the line of sight blinked out and back in the middle of a shot, and people seemed to vanish. Whoever
// is in the way at any moment of the shot stays out of the whole shot; at the cut they are back.
// (a thought bubble's shot too: it looks over the others' heads at the one thinking, and three heads filled the bottom
// of the picture in front of them, 3 December)
const CLOSE_KINDS = new Set(["close", "ots", "medium", "two", "bubble"]);
function clearView() {
  const hidden = [], sh = S.look.shot;
  if (!sh) return hidden;
  for (const o of shotBlockers(sh)) if (o.visible) { hidden.push([o, true]); o.visible = false; }
  return hidden;
}
// what is in the way somewhere in this shot: looked at in poses through the shot (every function of t, so the frames
// can be drawn in any order and still agree), kept for the shot
function shotBlockers(sh) {
  const memo = S._shotBlockers ||= new Map();
  if (memo.has(sh)) return memo.get(sh);
  const found = new Set(), span = Math.max(0.05, sh.t1 - sh.t0), now = S._poseT;
  memo.set(sh, found);   // (set first: posing below must not come back in here)
  const n = Math.max(2, Math.min(10, Math.ceil(span / 0.6)));
  for (let k = 0; k <= n; k++) {
    poseAt(sh.t0 + 0.01 + (span - 0.02) * k / n);
    if (S.look.shot === sh) for (const o of blockersNow()) found.add(o);
  }
  if (now != null) poseAt(now);   // the frame being drawn, posed again
  return found;
}
function blockersNow() {
  const out = [], cam = S.camera, sh = S.look.shot, fp = S.look.fp;
  if (!sh) return out;
  const keep = new Set([sh.target, sh.other].filter(Boolean));
  const near = CLOSE_KINDS.has(sh.kind) && sh.target && fp;
  const dir = near ? fp.clone().sub(cam.position) : null, dist = dir ? dir.length() : 0;
  if (dir) dir.normalize();
  const cands = [];
  for (const id in S.cast) if (!keep.has(id)) cands.push(S.cast[id].root);
  for (const p of (S.story && S.story.props) || []) if (p.g && p.id !== sh.target && !p.holder) cands.push(p.g);
  const box = new THREE.Box3(), ball = new THREE.Sphere();
  for (const o of cands) {
    if (!o.visible) continue;
    box.setFromObject(o);
    if (box.isEmpty()) continue;
    box.getBoundingSphere(ball);
    const rel = ball.center.clone().sub(cam.position);
    let block = rel.length() < ball.radius + 0.9;   // the camera is right against it (or inside it)
    if (!block && dir) {
      const along = rel.dot(dir);
      if (along > 0.2 && along < dist - 0.6) {   // between the camera and the subject (not beside or behind it)
        const off = rel.clone().sub(dir.clone().multiplyScalar(along)).length();
        block = off < ball.radius * 0.85 + 0.15;
      }
    }
    if (block) out.push(o);
  }
  // the set's own scenery (a tree trunk, a cone of grass, a slab) standing between the camera and the people the shot
  // is about, in any shot: it is left out for the shot (4 December: a trunk and a slab filled the picture)
  const mine = new Set(cands); for (const id in S.cast) mine.add(S.cast[id].root);
  const vis = Object.values(S.cast).filter(c => c.root.visible);
  const aim = fp || (vis.length ? new THREE.Vector3(vis.reduce((s, c) => s + c.root.position.x, 0) / vis.length, 1.0,
    vis.reduce((s, c) => s + c.root.position.z, 0) / vis.length) : null);
  if (aim) {
    const d2 = aim.clone().sub(cam.position), L = d2.length(); d2.normalize();
    for (const o of S.scene.children) {
      if (!o.visible || mine.has(o) || o.isLight || o.isCamera || o.isInstancedMesh || o.isPoints) continue;
      box.setFromObject(o);
      if (box.isEmpty() || box.max.y < 0.6) continue;   // (flat things on the ground never block)
      box.getBoundingSphere(ball);
      if (ball.radius > 6) continue;   // (the ground, walls, far hills: not scenery that stands in the way)
      const rel = ball.center.clone().sub(cam.position), along = rel.dot(d2);
      if (along < 0.2 || along > L - 1.0) continue;
      const off = rel.clone().sub(d2.clone().multiplyScalar(along)).length();
      if (off < ball.radius * 0.8 + 0.2) out.push(o);
    }
  }
  return out;
}

// The fog thins with the camera's distance from the scene: from high above (the closing crane, a narrator's view from
// above) it is as clear as from the ground, never a white-out (2 December: the last 9 s of a scene were milky fog)
function fogForCamera() {
  const f = S.scene.fog;
  if (!f) return;
  if (!S.fogBase) S.fogBase = { near: f.near, far: f.far };
  const at = S.look.fp || new THREE.Vector3(0, 1, 0);
  const extra = Math.max(0, S.camera.position.distanceTo(at) - 9);
  f.near = S.fogBase.near + extra; f.far = S.fogBase.far + extra;
}

// for checking smoothness: where the camera and everyone are after the last renderAt (nothing changes)
window.peekFrame = () => S && ({ cam: S.camera.position.toArray().map(v => +v.toFixed(4)),
  cast: Object.fromEntries(Object.entries(S.cast).map(([id, c]) => [id, c.root.position.toArray().map(v => +v.toFixed(4))])) });
// everything put where it is at time t (the world, things, characters, light, camera, fog)
function poseAt(t) {
  S._poseT = t;
  updateWorld(S.world, t);
  updateStory(S.story, t);   // things first (characters look at them), then again so thought bubbles follow heads
  for (const id in S.cast) { animateCharacter(S.cast[id], t); drapeSkirts(S.cast[id]); restOnGround(S.cast[id]); steadyCamera(S.cast[id], t); }
  updateStory(S.story, t);
  timeLight(t);
  updateLife(S.life, t, S.nightK || 0);
  placeCamera(t);
  fogForCamera();
  updatePhotoSky(S.photoDome, S.camera, S.photoFade ?? 1, S.scene.fog && S.scene.fog.color);
}
// what moves, for deciding whether a frame needs motion blur: the camera, and each character's place and limbs
function motionSnap() {
  const out = [...S.camera.position.toArray(), ...S.camera.quaternion.toArray().map(q => q * 4)];
  for (const id in S.cast) {
    const c = S.cast[id];
    if (!c.root.visible) continue;
    out.push(...c.root.position.toArray(), c.root.rotation.y * 0.5);
    for (const l of [...c.arms, ...c.legs]) if (l) out.push(l.rotation.x * 0.25, l.rotation.z * 0.25);
  }
  return out;
}
const SHUTTER = 1 / 48;   // a half-open shutter at 24 frames a second, as films are shot
const BLUR_MIN = 0.02;    // less movement than this inside one frame: no blur needed (and no extra drawing)
window.renderAt = (t) => {
  let moments = null;
  if (S.spec.finish !== false && S.spec.motion_blur !== false) {
    const t0 = t - SHUTTER / 3, t1 = t + SHUTTER / 3;
    const shotOf = u => (S.spec.shots || []).findIndex(s => u >= s.t0 && u < s.t1);
    if (shotOf(t0) !== shotOf(t) || shotOf(t1) !== shotOf(t)) { /* across a cut: never blend two shots */ }
    else {
    poseAt(t0); const a = motionSnap();
    poseAt(t1); const b = motionSnap();
    const moved = a.length === b.length ? Math.max(0, ...a.map((v, i) => Math.abs(v - b[i]))) : 1;
    S.moveMax = moved;
    if (moved > BLUR_MIN) {   // three moments of the frame, its own last
      let hid = [];
      const at = u => ({ prep: () => { poseAt(u); hid = clearView(); }, done: () => { for (const [o, was] of hid) o.visible = was; } });
      moments = [at(t0), at(t1), at(t)];
      S.blurred = (S.blurred || 0) + 1;   // (how many frames needed it: the tests read it)
    }
    }
  }
  if (moments) S.post.render(S.scene, S.camera, t, S.look, moments);
  else {
    poseAt(t);
    const hidden = clearView();
    if (S.spec.finish === false) S.renderer.render(S.scene, S.camera);   // turned off: the plain render
    else S.post.render(S.scene, S.camera, t, S.look);   // the camera finish (post.js)
    for (const [o, was] of hidden) o.visible = was;   // (back as they were: the next frame decides again)
  }
  (S.faceLog ||= {})[t.toFixed(3)] = faceSpans();   // (for the captions: never over a face)
  return S.renderer.domElement.toDataURL("image/jpeg", 0.96);
};
// where the faces are in the picture after a frame: [top, bottom] as parts of the picture's height (0 = top), for the
// faces in the middle of the picture (captions are centred). The worker collects them with peakcutFaces() and the
// captions move up for the phrases a face would be under (studio/production.py _caption_places; plan 20 part M)
const _fv = new THREE.Vector3();
function faceSpans() {
  const out = [];
  for (const id in S.cast) {
    const c = S.cast[id];
    if (!c.root.visible) continue;
    const r = (c.headR || 0.4) * (c.scale || 1), y = c.headY * (c.scale || 1) + c.root.position.y;
    _fv.set(c.root.position.x, y + r, c.root.position.z).project(S.camera);
    if (_fv.z > 1 || _fv.z < -1) continue;   // behind the camera
    const top = (1 - _fv.y) / 2, xf = (_fv.x + 1) / 2;
    _fv.set(c.root.position.x, y - r, c.root.position.z).project(S.camera);
    const bottom = (1 - _fv.y) / 2;
    if (xf < 0.1 || xf > 0.9 || bottom < 0 || top > 1) continue;
    out.push([+top.toFixed(3), +bottom.toFixed(3)]);
  }
  return out;
}
window.peakcutFaces = () => { const f = (S && S.faceLog) || {}; if (S) S.faceLog = {}; return f; };
window.peakcutScene = () => S;   // the live scene, for the tests to look inside (read only)
window.peakcut3dReady = true;
