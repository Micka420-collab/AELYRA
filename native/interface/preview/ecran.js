// Construit un écran à partir de sa fiche JSON et applique les changements décidés par le C++.
// C'est l'équivalent, pour le navigateur, de UAelyraEcran dans Unreal : aucune règle ni aucun texte ici.
export const PROP = { Text: 0, Shown: 1, Style: 2, Image: 3, Value: 4, Enabled: 5, Place: 6, Size: 7, Tint: 8, About: 9 };
export const ACT = { Up: 0, Down: 1, Left: 2, Right: 3, Accept: 4, Back: 5, PrevTab: 6, NextTab: 7, PageUp: 8, PageDown: 9, Alt1: 10, Alt2: 11, Alt3: 12, Home: 13, End: 14 };
export const MOUSE = { Enter: 0, Leave: 1, Click: 2, WheelUp: 3, WheelDown: 4, Second: 5 };

const FLEX = { left: "flex-start", top: "flex-start", center: "center", right: "flex-end", bottom: "flex-end", fill: "stretch" };
const pt = v => `${v}px`;

// Bords d'une image étirable : un seul facteur les réduit quand la case est plus petite que la partie visible.
// Même calcul que frame() dans native/interface/layout.cpp.
const bords = new ResizeObserver(liste => { for (const { target: e } of liste) tailler(e); });
function tailler(e) {
  const a = e.cadre; if (!a) return;
  const W = e.offsetWidth, H = e.offsetHeight, [w, h] = a.size, [l, t, r, b] = a.bleed || [0, 0, 0, 0], sx = W / (w - l - r), sy = H / (h - t - b);
  const k = Math.min(1, sx, sy), kx = a.slices ? k : sx, ky = a.slices ? k : sy, [cl, ct, cr, cb] = a.slices || [0, 0, 0, 0];
  e.style.borderImageWidth = `${ct * h * ky}px ${cr * w * kx}px ${cb * h * ky}px ${cl * w * kx}px`;
  e.style.borderImageOutset = `${t * ky}px ${r * kx}px ${b * ky}px ${l * kx}px`;
}

export class Ecran {
  constructor(sheet, art) { this.sheet = sheet; this.art = art; this.named = new Map(); this.missing = new Set(); this.root = this.make(sheet.root, null); this.root.classList.add("racine"); }

