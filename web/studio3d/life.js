// Living scenes (plan 14 Stage 6, roadmap Step 1): what keeps a scene from looking frozen.
//
//   the place:     grass that ripples in the wind, sun rays through the trees in the low morning and evening sun,
//                  lanterns at the edges that light up as night falls, people strolling far behind in towns,
//                  birds crossing the sky, chickens pecking in a village, fish in the water world;
//   moving things: rivers that flow and lakes that shimmer, waterfalls that fall; traffic in towns (cars, taxis,
//                  vans, trucks, a police car now and then; tractors and carts in a village; flying cars in a future
//                  city) on a street behind the actors, with headlights and red tail-lights at night, and a traffic
//                  signal that changes from green to amber to red;
//   the characters: eyelids (a happy squint, a sad or angry droop, wide open when scared; blinks too), pupils
//                  that follow whoever is talking, tails, ears, capes and ponytails that sway (more when walking).
//
// Everything here is worked out from the time t alone (no state carried from one frame to the next), so a frame
// drawn twice is the same picture: scenes made in pieces and resumed match exactly.

import * as THREE from "three";
import { model, modelSize, hasModel } from "./models.js";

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
  const head = at(new THREE.Group(), 0, 1.7, 0); g.add(head);
  head.add(new THREE.Mesh(new THREE.SphereGeometry(0.2, 12, 10), skin));
  // a face, hair and arms (4 December: the villagers were faceless sticks without arms)
  const hairM = new THREE.MeshStandardMaterial({ color: [0x1a1a1a, 0x3b2414, 0x5a3a22, 0xcfcfcf][Math.floor(R() * 4)], roughness: 0.8 });
  const hair = at(new THREE.Mesh(new THREE.SphereGeometry(0.21, 12, 8, 0, Math.PI * 2, 0, Math.PI * 0.55), hairM), 0, 0.02, -0.02); head.add(hair);
  const dark = new THREE.MeshBasicMaterial({ color: 0x1a1a1a });
  for (const s of [-1, 1]) head.add(at(new THREE.Mesh(new THREE.SphereGeometry(0.028, 6, 6), dark), s * 0.07, 0.02, 0.18));
  head.add(at(new THREE.Mesh(new THREE.BoxGeometry(0.07, 0.015, 0.01), new THREE.MeshBasicMaterial({ color: 0x7a2a22 })), 0, -0.07, 0.19));
  if (R() < 0.3) head.add(at(new THREE.Mesh(new THREE.SphereGeometry(0.23, 12, 6, 0, Math.PI * 2, 0, Math.PI * 0.35),
    new THREE.MeshStandardMaterial({ color: [0xf4f1ea, 0xe8a02a, 0xd8343c][Math.floor(R() * 3)], roughness: 0.8 })), 0, 0.06, 0));   // a cap or a turban
  const arms = [-1, 1].map(s => { const a = new THREE.Group(); a.position.set(s * 0.27, 1.42, 0);
    const m = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.05, 0.55, 6), top); m.position.y = -0.27; a.add(m);
    const hnd = new THREE.Mesh(new THREE.SphereGeometry(0.06, 6, 6), skin); hnd.position.y = -0.57; a.add(hnd); a.rotation.z = s * 0.12; g.add(a); return a; });
  return { g, legs, arms };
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

// ---------------------------------------------------------------- traffic
// Each town has a street behind the actors (never through them): lanes along x at a depth z, one each way. Every
// lane keeps one speed, so vehicles never run into each other. Where the place has no such street of its own, one is
// laid (`road`: its depth, width and colour). Vehicles are library models (studio/anim3d/models.py TRAFFIC).
const CARS = ["car/sedan", "car/taxi", "car/suv", "car/van", "car/hatchback-sports", "car/delivery", "car/police"];
const TRAFFIC = {
  downtown: { lanes: [[-11.2, 1, 6], [-12.8, -1, 5.2]], span: 64, per: 3, ids: CARS },
  // the street runs towards the camera, through the actors: cars turn in from a side street behind them and drive
  // away down the left lane, or come up the right lane and turn off before reaching them (keeping left, as in India)
  city_street: { paths: [[[-13, -16.2], [-4.2, -16.2], [-2.6, -17.8], [-2.6, -105]],
                         [[2.6, -105], [2.6, -17.8], [4.2, -16.2], [13, -16.2]]], speeds: [6, 5.5], per: 3, ids: CARS },
  highway: { lanes: [[-33.1, 1, 9], [-35.4, -1, 8]], span: 120, per: 4, road: [-34.25, 5.6, 0x404349],
             ids: ["car/truck", "car/delivery", "car/garbage-truck", ...CARS] },
  bus_stop: { lanes: [[-39.1, 1, 6.5], [-41.4, -1, 6]], span: 100, per: 3, road: [-40.25, 5.6, 0x3c3f45], ids: CARS },
  village: { lanes: [[-15.2, 1, 1.4], [-16.6, -1, 1.1]], span: 56, per: 1, road: [-15.9, 3.4, 0xd9c08a],
             ids: ["car/tractor", "fantasy_town/cart"], slow: true },
  future_city: { lanes: [[-17, 1, 11, 7.5], [-23, -1, 9, 10]], span: 80, per: 2,
                 ids: ["space/craft_speederA", "space/craft_speederB", "space/craft_speederD"], fly: true },
};
const HEIGHT = { "fantasy_town/cart": 1.3, "car/tractor": 2.0, "car/delivery": 2.2, "car/garbage-truck": 2.2,
  "car/truck": 1.7, "car/ambulance": 2.0 };

