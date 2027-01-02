"""Oréa | Maison Sauge 07. Les matières dans Unreal 5.9 : même recette que l'aperçu (atelier.py), plus la pluie, le vent, le feu et la fumée.

Chaque matière maîtresse est écrite nœud par nœud ; un lien refusé arrête tout. Les instances `MI_Sauge07_<matière>[_Bati|_Dehors|_Pendu|_Vent]`
ne diffèrent que par leurs nombres et leurs textures. La pluie vient du paramètre `Averse` (0 à 1) ou, pour toute la maison d'un coup,
de la collection `MPC_Sauge07` (`Averse`, `Vent`, `Nuit`)."""
import re

import unreal as u

DOSSIER = "/Game/Orea/Maisons/Sauge07"
MATIERES = DOSSIER + "/Matieres"
TEXTURES = DOSSIER + "/Textures"
PATINE = .8                                                                  # mètres par image de patine, comme dans matieres.json
POUSSIERE, MOUSSE, LICHEN = (168, 158, 142), ((40, 50, 20), (116, 124, 54)), (176, 180, 158)
COLLECTION = (("Averse", 0.), ("Vent", 1.), ("Nuit", 0.))

def lineaire(c):
    return [x / 255 / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c]


# Usure : V.r ombre de contact, V.g arêtes ou vent, V.b saleté (les deux ensemble : le poli sombre de la main), H hasard de la pièce. U : la patine (pente des rayures, éclats, taches) ;
# G : le menu, ce que l'on voit à cinquante centimètres (relief, clarté). Mêmes formules dans atelier.py : changer l'une, c'est changer l'autre.
# Mobile à 1 : taches et coulures tiennent à l'objet (porte, lanterne, arme), pas au monde. Logis : demi-largeur, milieu et demi-profondeur d'un abri, en cm ; zéro, aucun abri.
COMMUN = """
float ao = V.r, arete = V.g * Arete, sale = V.b;
float grain = dot(T, float3(.2126, .7152, .0722));
float3 W = lerp(P, L, Mobile);
float3 q = lerp(P / 170, L / 45 + H * 7, Mobile);
float tache = .5 + .5 * sin(q.x * 2.1 + 1.7 * sin(q.y * 1.3 + q.z)) * sin(q.y * 1.9 + 1.3 * sin(q.z * 1.7 + q.x));
float abri = step(abs(L.x), Logis.x) * step(abs(abs(L.y) - Logis.y), Logis.z);
float dehors = Pluie * (1 - abri);
float eau = saturate(max(Av, AvC)) * dehors * lerp(.35, 1, smoothstep(.05, .6, N.z)) * lerp(.55, 1, ao);
float2 pu = U.xy * 2 - 1;
float eclat = U.z, trace = Ut, ray = smoothstep(.08, .42, length(pu)) * lerp(.2, 1, smoothstep(.3, .75, tache));
float s = lerp(W.x, W.y, step(abs(N.y), abs(N.x)));
float filet = saturate(.5 + .5 * sin(s * .31 + 3 * sin(s * .083) + 1.2 * sin(W.z * .011 + s * .05)) * sin(s * .137 + 1.7 * sin(s * .41)) + (eclat - .5) * .35);
float coupe = smoothstep(.3, .62, .5 + .5 * sin(dot(W, float3(.083, .071, .067)) + 2 * sin(dot(W, float3(.031, -.027, .043)) + H * 19)));
float k = smoothstep(eclat - .2, eclat + .2, arete * lerp(.4, 1, coupe) * 1.3 - .3) * saturate(grain * 1.4 + .55);
float2 fc = float2(Fil.x / .045, Fil.y);
float fh = frac(sin(floor(fc.x) * 12.9898 + H * 61.7) * 43758.5), fy = Fil.y * (1.1 + fh) + fh * 40;
float ouvre = smoothstep(.58, .95, .5 + .5 * sin(fy * 3.1 + 1.3 * sin(fy * 1.7))) * step(.4, fh) * Fente;
float fx = frac(fc.x) - .5 - (fh - .7) * .5 - .10 * sin(Fil.y * 9 + fh * 30) - .04 * sin(Fil.y * 31 + fh * 9);
float fente = ouvre * (1 - smoothstep(.015, .055, abs(fx) / max(ouvre, .25)));
float doux = smoothstep(.35, .8, min(arete, sale)) * Gras;
k *= 1 - doux;
float crasse = max(sale * (1 - .8 * doux), (1 - ao) * Fond) * (eclat * .5 + .75);
float file = dehors * (1 - smoothstep(.2, .7, abs(N.z))) * smoothstep(.45, .95, filet * .75 + sale * .6 + (1 - ao) * .2) * Temps.x;
float vert = saturate(dehors * smoothstep(.62, .96, eclat * .36 + trace * .2 + tache * .18 + (1 - ao) * .6 + saturate(N.z) * .12 + sale * .34) * Temps.y);
float plaque = dehors * smoothstep(.84, .88, eclat * .75 + trace * .25) * smoothstep(.35, .7, tache) * Temps.z;
float poudre = (1 - dehors) * smoothstep(.55, .95, N.z) * smoothstep(.35, .9, trace * .7 + (1 - ao) * .9) * (1 - .8 * k) * Patine.y;
float flaque = Flaque * dehors * smoothstep(.9, .985, N.z) * smoothstep(.18, .30, .5 * sin(W.x * .019 + sin(W.y * -.023)) * sin(W.y * -.029 + 2 * sin(W.x * .013)) + eclat * .22);
"""
COULEUR = COMMUN + """
float3 c = Teinte * lerp(float3(1, 1, 1), T * Inverse, Force);
c *= ((1 - Variation) + 2 * Variation * H) * float3(1, .985, .96) * lerp(1 - Macro, 1 + Macro, tache);
float3 nu = Use;
PEINTURE
c = lerp(c, nu, k * .8 * (1 - Peint));
c = lerp(c, nu, saturate(ray * Patine.x * .7));
c *= 1 - smoothstep(.60, .92, trace) * Patine.z * .35;
c *= 1 - doux * float3(.34, .40, .46);
c *= 1 + (G.z - .5) * 2 * Grain.y;
c *= 1 - .78 * fente;
c = lerp(c, Use, smoothstep(.72, 1, ao) * smoothstep(.25, .8, trace * .6 + eclat * .4) * Delave * .6);
c = lerp(c, Sale, saturate(crasse * .9));
c = lerp(c, Sale, file * .6);
c = lerp(c, LICHEN, plaque * .7);
c = lerp(c, lerp(MOUSSE0, MOUSSE1, eclat * ao), vert);
c = lerp(c, POUSSIERE, saturate(poudre * .5));
c *= 1 - .5 * flaque;
c *= lerp(1, lerp(.52, .9, Metal), eau);
return saturate(c);"""
for _nom, _teinte in (("LICHEN", LICHEN), ("MOUSSE0", MOUSSE[0]), ("MOUSSE1", MOUSSE[1]), ("POUSSIERE", POUSSIERE)):
    COULEUR = COULEUR.replace(_nom, "float3(%.4f, %.4f, %.4f)" % tuple(lineaire(_teinte)))
