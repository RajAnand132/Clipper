// PeakCut 3D story visuals: things and happenings the narration talks about (studio/anim3d/story.py picks them,
// studio/anim3d/director.py places and times them). Props (a car, a cake, a kite…) enter the scene, sky effects
// (falling stars, fireworks, rain, lightning…) play, and the camera and the characters look at them.
// Everything is a function of t, like the rest of the runtime.
import * as THREE from "three";
import { makeAnimal, poseAnimal } from "./animals.js";
import { hasModel, modelFit } from "./models.js";

const clamp01 = x => Math.max(0, Math.min(1, x));
const ease = x => { x = clamp01(x); return x * x * (3 - 2 * x); };
const lerp = (a, b, u) => a + (b - a) * u;
// where a hand is in the world: the hand at the end of the forearm (it follows the elbow), a little in front of it
const handPoint = arm => arm.userData.tip ? arm.userData.tip.localToWorld(new THREE.Vector3(0, 0, 0.12))
  : arm.localToWorld(new THREE.Vector3(0, arm.userData.handY || -0.6, 0.12));
// the way a vehicle people get into faces: down the road (away from the camera), or towards its own side
export const rideYaw = p => p.seat_thing ? 0 : p.away ? Math.PI / 2 : (p.side || 1) > 0 ? 0 : Math.PI;
const VEHICLES = new Set(["car", "bicycle", "auto", "bus", "tractor", "cart", "scooter"]);
// the height a thing put on these rests at, for the ones built before `rim` (the seat, the stew, the lid)
const SURFACE = { pot: 0.6, box: 0.7, treasure: 0.55, bench: 0.44, chair: 0.48, stool: 0.5, sofa: 0.44, charpai: 0.45, log: 0.42 };
// how big a thing is in a hand (its longest side, in set units; a character is about 2 tall, a hand about 0.25).
// Things are built at the size they stand on the ground in a scene; held like that a ball was as big as the head of
// the boy holding it (3 December). In a hand a thing is this size, and it grows or shrinks back as it is picked up,
// put down or given. Anything not named here is held at most 0.42 (as a character's own thing in the hand, parts.js).
export const HELD = {
  ball: 0.2, football: 0.3, apple: 0.18, orange: 0.18, mango: 0.2, egg: 0.14, coin: 0.09, marble: 0.07, key: 0.18,
  ring: 0.09, phone: 0.24, letter: 0.3, book: 0.4, cup: 0.18, tea: 0.18, glass: 0.2, bottle: 0.34, kettle: 0.4,
  pot: 0.45, lantern: 0.42, lamp: 0.3, candle: 0.28, flower: 0.32, banana: 0.24, sweet: 0.12, laddoo: 0.12,
  icecream: 0.28, ice_cream: 0.28, bat: 1.0, stick: 1.05, umbrella: 1.0, kite: 0.6, bag: 0.5, box: 0.42, gift: 0.4,
  cake: 0.42, torch: 0.32, sword: 0.95, wand: 0.45, map: 0.42, camera: 0.26, watch: 0.12, pen: 0.2, pencil: 0.2,
  bread: 0.26, roti: 0.26, carrot: 0.26, chocolate: 0.2, toy: 0.3, doll: 0.38, trophy: 0.45, cap: 0.3, hat: 0.34,
  feather: 0.3, shell: 0.16, stone: 0.16, leaf: 0.22, basket: 0.5, bucket: 0.45, net: 0.8, rope: 0.5, brush: 0.3,
};
export function heldSize(name, size) {
  const n = String(name || "").toLowerCase();
  const k = HELD[n] ?? HELD[n.split(/[\s_]+/).pop()] ?? HELD[n.split(/[\s_]+/)[0]];
  return k ?? Math.min(size || 0.5, 0.42);
}
const ROLLS = new Set(["ball", "coconut", "apple", "orange", "mango", "coin", "egg", "melon", "watermelon", "pumpkin", "football", "marble", "orb"]);
const backOut = x => { x = clamp01(x); const c = 1.9; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2); };
const bounceOut = x => { x = clamp01(x); const n = 7.5625, d = 2.75;
  if (x < 1 / d) return n * x * x; if (x < 2 / d) return n * (x -= 1.5 / d) * x + 0.75;
  if (x < 2.5 / d) return n * (x -= 2.25 / d) * x + 0.9375; return n * (x -= 2.625 / d) * x + 0.984375; };
function rng(seed) { let s = (seed >>> 0) % 2147483646 + 1; return () => (s = (s * 16807) % 2147483647) / 2147483647; }
const M = (c, r = 0.55, extra = {}) => new THREE.MeshStandardMaterial({ color: c, roughness: r, ...extra });
const B = (c, extra = {}) => new THREE.MeshBasicMaterial({ color: c, ...extra });
function mesh(geo, m, x = 0, y = 0, z = 0) { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = true; return o; }
const grp = (...o) => { const g = new THREE.Group(); o.forEach(x => g.add(x)); return g; };

