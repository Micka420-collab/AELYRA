"""Relève dans la documentation d'Epic les noms que nos scripts Unreal ont le droit d'employer.

    python3 -I releve_api.py <dossier de pages> api_unreal.json

Une page par classe, gardée telle quelle sous le nom `Classe.html`, prise à cette adresse :
https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/<Classe>?application_version=5.9
et la page du module sous le nom `unreal.html` (…/python-api/module/unreal?application_version=5.9).

Seuls des noms sont gardés : classe mère, propriétés et leur type, méthodes et leurs paramètres, valeurs des
énumérations. Une méthode s'écrit « @ monde debut fin sans= » : @ pour une méthode de classe, = pour un argument
facultatif. Le faux Unreal des tests refuse tout ce qui n'y figure pas : une faute de frappe, une propriété en
lecture seule ou un argument de trop échouent ici, et pas pendant le quart d'heure réservé sur le PC.
"""
import html
import json
import re
import sys
from pathlib import Path

nu = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def page(t, classe):
    r = {}
    m = re.search(r"Bases:\s*(.*?)</p>", t, re.S)
    if m:
        r["mere"] = nu(m.group(1))
    p, ro = {}, {}
    for nom, genre, droit in re.findall(r'<li>(?:<p>|<dl class="simple">\s*<dt>)<code class="docutils literal notranslate"><span class="pre">(\w+)</span></code>\s*\((.*?)\):\s*\[(Read-Write|Read-Only)\]', t, re.S):
        (p if droit == "Read-Write" else ro)[nom] = nu(genre)
    methodes, valeurs = {}, {}
    for cible, corps in re.findall(r'<dt class="sig sig-object py" id="unreal\.([\w.]+)">(.*?)</dt>', t, re.S):
        nom = cible.split(".")[-1] if classe else cible
        if classe and not cible.startswith(classe + "."):
            continue
        if "sig-paren" in corps:
            args = [nu(a) for a in re.findall(r'<em class="sig-param">(.*?)</em>', corps, re.S)]
            args = " ".join(re.split(r"\s*[:=]", a)[0] + ("=" if "=" in a else "") for a in args)
            methodes[nom] = ("@ " if "classmethod" in corps else "") + args
        elif re.fullmatch(r"[A-Z][A-Z0-9_]*", nom):
            valeurs[nom] = 1
        elif classe:                                                 # propriété lisible directement sur l'objet
            r.setdefault("directes", []).append(nom)
    for k, v in (("p", p), ("ro", ro), ("m", methodes), ("v", sorted(valeurs))):
        if v:
            r[k] = v
    return r


def releve(dossier, seulement=None):
    R = {}
    for f in sorted(Path(dossier).glob("*.html")):
        if seulement and f.stem not in seulement and f.stem != "unreal":
            continue
        t = f.read_text(encoding="utf-8", errors="replace")
        R[f.stem] = page(t, "" if f.stem == "unreal" else f.stem)
    for c, r in R.items():                                           # ce qui vient d'une classe mère relevée n'est écrit qu'une fois
        m = r.get("mere")
        while m in R:
            for k in ("p", "ro"):
                for n in [n for n, g in r.get(k, {}).items() if R[m].get(k, {}).get(n) == g]:
                    r.setdefault("_vus", []).append((k, n))
            m = R[m].get("mere")
    for r in R.values():
        for k, n in set(r.pop("_vus", [])):
            r[k].pop(n)
    return R


if __name__ == "__main__":
    R = releve(sys.argv[1], set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None)
    L = ['{"_": "Noms publiés par Epic, API Python d\'Unreal 5.9 ; fait par releve_api.py",']
    L += [f' {json.dumps(c)}: {json.dumps(r, ensure_ascii=False, separators=(",", ":"), sort_keys=True)},' for c, r in R.items()]
    Path(sys.argv[2]).write_text("\n".join(L)[:-1] + "\n}\n", encoding="utf-8")
    print(len(R), "pages,", Path(sys.argv[2]).stat().st_size, "octets")
