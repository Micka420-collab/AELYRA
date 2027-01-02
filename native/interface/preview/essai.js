// Page d'essai : ouvre les écrans, traduit clavier, manette, souris et doigt en gestes, affiche ce que dit le C++.
//
// Chaque écran a un module dans essais/ : ses données, son panneau d'essai et `repondre(jeu, verbe, args)`, qui joue le rôle du
// serveur. Il rend une raison en français pour refuser, "" pour accepter, null quand aucune réponse n'est attendue.
// `jeu.monde` est l'état commun aux écrans, `jeu.heure()` l'heure du monde. tests/interface/parite.mjs rejoue ces modules sans page.
import { ACT, MOUSE, Ecran, Moteur } from "./ecran.js";
import { wasm } from "./moteur.js";
import { essais } from "./essais.js";
import { demander } from "./serveur.js";

const $ = id => document.getElementById(id), vue = $("vue");
const json = async url => { const r = await fetch(url); if (!r.ok) throw new Error(`${url} : ${r.status}`); return r.json(); };
const calme = { get matches() { return matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.classList.contains("calme"); } };
let moteur, fiches, art, ecran, essai, ouvert = false;
const debut = performance.now();
const montes = new Map();                                   // écrans déjà construits
let dits = null, premiers = [];                             // ce que reçoit l'écran qui s'ouvre : tools/interface/vitrine.mjs l'enregistre

// Ce que voit un module d'essai.
const jeu = {
  volume: 1,                                                // des sons de la page, réglé par l'écran des réglages
  vise: [],                                                 // ce que l'écran demandé doit montrer : suite de `ouvrir_ecran`
  monde: {},                                                // partagé entre les écrans : or, compte, sac, niveau (tools/interface/partie.py)
  feed: (quoi, donnee) => { moteur.feed(quoi, donnee); dits?.push([quoi, structuredClone(donnee)]); },
  montrer: () => montrer(),
  dire: texte => dire(texte),
  heure: () => Math.floor(jeu.monde.heure + (performance.now() - debut) / 1000),
  avancer(secondes) { jeu.monde.heure += secondes; moteur.clock(jeu.heure()); essai.temps?.(jeu); montrer(); },   // fait passer du temps d'un coup
  widget: nom => ecran.named.get(nom),
};

function montrer() {
  let vers = "";
  for (let tour = 0; tour < 8; tour++) {                    // une réponse peut entraîner un nouvel affichage
    const r = moteur.poll();
    ecran.apply(r.changes);
    if (r.scene !== undefined) essai.scene?.(jeu, r.scene);   // ce que l'écran montre du monde, quand cela change
    for (const c of r.cues) signal(c);
    if (r.edit) { const c = ecran.named.get(r.edit); c?.focus(); c?.select(); }
    if (r.closing) { ecran.root.classList.add("absent"); ouvert = false; $("etat").textContent = `Écran fermé. Touche l’image ou appuie sur ${essai.touche.slice(3)} pour le rouvrir.`; return; }
    if (!r.requests.length) { if (vers) ouvrir(vers); return; }
    for (const [verbe, ...args] of r.requests) {
      if (verbe === "ouvrir_ecran") { if (essais.some(e => e.ecran === args[0])) { vers = args[0]; jeu.vise = args.slice(1); } else dire(`Le jeu ouvrirait ici l’écran « ${args[0]} ».`); continue; }
      const raison = demander(essai, jeu, verbe, args);
      if (raison === undefined) throw new Error(`demande sans réponse : ${verbe}`);
      if (raison !== null) moteur.answer(verbe, !raison, raison);
    }
  }
}
function dire(texte) { $("etat").textContent = texte; clearTimeout(dire.t); dire.t = setTimeout(() => { if (ouvert) $("etat").textContent = ""; }, 2600); }

