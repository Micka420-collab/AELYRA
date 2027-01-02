"""La matière du jeu, décrite en données : noeuds, liens et HLSL des matières maîtresses d'Unreal.

`description()` rend tout ce que `unreal/importe_decors.py` doit construire. Le script d'import ne contient aucun calcul
de couleur : il pose les noeuds de cette description, et les essais compilent exactement le texte qui part vers le jeu.

Le calcul est celui de `rendu.materiau` (Cycles), dans le même ordre : teinte de la pièce, grain fin, patine, usure des
arêtes, ombre des creux, terre au pied, mousse ; l'eau vient en dernier. Trois bruits viennent d'une seule petite image,
lue par tranches (`livraison.bruit`) : ils s'effacent d'eux-mêmes au loin, comme les mipmaps d'une texture.
"""
from __future__ import annotations

from .grain import TUILES
from .sortie import AMPLITUDE_VENT, EMPLACEMENTS, MARGE, SANS_SOL, SANS_USURE, SEUIL
from .usure import (BIAIS, BOIT, BOSSES, BOUT, BU, BUE, COUPE, CUVETTE, FER, FILM, FLOU, GRAIN, GRAIN_SANS, GRAS, GRAS_GARDE, GRAS_TON, HALO, HUMIDE, MONTEE, MOUILLE, MOUSSU, NIVEAU, ONDES, PIED,
                    POINTE, POLI, RIVE, ROUILLE, ROUILLE_COUVRE, SEL, SEL_COUVRE, SEL_TON, TEMPS, VERT_C, VERT_S, ecart_ondes)

TUILE = {"Bois": "Fibre", "Metal": "Fer", "Terre": "Pierre", "Cordage": "Chanvre", "Etoffe": "Trame", "Filet": "Chanvre", "Jardin": "Pierre"}
LUEUR = 9.0                              # à régler une fois sur l'exposition de la carte, pour tout le lot
LOIN = (700.0, 1400.0)                   # centimètres : entre les deux, l'usure des arêtes s'efface avant de scintiller


def _n(x) -> str:
    s = f"{float(x):.5g}"
    return s if any(c in s for c in ".e") else s + ".0"


def _table(nom, lignes) -> str:
    """Un tableau HLSL d'une ligne par classe d'usure, et une dernière pour ce qui ne s'use pas."""
    k = len(lignes[0])
    un = lambda q: _n(q[0]) if k == 1 else f"float{k}({', '.join(map(_n, q))})"
    return f"static const {'float' if k == 1 else f'float{k}'} {nom}[{len(lignes)}] = {{ {', '.join(un(q) for q in lignes)} }};\n"


def _classes(f, rien):
    return [f(t) for t in TEMPS] + [rien]


CLASSE = f"""float u = W.x; bool pend = u >= {_n(SANS_SOL)}; u -= pend ? {_n(SANS_SOL)} : 0.0;
int k = clamp((int)floor(u), 0, {SANS_USURE});
float t = saturate((u - k - {_n(MARGE)}) / {_n(1 - 2 * MARGE)});
"""

MASQUES = """float3 c = V;
if (c.b > 0.9) return float3(1.0, 0.0, 0.0); // sommets blancs : le maillage n'a pas de masque
if (c.b > 0.62) c = lerp(c / 12.92, pow((c + 0.055) / 1.055, 2.4), step(0.04045, c)); // l'import a ajouté la courbe sRGB
else if (c.b < 0.36) c = lerp(c * 12.92, 1.055 * pow(max(c, 1e-6), 1.0 / 2.4) - 0.055, step(0.0031308, c)); // il l'a retirée
return float3(saturate(c.rg), 1.0);"""

# taches (3 par mètre), plaques (11) et grain (90) : pas des tranches à 0,7 cellule, décalage premier avec 256 pixels
BRUITS = """float3 p = P * 0.01 + frac(O * float3(0.00137, 0.00211, 0.0)) * 4.0, e = 0.0;
float d = max(D, 20.0) * 0.01;
[unroll] for (int i = 0; i < 3; i++)
{
  float tour = i == 0 ? 4.0 : i == 1 ? 1.090909 : 0.2666667;
  float h = p.z / (i == 0 ? 0.23333 : i == 1 ? 0.063636 : 0.0077778), f = frac(h), k = h - f;
  float2 uv = p.xy / tour + k * float2(0.14453125, 0.06640625);
  float4 b = Texture2DSampleLevel(Bruit, BruitSampler, uv, max(0.0, log2(d * 0.26667 / tour)));
  float2 q = i == 2 ? b.ba : b.rg;
  e[i] = (lerp(q.x, q.y, f) - 0.5) / (0.18125 * sqrt(f * f + (1.0 - f) * (1.0 - f)));
}
return e;"""