function glowDot(r, color) {
  return new THREE.Mesh(new THREE.SphereGeometry(r, 8, 6), new THREE.MeshBasicMaterial({ color }));
}

// lights at night: two white ones in front, two red ones behind (the models face +z)
function carLights(size, h) {
  const s = h / Math.max(0.01, size[1]), len = size[2] * s, wid = size[0] * s;
  const lights = new THREE.Group(); lights.visible = false;
  for (const sx of [-1, 1]) {
    const head = glowDot(0.13, 0xfff3c4); head.position.set(sx * wid * 0.32, h * 0.32, len * 0.5 + 0.02); lights.add(head);
    const tail = glowDot(0.1, 0xff2a1a); tail.position.set(sx * wid * 0.34, h * 0.36, -len * 0.5 - 0.02); lights.add(tail);
  }
  return lights;
}

function traffic(scene, w, seed, ids0) {
  const cfg = TRAFFIC[w.preset];
  if (!cfg) return [];
  const ids = cfg.ids.filter(i => hasModel(i) && (ids0 || []).includes(i));
  if (!ids.length) return [];
  const R = rng(seed + 53), out = [];
  if (cfg.road) {   // the street the vehicles use, behind the actors
    const [z, wd, c] = cfg.road;
    const road = new THREE.Mesh(new THREE.PlaneGeometry(cfg.span + 40, wd),
      new THREE.MeshStandardMaterial({ color: c, roughness: 0.95 }));
    road.rotation.x = -Math.PI / 2; road.position.set(0, 0.011, z); road.receiveShadow = true; scene.add(road);
  }
  let k = 0;
  // a road with a turn: the vehicles follow its points (and are out of sight at both ends)
  (cfg.paths || []).forEach((pts, pi) => {
    const segs = [];
    let L = 0;
    for (let j = 1; j < pts.length; j++) { const l = Math.hypot(pts[j][0] - pts[j - 1][0], pts[j][1] - pts[j - 1][1]); segs.push([pts[j - 1], pts[j], L, l]); L += l; }
    for (let i = 0; i < cfg.per; i++, k++) {
      const pick = cfg.ids.filter(id => hasModel(id) && (ids0 || []).includes(id) && (id !== "car/police" || k === 2));
      if (!pick.length) continue;
      const id = pick[Math.floor(R() * pick.length)], size = modelSize(id) || [1.5, 1.45, 2.6], h = HEIGHT[id] || 1.45, m = model(id, h);
      if (!m) continue;
      const g = new THREE.Group(); g.add(m);
      const lights = carLights(size, h); g.add(lights);
      const cycle = L + 30;   // a pause out of sight between one and the next
      g.userData = { path: segs, L, cycle, speed: cfg.speeds[pi], x0: (i + R() * 0.3) * cycle / cfg.per, lights };
      scene.add(g); out.push(g);
    }
  });
  for (const [z, dir, speed, y] of cfg.lanes || []) {
    for (let i = 0; i < cfg.per; i++, k++) {
      // a police car only now and then; the rest from the place's own kinds
      const pick = ids.filter(id => id !== "car/police" || k === 2);
      const id = pick[Math.floor(R() * pick.length)];
      const size = modelSize(id) || [1.5, 1.45, 2.6];
      const h = HEIGHT[id] || 1.45, m = model(id, h);
      if (!m) continue;
      const s = h / Math.max(0.01, size[1]), len = size[2] * s, wid = size[0] * s;
      const g = new THREE.Group(); g.add(m);
      const lights = carLights(size, h);
      if (!cfg.slow) g.add(lights);
      g.rotation.y = dir > 0 ? Math.PI / 2 : -Math.PI / 2;   // facing the way it goes
      g.userData = { z, dir, speed: speed * (cfg.slow ? 1 : 1), y: y || 0, span: cfg.span,
                     x0: (i + R() * 0.35) * cfg.span / cfg.per, ph: R() * 6.28, fly: !!cfg.fly, lights,
                     bump: id === "fantasy_town/cart" || id === "car/tractor" };
      scene.add(g); out.push(g);
    }
  }
  return out;
}