async function ouvrir(nom) {
  const suivant = essais.find(e => e.ecran === nom), neuf = !montes.has(nom);
  if (neuf) {
    const donnees = await json(`donnees/${nom}.json`), e = new Ecran(fiches[nom], art);
    montes.set(nom, { ecran: e, donnees });
    for (const [, x] of suivant.pages || []) { const c = document.createElement("div"); c.className = "cran"; c.x = x; e.root.append(c); }
    e.root.addEventListener("input", ev => { const champ = ev.target.dataset.nom; if (champ) { moteur.type(champ, ev.target.value); montrer(); } });
  }
  ecran?.root.remove();
  essai = suivant; ecran = montes.get(nom).ecran; ouvert = true;
  ecran.root.classList.remove("absent"); vue.append(ecran.root); $("etat").textContent = "";
  dits = [];
  moteur.open(nom); moteur.clock(jeu.heure());
  if (neuf) await essai.demarrer(jeu, montes.get(nom).donnees);
  else essai.revenir?.(jeu);                                // ce qui a pu changer depuis un autre écran
  $("aide").textContent = essai.aide || "";
  $("reglages").replaceChildren(); essai.panneau?.(jeu, $("reglages"));
  $("pages").replaceChildren(...(essai.pages || []).map(([titre], i) => { const b = document.createElement("button"); b.textContent = titre; b.onclick = () => tourner(i); return b; }));
  for (const b of $("ecrans").children) b.setAttribute("aria-current", b.dataset.ecran === nom);
  jeu.vise = [];
  montrer(); cadrer();
  premiers = dits; dits = null;
}

// ---------------------------------------------------------------- Taille : 1536 × 864, agrandie sans déformation
function cadrer() {
  const boite = ecran.root.querySelector('[data-nom="Cadrage"] > .SizeBox'), W = innerWidth, droit = W / innerHeight < 1 && !!essai.pages;
  document.body.classList.toggle("pages", droit);
  const H = vue.clientHeight, k = droit ? Math.min(W / 440, H / 700) : Math.min(W / 1536, H / 864);
  ecran.root.style.width = droit ? `${1536 * k}px` : "";
  boite.style.transform = `translate(${droit ? 0 : (W - 1536 * k) / 2}px, ${(H - 864 * k) / 2}px) scale(${k})`;
  for (const c of ecran.root.querySelectorAll(".cran")) { c.style.left = `${c.x * k}px`; c.style.width = `${W}px`; }
  if (!droit) vue.scrollTo(0, 0);
  suivre(k);
}
// Téléphone droit : la question et l'avis se placent sur la page visible, pas au milieu de la maquette.
function suivre(k = suivre.k) { suivre.k = k; ecran.root.style.setProperty("--suit", `${(vue.scrollLeft + innerWidth / 2) / k - 768}px`); }
function tourner(i) { const c = ecran.root.querySelectorAll(".cran")[i]; if (c) vue.scrollTo({ left: c.offsetLeft, behavior: calme.matches ? "auto" : "smooth" }); }
vue.addEventListener("scroll", () => {
  suivre();
  const loin = [...ecran.root.querySelectorAll(".cran")].map(c => Math.abs(c.offsetLeft - vue.scrollLeft)), i = loin.indexOf(Math.min(...loin));
  [...$("pages").children].forEach((b, j) => b.setAttribute("aria-current", i === j));
});

// ---------------------------------------------------------------- Clavier
const TOUCHES = {
  ArrowUp: "Up", ArrowDown: "Down", ArrowLeft: "Left", ArrowRight: "Right", KeyW: "Up", KeyA: "Left", KeyS: "Down", KeyD: "Right", Enter: "Accept", Space: "Accept",
  Escape: "Back", KeyQ: "PrevTab", KeyE: "NextTab", PageUp: "PageUp", PageDown: "PageDown", KeyF: "Alt1", KeyR: "Alt2", Delete: "Alt3", Home: "Home", End: "End",
};
const geste = nom => { moteur.act(ACT[nom]); montrer(); };
addEventListener("keydown", e => {
  if (e.target.closest?.("#essai") || e.ctrlKey || e.metaKey || e.altKey || !ecran) return;
  if (e.target.tagName === "INPUT") {
    if (!["Escape", "Enter", "Tab", "ArrowDown"].includes(e.code)) return;
    e.preventDefault(); e.target.blur();
    if (e.code === "Escape") geste("Back"); else if (e.code === "Enter" && e.target.dataset.nom === "Dialogue_Nombre") geste("Accept");
    return;
  }
  moteur.device(0);
  const autre = essais.find(x => x.touche === e.code);
  if (autre && !(ouvert && TOUCHES[e.code])) {              // la touche d'un écran l'ouvre, et le referme s'il est déjà là
    e.preventDefault();
    if (ouvert && autre === essai) { ecran.root.classList.add("absent"); ouvert = false; $("etat").textContent = `Écran fermé. Touche l’image ou appuie sur ${essai.touche.slice(3)} pour le rouvrir.`; } else ouvrir(autre.ecran);
    return;
  }
  if (!ouvert) { if (e.code === "Enter") { ouvrir(essai.ecran); e.preventDefault(); } return; }
  const nom = TOUCHES[e.code]; if (!nom) return;
  geste(nom); e.preventDefault();
});

