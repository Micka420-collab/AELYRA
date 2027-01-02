"""Petit langage pour écrire une matière Cycles comme une formule."""
from __future__ import annotations

import numpy as np

_MATH = {"add": "ADD", "sub": "SUBTRACT", "mul": "MULTIPLY", "div": "DIVIDE", "pow": "POWER", "min": "MINIMUM", "max": "MAXIMUM", "mod": "FLOORED_MODULO", "gt": "GREATER_THAN", "lt": "LESS_THAN"}
_VEC = {"add": "ADD", "sub": "SUBTRACT", "mul": "MULTIPLY", "div": "DIVIDE", "min": "MINIMUM", "max": "MAXIMUM", "mod": "MODULO"}


class V:
    """Valeur d'un graphe : un nombre (« f ») ou un triplet (« v », position ou couleur)."""
    __slots__ = ("g", "s", "k")

    def __init__(s, g, sock, k):
        s.g, s.s, s.k = g, sock, k

    def _op(a, b, nom, inv=False):
        g = a.g
        vb = isinstance(b, V) and b.k == "v" or isinstance(b, (tuple, list, np.ndarray))
        if a.k == "f" and not vb:
            n = g.noeud("ShaderNodeMath", operation=_MATH[nom])
            x, y = (b, a) if inv else (a, b)
            g.pose(n.inputs[0], x), g.pose(n.inputs[1], y)
            return V(g, n.outputs[0], "f")
        n = g.noeud("ShaderNodeVectorMath", operation=_VEC[nom])
        x, y = (b, a) if inv else (a, b)
        g.pose(n.inputs[0], g.triplet(x)), g.pose(n.inputs[1], g.triplet(y))
        return V(g, n.outputs[0], "v")

    def __add__(a, b): return a._op(b, "add")
    def __radd__(a, b): return a._op(b, "add")
    def __sub__(a, b): return a._op(b, "sub")
    def __rsub__(a, b): return a._op(b, "sub", True)
    def __mul__(a, b): return a._op(b, "mul")
    def __rmul__(a, b): return a._op(b, "mul")
    def __truediv__(a, b): return a._op(b, "div")
    def __rtruediv__(a, b): return a._op(b, "div", True)
    def __pow__(a, b): return a._op(b, "pow")
    def __neg__(a): return a._op(-1.0, "mul")
    def __mod__(a, b): return a._op(b, "mod")
    def __gt__(a, b): return a._op(b, "gt")
    def __lt__(a, b): return a._op(b, "lt")
    def min(a, b): return a._op(b, "min")
    def max(a, b): return a._op(b, "max")

    def _un(a, op):
        n = a.g.noeud("ShaderNodeMath", operation=op)
        a.g.pose(n.inputs[0], a)
        return V(a.g, n.outputs[0], "f")

    def abs(a): return a._un("ABSOLUTE")
    def sin(a): return a._un("SINE")
    def cos(a): return a._un("COSINE")
    def sqrt(a): return a._un("SQRT")
    def frac(a): return a._un("FRACT")
    def plancher(a): return a._un("FLOOR")

    def _xyz(a, i):
        n = a.g.noeud("ShaderNodeSeparateXYZ")
        a.g.pose(n.inputs[0], a)
        return V(a.g, n.outputs[i], "f")

    x = property(lambda a: a._xyz(0))
    y = property(lambda a: a._xyz(1))
    z = property(lambda a: a._xyz(2))

    def long(a):
        n = a.g.noeud("ShaderNodeVectorMath", operation="LENGTH")
        a.g.pose(n.inputs[0], a)
        return V(a.g, n.outputs["Value"], "f")

    def dot(a, b):
        n = a.g.noeud("ShaderNodeVectorMath", operation="DOT_PRODUCT")
        a.g.pose(n.inputs[0], a), a.g.pose(n.inputs[1], b)
        return V(a.g, n.outputs["Value"], "f")

    def lisse(a, de, vers, x=0.0, y=1.0):
        """Passage doux de x à y quand la valeur va de `de` à `vers`."""
        return a._borne(de, vers, x, y, "SMOOTHSTEP")

    def borne(a, de, vers, x=0.0, y=1.0):
        return a._borne(de, vers, x, y, "LINEAR")

    def _borne(a, de, vers, x, y, mode):
        if not isinstance(de, V) and not isinstance(vers, V) and de > vers:
            de, vers, x, y = vers, de, y, x
        n = a.g.noeud("ShaderNodeMapRange", interpolation_type=mode, clamp=True)
        for i, b in enumerate((a, de, vers, x, y)):
            a.g.pose(n.inputs[i], b)
        return V(a.g, n.outputs[0], "f")

    def gris(a):
        n = a.g.noeud("ShaderNodeRGBToBW")
        a.g.pose(n.inputs[0], a)
        return V(a.g, n.outputs[0], "f")

    def teinte(a, h=0.0, s=1.0, v=1.0):
        n = a.g.noeud("ShaderNodeHueSaturation")
        g = a.g
        g.pose(n.inputs["Hue"], 0.5 + h if not isinstance(h, V) else h + 0.5), g.pose(n.inputs["Saturation"], s), g.pose(n.inputs["Value"], v), g.pose(n.inputs["Color"], a)
        return V(g, n.outputs[0], "v")