// ====================================================================== the things (about 1 unit tall)
export const PROPS = {
  car() {
    const body = mesh(new THREE.BoxGeometry(2.2, 0.6, 1.1), M(0xe74c3c, 0.35), 0, 0.6, 0);
    const glass = mesh(new THREE.BoxGeometry(1.1, 0.46, 0.92), M(0x9fd3ff, 0.12, { metalness: 0.3, transparent: true, opacity: 0.35, depthWrite: false }), -0.15, 1.12, 0);
    glass.castShadow = false;
    const roof = mesh(new THREE.BoxGeometry(1.22, 0.09, 1.0), M(0xe74c3c, 0.35), -0.15, 1.38, 0);
    const pillar = mesh(new THREE.BoxGeometry(0.08, 0.46, 0.94), M(0xe74c3c, 0.35), -0.15, 1.12, 0);
    const bumper = mesh(new THREE.BoxGeometry(0.12, 0.16, 1.12), M(0xd0d0d0, 0.3, { metalness: 0.5 }), 1.12, 0.42, 0);
    const g = grp(body, glass, roof, pillar, bumper), wheels = [];
    for (const [x, z] of [[-0.7, 0.56], [0.7, 0.56], [-0.7, -0.56], [0.7, -0.56]]) {
      const w = mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.22, 18), M(0x222222, 0.8), x, 0.3, z); w.rotation.x = Math.PI / 2; g.add(w); wheels.push(w);
      w.add(mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.24, 12), M(0xd0d0d0, 0.3, { metalness: 0.6 })));   // hubcap
    }
    for (const z of [0.3, -0.3]) g.add(mesh(new THREE.SphereGeometry(0.09, 10, 8), B(0xfff2a0), 1.11, 0.68, z));
    return { g, size: 1.5, wheels };
  },
  bicycle() {
    const g = new THREE.Group(), wheels = [];
    for (const x of [-0.6, 0.6]) { const w = mesh(new THREE.TorusGeometry(0.38, 0.05, 8, 24), M(0x222222, 0.7), x, 0.4, 0); g.add(w); wheels.push(w); }
    const bar = (a, b) => { const v = new THREE.Vector3().subVectors(b, a), m = mesh(new THREE.CylinderGeometry(0.04, 0.04, v.length(), 8), M(0x2f7fe0, 0.4));
      m.position.copy(a).add(b).multiplyScalar(0.5); m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.normalize()); g.add(m); };
    const P = (x, y) => new THREE.Vector3(x, y, 0);
    bar(P(-0.6, 0.4), P(0, 0.45)); bar(P(0, 0.45), P(0.45, 0.95)); bar(P(-0.6, 0.4), P(-0.25, 0.95)); bar(P(-0.25, 0.95), P(0.45, 0.95)); bar(P(0.6, 0.4), P(0.45, 0.95));
    g.add(mesh(new THREE.BoxGeometry(0.3, 0.06, 0.15), M(0x222222), -0.25, 1.0, 0));
    return { g, size: 1.1, wheels };
  },
  // things to sit on (about 1 unit long; the seat along x, the back at -z)
  bench() {
    const g = new THREE.Group(), wood = M(0x9a6a3a, 0.75), iron = M(0x3a3d44, 0.5, { metalness: 0.4 });
    for (let k = 0; k < 3; k++) g.add(mesh(new THREE.BoxGeometry(1.4, 0.04, 0.11), wood, 0, 0.42, -0.13 + k * 0.13));
    for (let k = 0; k < 2; k++) g.add(mesh(new THREE.BoxGeometry(1.4, 0.1, 0.035), wood, 0, 0.62 + k * 0.14, -0.24).rotateX(-0.15));
    for (const x of [-0.6, 0.6]) { g.add(mesh(new THREE.BoxGeometry(0.06, 0.42, 0.34), iron, x, 0.21, 0)); g.add(mesh(new THREE.BoxGeometry(0.05, 0.5, 0.05), iron, x, 0.65, -0.24)); }
    return { g, size: 1.4 };
  },
  chair() {
    const g = new THREE.Group(), wood = M(0x8a5a2b, 0.7);
    g.add(mesh(new THREE.BoxGeometry(0.5, 0.06, 0.5), wood, 0, 0.45, 0));
    g.add(mesh(new THREE.BoxGeometry(0.5, 0.5, 0.05), wood, 0, 0.72, -0.23));
    for (const [x, z] of [[-0.22, -0.22], [0.22, -0.22], [-0.22, 0.22], [0.22, 0.22]]) g.add(mesh(new THREE.BoxGeometry(0.05, 0.45, 0.05), wood, x, 0.22, z));
    return { g, size: 0.95 };
  },
  sofa() {
    const g = new THREE.Group(), cloth = M(0x2f7fe0, 0.85), cush = M(0x5aa0f0, 0.9);
    g.add(mesh(new THREE.BoxGeometry(1.5, 0.28, 0.62), cloth, 0, 0.2, 0));
    for (const x of [-0.37, 0.37]) g.add(mesh(new THREE.BoxGeometry(0.7, 0.1, 0.56), cush, x, 0.39, 0.02));
    g.add(mesh(new THREE.BoxGeometry(1.5, 0.45, 0.16), cloth, 0, 0.55, -0.24));
    for (const x of [-0.8, 0.8]) g.add(mesh(new THREE.BoxGeometry(0.14, 0.4, 0.62), cloth, x, 0.38, 0));
    return { g, size: 1.6 };
  },
  stool() {
    const g = new THREE.Group(), cane = M(0xc9a46f, 0.85);
    g.add(mesh(new THREE.CylinderGeometry(0.24, 0.2, 0.46, 14), cane, 0, 0.23, 0));
    g.add(mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.05, 16), M(0xb08a5a, 0.8), 0, 0.48, 0));
    return { g, size: 0.55 };
  },
  log() {
    const g = new THREE.Group();
    g.add(mesh(new THREE.CylinderGeometry(0.2, 0.22, 1.5, 14), M(0x7a4b28, 0.9), 0, 0.2, 0).rotateZ(Math.PI / 2));
    for (const x of [-0.76, 0.76]) g.add(mesh(new THREE.CylinderGeometry(0.17, 0.17, 0.02, 14), M(0xc9a46f, 0.9), x, 0.2, 0).rotateZ(Math.PI / 2));
    return { g, size: 1.5 };
  },
  charpai() {   // a woven cot on four legs
    const g = new THREE.Group(), wood = M(0x8a5a2b, 0.75);
    g.add(mesh(new THREE.BoxGeometry(1.6, 0.05, 0.85), M(0xe2c48a, 0.95), 0, 0.42, 0));   // the woven top
    for (const z of [-0.42, 0.42]) g.add(mesh(new THREE.BoxGeometry(1.7, 0.07, 0.07), wood, 0, 0.42, z));
    for (const x of [-0.82, 0.82]) g.add(mesh(new THREE.BoxGeometry(0.07, 0.07, 0.9), wood, x, 0.42, 0));
    for (const [x, z] of [[-0.8, -0.4], [0.8, -0.4], [-0.8, 0.4], [0.8, 0.4]]) g.add(mesh(new THREE.CylinderGeometry(0.05, 0.04, 0.42, 8), wood, x, 0.21, z));
    return { g, size: 1.7 };
  },
  // things that hold other things (studio/anim3d/story.py CONTAINERS); `rim` is the height a thing sits at
  basket() {   // a woven basket with a handle
    const g = new THREE.Group(), cane = M(0xc89b5a, 0.9), dark = M(0x9a6f38, 0.9);
    g.add(mesh(new THREE.CylinderGeometry(0.36, 0.26, 0.36, 18, 1, true), cane, 0, 0.18, 0));
    g.add(mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.03, 18), dark, 0, 0.015, 0));
    for (let k = 0; k < 3; k++) g.add(mesh(new THREE.TorusGeometry(0.27 + k * 0.045, 0.012, 6, 24), dark, 0, 0.06 + k * 0.12, 0).rotateX(Math.PI / 2));
    g.add(mesh(new THREE.TorusGeometry(0.36, 0.025, 8, 24), dark, 0, 0.36, 0).rotateX(Math.PI / 2));
    g.add(mesh(new THREE.TorusGeometry(0.3, 0.025, 8, 20, Math.PI), dark, 0, 0.36, 0));   // the handle
    g.children.forEach(o => { if (o.material) o.material.side = THREE.DoubleSide; });
    return { g, size: 0.8, rim: 0.3 };
  },
  table() {   // a wooden table on four legs
    const g = new THREE.Group(), wood = M(0x9a6a3a, 0.7);
    g.add(mesh(new THREE.BoxGeometry(1.3, 0.07, 0.8), wood, 0, 0.76, 0));
    for (const [x, z] of [[-0.58, -0.33], [0.58, -0.33], [-0.58, 0.33], [0.58, 0.33]]) g.add(mesh(new THREE.BoxGeometry(0.07, 0.74, 0.07), M(0x7a4b28, 0.75), x, 0.37, z));
    return { g, size: 1.35, rim: 0.8 };
  },
  plate() {   // a steel thali on a little stand, so it shows
    const g = new THREE.Group(), steel = M(0xcfd3da, 0.3, { metalness: 0.7 });
    g.add(mesh(new THREE.CylinderGeometry(0.42, 0.36, 0.05, 28), steel, 0, 0.32, 0));
    g.add(mesh(new THREE.TorusGeometry(0.42, 0.02, 6, 28), steel, 0, 0.345, 0).rotateX(Math.PI / 2));
    g.add(mesh(new THREE.CylinderGeometry(0.08, 0.16, 0.3, 12), M(0x8a5a2b, 0.75), 0, 0.15, 0));
    return { g, size: 0.85, rim: 0.36 };
  },
  bag() {   // a cloth jhola with a strap
    const g = new THREE.Group(), cloth = M(0x2f9e6e, 0.9);
    g.add(mesh(new THREE.BoxGeometry(0.6, 0.55, 0.22), cloth, 0, 0.28, 0));
    g.add(mesh(new THREE.BoxGeometry(0.6, 0.06, 0.24), M(0xf2c14e, 0.85), 0, 0.42, 0));
    g.add(mesh(new THREE.TorusGeometry(0.24, 0.025, 6, 20, Math.PI), cloth, 0, 0.55, 0));
    return { g, size: 0.75, rim: 0.5 };
  },
  // a cooking pot on three stones, a small fire under it
  pot() {
    const g = new THREE.Group();
    for (let k = 0; k < 3; k++) g.add(mesh(new THREE.BoxGeometry(0.18, 0.16, 0.18), M(0x8a8478, 0.9), Math.cos(k * 2.1) * 0.3, 0.08, Math.sin(k * 2.1) * 0.3));
    g.add(mesh(new THREE.ConeGeometry(0.16, 0.32, 8), B(0xffa62b), 0, 0.2, 0));
    g.add(mesh(new THREE.CylinderGeometry(0.4, 0.32, 0.4, 20), M(0x55555e, 0.45, { metalness: 0.5 }), 0, 0.42, 0));
    g.add(mesh(new THREE.TorusGeometry(0.4, 0.035, 8, 24), M(0x77777f, 0.4, { metalness: 0.6 }), 0, 0.62, 0).rotateX(Math.PI / 2));
    g.add(mesh(new THREE.CylinderGeometry(0.37, 0.37, 0.02, 20), M(0xd9a441, 0.6), 0, 0.58, 0));   // what is cooking
    g.add(mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.7, 6), M(0x8a5a2b), 0.12, 0.8, 0).rotateZ(-0.35));   // the spoon
    return { g, size: 0.9, flames: [g.children[3]] };
  },
  // a cricket bat
  bat() {
    const g = new THREE.Group();
    g.add(mesh(new THREE.CylinderGeometry(0.04, 0.045, 0.34, 8), M(0x222222, 0.7), 0, 0.85, 0));   // the grip
    g.add(mesh(new THREE.BoxGeometry(0.2, 0.68, 0.06), M(0xe2c48a, 0.6), 0, 0.34, 0));            // the blade
    return { g, size: 1.0 };
  },
  // an auto-rickshaw: green below, yellow above, black canopy, open sides, three wheels
  auto() {
    const g = new THREE.Group(), wheels = [];
    g.add(mesh(new THREE.BoxGeometry(1.7, 0.14, 1.0), M(0x2f8a3a, 0.5), -0.05, 0.38, 0));        // the floor
    g.add(mesh(new THREE.BoxGeometry(0.4, 0.45, 0.6), M(0x2f8a3a, 0.5), 0.72, 0.6, 0));           // the driver's front (low: the driver shows)
    g.add(mesh(new THREE.BoxGeometry(0.06, 0.5, 0.56), M(0x9fd3ff, 0.1, { transparent: true, opacity: 0.35 }), 0.88, 1.35, 0));   // windscreen
    g.add(mesh(new THREE.BoxGeometry(0.75, 0.5, 1.0), M(0xf2c12e, 0.5), -0.5, 0.7, 0));          // the back seat's box
    const roof = mesh(new THREE.BoxGeometry(1.75, 0.08, 1.08), M(0x1f1f1f, 0.6), -0.02, 1.62, 0); g.add(roof);
    for (const [x, z] of [[0.82, 0.48], [0.82, -0.48], [-0.85, 0.48], [-0.85, -0.48]]) g.add(mesh(new THREE.CylinderGeometry(0.035, 0.035, 1.24, 6), M(0x1f1f1f), x, 1.0, z));
    for (const [x, z] of [[0.75, 0], [-0.55, 0.52], [-0.55, -0.52]]) { const w = mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.14, 16), M(0x222222, 0.8), x, 0.24, z); w.rotation.x = Math.PI / 2; g.add(w); wheels.push(w); }
    g.add(mesh(new THREE.SphereGeometry(0.07, 8, 6), B(0xfff2a0), 0.9, 0.85, 0));
    return { g, size: 1.7, wheels };
  },
  // a bus with big windows (see-through: who sits inside shows)
  bus() {
    const g = new THREE.Group(), wheels = [];
    g.add(mesh(new THREE.BoxGeometry(4.4, 0.75, 1.3), M(0xd8343c, 0.5), 0, 0.68, 0));            // below the windows
    g.add(mesh(new THREE.BoxGeometry(4.36, 0.6, 1.26), M(0x9fd3ff, 0.1, { transparent: true, opacity: 0.3, depthWrite: false }), 0, 1.35, 0));
    for (let k = 0; k < 6; k++) g.add(mesh(new THREE.BoxGeometry(0.08, 0.6, 1.28), M(0xf2f2f2, 0.5), -2.1 + k * 0.84, 1.35, 0));
    g.add(mesh(new THREE.BoxGeometry(4.44, 0.18, 1.34), M(0xf2f2f2, 0.5), 0, 1.74, 0));            // the roof
    g.add(mesh(new THREE.BoxGeometry(4.42, 0.12, 1.32), M(0xf2c12e, 0.5), 0, 0.98, 0));            // the stripe
    for (const x of [-1.4, 1.4]) for (const z of [0.66, -0.66]) { const w = mesh(new THREE.CylinderGeometry(0.3, 0.3, 0.2, 16), M(0x222222, 0.8), x, 0.3, z); w.rotation.x = Math.PI / 2; g.add(w); wheels.push(w); }
    for (const z of [0.4, -0.4]) g.add(mesh(new THREE.SphereGeometry(0.08, 8, 6), B(0xfff2a0), 2.21, 0.62, z));
    return { g, size: 4.4, wheels };
  },
  // a scooter (or a motorbike)
  scooter() {
    const g = new THREE.Group(), wheels = [];
    for (const x of [-0.5, 0.5]) { const w = mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.12, 16), M(0x222222, 0.8), x, 0.22, 0); w.rotation.x = Math.PI / 2; g.add(w); wheels.push(w); }
    g.add(mesh(new THREE.BoxGeometry(0.9, 0.12, 0.34), M(0x2f7fe0, 0.4), -0.05, 0.32, 0));           // the footboard
    g.add(mesh(new THREE.BoxGeometry(0.5, 0.3, 0.38), M(0x2f7fe0, 0.4), -0.3, 0.5, 0));             // under the seat
    g.add(mesh(new THREE.BoxGeometry(0.55, 0.08, 0.3), M(0x222222, 0.6), -0.3, 0.68, 0));           // the seat
    const neck = mesh(new THREE.BoxGeometry(0.12, 0.7, 0.22), M(0x2f7fe0, 0.4), 0.42, 0.65, 0); neck.rotation.z = -0.25; g.add(neck);
    g.add(mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.6, 6), M(0x333333), 0.5, 1.0, 0).rotateX(Math.PI / 2));   // handlebar
    g.add(mesh(new THREE.SphereGeometry(0.07, 8, 6), B(0xfff2a0), 0.56, 0.86, 0));
    return { g, size: 1.2, wheels };
  },
  // a tractor: big back wheels, small front ones, an open seat
  tractor() {
    const g = new THREE.Group(), wheels = [];
    g.add(mesh(new THREE.BoxGeometry(1.0, 0.45, 0.55), M(0xd8343c, 0.5), 0.45, 0.62, 0));             // the bonnet
    g.add(mesh(new THREE.BoxGeometry(0.6, 0.25, 0.7), M(0xd8343c, 0.5), -0.3, 0.55, 0));              // under the seat
    g.add(mesh(new THREE.BoxGeometry(0.34, 0.08, 0.36), M(0x222222, 0.6), -0.32, 0.78, 0));           // the seat
    g.add(mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.5, 6), M(0x333333), 0.85, 1.05, 0.12));       // the exhaust
    for (const z of [0.5, -0.5]) { const w = mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.26, 18), M(0x222222, 0.8), -0.35, 0.42, z); w.rotation.x = Math.PI / 2; g.add(w); wheels.push(w); }
    for (const z of [0.36, -0.36]) { const w = mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.16, 14), M(0x222222, 0.8), 0.7, 0.22, z); w.rotation.x = Math.PI / 2; g.add(w); wheels.push(w); }
    return { g, size: 1.6, wheels };
  },
  // a bullock cart: two big wooden wheels, a platform, and the bullock in front
  cart() {
    const g = new THREE.Group(), wheels = [];
    g.add(mesh(new THREE.BoxGeometry(1.5, 0.1, 1.05), M(0x9a6a3a, 0.8), -0.3, 0.72, 0));
    for (const z of [0.52, -0.52]) g.add(mesh(new THREE.BoxGeometry(1.5, 0.22, 0.05), M(0x7a4b28, 0.8), -0.3, 0.86, z));   // its sides
    for (const z of [0.6, -0.6]) { const w = mesh(new THREE.CylinderGeometry(0.55, 0.55, 0.08, 14), M(0x6e4224, 0.85), -0.3, 0.55, z); w.rotation.x = Math.PI / 2; g.add(w); wheels.push(w); }
    for (const z of [0.2, -0.2]) g.add(mesh(new THREE.BoxGeometry(1.2, 0.06, 0.06), M(0x7a4b28), 0.9, 0.7, z));   // the shafts
    const ox = new THREE.Group(); ox.position.set(1.65, 0, 0); g.add(ox);
    ox.add(mesh(new THREE.CapsuleGeometry(0.28, 0.6, 4, 10), M(0xf0ece2, 0.8), 0, 0.85, 0).rotateZ(Math.PI / 2));
    ox.add(mesh(new THREE.SphereGeometry(0.2, 12, 10), M(0xf0ece2, 0.8), 0.55, 1.0, 0));
    for (const z of [0.12, -0.12]) ox.add(mesh(new THREE.ConeGeometry(0.04, 0.22, 6), M(0x3a2a1c), 0.55, 1.25, z));
    for (const [x, z] of [[0.3, 0.15], [0.3, -0.15], [-0.3, 0.15], [-0.3, -0.15]]) ox.add(mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.6, 6), M(0xf0ece2, 0.8), x, 0.3, z));
    return { g, size: 2.6, wheels, ox };
  },
  // (a play ball for our characters' size: it was 70 cm across, a beach ball beside the children, and filled the
  // screen when the camera cut in on it; 2 December)
  ball() { const g = grp(mesh(new THREE.SphereGeometry(0.17, 24, 16), M(0xffffff, 0.4), 0, 0.17, 0),
      mesh(new THREE.TorusGeometry(0.17, 0.028, 8, 28), M(0xe74c3c, 0.4), 0, 0.17, 0)); return { g, size: 0.34 }; },
  cake() {
    const g = grp(mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.45, 28), M(0xf6a5c0, 0.5), 0, 0.225, 0),
      mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.32, 28), M(0xfff3e0, 0.5), 0, 0.61, 0),
      mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.3, 8), M(0x5aa8f0), 0, 0.92, 0),
      mesh(new THREE.ConeGeometry(0.05, 0.12, 8), B(0xffb02e), 0, 1.13, 0));
    for (let k = 0; k < 8; k++) g.add(mesh(new THREE.SphereGeometry(0.06, 8, 6), M(0xe74c3c, 0.4), Math.cos(k * 0.785) * 0.42, 0.79, Math.sin(k * 0.785) * 0.42));
    return { g, size: 1.2, flame: true };
  },
  gift() { return { g: grp(mesh(new THREE.BoxGeometry(0.75, 0.65, 0.75), M(0x8e5bd9, 0.5), 0, 0.33, 0),
      mesh(new THREE.BoxGeometry(0.78, 0.67, 0.14), M(0xffd23f, 0.4), 0, 0.33, 0), mesh(new THREE.BoxGeometry(0.14, 0.67, 0.78), M(0xffd23f, 0.4), 0, 0.33, 0),
      mesh(new THREE.TorusGeometry(0.13, 0.05, 8, 16), M(0xffd23f, 0.4), -0.1, 0.72, 0), mesh(new THREE.TorusGeometry(0.13, 0.05, 8, 16), M(0xffd23f, 0.4), 0.1, 0.72, 0)), size: 0.9 }; },
  box() { return { g: grp(mesh(new THREE.BoxGeometry(0.85, 0.7, 0.85), M(0xb07a4a, 0.8), 0, 0.35, 0),
      mesh(new THREE.BoxGeometry(0.87, 0.08, 0.2), M(0x7a4b28, 0.8), 0, 0.5, 0)), size: 0.8 }; },
  treasure() {
    const g = grp(mesh(new THREE.BoxGeometry(1.1, 0.6, 0.7), M(0x8a5a2b, 0.7), 0, 0.3, 0),
      mesh(new THREE.BoxGeometry(1.14, 0.1, 0.74), M(0xf2c14e, 0.3, { metalness: 0.6 }), 0, 0.45, 0));
    const lid = mesh(new THREE.CylinderGeometry(0.35, 0.35, 1.1, 16, 1, false, 0, Math.PI), M(0x8a5a2b, 0.7), 0, 0.6, 0); lid.rotation.z = Math.PI / 2; lid.rotation.y = Math.PI / 2; g.add(lid);
    for (let k = 0; k < 6; k++) g.add(mesh(new THREE.SphereGeometry(0.09, 8, 6), B(0xffe066), -0.35 + k * 0.14, 0.66, 0.15 * Math.sin(k)));
    const l = new THREE.PointLight(0xffd36b, 2.5, 4); l.position.set(0, 1.0, 0.4); g.add(l);
    return { g, size: 1.0 };
  },
  book() { return { g: grp(mesh(new THREE.BoxGeometry(0.75, 0.14, 0.95), M(0xc0392b, 0.6), 0, 0.07, 0), mesh(new THREE.BoxGeometry(0.7, 0.12, 0.88), M(0xfdf6e3, 0.8), 0.03, 0.07, 0)), size: 0.6 }; },
  letter() { const g = grp(mesh(new THREE.BoxGeometry(0.7, 0.03, 0.46), M(0xfdf6e3, 0.8), 0, 0.03, 0), mesh(new THREE.CylinderGeometry(0.07, 0.07, 0.04, 14), M(0xc0392b), 0, 0.05, 0)); return { g, size: 0.5 }; },
  map() {
    const p = mesh(new THREE.BoxGeometry(1.1, 0.02, 0.8), M(0xf0deb0, 0.9), 0, 0.03, 0);
    const g = grp(p); for (const x of [-0.55, 0.55]) { const r = mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.82, 10), M(0xd9c08a), x, 0.06, 0); r.rotation.x = Math.PI / 2; g.add(r); }
    for (const a of [0.7, -0.7]) { const x = mesh(new THREE.BoxGeometry(0.22, 0.01, 0.04), B(0xc0392b), 0.2, 0.05, 0.1); x.rotation.y = a; g.add(x); }
    return { g, size: 0.6 };
  },
  key() { const m = M(0xf2c14e, 0.25, { metalness: 0.7 }); const ring = mesh(new THREE.TorusGeometry(0.18, 0.05, 8, 20), m, -0.35, 0.05, 0); ring.rotation.x = Math.PI / 2;
    return { g: grp(ring, mesh(new THREE.BoxGeometry(0.6, 0.06, 0.08), m, 0.08, 0.05, 0), mesh(new THREE.BoxGeometry(0.06, 0.06, 0.16), m, 0.3, 0.05, 0.08), mesh(new THREE.BoxGeometry(0.06, 0.06, 0.12), m, 0.18, 0.05, 0.06)), size: 0.5 }; },
  phone() { return { g: grp(mesh(new THREE.BoxGeometry(0.36, 0.72, 0.06), M(0x222222, 0.3), 0, 0.36, 0), mesh(new THREE.PlaneGeometry(0.31, 0.6), B(0x5ac8fa), 0, 0.37, 0.031)), size: 0.8 }; },
  clock() {
    const face = mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.14, 32), M(0xfdf6e3, 0.6), 0, 0.5, 0); face.rotation.x = Math.PI / 2;
    const rim = mesh(new THREE.TorusGeometry(0.42, 0.05, 8, 32), M(0xe74c3c, 0.4), 0, 0.5, 0);
    const h1 = mesh(new THREE.BoxGeometry(0.04, 0.26, 0.02), B(0x222222), 0, 0.6, 0.08), h2 = mesh(new THREE.BoxGeometry(0.2, 0.04, 0.02), B(0x222222), 0.08, 0.5, 0.08);
    return { g: grp(face, rim, h1, h2, mesh(new THREE.SphereGeometry(0.12, 12, 8), M(0xe74c3c), -0.3, 0.92, 0), mesh(new THREE.SphereGeometry(0.12, 12, 8), M(0xe74c3c), 0.3, 0.92, 0)), size: 1.0, hand: h1 };
  },
  lantern() {
    const g = grp(mesh(new THREE.CylinderGeometry(0.28, 0.32, 0.08, 16), M(0x333333), 0, 0.04, 0), mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.5, 16, 1, true), M(0xffe9a8, 0.2, { transparent: true, opacity: 0.55 }), 0, 0.33, 0),
      mesh(new THREE.ConeGeometry(0.32, 0.22, 16), M(0x333333), 0, 0.69, 0), mesh(new THREE.TorusGeometry(0.12, 0.025, 6, 16), M(0x333333), 0, 0.86, 0), mesh(new THREE.SphereGeometry(0.11, 12, 8), B(0xffc24a), 0, 0.33, 0));
    const l = new THREE.PointLight(0xffc24a, 3, 6); l.position.y = 0.4; g.add(l); return { g, size: 0.9, light: l };
  },
  candle() { const g = grp(mesh(new THREE.CylinderGeometry(0.1, 0.1, 0.55, 14), M(0xfdf6e3, 0.6), 0, 0.27, 0), mesh(new THREE.ConeGeometry(0.06, 0.16, 10), B(0xffa62b), 0, 0.64, 0));
    const l = new THREE.PointLight(0xffa62b, 2, 4); l.position.y = 0.7; g.add(l); return { g, size: 0.7, light: l, flame: true }; },
  fire() {
    const g = new THREE.Group();
    for (let k = 0; k < 4; k++) { const log = mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.9, 8), M(0x6b4423, 0.9), 0, 0.1, 0); log.rotation.z = Math.PI / 2; log.rotation.y = k * 0.8; g.add(log); }
    const flames = [0xff5a1f, 0xff9a2e, 0xffd23f].map((c, i) => { const f = mesh(new THREE.ConeGeometry(0.32 - i * 0.08, 0.9 - i * 0.2, 12), B(c, { transparent: true, opacity: 0.9 }), 0, 0.5 - i * 0.05, 0); g.add(f); return f; });
    const l = new THREE.PointLight(0xff8a2e, 4, 8); l.position.y = 0.8; g.add(l); return { g, size: 1.0, light: l, flames };
  },
  flower() {
    const g = new THREE.Group();
    for (const [x, c] of [[-0.3, 0xf06292], [0, 0xffd23f], [0.3, 0xb57bff]]) {
      g.add(mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.7, 6), M(0x4caf50), x, 0.35, 0));
      for (let k = 0; k < 6; k++) g.add(mesh(new THREE.SphereGeometry(0.08, 8, 6), M(c, 0.5), x + Math.cos(k * 1.05) * 0.11, 0.74, Math.sin(k * 1.05) * 0.11));
      g.add(mesh(new THREE.SphereGeometry(0.06, 8, 6), M(0xff9800), x, 0.74, 0));
    }
    return { g, size: 0.8 };
  },
  apple() { return { g: grp(mesh(new THREE.SphereGeometry(0.3, 20, 14), M(0xd62828, 0.35), 0, 0.3, 0), mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.14, 6), M(0x6b4423), 0, 0.64, 0),
      mesh(new THREE.SphereGeometry(0.08, 8, 6), M(0x4caf50), 0.08, 0.66, 0)), size: 0.7 }; },
  mango() { const m = mesh(new THREE.SphereGeometry(0.3, 20, 14), M(0xffb02e, 0.4), 0, 0.3, 0); m.scale.set(1, 1.25, 0.9); return { g: grp(m), size: 0.75 }; },
  laddoo() { const g = grp(mesh(new THREE.CylinderGeometry(0.6, 0.5, 0.08, 28), M(0xc0c0c0, 0.3, { metalness: 0.6 }), 0, 0.04, 0));
    for (const [x, y, z] of [[-0.2, 0.2, 0.12], [0.2, 0.2, 0.12], [0, 0.2, -0.2], [0, 0.48, 0]]) g.add(mesh(new THREE.SphereGeometry(0.17, 14, 10), M(0xf59e0b, 0.7), x, y, z));
    return { g, size: 0.8 }; },
  honey() { const pot = mesh(new THREE.SphereGeometry(0.38, 20, 14), M(0xd98e2b, 0.5), 0, 0.38, 0); pot.scale.y = 0.9;
    return { g: grp(pot, mesh(new THREE.CylinderGeometry(0.24, 0.28, 0.16, 18), M(0xd98e2b, 0.5), 0, 0.74, 0), mesh(new THREE.CylinderGeometry(0.26, 0.26, 0.06, 18), M(0xf2c14e, 0.4), 0, 0.84, 0),
      mesh(new THREE.BoxGeometry(0.4, 0.2, 0.02), M(0xfdf6e3), 0, 0.4, 0.37)), size: 0.9 }; },
  icecream() { return { g: grp(mesh(new THREE.ConeGeometry(0.2, 0.6, 16), M(0xd9a066, 0.7), 0, 0.3, 0).rotateX(Math.PI),
      mesh(new THREE.SphereGeometry(0.22, 16, 12), M(0xf6a5c0, 0.5), 0, 0.68, 0), mesh(new THREE.SphereGeometry(0.2, 16, 12), M(0x8bd3c7, 0.5), 0, 0.92, 0)), size: 1.0 }; },
  egg() { const e = mesh(new THREE.SphereGeometry(0.25, 20, 14), M(0xfff8e7, 0.4), 0, 0.32, 0); e.scale.y = 1.3; return { g: grp(e), size: 0.7 }; },
  umbrella() { const top = mesh(new THREE.ConeGeometry(0.9, 0.45, 16), M(0xe74c3c, 0.5), 0, 1.4, 0);
    return { g: grp(top, mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.4, 8), M(0x333333), 0, 0.7, 0), mesh(new THREE.TorusGeometry(0.1, 0.03, 6, 12, Math.PI), M(0x333333), 0.1, 0.02, 0)), size: 1.6 }; },
  drum() { return { g: grp(mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.8, 24), M(0xc0392b, 0.6), 0, 0.4, 0), mesh(new THREE.CylinderGeometry(0.44, 0.44, 0.06, 24), M(0xfdf6e3, 0.7), 0, 0.81, 0),
      mesh(new THREE.CylinderGeometry(0.44, 0.44, 0.06, 24), M(0xfdf6e3, 0.7), 0, 0.02, 0)), size: 0.9 }; },
  crown() { const m = M(0xf2c14e, 0.25, { metalness: 0.8 }); const g = grp(mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.22, 24, 1, true), m, 0, 0.11, 0));
    for (let k = 0; k < 6; k++) { const a = k * 1.047; g.add(mesh(new THREE.ConeGeometry(0.09, 0.26, 8), m, Math.cos(a) * 0.4, 0.34, Math.sin(a) * 0.4)); g.add(mesh(new THREE.SphereGeometry(0.05, 8, 6), B([0xe74c3c, 0x5aa8f0, 0x4caf50][k % 3]), Math.cos(a) * 0.42, 0.11, Math.sin(a) * 0.42)); }
    return { g, size: 0.5 }; },
  kite() { const s = new THREE.Shape(); s.moveTo(0, 0.6); s.lineTo(0.42, 0); s.lineTo(0, -0.75); s.lineTo(-0.42, 0); s.lineTo(0, 0.6);
    const g = grp(mesh(new THREE.ShapeGeometry(s), M(0xff4d8d, 0.5, { side: THREE.DoubleSide }), 0, 0, 0));
    for (let k = 0; k < 5; k++) g.add(mesh(new THREE.BoxGeometry(0.12, 0.08, 0.02), M([0xffd23f, 0x5aa8f0][k % 2]), Math.sin(k) * 0.1, -0.9 - k * 0.22, 0));
    return { g, size: 1.2 }; },
  balloons() { const g = new THREE.Group();
    for (const [x, y, c] of [[-0.35, 1.6, 0xe74c3c], [0.3, 1.75, 0x5aa8f0], [0, 2.0, 0xffd23f]]) { const b = mesh(new THREE.SphereGeometry(0.32, 18, 14), M(c, 0.3), x, y, 0); b.scale.y = 1.15; g.add(b);
      const v = new THREE.Vector3(x, y - 0.35, 0), o = new THREE.Vector3(0, 0.1, 0), d = new THREE.Vector3().subVectors(v, o);
      const st = mesh(new THREE.CylinderGeometry(0.008, 0.008, d.length(), 4), M(0xffffff)); st.position.copy(v).add(o).multiplyScalar(0.5); st.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), d.normalize()); g.add(st); }
    return { g, size: 2.2 }; },
  orb() { const g = grp(mesh(new THREE.SphereGeometry(0.28, 24, 16), B(0xfff6b0), 0, 0, 0), mesh(new THREE.SphereGeometry(0.45, 24, 16), B(0xffe066, { transparent: true, opacity: 0.25 }), 0, 0, 0));
    const l = new THREE.PointLight(0xffe066, 4, 7); g.add(l); return { g, size: 0.9, light: l, glow: g.children[1] }; },
  bell() { const pts = []; for (let i = 0; i <= 10; i++) { const u = i / 10; pts.push(new THREE.Vector2(0.08 + 0.32 * u * u + 0.04 * Math.sin(u * 3), 0.7 - u * 0.65)); }
    return { g: grp(mesh(new THREE.LatheGeometry(pts, 24), M(0xf2c14e, 0.25, { metalness: 0.8, side: THREE.DoubleSide }), 0, 0, 0), mesh(new THREE.SphereGeometry(0.07, 8, 6), M(0x7a4b28), 0, 0.03, 0)), size: 0.8 }; },
  boat() { const hull = mesh(new THREE.BoxGeometry(1.6, 0.35, 0.6), M(0x8a5a2b, 0.7), 0, 0.18, 0);
    const s = new THREE.Shape(); s.moveTo(0, 0); s.lineTo(0, 1.1); s.lineTo(0.7, 0); s.lineTo(0, 0);
    return { g: grp(hull, mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.3, 6), M(0x6b4423), 0, 0.95, 0), mesh(new THREE.ShapeGeometry(s), M(0xfdf6e3, 0.7, { side: THREE.DoubleSide }), 0.03, 0.4, 0)), size: 1.4 }; },
  rocket() { const g = grp(mesh(new THREE.CylinderGeometry(0.3, 0.35, 1.4, 18), M(0xf4f4f4, 0.4), 0, 0.9, 0), mesh(new THREE.ConeGeometry(0.3, 0.6, 18), M(0xe74c3c, 0.4), 0, 1.9, 0),
      mesh(new THREE.ConeGeometry(0.22, 0.5, 12), B(0xffa62b), 0, 0.0, 0).rotateX(Math.PI));
    for (let k = 0; k < 3; k++) { const f = mesh(new THREE.BoxGeometry(0.05, 0.45, 0.4), M(0xe74c3c, 0.4), Math.cos(k * 2.1) * 0.32, 0.4, Math.sin(k * 2.1) * 0.32); f.rotation.y = -k * 2.1; g.add(f); }
    return { g, size: 2.0 }; },
  ghost() {
    const m = M(0xf4f7ff, 0.6, { transparent: true, opacity: 0.82, emissive: 0x8899cc, emissiveIntensity: 0.35 });
    const body = mesh(new THREE.CylinderGeometry(0.35, 0.6, 1.2, 20, 1, true), m, 0, 0.75, 0);
    const g = grp(mesh(new THREE.SphereGeometry(0.42, 20, 14), m, 0, 1.4, 0), body,
      mesh(new THREE.SphereGeometry(0.07, 8, 6), B(0x111111), -0.14, 1.48, 0.36), mesh(new THREE.SphereGeometry(0.07, 8, 6), B(0x111111), 0.14, 1.48, 0.36),
      mesh(new THREE.SphereGeometry(0.09, 8, 6), B(0x111111), 0, 1.25, 0.38));
    return { g, size: 1.8 };
  },
  door() {   // a wooden door in its frame; the leaf swings open on its hinge ("खुल गया")
    const wood = M(0x8a5a2b, 0.75), dark = M(0x5a3a22, 0.8);
    const leaf = new THREE.Group(); leaf.position.set(-0.55, 0, 0);
    leaf.add(mesh(new THREE.BoxGeometry(1.1, 2.1, 0.08), wood, 0.55, 1.05, 0));
    for (const y of [0.55, 1.55]) leaf.add(mesh(new THREE.BoxGeometry(0.9, 0.08, 0.1), dark, 0.55, y, 0.02));
    leaf.add(mesh(new THREE.SphereGeometry(0.06, 10, 8), M(0xd9b24a, 0.3, { metalness: 0.6 }), 0.95, 1.05, 0.08));
    const g = grp(mesh(new THREE.BoxGeometry(0.16, 2.35, 0.2), dark, -0.65, 1.17, 0), mesh(new THREE.BoxGeometry(0.16, 2.35, 0.2), dark, 0.65, 1.17, 0),
      mesh(new THREE.BoxGeometry(1.46, 0.18, 0.22), dark, 0, 2.33, 0), mesh(new THREE.PlaneGeometry(1.1, 2.1), M(0x1a1410, 1), 0, 1.05, -0.05));
    g.add(leaf);
    return { g, size: 2.4, door: leaf };
  },
  gate() {   // an iron garden gate between two posts; both halves swing open
    const iron = M(0x3a3f48, 0.5, { metalness: 0.5 }), post = M(0x9a9488, 0.85), halves = [];
    const g = grp(mesh(new THREE.BoxGeometry(0.4, 2.4, 0.4), post, -1.3, 1.2, 0), mesh(new THREE.BoxGeometry(0.4, 2.4, 0.4), post, 1.3, 1.2, 0));
    for (const s of [-1, 1]) {
      const h = new THREE.Group(); h.position.set(s * 1.1, 0, 0);
      for (let k = 0; k < 5; k++) h.add(mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.8, 6), iron, -s * (0.12 + k * 0.2), 1.0, 0));
      for (const y of [0.3, 1.8]) h.add(mesh(new THREE.BoxGeometry(1.05, 0.06, 0.06), iron, -s * 0.52, y, 0));
      g.add(h); halves.push({ h, s });
    }
    return { g, size: 2.6, gate: halves };
  },
  banana() {
    const m = M(0xf7d02c, 0.45);
    const curve = new THREE.CatmullRomCurve3([new THREE.Vector3(-0.32, 0.22, 0), new THREE.Vector3(0, 0.08, 0), new THREE.Vector3(0.32, 0.28, 0)]);
    const body = mesh(new THREE.TubeGeometry(curve, 14, 0.09, 10, false), m, 0, 0.15, 0);
    const tip = mesh(new THREE.ConeGeometry(0.04, 0.12, 8), M(0x5a3a22, 0.8), 0.35, 0.46, 0); tip.rotation.z = -0.6;
    return { g: grp(body, tip), size: 0.7 };
  },
  coconut() {
    const g = grp(mesh(new THREE.SphereGeometry(0.32, 18, 14), M(0x6b4423, 0.85), 0, 0.32, 0));
    for (const [x, y] of [[-0.08, 0.42], [0.08, 0.42], [0, 0.32]]) g.add(mesh(new THREE.SphereGeometry(0.035, 6, 6), M(0x2a180e), x, y, 0.29));
    return { g, size: 0.7 };
  },
  monkey() {
    const fur = M(0x8a5228, 0.75), face = M(0xe8be96, 0.65);
    const g = grp(mesh(new THREE.SphereGeometry(0.32, 16, 12), fur, 0, 0.48, 0),
      mesh(new THREE.SphereGeometry(0.26, 16, 12), fur, 0, 0.96, 0.04),
      mesh(new THREE.SphereGeometry(0.18, 14, 10), face, 0, 0.92, 0.18));
    for (const s of [-1, 1]) {
      g.add(mesh(new THREE.SphereGeometry(0.09, 10, 8), face, s * 0.26, 0.98, 0.02));
      g.add(mesh(new THREE.SphereGeometry(0.035, 6, 6), B(0x111111), s * 0.08, 0.98, 0.34));
      g.add(mesh(new THREE.CylinderGeometry(0.06, 0.06, 0.32, 8), fur, s * 0.14, 0.16, 0));
    }
    const tail = new THREE.CatmullRomCurve3([new THREE.Vector3(0, 0.35, -0.25), new THREE.Vector3(0, 0.75, -0.5), new THREE.Vector3(0.15, 1.05, -0.35)]);
    g.add(mesh(new THREE.TubeGeometry(tail, 12, 0.04, 8, false), fur));
    return { g, size: 1.2 };
  },
  dog() {
    const fur = M(0xc68642, 0.75), dark = M(0x3a2414, 0.6);
    const body = mesh(new THREE.CapsuleGeometry(0.24, 0.5, 6, 12), fur, 0, 0.45, 0); body.rotation.x = Math.PI / 2;
    const g = grp(body, mesh(new THREE.SphereGeometry(0.24, 16, 12), fur, 0, 0.72, 0.38),
      mesh(new THREE.SphereGeometry(0.12, 10, 8), fur, 0, 0.66, 0.58),
      mesh(new THREE.SphereGeometry(0.05, 8, 6), B(0x111111), 0, 0.7, 0.69));
    for (const s of [-1, 1]) {
      g.add(mesh(new THREE.BoxGeometry(0.07, 0.22, 0.12), dark, s * 0.2, 0.66, 0.35));
      g.add(mesh(new THREE.SphereGeometry(0.035, 6, 6), B(0x111111), s * 0.09, 0.78, 0.59));
      for (const z of [-0.22, 0.22]) g.add(mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.34, 8), fur, s * 0.14, 0.17, z));
    }
    g.add(mesh(new THREE.CylinderGeometry(0.035, 0.05, 0.3, 8), fur, 0, 0.62, -0.45).rotateX(-0.7));   // the tail (only the tail tilts)
    return { g, size: 1.0 };
  },
  cat() {
    const fur = M(0xf2a23a, 0.7);
    const body = mesh(new THREE.CapsuleGeometry(0.2, 0.42, 6, 12), fur, 0, 0.38, 0); body.rotation.x = Math.PI / 2;
    const g = grp(body, mesh(new THREE.SphereGeometry(0.21, 16, 12), fur, 0, 0.62, 0.32),
      mesh(new THREE.SphereGeometry(0.04, 6, 6), M(0xff8fa3), 0, 0.58, 0.52));
    for (const s of [-1, 1]) {
      g.add(mesh(new THREE.ConeGeometry(0.08, 0.18, 6), fur, s * 0.13, 0.84, 0.3));
      g.add(mesh(new THREE.SphereGeometry(0.035, 6, 6), B(0x2ecc71), s * 0.08, 0.66, 0.5));
      for (const z of [-0.18, 0.18]) g.add(mesh(new THREE.CylinderGeometry(0.045, 0.045, 0.28, 8), fur, s * 0.11, 0.14, z));
    }
    return { g, size: 0.85 };
  },
  elephant() {
    const sk = M(0x7c8691, 0.8);
    const body = mesh(new THREE.SphereGeometry(0.75, 18, 14), sk, 0, 1.05, 0); body.scale.set(0.9, 0.9, 1.25);
    const head = mesh(new THREE.SphereGeometry(0.52, 18, 14), sk, 0, 1.35, 0.85);
    const trunk = new THREE.CatmullRomCurve3([new THREE.Vector3(0, 1.2, 1.3), new THREE.Vector3(0, 0.75, 1.55), new THREE.Vector3(0, 0.55, 1.35)]);
    const g = grp(body, head, mesh(new THREE.TubeGeometry(trunk, 12, 0.11, 8, false), sk));
    for (const s of [-1, 1]) {
      g.add(mesh(new THREE.BoxGeometry(0.08, 0.65, 0.5), sk, s * 0.55, 1.4, 0.75));
      g.add(mesh(new THREE.ConeGeometry(0.05, 0.35, 8), M(0xfdf6e3), s * 0.2, 1.08, 1.35).rotateX(1.1));   // a tusk (only the tusk tilts)
      for (const z of [-0.45, 0.45]) g.add(mesh(new THREE.CylinderGeometry(0.16, 0.18, 0.7, 10), sk, s * 0.36, 0.35, z));
    }
    return { g, size: 2.0 };
  },
  parrot() {
    const gr = M(0x2ecc71, 0.55), g = grp(mesh(new THREE.SphereGeometry(0.22, 14, 10), gr, 0, 0.45, 0),
      mesh(new THREE.SphereGeometry(0.15, 14, 10), gr, 0, 0.72, 0.08),
      mesh(new THREE.ConeGeometry(0.06, 0.16, 8), M(0xe74c3c), 0, 0.7, 0.25).rotateX(1.3));
    for (const s of [-1, 1]) g.add(mesh(new THREE.BoxGeometry(0.32, 0.04, 0.18), M(0x27ae60), s * 0.24, 0.48, 0));
    return { g, size: 0.9 };
  },
  snake() {
    const curve = new THREE.CatmullRomCurve3([new THREE.Vector3(-0.6, 0.06, 0), new THREE.Vector3(-0.2, 0.06, 0.3), new THREE.Vector3(0.2, 0.06, -0.25), new THREE.Vector3(0.55, 0.35, 0.1)]);
    const g = grp(mesh(new THREE.TubeGeometry(curve, 24, 0.07, 10, false), M(0x3f9a3a, 0.55)),
      mesh(new THREE.SphereGeometry(0.1, 12, 8), M(0x3f9a3a, 0.55), 0.58, 0.38, 0.12),
      mesh(new THREE.SphereGeometry(0.025, 6, 6), B(0xffd23f), 0.64, 0.42, 0.06),
      mesh(new THREE.SphereGeometry(0.025, 6, 6), B(0xffd23f), 0.64, 0.42, 0.18));
    return { g, size: 0.8 };
  },
  horse() {
    const br = M(0x8a4b24, 0.65), mk = M(0x3a2010, 0.8);
    const body = mesh(new THREE.CapsuleGeometry(0.32, 0.9, 6, 12), br, 0, 0.95, 0); body.rotation.x = Math.PI / 2;
    const neck = mesh(new THREE.CylinderGeometry(0.15, 0.22, 0.65, 10), br, 0, 1.35, 0.52); neck.rotation.x = 0.45;
    const head = mesh(new THREE.BoxGeometry(0.24, 0.26, 0.52), br, 0, 1.62, 0.78); head.rotation.x = 0.35;
    const g = grp(body, neck, head, mesh(new THREE.CylinderGeometry(0.06, 0.09, 0.6, 8), mk, 0, 0.85, -0.7));
    for (const s of [-1, 1]) for (const z of [-0.4, 0.4]) g.add(mesh(new THREE.CylinderGeometry(0.07, 0.06, 0.78, 8), br, s * 0.18, 0.39, z));
    return { g, size: 1.8 };
  },
  sword() {
    const m = M(0xd8e0e8, 0.2, { metalness: 0.85 }), gd = M(0xf2c14e, 0.3, { metalness: 0.7 });
    return { g: grp(mesh(new THREE.BoxGeometry(0.1, 1.1, 0.03), m, 0, 0.85, 0),
      mesh(new THREE.ConeGeometry(0.07, 0.22, 4), m, 0, 1.5, 0),
      mesh(new THREE.BoxGeometry(0.42, 0.07, 0.09), gd, 0, 0.3, 0),
      mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.26, 8), M(0x5a3a22), 0, 0.14, 0)), size: 1.5 };
  },
  wand() {
    const g = grp(mesh(new THREE.CylinderGeometry(0.025, 0.04, 0.9, 8), M(0x6b4423, 0.6), 0, 0.45, 0),
      mesh(new THREE.OctahedronGeometry(0.14), B(0xffe066), 0, 0.96, 0));
    const l = new THREE.PointLight(0xffe066, 2, 4); l.position.y = 0.96; g.add(l);
    return { g, size: 1.0, light: l };
  },
  broom() {
    return { g: grp(mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.3, 8), M(0x8a5a2b, 0.7), 0, 0.75, 0),
      mesh(new THREE.ConeGeometry(0.22, 0.45, 12), M(0xd9b45a, 0.85), 0, 0.22, 0)), size: 1.3 };
  },
  coin() {
    const m = M(0xf2c14e, 0.2, { metalness: 0.85 }), g = new THREE.Group();
    for (const [x, y, z] of [[0, 0.04, 0], [-0.24, 0.04, 0.14], [0.22, 0.04, -0.12], [0.04, 0.12, 0.02]]) {
      g.add(mesh(new THREE.CylinderGeometry(0.18, 0.18, 0.06, 18), m, x, y, z));
    }
    return { g, size: 0.6 };
  },
  rope() {
    const m = M(0xc8a468, 0.9), g = new THREE.Group();
    for (let k = 0; k < 4; k++) { const t = mesh(new THREE.TorusGeometry(0.32 - k * 0.02, 0.045, 8, 22), m, 0, 0.05 + k * 0.07, 0); t.rotation.x = Math.PI / 2; g.add(t); }
    return { g, size: 0.7 };
  },
  stick() { return { g: grp(mesh(new THREE.CylinderGeometry(0.04, 0.055, 1.3, 10), M(0x6e4224, 0.85), 0, 0.65, 0)), size: 1.3 }; },
  jewel() {
    const g = grp(mesh(new THREE.OctahedronGeometry(0.28), M(0x5ae0ff, 0.1, { metalness: 0.3, emissive: 0x2a88cc, emissiveIntensity: 0.4 }), 0, 0.3, 0));
    const l = new THREE.PointLight(0x5ae0ff, 2.5, 4); l.position.y = 0.3; g.add(l);
    return { g, size: 0.7, light: l };
  },
  net() {
    const rim = mesh(new THREE.TorusGeometry(0.3, 0.025, 8, 20), M(0x5a3a22), 0, 1.1, 0); rim.rotation.x = Math.PI / 2;
    return { g: grp(mesh(new THREE.CylinderGeometry(0.025, 0.03, 1.1, 8), M(0x8a5a2b), 0, 0.55, 0.3), rim,
      mesh(new THREE.ConeGeometry(0.29, 0.45, 16, 1, true), M(0xffffff, 0.8, { transparent: true, opacity: 0.55, side: THREE.DoubleSide }), 0, 0.88, 0).rotateX(Math.PI)), size: 1.3 };
  },
  torch() {
    const g = grp(mesh(new THREE.CylinderGeometry(0.05, 0.04, 1.1, 10), M(0x6b4423, 0.85), 0, 0.55, 0),
      mesh(new THREE.ConeGeometry(0.14, 0.35, 10), B(0xff9a2e), 0, 1.25, 0));
    const l = new THREE.PointLight(0xff9a2e, 3.5, 7); l.position.y = 1.3; g.add(l);
    return { g, size: 1.4, light: l, flames: [g.children[1]] };
  },
  shield() {
    const s = mesh(new THREE.CylinderGeometry(0.45, 0.45, 0.08, 20), M(0xc0392b, 0.45), 0, 0.5, 0); s.rotation.x = Math.PI / 2;
    const b = mesh(new THREE.SphereGeometry(0.14, 12, 8), M(0xf2c14e, 0.25, { metalness: 0.7 }), 0, 0.5, 0.05);
    return { g: grp(s, b), size: 0.9 };
  },
  arrow() {
    const g = grp(mesh(new THREE.CylinderGeometry(0.02, 0.02, 0.9, 8), M(0x6b4423), 0, 0.45, 0),
      mesh(new THREE.ConeGeometry(0.06, 0.18, 6), M(0xc0c8d0, 0.3, { metalness: 0.7 }), 0, 0.98, 0),
      mesh(new THREE.BoxGeometry(0.14, 0.16, 0.01), M(0xe74c3c), 0, 0.1, 0));
    return { g, size: 1.0 };
  },
};


