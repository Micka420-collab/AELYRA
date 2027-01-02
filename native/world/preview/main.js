// Assemble la scène, la boucle et l'interface.
import * as THREE from "three";
import { Link } from "./link.js";
import { shared, noiseTextures, pavingTexture } from "./look.js";
import { Sky } from "./sky.js";
import { Terrain } from "./terrain.js";
import { Titan } from "./titan.js";
import { Water } from "./water.js";
import { Flora } from "./flora.js";
import { Grass, Drift } from "./grass.js";
import { Builds } from "./builds.js";
import { Life } from "./life.js";
import { Night } from "./night.js";
import { nightOf, pass, stamp, tonight } from "./watch.js";
import { Visitor } from "./visitor.js";
import { Atlas, RISK } from "./map.js";
import { Maquette, ROOM } from "./dungeon.js";
import { engine, tables } from "./engine.js";

const $ = id => document.getElementById(id), HALF = 2016;
const T = JSON.parse(tables), touch = matchMedia("(pointer: coarse)").matches;
// La page de la nuit s'ouvre à la tombée du jour, devant le chemin d'une meute.
const vigil = document.documentElement.dataset.depart === "nuit";
const bytes = b64 => Uint8Array.from(atob(b64), c => c.charCodeAt(0)).buffer;

// Cinq profils, les mêmes noms que ceux prévus pour le jeu.
const PROFILES = {
  faible: { skin: 4, dear: 1.5, detail: 0, quads: 24, depth: 6, split: 1.0, trees: [16, 55, 130], under: 70, share: 0.35, grass: 0, grassReach: 24, shadow: 0, reach: 0.55, pixels: 1, drift: 0, life: 130 },
  moyen: { skin: 4, dear: 2, detail: 0, quads: 32, depth: 6, split: 1.15, trees: [26, 85, 200], under: 100, share: 0.6, grass: 4, grassReach: 28, shadow: 1024, reach: 0.8, pixels: 1.25, drift: 90, life: 180 },
  "élevé": { skin: 4, dear: 3, detail: 1, quads: 32, depth: 7, split: 1.35, trees: [42, 130, 300], under: 140, share: 0.85, grass: 8, grassReach: 38, shadow: 2048, reach: 1, pixels: 1.5, drift: 180, life: 240 },
  ultra: { skin: 3, dear: 4, detail: 1, quads: 32, depth: 8, split: 1.6, trees: [60, 190, 420], under: 190, share: 1, grass: 12, grassReach: 48, shadow: 4096, reach: 1.3, pixels: 2, drift: 260, life: 320 },
  "cinématique": { skin: 2.5, dear: 6, detail: 1, quads: 40, depth: 8, split: 2.0, trees: [95, 280, 700], under: 260, share: 1, grass: 16, grassReach: 60, shadow: 4096, reach: 2, pixels: 2, drift: 320, life: 420 },
};
const state = { seed: 813, face: 0, quality: touch ? "moyen" : "élevé", hour: 9.4, night: nightOf(Date.now()), flow: true, season: 1, tide: -2.2, cloud: 0.42, tour: true, found: [], at: null };
const keep = () => { if (S) state.at = [S.v.pos.x, S.v.pos.z, S.v.yaw]; return { carte: state }; };
window.claude?.hot?.snapshot?.(keep);

let renderer;
try { renderer = new THREE.WebGLRenderer({ canvas: $("stage"), antialias: true, powerPreference: "high-performance" }); }
catch (e) { $("loading").querySelector("h1").textContent = "Pas de 3D ici"; $("stage-name").textContent = "Ce navigateur ne donne pas accès à la 3D (WebGL 2). Essaie avec un autre navigateur ou un autre appareil."; throw e; }
renderer.toneMapping = THREE.NeutralToneMapping; renderer.toneMappingExposure = 1.08;
renderer.shadowMap.type = THREE.PCFSoftShadowMap; renderer.info.autoReset = false;
const camera = new THREE.PerspectiveCamera(58, 1, 0.3, 14000), clock = { last: 0, frames: 0, slow: 0, ratio: 1, fps: 0 };
[shared.noise.value, shared.relief.value] = noiseTextures(); shared.paving.value = pavingTexture();
const worlds = new Link(({ stage, stages, name }) => { $("stage-name").textContent = name; $("bar").style.width = `${Math.round((stage + 1) / (stages + 1) * 100)}%`; });
// Une demande d'un monde quitté n'est pas une panne : elle s'arrête là, sans bruit.
addEventListener("unhandledrejection", e => { if (e.reason?.stale) e.preventDefault(); });
let S = null, sheet = null, wasm = bytes(engine), mode = "walk", building = false;

