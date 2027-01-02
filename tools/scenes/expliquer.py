"""Écrit la mise en scène d'une scène, lisible par tous, à partir de ses seules données.

    python tools/scenes/expliquer.py design/scenes/arrivee_voile.json docs/scenes/ARRIVEE_OREA.md
    python tools/scenes/expliquer.py design/scenes/arrivee_voile.json docs/scenes/ARRIVEE_OREA.md --verifier

Rien n'est écrit à la main dans cette page : les secondes, les places et les rôles viennent de la fiche et de arrivee.py.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import arrivee  # noqa: E402

INSTANTS = (4., 47., 79., 91.)


def h(t):
    """12.5 → « 0:12,5 »."""
    return f"{int(t) // 60}:{int(t) % 60:02d}" + (f",{round(t % 1 * 10)}" if round(t % 1 * 10) else "")


def place(p):
    return f"{p[0]:.1f} ; {-p[1]:.1f}".replace(".", ",")


def page(f):
    sc = arrivee.Scene(f)
    c = f["coups"]
    coups = [c["premier"] + i * c["ecart"] for i in range(c["nombre"])]
    pas = [8 * i for i in range(int(f["arret"] // 8))]
    l = [f"# {f['nom']}", "",
         f"Page écrite par `tools/scenes/expliquer.py` depuis `design/scenes/{f['id']}.json`. Pour la changer, changer la fiche.", "",
         f"État : {f['etat']}. Étape `{f['quete']['etape']}` de la quête `{f['quete']['quete']}`. Durée : {int(f['duree'])} secondes, {len(f['plans'])} plans.", "",
         "## L'horloge", "",
         f"Oréa fait un pas toutes les huit secondes. Ses pieds se posent à {', '.join(str(p) for p in pas)}. Celui de {int(f['arret'])} ne vient pas.",
         f"Les douze coups tombent toutes les deux secondes, de {h(coups[0])} à {h(coups[-1])}. Le treizième tombe à {h(c['treizieme'])}, à l'instant du pas manqué. Rien ne l'annonce.", "",
         "## Les plans", "", "| Plan | De | À | Ce que l'on voit |", "|---|---|---|---|"]
    l += [f"| {p['id']} | {h(p['de'])} | {h(p['a'])} | {p['voit']} |" for p in f["plans"]]
    l += ["", "## Les lignes", "", "Les textes sont ceux des données de l'histoire, étape `halt`. Chaque phrase paraît à sa seconde et s'efface avec les autres de sa ligne.", "", "| Ligne | Phrases | Dite par | Seulement si |", "|---|---|---|---|"]
    for q in f["lignes"]:
        l.append(f"| {q['ligne']} | {' ; '.join(f'{h(a)} à {h(b)}' for a, b in q['phrases'])} | {q.get('dit_par', 'récit')} | {'voie ' + q['si']['voie'] if q.get('si') else ''} |")
    l += ["", "## Qui s'en va", "", f["disparus"]["sens"], "", "| Personne | Ce qui reste |", "|---|---|"]
    l += [f"| {q['nom']} | {q['reste']} |" for q in f["disparus"]["qui"]]
    l += ["", "## Les places", "", "En mètres depuis l'origine de la carte : vers l'est, puis vers le nord. Dans Unreal, X est l'est et Y le sud : multiplier par 100 et changer le signe du second nombre.", "", "| Rôle | " + " | ".join(f"à {h(t)}" for t in INSTANTS) + " |", "|---|" + "---|" * len(INSTANTS)]
    for nom, (_, jeu, fin) in sc.roles.items():
        l.append(f"| {nom} | " + " | ".join("parti" if fin and t >= fin else place(jeu(t)[0].get("ici", (0, 0, 0))) for t in INSTANTS) + " |")
    l += ["", "## Les repères", "", "| Repère | Est | Nord | Hauteur |", "|---|---|---|---|"]
    l += [f"| {k} | " + " | ".join(f"{v:g}".replace(".", ",") for v in p) + " |" for k, p in f["reperes"].items()]
    return "\n".join(l) + "\n"


def main():
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("fiche")
    q.add_argument("page")
    q.add_argument("--verifier", action="store_true", help="ne rien écrire ; échouer si la page n'est plus à jour")
    a = q.parse_args()
    t = page(json.loads(Path(a.fiche).read_text("utf-8")))
    if a.verifier:
        if not Path(a.page).exists() or Path(a.page).read_text("utf-8") != t:
            raise SystemExit(f"{a.page} n'est plus à jour : relancer sans --verifier")
        return
    Path(a.page).parent.mkdir(parents=True, exist_ok=True)
    Path(a.page).write_text(t, "utf-8")


if __name__ == "__main__":
    main()
