"""Les droits : chaque vrai enregistrement ouvert pendant un rendu laisse son auteur et sa licence dans la fiche du son produit.

`design/audio/sources.json` est la liste fermée de ce que le moteur peut ouvrir. Un enregistrement qui n'y est pas s'essaie
librement, mais aucun fichier livré ne peut en contenir : la fabrication s'arrête et le nomme.
"""
from __future__ import annotations

import argparse
from datetime import date
from functools import lru_cache
import json
import os
from pathlib import Path
import threading

DEPOT = Path(__file__).resolve().parents[2]
SOURCES = DEPOT / 'design' / 'audio' / 'sources.json'

# Les seules licences qui laissent vendre le jeu avec ces sons dedans. Vrai : le nom de l'auteur est une obligation.
# En ajouter une se relit ici : une ligne changée dans sources.json ne suffit pas.
PERMISES = {'CC0-1.0': False, 'PDM-1.0': False, 'Domaine-public-NPS': False, 'Permission-Iowa-MIS': False, 'MIT': True, 'CC-BY-3.0': True, 'CC-BY-4.0': True}
VARIANTES = {'PDM 1.0': 'PDM-1.0', 'Domaine public (PDM 1.0)': 'PDM-1.0', 'CC0 1.0': 'CC0-1.0', 'CC BY 3.0': 'CC-BY-3.0', 'CC BY 4.0': 'CC-BY-4.0', 'Domaine public': 'Domaine-public-NPS',
             'domaine public (États-Unis, National Park Service)': 'Domaine-public-NPS', 'Permission écrite : usage libre dans tout projet, sans restriction': 'Permission-Iowa-MIS'}
# La banque d'où vient chaque famille de notes, pour les instruments que le catalogue ne nomme pas lui-même.
FAMILLES = {'choeur': 'vocalset', 'violoncelle': 'iowa', 'viele': 'iowa', 'flute': 'mini', 'bec': 'vcsl'}

_journal: list[str] = []
_verrou = threading.Lock()


class SansDroits(ValueError):
    """Un enregistrement sans fiche, ou sous une licence qui ne permet pas de vendre le jeu."""


def cle(chemin: Path | str) -> str:
    """Le nom public d'un enregistrement : « sons/effets/grave_03.wav », « prises/geant/cerf_long.flac ». Jamais le chemin d'une machine."""
    chemin = Path(chemin).resolve()
    for racine, variable in (('sons', 'AELYRA_SONS'), ('prises', 'AELYRA_PRISES')):
        base = os.environ.get(variable)
        if base and chemin.is_relative_to(Path(base).resolve()):
            return f'{racine}/{chemin.relative_to(Path(base).resolve()).as_posix()}'
    return f'hors-catalogue/{chemin.name}'


def noter(chemin: Path | str) -> None:
    """Le moteur appelle ceci chaque fois qu'il ouvre un enregistrement."""
    with _verrou:
        _journal.append(cle(chemin))


def marque() -> int:
    """Où en est le journal. Une scène retient cette place à sa naissance, puis relit ce qu'on a ouvert depuis."""
    return len(_journal)


def ouverts(depuis: int = 0) -> list[str]:
    return sorted(set(_journal[depuis:]))


@lru_cache(maxsize=1)
def sources() -> dict:
    return json.loads(SOURCES.read_text(encoding='utf-8'))


def banque(instrument: str) -> tuple[str, ...]:
    """D'où viennent les notes d'un instrument. Vide : il est calculé, il n'appartient qu'à AELYRA."""
    from .moteur import rue
    from .moteur.instruments import CATALOGUE
    from .moteur.manieres import MANIERES
    from .moteur.synthese import CALCULES
    if instrument == 'siffleur':
        from .preparer import SIFFLEES
        return tuple(sorted({f'sons/haltes/{prise}.wav' for prise, *_ in SIFFLEES}))
    if instrument in MANIERES:
        return (FAMILLES[MANIERES[instrument].famille],)
    if instrument in CATALOGUE:
        return (CATALOGUE[instrument][1]['source'],)
    if instrument in ('cadre_grave', 'cadre_clair', 'mains'):
        return ('vcsl',)
    if instrument == 'planches':
        return tuple(sorted(k for k in sources()['enregistrements'] if k.startswith(('sons/port/S_Astra_Pas_Bois_', 'sons/port/S_Astra_Reception_Bois_'))))
    if instrument in CALCULES and instrument not in rue.DE_LA_RUE:
        return ()
    raise SansDroits(f'{instrument} : instrument sans origine connue')


def des_instruments(noms) -> set[str]:
    return {b for n in set(noms) for b in banque(n)}


def credits(cles) -> list[dict]:
    """Les lignes de crédit de ces banques et de ces enregistrements : les obligatoires d'abord, une seule fois par œuvre d'origine."""
    s, lignes, manquent = sources(), {}, []
    for k in sorted(set(cles)):
        f = s['banques'].get(k) or s['enregistrements'].get(k)
        # Un montage a plusieurs sources (un rire, et l'écho d'un vrai puits) : chacune garde ses droits.
        oeuvres = [f, *f.get('couches', ())] if f else []
        if not oeuvres or any(o['licence'] not in PERMISES for o in oeuvres):
            manquent.append(k)
            continue
        for o in oeuvres:
            ligne = {'titre': o['titre'], 'auteur': o['auteur'], 'licence': o['licence'], 'page': o['page'], 'obligatoire': PERMISES[o['licence']]}
            lignes.setdefault((o['page'], o['titre']), ligne | {'sert': []})['sert'].append(k)
    if manquent:
        raise SansDroits('sans fiche de droits dans sources.json : ' + ', '.join(manquent))
    return sorted(lignes.values(), key=lambda f: (not f['obligatoire'], f['auteur'], f['titre']))