// ====================================================================== places named in a line (seen far off, or in a
// thought bubble): real size, a few units tall; "size" is about their height, for the camera
const place = (parts, size) => ({ g: grp(...parts), size });
const FAR = 1.6;   // a place seen far off is built bigger, so it stands over the roofs and trees in between
function tiers(x, y, z, w, n, c) { const o = []; for (let k = 0; k < n; k++) { const s = w * (1 - k * 0.15); o.push(mesh(new THREE.BoxGeometry(s, 0.7, s), M(c, 0.8), x, y + k * 0.66, z)); } return o; }
Object.assign(PROPS, {
  place_temple() {
    const st = 0xe8d2a8;
    return place([mesh(new THREE.BoxGeometry(4.4, 0.6, 4.4), M(st, 0.85), 0, 0.3, 0), mesh(new THREE.BoxGeometry(2.8, 2.0, 2.8), M(st, 0.85), 0, 1.6, 0),
      mesh(new THREE.BoxGeometry(0.9, 1.4, 0.1), M(0x3a2614), 0, 1.3, 1.42), ...tiers(0, 2.9, 0, 2.4, 6, st),
      mesh(new THREE.SphereGeometry(0.22, 12, 8), M(0xf2c14e, 0.3, { metalness: 0.6 }), 0, 6.9, 0),
      mesh(new THREE.PlaneGeometry(0.8, 0.45), M(0xff8a1f, 0.7, { side: THREE.DoubleSide }), 0.4, 7.6, 0),
      mesh(new THREE.CylinderGeometry(0.03, 0.03, 1.2, 6), M(0x5a3a22), 0, 7.4, 0)], 7);
  },
  place_haveli() {
    const wall = 0xe8a86a, trim = 0xb0502a, parts = [mesh(new THREE.BoxGeometry(8, 5, 3), M(wall, 0.85), 0, 2.5, 0),
      mesh(new THREE.BoxGeometry(8.4, 0.3, 3.4), M(trim, 0.8), 0, 5.1, 0)];
    for (const x of [-2.6, 0, 2.6]) {
      parts.push(mesh(new THREE.BoxGeometry(1.1, 1.8, 0.1), M(0x5a3a22), x, 0.9, 1.52));
      parts.push(mesh(new THREE.BoxGeometry(1.4, 0.9, 0.6), M(trim, 0.8), x, 3.6, 1.6));
    }
    for (let k = -3; k <= 3; k++) parts.push(mesh(new THREE.BoxGeometry(0.6, 0.6, 0.6), M(wall, 0.85), k * 1.2, 5.55, 1.4));
    return place(parts, 6);
  },
  place_palace() {
    const sand = 0xe8b878, parts = [mesh(new THREE.BoxGeometry(10, 5, 2), M(sand, 0.85), 0, 2.5, 0)];
    for (const x of [-5, 5]) { parts.push(mesh(new THREE.CylinderGeometry(1.1, 1.2, 7.5, 14), M(sand, 0.85), x, 3.75, 0));
      parts.push(mesh(new THREE.SphereGeometry(1.2, 14, 10, 0, Math.PI * 2, 0, Math.PI / 2), M(0xf3e3c3, 0.6), x, 7.5, 0)); }
    parts.push(mesh(new THREE.SphereGeometry(1.8, 16, 10, 0, Math.PI * 2, 0, Math.PI / 2), M(0xf3e3c3, 0.6), 0, 5, 0));
    parts.push(mesh(new THREE.BoxGeometry(1.6, 2.4, 0.1), M(0x3a2614), 0, 1.2, 1.02));
    return place(parts, 8);
  },
  place_castle() {
    const st = 0x9a9a98, parts = [mesh(new THREE.BoxGeometry(10, 5.5, 2), M(st, 0.9), 0, 2.75, 0)];
    for (let k = -4; k <= 4; k++) parts.push(mesh(new THREE.BoxGeometry(0.7, 0.7, 2.1), M(st, 0.9), k * 1.1, 5.85, 0));
    for (const x of [-5.5, 5.5]) { parts.push(mesh(new THREE.CylinderGeometry(1.3, 1.4, 8, 14), M(st, 0.9), x, 4, 0));
      parts.push(mesh(new THREE.ConeGeometry(1.7, 2.6, 14), M(0x3a4a8a, 0.7), x, 9.3, 0)); }
    parts.push(mesh(new THREE.BoxGeometry(1.8, 2.6, 0.1), M(0x4a3020), 0, 1.3, 1.02));
    return place(parts, 9);
  },
  place_mountain() {
    const parts = [];
    for (const [x, h, r] of [[0, 18, 11], [-12, 13, 8], [11, 14, 9]]) {
      parts.push(mesh(new THREE.ConeGeometry(r, h, 7), M(0x7a8a6a, 0.95), x, h / 2, 0));
      parts.push(mesh(new THREE.ConeGeometry(r * 0.32, h * 0.3, 7), M(0xf4f6fa, 0.8), x, h * 0.86, 0));
    }
    return place(parts, 18);
  },
  place_river() { return place([mesh(new THREE.CylinderGeometry(1.6, 1.6, 0.1, 24), M(0x3f8fd0, 0.2, { metalness: 0.2 }), 0, 0.05, 0),
    mesh(new THREE.TorusGeometry(0.8, 0.04, 6, 24), B(0xd9f0ff), 0, 0.12, 0), mesh(new THREE.TorusGeometry(1.3, 0.04, 6, 30), B(0xd9f0ff), 0, 0.12, 0)], 1.2); },
  place_lake() { return PROPS.place_river(); },
  place_waterfall() {
    return place([mesh(new THREE.BoxGeometry(5, 6, 2), M(0x8a7a66, 0.95), 0, 3, -0.6), mesh(new THREE.PlaneGeometry(1.8, 6), B(0xe6f6ff), 0, 3, 0.45),
      mesh(new THREE.CylinderGeometry(2.4, 2.4, 0.12, 24), M(0x3f8fd0, 0.2), 0, 0.06, 1.6)], 6);
  },
  place_school() {
    const parts = [mesh(new THREE.BoxGeometry(7, 3.2, 3), M(0xfff1c9, 0.85), 0, 1.6, 0), mesh(new THREE.BoxGeometry(7.4, 0.4, 3.4), M(0xc0582f, 0.8), 0, 3.4, 0),
      mesh(new THREE.BoxGeometry(2.6, 0.7, 0.1), M(0x2f7fe0, 0.6), 0, 2.7, 1.52), mesh(new THREE.BoxGeometry(1.1, 1.8, 0.1), M(0x5a3a22), 0, 0.9, 1.52),
      mesh(new THREE.CylinderGeometry(0.05, 0.05, 4.5, 6), M(0x9a9a9a), 4.2, 2.25, 1.6), mesh(new THREE.PlaneGeometry(1.1, 0.7), M(0xff8a1f, 0.7, { side: THREE.DoubleSide }), 4.75, 4.1, 1.6)];
    for (const x of [-2.4, 2.4]) parts.push(mesh(new THREE.BoxGeometry(1, 0.8, 0.1), M(0x9fd3ff, 0.2), x, 1.7, 1.52));
    return place(parts, 4.5);
  },
  place_hospital() {
    return place([mesh(new THREE.BoxGeometry(6, 4.4, 3), M(0xf6f8fa, 0.8), 0, 2.2, 0), mesh(new THREE.BoxGeometry(1.6, 0.45, 0.1), M(0xd8343c, 0.6), 0, 3.4, 1.52),
      mesh(new THREE.BoxGeometry(0.45, 1.6, 0.1), M(0xd8343c, 0.6), 0, 3.4, 1.53), mesh(new THREE.BoxGeometry(1.4, 1.8, 0.1), M(0x9fd3ff, 0.2), 0, 0.9, 1.52)], 5);
  },
  place_train() {
    const parts = [mesh(new THREE.BoxGeometry(2.6, 1.6, 1.4), M(0x2f5aa0, 0.6), -3.4, 1.2, 0), mesh(new THREE.CylinderGeometry(0.6, 0.6, 2, 16), M(0x2a2a2a, 0.6), -1.6, 1.1, 0),
      mesh(new THREE.CylinderGeometry(0.18, 0.24, 0.8, 10), M(0x2a2a2a, 0.6), -1.0, 2.1, 0)];
    parts[1].rotation.z = Math.PI / 2;
    for (const x of [1.4, 4.6]) { parts.push(mesh(new THREE.BoxGeometry(3, 1.6, 1.4), M(0xc0392b, 0.6), x, 1.2, 0));
      for (const dx of [-0.8, 0, 0.8]) parts.push(mesh(new THREE.BoxGeometry(0.5, 0.45, 0.05), M(0xfff1c9, 0.4), x + dx, 1.45, 0.72)); }
    for (let x = -4; x <= 5.5; x += 1.6) { const w = mesh(new THREE.CylinderGeometry(0.3, 0.3, 1.5, 12), M(0x222222, 0.8), x, 0.3, 0); w.rotation.x = Math.PI / 2; parts.push(w); }
    return place(parts, 2.6);
  },
  place_tree() {
    const parts = [mesh(new THREE.CylinderGeometry(0.45, 0.7, 4, 10), M(0x6e4224, 0.9), 0, 2, 0)];
    for (const [x, y, z, r] of [[0, 5.2, 0, 2.4], [-1.6, 4.4, 0.4, 1.7], [1.7, 4.5, -0.3, 1.8], [0.3, 6.4, 0.2, 1.6]])
      parts.push(mesh(new THREE.SphereGeometry(r, 14, 10), M(0x3f8a34, 0.85), x, y, z));
    return place(parts, 7);
  },
  place_well() {
    const parts = [mesh(new THREE.CylinderGeometry(1, 1.05, 0.9, 18, 1, true), M(0x9a8a76, 0.95, { side: THREE.DoubleSide }), 0, 0.45, 0),
      mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.05, 18), M(0x1f3550, 0.2), 0, 0.5, 0)];
    for (const x of [-0.9, 0.9]) parts.push(mesh(new THREE.BoxGeometry(0.12, 2.2, 0.12), M(0x6e4224), x, 1.1, 0));
    parts.push(mesh(new THREE.ConeGeometry(1.5, 0.8, 4), M(0xb0502a, 0.8), 0, 2.5, 0));
    return place(parts, 2.6);
  },
  place_hut() {
    return place([mesh(new THREE.CylinderGeometry(1.6, 1.7, 1.8, 16), M(0xc9a27a, 0.95), 0, 0.9, 0), mesh(new THREE.ConeGeometry(2.2, 1.8, 16), M(0xd9b45a, 0.9), 0, 2.7, 0),
      mesh(new THREE.BoxGeometry(0.7, 1.2, 0.1), M(0x5a3a22), 0, 0.6, 1.66)], 3.5);
  },
  place_tower() {
    return place([mesh(new THREE.CylinderGeometry(0.9, 1.3, 10, 12), M(0xd9c2a0, 0.85), 0, 5, 0), mesh(new THREE.CylinderGeometry(1.4, 1.4, 0.5, 12), M(0xb0502a, 0.8), 0, 10.2, 0),
      mesh(new THREE.SphereGeometry(0.9, 12, 8, 0, Math.PI * 2, 0, Math.PI / 2), M(0xf3e3c3, 0.6), 0, 10.4, 0)], 10);
  },
  place_bridge() {
    const deck = mesh(new THREE.BoxGeometry(8, 0.35, 1.6), M(0x9a8a76, 0.9), 0, 1.8, 0);
    const arch = mesh(new THREE.TorusGeometry(2.2, 0.35, 8, 20, Math.PI), M(0x9a8a76, 0.9), 0, 0, 0);
    return place([deck, arch, mesh(new THREE.BoxGeometry(8, 0.05, 3), M(0x3f8fd0, 0.2), 0, 0.03, 0)], 3);
  },
  place_cave() {
    const rock = mesh(new THREE.DodecahedronGeometry(3.2), M(0x7a7266, 0.95), 0, 2.2, 0); rock.scale.set(1.3, 0.9, 0.8);
    return place([rock, mesh(new THREE.CircleGeometry(1.1, 18), M(0x0d0b0a, 1), 0, 1.2, 2.3)], 5);
  },
});