# ce que l'usage a laissé : sous zéro, le gras des mains puis la graisse noire ; au-dessus, le sel, qui cristallise dans les creux
DEPOT = "float j = A * 2.0 - 1.0; return abs(j) < 0.02 ? 0.0 : j;"
DEPOTS = f"""float gras = smoothstep({_n(GRAS[0])}, {_n(GRAS[1])}, -J);
float fil = lerp(0.30 * E.y + 0.22 * E.z, 0.48 * ((F - 0.5) / 0.18125) + 0.16 * E.y, k == {BOUT} ? 0.0 : B); // sur le bois, il sèche en filets, le long du fil
float sel = J > 0.0 ? smoothstep({_n(SEL[0])}, {_n(SEL[1])}, J * (1.0 + fil) + 0.38 * (0.5 - G.b)) : 0.0;
"""

FACTEURS = _table("T", _classes(lambda t: (t.largeur, t.force, t.patine, t.couvre if t.patine else 0.0), (1.0, 0.0, 0.5, 0.0))) + CLASSE + f"""float4 q = T[k];
float x = lerp(0.62 * E.x + 0.40 * E.y + 0.20 * E.z, 0.66 * ((F - 0.5) / 0.18125) + 0.24 * E.x + 0.12 * E.y + 0.10 * E.z, k == {BOUT} ? 0.0 : B); // le bois grise le long du fil, jamais sur son bout
x += 2.0 * (0.80 - M.r) + 1.4 * (1.0 - R.r) - 3.2 * (0.5 - q.z);
float patine = smoothstep(-0.30, 0.80, x) * q.w;
float a = 1.10 - W.y / (q.x * (0.6 + 0.8 * t)) + 0.42 * E.y + 0.26 * E.z + 0.22 * E.x + {_n(BOSSES[0])} * (R.r - 0.95) + {_n(BOSSES[1])} * S * (G.b - 0.5);
float usure = smoothstep({_n(MONTEE[0])}, {_n(MONTEE[1])}, a) * q.y * (1.0 - smoothstep({_n(LOIN[0])}, {_n(LOIN[1])}, D));
usure *= {' || '.join(f'k == {i}' for i, t in enumerate(TEMPS) if t.metal)} ? smoothstep({_n(COUPE[0])}, {_n(COUPE[1])}, E.y + 0.45 * E.z) : 1.0;
float pied = pend || k == {SANS_USURE} ? 0.0 : saturate((0.052 + 0.022 * E.y + 0.012 * E.z - P.z * 0.01) / 0.055) * 0.66;
float h = 1.55 * M.g + 0.13775 * E.y + (1.0 - R.r) + {_n(MOUSSU[0])} * E.z + {_n(MOUSSU[1])} * S * (G.b - 0.5);
float mousse = M.g > 0.02 ? saturate((h - 0.62) * 2.6) : 0.0;
return float4(patine, usure, pied * Y, mousse);"""

FORCE = _table("G", _classes(lambda t: (GRAIN[TEMPS.index(t)],), (0.0,))) + CLASSE + f"return k == {SANS_USURE} ? S : G[k];"

# ce qui regarde le ciel se mouille d'abord ; sous le niveau de la mer et de ses vagues, tout reste trempé
# Jusqu'à 1, la matière a bu : elle fonce et reste mate. Au-delà, l'eau la couvre : un film sous l'orage, une flaque à 2. Le creux se
# dessine dans le monde, décalé par pièce (`teinte`) : la flaque remplit une lame, et l'arête la laisse filer dans le joint.
EAU = f"""float pluie = smoothstep(0.03, 0.91, A * (0.55 + 0.45 * saturate(N.z)) * (1.0 + 0.16 * E.x + 0.08 * E.y));
float maree = saturate((H + 9.5 + 2.0 * E.y + 2.0 * E.x - Z.z) / 3.5);
float q = floor(frac(W.x) * 32.0 + 0.5) / 32.0;
float2 p = Z.xy * float2(0.01, -0.01) + frac(q * float2(7.31, 3.77)) * 20.0;
float x = ({' + '.join(f"{_n(w)} * sin(dot(p, float2({_n(a)}, {_n(b)})) + {_n(f)})" for a, b, f, w in ONDES)}) * {_n(1 / ecart_ondes())};
float creux = 1.0 - saturate(W.y * {_n(1 / CUVETTE[2])});
x += {_n(CUVETTE[0])} * (frac(q * 5.13 + 0.37) - 0.5) - {_n(CUVETTE[1])} * creux * creux + {_n(CUVETTE[3])} * (1.0 - R.r) - {_n(CUVETTE[4])} * S * (G.b - 0.5);
float h = x + {_n(NIVEAU[0])} * sqrt(saturate(A)) - {_n(NIVEAU[1])} - 4.0 * saturate(1.0 - 20.0 * A);
float flaque = smoothstep(0.0, {_n(RIVE)}, h) * smoothstep(0.90, 0.97, N.z) * smoothstep(0.006, 0.011, W.y) * saturate(({_n(BOIT[0])} - R.g) * {_n(BOIT[1])}) * (1.0 - R.b);
float bu = ({_n(BU[0])} * smoothstep({_n(-BUE)}, {_n(-HALO)}, h) + {_n(BU[1])} * smoothstep({_n(-HALO)}, 0.0, h)) * saturate(4.0 * N.z - 2.6);
float film = smoothstep({_n(FILM[0])}, {_n(FILM[1])}, A) * saturate(N.z);
float mouille = lerp(max(max(pluie, 1.5 * maree), bu), {_n(1 + FILM[2])}, film);
return lerp(mouille, 2.0, flaque) * (1.0 - 0.6 * X.w);"""

