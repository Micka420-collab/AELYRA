"""Fiches d'écran : la mise en page d'une interface, décrite une seule fois.

    python -m tools.interface.fiche            écrit design/interface/<Ecran>.json
    python -m tools.interface.fiche --check    échoue si un fichier n'est pas à jour

Une fiche est un arbre de widgets UMG (mêmes noms de types que dans Unreal). Elle est lue
par l'essai dans le navigateur et par le constructeur de Widget Blueprints d'Unreal. Les
mesures sont en points de maquette : l'écran fait 1536 × 864, y vers le bas.

Le texte, les images et les états changent par le nom du widget, écrit par le C++ de
native/interface. Tout ce qui ne change jamais reste ici.
"""
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "design" / "interface"
WIDTH, HEIGHT = 1536, 864
SCREENS = tuple(sorted(p.stem for p in (Path(__file__).parent / "ecrans").glob("[a-z]*.py")))

PANELS = {"CanvasPanel", "Overlay", "HorizontalBox", "VerticalBox", "SizeBox", "ScrollBox", "ScaleBox"}
TYPES = PANELS | {"Image", "TextBlock", "ProgressBar", "EditableText"}
ALIGN = {"left", "center", "right", "top", "bottom", "fill"}

OR, IVOIRE, BRUME, JADE = "#F5DCAE", "#F3EDDF", "#D9E6E8", "#67D8C4"
ENCRE, ENCRE_PALE, SEPIA, CORAIL = "#2A1407", "#6B4A2E", "#4A2D18", "#A3341F"

# Styles de texte. `weight` : Medium ou Bold ; Alegreya partout, Cinzel réservée aux noms propres du jeu.
TEXTS = {
    "Titre": dict(size=30, weight="Bold", italic=True, color=OR),
    "Section": dict(size=23, weight="Bold", italic=True, color=OR),
    "Ligne": dict(size=18, weight="Medium", color=IVOIRE),
    "Corps": dict(size=17, weight="Medium", color=IVOIRE),
    "Petit": dict(size=15, weight="Medium", color=BRUME),
    "Bouton": dict(size=22, weight="Bold", italic=True, color=IVOIRE),
    "Touche": dict(size=14, weight="Bold", color=OR),
    "Banniere": dict(size=34, weight="Bold", italic=True, color=OR),
    "Vignette": dict(size=14, weight="Medium", color=IVOIRE),
    "Cardinal": dict(size=14, weight="Bold", color=OR),
    "Croix": dict(size=26, weight="Bold", color=OR),
    "EncreTitre": dict(size=30, weight="Bold", italic=True, color=ENCRE),
    "EncreSection": dict(size=22, weight="Bold", italic=True, color=ENCRE),
    "Encre": dict(size=17, weight="Medium", color=ENCRE),
    "EncreEtape": dict(size=18, weight="Medium", italic=True, color=ENCRE),
    "EncrePetit": dict(size=15, weight="Medium", italic=True, color=ENCRE_PALE),
    "EncreNote": dict(size=16, weight="Bold", italic=True, color=SEPIA),
    "EncreCarte": dict(size=14, weight="Medium", color=ENCRE),
    "Cartouche": dict(size=19, weight="Bold", color=ENCRE),
}


class FicheError(ValueError):
    pass


class Widget(dict):
    """Un nœud de l'arbre. `at`, `grow`, `pad` et `align` placent le widget dans son parent."""

    def at(self, x, y, w=None, h=None, z=0):
        slot = {"x": x, "y": y}
        if w is not None:
            slot["w"] = w
        if h is not None:
            slot["h"] = h
        if z:
            slot["z"] = z
        return self._slot(slot)

    def center(self, x, y):
        """Placé par son centre, taille automatique : pour ce qui se déplace par View::place."""
        return self._slot({"x": x, "y": y, "pivot": [0.5, 0.5]})

    def grow(self, share=1):
        return self._slot({"grow": share})

    def pad(self, left=0, top=0, right=0, bottom=0):
        return self._slot({"pad": [left, top, right, bottom]})

    def align(self, h="fill", v="fill"):
        return self._slot({"halign": h, "valign": v})

    def hidden(self):
        self["shown"] = False
        return self

    def hit(self):
        """Reçoit la souris : survol, clic et molette remontent à l'écran sous ce nom."""
        self["hit"] = True
        return self

    def enter(self, after=0, ms=420, x=0, y=0, scale=1):
        """Entrée en scène, chaque fois que le widget paraît : après `after` millisecondes, il vient de (x, y) points et de cette échelle jusqu'à sa place."""
        self["enter"] = {"after": after, "ms": ms, "x": x, "y": y, "scale": scale}
        return self

    def pulse(self, ms=2400, low=0.6):
        """Bat doucement tant qu'il est visible : son opacité descend jusqu'à `low` et remonte, en `ms` millisecondes."""
        self["pulse"] = {"ms": ms, "low": low}
        return self

    def states(self, **styles):
        self["styles"] = styles
        return self

    def _slot(self, values):
        self.setdefault("slot", {}).update(values)
        return self


