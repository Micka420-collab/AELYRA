// Essai des réglages : la page tient le rôle du jeu sur la machine. Rien ne passe par un serveur.
//
// Se voient et s'entendent vraiment ici : taille du texte, contraste, couleurs, mouvements, aide des touches, volume des sons.
// Le reste est appliqué et gardé, sans effet visible : ombres, résolution ou synchronisation n'existent que dans Unreal.
const LETTRES = /^[a-z]$/i, CHIFFRES = ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"];
const CODES = {
  Space: "SpaceBar", Enter: "Enter", Tab: "Tab", Backspace: "BackSpace", CapsLock: "CapsLock", ShiftLeft: "LeftShift", ShiftRight: "RightShift", ControlLeft: "LeftControl", ControlRight: "RightControl", AltLeft: "LeftAlt",
  Insert: "Insert", Delete: "Delete", Home: "Home", End: "End", PageUp: "PageUp", PageDown: "PageDown", ArrowUp: "Up", ArrowDown: "Down", ArrowLeft: "Left", ArrowRight: "Right", Escape: "Escape",
  NumpadAdd: "Add", NumpadSubtract: "Subtract", NumpadMultiply: "Multiply", NumpadDivide: "Divide", NumpadDecimal: "Decimal",
};
const SOURIS = ["LeftMouseButton", "MiddleMouseButton", "RightMouseButton", "ThumbMouseButton", "ThumbMouseButton2"];
const MANETTE = ["FaceButton_Bottom", "FaceButton_Right", "FaceButton_Left", "FaceButton_Top", "LeftShoulder", "RightShoulder", "LeftTrigger", "RightTrigger", "Special_Left", "Special_Right", "LeftThumbstick", "RightThumbstick",
  "DPad_Up", "DPad_Down", "DPad_Left", "DPad_Right"].map(n => `Gamepad_${n}`);
// Unreal nomme une lettre d'après le clavier de la personne, et un chiffre d'après sa place.
const touche = e => LETTRES.test(e.key) ? e.key.toUpperCase() : /^Digit\d$/.test(e.code) ? CHIFFRES[+e.code[5]] : /^Numpad\d$/.test(e.code) ? `NumPad${CHIFFRES[+e.code[6]]}` : /^F\d+$/.test(e.code) ? e.code : CODES[e.code] || "Inconnue";

// Correction pour chaque daltonisme : ce que l'œil perd (Machado, Oliveira et Fernandes, 2009) est reporté sur ce qu'il voit.
const VUES = {
  protanopie: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  deuteranopie: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.011820, 0.042940, 0.968881]],
  tritanopie: [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.303900]],
};
function matrice(vue) {
  const report = vue === "tritanopie" ? [[1, 0, 0.7], [0, 1, 0.7], [0, 0, 0]] : [[0, 0, 0], [0.7, 1, 0], [0.7, 0, 1]];
  return [0, 1, 2].map(l => [0, 1, 2].map(c => (l === c) + [0, 1, 2].reduce((s, k) => s + report[l][k] * ((k === c) - VUES[vue][k][c]), 0)));
}