TEINTE = (_table("U", _classes(lambda t: (*t.couleur, t.garde), (0, 0, 0, 0))) + _table("Sombre", _classes(lambda t: t.sombre, (0, 0, 0)))
          + _table("Clair", _classes(lambda t: t.clair, (0, 0, 0))) + CLASSE + DEPOTS + """float3 c = T.rgb * (0.78 + 0.44 * t) * float3(1.05 - 0.10 * t, 1.0, 0.95 + 0.10 * t);
c *= 1.0 + S * (G.b - 0.5) * 1.5;
c = lerp(c, float3(0.020, 0.014, 0.010), 1.4 * X.x * (1.0 - X.x));
c = lerp(c, lerp(Sombre[k], Clair[k], saturate(0.40 + 0.16 * E.z + 0.5 * (R.r - 0.6))), X.x);
c = lerp(c, lerp(U[k].rgb * (1.0 + 0.10 * E.z), c * 1.5, U[k].a), X.y);
""" + f"""c = lerp(c, c * {_n(GRAS_GARDE)} + float3({', '.join(map(_n, GRAS_TON))}), gras);
c = lerp(c, k == {FER} ? float3({', '.join(map(_n, ROUILLE))}) * (1.0 + 0.30 * E.z + 0.25 * E.y) : float3({', '.join(map(_n, SEL_TON))}), (k == {FER} ? {_n(ROUILLE_COUVRE)} : {_n(SEL_COUVRE)}) * sel);
c *= 0.45 + 0.55 * M.r;
c = lerp(c, lerp(float3(0.026, 0.020, 0.014), float3(0.085, 0.070, 0.050), saturate(0.5 + 0.2 * E.z)), X.z);
c = lerp(c, lerp(float3({', '.join(map(_n, VERT_S))}), float3({', '.join(map(_n, VERT_C))}), saturate(0.42 + 0.14 * E.z + 2.2 * S * (G.b - 0.5))) * (0.45 + 0.55 * M.r), X.w);
c *= lerp(1.0, float3({', '.join(map(_n, MOUILLE))}), saturate(Q) * (1.0 - K)) * (1.0 - 0.25 * saturate(Q - 1.0));
return max(c, 0.0) * (1.0 - saturate(40.0 * L));""")

METAL = _table("U", _classes(lambda t: (t.metal,), (0,))) + CLASSE + DEPOTS + "return lerp(R.b * (1.0 - X.x), U[k], X.y) * (1.0 - X.z) * (1.0 - X.w) * (1.0 - 0.85 * gras) * (1.0 - sel);"

RUGOSITE = _table("U", _classes(lambda t: (t.rugosite, t.mat), (0.8, 0.8))) + CLASSE + DEPOTS + """float r = saturate(R.g + S * (G.a - 0.5) * 0.8);
r = lerp(lerp(r, U[k].y, X.x), U[k].x, X.y);
""" + f"""r = lerp(lerp(r, {_n(POLI[2])}, {_n(POLI[3])} * saturate(-J * {_n(POLI[0])})), 0.93, 0.8 * sel);
r = lerp(r, 0.95, max(X.z, X.w));
return lerp(lerp(r, min(r, {_n(HUMIDE[0])} + {_n(HUMIDE[1])} * R.g), saturate(Q)), 0.03, saturate(Q - 1.0));"""

RELIEF = f"""float2 n = (N.xy + S * (G.rg - 0.5) * 2.0) * (1.0 - 0.6 * X.w) * (1.0 - 0.15 * saturate(Q)) * (1.0 - {_n(POLI[1])} * saturate(-J * {_n(POLI[0])}));
float3 haut = float3(Parameters.TangentToWorld[0].z, Parameters.TangentToWorld[1].z, Parameters.TangentToWorld[2].z); // l'eau est à plat, quel que soit le bois dessous
return normalize(lerp(float3(n, max(N.z, 0.3)), haut, 0.97 * saturate(Q - 1.0)));"""

