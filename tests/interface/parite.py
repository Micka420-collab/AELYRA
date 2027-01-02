"""Compare le serveur d'une page d'essai, écrit en JavaScript, au serveur de référence de tools/estate.

Les mêmes demandes, prises au hasard, doivent donner la même raison de refus et le même état. Sans quoi la page d'essai
montrerait des règles qui ne sont pas celles du jeu.
"""
import json
import subprocess
import tempfile
from pathlib import Path
from unittest import mock

from tools.estate.game import COMMANDS
from tools.estate.world import Refused
from tools.interface import catalogue, donnees, partie

PAGE = Path(__file__).resolve().parents[2] / "native" / "interface" / "preview" / "essais"
HERE = Path(__file__).resolve().parent


def replay(stem, operations, voie="Yin", setup=lambda p: None):
    """Réponses de la page d'essai à ces opérations. La page part du même monde que la référence, préparé par `setup`."""
    module = __import__(f"tools.interface.essais.{stem}", fromlist=["build"])
    world = partie.build()
    setup(world)
    with mock.patch.object(partie, "shared", lambda: world):
        files = {"donnees": module.build(donnees.Places(), voie), "commun": partie.purse(partie.shared()), "catalogue": catalogue.build(), "operations": operations}
    with tempfile.TemporaryDirectory() as folder:
        donnees.write(folder, files)
        run = subprocess.run(["node", str(HERE / "parite.mjs"), str(PAGE / f"{stem}.js"), *(f"{folder}/{n}.json" for n in files)], capture_output=True, text=True, timeout=60)
    if run.returncode:
        raise AssertionError(run.stderr[-2000:])
    return json.loads(run.stdout)


def typed(verb, args):
    """L'écran n'envoie que du texte : nombres en chiffres, oui « true », rien « ». Chaque argument reprend le genre de sa lettre dans COMMANDS."""
    form = COMMANDS[verb][2]
    number = lambda v: int(v) if v.lstrip("-").isdigit() else v                                       # « 1e3 » reste un texte : le serveur le refuse
    read = {"i": number, "b": "true".__eq__, "s": str, "l": json.loads, "o": lambda v: v or None, "n": lambda v: number(v) if v else None}
    return [args] if form == "l" else [read[letter](a) for letter, a in zip(form.replace("/", ""), args)]


def compare(case, stem, operations, state, voie="Yin", typed=typed, setup=lambda p: None, facts={}, seen=None):
    """`state(partie)` rend ce que `releve` rend côté page. `typed` remet les arguments au type attendu par Game.do.
    `facts` : opérations qui sont des faits du serveur, `nom -> fonction(partie, *arguments)` ; le module d'essai les joue dans `faits`.
    `seen` : ensemble où noter les raisons de refus rencontrées, pour vérifier qu'un essai passe bien par les règles qu'il vise."""
    p = partie.build()                                         # un monde neuf, le même que celui des données d'essai
    setup(p)
    answers = replay(stem, operations, voie, setup)
    refused = 0
    for step, ((verb, *args), got) in enumerate(zip(operations, answers)):
        if verb == "temps":
            p.game.world.advance(args[0] / 3600)
            p.game.world.apply(p.game.bank.deliver)
            reason = None
        elif verb in facts:
            facts[verb](p, *args)
            reason = None
        else:
            try:
                p.do("Nérissane", verb, *typed(verb, args))
                reason = ""
            except Refused as e:
                reason = str(e)
                refused += 1
                if seen is not None:
                    seen.add(reason)
        case.assertEqual(reason, got["raison"], f"étape {step} : {verb} {args}")
        case.assertEqual(json.loads(json.dumps(state(p))), got["etat"], f"étape {step} : {verb} {args}")
    return refused