SURFACE = COMMUN + """
float rug = lerp(Rug0, Rug1, O.g) - k * Poli * (1 - Peint) + (.5 - G.z) * .25 * Grain.y - doux * .34;
rug += ray * Patine.x * lerp(.15, -.2, step(.5, Metal)) + (trace - .5) * Patine.z * .22 + crasse * .25 + plaque * .2 + vert * .4 + poudre * .5 + fente * .2;
rug = lerp(saturate(rug), .045, flaque);
float film = eau * smoothstep(.7, .97, N.z);
rug = lerp(rug, lerp(.10 + .28 * O.g, .03 + .11 * O.g, film), eau * .85);
return float4(max(rug, .04), Metal * saturate(1 - crasse), lerp(1, O.r, .8) * lerp(1, ao, .6) * (1 - .6 * fente), lerp(Reflet, .9, max(flaque, film)));"""
ECAILLES = """nu = Nu;
c = lerp(c, Nu, saturate(saturate(V.g * 1.15 + .06 - M.r - eclat * .12 - .24) * 8));"""
RELIEF = COMMUN + """
float e = saturate(max(Av, AvC)) * Pluie * saturate(N.z), plat = (1 - .9 * flaque) * (1 - .8 * eau * smoothstep(.7, .97, N.z));
float2 g = G.xy * 2 - 1;
g.x += sign(fx) * fente * (1 - fente) * 3;
pu = lerp(pu, float2(pu.y, -pu.x), Couche), g = lerp(g, float2(g.y, -g.x), Couche);
float2 n = (Nt.xy * Relief * (1 - .45 * e) * (1 - .6 * vert) + g * (Grain.x + 1.2 * vert)) * (1 - .6 * doux) + pu * (Patine.x + .5 * vert);
return normalize(float3(n * plat, max(Nt.z, .05)));"""
FIL = "float2 m = UV * Maille.xy; m = lerp(m, float2(-m.y, m.x), Couche); return float3(m + H * 3.7, 0);"           # le même, décalé d'une planche à l'autre : où courent les fentes
MAILLE = "float2 m = UV * Maille.xy; m = lerp(m, float2(-m.y, m.x), Couche); return float3(m, 0) / Pas;"          # en mètres, le fil du bois de haut en bas
# Le vent court sur la rue : une même rafale passe d'une plante à l'autre, et chaque feuille garde son propre tremblement.
SOUFFLE = """float2 d = normalize(float2(.82, .57));
float x = dot(P.xy, d) * .004;
float rafale = .55 + .45 * sin(T * .47 - x * 1.9 + 1.7 * sin(T * .19 - x));
float ph = H * 41 + dot(P, float3(.021, .017, .013));
float lent = sin(T * 1.15 - x * 6 + ph * .35), vif = sin(T * 5.3 + ph * 3.1) * .22 + sin(T * 8.9 + ph * 5.7) * .1;
float g = V.g * V.g * Vent * VentC * rafale;
return float3(d * (lent * .7 + .45 + vif), vif * .6 - .12 * abs(lent)) * g;"""
# Le verre coulé à la main : des veines plus claires et plus sombres, tournées d'un carreau à l'autre, et de loin en loin une bulle qui accroche le jour.
COULE = """float co, si; sincos(H * 6.283, si, co);
float2 w = float2(P.x + P.y, P.z), q = float2(w.x * co - w.y * si, w.x * si + w.y * co) * .15 + H * 37;
q += float2(.9 * sin(q.y * 1.3 + H * 11), .7 * sin(q.x * .9 + H * 23));
float veine = .62 * sin(q.x * 1.5 + 1.1 * sin(q.y * .8)) + .38 * sin(q.y * 2.3 + 1.4 * sin(q.x * .7 + 2));
float2 c = floor(w * .8), r = frac(w * .8) - .5;
float h = frac(sin(dot(c, float2(12.99, 78.23)) + H * 9) * 43758.5), b = length(r - (frac(h * 17) - .5) * .5) / (.05 + .09 * frac(h * 91));
float bulle = step(.94, h) * saturate(1.2 - b), bord = bulle * saturate(b);
return float3(1 + Coule * (.30 * veine - .30 * bord + .2 * bulle * (1 - saturate(b))), Coule * .035 * veine + bulle * r.x * 3, Coule * .03 * sin(q.y * 1.1 + veine) + bulle * r.y * 3);"""
FLAMME = """float3 n = normalize(N), v = normalize(C);
float coeur = pow(saturate(dot(n, v)), 1.6), h = V.g;
float3 c = lerp(float3(1, .16, .015), float3(1, .58, .17), saturate(coeur * 1.3 - h * .35));
c = lerp(c, float3(1, .82, .48), saturate(coeur * 1.6 - .75) * (1 - h * .6));
c = lerp(float3(.05, .12, .55) * .25, c, smoothstep(.0, .2, h));
float s = .86 + .10 * sin(T * 9.1 + H * 40) + .06 * sin(T * 23.7 + H * 77);
return c * Lumiere * s;"""
DANSE = """float h = V.g * V.g, a = H * 40 + P.x * .7;
return float3(sin(T * 6.1 + a) + .5 * sin(T * 13.3 + a * 2), cos(T * 5.3 + a) + .5 * sin(T * 11.9 + a), .8 * sin(T * 9.7 + a)) * h * Vent;"""
BRAISE = """float g = dot(T, float3(.2126, .7152, .0722));
float s = .75 + .25 * sin(Ti * .9 + H * 20 + dot(P, float3(.05, .04, .06)));
return Teinte * ((1 - Variation) + 2 * Variation * H) * g * g * 6 * Lumiere * s;"""
FUMEE = """float bord = 1 - smoothstep(.25, 1, V.b), h = V.g;
float n = saturate(sqrt(A) * 1.5 - .25) * saturate(sqrt(B) * 1.6 - .2);
return float3(saturate(n * 2.1) * bord * smoothstep(0, .05, h) * pow(1 - h, 1.35) * Densite, 0, 0);"""
VOLUTE = """float h = V.g;
float a = T * .55 + H * 6;
return float3(sin(a - h * 5) + .5 * sin(a * 2.3 - h * 9), cos(a * .8 - h * 4), 0) * h * Vent * VentC;"""