export default {
  ecran: "Reglages", nom: "Réglages", touche: "KeyP",
  pages: [["Choix", 112], ["Détail", 544], ["Aide", 976]],
  suite: () => -1,
  aide: "Taille du texte, contraste, couleurs, mouvements, aide des touches et volume agissent ici. Les réglages d’image sont gardés, sans effet : il faut Unreal.",

  demarrer(jeu, donnees) {
    this.d = donnees;
    jeu.feed("table", donnees.table);
    if (globalThis.document) donnees.table.onglets.forEach((_, i) => { const o = jeu.widget(`Onglet_0${i}`); o.classList.add("suit"); o.style.setProperty("--n", i); });
    this.brancher(jeu, donnees.machine);
  },
  brancher(jeu, nom) {                                      // une autre machine : ses limites et ses valeurs de départ
    this.machine = this.d.machines[nom]; this.valeurs = { ...this.d.valeurs[nom] }; this.garde = { ...this.valeurs }; this.refuser = false;
    clearTimeout(this.minuterie);
    jeu.feed("machine", this.machine); this.revenir(jeu);
  },
  revenir(jeu) { jeu.feed("valeurs", this.valeurs); this.effets(jeu); },
  releve() { return { en_vigueur: this.valeurs, garde: this.garde }; },

  // Même règle que Hote.possible et Hote.do, dans tools/interface/reglages.py.
  possible(cle, valeur) {
    const t = this.d.table, [genre, id] = cle.split(".");
    if (id) {
      const a = t.actions.find(x => x.id === id), k = t.touches;
      if (!a || !["touche", "bouton"].includes(genre) || (genre === "bouton" && a.bouton_fixe)) return false;
      if (!valeur) return true;
      const [tenue, bouton] = valeur.split("+");
      return genre === "touche" ? valeur in k.clavier || valeur in k.souris : bouton ? tenue in k.combinaison && bouton in k.manette : valeur in k.manette;
    }
    if (cle === t.profil.cle) return t.niveaux.some(n => n.id === valeur);
    const r = t.reglages.find(x => x.cle === cle); if (!r) return false;
    if (r.genre === "bascule") return valeur === "oui" || valeur === "non";
    if (r.genre === "reglette") return /^\d+$/.test(valeur) && +valeur >= r.min && +valeur <= r.max && (valeur - r.min) % r.pas === 0 && String(+valeur) === valeur;
    return r.valeurs === "machine" ? this.machine.resolutions.includes(valeur) : r.valeurs === "niveaux" ? t.niveaux.some(n => n.id === valeur) : r.valeurs.some(v => v.id === valeur);
  },
  repondre(jeu, verbe, args) {
    if (verbe === "capturer") { this.capturer(jeu, args[0]); return null; }
    if (verbe !== "regler" && verbe !== "essayer") return undefined;
    const [cle, valeur] = args;
    if (!this.possible(cle, valeur)) return this.machine.inconnu;
    const non = this.machine.impossible[cle] || {}, raison = non[""] || non[valeur];   // "" : tout le réglage est fermé
    if (raison) return raison;
    if (this.refuser) { this.refuser = false; return this.d.refus; }
    this.valeurs[cle] = valeur;
    if (verbe === "regler") this.garde[cle] = valeur;
    // L'écran compte lui-même quinze secondes ; s'il n'est plus là pour le faire, l'hôte rend l'ancien réglage.
    if (globalThis.document) { clearTimeout(this.minuterie); if (verbe === "essayer") this.minuterie = setTimeout(() => { this.valeurs = { ...this.garde }; this.effets(jeu); }, (this.d.table.confirmation_s + 2) * 1000); }
    this.revenir(jeu);
    this.dire?.(verbe, cle, valeur);
    return null;                                            // réglé tout de suite : la nouvelle valeur affichée suffit
  },

  effets(jeu) {
    if (!globalThis.document) return;
    const v = this.valeurs, racine = document.documentElement;
    racine.style.setProperty("--texte", v.taille_texte / 100);
    racine.classList.toggle("contraste", v.contraste === "oui");
    racine.classList.toggle("calme", v.mouvements === "oui");
    racine.classList.toggle("sans-aide", v.aide_touches === "non");
    jeu.volume = v.son_general / 100 * v.son_effets / 100;
    const vue = document.getElementById("vue");
    if (!VUES[v.couleurs]) { vue.style.filter = ""; return; }
    document.getElementById("vision")?.remove();
    document.body.insertAdjacentHTML("beforeend", `<svg id="vision" width="0" height="0" style="position:absolute" aria-hidden="true"><filter id="corrige" color-interpolation-filters="linearRGB"><feColorMatrix values="${matrice(v.couleurs).map(l => [...l.map(x => x.toFixed(5)), 0, 0].join(" ")).join(" ")} 0 0 0 1 0"/></filter></svg>`);
    vue.style.filter = "url(#corrige)";
  },

  // L'hôte écoute la prochaine touche, avant tout le monde, et la donne sous son nom d'Unreal.
  capturer(jeu, genre) {
    this.ecoute?.abort(); this.ecoute = null;
    if (!genre || !globalThis.document) return;
    const fin = this.ecoute = new AbortController(), o = { capture: true, signal: fin.signal };
    const donner = nom => { if (fin.signal.aborted) return; jeu.feed("touche", { touche: nom }); jeu.montrer(); };
    const taire = e => { e.preventDefault(); e.stopImmediatePropagation(); };
    addEventListener("keydown", e => { taire(e); if (!e.repeat) donner(touche(e)); }, o);
    addEventListener("keyup", taire, o);
    const dehors = e => !e.target.closest?.("#essai, [data-hit^=Capture_]") && e.pointerType !== "touch";
    addEventListener("pointerdown", e => {
      if (!dehors(e)) return;
      taire(e); donner(SOURIS[e.button] || "Inconnue");
      const reste = new AbortController(), p = { capture: true, signal: reste.signal };   // la fin de ce clic ne doit rien toucher dessous
      for (const n of ["click", "contextmenu", "auxclick"]) addEventListener(n, taire, p);
      addEventListener("pointerup", () => setTimeout(() => reste.abort(), 50), p);
    }, o);
    if (genre !== "manette") return;
    let avant = null;                                       // un bouton déjà enfoncé à l'ouverture ne compte pas
    const lire = () => {
      if (fin.signal.aborted) return;
      let p = null; try { p = [...navigator.getGamepads()].find(Boolean); } catch { return; }
      const bas = p ? p.buttons.map(b => b.pressed) : [];
      const neuf = avant ? bas.findIndex((x, i) => x && !avant[i] && MANETTE[i] && i !== 6 && i !== 7) : -1;
      const tenue = bas[6] ? MANETTE[6] : bas[7] ? MANETTE[7] : "";
      avant = bas;
      if (neuf >= 0) setTimeout(() => donner(tenue && neuf !== 9 ? `${tenue}+${MANETTE[neuf]}` : MANETTE[neuf]), 60);   // la page doit d'abord voir ce même appui
      requestAnimationFrame(lire);
    };
    lire();
  },

  panneau(jeu, boite) {
    boite.innerHTML = `<div class="rang">${Object.entries(this.d.machines).map(([id, m]) => `<button data-machine="${id}">${m.nom}</button>`).join("")}</div>
      <div class="rang"><button id="attendre">${this.d.table.confirmation_s} secondes plus tard</button><button id="refus">Refuser la prochaine demande</button></div><p id="fait" aria-live="polite"></p>`;
    const fait = boite.querySelector("#fait"), nom = c => c.includes(".") ? this.d.table.actions.find(a => a.id === c.split(".")[1]).nom : this.d.table.reglages.find(r => r.cle === c)?.nom || this.d.table.profil.nom;
    this.dire = (verbe, cle, valeur) => { fait.textContent = `${verbe === "essayer" ? "À l’essai" : "Gardé"} : ${nom(cle)}, ${valeur || "rien"}`; };
    for (const b of boite.querySelectorAll("[data-machine]")) b.onclick = () => { this.brancher(jeu, b.dataset.machine); fait.textContent = `${this.machine.carte}, ${this.machine.memoire_go} Go`; jeu.montrer(); };
    boite.querySelector("#attendre").onclick = () => jeu.avancer(this.d.table.confirmation_s);
    boite.querySelector("#refus").onclick = () => { this.refuser = true; fait.textContent = "La prochaine demande échouera."; };
  },
};
