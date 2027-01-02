"""Les preuves : le donjon se joue du début à la fin, les combats y tiennent, rien n'encombre l'arène et l'on n'y voit aucun trou.

Chaque fonction rend un dictionnaire de mesures et lève `Refus` si une règle est rompue. Rien n'est supposé : le joueur est une capsule
qui marche sur les volumes de collision livrés, et les rayons frappent les maillages livrés.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import kit as K, kit_arene as A, kit_equipe as E, regles as G
from .marche import ENJAMBE, PAS, PENTE, RAYON, TAILLE, Terrain, hauteur_saut, volumes

RACINE = Path(__file__).resolve().parents[2]
# portées d'interaction du jeu : design/data/realm.json
PORTEE = dict(cle=2.68, levier=2.35, coffre=1.96, monte_charge=2.35, secret=1.86, texte=1.86, sortie=2.35, repos=2.35, objet=2.68)
HAUTEUR_MAIN = 1.9


class Refus(AssertionError):
    """Une règle est rompue. Le message dit laquelle et où."""


def exige(vrai, message):
    if not vrai:
        raise Refus(message)


# ---- 1. l'emboîtement --------------------------------------------------------------------------------------------------------
def emboitement(D):
    """Chaque module est sur la grille du générateur : sols au centre des cases, murs et portes au milieu des bords."""
    P, faux = D.plan, []
    for q in D.poses:
        n = q.module
        if not n.startswith(("sol_", "volee_", "tournant_", "voute_", "mur_", "chambranle")):
            continue
        x, y = q.m[0, 3] / K.CASE + P.origine[0], -q.m[1, 3] / K.CASE + P.origine[1]
        u, v = (x * 2) % 2, (y * 2) % 2                      # 0 : ligne de grille, 1 : milieu de case
        attendu = {(1, 1)} if n.startswith(("sol_", "volee_", "tournant_", "voute_")) else {(0, 1), (1, 0)}
        a = (round(u) % 2, round(v) % 2)
        if a not in attendu or abs(u - round(u)) > 1e-6 or abs(v - round(v)) > 1e-6:
            faux.append(f"{n} en ({x:.3f}, {y:.3f})")
        yaw = np.degrees(np.arctan2(q.m[1, 0], q.m[0, 0])) % 90
        if min(yaw, 90 - yaw) > 1e-6:
            faux.append(f"{n} tourné de {yaw:.2f}°")
    exige(not faux, f"hors de la grille : {faux[:5]}")
    # une case, un sol
    sols = Counter()
    for q in D.poses:
        if q.module.startswith(("sol_", "volee_", "tournant_")):
            sols[round(q.m[0, 3], 2), round(q.m[1, 3], 2)] += 1
    exige(max(sols.values()) == 1, "deux sols sur la même case")
    return dict(modules=len(D.modules), poses=len(D.poses), sols=len(sols))


# ---- 2. le parcours --------------------------------------------------------------------------------------------------------------
def pieces_logiques(D, ouvert, montes):
    """Pièces que les règles du générateur ouvrent, d'après son graphe seul."""
    P = D.plan
    vus, bord = {P.depart}, [P.depart]
    while bord:
        a = bord.pop()
        for l in P.liens:
            if l.genre == "drop":
                va = [l.b] if l.a == a else []
            elif l.genre in ("lift", "shortcut"):
                va = [l.b if l.a == a else l.a] if a in (l.a, l.b) and l.id in montes else []
            elif a in (l.a, l.b) and (l.genre == "open" or {"key": f"cle:{l.arg}", "lever": f"levier:{l.arg}", "cleared": f"combat:{l.arg}", "secret": f"secret:{l.id}",
                                                            "low_tide": "maree:basse", "high_tide": "maree:haute"}.get(l.genre) in ouvert):
                va = [l.b if l.a == a else l.a]
            else:
                va = []
            for b in va:
                if b not in vus:
                    vus.add(b)
                    bord.append(b)
    return vus


def _case(P, x, y):
    return int(np.floor(x / K.CASE + P.origine[0])), int(np.floor(-y / K.CASE + P.origine[1]))