# Beer-Lambert : de biais, la lumière traverse plus de verre ou de feu, sa couleur se multiplie par elle-même. Et une flamme vacille.
BRAISE = f"""float e = 1.0 / max(abs(dot(normalize(N), V)), {_n(BIAIS)});
float a = A * A, p = dot(O, float3(0.013, 0.017, 0.011));
float f = 1.0 + 0.05 * sin(8.3 * T + p) + 0.035 * sin(19.7 * T + 2.3 * p) + 0.05 * sin(2.1 * T + 1.7 * p) * sin(13.1 * T + p);
return pow(max(C, 1e-4), e) * A * (1.0 + 1.6 * a * a) * M.r * L * f;"""
BRILLANT = "return 0.5 * (1.0 - saturate(40.0 * A));"
SIMPLE = """float3 c = T.rgb * (0.78 + 0.44 * t) * float3(1.05 - 0.10 * t, 1.0, 0.95 + 0.10 * t);
c *= 1.0 + S * (G.b - 0.5) * 1.5;
return c * (0.45 + 0.55 * M.r) * (1.0 - 0.34 * Q);"""
TRAVERSE = "return C * float3(1.0, 0.92, 0.72) * F;"

# une rafale avance dans la direction du vent ; chaque point la reçoit un peu après son voisin
VENT = """float2 d = normalize(V.xy + float2(1e-4, 0.0));
float s = dot(W.xy, d) * 0.010;
float g = 0.55 + 0.45 * sin(0.9 * T - 0.35 * s + 1.7 * sin(0.23 * T));
float b = 0.25 * sin(3.1 * T - 2.4 * s + 0.02 * W.z);
return float3(d * (g + b), -0.12 * abs(g + b)) * F * A * M;"""

# une plante fléchit depuis son pied : chaque point tourne autour du sol, et rien ne s'étire. La même rafale que les toiles,
# mais chaque tige y ajoute son propre balancement, et le bord des feuilles frémit plus vite que leur milieu.
FLEXION = """float2 d = normalize(V.xy + float2(1e-4, 0.0));
float s = dot(W.xy, d) * 0.010, h = 6.2831853 * M.g;
float g = 0.55 + 0.45 * sin(0.9 * T - 0.35 * s + 1.7 * sin(0.23 * T));
float k = 0.28 * sin(2.6 * T - 1.9 * s + h) + 0.16 * sin(5.3 * T + 2.7 * h);
float a = A * M.r * (g + k) * F, z = max(L.z, 0.0);
float3 o = float3(d * sin(a), cos(a) - 1.0) * z;
return o + N * (M.b * 0.6 * F * (0.4 + 0.6 * g) * sin(17.0 * T + 5.0 * h + 0.35 * L.x));"""
VERT = """float3 c = T.rgb * (0.78 + 0.44 * t) * float3(1.05 - 0.10 * t, 1.0, 0.95 + 0.10 * t);
return c * (0.45 + 0.55 * M) * (1.0 - 0.24 * Q);"""
SEVE_VERTE = "return C * T.a * float3(1.45, 1.30, 0.80) * F;"     # ce que la feuille laisse passer, comme `rendu.TRAVERSE`

# le bord d'une flamme se fond : des points tirés au sort à chaque image, que l'anticrénelage temporel du jeu moyenne
HAUTEUR = "float h = saturate((BAS - U.y) / HAUT);\n"
FONDU = HAUTEUR + f"""float o = smoothstep({_n(FLOU[0])}, {_n(FLOU[1])}, abs(dot(normalize(N), V))) * saturate({_n(PIED[0])} + {_n(PIED[1])} * h) * (1.0 - {_n(POINTE[2])} * smoothstep({_n(POINTE[0])}, {_n(POINTE[1])}, h));
float2 q = Parameters.SvPosition.xy + 5.588238 * (float)View.StateFrameIndexMod8;
return o + 0.5 - frac(52.9829189 * frac(dot(q, float2(0.06711056, 0.00583715))));"""
# elle penche, s'étire et se tord ; le pied reste sur la mèche
DANSE = HAUTEUR + """float p = dot(O, float3(0.013, 0.017, 0.011));
float2 b = float2(sin(3.7 * T + p) + 0.45 * sin(11.3 * T + 2.1 * p - 2.5 * h), sin(4.6 * T + 1.3 * p) + 0.45 * sin(9.1 * T + p - 2.5 * h));
return float3(b * 0.55 * h * h, 0.50 * h * (0.6 * sin(7.9 * T + 1.7 * p) + 0.4 * sin(17.3 * T + p))) + S;"""


