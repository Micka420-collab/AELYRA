// Visionneuse de donjon : la maquette entière, le chemin prouvé, et des tirages à volonté.
import * as THREE from "./lib/three.module.min.js";
import { builtMaterial, geometryOf, shared } from "./look.js";

const ROOM = { entrance: ["Entrée", 0x4fa38b], passage: ["Passage", 0x9aa39a], arena: ["Combat", 0xb8563e], boss: ["Gardien final", 0x8f2230], key: ["Clé", 0xe2ae3c], lever: ["Levier", 0xc98534], cache: ["Coffre", 0xd9c06a], lore: ["Récit", 0x6c86b8], secret: ["Pièce cachée", 0x8a66b0], hub: ["Carrefour", 0x74968a] };
export { ROOM };

export class Maquette {
  constructor(link) {
    this.link = link; this.scene = new THREE.Scene(); this.scene.background = new THREE.Color(0x16211f);
    this.camera = new THREE.PerspectiveCamera(42, 1, 0.5, 1200);
    this.sun = new THREE.DirectionalLight(0xffe2b8, 2.4); this.sun.position.set(60, 120, 40); this.scene.add(this.sun, new THREE.HemisphereLight(0xbfd8d2, 0x3a3128, 1.5));
    this.material = builtMaterial(); this.material.side = THREE.FrontSide;
    this.turn = 0.7; this.tilt = 0.95; this.far = 150; this.aim = new THREE.Vector3(); this.clock = 0;
  }
  async show(rule, seed) {
    const { plan } = await this.link.ask("dungeon", { rule, seed }), m = await this.link.ask("dungeonMesh");
    if (this.group) { this.scene.remove(this.group); this.group.traverse(o => o.geometry?.dispose()); }
    this.plan = plan; this.group = new THREE.Group(); this.scene.add(this.group);
    const mesh = new THREE.Mesh(geometryOf(m), this.material); this.group.add(mesh);
    const c = plan.cell_m, s = plan.rooms[plan.start], ox = (s.at[0] + s.at[2] / 2) * c, oy = (s.at[1] + s.at[3] / 2) * c, oz = s.z;
    this.mid = plan.rooms.map(r => new THREE.Vector3((r.at[0] + r.at[2] / 2) * c - ox, r.z - oz, (r.at[1] + r.at[3] / 2) * c - oy));
    // Un tapis de couleur par pièce : on lit la structure d'un coup d'œil.
    plan.rooms.forEach((r, i) => {
      // Les salles de combat ont les angles coupés : leur tapis aussi.
      const w = r.at[2] * c - 0.5, d = r.at[3] * c - 0.5, cut = ["arena", "boss"].includes(r.kind) ? 0.29 : 0, shape = new THREE.Shape([[-0.5 + cut, -0.5], [0.5 - cut, -0.5], [0.5, -0.5 + cut], [0.5, 0.5 - cut], [0.5 - cut, 0.5], [-0.5 + cut, 0.5], [-0.5, 0.5 - cut], [-0.5, -0.5 + cut]].map(([x, y]) => new THREE.Vector2(x * w, y * d))), g = new THREE.ShapeGeometry(shape); g.rotateX(-Math.PI / 2); const t = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: ROOM[r.kind][1], transparent: true, opacity: 0.5, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 })); t.position.copy(this.mid[i]); t.position.y += 0.06; this.group.add(t); });
    this.route = this.walk(plan);
    this.lamp = new THREE.PointLight(0xffc36b, 260, 34, 1.8); this.spark = new THREE.Mesh(new THREE.SphereGeometry(0.9, 16, 12), new THREE.MeshBasicMaterial({ color: 0xffd88a })); this.group.add(this.lamp, this.spark);
    const box = new THREE.Box3().setFromObject(mesh); box.getCenter(this.aim); this.far = Math.max(60, box.getSize(new THREE.Vector3()).length() * 0.95); this.clock = 0;
    return plan;
  }
  // Rejoue la partie : on ouvre ce qu'on peut, on ramasse clés et leviers, jusqu'au gardien.
  walk(plan) {
    const n = plan.rooms.length, keys = new Set(), levers = new Set(), won = new Set(), opened = new Set(), done = new Set([plan.start]), c = plan.cell_m, s = plan.rooms[plan.start], ox = (s.at[0] + s.at[2] / 2) * c, oy = (s.at[1] + s.at[3] / 2) * c;
    let here = plan.start, tide = 0; const line = [this.mid[here].clone()], take = r => { const q = plan.rooms[r]; if (q.key !== undefined) keys.add(q.key); if (q.lever !== undefined) levers.add(q.lever); if (q.encounter !== undefined) won.add(q.encounter); done.add(r); };
    take(here);
    const pass = (l, from) => { const ahead = l.a === from; switch (l.kind) { case "open": case "secret": return true; case "key": return keys.has(l.arg); case "lever": return levers.has(l.arg); case "cleared": return won.has(l.arg); case "drop": return ahead; case "shortcut": case "lift": return !ahead || opened.has(l); case "low_tide": return tide === 0; case "high_tide": return tide === 1; } return true; };
    const reach = () => { const from = Array(n).fill(null), q = [here]; from[here] = -1; for (const r of q) for (const l of plan.links) { const to = l.a === r ? l.b : l.b === r ? l.a : -1; if (to >= 0 && from[to] === null && pass(l, r)) { from[to] = [r, l]; q.push(to); } } return [from, q]; };
    for (let guard = 0; guard < 200 && here !== plan.boss; guard++) {
      let [from, q] = reach();
      const use = q.filter(r => !done.has(r) && r !== plan.boss && ["key", "lever", "arena"].includes(plan.rooms[r].kind)), any = q.filter(r => !done.has(r) && r !== plan.boss);
      let goal = q.includes(plan.boss) && !use.length ? plan.boss : use[0] ?? (q.includes(plan.boss) ? plan.boss : any[0]);
      if (goal === undefined) { const basin = q.find(r => plan.rooms[r].tide_switch); if (basin === undefined) break; tide = 1 - tide; if (basin !== here) goal = basin; else continue; }
      const steps = []; for (let r = goal; from[r] !== -1 && from[r]; r = from[r][0]) steps.unshift([r, from[r][1], from[r][0]]);
      for (const [r, l, was] of steps) { const cells = []; for (let i = 0; i < l.path.length; i += 2) cells.push([l.path[i], l.path[i + 1]]); if (l.b === was) cells.reverse(); const z0 = this.mid[was].y, z1 = this.mid[r].y; cells.forEach(([x, y], i) => line.push(new THREE.Vector3((x + 0.5) * c - ox, z0 + (z1 - z0) * (i + 1) / (cells.length + 1), (y + 0.5) * c - oy))); if (["shortcut", "lift"].includes(l.kind)) opened.add(l); line.push(this.mid[r].clone()); take(r); }
      here = goal;
    }
    const at = [0]; for (let i = 1; i < line.length; i++) at.push(at[i - 1] + line[i].distanceTo(line[i - 1]));
    return { line, at, length: at[at.length - 1], finished: here === plan.boss };
  }
  update(dt, w, h) {
    this.camera.aspect = w / h; const wide = Math.min(1, w / h * 0.9); this.camera.updateProjectionMatrix();
    const f = this.far / wide, c = Math.cos(this.tilt);
    this.camera.position.set(this.aim.x + Math.cos(this.turn) * c * f, this.aim.y + Math.sin(this.tilt) * f, this.aim.z + Math.sin(this.turn) * c * f); this.camera.lookAt(this.aim);
    if (!this.route) return;
    this.clock = (this.clock + dt * 26) % (this.route.length + 40);
    const d = Math.min(this.clock, this.route.length), { at, line } = this.route; let i = 1; while (i < at.length - 1 && at[i] < d) i++;
    const t = line.length > 1 ? (d - at[i - 1]) / Math.max(0.01, at[i] - at[i - 1]) : 0, p = line.length > 1 ? line[i - 1].clone().lerp(line[i], Math.min(1, Math.max(0, t))) : line[0];
    this.spark.position.copy(p).y += 1.6; this.lamp.position.copy(p).y += 4;
    void shared;
  }
}