def node(kind, name=None, children=(), **props):
    w = Widget(type=kind)
    if name:
        w["name"] = name
    w.update({k: v for k, v in props.items() if v is not None})
    if children:
        w["children"] = list(children)
    return w


def canvas(name, *children, **props): return node("CanvasPanel", name, children, **props)
def overlay(name, *children, **props): return node("Overlay", name, children, **props)
def row(name, *children, **props): return node("HorizontalBox", name, children, **props)
def column(name, *children, **props): return node("VerticalBox", name, children, **props)
def scroll(name, *children, **props): return node("ScrollBox", name, children, **props)
def size(w, h, child, name=None): return node("SizeBox", name, [child], w=w, h=h)
def image(src=None, name=None, w=None, h=None, **props): return node("Image", name, image=src, w=w, h=h, **props)
def bar(name, fill, w, h, **props): return node("ProgressBar", name, image=fill, w=w, h=h, **props)


def text(style, value="", name=None, wrap=None, justify=None, **props):
    """`wrap` : largeur en points à partir de laquelle le texte passe à la ligne."""
    return node("TextBlock", name, text=value, font=style, wrap=wrap, justify=justify, **props)


def field(name, style, hint, **props):
    return node("EditableText", name, font=style, hint=hint, **props).hit()


def hints(x=768, y=832, count=6):
    """Rappel des touches au bas de l'écran, rempli par Screen::hints. Au-dessus du voile d'une question : c'est là qu'il dit ce que fait Entrée."""
    cells = [row(f"Aide_{i:02}",
                 overlay(None, image("UI/Touche").align("fill", "fill"),
                         text("Touche", name=f"Aide_{i:02}_Touche", justify="center").align("center", "center").pad(11, 3, 11, 5)),
                 text("Petit", name=f"Aide_{i:02}_Texte", shadow=True).align("left", "center").pad(7, 0, 0, 1)).pad(13, 0, 13, 0)
             for i in range(count)]
    return row("Aide", *cells)._slot({"x": x, "y": y, "pivot": [0.5, 0.5], "z": 60})


def walk(widget, path=()):
    yield widget, path
    for child in widget.get("children", ()):
        yield from walk(child, path + (widget,))