class _Graphe:
    """Décrit une matière : chaque noeud a un nom, chaque entrée dit d'où elle vient, « noeud » ou « noeud.sortie »."""

    def __init__(self, **proprietes):
        self.d = {"proprietes": proprietes, "noeuds": [], "liens": [], "sorties": []}
        self.noms = set()

    def noeud(self, nom, classe, entrees=None, **p):
        if nom in self.noms:
            raise ValueError(f"noeud en double : {nom}")
        self.noms.add(nom)
        self.d["noeuds"].append({"nom": nom, "classe": "MaterialExpression" + classe, "p": p})
        for e, de in (entrees or {}).items():
            self.lie(de, nom, e)
        return nom

    def lie(self, de, vers, entree):
        a, _, b = de.partition(".")
        if a not in self.noms:
            raise ValueError(f"{vers}.{entree} : {a} n'existe pas encore")
        self.d["liens"].append([a, b, vers, entree])

    def code(self, nom, description, texte, sortie, **entrees):
        return self.noeud(nom, "Custom", entrees, description=description, code=texte.strip(), output_type=f"enum:CustomMaterialOutputType.CMOT_FLOAT{sortie}", inputs=list(entrees))

    def sort(self, de, propriete):
        a, _, b = de.partition(".")
        if a not in self.noms:
            raise ValueError(f"{propriete} : {a} n'existe pas")
        self.d["sorties"].append([a, b, propriete])


def _genre(x):
    return f"enum:MaterialSamplerType.SAMPLERTYPE_{x}"