  make(w, parent) {
    const e = document.createElement(w.type === "EditableText" ? "input" : "div");
    e.w = w; e.className = `u ${w.type}`;
    if (w.name) { e.dataset.nom = w.name; this.named.set(w.name, e); }
    if (w.hit) e.dataset.hit = w.name;
    if (w.slider) e.dataset.reglette = w.name;
    if (w.stick) e.dataset.manche = "1";
    if (w.explore) e.dataset.carte = w.name;
    if (w.clip) { e.style.overflow = "hidden"; e.style.isolation = "isolate"; }   // l'ordre des enfants reste interne, comme dans UMG
    for (const child of w.children || []) e.append(this.make(child, w));
    this.slot(e, w.slot || {}, parent);
    if (w.w !== undefined) { e.style.width = pt(w.w); e.style.flex = "none"; }
    if (w.h !== undefined) e.style.height = pt(w.h);
    if (w.type === "TextBlock" || w.type === "EditableText") this.font(e, w);
    if (w.type === "Image") this.image(e, w.image, w.tint);
    if (w.type === "ProgressBar") { const fill = document.createElement("div"); fill.className = "plein"; fill.w = {}; e.append(fill); if (w.color) fill.style.background = w.color; else this.image(fill, w.image, w.tint); }
    if (w.color && w.type === "Image") e.style.background = w.color;
    if (w.opacity !== undefined) e.style.opacity = w.opacity;
    if (w.shown === false) e.classList.add("absent");
    if (w.styles) this.style(e, Object.keys(w.styles)[0]);
    if (w.enter || w.pulse) this.bouger(e, w);
    return e;
  }
  // Entrée et battement : les règles CSS repartent d'elles-mêmes quand le widget reparaît. Mêmes temps que pose() dans layout.cpp.
  bouger(e, w) {
    const { after = 0, ms = 0, x = 0, y = 0, scale = 1 } = w.enter || {}, p = w.slot?.pivot, joue = [];
    if (ms) { joue.push(`entre ${ms}ms cubic-bezier(.215,.61,.355,1) ${after}ms backwards`); e.style.setProperty("--dx", pt(x)); e.style.setProperty("--dy", pt(y)); e.style.setProperty("--de", scale); }
    if (w.pulse) { joue.push(`pouls ${w.pulse.ms}ms ease-in-out ${after + ms}ms infinite`); e.style.setProperty("--bas", w.pulse.low ?? 1); }
    if (p) e.style.transformOrigin = `${50 - 100 * p[0]}% ${50 - 100 * p[1]}%`;   // grandit depuis son propre milieu
    e.classList.add("bouge"); e.style.animation = joue.join(", ");
  }
  slot(e, s, parent) {
    const st = e.style;
    if (parent?.type === "CanvasPanel") {
      st.position = "absolute"; st.left = pt(s.x); st.top = pt(s.y);
      if (s.w !== undefined) st.width = pt(s.w);
      if (s.h !== undefined) st.height = pt(s.h);
      if (s.z) st.zIndex = s.z;
      if (s.pivot && s.w === undefined) st.width = "max-content";              // sans cela, la boîte se limite à la place qui reste à droite
      if (s.pivot) e.pivot = `translate(round(${-100 * s.pivot[0]}%, 1px), round(${-100 * s.pivot[1]}%, 1px))`;   // un demi-pixel ferait voir les raccords des cadres
      this.turn(e);
      return;
    }
    if (s.pad) st.margin = `${s.pad[1]}px ${s.pad[2]}px ${s.pad[3]}px ${s.pad[0]}px`;
    if (parent?.type === "HorizontalBox" || parent?.type === "VerticalBox") {
      const flat = parent.type === "HorizontalBox";
      if (s.grow) { st.flex = `${s.grow} 1 0`; st[flat ? "minWidth" : "minHeight"] = 0; }
      const cross = s[flat ? "valign" : "halign"]; if (cross) st.alignSelf = FLEX[cross];
    } else {
      st.justifySelf = s.halign === "fill" || !s.halign ? "stretch" : s.halign === "left" ? "start" : s.halign === "right" ? "end" : "center";
      st.alignSelf = s.valign === "fill" || !s.valign ? "stretch" : s.valign === "top" ? "start" : s.valign === "bottom" ? "end" : "center";
    }
  }
  font(e, w) {
    const f = this.sheet.texts[w.font], st = e.style;
    st.fontSize = `calc(${f.size}px + ${Math.min(f.size, 16)}px * (var(--texte, 1) - 1))`; st.fontWeight = f.weight === "Bold" ? 700 : 500; st.color = w.color || f.color;
    if (parseInt(f.color.slice(1, 3), 16) < 128 && !w.color) e.classList.add("encre");
    if (f.italic) st.fontStyle = "italic";
    if (w.justify) st.textAlign = w.justify;
    if (w.wrap) { st.maxWidth = pt(w.wrap); st.whiteSpace = "pre-line"; } else st.whiteSpace = "nowrap";
    if (w.lines) { e.classList.add("lignes"); st.webkitLineClamp = w.lines; }
    if (w.overflow === "ellipsis") e.classList.add("coupe");
    if (w.shadow) e.classList.add("ombre");
    if (w.type === "EditableText") { e.placeholder = w.hint || ""; e.maxLength = w.max || 64; e.spellcheck = false; e.autocomplete = "off"; e.setAttribute("aria-label", w.hint || w.name); }
    else e.textContent = w.text;
  }
  image(e, key, tint) {
    const st = e.style, a = key && this.art.images[key];
    st.background = st.borderImage = st.mask = ""; st.border = "";
    if (!key) return;
    if (!a) { this.missing.add(key); e.classList.add("manque"); return; }
    e.classList.remove("manque");
    if (a.slices || a.bleed) {
      const [l, t, r, b] = a.slices || [0, 0, 0, 0];
      st.borderStyle = "solid"; st.borderColor = "transparent"; st.borderWidth = 0;
      st.borderImageSource = `url(${a.url})`; st.borderImageSlice = `${t * 100}% ${r * 100}% ${b * 100}% ${l * 100}% fill`; st.borderImageRepeat = "stretch";
      e.cadre = a; tailler(e); bords.observe(e);
      return;
    }
    e.cadre = null;
    const [x, y, w, h, W, H] = a.cell || [0, 0, 1, 1, 1, 1];                  // les icônes partagent une planche : une seule image à charger
    const taille = `${100 * W / w}% ${100 * H / h}%`, place = `${W > w ? 100 * x / (W - w) : 50}% ${H > h ? 100 * y / (H - h) : 50}%`;
    st.backgroundImage = `url(${a.url})`;
    st.backgroundSize = e.w.name === "Decor" ? "cover" : taille; st.backgroundPosition = place; st.backgroundRepeat = "no-repeat";
    if (tint && tint.toUpperCase() !== "#FFFFFF") { st.backgroundColor = tint; st.backgroundBlendMode = "multiply"; st.maskImage = `url(${a.url})`; st.maskSize = taille; st.maskPosition = place; }
  }
  style(e, name) {
    const s = e.w.styles?.[name]; if (!s) { this.missing.add(`${e.w.name}:${name}`); return; }
    e.dataset.etat = name;
    if (s.image !== undefined) this.image(e, s.image, s.tint);
    if (s.color) e.style.color = s.color;
    if (s.opacity !== undefined) e.style.opacity = s.opacity;
    if (s.tint && s.image === undefined && e.w.type === "Image") e.style.filter = s.tint.toUpperCase() === "#FFFFFF" ? "" : "brightness(1.15) saturate(1.1)";
    if (s.scale || e.zoom) { e.zoom = s.scale; this.turn(e); }
  }
  turn(e) { e.style.transform = [e.pivot, e.turn ? `rotate(${e.turn}turn)` : "", e.zoom && e.zoom !== 1 ? `scale(${e.zoom})` : ""].filter(Boolean).join(" "); }