def check(screen):
    """Refuse une fiche qu'Unreal ne saurait pas construire, ou dont un nom serait ambigu."""
    names = set()
    for w, path in walk(screen["root"]):
        where = " > ".join([p.get("name", p["type"]) for p in path] + [w.get("name", w["type"])])
        if w["type"] not in TYPES:
            raise FicheError(f"{where} : type inconnu {w['type']}")
        if w.get("name"):
            if w["name"] in names:
                raise FicheError(f"{where} : nom en double")
            names.add(w["name"])
        elif w.get("styles") or w.get("hit") or w.get("shown") is False:
            raise FicheError(f"{where} : un widget qui change doit porter un nom")
        kids = w.get("children", ())
        if kids and w["type"] not in PANELS:
            raise FicheError(f"{where} : {w['type']} ne contient rien")
        if w["type"] in ("SizeBox", "ScaleBox", "ScrollBox") and len(kids) != 1:
            raise FicheError(f"{where} : {w['type']} contient un seul widget")
        if w.get("slider") and not w.get("hit"):
            raise FicheError(f"{where} : une réglette doit recevoir la souris")
        if w.get("explore") and not (w.get("hit") and w.get("clip")):
            raise FicheError(f"{where} : une carte à explorer reçoit la souris et coupe ce qui dépasse")
        if w.get("enter") or w.get("pulse"):
            if "opacity" in w or w.get("turns") or any({"opacity", "scale"} & set(s) for s in w.get("styles", {}).values()):
                raise FicheError(f"{where} : un widget animé garde pour lui son opacité et son échelle ; mets-le dans un Overlay animé")
            if w.get("enter", {}).get("ms", 1) <= 0 or w.get("pulse", {}).get("ms", 1000) < 1000:
                raise FicheError(f"{where} : une entrée dure plus de zéro, un battement au moins une seconde")   # plus vite, il gêne
        if w["type"] in ("TextBlock", "EditableText") and w["font"] not in TEXTS:
            raise FicheError(f"{where} : style de texte inconnu {w['font']}")
        slot, parent = w.get("slot", {}), path[-1]["type"] if path else None
        if parent == "CanvasPanel" and not {"x", "y"} <= set(slot):
            raise FicheError(f"{where} : position manquante dans un CanvasPanel")
        if parent != "CanvasPanel" and set(slot) & {"x", "y", "w", "h", "z", "pivot"}:
            raise FicheError(f"{where} : position donnée hors d'un CanvasPanel")
        if not {slot.get("halign", "fill"), slot.get("valign", "fill")} <= ALIGN:
            raise FicheError(f"{where} : alignement inconnu")
    return names


def screen(name, model, backdrop, pools):
    """L'écran entier : un décor qui remplit la fenêtre, et la maquette agrandie sans déformation.

    `backdrop` : états du décor. `pools` : nombre de cases de chaque groupe, comparé à celui du C++ par les tests.
    """
    first = next(iter(backdrop.values()))
    root = overlay("Racine",
                   image(first.get("image"), name="Decor").align("fill", "fill").states(**backdrop),
                   node("ScaleBox", "Cadrage", [size(WIDTH, HEIGHT, model)]).align("fill", "fill"))
    return {"schema_version": 1, "screen": name, "size": [WIDTH, HEIGHT], "pools": pools,
            "texts": {k: v for k, v in TEXTS.items() if any(w.get("font") == k for w, _ in walk(root))}, "root": root}


def overlay_screen(name, model, pools):
    """Ce qui se pose sur le jeu sans prendre la main : ni décor, ni choix, ni souris. `floats` le dit à l'hôte."""
    out = screen(name, model, {"Vide": {}}, pools)
    out["root"]["children"].pop(0)
    out["floats"] = True
    if any(w.get("hit") for w, _ in walk(out["root"])):
        raise FicheError(f"{name} : un écran posé sur le jeu ne reçoit pas la souris")
    return out


def load(stem):
    module = importlib.import_module(f"tools.interface.ecrans.{stem}")
    out = module.build()
    check(out)
    return out


def dumps(value):
    """Un widget par ligne : la fiche se relit et se compare facilement."""
    def flat(x):
        return json.dumps(x, ensure_ascii=False, separators=(", ", ": "))

    def write(w, pad):
        kids = w.get("children")
        if not kids:
            return pad + flat(w)
        head = flat({k: v for k, v in w.items() if k != "children"})[:-1]
        return f'{pad}{head}, "children": [\n' + ",\n".join(write(k, pad + " ") for k in kids) + f"\n{pad}]}}"
    head = ",\n".join(f"  {flat(k)}: {flat(v)}" for k, v in value.items() if k != "root")
    return "{\n" + head + ',\n  "root":\n' + write(value["root"], "  ") + "\n}\n"


def main(args):
    late = []
    for stem in SCREENS:
        out = load(stem)
        path = OUT / f"{out['screen']}.json"
        body = dumps(out)
        json.loads(body)
        if "--check" in args:
            if not path.exists() or path.read_text("utf-8") != body:
                late.append(path.name)
        else:
            OUT.mkdir(parents=True, exist_ok=True)
            path.write_text(body, "utf-8")
            print(f"{path.name} : {sum(1 for _ in walk(out['root']))} widgets")
    if late:
        raise SystemExit("Fiches à régénérer (python -m tools.interface.fiche) : " + ", ".join(late))


if __name__ == "__main__":
    main(sys.argv[1:])
