// Living scenes (plan 14 Stage 6, roadmap Step 1): what keeps a scene from looking frozen.
//
//   the place:     grass that ripples in the wind, sun rays through the trees in the low morning and evening sun,
//                  lanterns at the edges that light up as night falls, people strolling far behind in towns,
//                  birds crossing the sky, chickens pecking in a village, fish in the water world;
//   the characters: eyelids (a happy squint, a sad or angry droop, wide open when scared; blinks too), pupils
//                  that follow whoever is talking, tails, ears, capes and ponytails that sway (more when walking).
//
// Everything here is worked out from the time t alone (no state carried from one frame to the next), so a frame
// drawn twice is the same picture: scenes made in pieces and resumed match exactly.

import * as THREE from "three";

const clamp01 = x => Math.max(0, Math.min(1, x));
const lerp = (a, b, u) => a + (b - a) * u;

// places where grass grows, where people walk by, and where lanterns stand
const GRASSY = new Set(["jungle", "forest_green", "forest_autumn", "garden", "field", "farm", "playground", "mountain",
  "village", "river", "lake", "waterfall", "night", "haveli", "temple", "ruins", "castle", "palace"]);
const WATERY = { river: -5.2, lake: -7.6, waterfall: -7.6 };   // grass stops at the water's edge
const TOWNS = new Set(["bazaar", "market", "city_street", "village", "mela", "downtown", "station", "castle_town",
  "bus_stop", "highway", "future_city", "ghat", "beach", "mall"]);
const FARMYARD = new Set(["village", "farm", "haveli"]);
const LANTERNS = new Set([...GRASSY, "beach", "desert", "snow", "ghat", "village", "playground"]);

// a part placed (and turned) where it goes
function at(o, x, y, z, rx = 0, ry = 0, rz = 0) { o.position.set(x, y, z); o.rotation.set(rx, ry, rz); return o; }

// the same random numbers every time for the same seed, always between 0 and 1 (any seed: big or negative)
function rng(seed) { let s = ((Math.floor(Math.abs(seed)) % 233280) * 9301 + 49297) % 233280 || 7; return () => { s = (s * 9301 + 49297) % 233280; return s / 233280; }; }

// ---------------------------------------------------------------- grass in the wind
// One instanced mesh of thin blades (a single draw call), bent by the wind on the graphics card: the higher up a
// blade, the more it moves, in slow waves that travel across the field.
function grassField(scene, w, seed, groundColor) {
  const R = rng(seed + 17), n = 2200;
  const blade = new THREE.ConeGeometry(0.05, 0.28, 3, 1);   // ankle-high: it never hides faces or hands in a close shot
  blade.translate(0, 0.14, 0);   // its foot on the ground
  const base = new THREE.Color(groundColor || 0x6fae4a);
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.95 });   // (each blade's own colour below)
  const wind = { value: 0 };
  m.onBeforeCompile = sh => {
    sh.uniforms.uWind = wind;
    sh.vertexShader = "uniform float uWind;\n" + sh.vertexShader.replace("#include <begin_vertex>", `#include <begin_vertex>
      #ifdef USE_INSTANCING
        vec3 wp = vec3(instanceMatrix[3][0], 0.0, instanceMatrix[3][2]);
        float sway = sin(uWind * 1.6 + wp.x * 0.35 + wp.z * 0.22) * 0.6 + sin(uWind * 2.9 + wp.x * 0.9) * 0.25;
        transformed.x += sway * 0.16 * position.y;
        transformed.z += sway * 0.06 * position.y;
      #endif`);
  };
  const mesh = new THREE.InstancedMesh(blade, m, n);
  const edge = WATERY[w.preset];
  const o = new THREE.Object3D(), col = new THREE.Color();
  let k = 0;
  for (let i = 0; i < n * 2 && k < n; i++) {
    const x = (R() - 0.5) * 44, z = 3.5 - R() * 21;   // not in front of the camera, where a blade would fill the picture
    if (edge != null && z < edge) continue;
    if (w.road && Math.abs(x - 2.4 * Math.sin(z * 0.055)) < 1.9) continue;   // not on a journey's road (runtime.js roadX)
    o.position.set(x, 0, z); o.rotation.set((R() - 0.5) * 0.25, R() * 6.28, (R() - 0.5) * 0.25);
    const s = 0.7 + R() * 0.8; o.scale.set(s, s * (0.8 + R() * 0.6), s);
    o.updateMatrix(); mesh.setMatrixAt(k, o.matrix);
    mesh.setColorAt(k, col.copy(base).offsetHSL(0, 0.06, -0.07 - R() * 0.13));   // a little darker and richer than the lawn, so it shows
    k++;
  }
  mesh.count = k; mesh.receiveShadow = true; mesh.castShadow = false;
  mesh.frustumCulled = false;   // it covers the whole stage: always drawn (its computed bounds were unreliable)
  scene.add(mesh);
  return wind;
}