// ---------------------------------------------------------------- Souris et doigt
const cible = e => e.target.closest?.("[data-hit]")?.dataset.hit;
let dessus = "", prise = null, fantome = null, doigt = null, tenu = 0, ignore = false;
function survol(n) {
  if (n === dessus) return;
  if (dessus) moteur.mouse(MOUSE.Leave, dessus);
  dessus = n; if (n) moteur.mouse(MOUSE.Enter, n);
  montrer();
}
function glisser(x, y) { fantome.style.left = `${x}px`; fantome.style.top = `${y}px`; }
// Une carte se parcourt au point près : le C++ reçoit la place du pointeur, le glissement et l'agrandissement, en points de maquette.
const surface = e => e.target.closest?.("[data-carte]")?.dataset.carte;
function explorer(nom, x, y, dx = 0, dy = 0, zoom = 1) {
  const c = ecran.named.get(nom), b = c.getBoundingClientRect(), k = c.offsetWidth / b.width;
  return moteur.explore(nom, (x - b.left) * k, (y - b.top) * k, dx * k, dy * k, zoom);
}
const doigts = new Map();                                   // doigts posés sur une carte
const regler = (e, nom) => { const b = ecran.named.get(nom).getBoundingClientRect(); if (moteur.slide(nom, (e.clientX - b.left) / b.width)) montrer(); };
vue.addEventListener("pointerdown", e => {
  if (!ouvert) return;
  ignore = false; moteur.device(e.pointerType === "touch" ? 2 : 0);
  const n = cible(e), carte = surface(e);
  if (carte && e.pointerType === "touch") { doigts.set(e.pointerId, { x: e.clientX, y: e.clientY }); if (doigts.size > 1) { clearTimeout(tenu); ignore = true; return; } }
  if (!n || e.button) return;
  if (ecran.named.get(n)?.dataset.reglette) { prise = { reglette: n }; vue.setPointerCapture(e.pointerId); regler(e, n); return; }
  prise = { nom: n, carte, x: e.clientX, y: e.clientY, image: moteur.grab(n) };
  if (e.pointerType === "touch") { clearTimeout(tenu); tenu = setTimeout(() => { if (!prise || fantome) return; ignore = true; if (carte) explorer(carte, e.clientX, e.clientY); moteur.mouse(MOUSE.Second, carte || n); montrer(); }, 520); }
});
vue.addEventListener("pointermove", e => {
  if (!ouvert) return;
  if (prise?.reglette) { regler(e, prise.reglette); return; }
  if (doigts.size > 1 && doigts.has(e.pointerId) && prise?.carte) { pincer(e); return; }
  if (prise?.carte && e.buttons) {                          // la carte suit la main ; un petit tremblement reste un clic
    const bouge = prise.glisse || Math.hypot(e.clientX - prise.x, e.clientY - prise.y) > 7;
    if (bouge) {
      clearTimeout(tenu); ignore = prise.glisse = true;
      if (explorer(prise.carte, e.clientX, e.clientY, e.clientX - prise.x, e.clientY - prise.y)) montrer();
      prise.x = e.clientX; prise.y = e.clientY;
      if (doigts.has(e.pointerId)) doigts.set(e.pointerId, { x: e.clientX, y: e.clientY });
    }
    return;
  }
  if (prise && Math.hypot(e.clientX - prise.x, e.clientY - prise.y) > 8) {
    clearTimeout(tenu);
    if (!fantome && prise.image && e.pointerType !== "touch") { fantome = document.createElement("div"); fantome.id = "fantome"; fantome.w = {}; ecran.image(fantome, prise.image); document.body.append(fantome); ignore = true; }
  }
  if (fantome) { glisser(e.clientX, e.clientY); survol(document.elementFromPoint(e.clientX, e.clientY)?.closest?.("[data-hit]")?.dataset.hit || ""); }
  else if (e.pointerType !== "touch") { moteur.device(0); survol(cible(e) || ""); }
});
// Deux doigts : leur écart agrandit la carte, leur milieu la déplace.
function pincer(e) {
  const mesure = () => { const [a, b] = [...doigts.values()]; return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, l: Math.max(20, Math.hypot(a.x - b.x, a.y - b.y)) }; };
  const avant = mesure(); doigts.set(e.pointerId, { x: e.clientX, y: e.clientY }); const ici = mesure();
  if (explorer(prise.carte, ici.x, ici.y, ici.x - avant.x, ici.y - avant.y, ici.l / avant.l)) montrer();
}
function lacher(e) {
  clearTimeout(tenu); doigts.delete(e.pointerId);
  if (doigts.size && prise?.carte) { const [d] = doigts.values(); prise.x = d.x; prise.y = d.y; prise.glisse = true; return; }   // un doigt reste : il continue à déplacer
  if (fantome) {
    fantome.remove(); fantome = null;
    moteur.drop(prise.nom, e.type === "pointerup" ? document.elementFromPoint(e.clientX, e.clientY)?.closest?.("[data-hit]")?.dataset.hit || "" : prise.nom);
    montrer();
  }
  prise = null;
}
vue.addEventListener("pointerup", lacher); vue.addEventListener("pointercancel", lacher);
vue.addEventListener("click", e => {
  if (!ouvert) { if (essai) ouvrir(essai.ecran); return; }
  if (ignore) { ignore = false; return; }                   // fin d'un glissement ou d'un appui long
  const n = cible(e); if (!n || e.target.tagName === "INPUT" || ecran.named.get(n)?.dataset.reglette) return;
  if (surface(e)) explorer(surface(e), e.clientX, e.clientY);
  moteur.mouse(MOUSE.Click, n); montrer();
  const page = document.body.classList.contains("pages") ? essai.suite?.(n) ?? -1 : -1; if (page >= 0) tourner(page);
});
vue.addEventListener("contextmenu", e => { e.preventDefault(); const carte = surface(e), n = carte || cible(e); if (ouvert && n && e.pointerType !== "touch") { if (carte) explorer(carte, e.clientX, e.clientY); moteur.mouse(MOUSE.Second, n); montrer(); } });
vue.addEventListener("wheel", e => {
  const n = cible(e), carte = surface(e); if (!n || !ouvert) return;
  if (carte) { e.preventDefault(); if (explorer(carte, e.clientX, e.clientY, 0, 0, Math.exp(-Math.max(-240, Math.min(240, e.deltaY * (e.deltaMode ? 33 : 1))) / 480))) montrer(); return; }
  if (moteur.mouse(e.deltaY < 0 ? MOUSE.WheelUp : MOUSE.WheelDown, n)) { e.preventDefault(); montrer(); }
}, { passive: false });
// Glisser le doigt sur une liste la fait défiler rangée par rangée.
vue.addEventListener("touchstart", e => { const n = cible(e); doigt = n && !surface(e) && !ecran.named.get(n)?.dataset.reglette ? { n, y: e.touches[0].clientY } : null; }, { passive: true });
vue.addEventListener("touchmove", e => {
  if (!doigt || !ouvert) return;
  const y = e.touches[0].clientY; if (Math.abs(y - doigt.y) < 44) return;
  if (moteur.mouse(y > doigt.y ? MOUSE.WheelUp : MOUSE.WheelDown, doigt.n)) { ignore = true; montrer(); }
  doigt.y = y;
}, { passive: true });