async function build() {
  building = true;
  $("loading").classList.remove("gone"); $("loading").hidden = false; $("bar").style.width = "0";
  const q = { ...PROFILES[state.quality] };
  const link = worlds.world(), start = await link.ask("start", { wasm, tables, seed: state.seed, faces: state.face });
  const world = start.world, table = T.biomes.biomes;
  world.zonesGrid = start.zones; world.zoneById = new Map(world.zones.map(z => [z.id, z]));
  // Même règle que le générateur en ligne de commande : une île qui rate un contrôle ne s'ouvre pas.
  const failed = world.checks.filter(c => !c.ok); if (failed.length) throw new Error(`Contrôle raté : ${failed[0].text}.`);
  const names = new Map(T.dungeons.records.map(d => [d.id, d.name]));
  world.doors.forEach(d => { d.name = names.get(d.id) || "Donjon"; }); world.dungeons.forEach(d => { d.name = names.get(d.id) || d.id; });
  S?.dispose();
  const scene = new THREE.Scene(); shared.tide.value = state.tide;
  const sky = new Sky(scene, table, q.shadow), terrain = new Terrain(scene, link, world, table, q), water = new Water(scene, start, terrain);
  // Ce qu'un belvédère regarde garde un sol fin de loin.
  terrain.dear = world.vistas.flatMap(v => v.keep_fine);
  const titan = new Titan(scene, link, terrain, q), flora = new Flora(scene, link, T.flora, q, renderer), grass = new Grass(scene, link, terrain.palette, q), drift = q.drift ? new Drift(scene, q.drift) : null, builds = new Builds(scene, link, world, q);
  const [bodies] = await Promise.all([link.ask("bodies"), flora.load(), builds.load(), titan.load()]);
  const coarse = (x, y) => { const u = Math.min(1007.999, Math.max(0, (x + HALF) / 4)), v = Math.min(1007.999, Math.max(0, (y + HALF) / 4)), i = Math.floor(u), j = Math.floor(v), a = u - i, b = v - j, g = start.ground, k = j * 1009 + i; return (g[k] * (1 - a) + g[k + 1] * a) * (1 - b) + (g[k + 1009] * (1 - a) + g[k + 1010] * a) * b; };
  const ground = (x, y) => Math.max(Math.abs(x), Math.abs(y)) > HALF ? -60 : terrain.heightAt(x, y) || coarse(x, y);
  const zoneAt = (x, y) => { const i = Math.round((x + HALF) / 8), j = Math.round((y + HALF) / 8); return i < 0 || j < 0 || i > 504 || j > 504 ? null : world.zones[start.zones[j * 505 + i]] || null; };
  const v = new Visitor(scene, builds.material, $("stage"), ground, bodies, zoneAt, shared.tide), life = new Life(scene, link, world, T.mannequins, ground, shared.tide);
  const night = life.night = new Night(scene, link, world, T.night, T.combat.records, life, (x, y) => { const z = zoneAt(x, y); return !z || z.risk === "safe" || z.risk === "arena" || T.night.sheltered.includes(z.id); });
  // Hauteur du sol là où l'on se tient à pied sec, sinon null : ni gouffre, ni lac, ni pente raide, ni mur, ni marée.
  const stand = (x, y) => { const i = Math.round((x + HALF) / 4), j = Math.round((y + HALF) / 4); if (i < 0 || j < 0 || i > 1008 || j > 1008 || !(start.walk[j * 1009 + i] & 7)) return null; const z = ground(x, y); return z > shared.tide.value + 0.3 && !v.inside(x, y, z + 1) ? z : null; };
  v.forest(flora.trees, flora.treeCount, T.flora.species.map(s => s.shape?.trunk_m || 0));
  const map = new Atlas($("map-canvas"), $("mini-canvas"), start, table, flora.trees, flora.treeCount);
  map.live = () => night.marks(); map.close = (x, y) => night.close(x, y); if (vigil) map.show.add("pack");
  map.onPick = m => { const c = $("map-card"); c.hidden = !m; if (!m) return; c.querySelector("h3").textContent = m.name; c.querySelector("p").textContent = m.note; };
  S = { q, link, start, world, scene, sky, terrain, titan, water, flora, grass, drift, builds, life, night, v, map, zoneAt, ground, stand, moods: new Map(table.map(b => [b.id, b.mood])), found: new Set(state.found), cooldown: 0, taken: 0, season: state.season,
    dispose() { for (const o of [terrain, titan, water, flora, grass, drift, builds, night, life, v]) o?.dispose(); } };
  renderer.shadowMap.enabled = q.shadow > 0; clock.ratio = 1; resize();
  await builds.finds(Math.floor(state.hour / 6));
  flora.season(state.season);
  v.block = (x, y, from) => { const z = zoneAt(x, y); if (!z || z.risk !== "pvp" || v.consent.has(z.id) || zoneAt(from.x, from.z)?.id === z.id) return false; ask(z); return true; };
  const quay = world.places.find(p => p.id === "quay_square").p, home = state.at || [quay[0] + 5, quay[1] + 42, -1.9];
  travel(home[0], home[1], home[2], true);
  if (vigil && !state.at) await nightfall();
  proofs(); $("hud").hidden = false; v.locked = false;
  await settle(2600);
  if (!state.at && !vigil) arrive();
  building = false; $("loading").classList.add("gone"); setTimeout(() => { if (!building) $("loading").hidden = true; }, 800);
}
async function settle(limit) { const t = performance.now(); do { S.terrain.update(camera.position); S.builds.update(camera.position); await new Promise(r => setTimeout(r, 16)); } while (performance.now() - t < limit && !(S.terrain.settled && S.builds.settled)); }