  apply(changes) {
    for (const [name, prop, a, b] of changes) {
      const e = this.named.get(name); if (!e) { this.missing.add(name); continue; }
      if (prop === PROP.Text) { if (e.tagName === "INPUT") { if (e.value !== a) e.value = a; } else e.textContent = a; }
      else if (prop === PROP.Shown) e.classList.toggle("absent", !a);
      else if (prop === PROP.Style) this.style(e, a);
      else if (prop === PROP.Image) this.image(e, a, e.w.tint);
      else if (prop === PROP.Enabled) e.classList.toggle("inerte", !a);
      else if (prop === PROP.Tint) e.style.background = a;
      else if (prop === PROP.About) e.scrollTop = 0;
      else if (prop === PROP.Place) { e.style.left = pt(a); e.style.top = pt(b); }
      else if (prop === PROP.Size) { e.style.width = pt(a); e.style.height = pt(b); }
      else if (prop === PROP.Value) { if (e.w.type === "ProgressBar") e.firstChild.style.width = `${a * 100}%`; else { e.turn = a; this.turn(e); } }
    }
  }
}

// Le moteur C++ compilé en WebAssembly. Les textes passent par sa mémoire, en UTF-8.
export class Moteur {
  static async open(bytes) {
    let memory;
    const wasi = new Proxy({}, { get: (_, k) => (...a) => { if (k === "proc_exit") throw new Error("moteur arrêté"); if (k === "fd_write") { new DataView(memory.buffer).setUint32(a[3], 0, true); } return 0; } });
    const { instance } = await WebAssembly.instantiate(bytes, { wasi_snapshot_preview1: wasi });
    memory = instance.exports.memory; instance.exports._initialize?.();
    return new Moteur(instance.exports);
  }
  constructor(x) { this.x = x; this.enc = new TextEncoder(); this.dec = new TextDecoder(); }
  put(text) { const b = this.enc.encode(text), p = this.x.aw_alloc(b.length || 1); new Uint8Array(this.x.memory.buffer, p, b.length).set(b); this.x.ui_text(p, b.length); this.x.aw_free(p); }
  get(p) { const m = new Uint8Array(this.x.memory.buffer); let e = p; while (m[e]) e++; return this.dec.decode(m.subarray(p, e)); }
  must(ok) { if (!ok) throw new Error(this.get(this.x.ui_error())); }
  load(data) { this.put(JSON.stringify(data)); this.must(this.x.ui_load()); }
  open(id) { this.put(id); this.must(this.x.ui_open()); }
  feed(what, data) { this.put(`${what}\n${JSON.stringify(data)}`); this.must(this.x.ui_feed()); }
  act(a) { return this.x.ui_act(a); }
  mouse(e, name) { this.put(name); return this.x.ui_mouse(e); }
  type(field, text) { this.put(`${field}\n${text}`); this.x.ui_type(); }
  slide(name, part) { this.put(name); return this.x.ui_slide(Math.max(0, Math.min(1, part))); }
  explore(name, x, y, dx, dy, zoom) { this.put(name); return this.x.ui_explore(x, y, dx, dy, zoom); }
  grab(name) { this.put(name); return this.get(this.x.ui_grab()); }
  drop(from, to) { this.put(`${from}\n${to}`); return this.x.ui_drop(); }
  clock(seconds) { this.x.ui_clock(seconds); }
  device(d) { this.x.ui_device(d); }
  answer(verb, ok, reason = "") { this.put(`${verb}\n${reason}`); this.x.ui_answer(ok ? 1 : 0); }
  poll() { return JSON.parse(this.get(this.x.ui_poll())); }
}