def pieces_foulees(D, T, vu):
    """Pièces où le corps a mis les pieds."""
    x = T.xyz(np.where(vu >= 0)[0])
    c = np.floor(np.column_stack([x[:, 0] / K.CASE + D.plan.origine[0], -x[:, 1] / K.CASE + D.plan.origine[1]])).astype(int)
    r = set()
    for a, b in np.unique(c, axis=0):
        q = D.plan.cases.get((int(a), int(b)))
        if q and q[0] == "p":
            r.add(q[1])
    return r


def parcours(D, V=None, saute=False, vitesse_saut=4.2, marees=("basse", "haute")):
    """Joue le donjon étape par étape. À chaque étape, ce que le corps atteint doit être exactement ce que les règles ouvrent :
    ni porte infranchissable, ni raccourci que personne n'a prévu, en marchant comme en sautant."""
    V = V or volumes(D)
    T = Terrain(D, V, hauteur_saut(vitesse_saut) if saute else 0.0)
    par_genre = defaultdict(list)
    for r in D.reperes:
        par_genre[r.genre].append(r)
    departs = [r.p for r in par_genre["depart"]]
    s0 = [T.sol_sous(p) for p in departs]
    exige(min(s0) >= 0, f"un point de départ n'a pas de sol libre : {[p for p, s in zip(departs, s0) if s < 0]}")
    roles = {m.condition: [] for m in D.mobiles}
    for m in D.mobiles:
        roles[m.condition].append(m.id if m.genre != "plaque" else m.id)
    ouvert, montes, etapes, trouves = {f"maree:{m}" for m in marees}, set(), [], set()
    for tour in range(64):
        libres = {i for c in ouvert for i in roles.get(c if not c.startswith("secret:") else "secret", []) if not c.startswith("secret:") or i == f"secret{c[7:]}"}
        T.ouvre(libres)
        graines = [T.sol_sous(p) for p in departs] + [T.sol_sous(r.p) for r in par_genre["monte_charge"] if r.donnees["lien"] in montes and r.donnees.get("utilise")]
        vu, de = T.atteint([s for s in graines if s >= 0])
        foulees, dues = pieces_foulees(D, T, vu), pieces_logiques(D, ouvert, montes)
        exige(foulees == dues, f"étape {tour} ({'en sautant' if saute else 'en marchant'}, ouvert : {sorted(ouvert)}) : en trop {sorted(foulees - dues)}, manquent {sorted(dues - foulees)}")
        touche = lambda r, g: bool((vu[T.autour(r.p, PORTEE[g], HAUTEUR_MAIN)] >= 0).any())
        neuf = set()
        for r in par_genre["cle"]:
            if touche(r, "cle"):
                neuf.add(f"cle:{r.donnees['numero']}")
        for r in par_genre["levier"]:
            if touche(r, "levier"):
                neuf.add(f"levier:{r.donnees['numero']}")
        for r in par_genre["combat"]:
            if (vu[T.autour(r.p, 1.0, 0.5)] >= 0).any():
                neuf.add(f"combat:{r.donnees['rencontre']}")
        for r in par_genre["secret"]:
            if touche(r, "secret"):
                neuf.add(f"secret:{r.donnees['lien']}")
        monte = set()
        for r in par_genre["monte_charge"]:
            l = D.plan.liens[r.donnees["lien"]]
            if touche(r, "monte_charge") and f"p{l.b}" == r.lieu:
                monte.add(l.id)
        for g in ("coffre", "texte", "repos", "sortie", "objet"):
            for r in par_genre[g]:
                if touche(r, g) or g == "texte" and bool((vu[T.autour(r.p, 2.6, 2.2)] >= 0).any()):
                    trouves.add((g, r.nom, r.lieu))
        etapes.append(dict(ouvre=sorted(neuf - ouvert) + [f"monte-charge:{i}" for i in sorted(monte - montes)], pieces=len(foulees), sol_m2=round(float((vu >= 0).sum()) * PAS * PAS, 1)))
        if neuf <= ouvert and monte <= montes:
            break
        # une seule clé, un seul combat à la fois : l'ordre joué est celui que l'on rapporte
        ouvert |= neuf
        montes |= monte
        for r in par_genre["monte_charge"]:
            if r.donnees["lien"] in montes:
                r.donnees["utilise"] = True
    for r in par_genre["monte_charge"]:
        r.donnees.pop("utilise", None)
    exige(foulees == set(range(len(D.plan.pieces))), f"pièces jamais atteintes : {sorted(set(range(len(D.plan.pieces))) - foulees)}")
    du = [(g, r.nom, r.lieu) for g in ("coffre", "texte", "repos", "sortie", "objet") for r in par_genre[g]]
    exige(set(du) <= trouves, f"hors de portée de main : {sorted(set(du) - trouves)}")
    return dict(mode="saut" if saute else "marche", etapes=etapes, pieces=len(foulees), reperes=len(du)), T, vu, de