// Arrivée : l'île entière vue du ciel, puis une longue descente jusqu'à l'épaule du visiteur. Un geste suffit pour la passer.
const gentle = matchMedia("(prefers-reduced-motion: reduce)"), leg = { a: new THREE.Vector3(), b: new THREE.Vector3(), c: new THREE.Vector3(), eye: new THREE.Vector3(), aim: new THREE.Vector3(), m: new THREE.Matrix4(), q: new THREE.Quaternion() };
function arrive() {
  if (gentle.matches || window.aelyraHold) return;
  S.flight = { t: 0, span: 10 }; document.body.classList.add("aloft"); S.v.locked = true;
  say("Oréa", "L'île entière est un Titan", "Quatre kilomètres, de la tête à la queue");
}
function land() { if (!S?.flight) return; S.flight = null; document.body.classList.remove("aloft"); S.v.locked = !!sheet; S.zone = undefined; $("banner").classList.remove("on"); }
function glide(dt) {
  const f = S.flight, L = leg; f.t += dt / f.span; if (f.t >= 1) return land();
  const k = f.t * f.t * (3 - 2 * f.t), u = 1 - Math.pow(1 - k, 1.7), wide = camera.aspect < 1 ? 1.9 : 1;
  L.c.copy(camera.position); L.a.set(60, 2240 * wide, 1990 * wide); L.b.set(L.c.x + 420, 520, L.c.z + 760);
  L.eye.copy(L.a).multiplyScalar((1 - u) * (1 - u)).addScaledVector(L.b, 2 * u * (1 - u)).addScaledVector(L.c, u * u);
  L.aim.set(0, 0, -1).applyQuaternion(camera.quaternion).multiplyScalar(60).add(L.c); L.a.set(-60, 60, 330); L.aim.lerpVectors(L.a, L.aim, Math.min(1, u * 1.25));
  L.q.setFromRotationMatrix(L.m.lookAt(L.eye, L.aim, THREE.Object3D.DEFAULT_UP));
  camera.position.copy(L.eye); camera.quaternion.slerpQuaternions(L.q, camera.quaternion, Math.max(0, (u - 0.8) / 0.2)); camera.updateMatrixWorld();
}
for (const t of ["pointerdown", "keydown", "wheel"]) addEventListener(t, () => { if (S) S.gaze = null; land(); }, { capture: true, passive: true });

// La page de la nuit : quelques secondes avant la première veille, là où une meute va sortir de terre. De préférence une nuit de chasse :
// deux lunes dès la première veille.
async function nightfall() {
  const first = tonight(stamp(state.night, state.hour)); let night = first, spot = null;
  for (let n = first; n < first + 8 && !(spot?.moons > 1 && spot.seen > 0.7); n++) { const s = await S.night.approach(stamp(n, 21) + 1500, null, undefined, S.stand, clear); if (s && (!spot || s.moons > spot.moons || s.seen > spot.seen + 0.2)) { spot = s; night = n; } }
  Object.assign(state, { night, hour: 20.93 });
  if (spot) { travel(spot.x, spot.y, spot.yaw, true); gaze(spot); }
}
// Tant qu'on ne touche à rien, le regard suit la meute qu'on est venu voir.
function gaze(spot) { S.v.pitch = spot.pitch; S.gaze = gentle.matches ? null : spot; }
function follow(dt) {
  const b = S.gaze && S.night.packs[S.gaze.pack].beasts.find(q => q?.up); if (!b) return;
  const v = S.v, dx = b.x - v.pos.x, dy = b.y - v.pos.z, turn = Math.atan2(dy, dx) + S.gaze.lean - v.yaw, k = 1 - Math.exp(-dt * 1.5);
  v.yaw += Math.atan2(Math.sin(turn), Math.cos(turn)) * k; v.pitch += (Math.max(-0.45, Math.min(0.3, Math.atan2(b.z + 0.5 - v.pos.y - 1.62, Math.hypot(dx, dy)))) - v.pitch) * k;
}
const clear = (a, b) => !S.v.hidden(a, b), dark = () => state.hour >= 21 || state.hour < 5;
// Approcher une meute : celle qu'on nomme, sinon l'une des plus dures du coin. S'il fait jour, la nuit tombe ; si elle dort cette
// nuit, on va à la première où elle sort. On arrive là où on la voit venir, assez loin pour qu'elle ne sente personne.
let stalking = false;
async function stalk(which) {
  if (stalking || building || !S) return;
  stalking = true;
  try {
    const now = stamp(state.night, state.hour), first = tonight(now), times = dark() ? [null] : [];
    for (let n = 0; n < 12; n++) for (const h of [21.05, 23.05, 3.05]) if (stamp(first + n, h) > now) times.push([first + n, h]);
    for (const at of times) {
      const spot = await S.night.approach(at ? stamp(...at) : now, S.v.pos, which, S.stand, clear); if (!spot) continue;
      if (at) [state.night, state.hour] = at;
      for (const id of [S.zoneAt(spot.x, spot.y)?.id, S.night.packs[spot.pack].zone]) if (S.world.zoneById.get(id)?.risk === "pvp") S.v.consent.add(id);
      if (S.v.flying) S.v.fly(false);
      travel(spot.x, spot.y, spot.yaw); gaze(spot); S.hush = performance.now() + 3000; sync();
      return say(spot.name, `Niveau ${spot.level}, danger ${spot.moons} sur 3`, `Elles sentent à ${Math.round(spot.scent)} mètres. Reste là : elles passeront sans te sentir.`);
    }
    say("Aucune meute en vue", "D'ici, aucun point ne laisse voir ce chemin sans être senti.");
  } finally { stalking = false; }
}
// La prochaine nuit de cette humeur, juste avant qu'elle ne tombe.
async function until(mood) {
  const first = tonight(stamp(state.night, state.hour)), n = S.night.zones.length, z = S.night.index.get(wilds()), rows = await S.night.ahead(first, 60);
  for (let k = 0; k < 60; k++) if (rows[k * n + z] === mood) { if (k || !dark()) Object.assign(state, { night: first + k, hour: 20.9 }); return sync(); }
}
// La zone dont la page annonce la nuit : celle où l'on est, ou la plus proche où les meutes sortent.
const wilds = () => S.night.wild(S.v.pos.x, S.v.pos.z, S.zoneAt(S.v.pos.x, S.v.pos.z)?.id);