function bubbleCloud() {   // a thought bubble: a white cloud with two small puffs leading down to the speaker
  const m = M(0xffffff, 0.9, { emissive: 0xffffff, emissiveIntensity: 0.25 });
  const g = new THREE.Group();
  for (const [x, y, r] of [[0, 0, 0.75], [-0.6, -0.05, 0.5], [0.6, -0.05, 0.5], [-0.3, 0.32, 0.5], [0.32, 0.3, 0.52]]) { const s = new THREE.Mesh(new THREE.SphereGeometry(r, 18, 12), m); s.position.set(x, y, -0.25); s.scale.z = 0.45; g.add(s); }
  // (3 December: the first puff, a round 0.16 ball, read as a white ball floating beside the cloud) three small flat
  // puffs, getting smaller, leading down to the head, flat like the cloud
  for (const [x, y, r] of [[-0.5, -0.8, 0.11], [-0.68, -1.02, 0.075], [-0.82, -1.22, 0.05]]) { const s = new THREE.Mesh(new THREE.SphereGeometry(r, 12, 8), m); s.position.set(x, y, -0.1); s.scale.z = 0.45; g.add(s); }
  return g;
}

// ====================================================================== happenings in the world and the sky
function buildFx(scene, f, R) {
  const fx = { ...f, parts: [] };
  const add = o => { scene.add(o); fx.parts.push(o); o.visible = false; return o; };
  const glowM = c => B(c, { transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false });
  // the colour the words gave ("नीली चमक": blue), in a few shades so it still sparkles; else the usual mix
  const shades = (c, own) => {
    if (c == null) return own;
    const base = new THREE.Color(c);
    return [base.getHex(), base.clone().lerp(new THREE.Color(0xffffff), 0.45).getHex(), base.clone().multiplyScalar(0.8).getHex()];
  };
  if (f.name === "falling_stars") {
    for (let i = 0; i < 26; i++) {
      const tail = new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.09, 3.2, 6), glowM(0xfff2b0)); tail.position.y = 1.6;
      const head = new THREE.Mesh(new THREE.SphereGeometry(0.2, 10, 8), glowM(0xffffff));
      const s = add(new THREE.Group()); s.add(tail, head);
      const dir = R() < 0.5 ? -1 : 1;
      s.userData = { start: f.t0 + i * 0.17 + R() * 0.2, life: 1.0 + R() * 0.5, x: (R() - 0.5) * 30, y: 15 + R() * 8, z: -16 - R() * 12, dx: dir * (5 + R() * 4), dy: -(10 + R() * 5) };
      s.rotation.z = Math.atan2(-s.userData.dx, -s.userData.dy) * -1;
    }
  } else if (f.name === "stars") {
    for (let i = 0; i < 140; i++) { const s = add(new THREE.Mesh(new THREE.SphereGeometry(0.09 + R() * 0.1, 6, 4), glowM(0xffffff))); s.position.set((R() - 0.5) * 70, 7 + R() * 26, -38 - R() * 8); s.userData = { ph: R() * 6 }; }
  } else if (f.name === "rain" || f.name === "snowfall") {
    const snow = f.name === "snowfall";
    const geo = snow ? new THREE.SphereGeometry(0.045, 6, 4) : new THREE.BoxGeometry(0.012, 0.42, 0.012);
    const m = B(snow ? 0xffffff : 0xb8d8ff, { transparent: true, opacity: snow ? 0.95 : 0.55 });
    for (let i = 0; i < (snow ? 260 : 380); i++) { const p = add(new THREE.Mesh(geo, m)); p.userData = { x: (R() - 0.5) * 26, z: -10 + R() * 18, y0: R() * 12, sp: snow ? 0.8 + R() * 0.6 : 13 + R() * 5, ph: R() * 6 }; }
  } else if (f.name === "lightning") {
    const bolt = add(new THREE.Group()), m = glowM(0xe8f0ff);
    let x = (R() - 0.5) * 16, y = 24;
    for (let k = 0; k < 7; k++) { const nx = x + (R() - 0.5) * 3, ny = y - 2.6, v = new THREE.Vector3(nx - x, ny - y, 0);
      const seg = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, v.length(), 5), m); seg.position.set((x + nx) / 2, (y + ny) / 2, -26);
      seg.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.normalize()); bolt.add(seg); x = nx; y = ny; }
    fx.flash = new THREE.AmbientLight(0xdfe8ff, 0); scene.add(fx.flash);
  } else if (f.name === "fireworks") {
    const cols = shades(f.color, [0xff4d6d, 0xffd23f, 0x5ae0ff, 0x9dff6b, 0xd78bff]);
    fx.bursts = [];
    for (let b = 0; b < 6; b++) {
      const at = { t: f.t0 + 0.2 + b * 0.75, x: (R() - 0.5) * 22, y: 11 + R() * 6, z: -24 - R() * 6, c: cols[b % cols.length] };
      const trail = add(new THREE.Mesh(new THREE.SphereGeometry(0.12, 8, 6), glowM(0xfff2b0)));
      const sparks = [];
      for (let i = 0; i < 46; i++) { const s = add(new THREE.Mesh(new THREE.SphereGeometry(0.11, 6, 4), glowM(at.c)));
        const th = R() * Math.PI * 2, ph = Math.acos(2 * R() - 1), sp = 3.5 + R() * 1.5; s.userData = { vx: Math.sin(ph) * Math.cos(th) * sp, vy: Math.cos(ph) * sp, vz: Math.sin(ph) * Math.sin(th) * sp }; sparks.push(s); }
      fx.bursts.push({ at, trail, sparks });
    }
  } else if (f.name === "rainbow") {
    [0xff3b30, 0xff9500, 0xffcc00, 0x34c759, 0x007aff, 0x5856d6].forEach((c, i) => {
      const a = add(new THREE.Mesh(new THREE.TorusGeometry(15 - i * 0.55, 0.28, 8, 60, Math.PI), B(c, { transparent: true, opacity: 0.0, depthWrite: false })));
      a.position.set(2, -1, -34);
    });
  } else if (f.name === "moon" || f.name === "sun") {
    const moon = f.name === "moon";
    const g = add(new THREE.Group());
    g.add(new THREE.Mesh(new THREE.SphereGeometry(moon ? 2.2 : 2.8, 28, 20), B(moon ? 0xfff6d5 : 0xffd23f)));
    g.add(new THREE.Mesh(new THREE.SphereGeometry(moon ? 3.4 : 4.6, 28, 20), B(moon ? 0xfff6d5 : 0xffb02e, { transparent: true, opacity: 0.18, depthWrite: false })));
    // where it is and how it moves (studio/anim3d/story.py sky_motion): rising, setting, or simply there
    g.userData = { x: moon ? 9 : -10, y: 15, z: -42, motion: f.motion || "stay" };
    if (!moon) g.userData.glow = g.children[1];
  } else if (f.name === "birds") {
    for (let i = 0; i < 9; i++) {
      const m = M(0x2a2a2a, 0.8, { side: THREE.DoubleSide }), b = add(new THREE.Group());
      const l = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.03, 0.22), m), r = l.clone(); l.position.x = -0.35; r.position.x = 0.35;
      const wl = new THREE.Group(); wl.add(l); const wr = new THREE.Group(); wr.add(r); b.add(wl, wr);
      b.userData = { wl, wr, row: i, x0: -30 - (i % 3) * 1.6 - Math.floor(i / 3) * 0.8, y: 10 + (i % 3) * 0.9 + R(), z: -18 - Math.floor(i / 3) * 1.2, ph: R() * 6 };
    }
  } else if (f.name === "butterflies") {
    for (let i = 0; i < 6; i++) {
      const bc = shades(f.color, [0xff8ad8, 0xffd23f, 0x7ad0ff]);
      const c = bc[i % bc.length], m = M(c, 0.5, { side: THREE.DoubleSide }), b = add(new THREE.Group());
      const l = new THREE.Mesh(new THREE.CircleGeometry(0.16, 12), m), r = l.clone(); l.position.x = -0.15; r.position.x = 0.15;
      const wl = new THREE.Group(); wl.add(l); const wr = new THREE.Group(); wr.add(r); b.add(wl, wr);
      b.userData = { wl, wr, x: (R() - 0.5) * 7, y: 1.2 + R() * 1.4, z: -0.5 + R() * 2.5, ph: R() * 6 };
    }
  } else if (f.name === "sparkles") {
    const cols = shades(f.color, [0xffffff, 0xfff27a, 0xffc8f0]);
    for (let i = 0; i < 40; i++) { const s = add(new THREE.Mesh(new THREE.OctahedronGeometry(0.07), glowM(cols[i % cols.length])));
      const th = R() * Math.PI * 2, el = (R() - 0.3) * 1.4; s.userData = { vx: Math.cos(th) * (0.6 + R()), vy: el, vz: Math.sin(th) * (0.6 + R()), ph: R() * 6 }; }
  } else if (f.name === "wind") {
    for (let i = 0; i < 70; i++) { const p = add(new THREE.Mesh(new THREE.PlaneGeometry(0.16, 0.1), M([0xd9822b, 0x8bc34a, 0xf2c14e][i % 3], 0.8, { side: THREE.DoubleSide })));
      p.userData = { y: 0.4 + R() * 4, z: -6 + R() * 10, x0: R() * 30, sp: 6 + R() * 4, ph: R() * 6 }; }
  }
  return fx;
}

