"""Les figurants d'essai de l'arrivée à Oréa : âge, carrure, vêtements. Ils seront remplacés par les personnages du jeu.

    python tools/scenes/apercu/corps_arrivee.py <dossier mpfb2> <dossier de sortie>

Écrit un fichier par corps, en deux finesses : « pres » pour les portraits, « loin » pour la foule.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gens import CHEVEU, CUIR, LAINE, MARQUE, OS, TOILE, Atelier, Gens  # noqa: E402

IVOIRE, CREME, SAUGE, INDIGO, AMBRE, ROUILLE, BRUN, ARDOISE, NUIT, LIN = ((.74, .68, .55), (.80, .75, .64), (.36, .44, .34), (.19, .24, .40), (.63, .42, .16), (.50, .22, .13), (.30, .20, .13), (.24, .25, .28), (.11, .12, .17), (.62, .55, .43))
CLAIR, MAT, HALE, FONCE, NOIR = ((.78, .57, .46), (.68, .47, .34), (.60, .40, .28), (.42, .26, .17), (.27, .165, .11))
CH = {"noir": (.045, .035, .03), "brun": (.12, .07, .04), "roux": (.34, .13, .05), "blond": (.46, .32, .16), "gris": (.42, .41, .40), "blanc": (.70, .69, .66), "chatain": (.20, .12, .07)}

# nom : taille, sexe (0 femme, 1 homme), âge, muscle, poids, teint (afrique, asie, europe), peau, tenue
GENS = {
    "héros": dict(h=1.76, s=.5, a=27, m=.62, p=.42, t=(.25, .3, .45), peau=MAT, haut=(LIN, TOILE, 1.95), jupe=.40, bas=ARDOISE, ceinture=BRUN, cheveux=("courts", CH["brun"]), echarpe=SAUGE),
    "Vadrille": dict(h=1.69, s=.5, a=25, m=.45, p=.40, t=(.3, .2, .5), peau=HALE, haut=(INDIGO, LAINE, 1.9), jupe=.43, bas=BRUN, ceinture=BRUN, cheveux=("courts", CH["chatain"]), echarpe=AMBRE, traits={"mouth/mouth-angles-up": .5, "nose/nose-base-up": .5}),
    "Toumandre": dict(h=2.03, s=.92, a=52, m=.85, p=.62, t=(.55, .1, .35), peau=FONCE, haut=(CREME, TOILE, .95), jupe=.44, bas=NUIT, ceinture=BRUN, cheveux=("courts", CH["gris"]), bras=1.15, fougere=(.63, .42, .31), traits={"chin/chin-jaw-drop-incr": .3, "head/head-rectangular": .6}),
    "Voltebrise": dict(h=1.68, s=.25, a=31, m=.35, p=.18, t=(.1, .75, .15), peau=CLAIR, haut=(SAUGE, TOILE, .8), jupe=.36, bas=CREME, ceinture=IVOIRE, cheveux=("longs", CH["noir"]), nus=True, bras=1.3),
    "Arpemonde": dict(h=1.80, s=.7, a=61, m=.4, p=.45, t=(.2, .2, .6), peau=MAT, haut=(AMBRE, CUIR, 2.), jupe=.17, fente=16, bas=BRUN, ceinture=BRUN, cheveux=("courts", CH["blanc"]), echarpe=ROUILLE, traits={"nose/nose-hump-incr": .8}),
    "Fournaubin": dict(h=1.83, s=.95, a=38, m=.72, p=.72, t=(.05, .05, .9), peau=CLAIR, haut=(ARDOISE, TOILE, 1.05), jupe=.45, bas=NUIT, ceinture=CUIR and BRUN, cheveux=("courts", CH["roux"]), bras=.95),
    "Seuillan": dict(h=1.78, s=.9, a=41, m=.66, p=.45, t=(.1, .1, .8), peau=MAT, haut=(ARDOISE, LAINE, 2.), jupe=.30, fente=10, bas=NUIT, ceinture=BRUN, cheveux=("courts", CH["brun"]), echarpe=ROUILLE),
    "Tardemain": dict(h=1.74, s=.9, a=47, m=.6, p=.4, t=(.1, .05, .85), peau=HALE, haut=(CREME, TOILE, 1.4), jupe=.46, gilet=BRUN, bas=SAUGE, ceinture=BRUN, cheveux=("bonnet", ROUILLE)),
    "Faufiline": dict(h=1.62, s=.06, a=44, m=.4, p=.62, t=(.6, .1, .3), peau=FONCE, haut=(AMBRE, TOILE, 1.5), jupe=.09, ceinture=IVOIRE, cheveux=("foulard", CREME)),
    "Versatout": dict(h=1.71, s=.9, a=55, m=.5, p=.93, t=(.2, .1, .7), peau=CLAIR, haut=(ROUILLE, TOILE, 1.2), jupe=.46, bas=ARDOISE, tablier=CREME, ceinture=BRUN, cheveux=("courts", CH["gris"]), bras=.72, traits={"mouth/mouth-angles-up": .7}),
    "Renversine": dict(h=1.66, s=.05, a=29, m=.45, p=.5, t=(.05, .1, .85), peau=CLAIR, haut=(SAUGE, TOILE, 1.0), jupe=.12, tablier=CREME, ceinture=CREME, cheveux=("longs", CH["blond"]), bras=.9),
    "Écuelline": dict(h=1.60, s=.04, a=58, m=.55, p=.85, t=(.15, .1, .75), peau=HALE, haut=(ROUILLE, LAINE, 1.05), jupe=.10, tablier=LIN, ceinture=BRUN, cheveux=("foulard", INDIGO), bras=.95),
    "Indélébelle": dict(h=1.58, s=.03, a=73, m=.25, p=.30, t=(.1, .1, .8), peau=CLAIR, haut=(NUIT, LAINE, 2.), jupe=.08, ceinture=ARDOISE, cheveux=("courts", CH["blanc"]), echarpe=CREME),
    "Perluise": dict(h=1.67, s=.05, a=36, m=.35, p=.45, t=(.3, .5, .2), peau=MAT, haut=(INDIGO, LAINE, 1.9), jupe=.08, ceinture=AMBRE, cheveux=("longs", CH["noir"])),
    "Contrelise": dict(h=1.70, s=.1, a=42, m=.6, p=.42, t=(.5, .2, .3), peau=FONCE, haut=(NUIT, LAINE, 2.), jupe=.36, bas=ARDOISE, ceinture=ROUILLE, cheveux=("foulard", ROUILLE)),
    "Bastingale": dict(h=1.77, s=.08, a=57, m=.65, p=.6, t=(.05, .05, .9), peau=HALE, haut=(INDIGO, LAINE, 2.), jupe=.28, fente=12, bas=NUIT, ceinture=BRUN, cheveux=("courts", CH["gris"])),
    "Lampyrelle": dict(h=1.69, s=.04, a=64, m=.4, p=.35, t=(.2, .3, .5), peau=MAT, haut=(CREME, LAINE, 2.), jupe=.07, ceinture=AMBRE, cheveux=("longs", CH["blanc"]), echarpe=AMBRE, traits={"head/head-oval": .5}),
    "enfant 1": dict(h=1.14, s=.5, a=7.5, m=.5, p=.5, t=(.2, .2, .6), peau=CLAIR, haut=(ROUILLE, TOILE, 1.6), jupe=.42, bas=ARDOISE, ceinture=LIN, cheveux=("courts", CH["roux"])),
    "enfant 2": dict(h=1.04, s=.4, a=6, m=.5, p=.5, t=(.8, .1, .1), peau=NOIR, haut=(AMBRE, TOILE, 1.5), jupe=.38, bas=INDIGO, ceinture=CREME, cheveux=("courts", CH["noir"])),
    "enfant 3": dict(h=1.24, s=.3, a=9, m=.5, p=.45, t=(.1, .7, .2), peau=CLAIR, haut=(SAUGE, TOILE, 1.9), jupe=.16, ceinture=IVOIRE, cheveux=("longs", CH["noir"])),
    "enfant 4": dict(h=1.10, s=.7, a=7, m=.5, p=.6, t=(.2, .1, .7), peau=MAT, haut=(INDIGO, LAINE, 1.9), jupe=.44, bas=BRUN, ceinture=BRUN, cheveux=("bonnet", ROUILLE)),
    "enfant 5": dict(h=1.00, s=.2, a=5, m=.45, p=.55, t=(.6, .2, .2), peau=MAT, haut=(CREME, LAINE, 1.8), jupe=.40, bas=ROUILLE, ceinture=ROUILLE, cheveux=("bonnet", SAUGE)),
}


def _foule():
    """Douze passants tirés d'une graine : toujours les mêmes."""
    g = np.random.default_rng(1300)
    peaux, cheveux, hauts = [CLAIR, MAT, HALE, FONCE, NOIR, MAT], list(CH.values()), [IVOIRE, SAUGE, INDIGO, AMBRE, ROUILLE, ARDOISE, LIN, BRUN, CREME, NUIT, SAUGE, ROUILLE]
    for i in range(12):
        femme = i % 2 == 0
        t = g.dirichlet((1, 1, 1))
        robe = femme and g.random() < .65
        coiffe = ("longs" if g.random() < .45 else "foulard") if femme else ("courts" if g.random() < .65 else "bonnet")
        c = cheveux[g.integers(len(cheveux))] if coiffe in ("longs", "courts") else hauts[g.integers(12)]
        yield f"foule {i}", dict(h=float(g.normal(1.64 if femme else 1.77, .055)), s=.08 if femme else .92, a=float(g.uniform(20, 72)), m=float(g.uniform(.3, .75)), p=float(g.uniform(.25, .8)), t=tuple(t), peau=peaux[int(np.argmax(t) == 0) * 3 + g.integers(2) if t[0] > .5 else g.integers(3)],
                                   haut=(hauts[i], LAINE if g.random() < .5 else TOILE, float(g.uniform(1.0, 2.))), jupe=float(g.uniform(.08, .14)) if robe else float(g.uniform(.34, .46)), bas=None if robe else [ARDOISE, BRUN, NUIT][g.integers(3)],
                                   ceinture=[BRUN, LIN, AMBRE][g.integers(3)], cheveux=(coiffe, c), echarpe=hauts[g.integers(12)] if g.random() < .4 else None, tablier=CREME if femme and g.random() < .3 else None)