function travel(x, y, yaw, quiet) {
  S.v.put(x, y, yaw); S.v.seen = undefined; S.v.update(0, camera); S.flora.last.x = 1e9; S.zone = undefined;
  // Le sol fin arrive un instant plus tard : on repose le visiteur dessus.
  S.landing = performance.now() + (quiet ? 0 : 1500);
}

// ------------------------------------------------------------------------------------------ boucle

function resize() {
  const w = innerWidth, h = innerHeight; if (!S) return;
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, S.q.pixels) * clock.ratio); renderer.setSize(w, h, false); camera.aspect = w / h; camera.fov = w < h ? 68 : 58; camera.updateProjectionMatrix();
}
// Changer la taille efface l'image : on le fait juste avant de dessiner, jamais après.
addEventListener("resize", () => { clock.redo = true; if (sheet === "map") { resize(); S.map.draw(); } });
function frame(now) {
  requestAnimationFrame(frame);
  const dt = Math.min(0.06, (now - clock.last) / 1000 || 0.016); clock.last = now;
  if (!S || window.aelyraHold) return;
  if (sheet === "dungeons") return dungeonFrame(dt);
  if (sheet === "map") return;
  if (clock.redo) { clock.redo = false; resize(); }
  step(dt, now); draw();
  // Résolution adaptative : l'image reste fluide sur une petite carte graphique.
  clock.frames++; clock.slow += dt;
  if (clock.slow > 1.5) { clock.fps = clock.frames / clock.slow; if (!building) { if (clock.fps < 26 && clock.ratio > 0.55) { clock.ratio *= 0.85; clock.redo = true; } else if (clock.fps > 55 && clock.ratio < 1) { clock.ratio = Math.min(1, clock.ratio * 1.1); clock.redo = true; } } clock.frames = clock.slow = 0; }
}
function step(dt, now) {
  const { v, sky, terrain, titan, water, flora, grass, drift, builds, life } = S;
  shared.time.value = (now / 1000) % 3600; life.now = shared.time.value;
  if (state.flow && !building) pass(state, dt);
  const zone = S.zoneAt(v.pos.x, v.pos.z), calm = zone?.biome || "molt";
  shared.wind.value = { crown: 1.5, star: 1.7, bridgehead: 1.7, suture: 1.3, gallery: 0.4, fold: 0.6 }[calm] || 1;
  if (S.gaze && !building) follow(dt);
  v.update(building ? 0 : dt, camera);
  if (S.flight) glide(building ? 0 : dt);
  if (S.landing > now && !v.flying) { const f = v.floor(v.pos.x, v.pos.z, 1e9); if (Math.abs(f - v.pos.y) < 6) v.pos.y = Math.max(f, v.pos.y); }
  sky.update(state.hour, calm, camera.position, v.pos, dt, state.cloud);
  terrain.update(camera.position); water.update(camera.position); builds.update(camera.position); flora.update(camera, camera.position); grass.update(camera.position, v.pos); drift?.update(camera.position, S.season, calm);
  S.night.clock(building ? 0 : dt, state.night, state.hour, state.flow, camera.position);
  life.update(dt, state.hour, v.pos, v.flying, S.q.life); titan.update(dt);
  // La saison choisie arrive en quelques secondes, en passant par les autres : on voit les feuilles tourner, puis tomber.
  if (S.season !== state.season) { const left = (state.season - S.season + 4) % 4; S.season = left <= dt * 0.45 ? state.season : (S.season + dt * 0.45) % 4; flora.season(S.season); flora.last.x = 1e9; }
  S.cooldown = Math.max(0, S.cooldown - dt);
  const rota = Math.floor(state.hour / 6); if (rota !== S.rota) { if (S.rota !== undefined) builds.finds(rota); S.rota = rota; }
  arches(dt); hud(zone, now);
}
function draw() { renderer.info.reset(); renderer.render(S.scene, camera); }

function arches(dt) {
  const v = S.v; S.near = null;
  for (const a of S.builds.arches) {
    const d = Math.hypot(a.x - v.pos.x, a.y - v.pos.z), key = a.i * 2 + a.s;
    if (d < 9 && !S.found.has(key) && !v.flying) { S.found.add(key); state.found = [...S.found]; if (!state.tour) say("Arche-sœur trouvée", S.found.has(key ^ 1) ? "Les deux moitiés se répondent." : "Il manque son autre moitié."); }
    const open = (state.tour || (S.found.has(key) && S.found.has(key ^ 1))) && !S.cooldown;
    a.open.value += ((open ? 1 : 0.12) - a.open.value) * Math.min(1, dt * 2);
    if (d < 6.5) S.near = { type: "arch", a, open };
  }
}

// ------------------------------------------------------------------------------------------ interface

