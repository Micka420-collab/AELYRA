#!/usr/bin/env python3
"""Écrit une page simple : tout va bien, ou la liste de ce qui ne va pas. Lit Prometheus sur la machine elle-même."""
import html
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

PROMETHEUS = os.environ.get('AELYRA_PROMETHEUS', 'http://127.0.0.1:9090')
NOMS = {'ressources': 'Bibliothèque', 'jeu': 'Serveur du jeu', 'voix': 'Relais vocal'}
CHIFFRES = (
    ('Processeur', '100 * (1 - avg by (machine) (rate(node_cpu_seconds_total{mode="idle"}[5m])))', '{:.0f} %'),
    ('Mémoire', '100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)', '{:.0f} %'),
    ('Disque le plus plein', '100 * (1 - min by (machine) (node_filesystem_avail_bytes{fstype=~"ext4|xfs"} / node_filesystem_size_bytes{fstype=~"ext4|xfs"}))', '{:.0f} %'),
)


def demande(chemin, **p):
    url = f'{PROMETHEUS}/api/v1/{chemin}' + ('?' + urllib.parse.urlencode(p) if p else '')
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=10) as r:
        d = json.load(r)
    if d.get('status') != 'success':
        raise ValueError('réponse inattendue')
    return d['data']


def par_machine(requete):
    return {s['metric'].get('machine', '?'): float(s['value'][1]) for s in demande('query', query=requete)['result']}


def page():
    e = html.escape
    try:
        alertes = [a for a in demande('alerts')['alerts'] if a['state'] == 'firing']
        debout = par_machine('up')
        colonnes = [(titre, par_machine(q), forme) for titre, q, forme in CHIFFRES]
    except (OSError, ValueError, KeyError) as x:
        alertes, debout, colonnes = [{'annotations': {'phrase': f'La surveillance elle-même ne répond pas ({type(x).__name__}).'}}], {}, []
    titre = 'Tout va bien' if not alertes else f'{len(alertes)} point{"s" if len(alertes) > 1 else ""} à regarder'
    corps = ''.join(f'<li>{e(a["annotations"].get("phrase", "?"))}</li>' for a in alertes)
    lignes = ''
    for m, vivant in sorted(debout.items()):
        cases = ''.join(f'<td>{e(forme.format(v[m])) if m in v else "–"}</td>' for _, v, forme in colonnes)
        lignes += f'<tr><th scope="row">{e(NOMS.get(m, m))}</th><td>{"en marche" if vivant else "ne répond pas"}</td>{cases}</tr>'
    entetes = ''.join(f'<th scope="col">{e(t)}</th>' for t, _, _ in colonnes)
    tableau = f'<table><thead><tr><th scope="col">Machine</th><th scope="col">État</th>{entetes}</tr></thead><tbody>{lignes}</tbody></table>' if lignes else ''
    return f'''<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="refresh" content="60">
<title>AELYRA : {e(titre)}</title><style>
:root{{color-scheme:light dark}}body{{font:1.1rem/1.5 system-ui,sans-serif;max-width:52rem;margin:2rem auto;padding:0 1rem}}
h1{{border-left:.5rem solid {"#b3261e" if alertes else "#1b7f4b"};padding-left:1rem}}div{{overflow-x:auto}}table{{border-collapse:collapse;width:100%}}
th,td{{text-align:left;padding:.5rem;border-bottom:1px solid #8886}}</style></head>
<body><h1>{e(titre)}</h1>{f"<ul>{corps}</ul>" if corps else ""}<div>{tableau}</div>
<p>Page écrite le <time>{time.strftime("%d/%m/%Y à %H:%M:%S")}</time>. Si cette heure ne bouge plus, la surveillance est arrêtée.</p></body></html>
'''


def principal(sortie):
    neuf = Path(sortie).with_suffix('.neuf')
    neuf.write_text(page(), encoding='utf-8')
    neuf.chmod(0o644)
    os.replace(neuf, sortie)


if __name__ == '__main__':
    principal(sys.argv[1])