// ---------------------------------------------------------------- sun rays in the low sun
function sunRays(scene, w, seed) {
  const R = rng(seed + 29), rays = [];
  const warm = ["dawn", "golden", "dusk"].includes(w.time) || w.mood === "sunset";
  const col = warm ? 0xffc27a : 0xfff1cf;
  for (let i = 0; i < 5; i++) {
    const m = new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0, depthWrite: false,
      blending: THREE.AdditiveBlending, side: THREE.DoubleSide });
    const g = new THREE.PlaneGeometry(1.4 + R() * 1.2, 16);
    const ray = new THREE.Mesh(g, m);
    ray.position.set((R() - 0.5) * 26, 6.5, -7 - R() * 9);
    ray.rotation.set(0, (R() - 0.5) * 0.6, (warm ? 0.55 : 0.32) * (R() < 0.5 ? 1 : 0.8));
    ray.userData = { base: warm ? 0.11 : 0.06, ph: R() * 6.28 };
    scene.add(ray); rays.push(ray);
  }
  return rays;
}

// ---------------------------------------------------------------- lanterns that light up at night
function lanterns(scene, seed) {
  const out = [];
  for (const [x, z] of [[-6.4, -3.2], [6.6, -3.0], [-4.2, -8.5], [4.6, -9.0]]) {
    const g = new THREE.Group();
    g.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.08, 2.4, 8),
      new THREE.MeshStandardMaterial({ color: 0x4a3524, roughness: 0.8 })), 0, 1.2, 0));
    const glass = new THREE.MeshStandardMaterial({ color: 0xffd48a, emissive: 0xffa64a, emissiveIntensity: 0, roughness: 0.4 });
    g.add(at(new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.42, 0.34), glass), 0, 2.55, 0));
    g.add(at(new THREE.Mesh(new THREE.ConeGeometry(0.3, 0.22, 4), new THREE.MeshStandardMaterial({ color: 0x3a2a1c })), 0, 2.88, 0));
    const l = new THREE.PointLight(0xffb060, 0, 9, 1.6); l.position.set(0, 2.5, 0.2); g.add(l);
    g.position.set(x, 0, z); scene.add(g);
    out.push({ glass, light: l });
  }
  return out;
}

// ---------------------------------------------------------------- people, birds, chickens and fish
function walker(R) {   // a simple person far behind, in bright everyday clothes
  const g = new THREE.Group();
  const top = new THREE.MeshStandardMaterial({ color: [0xd8543b, 0x2f7fe0, 0xf2a23a, 0x6cb648, 0xb57bff, 0xeeeeee][Math.floor(R() * 6)], roughness: 0.8 });
  const skin = new THREE.MeshStandardMaterial({ color: [0xe9b48a, 0xc68a5a, 0x8a5a3a][Math.floor(R() * 3)], roughness: 0.7 });
  const legs = [-1, 1].map(s => { const l = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.7, 6), new THREE.MeshStandardMaterial({ color: 0x394058 }));
    l.geometry.translate(0, -0.35, 0); l.position.set(s * 0.12, 0.72, 0); g.add(l); return l; });
  g.add(at(new THREE.Mesh(new THREE.CapsuleGeometry(0.22, 0.5, 4, 10), top), 0, 1.12, 0));
  g.add(at(new THREE.Mesh(new THREE.SphereGeometry(0.2, 12, 10), skin), 0, 1.7, 0));
  return { g, legs };
}