def existant_ou(nom, classe, fabrique, dossier=MATIERES):
    chemin = f"{dossier}/{nom}"
    a = u.load_asset(chemin) if u.EditorAssetLibrary.does_asset_exist(chemin) else None
    if a is None:
        a = u.AssetToolsHelpers.get_asset_tools().create_asset(nom, dossier, classe, fabrique)
    if not isinstance(a, classe):
        raise RuntimeError(f"{chemin} n'est pas du type attendu")
    return a


def enregistre(a):
    """Un enregistrement refusé (disque plein, fichier tenu) arrête l'import, au lieu de passer pour réussi."""
    if not u.EditorAssetLibrary.save_loaded_asset(a, False):
        raise RuntimeError("Non enregistré : " + a.get_path_name())


def collection(remise=False):
    """Le vent et la pluie de la maison. `remise` rétablit les valeurs d'origine, qu'un essai de pluie interrompu aurait laissées."""
    c = existant_ou("MPC_Sauge07", u.MaterialParameterCollection, u.MaterialParameterCollectionFactoryNew())
    if remise or [str(x.get_editor_property("parameter_name")) for x in c.get_editor_property("scalar_parameters")] != [n for n, _ in COLLECTION]:
        liste = []
        for nom, v in COLLECTION:
            p = u.CollectionScalarParameter()
            p.set_editor_property("parameter_name", nom)
            p.set_editor_property("default_value", v)
            liste.append(p)
        c.set_editor_property("scalar_parameters", liste)
    return c