def texte(lignes) -> str:
    """Le même crédit, à lire par quelqu'un. Un crédit obligatoire donne aussi l'adresse de sa licence et dit que le son est transformé : CC BY le demande."""
    noms, sortie = sources()['licences'], []
    for f in lignes:
        licence = noms[f['licence']]
        ligne = f"- « {f['titre']} », {f['auteur']}, {licence['nom']}"
        if f['obligatoire']:
            ligne += f" ({licence['url']}), {f['page']}. Crédit obligatoire ; son transformé (coupé, ralenti, accordé, mixé)"
            ligne += " ; joindre l'avis de licence entier" if f['licence'] == 'MIT' else ''
        else:
            ligne += f", {f['page']}"
        sortie.append(ligne + '.')
    return '\n'.join(sortie)


# -- Remplir la liste depuis les catalogues du projet --------------------------------------------------------------------------

def _fiche(e: dict, **plus) -> dict:
    licence = VARIANTES.get(e['licence'], e['licence'])
    f = {'titre': e.get('titre_origine') or e['titre'], 'auteur': e.get('auteur_actuel') or e['auteur'], 'licence': licence, 'page': e['page'].replace('http://', 'https://')}
    empreinte = e.get('sha256_original') or e.get('sha256_origine')
    # Quand la page d'origine annonce une licence et le fichier une autre, la page qui prouve la sienne est citée à part.
    autres = [{'titre': c['titre'], 'auteur': c['auteur'], 'licence': VARIANTES.get(c['licence'], c['licence']), 'page': c['page'].replace('http://', 'https://')} for c in e.get('couches', ())[1:]]
    return f | ({'couches': autres} if autres else {}) | ({'preuve': e['preuve_cc0']} if e.get('preuve_cc0') else {}) | ({'sha256_original': empreinte} if empreinte else {}) | plus


def relever(sons: Path, prises: Path) -> dict[str, dict]:
    """Toutes les fiches connues, lues dans les catalogues des sons et dans celui des prises nettoyées."""
    sortie = {}
    for lot in ('effets', 'scenes', 'ambiances', 'voix', 'port', 'interface', 'forge', 'craquements', 'haltes'):
        d = json.loads((sons / lot / 'catalogue.json').read_text(encoding='utf-8'))
        for e in d['sons']:
            sortie[f'sons/{lot}/{e["fichier"]}'] = _fiche(e, lue_le=e.get('credit_lu_le') or d['prepare_le'], traitement=', '.join(e['traitement']) if isinstance(e.get('traitement'), list) else e.get('traitement', ''))
    for lot in ('betes', 'nature', 'scenes', 'parcs-americains', 'yellowstone', 'viele-et-cornemuse'):
        fiches = sons / 'originaux' / lot / 'fiches.json'
        for e in json.loads(fiches.read_text(encoding='utf-8'))['fiches']:
            sortie[f'sons/originaux/{lot}/{e["fichier"]}'] = _fiche(e, lue_le=date.fromtimestamp(fiches.stat().st_mtime).isoformat())
    lues = {f['page']: f['lue_le'] for f in sortie.values()}       # une prise nettoyée vient d'une page déjà lue
    for e in json.loads((prises / 'prises.json').read_text(encoding='utf-8'))['prises']:
        sortie[f'prises/{e["fichier"]}'] = _fiche(e['source'], traitement=e['traitement'])
    for sous in sorted(p.parent for p in prises.glob('*/prises.json')):
        for e in json.loads((sous / 'prises.json').read_text(encoding='utf-8')):
            sortie[f'prises/{e["fichier"]}'] = _fiche(e['source'], traitement=e.get('traitement', e.get('description', '')))
    for f in sortie.values():
        f.setdefault('lue_le', lues.get(f['page'], ''))
    return sortie


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description='Ajoute à sources.json les enregistrements que les partitions ouvrent.')
    lecteur.add_argument('cles', nargs='+', help='enregistrements à ajouter, par exemple sons/effets/grave_03.wav')
    a = lecteur.parse_args(arguments)
    connues = relever(Path(os.environ['AELYRA_SONS']), Path(os.environ['AELYRA_PRISES']))
    s = json.loads(SOURCES.read_text(encoding='utf-8'))
    for k in a.cles:
        if k not in connues:
            raise SansDroits(f'{k} : absent des catalogues')
        if connues[k]['licence'] not in PERMISES:
            raise SansDroits(f'{k} : licence {connues[k]["licence"]}, refusée')
        s['enregistrements'][k] = connues[k]
    s['enregistrements'] = dict(sorted(s['enregistrements'].items()))
    SOURCES.write_text(json.dumps(s, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    print(f'{len(s["enregistrements"])} enregistrements dans sources.json')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
