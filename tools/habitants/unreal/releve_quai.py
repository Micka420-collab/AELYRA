"""Relève où l'on peut marcher sur le quai d'Oréa. Ne modifie rien : il regarde, puis écrit un fichier.

À lancer dans l'éditeur, hors jeu, carte L_Quai ouverte :

    py "C:/chemin/releve_quai.py"

Pour chaque carré de 20 cm : la hauteur du sol, et si une personne debout y tient sans rien toucher. Il note aussi
le contour de chaque objet posé à hauteur d'homme, car certains décors n'ont pas de collision. Le résultat va dans
Saved/Habitants/Sol-quai.json ; `habitants.journee` en tire les places et les trajets.
"""
import json
import os
import time

import unreal as u

ZONE = (-181.0, -18.0, -103.0, 13.0)        # mètres : x à l'est, y au nord, comme Positions-quai.json
PAS = 0.20
HAUT, BAS = 80.1, 76.5                      # on cherche le sol entre ces deux hauteurs, sous les auvents
RAYON, DEMI = 27.0, 82.0                    # la personne, en centimètres
MARCHE = 32.0                               # le bas du corps enjambe une marche ou un cordage
IGNORE = ("Hab_", "Joueur", "PlayerStart")


def releve():
    if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
        raise RuntimeError("une partie est en cours : arrête-la d'abord")
    monde = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    t0, S = time.time(), u.SystemLibrary
    nx, ny = int(round((ZONE[2] - ZONE[0]) / PAS)) + 1, int(round((ZONE[3] - ZONE[1]) / PAS)) + 1
    canal, sans = u.TraceTypeQuery.TRACE_TYPE_QUERY1, u.DrawDebugTrace.NONE
    sol, libre = [], []
    for j in range(ny):
        y = -(ZONE[1] + j * PAS) * 100.0                             # y Unreal est inversé
        ls, ll = [], []
        for i in range(nx):
            x = (ZONE[0] + i * PAS) * 100.0
            r = S.sphere_trace_single(monde, u.Vector(x, y, HAUT * 100), u.Vector(x, y, BAS * 100), 4.0, canal, True, [], sans, True)
            h = r.to_tuple() if r is not None else None
            if h is None or not h[0]:
                ls.append(None)
                ll.append(0)
                continue
            z = h[4].z - 0.0
            ls.append(round(z / 100.0, 3))
            a, b = u.Vector(x, y, z + MARCHE + DEMI - RAYON * 0.3), u.Vector(x, y, z + MARCHE + DEMI - RAYON * 0.3 + 1.0)
            c = S.capsule_trace_single(monde, a, b, RAYON, DEMI - MARCHE * 0.5, canal, True, [], sans, True)
            ll.append(0 if c is not None and c.to_tuple()[0] else 1)
        sol.append(ls)
        libre.append("".join(map(str, ll)))
    objets = []
    for a in u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors():
        nom = a.get_actor_label()
        if nom.startswith(IGNORE):
            continue
        o, e = a.get_actor_bounds(False)
        x, y = o.x / 100, -o.y / 100
        if max(e.x, e.y) > 2000 or not (ZONE[0] - 3 < x < ZONE[2] + 3 and ZONE[1] - 3 < y < ZONE[3] + 6) or max(e.x, e.y, e.z) < 1:
            continue
        p, q = a.get_actor_location(), a.get_actor_rotation()
        objets.append({"nom": nom, "position": [round(p.x / 100, 3), round(-p.y / 100, 3), round(p.z / 100, 3)], "cap": round(q.yaw, 1),
                       "centre": [round(x, 3), round(y, 3), round(o.z / 100, 3)], "dimensions": [round(2 * v / 100, 3) for v in (e.x, e.y, e.z)]})
    sortie = os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()), "Habitants")
    os.makedirs(sortie, exist_ok=True)
    chemin = os.path.join(sortie, "Sol-quai.json")
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump({"zone": ZONE, "pas": PAS, "taille": [nx, ny], "sol": sol, "libre": libre, "objets": objets}, f, ensure_ascii=False)
    u.log(f"[habitants] relevé du quai : {nx * ny} points, {sum(s.count('1') for s in libre)} libres, {len(objets)} objets, {time.time() - t0:.1f} s, {chemin}")
    return chemin


if __name__ == "__main__":
    releve()