class Graphe:
    def __init__(self, nom, **proprietes):
        self.lib, self.nom, self.y, self.faits = u.MaterialEditingLibrary, nom, -900, {}
        self.m = existant_ou(nom, u.Material, u.MaterialFactoryNew())
        self.lib.delete_all_material_expressions(self.m)
        for k, v in proprietes.items():
            self.m.set_editor_property(k, v)

    def noeud(self, classe, x=-700, **proprietes):
        n = self.lib.create_material_expression(self.m, classe, x, self.y)
        if n is None:
            raise RuntimeError(f"{self.nom} : nœud refusé, {classe}")
        self.y += 150
        for k, v in proprietes.items():
            n.set_editor_property(k, v)
        return n

    def une_fois(self, cle, fait):
        if cle not in self.faits:
            self.faits[cle] = fait()
        return self.faits[cle]

    def lie(self, de, vers, entree):
        n, sortie = de
        if not self.lib.connect_material_expressions(n, sortie, vers, entree):
            raise RuntimeError(f"{self.nom} : lien refusé, {sortie or 'sortie'} vers {entree}")

    def sort(self, de, propriete):
        n, sortie = de
        if not self.lib.connect_material_property(n, sortie, propriete):
            raise RuntimeError(f"{self.nom} : sortie refusée, {propriete}")

    def scalaire(self, nom, valeur=0.):
        return self.une_fois(nom, lambda: (self.noeud(u.MaterialExpressionScalarParameter, -1300, parameter_name=nom, default_value=valeur), ""))

    def teinte(self, nom, valeur=(1, 1, 1)):
        def fait():
            n = self.noeud(u.MaterialExpressionVectorParameter, -1300, parameter_name=nom, default_value=u.LinearColor(*valeur, 1))
            return n, "RGB"
        return self.une_fois(nom, fait)

    def commune(self, nom):
        return self.une_fois("MPC_" + nom, lambda: (self.noeud(u.MaterialExpressionCollectionParameter, -1300, collection=collection(), parameter_name=nom), ""))

    def image(self, nom, defaut, genre, coord=None):
        def fait():
            n = self.noeud(u.MaterialExpressionTextureSampleParameter2D, -1300, parameter_name=nom, texture=defaut, sampler_type=genre)
            if coord:
                self.lie(coord, n, "UVs")
            return n
        return self.une_fois(nom, fait)

    def usure(self, sortie):
        n = self.une_fois("usure", lambda: self.noeud(u.MaterialExpressionVertexColor, -1300))
        if sortie == "A":
            return n, "A"

        def rvb():                                                            # la sortie groupée n'a pas de nom stable : on la recompose
            a = self.noeud(u.MaterialExpressionAppendVector, -1100)
            self.lie((n, "R"), a, "A"), self.lie((n, "G"), a, "B")
            b = self.noeud(u.MaterialExpressionAppendVector, -1000)
            self.lie((a, ""), b, "A"), self.lie((n, "B"), b, "B")
            return b, ""
        return self.une_fois("usure3", rvb)

    def temps(self):
        return self.une_fois("temps", lambda: (self.noeud(u.MaterialExpressionTime, -1300), ""))

    def place(self):
        """Sans le vent : une tache ne glisse pas sur le rideau qui bouge."""
        return self.une_fois("place", lambda: (self.noeud(u.MaterialExpressionWorldPosition, -1300, world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS), ""))

    def local(self):
        def fait():
            n = self.noeud(u.MaterialExpressionTransformPosition, -1100)
            n.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
            n.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
            self.lie(self.place(), n, "")
            return n, ""
        return self.une_fois("local", fait)

    def normale_sommet(self):
        return self.une_fois("normale", lambda: (self.noeud(u.MaterialExpressionVertexNormalWS, -1300), ""))

    def regard(self):
        return self.une_fois("regard", lambda: (self.noeud(u.MaterialExpressionCameraVectorWS, -1300), ""))

    def code(self, texte, titre, sortie="CMOT_FLOAT3", **entrees):
        liste = []
        for nom in entrees:
            e = u.CustomInput()
            e.set_editor_property("input_name", nom)
            liste.append(e)
        n = self.noeud(u.MaterialExpressionCustom, -500, code=texte, description=titre, inputs=liste, output_type=getattr(u.CustomMaterialOutputType, sortie))
        for nom, de in entrees.items():
            self.lie(de, n, nom)
        return n, ""

    def canal(self, de, lettres):
        n = self.noeud(u.MaterialExpressionComponentMask, -250, **{x: x in lettres for x in "rgba"})
        self.lie(de, n, "")
        return n, ""

    def fini(self):
        rendu = self.lib.recompile_material(self.m)
        if rendu:
            raise RuntimeError(f"{self.nom} ne compile pas : {'; '.join(str(x) for x in rendu)}")
        enregistre(self.m)
        return self.m


