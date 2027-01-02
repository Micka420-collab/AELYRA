# SPDX-License-Identifier: GPL-3.0-or-later
"""Passe un envoi réel, avec ses vrais FBX, dans le script d'import sur le faux éditeur : import, pose, pose de ce qui
attendait le départ des anciens modèles, retrait.

    python -m decors.tests.essai_envoi DOSSIER

Les fichiers sont relus par `fbx.relit` : axes, unités, matières, seconde UV et volumes UCX_ sont ceux que l'importateur
d'Unreal trouvera. Ce n'est pas un essai dans Unreal : ni la compilation des matières ni Nanite ne sont vérifiés ici.
"""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

from .. import fbx
from . import faux_editeur


def lecteur(f) -> dict:
    """Ce que l'éditeur tirerait du FBX, sous la forme attendue par le faux éditeur."""
    n = fbx.relit(f)["noeuds"]
    corps = [k for k in n if k.startswith("UCX_")]
    m, = (q for k, q in n.items() if k not in corps)
    x = m["points"][m["triangles"].ravel(), 0]
    return {"triangles": len(m["triangles"]), "ucx": len(corps), "matieres": m["matieres"], "bornes": [m["points"].min(0).tolist(), m["points"].max(0).tolist()],
            "uv1": np.column_stack([x, m["uv"][1]]).tolist() if "Mire" in Path(f).name else [[0, 0, 0]]}


def essaie(envoi: Path) -> dict:
    envoi = Path(envoi).resolve()
    with tempfile.TemporaryDirectory() as d:
        u = faux_editeur.module(d)
        u.lecteur = lecteur
        avant, sys.modules["unreal"] = sys.modules.get("unreal"), u
        muet, sys.dont_write_bytecode = sys.dont_write_bytecode, True       # rien ne s'ajoute au dossier de l'envoi
        try:
            spec = importlib.util.spec_from_file_location("importe_decors_envoi", envoi / "importe_decors.py")
            s = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(s)
            r = {}
            plan = json.loads((envoi / "plan.json").read_text(encoding="utf-8"))
            attentes = dict.fromkeys(q["apres"] for q in plan["ajoute"] if "apres" in q)
            complet = ("--poser", *(x for a in attentes for x in ("--avec", a)))
            for geste in ((), ("--poser",), *([complet] if attentes else []), ("--retirer",)):
                s.bilan.update(termine=False, erreurs=[], avertissements=[], etapes=[], modeles={})
                s.lance([str(envoi), *geste])
                b = json.loads((Path(d) / "Decors" / "import.json").read_text(encoding="utf-8"))
                r[" ".join(geste).replace("--", "") or "importer"] = b | {"acteurs": [(a.label, a.lieu, a.tours[1]) for a in u.acteurs]}
            return r
        finally:
            sys.dont_write_bytecode = muet
            sys.modules.pop("unreal") if avant is None else sys.modules.update(unreal=avant)


if __name__ == "__main__":
    bon = True
    for geste, b in essaie(Path(sys.argv[1])).items():
        bon &= b["termine"] and not b["erreurs"]
        print(f"{geste} : {'réussi' if b['termine'] and not b['erreurs'] else 'RATÉ'}, {len(b['modeles'])} modèles, {len(b['acteurs'])} acteurs posés, erreurs {b['erreurs']}, avertissements {b['avertissements']}")
    sys.exit(0 if bon else 1)