function backgroundLife(scene, w, seed) {
  const R = rng(seed + 41), life = { walkers: [], birds: [], hens: [], fish: [] };
  if (TOWNS.has(w.preset)) {
    for (let i = 0; i < 9; i++) {
      const p = walker(R);
      p.dir = R() < 0.5 ? -1 : 1; p.speed = 0.9 + R() * 0.6; p.x0 = (R() - 0.5) * 48; p.z = -5.6 - R() * 2.6; p.ph = R() * 6.28;
      p.g.scale.setScalar(0.9 + R() * 0.2);
      scene.add(p.g); life.walkers.push(p);
    }
  }
  const outdoorDay = !["night", "dark", "space"].includes(w.mood) && !["night", "midnight"].includes(w.time);
  if (outdoorDay && w.preset !== "underwater") {
    const m = new THREE.MeshBasicMaterial({ color: 0x2a2a2a, side: THREE.DoubleSide });
    for (let i = 0; i < 6; i++) {
      const b = new THREE.Group(), wings = [];
      for (const s of [-1, 1]) {
        const wing = new THREE.Mesh(new THREE.PlaneGeometry(0.55, 0.16), m);
        wing.geometry.translate(s * 0.27, 0, 0); b.add(wing); wings.push({ wing, s });
      }
      b.userData = { x0: (R() - 0.5) * 30, y: 9 + R() * 4, z: -22 - R() * 10, ph: R() * 6.28, sp: 1.6 + R() * 0.6 };
      scene.add(b); life.birds.push({ b, wings });
    }
  }
  if (FARMYARD.has(w.preset)) {
    for (let i = 0; i < 3; i++) {
      const h = new THREE.Group();
      const body = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 10), new THREE.MeshStandardMaterial({ color: R() < 0.5 ? 0xffffff : 0xb5652b }));
      body.scale.set(1, 0.85, 1.25); body.position.y = 0.26; h.add(body);
      const head = new THREE.Group(); head.position.set(0, 0.42, 0.24); h.add(head);
      head.add(new THREE.Mesh(new THREE.SphereGeometry(0.11, 10, 8), body.material));
      head.add(at(new THREE.Mesh(new THREE.ConeGeometry(0.04, 0.1, 6), new THREE.MeshStandardMaterial({ color: 0xf2a23a })), 0, -0.02, 0.12, Math.PI / 2));
      h.position.set((i % 2 ? 1 : -1) * (4.8 + R() * 2.2), 0, -3 - R() * 2.5); h.rotation.y = R() * 6.28;
      h.userData = { ph: R() * 6.28 };
      scene.add(h); life.hens.push({ h, head });
    }
  }
  if (w.preset === "underwater") {
    for (let i = 0; i < 12; i++) {
      const f = new THREE.Mesh(new THREE.ConeGeometry(0.14, 0.45, 8), new THREE.MeshStandardMaterial({ color: [0xff8a3a, 0xffd23f, 0x5ac8fa][i % 3], roughness: 0.4 }));
      f.rotation.z = Math.PI / 2;
      f.userData = { y: 1.2 + R() * 5, z: -6 - R() * 12, x0: (R() - 0.5) * 30, sp: 0.6 + R() * 0.8, ph: R() * 6.28, dir: R() < 0.5 ? -1 : 1 };
      scene.add(f); life.fish.push(f);
    }
  }
  return life;
}