P = u.MaterialProperty


def _entrees(g, tx, peint=False):
    """Ce que lisent toutes les matières pleines. `tx` : textures par défaut du graphe."""
    S = u.MaterialSamplerType
    c, o = g.image("Couleur", tx["Couleur"], S.SAMPLERTYPE_COLOR), g.image("ORM", tx["ORM"], S.SAMPLERTYPE_MASKS)
    uv = (g.noeud(u.MaterialExpressionTextureCoordinate, -1700), "")
    lis = lambda quoi, pas: g.canal(g.code(MAILLE, quoi, UV=uv, Maille=g.teinte("Maille"), Couche=g.scalaire("Couche"), Pas=pas), "rg")
    fil = g.canal(g.code(FIL, "Le fil, en mètres", UV=uv, Maille=g.teinte("Maille"), Couche=g.scalaire("Couche"), H=g.usure("A")), "rg")
    brut = S.SAMPLERTYPE_LINEAR_COLOR
    patine = g.image("Patine", tx["Patine"], brut, lis("Échelle de la patine", g.scalaire("PasPatine", PATINE)))
    menu = g.image("Menu", tx["Menu"], brut, lis("Échelle du menu", g.scalaire("PasMenu", .2)))
    e = dict(U=(patine, "RGB"), Ut=(patine, "A"), G=(menu, "RGB"), Patine=g.teinte("Vieux", (0, 0, 0)), Temps=g.teinte("Temps", (0, 0, 0)), Grain=g.teinte("Grain", (0, 0, 0)),
             Couche=g.scalaire("Couche"), Poli=g.scalaire("Poli"), Gras=g.scalaire("Gras", 1.), Fente=g.scalaire("Fente"), Fil=fil, Delave=g.scalaire("Delave"),
             Flaque=g.scalaire("Flaque"), Reflet=g.scalaire("Reflet", .5), Relief=g.scalaire("Relief", 1.), V=g.usure("RGB"), T=(c, "RGB"), O=(o, "RGB"), N=g.normale_sommet(), L=g.local(), H=g.usure("A"), P=g.place(),
             Av=g.scalaire("Averse"), AvC=g.commune("Averse"), Pluie=g.scalaire("Pluie"), Mobile=g.scalaire("Mobile", 1.), Logis=g.teinte("Logis", (0, 0, 0)), Arete=g.scalaire("Arete", 1.), Fond=g.scalaire("Fond", .5),
             Teinte=g.teinte("Teinte"), Use=g.teinte("Use"), Sale=g.teinte("Sale"), Inverse=g.teinte("Inverse"), Force=g.scalaire("Force", 1.), Variation=g.scalaire("Variation"),
             Macro=g.scalaire("Macro", .06), Rug0=g.scalaire("Rug0", .5), Rug1=g.scalaire("Rug1", .9), Metal=g.scalaire("Metal"), Peint=g.scalaire("Peint"))
    if peint:
        e["M"] = (g.image("Masque", tx["Masque"], S.SAMPLERTYPE_MASKS), "RGB")
        e["Nu"] = g.teinte("Nu")
    return e


def _lus(code, e):
    """Les entrées que ce texte nomme vraiment : un nœud n'en garde aucune de trop."""
    mots = set(re.findall(r"\w+", code))
    return {k: v for k, v in e.items() if k in mots}