function updateFx(fx, t, story) {
  const on = t >= fx.t0 && t <= fx.t1 + 1.5;
  const k = clamp01((t - fx.t0) / 0.8) * clamp01((fx.t1 + 1.5 - t) / 1.5);
  if (!on) { fx.parts.forEach(p => { p.visible = false; }); if (fx.flash) fx.flash.intensity = 0; return; }
  const dt = t - fx.t0;
  if (fx.name === "falling_stars") {
    fx.parts.forEach(s => { const d = s.userData, u = (t - d.start) / d.life;
      s.visible = u >= 0 && u <= 1;
      if (s.visible) { s.position.set(d.x + d.dx * (t - d.start), d.y + d.dy * (t - d.start), d.z); s.scale.setScalar(1 - u * 0.5); } });
  } else if (fx.name === "stars") {
    fx.parts.forEach(s => { s.visible = true; s.scale.setScalar(k * (0.6 + 0.4 * Math.sin(t * 3 + s.userData.ph))); });
  } else if (fx.name === "rain" || fx.name === "snowfall") {
    const snow = fx.name === "snowfall";
    fx.parts.forEach(p => { const d = p.userData; p.visible = k > 0.05;
      const y = 12 - ((d.y0 + t * d.sp) % 12);
      p.position.set(d.x + (snow ? Math.sin(t * 0.9 + d.ph) * 0.5 : 0.08 * y), y, d.z); });
  } else if (fx.name === "lightning") {
    const pulse = [0, 0.12, 0.75].some(o => dt >= o && dt < o + 0.09);
    fx.parts.forEach(p => { p.visible = pulse; });
    fx.flash.intensity = pulse ? 3.2 : Math.max(0, 1.2 - (dt - 0.84) * 6) * (dt > 0.84 ? 1 : 0);
  } else if (fx.name === "fireworks") {
    for (const b of fx.bursts) {
      const u = t - b.at.t;
      b.trail.visible = u > -0.7 && u < 0;
      if (b.trail.visible) b.trail.position.set(b.at.x, b.at.y - 7 * (-u / 0.7), b.at.z);
      b.sparks.forEach(s => { const d = s.userData, live = u >= 0 && u < 1.6; s.visible = live;
        if (live) { s.position.set(b.at.x + d.vx * u, b.at.y + d.vy * u - 2.2 * u * u, b.at.z + d.vz * u); s.scale.setScalar(Math.max(0.05, 1 - u / 1.6)); } });
    }
  } else if (fx.name === "rainbow") {
    fx.parts.forEach(a => { a.visible = true; a.material.opacity = 0.55 * k; });
  } else if (fx.name === "moon" || fx.name === "sun") {
    const g = fx.parts[0], d = g.userData; g.visible = true;
    if (d.motion === "set") {   // sinking slowly to the horizon, growing a little and turning orange and red
      const u = ease(clamp01(dt / 6));
      g.position.set(d.x, 9 - 8 * u, d.z); g.scale.setScalar(1 + 0.25 * u);
      if (fx.name === "sun") { g.children[0].material.color.setRGB(1, 0.82 - 0.38 * u, 0.25 - 0.15 * u);
        if (d.glow) d.glow.material.color.setRGB(1, 0.55 - 0.25 * u, 0.2); }
    } else if (d.motion === "rise") {   // coming up from the horizon, warming from orange to yellow
      const u = ease(clamp01(dt / 5));
      g.position.set(d.x, 1.5 + 11 * u, d.z); g.scale.setScalar(1.2 - 0.2 * u);
      if (fx.name === "sun") g.children[0].material.color.setRGB(1, 0.55 + 0.27 * u, 0.15 + 0.1 * u);
    } else {   // simply there: in its place, no movement
      g.position.set(d.x, d.y, d.z); g.scale.setScalar(Math.max(0.001, k));
    }
  } else if (fx.name === "birds") {
    fx.parts.forEach(b => { const d = b.userData; b.visible = true;
      b.position.set(d.x0 + dt * 10, d.y + Math.sin(dt * 2 + d.ph) * 0.3, d.z); b.rotation.y = 0;
      const f = Math.sin(t * 14 + d.ph) * 0.7; d.wl.rotation.z = f; d.wr.rotation.z = -f; });
  } else if (fx.name === "butterflies") {
    fx.parts.forEach(b => { const d = b.userData; b.visible = true;
      b.position.set(d.x + Math.sin(t * 0.8 + d.ph) * 1.5, d.y + Math.sin(t * 1.7 + d.ph) * 0.4, d.z + Math.cos(t * 0.6 + d.ph) * 0.8);
      b.rotation.y = t * 0.8 + d.ph; const f = Math.sin(t * 18 + d.ph) * 1.1; d.wl.rotation.y = f; d.wr.rotation.y = -f; b.scale.setScalar(k); });
  } else if (fx.name === "sparkles") {
    const at = story.pointOf(fx, t), u = clamp01(dt / 2.0);
    fx.parts.forEach(s => { const d = s.userData; s.visible = u < 1;
      s.position.set(at.x + d.vx * u * 1.6, at.y + d.vy * u * 1.6 + Math.sin(t * 4 + d.ph) * 0.05, at.z + d.vz * u * 1.6);
      s.rotation.set(t * 4 + d.ph, t * 3, 0); s.scale.setScalar(Math.sin(Math.PI * u) * 1.4); });
  } else if (fx.name === "wind") {
    fx.parts.forEach(p => { const d = p.userData; p.visible = true;
      p.position.set(-15 + ((d.x0 + dt * d.sp) % 30), d.y + Math.sin(t * 3 + d.ph) * 0.4, d.z); p.rotation.set(t * 5 + d.ph, t * 3, t * 4); });
  }
}