def _maitre(vieillit=True, metal=True, souple=False, ajoure=False, deux_faces=False, vent=False) -> dict:
    """Une matière maîtresse. `vieillit` : patine, usure, terre, mousse ; `souple` : la lumière traverse ; `vent` : elle bouge."""
    p = {"two_sided": deux_faces or souple or ajoure, "used_with_nanite": True, "used_with_instanced_static_meshes": True}
    if souple or ajoure:
        p["shading_model"] = "enum:MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE"
    if ajoure:
        p |= {"blend_mode": "enum:BlendMode.BLEND_MASKED", "opacity_mask_clip_value": SEUIL}
    if vent:
        p["max_world_position_offset_displacement"] = round(130 * AMPLITUDE_VENT, 1)
    g = _Graphe(**p)
    g.noeud("uv", "TextureCoordinate", coordinate_index=0)
    g.noeud("code", "TextureCoordinate", coordinate_index=1)
    g.noeud("sommet", "VertexColor")
    for nom, genre, defaut in (("Couleur", "COLOR", "T_Decor_Bois_Couleur"), ("Normale", "NORMAL", "T_Decor_Bois_Normale"), ("ORM", "MASKS", "T_Decor_Bois_ORM")):
        g.noeud(nom, "TextureSampleParameter2D", {"UVs": "uv"}, parameter_name=nom, texture=f"texture:{defaut}", sampler_type=_genre(genre))
    g.noeud("repete", "ScalarParameter", parameter_name="Grain_Repete", default_value=12.0)
    g.noeud("uvg", "Multiply", {"A": "uv", "B": "repete"})
    g.noeud("Grain", "TextureSampleParameter2D", {"UVs": "uvg"}, parameter_name="Grain", texture="texture:T_Decor_Grain_Fibre", sampler_type=_genre("LINEAR_COLOR"))
    g.noeud("sans", "ScalarParameter", parameter_name="Grain_Sans", default_value=0.5)
    g.noeud("averse", "CollectionParameter", collection="collection:MPC_Decor", parameter_name="Averse")
    g.code("masques", "Masques des sommets", MASQUES, 3, V="sommet")
    g.code("force", "Force du grain fin", FORCE, 1, W="code", S="sans")
    if vieillit:
        g.noeud("lieu", "LocalPosition", included_offsets="enum:PositionIncludedOffsets.EXCLUDE_OFFSETS", local_origin="enum:LocalPositionOrigin.INSTANCE")
        g.noeud("objet", "ObjectPositionWS")
        g.noeud("monde", "WorldPosition")
        g.noeud("loin", "PixelDepth")
        g.noeud("face", "VertexNormalWS")
        g.noeud("bruit", "TextureObject", texture="texture:T_Decor_Bruit", sampler_type=_genre("LINEAR_COLOR"))
        g.noeud("uvf", "TextureCoordinate", coordinate_index=0, u_tiling=1.0, v_tiling=7.0)
        g.noeud("fibre", "TextureSample", {"UVs": "uvf"}, texture="texture:T_Decor_Bruit", sampler_type=_genre("LINEAR_COLOR"))
        g.noeud("bois", "ScalarParameter", parameter_name="Bois", default_value=0.0)
        g.noeud("sol", "ScalarParameter", parameter_name="Terre_Au_Pied", default_value=1.0)
        g.noeud("mer", "CollectionParameter", collection="collection:MPC_Decor", parameter_name="Niveau_Eau")
        g.code("bruits", "Taches, plaques et grain", BRUITS, 3, P="lieu", O="objet", D="loin", Bruit="bruit")
        g.code("facteurs", "Patine, usure, terre, mousse", FACTEURS, 4, M="masques", W="code", R="ORM", E="bruits", F="fibre.R", B="bois", P="lieu", Y="sol", D="loin", G="Grain.RGBA", S="force")
        g.code("eau", "Pluie et marée", EAU, 1, A="averse", N="face", E="bruits", H="mer", Z="monde", X="facteurs", W="code", R="ORM", G="Grain.RGBA", S="force")
        if vent:                                       # l'alpha des sommets dit alors la souplesse
            g.noeud("depot", "Constant", r=0.0)
        else:
            g.code("depot", "Graisse, mains, sel", DEPOT, 1, A="sommet.A")
        if metal:
            g.code("metal", "Métal", METAL, 1, R="ORM", W="code", X="facteurs", J="depot", E="bruits", G="Grain.RGBA", F="fibre.R", B="bois")
        else:
            g.noeud("zero", "Constant", r=0.0)
        g.code("teinte", "Couleur", TEINTE, 3, T="Couleur", L="Couleur.A" if metal else "zero", W="code", G="Grain.RGBA", S="force", E="bruits", R="ORM", M="masques", X="facteurs", Q="eau",
               K="metal" if metal else "zero", J="depot", F="fibre.R", B="bois")
        g.code("rugosite", "Rugosité", RUGOSITE, 1, R="ORM", G="Grain.RGBA", S="force", W="code", X="facteurs", Q="eau", J="depot", E="bruits", F="fibre.R", B="bois")
        g.code("relief", "Relief", RELIEF, 3, N="Normale", G="Grain.RGBA", S="force", X="facteurs", Q="eau", J="depot")
    else:
        g.noeud("zero", "Constant4Vector", constant="couleur:0,0,0,0")
        g.noeud("rien", "Constant", r=0.0)
        g.code("teinte", "Couleur", CLASSE + SIMPLE, 3, T="Couleur", W="code", G="Grain.RGBA", S="force", M="masques", Q="averse")
        g.code("rugosite", "Rugosité", "return lerp(saturate(R.g + S * (G.a - 0.5) * 0.8), 0.42, 0.7 * smoothstep(0.03, 0.91, Q));", 1, R="ORM", G="Grain.RGBA", S="force", Q="averse")
        g.code("relief", "Relief", RELIEF, 3, N="Normale", G="Grain.RGBA", S="force", X="zero", Q="averse", J="rien")
    g.sort("teinte", "MP_BASE_COLOR")
    g.sort("rugosite", "MP_ROUGHNESS")
    g.sort("relief", "MP_NORMAL")
    g.sort("ORM.R", "MP_AMBIENT_OCCLUSION")
    if metal:
        g.sort("metal", "MP_METALLIC")
        g.noeud("lueur", "ScalarParameter", parameter_name="Lueur", default_value=LUEUR)
        g.noeud("nuit", "CollectionParameter", collection="collection:MPC_Decor", parameter_name="Lueur_Nuit")
        g.noeud("vive", "Multiply", {"A": "lueur", "B": "nuit"})
        g.noeud("regard", "CameraVectorWS")
        g.noeud("instant", "Time")
        g.code("braise", "Lumière des flammes, des vitres et de la sève", BRAISE, 3, C="Couleur", A="Couleur.A", M="masques", L="vive", N="face", V="regard", O="objet", T="instant")
        g.code("brillant", "Ce qui luit ne reflète rien", BRILLANT, 1, A="Couleur.A")
        g.sort("braise", "MP_EMISSIVE_COLOR")
        g.sort("brillant", "MP_SPECULAR")
    if souple or ajoure:
        g.noeud("traverse", "ScalarParameter", parameter_name="Lumiere_Traverse", default_value=0.35 if souple else 0.5)
        g.code("dos", "Lumière qui traverse", TRAVERSE, 3, C="teinte", F="traverse")
        g.sort("dos", "MP_SUBSURFACE_COLOR")
    if ajoure:
        g.sort("Couleur.A", "MP_OPACITY_MASK")
    if vent:
        if not vieillit:
            g.noeud("monde", "WorldPosition")
        _vent(g)
        g.noeud("course", "ScalarParameter", parameter_name="Amplitude_Vent", default_value=100 * AMPLITUDE_VENT)
        g.code("souffle", "Vent", VENT, 3, V="sens_vent", W="monde", T="temps", F="force_vent", A="course", M="sommet.A")
        g.sort("souffle", "MP_WORLD_POSITION_OFFSET")
    return g.d