class Graphe:
    def __init__(s, arbre):
        s.a = arbre
        s.a.nodes.clear()
        s._pos = None

    def noeud(s, type_, **k):
        n = s.a.nodes.new(type_)
        for a, b in k.items():
            setattr(n, a, b)
        return n

    def pose(s, entree, val):
        if val is None:
            return
        if isinstance(val, V):
            s.a.links.new(val.s, entree)
        elif isinstance(val, (int, float, np.floating, np.integer)):
            d = entree.default_value
            entree.default_value = float(val) if not hasattr(d, "__len__") else [float(val)] * 3 + ([1.0] if len(d) == 4 else [])
        else:
            val = [float(x) for x in val]
            d = entree.default_value
            entree.default_value = (val + [1.0])[:4] if hasattr(d, "__len__") and len(d) == 4 else val[:3]

    def triplet(s, x):
        if isinstance(x, V) and x.k == "f":
            n = s.noeud("ShaderNodeCombineXYZ")
            for i in range(3):
                s.pose(n.inputs[i], x)
            return V(s, n.outputs[0], "v")
        return x if isinstance(x, V) else (tuple(x) if hasattr(x, "__len__") else (x, x, x))

    def xyz(s, x, y, z):
        n = s.noeud("ShaderNodeCombineXYZ")
        for i, a in enumerate((x, y, z)):
            s.pose(n.inputs[i], a)
        return V(s, n.outputs[0], "v")

    # entrées
    def pos(s):
        """Position au repos, en centimètres."""
        return s.att("pos", True)

    def att(s, nom, vecteur=False):
        n = s.noeud("ShaderNodeAttribute", attribute_name=nom)
        return V(s, n.outputs["Vector" if vecteur else "Fac"], "v" if vecteur else "f")

    def uv(s, nom="UV"):
        n = s.noeud("ShaderNodeUVMap", uv_map=nom)
        return V(s, n.outputs[0], "v")

    def normale(s):
        n = s.noeud("ShaderNodeNewGeometry")
        return V(s, n.outputs["Normal"], "v")

    def rasant(s, ior=1.45):
        n = s.noeud("ShaderNodeLayerWeight")
        n.inputs[0].default_value = 0.5
        return V(s, n.outputs["Facing"], "f")

    # textures
    def bruit(s, p, ech, detail=4.0, rug=0.55, dist=0.0, graine=0.0, lac=2.0):
        """Bruit entre 0 et 1, centré sur 0,5. `ech` est la taille des taches en centimètres."""
        n = s.noeud("ShaderNodeTexNoise", noise_dimensions="3D")
        s.pose(n.inputs["Vector"], p + (graine * 7.13, graine * -3.7, graine * 11.9) if graine else p)
        for k, x in (("Scale", 1.0 / ech), ("Detail", detail), ("Roughness", rug), ("Lacunarity", lac), ("Distortion", dist)):
            n.inputs[k].default_value = float(x)
        return V(s, n.outputs[0], "f")

    def bruit3(s, p, ech, detail=2.0, graine=0.0):
        n = s.noeud("ShaderNodeTexNoise", noise_dimensions="3D")
        s.pose(n.inputs["Vector"], p + (graine * 7.13, graine * -3.7, graine * 11.9) if graine else p)
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = 1.0 / ech, float(detail)
        return V(s, n.outputs[1], "v") - (0.5, 0.5, 0.5)

    def cellules(s, p, ech, genre="F1", sortie="Distance", alea=1.0):
        n = s.noeud("ShaderNodeTexVoronoi", voronoi_dimensions="3D", feature=genre)
        s.pose(n.inputs["Vector"], p)
        n.inputs["Scale"].default_value = 1.0 / ech
        n.inputs["Randomness"].default_value = float(alea)
        return V(s, n.outputs[sortie], "f" if sortie == "Distance" else "v")

    def image(s, img, uv, rep="CLIP", couleur=True):
        n = s.noeud("ShaderNodeTexImage", image=img, extension=rep, interpolation="Cubic")
        s.pose(n.inputs[0], uv)
        return V(s, n.outputs[0], "v"), V(s, n.outputs[1], "f")

    # mélanges
    def rampe(s, f, arrets, mode="EASE"):
        n = s.noeud("ShaderNodeValToRGB")
        r = n.color_ramp
        r.interpolation = mode
        c = lambda x: (*x, 1.0) if hasattr(x, "__len__") else (x, x, x, 1.0)
        r.elements[0].position, r.elements[0].color = arrets[0][0], c(arrets[0][1])
        r.elements[1].position, r.elements[1].color = arrets[-1][0], c(arrets[-1][1])
        for p, x in arrets[1:-1]:
            e = r.elements.new(p)
            e.color = c(x)
        s.pose(n.inputs[0], f)
        return V(s, n.outputs[0], "v")

    def mel(s, a, b, t, mode="MIX"):
        """Mélange : a quand t vaut 0, b quand t vaut 1."""
        f = lambda x: not (isinstance(x, V) and x.k == "v" or hasattr(x, "__len__"))
        if f(a) and f(b) and mode == "MIX":
            n = s.noeud("ShaderNodeMix", data_type="FLOAT", clamp_factor=True)
            s.pose(n.inputs[0], t), s.pose(n.inputs[2], a), s.pose(n.inputs[3], b)
            return V(s, n.outputs[0], "f")
        n = s.noeud("ShaderNodeMix", data_type="RGBA", blend_type=mode, clamp_factor=True)
        s.pose(n.inputs[0], t), s.pose(n.inputs[6], a), s.pose(n.inputs[7], b)
        return V(s, n.outputs[2], "v")