// A thing in the colour the words gave it. Only its main surface takes the colour (the colour that covers most of
// it), so a banana's stalk, eyes, wheels and handles keep theirs; glowing parts and its light take the colour too,
// lighter, so "नीली रोशनी" (a blue light) glows blue.
function tintProp(g, hex) {
  const c = new THREE.Color(hex), area = new Map(), box = new THREE.Box3(), size = new THREE.Vector3();
  g.updateMatrixWorld(true);
  g.traverse(o => {
    if (!o.isMesh || !o.material || !o.material.color || o.material.isMeshBasicMaterial) return;
    box.setFromObject(o).getSize(size);
    const k = o.material.color.getHex();
    area.set(k, (area.get(k) || 0) + size.x * size.y + size.y * size.z + size.x * size.z);
  });
  const main = [...area.entries()].sort((a, b) => b[1] - a[1])[0]?.[0];
  const glow = c.clone().lerp(new THREE.Color(0xffffff), 0.35);
  g.traverse(o => {
    if (o.isLight) { o.color.copy(glow); return; }
    if (!o.isMesh || !o.material || !o.material.color) return;
    if (o.material.isMeshBasicMaterial) {   // what glows (dark ones are eyes and holes: they stay)
      const hsl = {}; o.material.color.getHSL(hsl);
      if (hsl.l > 0.3) { o.material = o.material.clone(); o.material.color.copy(glow); }
      return;
    }
    if (o.material.color.getHex() !== main) return;
    o.material = o.material.clone();
    o.material.map = null;   // a textured model: the colour said replaces its picture colours (not mixed with them)
    o.material.color.copy(c);
    if (o.material.emissive && o.material.emissive.getHex() !== 0) o.material.emissive.copy(c);
  });
}

