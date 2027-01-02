"""Compile chaque forme avec chaque matière qui l'accepte, dans un vrai navigateur, et dit lesquelles sont refusées.

    python tools/vfx/verifier_matieres.py [chrome]

Les fonctions de native/vfx/matieres servent au jeu et à l'aperçu : une faute y casse tous les effets d'un coup, et
aucun autre essai ne la voit. chrome : le navigateur à employer, sinon celui de la variable CHROME ou de la machine.
"""
import html
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

RACINE = Path(__file__).resolve().parents[2]
PAGE = """<!DOCTYPE html><meta charset="utf-8"><canvas id="toile"></canvas><pre id="rendu"></pre><script>
const DONNEES = %s;
%s
{
  const point = () => { const c = document.createElement('canvas'); c.width = c.height = 4; c.getContext('2d').fillRect(0, 0, 4, 4); return c; };
  const T = DONNEES.couches, images = Object.fromEntries(DONNEES.noms.map(n => [n, point()])), rendu = { paires: 0, fautes: [] };
  try {
    const m = moteur(document.getElementById('toile'), { ...DONNEES, images, corps: {} }, { sol: 64, ombre: 64 }), paires = [];
    for (const [f, F] of Object.entries(T.formes)) for (const [k, M] of Object.entries(T.matieres)) {
      const prises = new Set(Object.values(F.valeurs).map(v => v[0])), libre = Object.values(M.valeurs || {}).every(v => !prises.has(v[0]));
      if (!!F.solide === !!M.solide && (!M.avec || M.avec.includes(f)) && libre) paires.push([f, k]);
    }
    rendu.paires = paires.length; rendu.fautes = m.verifier(paires); rendu.gl = m.gl.getError();
  } catch (x) { rendu.fautes.push(String(x.stack || x)); }
  document.getElementById('rendu').textContent = JSON.stringify(rendu);
}
</script>"""


def navigateur(choix=None):
    """Chemin d'un navigateur, ou None."""
    noms = (choix, os.environ.get("CHROME"), "google-chrome", "chromium", "chromium-browser", "/opt/pw-browsers/chromium")
    return next((trouve for c in noms if c and (trouve := shutil.which(c))), None)


def page(retouche=None):
    couches = json.loads((RACINE / "design/vfx/couches.json").read_text("utf-8"))
    donnees = {
        "couches": couches,
        "noms": sorted({{"motif": "fissure"}.get(i, i) for m in couches["matieres"].values() for i in m["images"]} | {"bruits"}),
        "hlsl": {n: (RACINE / f"native/vfx/matieres/{n}.hlsl").read_text("utf-8") for n in ("commun", "formes", "matieres", "solides", "corps")},
    }
    if retouche:  # pour l'essai qui casse une matière exprès
        retouche(donnees)
    scripts = (RACINE / "native/vfx/apercu/moteur.js").read_text("utf-8").replace("</script", "<\\/script")
    return PAGE % (json.dumps(donnees).replace("<", "\\u003c"), scripts)


def compiler(choix=None, retouche=None):
    """Rend {paires, fautes, gl} après avoir tout compilé."""
    chrome = navigateur(choix)
    if not chrome:
        raise SystemExit("Aucun navigateur : donner le chemin de Chrome ou de Chromium")
    with tempfile.TemporaryDirectory() as dossier:
        fichier = Path(dossier) / "essai.html"
        fichier.write_text(page(retouche), "utf-8")
        options = ["--headless", "--no-sandbox", "--disable-gpu-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--no-first-run", "--disable-background-networking", "--disable-component-update", f"--user-data-dir={dossier}/profil", "--dump-dom"]
        sortie = subprocess.run([chrome, *options, fichier.as_uri()], capture_output=True, text=True, timeout=240)
    trouve = re.search(r'<pre id="rendu">(\{.*?\})</pre>', sortie.stdout, re.S)
    if not trouve:
        raise SystemExit("La page n'a rien rendu.\n" + sortie.stderr[-3000:])
    return json.loads(html.unescape(trouve[1]))


def main(choix=None):
    rendu = compiler(choix)
    par_cause = {}  # une seule faute dans un fichier partagé refuse des dizaines de paires : la dire une fois
    for faute in rendu["fautes"]:
        paire, _, cause = faute.partition("\n")
        par_cause.setdefault(cause[:600], []).append(paire)
    for cause, paires in par_cause.items():
        print("REFUSÉE", ", ".join(paires[:6]) + (f" et {len(paires) - 6} autres" if len(paires) > 6 else ""), cause, sep="\n")
    print(f"{rendu['paires']} paires forme et matière compilées, {len(rendu['fautes'])} refusées")
    if rendu["fautes"] or rendu.get("gl") or rendu["paires"] < 100:
        raise SystemExit(1)


if __name__ == "__main__":
    main(*sys.argv[1:2])