let bannerOff = 0;
function say(title, line, more = "", pvp = false) { const b = $("banner"); b.children[0].textContent = title; b.children[1].textContent = line; b.children[2].textContent = more; b.classList.toggle("pvp", pvp); b.classList.add("on"); clearTimeout(bannerOff); bannerOff = setTimeout(() => b.classList.remove("on"), 5200); }
const range = z => z.levels[0] === z.levels[1] ? `Niveau ${z.levels[0]}` : `Niveaux ${z.levels[0]} à ${z.levels[1]}`;
function area(x, y) { let best = null, low = 1e9; for (const a of S.world.subareas) { const d = Math.hypot(a.p[0] - x, a.p[1] - y); if (d < Math.min(a.r, 170) && d < low) { low = d; best = a; } } for (const p of S.world.places) if (Math.hypot(p.p[0] - x, p.p[1] - y) < p.r + 6) return p.name; return best?.name; }
// Les lunes du danger, d'une à trois.
function moons(n) { const s = document.createElement("span"); s.className = "moons"; s.dataset.n = n; s.setAttribute("role", "img"); s.setAttribute("aria-label", `Danger de la nuit : ${n} lune${n > 1 ? "s" : ""} sur 3`); for (let i = 0; i < 3; i++) { const m = document.createElement("i"); if (i >= n) m.className = "off"; s.append(m); } return s; }
function hud(zone, now) {
  const v = S.v, id = zone?.id || "sea", night = S.night, level = zone ? night.moonsOf(id) : 0, mood = zone && night.moodOf(id), quiet = S.flight || now < (S.hush || 0);
  // Chaque veille s'annonce : on sait toujours quand les meutes sortent, et si l'on est à l'abri.
  if (night.watch >= 0 && night.watch !== S.watch) {
    const w = T.night.watches[night.watch];
    if (S.watch !== undefined && !building && !quiet) say(w.name, w.line, night.watch < 1 || night.watch > 4 || !zone ? "" : mood ? `${mood.name}. ${mood.line}` : "Ici, tu es à l'abri.");
    S.watch = night.watch;
  }
  if (id !== S.zone) {
    if ((S.zone !== undefined || !building) && !quiet) { if (zone) say(zone.name, `${range(zone)} · ${RISK[zone.risk][0]}`, level && mood ? `${mood.name}, danger ${level} sur 3` : S.moods.get(zone.biome), zone.risk === "pvp"); }
    const was = S.world.zoneById.get(S.zone); if (was?.risk === "pvp" && zone?.risk !== "pvp") { v.consent.delete(was.id); S.cooldown = 120; }
    S.zone = id;
  }
  if ((S.tick = (S.tick || 0) + 1) % 8 === 0) {
    const spot = zone && area(v.pos.x, v.pos.z), key = `${spot}|${id}|${night.watch}|${level}|${mood?.id}`;
    if (key !== S.note) {
      S.note = key; $("where-name").textContent = spot || zone?.name || "La mer";
      const n = $("where-note"); n.textContent = "";
      if (zone) { const r = document.createElement("span"); r.className = "risk"; r.style.background = RISK[zone.risk][1]; r.textContent = RISK[zone.risk][0]; if (spot && spot !== zone.name) n.append(zone.name, document.createElement("br")); n.append(`${range(zone)} `, r); }
      if (zone && night.watch > 0) { n.append(document.createElement("br"), T.night.watches[night.watch].name); if (level) n.append(" ", moons(level)); else if (!mood) n.append(", à l'abri"); else if (night.watch === 1) n.append(`, ${mood.name.toLowerCase()} à venir`); }
    }
    S.map.small(v.pos.x, v.pos.z, v.yaw);
    $("pad-fly").textContent = v.flying ? "Marcher" : "Voler";
  }
  prompt(); tag(now);
}
function act() {
  const v = S.v, near = (p, r) => Math.hypot(p[0] - v.pos.x, p[1] - v.pos.z) < r && Math.abs(p[2] - v.pos.y) < 5;
  if (S.near) {
    const { a, open } = S.near, w = S.world.arches[a.i], there = S.world.zoneById.get(a.s ? w.zone_a : w.zone_b).name;
    if (S.cooldown) return { text: `L'arche reste muette encore ${Math.ceil(S.cooldown)} secondes : tu sors d'une zone de combat entre joueurs.` };
    if (!open) return { text: S.found.has(a.i * 2 + a.s ^ 1) ? "L'arche s'éveille." : "L'écaille se souvient de son autre moitié. Il faut la trouver à pied." };
    return { text: `Arche-sœur vers ${there}`, label: "Passer", go() { const p = a.s ? w.a : w.b; travel(p[0] - Math.cos(p[3]) * 5, p[1] - Math.sin(p[3]) * 5, p[3] + Math.PI); } };
  }
  for (const d of S.world.doors) if (Math.hypot(d.p[0] - v.pos.x, d.p[1] - v.pos.z) < 8) return { text: d.name, label: "Voir le donjon", go() { open("dungeons", S.world.dungeons.findIndex(q => q.id === d.id && (!q.face || q.face === S.world.faces.sluice_square))); } };
  for (const f of S.builds.active || []) if (near(f.p, 2.6)) { const item = T.items.records.find(i => i.id === f.item); return { text: `${{ cache: "Coffret de mue", relic: "Écho d'objet", marvel: "Merveille" }[f.tier]} : ${item?.name || f.item}`, label: "Prendre", go() { S.builds.take(f); S.taken++; say(item?.name || "Trouvaille", { cache: "Coffret de mue", relic: "Écho d'objet", marvel: "Merveille" }[f.tier], "Dans le jeu, le serveur décide seul de ce qui est caché ici."); } }; }
  for (const r of S.world.ruins) if (near(r.inscription, 3)) return { text: `Stèle : ${r.name}` };
  if (S.night.hunters) return { text: "Une meute t'a senti. Éloigne-toi de son chemin : elle renonce vite." };
  if (S.v.notice === "water") return { text: "Trop profond pour marcher. La touche F permet de survoler." };
  if (S.v.notice === "steep") return { text: "Trop raide ici. Il faut trouver un autre passage." };
  if (vigil && !v.flying && !S.night.close(v.pos.x, v.pos.z, 170).length) return S.night.watch === 1 ? null : { text: dark() ? "Aucune meute près d'ici." : "Les meutes dorment jusqu'à 21 h.", label: "Approcher une meute", go: () => stalk() };
  return null;
}
function prompt() { const a = act(), box = $("prompt"); S.action = a; box.hidden = !a || !!sheet; if (!a) return; if ($("prompt-text").textContent !== a.text) $("prompt-text").textContent = a.text; $("prompt-go").hidden = !a.label; if (a.label) $("prompt-go").textContent = touch ? a.label : `${a.label} (E)`; }
const spot = new THREE.Vector3();
function tag() {
  const c = S.life.closest, t = $("tag"); if (!c || sheet || $("banner").classList.contains("on")) { t.hidden = true; return; }
  spot.set(c.b.x, c.top, c.b.y).project(camera);
  if (spot.z > 1 || Math.abs(spot.x) > 0.95 || Math.abs(spot.y) > 0.9) { t.hidden = true; return; }
  const coat = c.s.strains[c.b.strain], text = `${c.s.name}${coat ? `, robe ${coat[0]}` : ""}, niv. ${c.level}`, key = `${text}|${c.moons || 0}`;
  if (t.dataset.key !== key) { t.dataset.key = key; t.textContent = text; if (c.moons) t.append(" ", moons(c.moons)); }
  t.className = c.foe ? "tag foe" : "tag"; t.hidden = false;
  t.style.transform = `translate(${Math.max(110, Math.min(innerWidth - 110, Math.round((spot.x + 1) / 2 * innerWidth)))}px, ${Math.max(112, Math.round((1 - spot.y) / 2 * innerHeight))}px) translate(-50%, -100%)`;
}
function ask(z) {
  const d = $("consent"); if (d.open || performance.now() < (S.refused || 0)) return;
  d.querySelector("h2").textContent = z.name;
  $("consent-text").textContent = `Zone de combat entre joueurs, ${range(z).toLowerCase()}. Ici, tout le monde peut attaquer tout le monde, et les monstres sont les plus durs de l'île. L'abri le plus proche est à ${Math.max(1, Math.round(z.retreat_s / 60))} min de marche. En sortant, les Arches-sœurs restent fermées 120 secondes. Dans cet aperçu, il n'y a personne d'autre.`;
  S.v.keys.clear(); S.v.stick.x = S.v.stick.y = 0; d.showModal(); $("consent-no").focus();
  $("consent-yes").onclick = () => { S.v.consent.add(z.id); d.close(); }; $("consent-no").onclick = () => { S.refused = performance.now() + 1500; d.close(); };
}
function open(name, arg) {
  if (sheet === name && arg === undefined) return close();
  close(); sheet = name; $(name).hidden = false; S.v.keys.clear(); S.v.locked = $(name).classList.contains("full");
  if (name === "map") { S.map.me = { x: S.v.pos.x, y: S.v.pos.z, yaw: S.v.yaw }; $("map-card").hidden = true; S.map.open(S.v.pos.x, S.v.pos.z); }
  if (name === "dungeons") dungeon(arg ?? 1);
  if (name === "weather") sync();
  if (name === "help") $("stats").textContent = `${Math.round(clock.fps)} images par seconde ici, ${(renderer.info.render.triangles / 1000).toFixed(0)} 000 triangles, ${renderer.info.render.calls} appels. Mesure de cet aperçu sur cet appareil, pas du jeu.`;
  $(name).querySelector("[data-close]").focus({ preventScroll: true });
}
function close() { if (!sheet) return; $(sheet).hidden = true; sheet = null; if (S) S.v.locked = false; clock.last = performance.now(); if (maquette) clock.redo = true; }