// ---------------------------------------------------------------- the series' own things, and hanging places
// A thing designed by the AI from simple shapes (studio/anim3d/props.py): parts of box, sphere, cylinder, cone,
// torus or capsule, each with its size, place, turn and colour. Scaled so its longest side is `size`.
export function fromRecipe(parts, size) {
  const g = new THREE.Group(), deg = Math.PI / 180;
  for (const q of parts || []) {
    const z = (q.size || []).map(Number), at = q.pos || [0, 0, 0], rot = q.rot || [0, 0, 0];
    let geo;
    if (q.shape === "sphere") geo = new THREE.SphereGeometry(z[0] || 0.2, 20, 14);
    else if (q.shape === "cylinder") geo = new THREE.CylinderGeometry(z[0] ?? 0.1, z[1] ?? z[0] ?? 0.1, z[2] || 0.4, 20);
    else if (q.shape === "cone") geo = new THREE.ConeGeometry(z[0] || 0.2, z[1] || 0.4, 20);
    else if (q.shape === "torus") geo = new THREE.TorusGeometry(z[0] || 0.3, z[1] || 0.06, 10, 28);
    else if (q.shape === "capsule") geo = new THREE.CapsuleGeometry(z[0] || 0.1, z[1] || 0.3, 6, 14);
    else geo = new THREE.BoxGeometry(z[0] || 0.3, z[1] || 0.3, z[2] || 0.3);
    const c = /^#?[0-9a-f]{6}$/i.test(String(q.color || "")) ? parseInt(String(q.color).replace("#", ""), 16) : 0xcccccc;
    const m = mesh(geo, q.glow ? B(c) : M(c, 0.6), Number(at[0]) || 0, Number(at[1]) || 0, Number(at[2]) || 0);
    m.rotation.set((Number(rot[0]) || 0) * deg, (Number(rot[1]) || 0) * deg, (Number(rot[2]) || 0) * deg);
    g.add(m);
  }
  const box = new THREE.Box3().setFromObject(g), dim = new THREE.Vector3(); box.getSize(dim);
  const k = size / Math.max(0.05, dim.x, dim.y, dim.z);
  g.scale.setScalar(k); g.position.y = -box.min.y * k;   // on the ground, at the asked size
  const out = new THREE.Group(); out.add(g);
  return { g: out, size };
}

// Where each hanging thing goes: among the leaves of the nearest tree of the place (several hang side by side).
// A place with no tree gets a small one, so "पेड़ पर लटक रहे केले" always has its tree.
function hangSpots(scene, world, props) {
  const out = new Map(), hanging = props.filter(p => p.how === "hang");
  if (!hanging.length) return out;
  let trees = (world.trees || []).map(tr => tr.t).filter(Boolean);
  if (!trees.length) {
    const t = new THREE.Group(), x0 = hanging[0].x || 3, z0 = (hanging[0].z || -1) - 0.6;
    t.add(mesh(new THREE.CylinderGeometry(0.16, 0.24, 2.4, 10), M(0x6e4224, 0.9), 0, 1.2, 0));
    for (const [dx, dy, dz, r] of [[0, 3.0, 0, 1.0], [-0.6, 2.7, 0.2, 0.75], [0.6, 2.75, -0.1, 0.8]]) t.add(mesh(new THREE.SphereGeometry(r, 16, 12), M(0x4f9a3a, 0.8), dx, dy, dz));
    t.position.set(x0, 0, z0); scene.add(t); trees = [t];
  }
  const counts = new Map();
  const smallTree = (x0, z0) => {
    const t = new THREE.Group();
    t.add(mesh(new THREE.CylinderGeometry(0.16, 0.24, 2.2, 10), M(0x6e4224, 0.9), 0, 1.1, 0));
    for (const [dx, dy, dz, r] of [[0, 2.7, 0, 0.95], [-0.6, 2.45, 0.2, 0.7], [0.6, 2.5, -0.1, 0.75]]) t.add(mesh(new THREE.SphereGeometry(r, 16, 12), M(0x4f9a3a, 0.8), dx, dy, dz));
    t.position.set(x0, 0, z0); scene.add(t); trees.push(t); return t;
  };
  for (const p of hanging) {
    let best = trees[0], bd = Infinity;
    for (const tr of trees) { const d = Math.hypot(tr.position.x - (p.x || 0), tr.position.z - (p.z || 0)); if (d < bd) { bd = d; best = tr; } }
    if (bd > 4.5) { best = smallTree(p.x || 0, (p.z || -1.5) - 0.5); }   // always ensure a real tree stands behind any hanging prop
    const box = new THREE.Box3().setFromObject(best), top = box.max.y, bottom = box.min.y;
    const n = counts.get(best) || 0; counts.set(best, n + 1);
    const cx = (box.min.x + box.max.x) / 2, cz = lerp(box.min.z, box.max.z, 0.68);
    out.set(p.id, [cx + (n % 3 - 1) * 0.35, bottom + (top - bottom) * 0.56 - Math.floor(n / 3) * 0.25, cz]);
  }
  return out;
}

// ====================================================================== the story of a scene
export function buildStory(scene, spec, cast, world = {}, makeChar = null) {   // makeChar: runtime.js buildCharacter
  const st = spec.story || {}, R = rng((spec.seed || 1) + 991);
  const story = { props: [], fx: [], looks: st.looks || [], cast };
  const hangs = hangSpots(scene, world, st.props || []);   // where things hang: on the trees of the place
  for (const p of st.props || []) try {   // one thing that fails to build is left out; the scene still renders
    const make = PROPS[p.name] || PROPS.orb;
    // the series' own thing, designed from simple shapes (studio/anim3d/props.py), or a built-in one
    // a character of the show who is not in the scene, named in a line: a small figure of them (thought bubble)
    let built = p.figure && makeChar ? figureOf(makeChar(p.figure)) : p.recipe ? fromRecipe(p.recipe, p.size || 0.8) : make();
    // a real model from the library when there is one (models.js), at the size the shape had
    const real = p.model && hasModel(p.model) ? modelFit(p.model, built.size) : null;
    if (real && VEHICLES.has(p.name) && real.children[0]) real.children[0].rotation.y = Math.PI / 2;
    if (ROLLS.has(p.name)) {   // a round thing rolls round its middle: its parts go into a pivot at its measured centre
      const box = new THREE.Box3().setFromObject(built.g), mid = box.getCenter(new THREE.Vector3());
      const spin = new THREE.Group(), kids = [...built.g.children];
      kids.forEach(ch => { built.g.remove(ch); ch.position.sub(mid); spin.add(ch); });
      spin.position.copy(mid); built.g.add(spin);
      built.spin = spin; built.spinR = Math.max(0.05, (box.max.y - box.min.y) / 2);
    }
    if (real) built = { g: real, size: built.size };
    const beast = p.animal ? makeAnimal(p.animal) : null;   // a real animal that moves (animals.js), when downloaded
    if (beast) built = beast;
    // its height, for a thing put in or on it (or for it put in or on another): measured once, as built
    { const bb = new THREE.Box3().setFromObject(built.g, true); built.h = Math.max(0.05, bb.max.y - Math.max(0, bb.min.y)); built.top = bb.max.y; }
    const g = built.g; g.visible = false;
    if (p.color != null) tintProp(g, p.color);
    let holder = g;
    if (p.how === "bubble") {   // the thing, small, inside a thought bubble over the speaker
      holder = new THREE.Group(); const cloud = bubbleCloud(); holder.add(cloud);
      g.scale.setScalar(0.5 / Math.max(0.6, built.size)); g.position.set(0, -0.25, 0.15); holder.add(g); g.visible = true; holder.visible = false;
    }
    scene.add(holder);
    story.props.push({ ...p, g, holder, built, side: p.x <= 0 ? -1 : 1, hangAt: hangs.get(p.id) || null });
  } catch (e) { console.warn("story prop", p.name, e); }
  for (const f of st.fx || []) try { story.fx.push(buildFx(scene, f, R)); } catch (e) { console.warn("story fx", f.name, e); }
  story.pointOf = (fx, t) => {   // where a sparkle burst happens: over its speaker's head, or the middle of the scene
    const c = fx.who && cast[fx.who];
    return c ? new THREE.Vector3(c.root.position.x, c.headY * c.scale + 0.3, c.root.position.z + 0.3) : new THREE.Vector3(0, 2.2, 1);
  };
  return story;
}

// the hand a story thing is held in: the right one, or the left when the right already holds the character's own
// thing (a batsman's bat: the story's ball was drawn into the bat in the same hand)
function freeHand(c, name) {
  if (!c || !c.arms) return null;
  const own = c.holding && c.holdName && c.holdName !== name && !String(name || "").split(/[\s_]+/).includes(c.holdName);
  return (own ? c.arms[0] : c.arms[1]) || c.arms[1] || null;
}