// ---------------------------------------------------------------- building and moving the place's life
export function buildLife(scene, w, world, spec) {
  const seed = Math.floor(Math.abs(Number(w.seed || spec.seed || 1))) % 2147483647, indoor = !!world.indoor, preset = String(w.preset || "");
  const life = { wind: null, rays: [], lamps: [], night: 0 };
  if (!indoor && GRASSY.has(preset)) life.wind = grassField(scene, w, seed, world.ground);
  const low = ["dawn", "morning", "golden", "dusk"].includes(w.time) || w.mood === "sunset";
  if (!indoor && low && (world.trees || []).length) life.rays = sunRays(scene, w, seed);
  // lanterns: where night is or will come (night in the place, or "night falls" in the story)
  const nightNow = ["night", "dark"].includes(w.mood) || ["night", "midnight"].includes(w.time);
  const nightLater = (spec.time_events || []).some(e => e.to === "night" || e.to === "evening");
  if (!indoor && LANTERNS.has(preset) && (nightNow || nightLater)) life.lamps = lanterns(scene, seed);
  life.nightNow = nightNow;
  Object.assign(life, backgroundLife(scene, w, seed));
  return life;
}

// night: 0 (day) .. 1 (full night), from the place or from the story's "night falls" (runtime.js timeLight)
export function updateLife(life, t, night) {
  if (!life) return;
  if (life.wind) life.wind.value = t;
  for (const r of life.rays) r.material.opacity = r.userData.base * (0.75 + 0.25 * Math.sin(t * 0.7 + r.userData.ph)) * (1 - night);
  const glow = life.nightNow ? 1 : clamp01(night);
  for (const l of life.lamps) { l.light.intensity = 2.6 * glow; l.glass.emissiveIntensity = 1.6 * glow; }
  for (const p of life.walkers || []) {
    const span = 48, x = ((p.x0 + p.dir * p.speed * t) % span + span * 1.5) % span - span / 2;
    p.g.position.set(x, 0, p.z); p.g.rotation.y = p.dir > 0 ? Math.PI / 2 : -Math.PI / 2;
    const ph = t * p.speed * 5 + p.ph;
    p.legs[0].rotation.x = Math.sin(ph) * 0.5; p.legs[1].rotation.x = -Math.sin(ph) * 0.5;
    p.g.position.y = Math.abs(Math.sin(ph)) * 0.04;
  }
  for (const { b, wings } of life.birds || []) {
    const d = b.userData, span = 70, x = ((d.x0 + d.sp * t * 2.2) % span + span * 1.5) % span - span / 2;
    b.position.set(x, d.y + Math.sin(t * 0.8 + d.ph) * 0.6, d.z);
    for (const { wing, s } of wings) wing.rotation.z = s * Math.sin(t * 9 + d.ph) * 0.7;
  }
  for (const { h, head } of life.hens || []) {   // a few pecks, then a look round
    const u = (t * 0.9 + h.userData.ph) % 3;
    head.rotation.x = u < 1.2 ? Math.max(0, Math.sin(u * 9)) * 0.9 : 0;
  }
  for (const f of life.fish || []) {
    const d = f.userData, span = 40, x = ((d.x0 + d.dir * d.sp * t) % span + span * 1.5) % span - span / 2;
    f.position.set(x, d.y + Math.sin(t * 1.3 + d.ph) * 0.3, d.z);
    f.rotation.z = d.dir > 0 ? -Math.PI / 2 : Math.PI / 2;
    f.rotation.y = Math.sin(t * 6 + d.ph) * 0.25;
  }
}