def _vent(g):
    """Ce que toute matière au vent lit : l'heure, la force et la direction de la rafale."""
    g.noeud("temps", "Time")
    g.noeud("force_vent", "CollectionParameter", collection="collection:MPC_Decor", parameter_name="Vent")
    g.noeud("sens_vent", "CollectionParameter", collection="collection:MPC_Decor", parameter_name="Vent_Direction")


def _feuillage() -> dict:
    """Feuilles, tiges et pétales en vraie forme : opaques, deux faces, la lumière les traverse. Ici la couleur des sommets n'a pas
    de témoin : rouge, souplesse ; vert, hasard de la tige ; bleu, battement ; alpha, ombre des creux."""
    g = _Graphe(two_sided=True, used_with_nanite=True, used_with_instanced_static_meshes=True, shading_model="enum:MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE", max_world_position_offset_displacement=45.0)
    g.noeud("uv", "TextureCoordinate", coordinate_index=0)
    g.noeud("code", "TextureCoordinate", coordinate_index=1)
    g.noeud("sommet", "VertexColor")
    for nom, genre, defaut in (("Couleur", "COLOR", "T_Decor_Jardin_Couleur"), ("Normale", "NORMAL", "T_Decor_Jardin_Normale"), ("ORM", "MASKS", "T_Decor_Jardin_ORM")):
        g.noeud(nom, "TextureSampleParameter2D", {"UVs": "uv"}, parameter_name=nom, texture=f"texture:{defaut}", sampler_type=_genre(genre))
    g.noeud("averse", "CollectionParameter", collection="collection:MPC_Decor", parameter_name="Averse")
    g.code("teinte", "Couleur", CLASSE + VERT, 3, T="Couleur", W="code", M="sommet.A", Q="averse")
    g.code("rugosite", "Rugosité", "return lerp(R.g, 0.20, 0.75 * smoothstep(0.03, 0.91, Q));", 1, R="ORM", Q="averse")
    g.noeud("traverse", "ScalarParameter", parameter_name="Lumiere_Traverse", default_value=0.62)
    g.code("dos", "Lumière qui traverse", SEVE_VERTE, 3, C="teinte", T="Couleur.RGBA", F="traverse")
    g.noeud("lieu", "LocalPosition", included_offsets="enum:PositionIncludedOffsets.EXCLUDE_OFFSETS", local_origin="enum:LocalPositionOrigin.INSTANCE")
    g.noeud("monde", "WorldPosition")
    g.noeud("face", "VertexNormalWS")
    _vent(g)
    g.noeud("course", "ScalarParameter", parameter_name="Flexion", default_value=0.34)
    g.code("souffle", "Vent", FLEXION, 3, V="sens_vent", W="monde", L="lieu", N="face", T="temps", F="force_vent", A="course", M="sommet")
    for de, vers in (("teinte", "BASE_COLOR"), ("rugosite", "ROUGHNESS"), ("Normale", "NORMAL"), ("ORM.R", "AMBIENT_OCCLUSION"), ("dos", "SUBSURFACE_COLOR"), ("souffle", "WORLD_POSITION_OFFSET")):
        g.sort(de, "MP_" + vers)
    return g.d


def etendue_flamme():
    """Où `pieces.flamme` pose la flamme sur la planche Terre : ordonnée du pied et hauteur, comptées depuis le haut de l'image."""
    from .matieres import planches
    p = planches()["Terre"]
    z = p.zones["flamme1"]
    return (z.y + 0.985 * z.h) / p.cote, 0.97 * z.h / p.cote