export function updateStory(story, t) {
  if (!story) return;
  for (const p of story.props) {
    const live = t >= p.t0 && t <= p.t1 + (p.how === "bubble" ? 0.3 : 0);
    p.holder.visible = live;
    if (!live) continue;
    const dt = t - p.t0, g = p.g, b = p.built;
    if (p.how === "bubble") {
      const c = story.cast[p.who];
      if (c) { const hy = c.headY * c.scale + c.root.position.y; p.holder.position.set(c.root.position.x + p.side * -0.2 + 0.9, hy + 1.35, c.root.position.z + 0.2); }
      const s = backOut(dt / 0.45) * clamp01((p.t1 + 0.3 - t) / 0.3);
      p.holder.scale.setScalar(Math.max(0.001, s)); g.rotation.y = Math.sin(t * 1.5) * 0.4;
      continue;
    }
    let x = p.x, y = 0, z = p.z, s = 1;
    if (p.how === "pop") s = backOut(dt / 0.45);
    else if (p.how === "drop") {
      y = 6 * (1 - bounceOut(dt / 0.9));
      if (ROLLS.has(p.name) && dt > 0.9 && !p.on) {   // a round thing rolls on a little after its bounces, and stops
        const u = Math.min(1.4, dt - 0.9), roll = (1 - Math.pow(1 - u / 1.4, 2)) * 0.9 * (p.side || 1);
        // it turns round its own middle (b.spin, set up when it is built), so it stays on the ground as it rolls
        x += roll;
        if (b.spin) b.spin.rotation.z = -roll / Math.max(0.12, b.spinR || 0.3);
      }
    }
    else if (p.how === "drive") { const u = ease(dt / 1.7); x = p.x + p.side * 13 * (1 - u); g.rotation.y = p.side < 0 ? 0 : Math.PI;   // in from its own side, facing the way it goes
      (b.wheels || []).forEach(w => { w.rotation.y = 0; w.rotation[w.geometry.type === "TorusGeometry" ? "z" : "y"] = -(13 * (1 - u)) / 0.3 * p.side; }); }
    else if (p.how === "float") { s = backOut(dt / 0.6); y = 0.6 + Math.sin(t * 1.6) * 0.15; if (p.name === "ghost") { x = p.x + Math.sin(t * 0.7) * 0.4; y = 0.3 + Math.sin(t * 1.3) * 0.2; } }
    else if (p.how === "far") { const u = backOut(dt / 0.9); g.visible = true; g.position.set(x, 0, z); g.scale.set(FAR, FAR * Math.max(0.001, u), FAR);
      if (b.light) b.light.intensity = 0; continue; }   // a place over there rises into view and stays
    else if (p.how === "fly") { s = backOut(dt / 0.4); const up = Math.max(0, dt - 0.5); y = Math.min(9, up * up * 0.9 + up * 1.2); x = p.x + Math.sin(t * 1.2) * 0.4 * clamp01(up); if (p.name === "kite") { y += 0.8; g.rotation.z = Math.sin(t * 2) * 0.25; } }
    if (p.how === "hang" && p.hangAt) { [x, y, z] = p.hangAt; g.rotation.z = Math.sin(t * 1.3 + p.hangAt[0]) * 0.06; }
    if (p.on) {   // in a basket or on a table (studio/anim3d/director.py _into_containers): at its rim or on its top
      const q = story.props.find(o => o.id === p.on);
      if (q) {
        const qs = q.scale || 1, rim = (q.built.rim ?? SURFACE[q.name] ?? q.built.top) * qs, my = (b.h || 0.4) * (p.scale || 1);
        const k = p.on_k || 0, spread = Math.min(0.9, (q.built.size || 1) * qs * 0.28);
        x = (q.g.visible ? q.g.position.x : q.x) + (k ? ((k % 2) * 2 - 1) * spread * Math.ceil(k / 2) * 0.6 : 0);
        z = (q.g.visible ? q.g.position.z : q.z) + (k ? 0.08 * (k % 3) : 0);
        y += p.on_how === "in" ? Math.max(rim * 0.45, rim - my * 0.55) : rim;
      }
    }
    // its size: as built on the ground, or its size in a hand while someone holds it (HELD above)
    const ground = p.scale || 1, inHand = heldSize(p.name, b.size) / Math.max(0.05, b.size || 0.5);
    let sizeK = p.how === "hand" ? Math.min(ground, inHand) : ground;
    if (p.how === "hand") {   // held: in the hand of who holds it, wherever they walk
      const arm = freeHand(story.cast[p.who], p.name);
      if (arm) { const v = handPoint(arm); x = v.x; y = v.y - (b.size || 0.5) * 0.35 * sizeK; z = v.z; }
    }
    if (p.states && p.states.length) {
      const kOf = q => q && q.how === "hand" ? Math.min(ground, inHand) : !q && p.how === "hand" ? Math.min(ground, inHand) : ground;
      const hand = who => { const arm = freeHand(story.cast[who], p.name);
        if (!arm) return null; const v = handPoint(arm); return [v.x, v.y - (b.size || 0.5) * 0.3 * Math.min(ground, inHand), v.z]; };
      const at = q => !q ? [x, y, z] : q.how === "hand" ? (hand(q.who) || [x, y, z]) : [q.x, q.y || 0, q.z];
      let i = -1; p.states.forEach((q, k) => { if (t >= q.t) i = k; });
      if (i >= 0) {
        const q = p.states[i], from = at(p.states[i - 1]), to = at(q);
        const k = ease(clamp01((t - q.t) / (q.how === "throw" ? 0.9 : 0.4)));
        x = lerp(from[0], to[0], k); y = lerp(from[1], to[1], k) + (q.how === "throw" ? Math.sin(Math.PI * k) * 1.6 : 0); z = lerp(from[2], to[2], k);
        g.rotation.z = q.how === "throw" ? k * 6 : 0;
        // thrown it stays its in-hand size in the air; picked up, put down or given it changes size on the way
        sizeK = q.how === "throw" ? kOf(p.states[i - 1]) : lerp(kOf(p.states[i - 1]), kOf(q), k);
      }
    }
    let gone = false;
    for (const ev of p.events || []) {   // what happens to it, from its word on (studio/anim3d/story.py EVENT_WORDS)
      const e = t - ev.t; if (e < 0) continue;
      if (ev.do === "sway") g.rotation.z = Math.sin(e * 4.2) * 0.32 * Math.max(0.35, 1 - e / 6);
      else if (ev.do === "fall") { const u = clamp01(e / 0.9); y = y * (1 - bounceOut(u)); }
      else if (ev.do === "fly_off") { const u = Math.max(0, e - 0.2); y += u * u * 1.6 + u * 1.2; x += Math.sin(e * 1.5) * 0.5; if (y > 14) gone = true; }
      else if (ev.do === "glow") { s *= 1 + 0.12 * Math.sin(e * 6); if (!b._glowed) { b._glowed = true; g.traverse(o => { if (o.isMesh && o.material && o.material.emissive) { o.material = o.material.clone(); o.material.emissive.copy(o.material.color); o.material.emissiveIntensity = 0.6; } }); } }
      else if (ev.do === "eaten") { s *= Math.max(0.0, 1 - e / 2.8); if (e > 2.8) gone = true; }   // bite by bite, then gone
      else if (ev.do === "peel" && e > 0.7 && !b._peeled) {   // peeled: the fruit inside shows
        b._peeled = true; g.traverse(o => { if (o.isMesh && o.material && o.material.color) { o.material = o.material.clone(); o.material.map = null; o.material.color.set(0xfff1c8); } });
      }
      else if (ev.do === "drive") {
        const d = e < 1.4 ? 1.6 * e * e : 3.14 + (e - 1.4) * 4.5;
        if (p.away) z -= d; else x += (p.side || 1) * d;   // down the road, or off to its own side
        y += Math.abs(Math.sin(t * 9)) * 0.02;
        (b.wheels || []).forEach(w => { w.rotation[w.geometry.type === "TorusGeometry" ? "z" : "y"] = -d / 0.3 * (p.side || 1); });
        if (b.ox) b.ox.children.forEach((o, i) => { if (i >= 4) o.rotation.x = Math.sin(t * 8 + i) * 0.4; });   // the bullock walks
      }
      else if (ev.do === "sail") { x += Math.min(e * 0.9, 10); y += Math.sin(t * 2) * 0.04; g.rotation.z = Math.sin(t * 1.6) * 0.05; }   // off it goes, rocking
      else if (ev.do === "open") {   // a door or gate swings open (once: a second "open" does not shut it first)
        if ((p.events || []).some(o => o.do === "open" && o.t < ev.t)) continue;
        const u = ease(clamp01(e / 0.9));
        if (b.door) b.door.rotation.y = -1.7 * u;
        (b.gate || []).forEach(({ h, s }) => { h.rotation.y = s * 1.5 * u; });
      }
      else if (ev.do === "close") {   // a door or gate that was opened swings shut again
        if (!(p.events || []).some(o => o.do === "open" && o.t < ev.t)) continue;
        const u = 1 - ease(clamp01(e / 0.9));
        if (b.door) b.door.rotation.y = -1.7 * u;
        (b.gate || []).forEach(({ h, s }) => { h.rotation.y = s * 1.5 * u; });
      }
      else if (ev.do === "break") { const u = clamp01(e / 0.35); g.scale.y = 1; s *= 1 - 0.15 * u; g.rotation.z = u * 0.9; if (e > 0.35) { g.scale.set(1.25, 0.25, 1.25); } }
    }
    if (gone) { g.visible = false; continue; }
    // the same kind of thing in the hand of someone who carries one already (a batsman and the story's bat): theirs is
    // shown, the story's copy not (two bats were drawn into one another, the story's standing up in front of the body)
    let holder = p.how === "hand" ? p.who : null;
    for (const q of p.states || []) if (t >= q.t) holder = q.how === "hand" ? q.who : null;
    const own = holder && story.cast[holder];
    if (own && own.holding && own.holdName && (own.holdName === p.name || String(p.name || "").split(/[\s_]+/).includes(own.holdName))) {
      g.visible = false; continue;
    }
    if (b.anim) {   // a real animal (animals.js): standing it faces the middle; coming in or running off it runs that way
      let how = "idle", dir = x > 0.3 ? -1 : 1;
      if (p.how === "drive" && dt < 1.7) { how = "run"; dir = -(p.side || 1); }
      for (const ev of p.events || []) if (["drive", "sail"].includes(ev.do) && t >= ev.t) { how = "run"; dir = p.away ? 0 : (p.side || 1); }
      poseAnimal(b, how, t);
      g.rotation.y = dir === 0 ? -Math.PI / 2 : dir > 0 ? 0 : Math.PI;
    }
    g.visible = true; g.position.set(x, y, z);
    if (p.ridden || p.seat_thing) g.rotation.y = rideYaw(p);   // a vehicle faces the way it will go, a seat faces us
    if ((p.events || []).some(ev => ev.do === "break" && t - ev.t > 0.35)) g.scale.set(1.25 * s * sizeK, 0.25 * s * sizeK, 1.25 * s * sizeK);
    else g.scale.setScalar(Math.max(0.001, s * sizeK));
    if (b.light) b.light.intensity = (b.light.userData.base ??= b.light.intensity) * (0.8 + 0.25 * Math.sin(t * 17) * Math.sin(t * 7.3));
    if (b.flames) b.flames.forEach((f, i) => { f.scale.set(1, 0.85 + 0.25 * Math.sin(t * (11 + i * 3) + i), 1); });
    if (b.glow) b.glow.scale.setScalar(1 + 0.15 * Math.sin(t * 4));
    if (b.hand) b.hand.rotation.z = -t * 2;
  }
  for (const f of story.fx) updateFx(f, t, story);
}

// a whole character as a thing (for a thought bubble): its height is its size, its feet at the bottom
function figureOf(ch) {
  const g = new THREE.Group(); g.add(ch.root); ch.root.rotation.y = 0;
  const bb = new THREE.Box3().setFromObject(g, true), h = Math.max(0.6, bb.max.y - bb.min.y);
  ch.root.position.set(0, -h * 0.3, 0);   // middle of the cloud, not standing on its floor
  // a "size" a little over half its height: the bubble shrinks things to fit by size, so a figure fills the cloud
  return { g, size: h * 0.55 };
}

// where a prop is now (for the cut-in shot and for the characters to look at)
export function propPoint(story, id) {
  const p = story && story.props.find(x => x.id === id);
  if (!p) return null;
  const v = new THREE.Vector3(); (p.how === "bubble" ? p.holder : p.g).getWorldPosition(v);
  return { v, size: p.how === "bubble" ? 1.4 : p.built.size * (p.how === "far" ? FAR : 1), p };
}

// the characters look at what the story shows (a prop, or up at the sky)
export function storyLook(story, t, c) {
  if (!story) return null;
  const L = story.looks.find(l => t >= l.t0 && t <= l.t1 && (!l.who || l.who.includes(c.id)));
  if (!L) return null;
  let tx, ty, tz;
  if (L.prop) { const pp = propPoint(story, L.prop); if (!pp) return null; tx = pp.v.x; ty = pp.v.y + pp.size * 0.4; tz = pp.v.z; }
  else [tx, ty, tz] = L.at;
  const hy = c.headY * c.scale + c.root.position.y, dx = tx - c.root.position.x, dz = tz - c.root.position.z;
  const yaw = Math.atan2(dx, dz), pitch = -Math.atan2(ty - hy, Math.hypot(dx, dz));
  const u = clamp01((t - L.t0) / 0.35) * clamp01((L.t1 - t) / 0.35);
  return { yaw, pitch: Math.max(-0.75, Math.min(0.45, pitch)), u };
}

// the story's own shots: "sky" (looking up past the cast), "insert" (a cut-in on a prop), "bubble" (the speaker and
// their thought bubble). Returns true when it placed the camera.
export function storyCamera(story, sh, u, cam, cx, cast) {
  if (sh.kind === "landmark") {   // turn to a place: from the characters' side, towards it, pushing in slowly
    let tx, ty, tz, size;
    if (sh.target) {   // a place far off: over the characters' heads, from up and close behind them, looking out to it
      const pp = propPoint(story, sh.target); if (!pp) return false;
      tx = pp.v.x; tz = pp.v.z; size = pp.size; ty = size * 0.5;
      cam.position.set(cx * 0.7 + tx * 0.15, 9.5 + u * 0.3, 5 - u * 1.0);   // high, over the treetops and roofs between
      cam.lookAt(tx, ty, tz);
      return true;
    }
    else if (sh.at) [tx, ty, tz, size] = sh.at;
    else return false;
    const dx = cx - tx, dz = 4 - tz, L = Math.hypot(dx, dz) || 1;
    const d = Math.min(L, size * 2.2 + 3) * (1 - 0.1 * u);
    cam.position.set(tx + dx / L * d + Math.sin(u * 0.8) * 0.3, Math.max(1.3, ty * 0.5 + 0.9), tz + dz / L * d);
    cam.lookAt(tx, ty, tz);
    return true;
  }
  if (sh.kind === "sky") {
    cam.position.set(cx + Math.sin(u * 1.2) * 0.5, 1.15, 7.8 - u * 0.6);
    cam.lookAt(cx, 6.2 + u * 1.6, -14);
    return true;
  }
  if (sh.kind === "insert") {
    const pp = propPoint(story, sh.target); if (!pp) return false;
    const side = pp.p.side || 1;
    // the thing with its place, never alone filling the picture (3 December: a ball on the ground, seen from the
    // floor at arm's length, was as big as the screen). From a child's eye height and a step back; with the one
    // nearest it in the picture too, when someone stands close by, so it is clear whose it is and where it is.
    let near = null, nd = 3.6;
    for (const id in cast) { const c = cast[id]; if (!c.root.visible) continue;
      const dd = Math.hypot(c.root.position.x - pp.v.x, c.root.position.z - pp.v.z); if (dd < nd) { nd = dd; near = c; } }
    let lx = pp.v.x, ly = pp.v.y + pp.size * 0.42, lz = pp.v.z, d = Math.max(3.0, 2.0 + pp.size * 1.7);
    if (near) {
      const hy = near.headY * near.scale + near.root.position.y;
      lx = lerp(pp.v.x, near.root.position.x, 0.4); lz = lerp(pp.v.z, near.root.position.z, 0.4); ly = lerp(ly, hy * 0.6, 0.5);
      d = Math.max(d, 2.6 + nd * 1.1);
    }
    cam.position.set(lx - side * d * 0.35, Math.max(1.1, ly + 0.5), lz + d - u * 0.4);
    cam.lookAt(lx, ly, lz);
    return true;
  }
  if (sh.kind === "bubble") {
    const c = cast[sh.target]; if (!c) return false;
    const hy = c.headY * c.scale + c.root.position.y;
    cam.position.set(c.root.position.x + 1.4, hy + 0.7, c.root.position.z + 4.6 - u * 0.3);
    cam.lookAt(c.root.position.x + 0.5, hy + 0.75, c.root.position.z);
    return true;
  }
  return false;
}