GENS |= dict(_foule())


def tailler(atelier, d, graine=0):
    g = Gens(atelier, d.get("traits"), d["h"], sexe=d["s"], age=d["a"], muscle=d["m"], poids=d["p"], peau=d["t"])
    coul, mat, manches = d["haut"]
    g.peau(d["peau"], bras=d.get("bras", max(0, 2.02 - manches) if manches < 2 else 0), pieds=d.get("nus", False), sourcils=np.array(d["cheveux"][1]) * .8 if d["cheveux"][0] in ("courts", "longs") else CH["brun"])
    if d.get("fougere"):                        # la marque de la foudre, à son bras droit
        g.fougere(d["fougere"])
    z = g.haut(coul, mat, manches=manches, bas="taille", ample=.020 if mat == LAINE else .016, graine=graine)
    if d.get("gilet"):
        g.haut(d["gilet"], LAINE, manches=.12, bas="taille", ample=.030, graine=graine + 2)
    j = d["jupe"]
    g.jupe(coul, j, mat, plis=.020 if j < .2 else .012, fente=d.get("fente"), graine=graine, ample=1.30 if d.get("fente") else 1., haut=.10 if d.get("fente") else 0.)
    if d.get("bas"):
        g.pantalon(d["bas"], sous=None if d.get("fente") else j, graine=graine + 3, bas=.10 if d.get("nus") else .13)
    if not d.get("nus"):
        g.bottes(BRUN, .16 if j < .2 else .21)
    g.ceinture(d["ceinture"], z, .034 * d["h"] / 1.7, .030, CUIR if d["ceinture"] is BRUN else TOILE)
    if d.get("tablier"):
        g.tablier(d["tablier"], max(j, .16) + .03, z)
    if d.get("echarpe"):
        g.echarpe(d["echarpe"])
    g.cheveux(d["cheveux"][1], d["cheveux"][0], graine=graine)
    return g