def _flamme() -> dict:
    """Une flamme n'est éclairée par rien : elle luit, son bord se fond, elle danse sur sa mèche. Accrochée à une lanterne que le
    vent balance, elle la suit."""
    bas, haut = etendue_flamme()
    situe = lambda texte: texte.replace("BAS", _n(bas)).replace("HAUT", _n(haut))
    g = _Graphe(two_sided=False, used_with_nanite=True, used_with_instanced_static_meshes=True, shading_model="enum:MaterialShadingModel.MSM_UNLIT",
                blend_mode="enum:BlendMode.BLEND_MASKED", opacity_mask_clip_value=0.5, max_world_position_offset_displacement=round(130 * AMPLITUDE_VENT, 1))
    g.noeud("uv", "TextureCoordinate", coordinate_index=0)
    g.noeud("sommet", "VertexColor")
    g.noeud("Couleur", "TextureSampleParameter2D", {"UVs": "uv"}, parameter_name="Couleur", texture="texture:T_Decor_Terre_Couleur", sampler_type=_genre("COLOR"))
    g.noeud("objet", "ObjectPositionWS")
    g.noeud("monde", "WorldPosition")
    g.noeud("face", "VertexNormalWS")
    g.noeud("regard", "CameraVectorWS")
    g.noeud("lueur", "ScalarParameter", parameter_name="Lueur", default_value=LUEUR)
    g.noeud("nuit", "CollectionParameter", collection="collection:MPC_Decor", parameter_name="Lueur_Nuit")
    g.noeud("vive", "Multiply", {"A": "lueur", "B": "nuit"})
    g.noeud("un", "Constant4Vector", constant="couleur:1,1,1,0")
    _vent(g)
    g.code("braise", "Lumière de la flamme", BRAISE, 3, C="Couleur", A="Couleur.A", M="un", L="vive", N="face", V="regard", O="objet", T="temps")
    g.code("fondu", "Bord qui se fond", situe(FONDU), 1, U="uv", N="face", V="regard")
    g.noeud("course", "ScalarParameter", parameter_name="Amplitude_Vent", default_value=100 * AMPLITUDE_VENT)
    g.code("souffle", "Vent", VENT, 3, V="sens_vent", W="monde", T="temps", F="force_vent", A="course", M="sommet.A")
    g.code("danse", "La flamme danse", situe(DANSE), 3, U="uv", O="objet", T="temps", S="souffle")
    for de, vers in (("braise", "EMISSIVE_COLOR"), ("fondu", "OPACITY_MASK"), ("danse", "WORLD_POSITION_OFFSET")):
        g.sort(de, "MP_" + vers)
    return g.d


MAITRES = {"Plein": dict(), "Suspendu": dict(vent=True), "Cordage": dict(metal=False, deux_faces=True), "Cordage_Vent": dict(metal=False, deux_faces=True, vent=True),
           "Souple": dict(metal=False, souple=True, vent=True), "Ajoure": dict(vieillit=False, metal=False, ajoure=True, vent=True)}
AU_VENT = {"Plein": "Suspendu", "Cordage": "Cordage_Vent"}        # matière maîtresse d'un emplacement dont une partie bouge
COLLECTION = {"scalaires": {"Averse": 0.19, "Niveau_Eau": -1e6, "Lueur_Nuit": 1.0, "Vent": 0.6}, "vecteurs": {"Vent_Direction": [1.0, 0.35, 0.0, 0.0]}}


def instance(emplacement: str, vent=False) -> str:
    """Nom de la matière à poser sur cet emplacement."""
    return f"MI_Decor_{emplacement}" + ("_Vent" if vent and EMPLACEMENTS[emplacement][1] in AU_VENT else "")


def description() -> dict:
    from .matieres import planches
    pl = planches()
    r = {"maitres": {f"M_Decor_{n}": _maitre(**k) for n, k in MAITRES.items()} | {"M_Decor_Feuillage": _feuillage(), "M_Decor_Flamme": _flamme()}, "collection": {"nom": "MPC_Decor", **COLLECTION}, "instances": {}}
    for e, (planche, maitre) in EMPLACEMENTS.items():
        tuile = TUILE.get(e)
        if maitre == "Flamme":
            r["instances"][instance(e)] = {"parent": "M_Decor_Flamme", "textures": {"Couleur": f"T_Decor_{planche}_Couleur"}, "scalaires": {}}
            continue
        if maitre == "Feuillage":
            r["instances"][instance(e)] = {"parent": "M_Decor_Feuillage", "textures": {k: f"T_Decor_{planche}_{k}" for k in ("Couleur", "Normale", "ORM")}, "scalaires": {}}
            continue
        scal = {"Grain_Sans": GRAIN_SANS[e], "Grain_Repete": float(round(pl[planche].cote / TUILES[tuile][1])) if tuile else 1.0}
        if EMPLACEMENTS[e][1] in ("Plein", "Cordage"):
            scal["Bois"] = float(planche == "Bois")
        tex = {k: f"T_Decor_{planche}_{k}" for k in ("Couleur", "Normale", "ORM")} | {"Grain": f"T_Decor_Grain_{tuile or 'Trame'}"}
        for vent in (False, True):
            if vent and maitre not in AU_VENT:
                continue
            r["instances"][instance(e, vent)] = {"parent": f"M_Decor_{AU_VENT[maitre] if vent else maitre}", "textures": tex, "scalaires": scal}
    return r
