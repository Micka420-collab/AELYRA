"""Une fiche de licence par œuvre d'origine et par musique d'AELYRA, dans la bibliothèque du projet.

    python -m audio.fiches            depuis tools/ : réécrit les fiches de la musique
    python tools/asset_library/aelyra_assets.py credits      puis les crédits du jeu

Les fiches sortent de `design/audio/sources.json` et du répertoire : on ne les écrit pas à la main, et un essai vérifie qu'elles
disent la même chose. Les autres fiches de la catégorie ne sont pas touchées.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from . import droits
from .repertoire import CHANGEES, GARDEES, Piece, pieces

BIBLIOTHEQUE = droits.DEPOT / 'assets' / 'library'
FICHES = BIBLIOTHEQUE / 'fiches' / 'audio-music.json'
LICENCES = BIBLIOTHEQUE / 'licences.json'
DEPOT_PUBLIC = 'https://github.com/Micka420-collab/AELYRA'

# Nos noms de licence, et ceux de la bibliothèque.
NOMS = {'Domaine-public-NPS': 'LicenseRef-NPS-Domaine-Public', 'Permission-Iowa-MIS': 'LicenseRef-Iowa-MIS'}
NOUVELLES = [
    {'id': 'PDM-1.0', 'name': 'Domaine public, marque Creative Commons 1.0', 'url': 'https://creativecommons.org/publicdomain/mark/1.0/',
     'conditions': ["La marque signale une œuvre déjà libre de droits : elle n'est pas un contrat, garder la page qui le dit.", "Ne couvre ni les marques ni le droit à l'image.",
                    "Partage limité au projet par prudence : la liste LIBRES de l'outil ne comprend pas cette marque."],
     'basis': 'Page de la marque et page de chaque enregistrement.'},
    {'id': 'LicenseRef-NPS-Domaine-Public', 'name': 'National Park Service, domaine public', 'url': 'https://www.nps.gov/yell/learn/photosmultimedia/soundlibrary.htm',
     'conditions': ['Le service demande de citer le parc et la personne qui a enregistré.', "Ne pas laisser croire que le service soutient le jeu.",
                    "Partage limité au projet par prudence : la liste LIBRES de l'outil ne comprend pas ce cas."],
     'basis': 'Page de la sonothèque du parc de Yellowstone.'},
    {'id': 'LicenseRef-Iowa-MIS', 'name': "Université de l'Iowa, usage libre", 'url': 'https://theremin.music.uiowa.edu/MIS.html',
     'conditions': ["Usage permis dans tout projet, sans restriction, écrit sur la page de l'université.", 'Crédit volontaire conservé.',
                    "Partage limité au projet par prudence : la liste LIBRES de l'outil ne comprend pas ce cas."],
     'basis': 'Page des Musical Instrument Samples.'},
    {'id': 'CC-BY-3.0', 'name': 'Creative Commons Attribution 3.0', 'url': 'https://creativecommons.org/licenses/by/3.0/', 'attribution_required': True,
     'conditions': ["Créditer l'auteur, le titre et l'adresse de l'œuvre, avec le lien vers la licence, dans chaque copie du jeu.",
                    "Dire que l'œuvre est transformée, et ne jamais laisser croire que l'auteur soutient le jeu.",
                    "N'ajouter ni condition ni mesure technique qui retire ces droits à qui reçoit la ressource : à examiner avant tout chiffrement des fichiers du jeu.",
                    "Un manquement met fin aux droits aussitôt : cette version n'a pas le délai de 30 jours de la 4.0.",
                    "Partage limité au projet par prudence : la liste LIBRES de l'outil ne comprend pas cette version."],
     'basis': 'Résumé officiel et sections 4 et 7 du texte juridique ; avis d’un juriste conseillé avant la sortie du jeu.'},
]
FOURNISSEURS = {'archive.org': 'Internet Archive', 'freesound.org': 'Freesound', 'www.nps.gov': 'National Park Service', 'github.com': 'GitHub', 'zenodo.org': 'Zenodo', 'doi.org': 'Zenodo',
                'theremin.music.uiowa.edu': 'University of Iowa', 'packages.ubuntu.com': 'Ubuntu'}


NOTRES = ('son_', 'musique_', 'ambiance_')      # les fiches que cet outil refait ; il ne touche à aucune autre


def _identifiant(page: str) -> str:
    u = urlsplit(page)
    chemin = [m for m in u.path.split('/') if m]
    fin = re.sub(r'\.html?$', '', f'{chemin[0]}_{chemin[-1]}' if u.hostname == 'www.nps.gov' else chemin[-1])      # le parc, puis la page
    return 'son_' + re.sub(r'[^a-z0-9]+', '_', f"{'' if fin.startswith('aporee') else u.hostname.split('.')[-2] + '_'}{fin}".lower()).strip('_')


def _fiche(cle: str, nom: str, auteur: str, fournisseur: str, page: str, licence: dict, usage: str, notes: str | None, ia: bool, etat: dict) -> dict:
    return {'id': cle, 'name': nom, 'category': 'Audio & Music', 'origin': 'aelyra' if auteur == 'AELYRA' else 'tierce', 'author': auteur, 'provider': fournisseur, 'source': page, 'download': page,
            'license': licence, 'ai': {'generated': ia, 'no_ai': None}, 'format': 'WAV ou FLAC 48 kHz', 'resolution': None, 'bytes': None, 'triangles': None, 'materials': [], 'engine': 'Import standard',
            'deps': [], 'use': usage, 'notes': notes, 'budget': None, 'validation': etat, 'integration': {'status': 'non_integre', 'location': None}, 'tests': []}


def tierces() -> list[dict]:
    """Une fiche par page d'origine : plusieurs prises d'un même enregistrement n'en font qu'une."""
    s, pages = droits.sources(), {}
    for genre in ('banques', 'enregistrements'):
        for k, f in s[genre].items():
            for oeuvre in (f, *({**c, 'lue_le': f['lue_le']} for c in f.get('couches', ()))):
                pages.setdefault(oeuvre['page'], []).append((genre, k, oeuvre))
    sortie = []
    for page, lot in pages.items():
        f = lot[0][2]
        banques = [k for g, k, _ in lot if g == 'banques']
        prises = [k.split('/', 1)[1] for g, k, _ in lot if g == 'enregistrements']
        usage = f"Instruments de la musique : banque{'s' if len(banques) > 1 else ''} {', '.join(banques)}" if banques else f"Prises de la musique et des scènes : {', '.join(prises[:4])}" + (f' et {len(prises) - 4} autres' if len(prises) > 4 else '')
        cle = NOMS.get(f['licence'], f['licence'])
        credit = f"{f['auteur']} · {f['titre']} · {s['licences'][f['licence']]['nom']}"
        sortie.append(_fiche(_identifiant(page), f['titre'], f['auteur'], FOURNISSEURS[urlsplit(page).hostname], page,
                             {'id': cle, 'verified': True, 'verified_at': max(x['lue_le'] for _, _, x in lot), 'proof': page, 'attribution': credit}, usage,
                             'Son transformé (coupé, accordé, ralenti, mixé). Les fichiers ne sont pas dans le dépôt.', False,
                             {'status': 'licence_verifiee', 'note': "Auteur et licence lus sur la page d'origine. Chaque fichier livré porte ses crédits."}))
    return sortie


def nom_de_fiche(p: Piece) -> str:
    return f"{'ambiance' if p.genre == 'ambiance' else 'musique'}_{p.id}"


def musiques() -> list[dict]:
    """Une fiche par musique d'AELYRA écrite pour le jeu. Celles qu'on va réécrire n'en ont pas encore."""
    sortie = []
    for p in pieces().values():
        if p.etat == 'a_refaire':
            continue
        note = ("Gardée par Micka sur la table d'écoute, le 2 janvier 2027." if p.id in GARDEES else 'Choisie par Micka.' if p.etat == 'validee' else
                "Gardée par Micka sur la table d'écoute, le 2 janvier 2027 ; changée depuis, à réécouter." if p.id in CHANGEES else "Mesurée et comparée ; pas encore écoutée par quelqu'un.")
        sortie.append(_fiche(nom_de_fiche(p), p.titre, 'AELYRA', 'AELYRA', f'{DEPOT_PUBLIC}/blob/main/tools/audio/repertoire.py',
                             {'id': 'LicenseRef-AELYRA', 'verified': True, 'verified_at': '2027-01-02', 'proof': f'{DEPOT_PUBLIC}/blob/main/LICENSE', 'attribution': 'AELYRA'}, p.usage,
                             ("De vrais enregistrements, mis en place par du code que les agents IA du projet ont écrit ; aucun son n'est généré." if p.genre == 'ambiance' else
                              "Partition écrite en code par les agents IA du projet, jouée par de vrais enregistrements et des sons calculés ; rien ne sort d'un générateur de musique.") + ' Crédits des sons dans la fiche livrée avec le fichier.', True,
                             {'status': 'licence_verifiee', 'note': note}))
    return sortie