// ------------------------------------------------------------------------------------------ donjons

let maquette = null, rule = 0;
const wet = { cle_et_saut: "clé et saut", herse_et_levier: "herse et levier", deux_routes: "deux routes" };
async function dungeon(i, seed = 0) {
  rule = Math.max(0, i); maquette ||= new Maquette(); maquette.link = S.link;
  $("dungeon-pick").value = rule;
  const p = await maquette.show(rule, seed), n = p.rooms.length;
  $("dungeon-proof").textContent = `${n} pièces, ${p.encounters} combats, ${p.keys} clé${p.keys > 1 ? "s" : ""}, ${p.levers} levier${p.levers > 1 ? "s" : ""}. ${p.proof.ok ? `Prouvé terminable : ${p.proof.states} situations explorées, aucune impasse.` : "Refusé par le contrôle."} La lumière suit le chemin jusqu'au gardien.`;
  const kinds = [...new Set(p.rooms.map(r => r.kind))]; $("dungeon-key").replaceChildren(...kinds.map(k => { const li = document.createElement("li"), i = document.createElement("i"); i.style.background = `#${ROOM[k][1].toString(16).padStart(6, "0")}`; li.append(i, ROOM[k][0]); return li; }));
  void wet;
}
function dungeonFrame(dt) {
  if (!maquette?.plan) return;
  const c = $("dungeon-canvas"), w = c.clientWidth, h = c.clientHeight, r = Math.min(devicePixelRatio || 1, 2);
  if (c.width !== Math.round(w * r) || c.height !== Math.round(h * r)) { c.width = Math.round(w * r); c.height = Math.round(h * r); }
  shared.night.value = 0.8; maquette.update(dt, w, h);
  // La fiche occupe un coin : le donjon se centre dans la place qui reste.
  const card = $("dungeons").querySelector(".card").getBoundingClientRect(); if (w > h) maquette.camera.setViewOffset(w, h, -card.right / 2.4, 0, w, h); else maquette.camera.setViewOffset(w, h, 0, card.height / 2.4, w, h);
  renderer.setPixelRatio(r); renderer.setSize(w, h, false); const s = renderer.shadowMap.enabled; renderer.shadowMap.enabled = false; renderer.render(maquette.scene, maquette.camera); renderer.shadowMap.enabled = s;
  c.getContext("2d").drawImage(renderer.domElement, 0, 0, c.width, c.height);
}
{ const c = $("dungeon-canvas"), down = new Map();
  c.addEventListener("pointerdown", e => { down.set(e.pointerId, [e.clientX, e.clientY]); c.setPointerCapture(e.pointerId); });
  c.addEventListener("pointermove", e => { const p = down.get(e.pointerId); if (!p || !maquette) return; if (down.size === 2) { const [a, b] = [...down.values()], was = Math.hypot(a[0] - b[0], a[1] - b[1]); p[0] = e.clientX; p[1] = e.clientY; maquette.far = Math.max(25, Math.min(420, maquette.far * was / Math.max(1, Math.hypot(a[0] - b[0], a[1] - b[1])))); return; } maquette.turn += (e.clientX - p[0]) * 0.006; maquette.tilt = Math.max(0.2, Math.min(1.5, maquette.tilt + (e.clientY - p[1]) * 0.005)); p[0] = e.clientX; p[1] = e.clientY; });
  for (const t of ["pointerup", "pointercancel"]) c.addEventListener(t, e => down.delete(e.pointerId));
  c.addEventListener("wheel", e => { e.preventDefault(); if (maquette) maquette.far = Math.max(25, Math.min(420, maquette.far * Math.exp(Math.sign(e.deltaY) * 0.12))); }, { passive: false }); }