// ---------------------------------------------------------------- Manette
const BOUTONS = { 0: "Accept", 1: "Back", 2: "Alt1", 3: "Alt2", 4: "PrevTab", 5: "NextTab", 6: "PageUp", 7: "PageDown", 11: "Alt3", 12: "Up", 13: "Down", 14: "Left", 15: "Right" };
const appui = new Map(); let tourne = 0;
function manette(t) {
  let pads = []; try { pads = [...navigator.getGamepads()].filter(Boolean); } catch { return; }   // le cadre peut l'interdire
  if (!pads.length) { tourne = 0; return; }
  const p = pads[0], bas = new Set(Object.keys(BOUTONS).filter(b => p.buttons[b]?.pressed).map(b => BOUTONS[b]));
  const [x, y] = p.axes; if (y < -0.55) bas.add("Up"); if (y > 0.55) bas.add("Down"); if (x < -0.55) bas.add("Left"); if (x > 0.55) bas.add("Right");
  for (const nom of [...appui.keys()]) if (!bas.has(nom)) appui.delete(nom);
  for (const nom of bas) {
    const suite = appui.get(nom), glisse = ["Up", "Down", "Left", "Right", "PageUp", "PageDown"].includes(nom);
    if (suite !== undefined && (!glisse || t < suite)) continue;
    appui.set(nom, t + (suite === undefined ? 380 : 90));
    if (!ouvert) { if (nom === "Accept") ouvrir(essai.ecran); continue; }
    moteur.device(1); geste(nom);
  }
  const [, , g = 0, d = 0] = p.axes, carte = ecran.root.querySelector("[data-carte]");
  if (carte && ouvert) {                                    // le second stick déplace la carte, à la vitesse où on le penche
    const force = Math.hypot(g, d), b = carte.getBoundingClientRect(), v = force > 0.2 ? -b.width * 0.012 * (force - 0.2) / force / 0.8 : 0;
    if (v) { moteur.device(1); if (explorer(carte.dataset.carte, b.left + b.width / 2, b.top + b.height / 2, g * v, d * v)) montrer(); }
  } else if (Math.abs(d) > 0.2) { const b = ecran.root.querySelector("[data-manche]"); if (b) b.scrollTop += d * 14; }
  tourne = requestAnimationFrame(manette);
}
addEventListener("gamepadconnected", () => { if (!tourne) tourne = requestAnimationFrame(manette); });