def pentes(D, V):
    """Aucune rampe plus raide que ce qu'Unreal laisse monter."""
    pire = 1.0
    for q, (a, b) in ((k, (V.debut[i], V.debut[i + 1])) for i, k in enumerate(V.pose_)):
        if q >= 0 and D.poses[q].module.startswith("volee"):
            z = V.plans[a:b, 2]
            pire = min(pire, float(z[(z > 0.05) & (z < 0.9999)].min(initial=1.0)))
    exige(pire >= PENTE, f"escalier trop raide : {np.degrees(np.arccos(pire)):.1f}°")
    return dict(pente_max_deg=round(float(np.degrees(np.arccos(pire))), 1))


# ---- 3. les combats ------------------------------------------------------------------------------------------------------------------
A_FLEUR = ("cadran_", "poste_", "caniveau_", "traces_")  # incrustés dans le sol : `equipe` vérifie qu'ils ne dépassent pas


def combats(D, T, vu, hauteur_libre=4.0):
    """Le disque de combat est plat, vide, entier, et chaque place de départ y tient debout."""
    R, listes = G.donjon(D.plan.id)["arena_radius_m"], G.rencontres(D.plan.id)
    P, r = D.plan, []
    n = int(np.ceil((R + 2) / PAS))
    ai, aj = np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1), indexing="ij")
    for q in (r for r in D.reperes if r.genre == "combat"):
        cx, cy, cz = q.p
        libre = q.donnees["rayon_libre_m"]
        exige(libre >= R + 1.2, f"{q.nom} : {libre:.2f} m libres pour un combat de {R} m et un corps de 1,20 m")
        i0, j0 = int((cx - T.x0) / PAS), int((cy - T.y0) / PAS)
        x, y = T.x0 + (i0 + ai + 0.5) * PAS - cx, T.y0 + (j0 + aj + 0.5) * PAS - cy
        d = np.hypot(x, y)
        dedans = d <= R
        c = ((i0 + ai) * T.ny + j0 + aj)[dedans]
        mauvais, ecart = 0, 0.0
        for k in c:
            s = [t for t in range(T.debut[k], T.debut[k + 1]) if abs(T.hi[t] - cz) < 0.5]
            if not s or not T.ok[s[0]] or vu[s[0]] < 0:
                mauvais += 1
            else:
                ecart = max(ecart, abs(float(T.hi[s[0]]) - cz))
        exige(mauvais == 0, f"{q.nom} : {mauvais} colonnes du disque de {R} m ne portent pas un joueur")
        exige(ecart < 0.01, f"{q.nom} : le sol varie de {ecart * 100:.1f} cm")
        # rien de visible dans le disque, sous quatre mètres
        intrus = Counter()
        for p in D.poses:
            if p.lieu != q.lieu or "_sol_" in p.module or "medaillon" in p.module or p.module.startswith(A_FLEUR):
                continue
            v = D.modules[p.module].maille(1).sommets() @ p.m[:3, :3].T + p.m[:3, 3]      # le détail 0 s'en écarte de deux centimètres au plus, loin de la marge de 80
            k = (np.hypot(v[:, 0] - cx, v[:, 1] - cy) < R + RAYON) & (v[:, 2] < cz + hauteur_libre) & (v[:, 2] > cz + 0.006)      # la chaîne de garde dort dans sa rigole
            if k.any():
                intrus[p.module] += int(k.sum())
        exige(not intrus, f"{q.nom} : dans le disque de combat, {dict(intrus)}")
        a = np.radians(q.lacet)
        pos = [(-9.0, (i - 1.5) * 2.0) for i in range(4)] + [(3.0 + (i % 2), (i - 1) * 3.0) for i in range(max(1, len(listes.get(q.nom, [1]))))]
        for u, w in pos:
            s = T.sol_sous((cx + u * np.cos(a) - w * np.sin(a), cy + u * np.sin(a) + w * np.cos(a), cz))
            exige(s >= 0 and vu[s] >= 0, f"{q.nom} : la place ({u}, {w}) est prise")
        r.append(dict(combat=q.nom, creatures=listes.get(q.nom), rayon_m=R, libre_m=libre, planeite_mm=round(ecart * 1000, 1), axe_deg=q.lacet, places=len(pos)))
    exige({x["combat"] for x in r} == set(listes), f"combats sans arène : {set(listes) - {x['combat'] for x in r}}")
    return r