// a traffic signal at the corner of the street: green, then amber, then red, again and again (a 10-second round)
const SIGNAL_AT = { city_street: [-7.6, -7.5, Math.PI / 2], downtown: [-10.4, -9.2, 0], bus_stop: [5.6, -6.5, -Math.PI / 2] };
function signal(scene, w) {
  const at0 = SIGNAL_AT[w.preset];
  if (!at0) return null;
  const g = new THREE.Group();
  const dark = new THREE.MeshStandardMaterial({ color: 0x2a2d33, roughness: 0.6 });
  g.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.09, 3.2, 8), dark), 0, 1.6, 0));
  g.add(at(new THREE.Mesh(new THREE.BoxGeometry(0.42, 1.15, 0.3), dark), 0, 3.5, 0));
  const lamps = [0xff3b30, 0xffb020, 0x34d058].map((c, i) => {
    const m = new THREE.MeshBasicMaterial({ color: c });
    const l = at(new THREE.Mesh(new THREE.CircleGeometry(0.13, 16), m), 0, 3.85 - i * 0.35, 0.16);
    g.add(l);
    return { m, on: new THREE.Color(c), off: new THREE.Color(c).multiplyScalar(0.18) };
  });
  g.position.set(at0[0], 0, at0[1]); g.rotation.y = at0[2];
  scene.add(g);
  return { lamps };
}

