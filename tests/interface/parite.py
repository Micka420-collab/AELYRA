"""Compare le serveur d'une page d'essai, écrit en JavaScript, au serveur de référence de tools/estate.

Les mêmes demandes, prises au hasard, doivent donner la même raison de refus et le même état. Sans quoi la page d'essai
montrerait des règles qui ne sont pas celles du jeu.
"""
import json
import subprocess
import tempfile
from pathlib import Path

from tools.estate.world import Refused
from tools.interface import catalogue, donnees, partie

PAGE = Path(__file__).resolve().parents[2] / "native" / "interface" / "preview" / "essais"
HERE = Path(__file__).resolve().parent


def replay(stem, operations, voie="Yin"):
    """Réponses de la page d'essai à ces opérations."""
    module = __import__(f"tools.interface.essais.{stem}", fromlist=["build"])
    files = {"donnees": module.build(donnees.Places(), voie), "commun": partie.purse(partie.shared()), "catalogue": catalogue.build(), "operations": operations}
    with tempfile.TemporaryDirectory() as folder:
        donnees.write(folder, files)
        run = subprocess.run(["node", str(HERE / "parite.mjs"), str(PAGE / f"{stem}.js"), *(f"{folder}/{n}.json" for n in files)], capture_output=True, text=True, timeout=60)
    if run.returncode:
        raise AssertionError(run.stderr[-2000:])
    return json.loads(run.stdout)


def compare(case, stem, operations, state, voie="Yin", typed=lambda verb, args: args, setup=lambda p: None, events=None):
    """`state(partie)` rend ce que `releve` rend côté page. `typed` remet les arguments au type attendu par Game.do.
    `events` : verbe → fonction(partie, *arguments), pour ce que le serveur constate sans demande du joueur."""
    p = partie.build()                                         # un monde neuf, le même que celui des données d'essai
    setup(p)
    answers = replay(stem, operations, voie)
    refused = 0
    for step, ((verb, *args), got) in enumerate(zip(operations, answers)):
        if verb == "temps":
            p.game.world.advance(args[0] / 3600)
            p.game.world.apply(p.game.bank.deliver)
            reason = None
        elif verb in (events or {}):
            events[verb](p, *args)
            reason = None
        else:
            try:
                p.do("Yin", verb, *typed(verb, args))
                reason = ""
            except Refused as e:
                reason = str(e)
                refused += 1
        case.assertEqual(reason, got["raison"], f"étape {step} : {verb} {args}")
        case.assertEqual(json.loads(json.dumps(state(p))), got["etat"], f"étape {step} : {verb} {args}")
    return refused