def bibliotheque(fiches: list[dict], licences: dict | list) -> tuple[list[dict], dict | list]:
    """Les deux fichiers de la bibliothèque, nos lignes refaites et celles des autres intactes."""
    nos = [*tierces(), *musiques()]
    fiches = sorted([f for f in fiches if not f['id'].startswith(NOTRES)] + nos, key=lambda f: f['id'])
    registre = licences['licences'] if isinstance(licences, dict) else licences
    connues = {l['id']: l for l in registre}
    for n in NOUVELLES:
        if n['id'] not in connues:
            connues[n['id']] = {'attribution_required': False, **n, 'commercial_use': True, 'redistribution': 'collaborateurs', 'checked_at': '2027-01-02', 'sites': []}
            registre.append(connues[n['id']])
    for f in nos:
        for adresse in (f['source'], f['license']['proof']):
            site = adresse.removeprefix('https://').rstrip('/')
            sites = connues[f['license']['id']]['sites']
            if not any(site == s or site.startswith(s + '/') for s in sites):
                sites.append(site)
                sites.sort()
    return fiches, licences


def ecrire(chemin: Path, valeur) -> None:
    chemin.write_text(json.dumps(valeur, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def main() -> int:
    fiches, licences = bibliotheque(json.loads(FICHES.read_text('utf-8')), json.loads(LICENCES.read_text('utf-8')))
    ecrire(FICHES, fiches)
    ecrire(LICENCES, licences)
    print(f"{sum(f['id'].startswith('son_') for f in fiches)} œuvres d'origine, {sum(f['id'].startswith('musique_') for f in fiches)} musiques, {sum(f['id'].startswith('ambiance_') for f in fiches)} ambiances")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