// ---------------------------------------------------------------- water that moves
// The water planes (sets.js water(), the beach's sea) rise and fall a little; on a river the glints drift down
// the stream, on a lake they only twinkle; a waterfall's streaks pour down and its spray breathes.
function water(scene, w) {
  const out = { planes: [], glints: [], streaks: [], spray: [] };
  scene.traverse(o => {
    const d = o.userData || {};
    if (d.sea) { d.y0 = o.position.y; out.planes.push(o); }
    if (d.glint) { d.x0 = o.position.x; d.s0 = o.scale.x; out.glints.push(o); }
    if (d.streak) { d.y0 = o.position.y; out.streaks.push(o); }
    if (d.spray) { d.s0 = o.scale.x; out.spray.push(o); }
  });
  out.flow = w.preset === "river" ? 1.1 : 0;
  return out;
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
  if (!indoor) {
    life.cars = traffic(scene, w, seed, ((spec.world || w).lib || {}).traffic);
    life.signal = signal(scene, w);
  }
  life.water = water(scene, w);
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
    if (p.arms) { p.arms[0].rotation.x = -Math.sin(ph) * 0.45; p.arms[1].rotation.x = Math.sin(ph) * 0.45; }   // arms swing opposite the legs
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
  for (const g of life.cars || []) {   // along its lane, round and round (the same speed in a lane: no bumping)
    const d = g.userData;
    if (d.path) {   // a road with a turn
      const s = (d.x0 + d.speed * t) % d.cycle;
      g.visible = s <= d.L;
      if (g.visible) {
        const [a, b, from, l] = d.path.find(sg => s <= sg[2] + sg[3]) || d.path[d.path.length - 1];
        const u = Math.min(1, (s - from) / Math.max(0.01, l));
        g.position.set(a[0] + (b[0] - a[0]) * u, 0, a[1] + (b[1] - a[1]) * u);
        g.rotation.y = Math.atan2(b[0] - a[0], b[1] - a[1]);
      }
      if (d.lights) d.lights.visible = glow > 0.35;
      continue;
    }
    const x = ((d.x0 + d.dir * d.speed * t) % d.span + d.span * 1.5) % d.span - d.span / 2;
    g.position.set(x, d.y + (d.fly ? Math.sin(t * 1.4 + d.ph) * 0.25 : d.bump ? Math.abs(Math.sin(t * 5 + d.ph)) * 0.03 : 0), d.z);
    if (d.lights) d.lights.visible = glow > 0.35;
  }
  if (life.signal) {   // green 0-4.5 s, amber 4.5-6 s, red 6-10 s
    const u = t % 10, on = u < 4.5 ? 2 : u < 6 ? 1 : 0;
    life.signal.lamps.forEach((l, i) => l.m.color.copy(i === on ? l.on : l.off));
  }
  const wa = life.water;
  if (wa) {
    wa.planes.forEach((o, i) => { o.position.y = o.userData.y0 + Math.sin(t * 1.1 + i) * 0.015; });
    wa.glints.forEach((o, i) => {
      const d = o.userData;
      if (wa.flow) { const span = 36; o.position.x = ((d.x0 + 18 + wa.flow * t) % span + span) % span - 18; }
      o.scale.x = d.s0 * (0.55 + 0.45 * Math.abs(Math.sin(t * 1.7 + i * 1.3)));
    });
    wa.streaks.forEach((o, i) => {   // pouring down the fall, again and again
      const d = o.userData, u = ((t * d.speed + d.ph) % 1 + 1) % 1;
      o.position.y = d.top - u * d.drop;
    });
    wa.spray.forEach((o, i) => { o.scale.setScalar(o.userData.s0 * (0.85 + 0.2 * Math.sin(t * 2.3 + i))); });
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
  const close = sleeping ? 1 : Math.max(0.04 + ((LID[emo] ?? 0.04) - 0.04) * (c._feelK ?? 1), 1 - blink);   // (eased with the feeling)
  for (const lid of c.lids || []) lid.rotation.x = -1.75 + 3.32 * close;   // -1.75 tucked away .. +1.57 over the whole eye
  if (!gazeWorld) return;
  const v = c.head.worldToLocal(gazeWorld.clone());   // where to look, from the head
  const len = Math.max(0.3, Math.hypot(v.x, v.y, v.z));
  let gx = Math.max(-1, Math.min(1, v.x / len * 1.6)), gy = Math.max(-1, Math.min(1, (v.y / len) * 1.6));
  // a glance now and then (plan 20 part N): every few seconds the eyes flick aside or down for a moment, then back;
  // never while sleeping, each character on their own rhythm
  const CELL = 5.5, n = Math.floor(t / CELL), s = c.seed || 0;
  const rnd = k => { const x = Math.sin(n * 12.9898 + s * 78.233 + k * 37.719) * 43758.5453; return x - Math.floor(x); };
  if (rnd(1) < 0.6) {
    const at = n * CELL + 0.5 + rnd(2) * 3.5, len2 = 0.45 + rnd(3) * 0.5, ph = t - at;
    if (ph > 0 && ph < len2) {
      const g = Math.min(1, ph / 0.08, (len2 - ph) / 0.08);   // the eyes move fast, as eyes do
      gx += ((rnd(4) < 0.5 ? -1 : 1) * 0.7 - gx) * g * (rnd(5) < 0.7 ? 1 : 0.3);
      gy += (rnd(5) < 0.7 ? 0 : -0.6 - gy) * g;
    }
  }
  for (const e of c.eyes || []) {
    const r = e.children[0] && e.children[0].geometry && e.children[0].geometry.parameters ? e.children[0].geometry.parameters.radius : 0.1;
    if (e.userData.iris) e.userData.iris.position.set(e.userData.iris0.x + gx * r * 0.3, e.userData.iris0.y + gy * r * 0.22, e.userData.iris0.z);
    if (e.userData.glint) e.userData.glint.position.set(e.userData.glint0.x + gx * r * 0.3, e.userData.glint0.y + gy * r * 0.22, e.userData.glint0.z);
  }
}

// tails wag, ears twitch, capes and ponytails swing: a little when standing, more when walking
// moving: how much they walk, 0..1 (the slow standing sway and the quick walking swing are mixed by it: switching
// from one to the other in one frame made tails and hair jump at every walk's start and end)
export function swayLife(c, t, moving) {
  const m = typeof moving === "number" ? moving : moving ? 1 : 0, s = c.seed || 0;
  const mix = (a, b) => a + (b - a) * m;
  for (const o of c.swayers || []) {
    const { p0, r0, sway } = o.userData;
    if (sway === "tail") {
      const w = mix(Math.sin(t * 2.6 + s) * 0.35, Math.sin(t * 9 + s));
      o.position.x = p0.x + w * 0.07 * 1.6; o.rotation.y = r0.y + w * 0.35;
    } else if (sway === "ear") {
      o.rotation.z = r0.z + Math.sin(t * 2.2 + s * 3) * 0.05 + Math.sin(t * 9 + s) * 0.08 * m;
    } else if (sway === "cape") {
      o.rotation.x = r0.x - (0.04 + 0.22 * m) * (0.75 + 0.25 * Math.sin(t * 6 + s));
    } else if (sway === "hair") {
      o.rotation.x = r0.x + mix(Math.sin(t * 2 + s) * 0.04, Math.sin(t * 8 + s) * 0.12);
      o.rotation.z = r0.z + mix(Math.sin(t * 1.7 + s) * 0.03, Math.sin(t * 7 + s) * 0.08);
    }
  }
}