REPERES_BATIS = {"lampe": ("lanterne_geante",), "chaine": ("chaine_gouffre",), "casque": ("enseigne_casque",), "ancre": ("ancre_murale",)}


def equipe(D, yeux=160, points=400, detail=1):
    """La salle du gardien dit vrai et sert à l'équipe : cercles aux portées exactes des attaques, un poste par personne de la plus grande équipe,
    quatre repères qu'on ne confond pas et que l'on voit de n'importe où dans le combat."""
    q = next(r for r in D.reperes if r.genre == "combat" and r.donnees["gardien"])
    c, combat = np.array(q.p), G.combat(q.nom)
    portees, mesure = G.portees(combat.creatures[0], combat.rayon), {}
    dit = {(r.nom, r.donnees["rayon_m"], r.donnees["rang"]) for r in D.reperes if r.genre == "portee"}
    exige(dit == {(p.nom, p.rayon, p.rang) for p in portees}, f"cercles au sol {sorted(dit)} ; portées des attaques {portees}")
    poses = [p for p in D.poses if p.lieu == q.lieu]
    sommets = lambda p, m: D.modules[p.module].maille(0).sommets(m) @ p.m[:3, :3].T + p.m[:3, 3]
    for p in portees:                                       # la bande d'ivoire va de la portée à la portée plus le corps d'un joueur
        pose = next(x for x in poses if x.module.startswith(f"cadran_{p.rayon:g}_{p.rang}".replace(".", "p")))
        r = np.linalg.norm((sommets(pose, "Os") - c)[:, :2], axis=1)
        exige(abs(r.min() - p.rayon) < 0.004 and abs(r.max() - p.rayon - G.CORPS) < 0.004, f"{p.nom} : bande de {r.min():.3f} à {r.max():.3f} m pour une portée de {p.rayon} m")
        mesure[p.nom] = [round(float(r.min()), 3), round(float(r.max()), 3)]
    for p in poses:
        if p.module.startswith(A_FLEUR):
            z = sommets(p, None)
            exige(z[:, 2].max() - c[2] <= 0.006, f"{p.module} dépasse du sol de {(z[:, 2].max() - c[2]) * 1000:.1f} mm")
    # les postes
    postes = sorted((r for r in D.reperes if r.genre == "poste"), key=lambda r: r.donnees["rang"])
    exige(len(postes) == combat.groupe[2], f"{len(postes)} postes pour une équipe de {combat.groupe[2]}")
    x = np.array([r.p for r in postes]) - c
    loin = np.linalg.norm(x[:, :2], axis=1)
    onde = max([p.rayon + G.CORPS for p in portees if p.forme == "around"] or [0])
    exige(loin.max() + G.RAYON_POSTE <= combat.rayon, "un poste sort du disque de combat")
    exige(loin.min() - G.RAYON_POSTE >= onde, f"un poste est dans l'onde de {onde:.2f} m")
    ecarts = [float(np.linalg.norm(x[i] - x[j])) for i in range(len(x)) for j in range(i)]
    exige(min(ecarts) >= 2 * G.cercle_par_joueur(combat.creatures[0]) + 2 * G.CORPS, f"deux postes à {min(ecarts):.2f} m l'un de l'autre")
    exige(len({r.donnees["signe"] for r in postes}) == len(postes) == len({r.nom for r in postes}), "deux postes portent le même signe ou le même mot")
    # les repères géants : écart entre eux, taille apparente, visibilité depuis tout le disque
    geants = sorted((r for r in D.reperes if r.genre == "repere_geant"), key=lambda r: r.donnees["rang"])
    caps = np.sort([np.degrees(np.arctan2(*(np.array(r.p) - c)[1::-1])) % 360 for r in geants])
    tour = np.diff(np.append(caps, caps[0] + 360))
    exige(tour.min() >= 50, f"deux repères à {tour.min():.0f}° l'un de l'autre")
    S = Scene(D, {q.lieu}, detail)
    k = np.arange(yeux) + 0.5
    rr, th = (combat.rayon - 0.4) * np.sqrt(k / yeux), k * np.pi * (3 - 5 ** 0.5)
    vus = {}
    for g in geants:                                       # on tire dans un cône vers le repère : ce qui compte est la place qu'il prend dans le champ de vision
        siens = np.array([p.module.startswith(REPERES_BATIS[g.donnees["signe"]]) for p in D.poses])
        exige(siens.any(), f"« {g.nom} » n'a rien de bâti")
        t = S.v[S.t[siens[S.rang]].ravel()]
        t = t[(t[:, 2] > c[2] - 1) & (t[:, 2] < c[2] + 14)]
        taille = np.zeros(yeux)
        for j in range(yeux):
            o = c + (rr[j] * np.cos(th[j]), rr[j] * np.sin(th[j]), 1.62 if j % 2 else 2.3)      # l'oeil, ou la caméra
            v = t[:: max(1, len(t) // points)] - o
            v /= np.linalg.norm(v, axis=1, keepdims=True)
            v += np.random.default_rng(j).normal(0, 0.012, v.shape)
            v /= np.linalg.norm(v, axis=1, keepdims=True)
            f, _, _ = S.tire(np.broadcast_to(o, v.shape), v)
            v = v[[h >= 0 and siens[S.rang[h]] for h in f]]
            taille[j] = np.degrees(np.arccos((v @ v.T).min().clip(-1, 1))) if len(v) > 1 else 0.0
        vus[g.nom] = dict(taille_mediane_deg=round(float(np.median(taille)), 1), taille_min_deg=round(float(taille.min()), 1))
        exige((taille >= 6).mean() >= 0.98, f"« {g.nom} » se perd de vue : moins de 6° depuis {100 * (taille < 6).mean():.0f} % du disque ({vus[g.nom]})")
    return dict(cercles_m=mesure, postes=len(postes), postes_a_m=round(float(loin.min()), 2), ecart_min_m=round(min(ecarts), 2), reperes=vus, ecart_reperes_deg=[round(float(t)) for t in tour])


# ---- 4. la caméra ----------------------------------------------------------------------------------------------------------------------------
BRAS, EPAULE, SONDE = 4.20, (0.40, 0.60), 0.12              # AelyraCharacter.cpp : bras de 420, décalage (0, 40, 60)


def bras_libre(T, p, lacet, tangage=-12.0, bras=BRAS):
    """Longueur libre du bras de caméra derrière un joueur qui regarde vers `lacet`."""
    a, t = np.radians(lacet), np.radians(tangage)
    f = np.array([np.cos(a) * np.cos(t), np.sin(a) * np.cos(t), np.sin(t)])
    o = np.asarray(p, float) + (0, 0, TAILLE / 2)
    d = -f * bras + np.array([np.sin(a), -np.cos(a), 0]) * EPAULE[0] + (0, 0, EPAULE[1])
    n = int(np.linalg.norm(d) / 0.08) + 1
    for k in range(1, n + 1):
        q = o + d * k / n
        c = T.colonne(q[0], q[1])
        for s in range(T.debut[c], T.debut[c + 1]):
            if T.lo[s] < q[2] + SONDE and T.hi[s] > q[2] - SONDE:
                return float(np.linalg.norm(d) * (k - 1) / n)
    return float(np.linalg.norm(d))


def trajet(D, T):
    """Du départ au gardien, à pied, toutes portes ouvertes et sans monte-charge."""
    T.ouvre({q.role for q in D.poses if q.role and q.role != "chaine"})
    s = T.sol_sous(next(r.p for r in D.reperes if r.genre == "depart"))
    vu, _ = T.atteint([s])
    g = next(r for r in D.reperes if r.genre == "combat" and r.donnees["gardien"])
    return T.route(vu, s, T.sol_sous(g.p))


def camera(D, T, minimum=1.6):
    """Sur le trajet du départ au gardien, la caméra du jeu garde-t-elle sa place derrière le joueur ?"""
    x = trajet(D, T)
    pas = x[:: int(1.0 / PAS)]
    u = np.array([pas[min(i + 3, len(pas) - 1)] - pas[max(i - 3, 0)] for i in range(len(pas))])
    l = np.array([bras_libre(T, p, np.degrees(np.arctan2(v[1], v[0]))) for p, v in zip(pas, u)])
    exige(np.median(l) > 3.0, f"caméra trop serrée : médiane {np.median(l):.2f} m")
    exige(np.percentile(l, 2) >= minimum, f"caméra coincée : {np.percentile(l, 2):.2f} m, vers {pas[int(l.argmin())].round(1)}")
    lon = float(np.linalg.norm(np.diff(x, axis=0), axis=1).sum())
    return dict(trajet_m=round(lon, 1), points=len(l), bras_median_m=round(float(np.median(l)), 2), bras_2pc_m=round(float(np.percentile(l, 2)), 2), bras_min_m=round(float(l.min()), 2))


# ---- 5. l'étanchéité ---------------------------------------------------------------------------------------------------------------------------
def soude(maille):
    """Tous les lots d'une maille en un seul couple sommets, triangles."""
    if maille is None or not maille.lots:
        return np.zeros((0, 3)), np.zeros((0, 3), int)
    d = np.cumsum([0] + [len(l[0]) for l in maille.lots])
    return np.concatenate([l[0] for l in maille.lots]), np.concatenate([l[4] + k for l, k in zip(maille.lots, d)])


class Scene:
    """Maillages d'un lieu et de ses voisins, réunis pour lancer des rayons."""

    def __init__(self, D, lieux, detail=0, ouvert=(), cache=None):
        from tools.personnages.rayons import Tireur
        cache = {} if cache is None else cache
        V, F, self.nom, self.rang = [], [], [], []
        n = 0
        for k, q in enumerate(D.poses):
            if q.lieu not in lieux or q.role in ouvert:
                continue
            if (q.module, detail) not in cache:
                cache[q.module, detail] = soude(D.modules[q.module].maille(detail))
            m = cache[q.module, detail]
            if not len(m[1]):
                continue
            v = m[0] @ q.m[:3, :3].T + q.m[:3, 3]
            t = m[1] if np.linalg.det(q.m[:3, :3]) > 0 else m[1][:, ::-1]
            V.append(v)
            F.append(t + n)
            self.rang.append(np.full(len(t), k))
            n += len(v)
        self.v, self.t, self.rang = np.concatenate(V), np.concatenate(F), np.concatenate(self.rang)
        self.D, self.T = D, Tireur(self.v, self.t)
        f = np.cross(self.v[self.t[:, 1]] - self.v[self.t[:, 0]], self.v[self.t[:, 2]] - self.v[self.t[:, 0]])
        self.n = f / np.linalg.norm(f, axis=1, keepdims=True).clip(1e-12)

    def tire(self, o, d):
        i, _, l = self.T.tire(o, d)
        envers = np.where(i >= 0, (self.n[i] * d).sum(1) > 0, False)
        return i, l, envers


def directions(n, graine=0):
    k = np.arange(n) + 0.5
    phi, z = np.pi * (1 + 5 ** 0.5) * k + graine, 1 - 2 * k / n
    r = np.sqrt(1 - z * z)
    return np.column_stack([r * np.cos(phi), r * np.sin(phi), z])


def _voisinage(D, lieu, pas):
    liens = defaultdict(set)
    for l in D.plan.liens:
        if l.chemin:
            for p in (l.a, l.b):
                liens[f"c{l.id}"].add(f"p{p}")
                liens[f"p{p}"].add(f"c{l.id}")
    vus, bord = {lieu}, {lieu}
    for _ in range(pas):
        bord = {v for b in bord for v in liens[b]} - vus
        vus |= bord
    return vus


def points_de_vue(D, lieu, hauteurs=(0.35, 1.7, 3.2)):
    """Là où un œil ou une caméra peut se trouver : au milieu des cases, à plusieurs hauteurs."""
    P = D.plan
    if lieu[0] == "p":
        p = P.pieces[int(lieu[1:])]
        c = sorted(p.cases)
        if p.ronde:
            m = P.centre_piece(p.id)
            rm = A.rayon_libre(p.l) - 1.6
            return np.array([(m[0] + r * np.cos(a), m[1] + r * np.sin(a), p.z + h) for r, n in ((0, 1), (rm * 0.55, 5), (rm, 9)) for a in np.arange(n) * 2 * np.pi / n + 0.2 for h in (*hauteurs, 5.0)])
        vide = {(p.x + 1, p.y + 1), (p.x + 1, p.y + 2)} if p.scene == "shaft" else set()
        return np.array([(*P.centre(q)[:2], p.z + h) for q in c if q not in vide for h in hauteurs])
    l = P.liens[int(lieu[1:])]
    return np.array([(*P.centre(m.case)[:2], max(m.z0, m.z1) + h) for m in l.marches for h in hauteurs])


def etancheite(D, lieux=None, detail=0, rayons=3000, cache=None, details=False):
    """Des rayons partent de partout où l'on peut regarder : aucun ne doit s'échapper, ni frapper une face par derrière."""
    cache = {} if cache is None else cache
    fuites, jours, envers, frappes, total, ou = Counter(), Counter(), Counter(), Counter(), 0, defaultdict(list)
    for lieu in lieux or D.lieux:
        S = Scene(D, _voisinage(D, lieu, 3), detail, cache=cache)
        for k, o in enumerate(points_de_vue(D, lieu)):
            d = directions(rayons, k * 0.37)
            i, l, e = S.tire(np.broadcast_to(o, d.shape), d)
            total += rayons
            for j in np.where(i < 0)[0]:
                fuites[lieu] += 1
                ou["fuite", lieu].append((o, d[j]))
            vus, combien = np.unique(S.rang[i[i >= 0]], return_counts=True)
            for k2, c in zip(vus, combien):
                frappes[D.poses[k2].module] += int(c)
            roche = np.array([D.poses[k2].module.startswith("roche_") for k2 in vus], bool)
            for j in np.where((i >= 0) & np.isin(S.rang[i], vus[roche]))[0]:
                jours[lieu] += 1
                ou["jour", lieu].append((o, o + d[j] * l[j]))
            for j in np.where(e)[0]:
                q = D.poses[S.rang[i[j]]]
                envers[q.module] += 1
                ou["envers", q.module].append((o, o + d[j] * l[j], q.lieu))
    part = {k: round(n / frappes[k], 4) for k, n in envers.most_common()}
    r = dict(detail=detail, rayons=total, fuites=dict(fuites), jours=dict(jours), envers=dict(envers.most_common()), part_envers=part)
    return (r, ou) if details else r