// ---------------------------------------------------------------- Sons et mouvements nommés par le C++
let audio = null, sonne = true;
function signal(nom) {
  if (nom === "Page" && !calme.matches) { const p = ecran.root.querySelector("[data-manche]"); if (p) { p.classList.remove("tourne"); void p.offsetWidth; p.classList.add("tourne"); p.scrollTop = 0; } }
  if (!sonne || !jeu.volume || !navigator.userActivation?.hasBeenActive) return;
  audio ||= new AudioContext(); const t = audio.currentTime;
  const note = (f, d, v, q = 0) => { const o = audio.createOscillator(), g = audio.createGain(); o.frequency.value = f; g.gain.setValueAtTime(0, t + q); g.gain.linearRampToValueAtTime(v * jeu.volume, t + q + 0.006); g.gain.exponentialRampToValueAtTime(1e-4, t + q + d); o.connect(g).connect(audio.destination); o.start(t + q); o.stop(t + q + d); };
  const souffle = (d, f, v) => { const n = Math.ceil(audio.sampleRate * d), b = audio.createBuffer(1, n, audio.sampleRate), c = b.getChannelData(0); for (let i = 0; i < n; i++) c[i] = (Math.random() * 2 - 1) * Math.sin(Math.PI * i / n) ** 2; const s = audio.createBufferSource(), k = audio.createBiquadFilter(), g = audio.createGain(); k.type = "bandpass"; k.frequency.value = f; k.Q.value = 0.8; g.gain.value = v * jeu.volume; s.buffer = b; s.connect(k).connect(g).connect(audio.destination); s.start(t); };
  if (nom === "Page") souffle(0.16, 2600, 0.10);
  else if (nom === "Survol") note(1180, 0.05, 0.012);
  else if (nom === "Plier") souffle(0.09, 1400, 0.09);
  else if (nom === "Suivre") { note(784, 0.7, 0.05); note(1175, 0.9, 0.035, 0.07); note(1568, 1.1, 0.02, 0.14); }
  else if (nom === "Lacher" || nom === "Annuler") { note(784, 0.4, 0.035); note(587, 0.5, 0.03, 0.08); }
  else if (nom === "Refuser") note(196, 0.25, 0.06);
  else if (nom === "Question") note(659, 0.3, 0.035);
  else if (nom === "Pieces") for (const [i, f] of [2093, 2637, 2349].entries()) note(f, 0.18, 0.025, i * 0.05);
  else if (nom === "Valider" || nom === "Accepter") note(880, 0.35, 0.04);
}

// ---------------------------------------------------------------- Départ
try {
  const [f, a, catalogue, commun] = await Promise.all([json("fiches.json"), json("art.json"), json("donnees/catalogue.json"), json("donnees/Commun.json")]);
  fiches = f; art = a; jeu.monde = commun;
  moteur = await Moteur.open(Uint8Array.from(atob(wasm), c => c.charCodeAt(0)));
  moteur.load(catalogue); jeu.catalogue = catalogue;
  if (essais.length > 1) $("ecrans").append(...essais.map(e => { const b = document.createElement("button"); b.textContent = e.nom; b.dataset.ecran = e.ecran; b.onclick = () => ouvrir(e.ecran); return b; }));
  $("son").onclick = e => { sonne = !sonne; e.target.setAttribute("aria-pressed", sonne); };
  const voulu = essais.find(e => e.ecran === location.hash.slice(1)) || essais[0];
  await ouvrir(voulu.ecran);
  addEventListener("resize", cadrer);
  setInterval(() => { if (ouvert) { moteur.clock(jeu.heure()); essai.temps?.(jeu); montrer(); } }, 1000);
  await document.fonts.ready;
  window.essai = { moteur, jeu, ouvrir, montrer, geste, get dits() { return premiers; }, get ecran() { return ecran; }, get module() { return essai; } };   // pour les tests automatiques
  document.documentElement.dataset.pret = "1";
} catch (e) {
  $("etat").textContent = `L’essai n’a pas pu s’ouvrir : ${e.message}`;
  throw e;
}