def _habille(g, e, tx, peint=False):
    texte = COULEUR.replace("PEINTURE", ECAILLES if peint else "")
    e = {**e, "Nt": (g.image("Normale", tx["Normale"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL), "RGB")}
    couleur = g.code(texte, "Couleur", **_lus(texte, e))
    surface = g.code(SURFACE, "Rugosité, métal, ombre, reflet", "CMOT_FLOAT4", **_lus(SURFACE, e))
    relief = g.code(RELIEF, "Relief", **_lus(RELIEF, e))
    g.sort(couleur, P.MP_BASE_COLOR), g.sort(relief, P.MP_NORMAL)
    for lettre, sortie in (("r", P.MP_ROUGHNESS), ("g", P.MP_METALLIC), ("b", P.MP_AMBIENT_OCCLUSION), ("a", P.MP_SPECULAR)):
        g.sort(g.canal(surface, lettre), sortie)
    return couleur


def _vent(g):
    g.sort(g.code(SOUFFLE, "Vent", V=g.usure("RGB"), H=g.usure("A"), P=g.place(), T=g.temps(), Vent=g.scalaire("Vent"), VentC=g.commune("Vent")), P.MP_WORLD_POSITION_OFFSET)


def _fois(g, a, b):
    n = g.noeud(u.MaterialExpressionMultiply, -250)
    g.lie(a, n, "A"), g.lie(b, n, "B")
    return n, ""


def maitresses(tx):
    """`tx[jeu, carte]` : textures importées. Rend {genre: matière}."""
    M, B = u.MaterialShadingModel, u.BlendMode
    vieux = {"Patine": tx["patine", "Usure"], "Menu": tx["fibre", "Menu"]}
    bois, peinte, feuille, lin = ({c: tx[j, c] for c in ("Couleur", "Normale", "ORM", "Masque") if (j, c) in tx} | vieux for j in ("rough_wood", "wood_peeling_paint_weathered", "feuille", "rough_linen"))
    r = {}
    g = Graphe("M_Sauge07_Plein", shading_model=M.MSM_DEFAULT_LIT)
    _habille(g, _entrees(g, bois), bois)
    r["opaque"] = g.fini()
    g = Graphe("M_Sauge07_Peint", shading_model=M.MSM_DEFAULT_LIT)
    _habille(g, _entrees(g, peinte, True), peinte, True)
    r["peint"] = g.fini()
    for genre, nom, defaut in (("etoffe", "M_Sauge07_Etoffe", lin), ("feuille", "M_Sauge07_Feuille", feuille)):
        g = Graphe(nom, shading_model=M.MSM_TWO_SIDED_FOLIAGE, two_sided=True)
        c = _habille(g, _entrees(g, defaut), defaut)
        g.sort(_fois(g, c, g.scalaire("Lueur", .35)), P.MP_SUBSURFACE_COLOR)
        _vent(g)
        r[genre] = g.fini()
    g = Graphe("M_Sauge07_Cire", shading_model=M.MSM_SUBSURFACE)
    c = g.code("return Teinte * ((1 - Variation) + 2 * Variation * H) * lerp(.7, 1, V.r);", "Cire", Teinte=g.teinte("Teinte"), Variation=g.scalaire("Variation"), H=g.usure("A"), V=g.usure("RGB"))
    g.sort(c, P.MP_BASE_COLOR), g.sort(_fois(g, c, g.teinte("Chair", (1, .55, .25))), P.MP_SUBSURFACE_COLOR)
    g.sort(g.scalaire("Rug0", .4), P.MP_ROUGHNESS), g.sort(g.scalaire("Opacite", .45), P.MP_OPACITY)
    r["cire"] = g.fini()
    # Verre : la lumière du dehors prend sa couleur en entrant, et la lampe du dedans en sortant.
    g = Graphe("M_Sauge07_Verre", shading_model=M.MSM_THIN_TRANSLUCENT, blend_mode=B.BLEND_TRANSLUCENT, two_sided=True,
               translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    coule = g.code(COULE, "Verre coulé", P=g.place(), H=g.usure("A"), Coule=g.scalaire("Coule"))
    passe = g.code("return Teinte * ((1 - Variation) + 2 * Variation * H) * (1 - .6 * V.b) * lerp(.75, 1, V.r) * C.x;", "Teinte du verre", Teinte=g.teinte("Teinte"), Variation=g.scalaire("Variation"),
                   H=g.usure("A"), V=g.usure("RGB"), C=coule)
    mince = g.noeud(u.MaterialExpressionThinTranslucentMaterialOutput, -250)
    g.lie(passe, mince, "")
    g.sort(_fois(g, passe, g.scalaire("Corps", .05)), P.MP_BASE_COLOR)
    onde = g.code("float3 q = P * .09 + H * 50; return normalize(float3(sin(q.x + 2 * sin(q.z * .7)) * .03 + C.y, sin(q.z + 2 * sin(q.x * .6)) * .03 + C.z, 1));", "Verre soufflé", P=g.place(), H=g.usure("A"), C=coule)
    g.sort(onde, P.MP_NORMAL)
    g.sort(g.code("return float3(lerp(Rug0, Rug1, saturate(V.b + .3 * H)), 0, 0);", "Poli", V=g.usure("RGB"), H=g.usure("A"), Rug0=g.scalaire("Rug0", .05), Rug1=g.scalaire("Rug1", .2)), P.MP_ROUGHNESS)
    g.sort(g.scalaire("Opacite", .12), P.MP_OPACITY)
    lueur = g.code("return Teinte * float3(1, .81, .65) * Lueur * NuitC + Use * Lampe * V.g * C.x * C.x;", "Lueur de la pièce", C=coule, V=g.usure("RGB"), Use=g.teinte("Use"), Teinte=g.teinte("Teinte"), Lueur=g.scalaire("Lueur"), Lampe=g.scalaire("Lampe"), NuitC=g.commune("Nuit"))
    g.sort(lueur, P.MP_EMISSIVE_COLOR), g.sort(g.scalaire("Reflet", .5), P.MP_SPECULAR)
    r["verre"] = g.fini()
    g = Graphe("M_Sauge07_Flamme", shading_model=M.MSM_UNLIT)
    g.sort(g.code(FLAMME, "Flamme", N=g.normale_sommet(), C=g.regard(), V=g.usure("RGB"), H=g.usure("A"), T=g.temps(), Lumiere=g.scalaire("Lumiere", 14.)), P.MP_EMISSIVE_COLOR)
    g.sort(g.code(DANSE, "Danse", V=g.usure("RGB"), H=g.usure("A"), P=g.place(), T=g.temps(), Vent=g.scalaire("Vent", .35)), P.MP_WORLD_POSITION_OFFSET)
    r["flamme"] = g.fini()
    g = Graphe("M_Sauge07_Braise", shading_model=M.MSM_UNLIT)
    t = g.image("Couleur", bois["Couleur"], u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    g.sort(g.code(BRAISE, "Braise", Variation=g.scalaire("Variation"), T=(t, "RGB"), H=g.usure("A"), P=g.place(), Ti=g.temps(), Teinte=g.teinte("Teinte"), Lumiere=g.scalaire("Lumiere", 4.)), P.MP_EMISSIVE_COLOR)
    r["braise"] = g.fini()
    g = Graphe("M_Sauge07_Fumee", shading_model=M.MSM_DEFAULT_LIT, blend_mode=B.BLEND_TRANSLUCENT, two_sided=True,
               translucency_lighting_mode=u.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    vus = []
    for i, (tu, tv, vx, vy) in enumerate(((1.1, 1.3, .013, .11), (1.9, 2.1, -.021, .17))):
        uv = g.noeud(u.MaterialExpressionTextureCoordinate, -1500, u_tiling=tu, v_tiling=tv)
        pan = g.noeud(u.MaterialExpressionPanner, -1400, speed_x=vx, speed_y=vy)
        g.lie((uv, ""), pan, "Coordinate")
        vus.append((g.noeud(u.MaterialExpressionTextureSample, -1200, texture=tx["fumee", "Couleur"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR), "R"))
        g.lie((pan, ""), vus[-1][0], "UVs")
    op = g.code(FUMEE, "Volutes", A=vus[0], B=vus[1], V=g.usure("RGB"), Densite=g.scalaire("Densite", .62))
    g.sort(g.canal(op, "r"), P.MP_OPACITY), g.sort(g.teinte("Teinte", (.52, .5, .47)), P.MP_BASE_COLOR), g.sort(g.scalaire("Rug0", 1.), P.MP_ROUGHNESS)
    g.sort(g.code(VOLUTE, "Dérive", V=g.usure("RGB"), H=g.usure("A"), T=g.temps(), Vent=g.scalaire("Vent", 26.), VentC=g.commune("Vent")), P.MP_WORLD_POSITION_OFFSET)
    r["fumee"] = g.fini()
    g = Graphe("M_Sauge07_Vacille", material_domain=u.MaterialDomain.MD_LIGHT_FUNCTION)
    g.sort(g.code("float s = .84 + .09 * sin(T * 7.3) * sin(T * 2.1 + 1) + .07 * sin(T * 17.9 + 2 * sin(T * 3.7)); return float3(s, s, s);", "Le feu vacille", T=g.temps()), P.MP_EMISSIVE_COLOR)
    r["vacille"] = g.fini()
    return r


# Ce que change le lieu : meuble ou battant qui bouge, à l'abri ; bâti (sec dedans, mouillé dehors) ; jardin ; objet pendu sous la pluie ; étoffe au vent.
LIEUX = {"": {"Mobile": 1}, "_Bati": {"Pluie": 1, "Mobile": 0}, "_Dehors": {"Pluie": 1, "Mobile": 0}, "_Pendu": {"Pluie": 1, "Mobile": 1}, "_Vent": {"Arete": 0, "Mobile": 0}}
LOGIS = (482, 385, 380)                                                      # la maison vue de dessus, dans son propre repère : le bâti y est au sec
VENT = {"_Dehors": 3.2, "": .5, "_Bati": 1.5, "_Pendu": 0, "_Vent": 1.6}


def instance(table, nom, lieu, maitres, tx, finition=""):
    fiche = {**table["matieres"][nom], **(table["finitions"][finition][nom] if finition else {})}
    genre = fiche["genre"]
    if genre == "feu":
        genre = "braise" if fiche["jeu"] else "flamme"
    elif "peinture" in fiche:
        genre = "peint"
    lib = u.MaterialEditingLibrary
    mi = existant_ou(f"MI_Sauge07_{nom}{lieu}" + (finition and "_" + finition), u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    lib.set_material_instance_parent(mi, maitres[genre])
    nombres, teintes, jeu = {}, {}, fiche["jeu"]
    if genre not in ("flamme", "fumee"):
        teintes["Teinte"] = [1, 1, 1] if fiche.get("propre") else lineaire(fiche["teinte"])
        nombres["Variation"] = fiche["variation"]
    if genre in ("opaque", "peint", "etoffe", "feuille"):
        source = table["jeux"].get(jeu) or table["peints"][jeu]
        teintes.update(Use=lineaire(fiche["use"]), Sale=lineaire(fiche["sale"]), Inverse=[1, 1, 1] if fiche.get("propre") else [1 / m for m in source["moyenne"]])
        nombres.update(Force=1 if fiche.get("propre") else fiche["force"], Rug0=fiche["rugosite"][0], Rug1=fiche["rugosite"][1], Metal=fiche["metal"], Relief=fiche["relief"],
                       Arete=0 if genre == "feuille" else 1, Fond=.2 if genre == "feuille" else .5, Macro=0 if fiche.get("propre") else fiche.get("macro", .06), Peint=1 if genre == "peint" else 0)
        nombres.update(LIEUX[lieu], Flaque=fiche.get("flaque", 0), Averse=fiche.get("mouille", 0))
        age = table["vieux"][fiche["vieux"]]
        teintes.update(Logis=LOGIS if lieu == "_Bati" else (0, 0, 0), Vieux=age["patine"], Temps=age["temps"], Grain=[*age["grain"], 0], Maille=[*(fiche.get("etendue") or source["taille"]), 0])
        nombres.update(Couche=1 if source.get("tourne") else 0, Poli=age["poli"], Gras=age.get("gras", 1), Fente=age.get("fente", 0), Delave=age.get("delave", 0), Reflet=age.get("reflet", .5), PasPatine=table["patine"]["taille"], PasMenu=table["menus"][age["menu"]]["taille"])
        lib.set_material_instance_texture_parameter_value(mi, "Menu", tx[age["menu"], "Menu"])
        if genre == "peint":
            teintes["Nu"] = lineaire(fiche["peinture"])
    if genre == "feuille":
        nombres["Vent"] = VENT[lieu]
    if genre == "etoffe":
        nombres.update(Vent=VENT["_Vent"] if lieu == "_Vent" else 0, Lueur=fiche.get("lueur", .45 if lieu == "_Vent" else .08))
    if genre == "verre":
        teintes["Use"] = lineaire(fiche["use"])                              # la couleur de la lampe derrière la vitre
        nombres.update(Rug0=fiche["rugosite"][0], Rug1=fiche["rugosite"][1], Opacite=fiche.get("opacite", .22), Corps=fiche.get("corps", .12), Lueur=.35, Lampe=fiche.get("lumiere", 0), Reflet=fiche.get("reflet", .5), Coule=fiche.get("coule", 0))
    if genre in ("flamme", "braise"):
        nombres["Lumiere"] = fiche["lumiere"]
    for k, v in nombres.items():
        lib.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in teintes.items():
        lib.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*map(float, v), 1.))
    if jeu and genre != "fumee":
        for carte in ("Couleur",) if genre == "braise" else ("Couleur", "Normale", "ORM") + (("Masque",) if genre == "peint" else ()):
            lib.set_material_instance_texture_parameter_value(mi, carte, tx[jeu, carte])
    lib.update_material_instance(mi)
    enregistre(mi)
    return mi