// ------------------------------------------------------------------------------------------ réglages

function proofs() {
  const w = S.world, n = a => a.length.toLocaleString("fr-FR");
  $("seed").value = state.seed;
  $("counts").textContent = `${S.flora.treeCount.toLocaleString("fr-FR")} arbres, ${n(w.ruins)} ruines, ${n(w.herds)} troupeaux, ${n(w.camps)} camps, ${n(w.finds)} emplacements de trouvailles, ${n(w.nodes)} ressources, ${n(w.arches)} paires d'arches. Empreinte ${w.fingerprint}.`;
  $("checks").replaceChildren(...w.checks.map(c => { const li = document.createElement("li"); li.textContent = c.text; li.className = c.ok ? "" : "bad"; return li; }));
  const pick = $("dungeon-pick"), faces = { anchor: "l'Ancre", terraces: "les terrasses", two_decks: "les deux étages", drowned: "les toits noyés" };
  pick.replaceChildren(...w.dungeons.map((d, i) => new Option(d.face ? `${d.name === d.id ? "Vannes-Basses" : d.name}, ${faces[d.face]}` : d.name, i)));
  $("face").replaceChildren(...Object.values(faces).map((f, i) => new Option(f[0].toUpperCase() + f.slice(1), i))); $("face").value = state.face;
}
const clockText = h => `${String(Math.floor(h) % 24).padStart(2, "0")} h ${String(Math.floor(h % 1 * 60)).padStart(2, "0")}`;
function sync() { $("hour").value = state.hour; $("hour-out").textContent = clockText(state.hour); $("tide").value = state.tide; $("tide-out").textContent = state.tide < -1.6 ? "basse" : state.tide > 0.4 ? "haute" : "mi-marée"; $("flow").checked = state.flow; $("cloud").value = state.cloud; $("tour").checked = state.tour; for (const b of $("seasons").children) b.setAttribute("aria-pressed", String(+b.dataset.s === Math.round(state.season) % 4));
  if (!S?.night) return;
  const zone = wilds(), mood = S.night.moodOf(zone); $("tonight").textContent = mood ? `${dark() ? "Cette nuit" : "Ce soir"}, ${S.world.zoneById.get(zone).name} : ${mood.name.toLowerCase()}. ${mood.line}` : "";
  for (const b of $("nights").children) b.setAttribute("aria-pressed", String(b.dataset.id === mood?.id));
}
T.night.moods.forEach((m, i) => { const b = document.createElement("button"); b.type = "button"; b.dataset.id = m.id; b.textContent = m.name; b.onclick = () => until(i); $("nights").append(b); });
$("stalk").onclick = () => { close(); stalk(); };
T.flora.seasons.forEach((s, i) => { const b = document.createElement("button"); b.type = "button"; b.dataset.s = i; b.textContent = s[0].toUpperCase() + s.slice(1); b.onclick = () => { state.season = i; sync(); }; $("seasons").append(b); });
$("hour").oninput = e => { state.hour = +e.target.value % 24; sync(); }; $("tide").oninput = e => { state.tide = +e.target.value; shared.tide.value = state.tide; sync(); }; $("cloud").oninput = e => { state.cloud = +e.target.value; };
$("flow").onchange = e => { state.flow = e.target.checked; }; $("tour").onchange = e => { state.tour = e.target.checked; };
setInterval(() => { if (sheet === "weather") sync(); }, 500);
for (const [k, label] of [["place", "Lieux"], ["arch", "Portails"], ["dungeon", "Donjons"], ["ruin", "Ruines"], ["gate", "Seuils"], ["camp", "Monstres"], ["pack", "Meutes de nuit"], ["herd", "Troupeaux"], ["plot", "Terrains"]]) { const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.setAttribute("aria-pressed", String(["place", "arch", "dungeon", "ruin", "gate"].includes(k) || (vigil && k === "pack"))); b.onclick = () => { const s = S.map.show, on = !s.has(k); on ? s.add(k) : s.delete(k); b.setAttribute("aria-pressed", String(on)); S.map.draw(); }; $("map-filters").append(b); }
$("map-card").querySelector("button").onclick = () => { const m = S.map.pick; if (!m) return; if (m.type === "pack") { close(); return stalk(m.pack); } const [x, y, yaw] = m.go; close(); const z = S.zoneAt(x, y); if (z?.risk === "pvp") S.v.consent.add(z.id); travel(x, y, yaw ?? Math.atan2(m.y - y, m.x - x)); };
Object.keys(PROFILES).forEach(k => $("quality").append(new Option(k[0].toUpperCase() + k.slice(1), k))); $("quality").value = state.quality;
$("quality").onchange = e => { state.quality = e.target.value; keep(); close(); run(); };
$("dungeon-pick").onchange = e => dungeon(+e.target.value); $("dungeon-new").onclick = () => dungeon(rule, 1 + Math.floor(Math.random() * 1e9));
$("seed-form").onsubmit = e => { e.preventDefault(); const n = parseInt($("seed").value, 10); if (!(n > 0)) return; state.seed = n; state.at = null; state.found = []; close(); run(); };
$("face").onchange = e => { state.face = +e.target.value; keep(); const at = S.world.places.find(p => p.id === "sluice_square"); state.at = [at.p[0] - 60, at.p[1] - 40, 0.6]; close(); run(); };
document.querySelectorAll("[data-open]").forEach(b => { b.onclick = () => open(b.dataset.open); }); document.querySelectorAll("[data-close]").forEach(b => { b.onclick = close; });
$("mini").onclick = () => open("map"); $("again").onclick = () => { close(); arrive(); }; $("prompt-go").onclick = () => S.action?.go?.();
addEventListener("keydown", e => {
  if (e.target.closest?.("input,select,textarea,dialog") || !S || building) return;
  if (e.key === "Escape") return close();
  if (sheet && $(sheet).classList.contains("full") && e.code !== "KeyM") return;
  if (e.code === "KeyM" || e.key === "m" || e.key === "M") open("map"); else if (e.code === "KeyF") S.v.fly(!S.v.flying); else if (e.code === "KeyE") S.action?.go?.();
});
{ const s = $("stick"), knob = s.firstElementChild; let id = null;
  const move = e => { const b = s.getBoundingClientRect(), r = b.width / 2; let x = (e.clientX - b.left - r) / r, y = (e.clientY - b.top - r) / r; const l = Math.hypot(x, y); if (l > 1) { x /= l; y /= l; } S.v.stick.x = x; S.v.stick.y = y; knob.style.transform = `translate(${x * 34}px, ${y * 34}px)`; };
  s.addEventListener("pointerdown", e => { id = e.pointerId; s.setPointerCapture(id); move(e); }); s.addEventListener("pointermove", e => { if (e.pointerId === id) move(e); });
  for (const t of ["pointerup", "pointercancel"]) s.addEventListener(t, () => { id = null; if (S) S.v.stick.x = S.v.stick.y = 0; knob.style.transform = ""; });
  $("pad-jump").onpointerdown = () => { if (S.v.flying) S.v.rise = 0.7; else S.v.jump(); }; for (const t of ["onpointerup", "onpointercancel", "onpointerleave"]) $("pad-jump")[t] = () => { S.v.rise = 0; };
  $("pad-run").onclick = e => { S.v.running = !S.v.running; e.currentTarget.setAttribute("aria-pressed", String(S.v.running)); }; $("pad-fly").onclick = () => S.v.fly(!S.v.flying); }