// ---------------------------------------------------------------- the characters' life
// Called once when a character is built: lids get the colour of the head, and the parts that sway are found.
export function characterLife(c) {
  const headSkin = (() => {   // the head's own colour: its biggest round part
    let best = null, size = 0;
    c.head.children.forEach(o => { if (o.isMesh && o.geometry && o.geometry.parameters && o.geometry.parameters.radius > size && !o.userData.lid) { size = o.geometry.parameters.radius; best = o.material; } });
    return best;
  })();
  c.lids = [];
  for (const e of c.eyes || []) {
    const lid = e.children.find(o => o.userData && o.userData.lid);
    if (lid && headSkin) { lid.material = headSkin; c.lids.push(lid); }
    const kids = e.children.filter(o => !(o.userData && o.userData.lid));
    e.userData.iris = kids[1] || null; e.userData.glint = kids[2] || null;
    if (e.userData.iris) e.userData.iris0 = e.userData.iris.position.clone();
    if (e.userData.glint) e.userData.glint0 = e.userData.glint.position.clone();
  }
  c.swayers = [];
  c.root.traverse(o => { if (o.userData && o.userData.sway) { o.userData.p0 = o.position.clone(); o.userData.r0 = o.rotation.clone(); c.swayers.push(o); } });
}

// how closed the eyelids are for a feeling (0 open, 1 shut); a blink closes them for a moment
const LID = { happy: 0.4, excited: 0.26, sad: 0.36, angry: 0.38, calm: 0.08, surprised: 0, scared: 0 };
export function eyesLife(c, t, emo, blink, sleeping, gazeWorld) {
  const close = sleeping ? 1 : Math.max(LID[emo] ?? 0.04, 1 - blink);
  for (const lid of c.lids || []) lid.rotation.x = -1.75 + 3.32 * close;   // -1.75 tucked away .. +1.57 over the whole eye
  if (!gazeWorld) return;
  const v = c.head.worldToLocal(gazeWorld.clone());   // where to look, from the head
  const len = Math.max(0.3, Math.hypot(v.x, v.y, v.z));
  const gx = Math.max(-1, Math.min(1, v.x / len * 1.6)), gy = Math.max(-1, Math.min(1, (v.y / len) * 1.6));
  for (const e of c.eyes || []) {
    const r = e.children[0] && e.children[0].geometry && e.children[0].geometry.parameters ? e.children[0].geometry.parameters.radius : 0.1;
    if (e.userData.iris) e.userData.iris.position.set(e.userData.iris0.x + gx * r * 0.3, e.userData.iris0.y + gy * r * 0.22, e.userData.iris0.z);
    if (e.userData.glint) e.userData.glint.position.set(e.userData.glint0.x + gx * r * 0.3, e.userData.glint0.y + gy * r * 0.22, e.userData.glint0.z);
  }
}

// tails wag, ears twitch, capes and ponytails swing: a little when standing, more when walking
export function swayLife(c, t, moving) {
  const k = moving ? 1 : 0.35, s = c.seed || 0;
  for (const o of c.swayers || []) {
    const { p0, r0, sway } = o.userData;
    if (sway === "tail") {
      o.position.x = p0.x + Math.sin(t * (moving ? 9 : 2.6) + s) * 0.07 * k * 1.6;
      o.rotation.y = r0.y + Math.sin(t * (moving ? 9 : 2.6) + s) * 0.35 * k;
    } else if (sway === "ear") {
      o.rotation.z = r0.z + Math.sin(t * 2.2 + s * 3) * 0.05 + (moving ? Math.sin(t * 9 + s) * 0.08 : 0);
    } else if (sway === "cape") {
      o.rotation.x = r0.x - (0.04 + 0.22 * (moving ? 1 : 0)) * (0.75 + 0.25 * Math.sin(t * 6 + s));
    } else if (sway === "hair") {
      o.rotation.x = r0.x + Math.sin(t * (moving ? 8 : 2) + s) * (moving ? 0.12 : 0.04);
      o.rotation.z = r0.z + Math.sin(t * (moving ? 7 : 1.7) + s) * (moving ? 0.08 : 0.03);
    }
  }
}