def alleger(m, triangles):
    """Une version pour la foule : moins de triangles, les mêmes os."""
    import fast_simplification as fs
    from scipy.spatial import cKDTree
    k = 1 - triangles / len(m["t"])
    if k <= 0:
        return m
    r = {q: [] for q in "vniwcmt"}
    n = 0
    for mat in np.setdiff1d(m["m"], [MARQUE]):                       # matière par matière : les bords restent nets
        t = m["t"][m["m"][m["t"][:, 0]] == mat]
        u, inv = np.unique(t, return_inverse=True)
        v, f = fs.simplify(m["v"][u].astype(np.float32), inv.reshape(-1, 3).astype(np.int32), target_reduction=float(np.clip(k, 0, .97)) if len(t) > 300 else 0., agg=5)
        if not len(f):
            continue
        q = u[cKDTree(m["v"][u]).query(v)[1]]
        r["v"].append(v), r["n"].append(m["n"][q]), r["i"].append(m["i"][q]), r["w"].append(m["w"][q]), r["c"].append(m["c"][q]), r["m"].append(m["m"][q]), r["t"].append(f.astype(np.uint32) + n)
        n += len(v)
    return {**{q: np.concatenate(r[q]) for q in r}, "j": m["j"]}


def produire(mpfb, sortie, noms=None):
    sortie = Path(sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    at = None
    code = hashlib.sha256(Path(__file__).read_bytes() + Path(__file__).with_name("gens.py").read_bytes()).hexdigest()[:12]
    for i, (nom, d) in enumerate(GENS.items()):
        f = sortie / f"{nom.replace(' ', '_')}.npz"
        if (noms and nom not in noms) or (f.exists() and str(np.load(f, allow_pickle=False)["code"]) == code):
            continue
        at = at or Atelier(mpfb)
        g = tailler(at, d, i)
        m = g.fini()
        loin = alleger(m, 9000)                 # de loin, la marque ne se voit plus : elle ne coûte rien
        os_ = list(m["j"])
        tete, u = g.tete
        np.savez(f, code=code, os=np.array(os_), j=np.array([m["j"][o] for o in os_], np.float32), tete_debut=g.depart[tete], tete_source=u, **{"p_" + k: m[k] for k in "vniwcmt"}, **{"l_" + k: loin[k] for k in "vniwcmt"})
        print(nom, round(g.h, 2), "m ;", len(m["t"]), "triangles de près,", len(loin["t"]), "de loin", flush=True)


if __name__ == "__main__":
    produire(sys.argv[1], sys.argv[2], sys.argv[3:] or None)