let good = { seed: 813, face: 0 };
function run() {
  return build().then(() => { good = { seed: state.seed, face: state.face }; sync(); }).catch(e => {
    building = false; console.error(e);
    $("loading").classList.remove("gone"); $("loading").hidden = false; $("loading").querySelector("h1").textContent = `L'île ${state.seed} est refusée`; $("stage-name").textContent = String(e.message || e);
    if (state.seed === good.seed && state.face === good.face) return;
    // On revient à la dernière île qui passait tous les contrôles.
    Object.assign(state, good); setTimeout(() => { $("loading").querySelector("h1").textContent = "Oréa se construit"; run(); }, 3600);
  });
}
$("stage").addEventListener("webglcontextlost", e => { e.preventDefault(); $("loading").classList.remove("gone"); $("loading").hidden = false; $("loading").querySelector("h1").textContent = "L'image s'est arrêtée"; $("stage-name").textContent = "La carte graphique manque de mémoire. Recharge la page, puis choisis une qualité plus basse dans Aide."; });
requestAnimationFrame(frame);
const hot = window.claude?.hot, start = d => { Object.assign(state, d?.carte || {}); return run(); };
hot?.ready ? hot.ready(start) : start(hot?.data);
// Prise en main pour les essais automatiques.
window.aelyra = { state, get S() { return S; }, camera, arrive, renderer, clock, travel, open, close, step, draw, settle, shared, THREE, get building() { return building; } };
