"""AELYRA Asset Library : contrôle, recherche, acquisition, publication et lecture vérifiée.

Bibliothèque standard uniquement, Python 3.11 ou supérieur. Aucune commande ne se connecte à
Proxmox : `publier` écrit dans un dossier déjà monté, `recuperer` lit une adresse HTTPS ou un dossier.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unicodedata
from urllib.error import HTTPError
from urllib.parse import quote, unquote, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

sys.path.insert(0, str(Path(__file__).resolve().parent))  # l'outil est aussi chargé depuis d'autres dossiers
import qualite  # noqa: E402

DEPOT = Path(__file__).resolve().parents[2]
CATEGORIES = {
    'Textures & Materials': 'textures-materials',
    'Characters & NPCs': 'characters-npcs',
    'Animals & Creatures': 'animals-creatures',
    'Weapons & Armor': 'weapons-armor',
    'Buildings & Architecture': 'buildings-architecture',
    'Housing & Furniture': 'housing-furniture',
    'Nature & Vegetation': 'nature-vegetation',
    'Animations': 'animations',
    'Magic & VFX': 'magic-vfx',
    'Audio & Music': 'audio-music',
    'Plugins & Tools': 'plugins-tools',
    'Licenses & Credits': 'licenses-credits',  # portée par licences.json et CREDITS.md
}
# Les états « brief » à « mesh_draft » viennent de docs/production/ASSET_PIPELINE.md.
VALIDATIONS = ('brief', 'concept_review', 'mesh_draft', 'a_verifier', 'ecartee',
               'licence_verifiee', 'technique_verifiee', 'valide_en_jeu')
AVEC_LICENCE = {'licence_verifiee', 'technique_verifiee', 'valide_en_jeu'}
INTEGRATIONS = ('non_integre', 'outil_utilise', 'integre')
CHAMPS = {'id', 'name', 'category', 'origin', 'author', 'provider', 'source', 'download', 'license', 'ai',
          'format', 'resolution', 'bytes', 'triangles', 'materials', 'engine', 'deps', 'use', 'notes',
          'budget', 'validation', 'integration', 'tests'}
SOUS_CHAMPS = {'license': {'id', 'verified', 'verified_at', 'proof', 'attribution'},
               'ai': {'generated', 'no_ai'}, 'validation': {'status', 'note'},
               'integration': {'status', 'location'}}
CHAMPS_TEST = {'date', 'kind', 'result', 'evidence', 'note'}
CHAMPS_LICENCE = {'id', 'name', 'url', 'commercial_use', 'attribution_required', 'redistribution',
                  'conditions', 'checked_at', 'basis', 'sites'}
CHAMPS_RECU = {'id', 'credit', 'license', 'source', 'terms', 'category', 'files'}
# Seules licences qui permettent de partager un fichier, avec l'obligation de crédit. En ajouter une demande une
# revue de ce fichier : une ligne changée dans licences.json ne suffit pas.
LIBRES = {'CC0-1.0': False, 'MIT': True, 'Apache-2.0': True, 'CC-BY-4.0': True}
# Sites dont les conditions interdisent toute redistribution : jamais dans la liste d'une licence libre.
SITES_FERMES = ('epicgames.com', 'unrealengine.com', 'sonniss.com', 'mixamo.com', 'adobe.com')
# Sites où chaque page a sa propre licence : une licence libre doit y citer la page exacte, pas le site.
SITES_MIXTES = ('fab.com', 'github.com', 'itch.io', 'opengameart.org', 'pypi.org', 'quaternius.com')
SEUIL_TRIANGLES = 30_000
# Formats de données. Archives, .blend et binaires du moteur peuvent embarquer du code ou masquer leur contenu.
EXTENSIONS = {'.gltf', '.bin', '.glb', '.fbx', '.obj', '.mtl', '.png', '.jpg', '.jpeg', '.tga', '.exr', '.hdr',
              '.wav', '.ogg', '.mp3', '.flac', '.txt'}
MAX_FICHIER = 128 * 1024**2
MAX_RESSOURCE = 512 * 1024**2
MAX_INDEX = 32 * 1024**2
RESERVES = {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1, 10)), *(f'lpt{i}' for i in range(1, 10))}
ADRESSE = 'AELYRA_BIBLIOTHEQUE'  # variable d'environnement : où lire la bibliothèque publiée, hors du dépôt public
CREDIT = '_CREDIT.txt'  # posé par recuperer à côté des fichiers rendus : nom réservé
# Fichiers que Windows ou macOS créent seuls dans un partage ouvert, et dossier système d'un disque Linux.
BRUIT = {'thumbs.db', 'desktop.ini', '.ds_store'}
# Le dépôt est public : aucune adresse privée, adresse de messagerie ni chemin personnel dans le catalogue.
PRIVE = re.compile(r"""(?ix)
    (?<![a-z]) [a-z]:[\\/]                                      # C:\, D:/
  | (?<![\w.]) (?:/(?:home|users|root|mnt|media)/ | ~[\\/])     # chemins Unix
  | \\\\[\w.-]+\\                                               # partage Windows
  | \.ts\.net\b | \b[\w-]+\.(?:local|lan|internal)\b            # noms de machines privées
  | [\w.+-]+@[\w-]+(?:\.[\w-]+)+                                # messagerie
  | \b(?:10\.\d+|192\.168|169\.254|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d+\.\d+\b
  | (?<![\w:]) (?:f[cd][0-9a-f]{2}|fe[89ab][0-9a-f]):[0-9a-f:]+ # IPv6 privées, Tailscale compris
""")
AGENT = 'AssetLibraryFetcher/1.0'  # générique : ne révèle ni le projet ni son auteur


class Erreur(ValueError):
    """Contrôle refusé : l'opération s'arrête sans rien publier."""


# --- Lecture stricte -------------------------------------------------------------------------------
def _sans_doublon(paires):
    objet = dict(paires)
    if len(objet) != len(paires):
        raise Erreur('Clé JSON répétée')
    return objet


def lire_json(octets):
    try:
        return json.loads(octets.decode('utf-8-sig'), object_pairs_hook=_sans_doublon)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as e:
        raise Erreur(f'JSON illisible : {e}') from e


def ecrire_json(valeur):
    return (json.dumps(valeur, ensure_ascii=False, indent=1) + '\n').encode()


def empreinte(chemin):
    with chemin.open('rb') as flux:
        return hashlib.file_digest(flux, 'sha256').hexdigest()


def textes(valeur):
    """Tous les textes d'une valeur JSON, clés comprises."""
    if isinstance(valeur, str):
        yield valeur
    elif isinstance(valeur, dict):
        for cle, v in valeur.items():
            yield cle
            yield from textes(v)
    elif isinstance(valeur, list):
        for v in valeur:
            yield from textes(v)


def prive(valeur):
    return any(PRIVE.search(t) for t in textes(valeur))


def affichable(texte):
    """Texte sans effet dans une page Markdown : ni saut de ligne, ni balise, ni lien, ni caractère invisible."""
    return (isinstance(texte, str) and bool(texte.strip()) and not re.search(r'[\[\]<>`\\]|://|(?i:www\.)', texte)
            and not any(unicodedata.category(c) in ('Cc', 'Cf', 'Zl', 'Zp') for c in texte))


def composant(nom):
    """Nom de fichier valable sous Windows et Linux, sans remontée de dossier."""
    if (not isinstance(nom, str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_&. -]{0,149}', nom)
            or nom.endswith(('.', ' ')) or '..' in nom or nom.split('.')[0].lower() in RESERVES):
        raise Erreur(f'Nom non portable {nom!r}')
    return nom


def chemin_relatif(nom):
    parties = nom.split('/') if isinstance(nom, str) else []
    if not 1 <= len(parties) <= 4:
        raise Erreur(f'Chemin refusé {nom!r}')
    chemin = Path(*map(composant, parties))
    if chemin.suffix.lower() not in EXTENSIONS:
        raise Erreur(f'Format refusé {nom!r}')
    return chemin


def lien_https(url):
    if not isinstance(url, str):
        return False
    try:
        if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?:[/?#][A-Za-z0-9._~%/?#&=+,;:@!$'*-]*)?", url):
            return False
        u = urlsplit(url)
        return u.scheme == 'https' and bool(u.hostname) and not (u.username or u.password or u.port)
    except ValueError:
        return False


def site_permis(url, licence):
    """Vrai si l'adresse vient d'un site, ou d'une page précise, où cette licence a été lue."""
    if not lien_https(url):
        return False
    u = urlsplit(url)
    for site in licence['sites']:
        hote, _, page = site.partition('/')
        if u.hostname == hote and (not page or '..' not in u.path and '%' not in u.path
                                   and (u.path.rstrip('/') + '/').startswith(f'/{page}/')):
            return True
    return False


def date_passee(valeur):
    try:
        return dt.date.fromisoformat(valeur) <= dt.date.today() + dt.timedelta(days=1)
    except (TypeError, ValueError):
        return False


# --- Catalogue -------------------------------------------------------------------------------------
def charger(depot=DEPOT):
    racine = depot / 'assets' / 'library'
    licences = {l['id']: l for l in lire_json((racine / 'licences.json').read_bytes())}
    fiches = []
    for chemin in sorted((racine / 'fiches').glob('*.json')):
        fiches += lire_json(chemin.read_bytes())
    return licences, fiches


def categorie(nom):
    """Nom officiel d'une catégorie, donnée en français, en anglais ou par le nom de son fichier."""
    for officiel, fichier in CATEGORIES.items():
        if _plat(nom) in (_plat(officiel), fichier, _plat(qualite.FRANCAIS[officiel])):
            return officiel
    raise Erreur(f'catégorie inconnue {nom!r}. Choix : ' + ', '.join(qualite.FRANCAIS[c] for c in CATEGORIES))


def regles_qualite(depot=DEPOT):
    return lire_json((depot / 'assets/library/qualite.json').read_bytes())


def _dans(hote, domaines):
    return any(hote == d or hote.endswith('.' + d) for d in domaines)


def _controler_licence(l):
    if not isinstance(l, dict) or set(l) != CHAMPS_LICENCE:
        return ['champs inattendus ou manquants']
    e = []
    if not lien_https(l['url']):
        e.append('lien invalide')
    if l['redistribution'] not in ('libre', 'collaborateurs', 'interdite', 'inconnue'):
        e.append('redistribution inconnue du schéma')
    if l['commercial_use'] not in (True, False, None) or l['attribution_required'] not in (True, False, None):
        e.append('droits attendus : true, false ou null')
    if not affichable(l['name']) or not isinstance(l['conditions'], list) or not all(map(affichable, l['conditions'])):
        e.append('nom ou condition non affichable')
    sites = l['sites'] if isinstance(l['sites'], list) else []
    if not sites or any(not isinstance(v, str) or not lien_https('https://' + v) or v != v.rstrip('/') for v in sites):
        return e + ['sites : liste de sites ou de pages attendue, sans https://']
    if l['redistribution'] == 'libre':
        if l['id'] not in LIBRES:
            e.append('redistribution libre refusée : licence hors de la liste LIBRES de l’outil')
        elif l['attribution_required'] is not LIBRES[l['id']] or l['commercial_use'] is not True:
            e.append('droits différents du texte de cette licence libre')
        for site in sites:
            hote, _, page = site.lower().partition('/')
            if _dans(hote, SITES_FERMES) or not page and _dans(hote, SITES_MIXTES):
                e.append(f'site interdit ou page exacte attendue pour une licence libre {site}')
    if l['commercial_use'] is not None and not (date_passee(l['checked_at']) and l['basis']):
        e.append('droits affirmés sans date ni source de lecture')
    return e


def _controler_fiche(f, licences, depot):
    if not isinstance(f, dict) or set(f) != CHAMPS:
        ecart = sorted(CHAMPS ^ set(f)) if isinstance(f, dict) else f
        return [f'champs inattendus ou manquants {ecart}']
    for bloc, champs in SOUS_CHAMPS.items():
        if not isinstance(f[bloc], dict) or set(f[bloc]) != champs:
            return [f'bloc {bloc} incomplet']
    e = []
    if not isinstance(f['id'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{1,79}', f['id']):
        e.append('identifiant non portable')
    for champ in ('name', 'author', 'provider'):
        if not affichable(f[champ]):
            e.append(f'{champ} vide ou non affichable')
    if f['origin'] not in ('tierce', 'aelyra'):
        e.append('origine inconnue')
    for champ in ('source', 'download'):
        if not lien_https(f[champ]):
            e.append(f'{champ} : lien HTTPS attendu')
    tri = f['triangles']
    valeurs = tri if isinstance(tri, list) else [] if tri is None else [tri]
    if any(type(v) is not int or v <= 0 for v in valeurs) or valeurs != sorted(set(valeurs), reverse=True):
        e.append('triangles : entiers positifs, du LOD0 au dernier niveau')
    elif valeurs and valeurs[0] > SEUIL_TRIANGLES and not f['budget']:
        e.append(f'plus de {SEUIL_TRIANGLES} triangles sans budget écrit')
    if f['bytes'] is not None and (type(f['bytes']) is not int or f['bytes'] <= 0):
        e.append('taille invalide')
    if any(not isinstance(f[c], list) or not all(isinstance(v, str) for v in f[c]) for c in ('materials', 'deps')):
        e.append('materials et deps : listes de textes')

    lic = f['license']
    droits = licences.get(lic['id']) if isinstance(lic['id'], str) else None
    verifie = lic['verified'] is True
    if droits is None:
        e.append(f'licence absente du registre {lic["id"]!r}')
        droits = {}
    for champ, lien in (('source', f['source']), ('download', f['download']), ('proof', lic['proof'])):
        if droits and lien and not site_permis(lien, droits):
            e.append(f'{champ} : site où la licence {lic["id"]} n’est pas permise')
    if verifie:
        if not date_passee(lic['verified_at']) or not lien_https(lic['proof']):
            e.append('licence vérifiée sans date ni page lue')
        if droits.get('redistribution') == 'inconnue':
            e.append('licence vérifiée alors que ses droits sont inconnus')
    elif lic['verified'] is not False or lic['verified_at'] or lic['proof']:
        e.append('licence non vérifiée : date et preuve doivent rester vides')
    if not affichable(lic['attribution']):
        e.append('mention de crédit vide ou non affichable')
    elif droits.get('attribution_required') and _plat(f['author']).removesuffix(' et contributeurs') not in _plat(lic['attribution']):
        e.append('mention de crédit sans le nom de l’auteur')
    if f['ai']['generated'] not in (True, False) or f['ai']['no_ai'] not in (True, False, None):
        e.append('bloc ai invalide')

    validation, integration = f['validation']['status'], f['integration']['status']
    if validation not in VALIDATIONS or integration not in INTEGRATIONS:
        e.append('état inconnu')
    if validation in AVEC_LICENCE and not verifie:
        e.append(f'état {validation} sans licence vérifiée')
    essais = f['tests'] if isinstance(f['tests'], list) else [None]
    reussis = set()
    for essai in essais:
        if (not isinstance(essai, dict) or set(essai) != CHAMPS_TEST or not date_passee(essai['date'])
                or essai['kind'] not in ('jeu', 'outil', 'import') or essai['result'] not in ('reussi', 'echoue')):
            e.append('essai mal formé')
            continue
        preuve = (depot / str(essai['evidence'])).resolve()
        if not preuve.is_relative_to(depot.resolve()) or not preuve.is_file():
            e.append(f'preuve absente du dépôt {essai["evidence"]!r}')
        elif not _cite(preuve, f):
            e.append(f'preuve qui ne parle pas de la ressource {essai["evidence"]!r}')
        elif essai['result'] == 'reussi':
            reussis.add(essai['kind'])
    if (validation == 'valide_en_jeu') != (integration == 'integre'):
        e.append('« integre » et « valide_en_jeu » vont ensemble')
    if integration == 'integre' and ('jeu' not in reussis or not f['integration']['location']):
        e.append('intégration sans essai réussi en jeu ni emplacement')
    if integration == 'outil_utilise' and not reussis:
        e.append('outil utilisé sans essai réussi')
    if integration != 'non_integre':
        if droits.get('commercial_use') is not True:
            e.append('usage sans droit commercial établi')
        if f['ai']['generated']:
            e.append('sortie d’IA générative : revue humaine requise avant intégration')
    if prive(f):
        e.append('adresse privée ou chemin personnel dans un dépôt public')
    return e


def _plat(v):
    """Sans accents ni casse."""
    return ''.join(c for c in unicodedata.normalize('NFKD', str(v)) if not unicodedata.combining(c)).lower()


def _cite(preuve, f):
    """La page de preuve nomme la ressource : identifiant, nom, adresse, ou un mot assez long de l'identifiant."""
    page = _plat(preuve.read_text(encoding='utf-8', errors='replace'))
    mots = (str(f['id']), str(f['name']), str(f['source']), *(m for m in re.split('[_-]', str(f['id'])) if len(m) >= 5))
    return any(re.search(r'(?<![a-z0-9])' + re.escape(_plat(m)) + r'(?![a-z0-9])', page) for m in mots)


def valider(depot=DEPOT):
    """Renvoie toutes les anomalies, triées. Liste vide si le catalogue est sain."""
    racine = depot / 'assets' / 'library'
    erreurs, vus, fiches = [], {}, []
    try:
        brutes = lire_json((racine / 'licences.json').read_bytes())
        licences = {l['id']: l for l in brutes}
    except (OSError, Erreur, TypeError, KeyError) as e:
        return [f'licences.json : {e}']
    if len(licences) != len(brutes):
        erreurs.append('licences.json : identifiant répété')
    par_adresse = {}
    for cle, l in licences.items():
        erreurs += [f'licence {cle} : {m}' for m in _controler_licence(l)]
    noms = {v: k for k, v in CATEGORIES.items()}
    for chemin in sorted((racine / 'fiches').iterdir()):
        categorie = noms.get(chemin.stem)
        if chemin.suffix != '.json' or categorie is None:
            erreurs.append(f'fichier inattendu {chemin.name}')
            continue
        try:
            lot = lire_json(chemin.read_bytes())
        except Erreur as e:
            erreurs.append(f'{chemin.name} : {e}')
            continue
        if not isinstance(lot, list):
            erreurs.append(f'{chemin.name} : liste attendue')
            continue
        for f in lot:
            cle = f.get('id') if isinstance(f, dict) else None
            erreurs += [f'{cle} : {m}' for m in _controler_fiche(f, licences, depot)]
            if not isinstance(cle, str):
                continue
            if cle.lower() in vus:
                erreurs.append(f'{cle} : identifiant répété (casse ignorée)')
            vus[cle.lower()] = f
            if f.get('origin') == 'tierce' and par_adresse.setdefault(str(f.get('source')), cle) != cle:
                erreurs.append(f'{cle} : même page source que {par_adresse[str(f.get("source"))]}')
            fiches.append(f)
            if f.get('category') != categorie:
                erreurs.append(f'{cle} : rangé dans {chemin.name}')
        ordre = [f.get('id') for f in lot if isinstance(f, dict)]
        if ordre != sorted(ordre, key=str):
            erreurs.append(f'{chemin.name} : fiches à trier par identifiant')
    if erreurs:
        return sorted(erreurs)
    erreurs += _coherence(depot, vus)
    try:
        regles = regles_qualite(depot)
        mauvaises = qualite.controler_regles(regles, set(CATEGORIES), {f['id'] for f in fiches})
    except (OSError, Erreur) as e:
        mauvaises = [f'qualite.json : {e}']
    erreurs += mauvaises
    for f in fiches if not mauvaises else []:
        b = qualite.bilan(regles, f)
        if f['integration']['status'] == 'integre' and b['verdict'] == 'trop_basse':
            erreurs.append(f'{f["id"]} : dans le jeu en {b["taille_k"]:g}K, sous la cible de {b["min_k"]}K')
    try:
        lire_recus(depot, licences, fiches)
    except (Erreur, KeyError, TypeError, AttributeError) as e:
        erreurs.append(f'reçus : {e}')
    credits = racine / 'CREDITS.md'
    if not credits.is_file() or credits.read_text(encoding='utf-8') != rendre_credits(licences, fiches):
        erreurs.append('CREDITS.md périmé : lancer la commande credits')
    for chemin in racine.rglob('*'):
        if chemin.is_file() and chemin.suffix not in ('.json', '.md'):
            erreurs.append(f'binaire hors de propos dans le dépôt {chemin.relative_to(depot)}')
        elif chemin.is_file() and chemin.parent.name != 'fiches':
            # Le texte trouvé n'est pas répété : le journal de la CI est public, lui aussi.
            octets = chemin.read_bytes()
            if prive(lire_json(octets) if chemin.suffix == '.json' else octets.decode('utf-8', 'replace')):
                erreurs.append(f'adresse privée ou donnée personnelle dans {chemin.relative_to(depot).as_posix()}')
    return sorted(erreurs)


def _coherence(depot, vus):
    """Les anciens catalogues restent la source de leurs outils : ils ne doivent pas diverger."""
    erreurs = []
    ancien = depot / 'assets/library/orea/catalogue.json'
    if ancien.is_file():
        for a in lire_json(ancien.read_bytes()):
            f = vus.get(a['id'].lower())
            if not f:
                erreurs.append(f'{a["id"]} : présent dans orea/catalogue.json, sans fiche')
            elif (f['source'], f['author'], f['category']) != (a['source'], a['author'], a['category']):
                erreurs.append(f'{a["id"]} : source, auteur ou catégorie différents de orea/catalogue.json')
            elif a['downloaded'] and f['license']['id'] != a['license']:
                erreurs.append(f'{a["id"]} : licence différente de orea/catalogue.json')
    concepts = depot / 'assets/catalogue-v02.json'
    if concepts.is_file():
        for a in lire_json(concepts.read_bytes())['assets']:
            f = vus.get(a['id'].lower())
            if not f or f['name'] != a['name'] or f['origin'] != 'aelyra':
                erreurs.append(f'{a["id"]} : concept de catalogue-v02.json absent ou différent')
            if a['prototype'] and not (depot / 'assets' / a['prototype']).is_file():
                erreurs.append(f'{a["id"]} : prototype introuvable {a["prototype"]}')
    return erreurs


def rendre_credits(licences, fiches):
    """Crédits du jeu, plus ceux des ressources encore hors du jeu dont la licence impose un crédit dès le partage."""
    propre = lambda v: str(v).replace('|', '\\|')

    def tableau(titre, choix):
        lignes = ['', f'## {titre}', '', '| Ressource | Crédit | Licence | Source |', '|---|---|---|---|']
        for f in sorted(choix, key=lambda f: (f['name'].lower(), f['id'])):
            l = licences[f['license']['id']]
            lignes.append(f'| {propre(f["name"])} | {propre(f["license"]["attribution"])} | [{l["name"]}]({l["url"]}) '
                          f'| [fiche]({f["source"]}) |')
        return lignes

    actives = [f for f in fiches if f['integration']['status'] != 'non_integre']
    dues = [f for f in fiches if f['integration']['status'] == 'non_integre'
            and licences[f['license']['id']]['attribution_required']]
    texte = ['# Crédits et licences', '',
             'Fichier produit par `tools/asset_library/aelyra_assets.py credits`. Ne pas le modifier à la main.',
             *tableau('Ressources présentes dans le jeu et outils utilisés', actives)]
    if dues:
        texte += tableau('Pas encore dans le jeu, crédit obligatoire dès le partage', dues)
    texte += ['', '## Conditions à respecter', '']
    for cle in sorted({f['license']['id'] for f in actives + dues}):
        l = licences[cle]
        texte += [f'### {l["name"]}', '', *(f'- {c}' for c in l['conditions']), '']
    return '\n'.join(texte)


def rechercher(fiches, texte='', **filtres):
    """Recherche sans accents ni casse. Tous les mots doivent être présents."""
    mots = _plat(texte).split()
    lus = {'categorie': lambda f: (f['category'], CATEGORIES[f['category']]), 'licence': lambda f: (f['license']['id'],),
           'validation': lambda f: (f['validation']['status'],), 'integration': lambda f: (f['integration']['status'],),
           'classe': lambda f: ((f.get('target') or {}).get('classe'),)}
    if filtres.get('categorie'):
        filtres['categorie'] = categorie(filtres['categorie'])
    return [f for f in fiches
            if all(not v or v in lus[k](f) for k, v in filtres.items())
            and all(m in _plat(' '.join(str(f[c]) for c in ('id', 'name', 'category', 'author', 'use', 'notes'))) for m in mots)]


# --- Reçus -----------------------------------------------------------------------------------------
def publiable(fiche, licences):
    """Le mot écrit dans la fiche ne suffit pas : la licence doit être libre et permise sur le site d'origine."""
    cle = fiche['license']['id']
    l = licences.get(cle) if isinstance(cle, str) else None
    if l is None or _controler_licence(l):
        return False
    if not all(site_permis(u, l) for u in (fiche['source'], fiche['download'], fiche['license']['proof'])):
        return False
    return (fiche['license']['verified'] is True and l['commercial_use'] is True and l['redistribution'] == 'libre'
            and not fiche['ai']['generated'] and fiche['validation']['status'] in AVEC_LICENCE)


def viser(regles, fiches):
    """Ajoute à chaque fiche sa cible de texture, calculée et jamais recopiée dans les fiches."""
    return [dict(f, target=qualite.cible(regles, f)) for f in fiches]


def controler_recu(recu, par_id, licences):
    cle = recu['id']
    f = par_id.get(cle)
    if not f:
        raise Erreur(f'reçu sans fiche {cle}')
    if not publiable(f, licences):
        raise Erreur(f'{cle} : droits insuffisants pour un stockage partagé')
    if (recu['license'], recu['source'], recu['category']) != (f['license']['id'], f['source'], f['category']):
        raise Erreur(f'{cle} : reçu et fiche divergents')
    if recu['terms'] != f['license']['proof']:
        raise Erreur(f'{cle} : page de licence du reçu différente de la fiche')
    vus, total = set(), 0
    for x in recu['files']:
        rel = chemin_relatif(x['name'])
        if rel.name.lower() == CREDIT.lower():
            raise Erreur(f'{cle} : nom réservé {rel}')
        if rel.as_posix().lower() in vus:
            raise Erreur(f'{cle} : fichier répété {rel}')
        vus.add(rel.as_posix().lower())
        if (type(x['bytes']) is not int or not 0 < x['bytes'] <= MAX_FICHIER
                or not re.fullmatch('[a-f0-9]{64}', x['sha256'])):
            raise Erreur(f'{cle} : taille ou empreinte invalide {rel}')
        total += x['bytes']
    if not vus or total > MAX_RESSOURCE:
        raise Erreur(f'{cle} : lot vide ou trop volumineux')


def lire_recus(depot, licences, fiches):
    racine = depot / 'assets' / 'library'
    recus, stricts = [], []
    ancien = racine / 'orea' / 'sources-quai.json'
    if ancien.is_file():
        recus += lire_json(ancien.read_bytes())
    for chemin in sorted((racine / 'recus').glob('*.json')):
        recu = lire_json(chemin.read_bytes())
        if recu['id'] != chemin.stem:
            raise Erreur(f'{chemin.name} : nom et identifiant différents')
        if set(recu) != CHAMPS_RECU or any(set(x) != {'name', 'bytes', 'sha256'} for x in recu['files']):
            raise Erreur(f'{chemin.name} : champs inattendus ou manquants')
        recus.append(recu)
        stricts.append(recu)
    par_id = {f['id']: f for f in fiches}
    if len({r['id'].lower() for r in recus}) != len(recus):
        raise Erreur('deux reçus pour la même ressource')
    for recu in recus:
        controler_recu(recu, par_id, licences)
    for recu in stricts:
        if recu['credit'] != par_id[recu['id']]['license']['attribution']:
            raise Erreur(f'{recu["id"]} : crédit du reçu différent de la fiche')
    return recus


def dossier_stock(stock, fiche):
    return Path(stock) / composant(fiche['category']) / composant(fiche['id'])


def sans_lien(racine, chemin):
    """Refuse tout lien, dossier compris, entre le stock et le fichier : il publierait le contenu d'un autre dossier."""
    racine = Path(racine).resolve()
    attendu = racine / Path(chemin).relative_to(racine)
    if os.path.normcase(attendu.resolve()) != os.path.normcase(attendu):
        raise Erreur(f'lien refusé dans le stock : {attendu.relative_to(racine).as_posix()}')
    return attendu


def fiche_publiable(depot, cle):
    """Fiche saine et partageable, avec le registre des licences. Tout le reste est refusé avant d'écrire un reçu."""
    licences, fiches = charger(depot)
    fiche = trouver(fiches, cle)
    erreurs = _controler_fiche(fiche, licences, depot)
    if erreurs:
        raise Erreur(f'{cle} : fiche refusée : ' + ', '.join(erreurs))
    if not publiable(fiche, licences):
        raise Erreur(f'{cle} : droits insuffisants pour un stockage partagé')
    return licences, fiche


def refuser_copies(stock, licences, fiches, fichiers):
    """Refuse un contenu déjà rangé dans le stock sous une ressource non partageable. `fichiers` : {empreinte: taille}."""
    tailles = set(fichiers.values())
    for f in fiches:
        base = dossier_stock(stock, f)
        if publiable(f, licences) or not base.is_dir():
            continue
        for chemin in base.rglob('*'):
            if chemin.is_file() and chemin.stat().st_size in tailles and empreinte(chemin) in fichiers:
                raise Erreur(f'contenu déjà rangé sous {f["id"]}, ressource non partageable : {chemin.name}')


def ecrire_recu(depot, stock, fiche, licences, noms):
    base = dossier_stock(stock, fiche)
    for n in noms:
        controler_contenu(n, (base / n).read_bytes())
    recu = dict(id=fiche['id'], credit=fiche['license']['attribution'], license=fiche['license']['id'],
                source=fiche['source'], terms=fiche['license']['proof'], category=fiche['category'],
                files=[dict(name=n, bytes=(base / n).stat().st_size, sha256=empreinte(base / n)) for n in sorted(noms)])
    controler_recu(recu, {fiche['id']: fiche}, licences)
    refuser_copies(stock, licences, charger(depot)[1], {x['sha256']: x['bytes'] for x in recu['files']})
    cible = depot / 'assets/library/recus' / (fiche['id'] + '.json')
    if cible.exists() and lire_json(cible.read_bytes()) != recu:
        raise Erreur(f'{cible.name} existe avec un autre contenu : le retirer après revue')
    cible.parent.mkdir(exist_ok=True)
    ecrire_atomique(cible, ecrire_json(recu))
    return cible


def enregistrer(depot, stock, cle):
    """Reçu d'une ressource récupérée à la main et rangée dans <stock>/<catégorie>/<id>/."""
    licences, fiche = fiche_publiable(depot, cle)
    stock = Path(stock).resolve(strict=True)
    base = sans_lien(stock, dossier_stock(stock, fiche))
    noms = []
    for chemin in base.rglob('*'):
        sans_lien(stock, chemin)
        if chemin.is_file():
            noms.append(chemin_relatif(chemin.relative_to(base).as_posix()).as_posix())
    return ecrire_recu(depot, stock, fiche, licences, noms)


def trouver(fiches, cle):
    for f in fiches:
        if f['id'] == cle:
            return f
    raise Erreur(f'aucune fiche {cle!r}')


# --- Contenu des fichiers --------------------------------------------------------------------------
# Débuts de fichiers qui portent du code, une archive ou un contenu du moteur, refusés sous n'importe quel nom.
INTERDITS = {b'PK\x03\x04': 'archive ZIP', b'PK\x05\x06': 'archive ZIP', b'7z\xbc\xaf\x27\x1c': 'archive 7z',
             b'Rar!\x1a\x07': 'archive RAR', b'\x1f\x8b\x08': 'archive GZip', b'\x28\xb5\x2f\xfd': 'archive Zstandard',
             b'\x7fELF': 'programme', b'\xfe\xed\xfa\xce': 'programme', b'\xfe\xed\xfa\xcf': 'programme',
             b'\xce\xfa\xed\xfe': 'programme', b'\xcf\xfa\xed\xfe': 'programme', b'\xca\xfe\xba\xbe': 'programme',
             b'#!/': 'script', b'BLENDER': 'fichier Blender', b'\xc1\x83\x2a\x9e': 'contenu Unreal',
             b'\x9e\x2a\x83\xc1': 'contenu Unreal', b'-==--==--==--==-': 'contenu Unreal'}
SIGNATURES = {'.png': (b'\x89PNG\r\n\x1a\n',), '.jpg': (b'\xff\xd8\xff',), '.jpeg': (b'\xff\xd8\xff',),
              '.exr': (b'\x76\x2f\x31\x01',), '.hdr': (b'#?RADIANCE', b'#?RGBE'), '.ogg': (b'OggS',),
              '.flac': (b'fLaC',), '.fbx': (b'Kaydara FBX Binary  \x00', b'; FBX')}


def _gltf_sain(donnees):
    """glTF lisible, dont les fichiers liés restent dans le lot : ni adresse, ni partage réseau, ni remontée."""
    scene = lire_json(donnees)
    if not isinstance(scene, dict) or not isinstance(scene.get('asset'), dict) or 'version' not in scene['asset']:
        return False
    liens = [x.get('uri') for c in ('buffers', 'images') for x in scene.get(c) or [] if isinstance(x, dict)]
    return all(l is None or isinstance(l, str) and (l.startswith('data:') or not re.search(r'^/|[:\\]|\.\.', unquote(l)))
               for l in liens)


def _texte_simple(d):
    return not re.search(rb'[\x00-\x08\x0b\x0e-\x1f\x7f]', d)


def _tga_sain(d):
    return (len(d) > 18 and d[1] in (0, 1) and d[2] in (1, 2, 3, 9, 10, 11) and d[16] in (8, 15, 16, 24, 32)
            and int.from_bytes(d[12:14], 'little') > 0 and int.from_bytes(d[14:16], 'little') > 0)


FORMES = {'.gltf': _gltf_sain, '.tga': _tga_sain, '.txt': _texte_simple,
          '.glb': lambda d: d[:8] == b'glTF\x02\0\0\0' and int.from_bytes(d[8:12], 'little') == len(d),
          '.obj': lambda d: _texte_simple(d) and re.search(rb'(?m)^\s*v\s', d),
          '.mtl': lambda d: _texte_simple(d) and re.search(rb'(?m)^\s*newmtl\s', d),
          '.wav': lambda d: d[:4] in (b'RIFF', b'RF64') and d[8:12] == b'WAVE',
          '.mp3': lambda d: d[:3] == b'ID3' or len(d) > 2 and d[0] == 0xff and d[1] & 0xe0 == 0xe0 and d[1] & 6 != 0,
          '.bin': lambda d: True}  # octets bruts d'un glTF : aucune forme propre, seuls les débuts interdits comptent


def controler_contenu(nom, donnees):
    """Le contenu doit correspondre à l'extension : renommer un fichier ne change pas ce qu'il est."""
    ext = Path(nom).suffix.lower()
    for debut, nature in INTERDITS.items():
        if donnees.startswith(debut):
            raise Erreur(f'{nom} : {nature} sous une extension de données')
    pe = int.from_bytes(donnees[60:64], 'little')
    if donnees[:2] == b'MZ' and donnees[pe:pe + 4] == b'PE\0\0':
        raise Erreur(f'{nom} : programme sous une extension de données')
    forme = FORMES.get(ext) or (lambda d: d.startswith(SIGNATURES.get(ext, ())))
    if not forme(donnees):
        raise Erreur(f'{nom} : contenu qui ne correspond pas à {ext}')


# --- Réseau ----------------------------------------------------------------------------------------
class _SansRedirection(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def telecharger_url(url, limite, hotes=None):
    if not lien_https(url) or (hotes and urlsplit(url).hostname not in hotes):
        raise Erreur(f'adresse refusée {url}')
    try:
        with build_opener(_SansRedirection).open(Request(url, headers={'User-Agent': AGENT}), timeout=60) as flux:
            donnees = flux.read(limite + 1)
    except HTTPError as e:
        raise Erreur(f'réponse {e.code} pour {url}') from e
    if len(donnees) > limite:
        raise Erreur(f'taille dépassée {url}')
    return donnees


def plan_polyhaven(manifeste, categorie):
    """Choisit les fichiers dans la réponse de l'API : {nom: (url, taille, md5)}."""
    if 'hdri' in manifeste:
        entree = manifeste['hdri']['4k']['exr']
        choix = {entree['url'].rsplit('/', 1)[1]: entree}
    elif categorie != 'Textures & Materials':
        entree = manifeste['gltf']['2k']['gltf']
        choix = {entree['url'].rsplit('/', 1)[1]: entree, **entree['include']}
    else:
        choix = {}
        for carte in ('Diffuse', 'nor_dx', 'arm'):
            entree = manifeste[carte]['2k']['jpg']
            choix[entree['url'].rsplit('/', 1)[1]] = entree
    plan = {}
    for nom, x in choix.items():
        chemin_relatif(nom)
        if type(x['size']) is not int or not 0 < x['size'] <= MAX_FICHIER or not re.fullmatch('[a-f0-9]{32}', x['md5']):
            raise Erreur(f'manifeste invalide {nom}')
        plan[nom] = (x['url'], x['size'], x['md5'])
    if sum(p[1] for p in plan.values()) > MAX_RESSOURCE:
        raise Erreur('ressource trop volumineuse')
    return plan


def acquerir(depot, stock, cle, lire=telecharger_url):
    """Télécharge une ressource Poly Haven, contrôle taille et MD5 annoncés, puis écrit le reçu SHA-256."""
    if trouver(charger(depot)[1], cle)['provider'] != 'Poly Haven':
        raise Erreur(f'{cle} : récupération manuelle, puis commande enregistrer')
    licences, fiche = fiche_publiable(depot, cle)
    stock = Path(stock).resolve(strict=True)
    plan = plan_polyhaven(lire_json(lire('https://api.polyhaven.com/files/' + quote(cle), MAX_INDEX, {'api.polyhaven.com'})), fiche['category'])
    base = dossier_stock(stock, fiche)
    for nom, (url, taille, md5) in plan.items():
        cible = sans_lien(stock, base / chemin_relatif(nom))
        donnees = (cible.read_bytes() if cible.exists()
                   else lire(url, taille, {'dl.polyhaven.org', 'dl.polyhaven.com'}))
        if len(donnees) != taille or hashlib.md5(donnees, usedforsecurity=False).hexdigest() != md5:
            raise Erreur(f'{cle} : contenu inattendu pour {nom}')
        controler_contenu(nom, donnees)
        if not cible.exists():
            cible.parent.mkdir(parents=True, exist_ok=True)
            ecrire_atomique(cible, donnees)
    return ecrire_recu(depot, stock, fiche, licences, list(plan))


# --- Dépôt partagé ---------------------------------------------------------------------------------
def ecrire_atomique(cible, donnees):
    """Écrit à côté, force l'écriture sur disque, puis renomme : un lecteur ne voit jamais un fichier partiel."""
    fd, provisoire = tempfile.mkstemp(dir=cible.parent, prefix='.part-')
    try:
        with os.fdopen(fd, 'wb') as flux:
            flux.write(donnees)
            flux.flush()
            os.fsync(flux.fileno())
        os.chmod(provisoire, 0o644)
        os.replace(provisoire, cible)
    except BaseException:
        Path(provisoire).unlink(missing_ok=True)
        raise


def preparer(stock, depot=DEPOT):
    """Contrôle le catalogue et le stock. Renvoie version, index, crédits et {empreinte: fichier du stock}."""
    erreurs = valider(depot)
    if erreurs:
        raise Erreur('catalogue refusé :\n' + '\n'.join(erreurs))
    licences, fiches = charger(depot)
    recus = {r['id']: r for r in lire_recus(depot, licences, fiches)}
    racine_stock = Path(stock).resolve(strict=True)
    sources = {}
    for cle, recu in recus.items():
        base = dossier_stock(racine_stock, trouver(fiches, cle))
        for x in recu['files']:
            chemin = sans_lien(racine_stock, base / chemin_relatif(x['name']))
            if (not chemin.is_relative_to(racine_stock) or not chemin.is_file()
                    or chemin.stat().st_size != x['bytes'] or empreinte(chemin) != x['sha256']):
                raise Erreur(f'source absente ou altérée {cle}/{x["name"]}')
            controler_contenu(x['name'], chemin.read_bytes())
            sources[x['sha256']] = chemin
    refuser_copies(racine_stock, licences, fiches, {x['sha256']: x['bytes'] for r in recus.values() for x in r['files']})
    credits = rendre_credits(licences, fiches).encode()
    # Les crédits comptent dans l'empreinte : une retouche de leur texte donne une nouvelle version.
    index = ecrire_json(dict(schema=2, credits=hashlib.sha256(credits).hexdigest(), licences=list(licences.values()), resources=[
        dict(f, files=[{k: x[k] for k in ('name', 'bytes', 'sha256')} for x in recus.get(f['id'], {}).get('files', [])])
        for f in viser(regles_qualite(depot), sorted(fiches, key=lambda f: f['id']))]))
    return hashlib.sha256(index).hexdigest(), index, credits, sources


def version_courante(cible):
    """Version active du dépôt partagé, ou None s'il est encore vide."""
    try:
        octets = (Path(cible) / 'courant.json').read_bytes()
    except FileNotFoundError:
        return None
    return _version(octets)


def _version(octets):
    pointeur = lire_json(octets)
    version = pointeur.get('version') if isinstance(pointeur, dict) else None
    if not isinstance(version, str) or not re.fullmatch('[a-f0-9]{64}', version):
        raise Erreur('version invalide')
    return version


def pertes(cible, version, index):
    """Ressources qu'une version publiée fournit et que le nouvel index ne fournirait plus, ou autrement."""
    fichiers = lambda i: {r['id']: {(x['name'], x['sha256']) for x in r['files']} for r in i['resources'] if r['files']}
    anciens = fichiers(_index((Path(cible) / 'versions' / version / 'index.json').read_bytes(), version))
    nouveaux = fichiers(lire_json(index))
    return sorted(cle for cle, lot in anciens.items() if lot - nouveaux.get(cle, set()))


@contextlib.contextmanager
def verrou(cible):
    """Une seule écriture à la fois. La création exclusive est atomique, partage SMB compris."""
    chemin = Path(cible) / '.publication'
    try:
        fd = os.open(chemin, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as e:
        raise Erreur('une autre publication est en cours. Si aucune ne tourne, elle a été coupée : '
                     'supprimer le fichier .publication du dépôt partagé, puis relancer') from e
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as flux:
            flux.write(dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds') + '\n')
        yield
    finally:
        chemin.unlink(missing_ok=True)


def lire_retraits(octets):
    """{identifiant: retrait}. Un retrait cite les empreintes supprimées, qui ne doivent plus jamais revenir."""
    registre = lire_json(octets)
    if not isinstance(registre, dict) or registre.get('schema') != 1 or not isinstance(registre.get('retraits'), list):
        raise Erreur('retraits.json illisible')
    for r in registre['retraits']:
        if (not isinstance(r, dict) or set(r) != {'id', 'date', 'motif', 'sha256'} or not isinstance(r['id'], str)
                or not isinstance(r['sha256'], list)
                or any(not isinstance(v, str) or not re.fullmatch('[a-f0-9]{64}', v) for v in r['sha256'])):
            raise Erreur('retraits.json illisible')
    return {r['id']: r for r in registre['retraits']}


def _retraits_du_dossier(cible):
    """Le registre existe dès la première publication : son absence plus tard est une anomalie, pas une liste vide."""
    chemin = Path(cible) / 'retraits.json'
    if not chemin.is_file() and version_courante(cible) is None:
        return {}
    return lire_retraits(chemin.read_bytes())


def publier(stock, cible, depot=DEPOT, simulation=False, remplace=None):
    """Publie objets, version immuable, puis pointeur. Un arrêt à tout moment laisse l'ancienne version lisible.

    `remplace` est la version que l'on croit remplacer. Si une autre est active, rien n'est publié : une copie
    ancienne du dépôt ne peut donc pas remettre un ancien catalogue sans le dire.
    """
    version, index, credits, sources = preparer(stock, depot)
    cible = Path(cible).resolve(strict=True)
    if not cible.is_dir():
        raise Erreur(f'dossier attendu {cible}')
    if simulation:
        return version
    with verrou(cible):
        actuelle = version_courante(cible)
        if actuelle != version and remplace != actuelle:
            if actuelle is None:
                raise Erreur('aucune version publiée à remplacer')
            perdues = pertes(cible, actuelle, index)
            raise Erreur(f'la version active est {actuelle}. Mettre le dépôt à jour, puis relancer avec --remplace et '
                         'cette version. Ressources retirées ou changées : ' + (', '.join(perdues[:20]) or 'aucune'))
        retraits = _retraits_du_dossier(cible)
        rendus = {r['id'] for r in lire_json(index)['resources'] if r['files']}
        bannies = {sha for r in retraits.values() for sha in r['sha256']}
        if rendus & set(retraits) or bannies & set(sources):
            raise Erreur('ressource retirée du partage, supprimer son reçu : '
                         + ', '.join(sorted(rendus & set(retraits)) or sorted(bannies & set(sources))))
        for sha, chemin in sources.items():
            objet = cible / 'objets' / sha[:2] / sha
            if objet.exists():
                if empreinte(objet) != sha:
                    raise Erreur(f'objet altéré sur le stockage {sha}')
                continue
            objet.parent.mkdir(parents=True, exist_ok=True)
            donnees = chemin.read_bytes()
            if hashlib.sha256(donnees).hexdigest() != sha:
                raise Erreur(f'source modifiée pendant la publication {chemin.name}')
            ecrire_atomique(objet, donnees)
        dossier = cible / 'versions' / version
        dossier.mkdir(parents=True, exist_ok=True)
        for nom, donnees in (('CREDITS.md', credits), ('index.json', index)):
            fichier = dossier / nom
            if not fichier.exists():
                ecrire_atomique(fichier, donnees)
            elif fichier.read_bytes() != donnees:
                raise Erreur(f'version altérée sur le stockage {version}/{nom}')
        if not (cible / 'retraits.json').exists():
            ecrire_atomique(cible / 'retraits.json', ecrire_json(dict(schema=1, retraits=[])))
        ecrire_atomique(cible / 'courant.json', ecrire_json(dict(schema=1, version=version)))
    return version


def _versions(cible):
    """[(nom, index ou None si la version est incomplète)]. Ce qui n'est pas un dossier de version est ignoré ici."""
    racine = Path(cible) / 'versions'
    noms = sorted(p.name for p in racine.iterdir() if re.fullmatch('[a-f0-9]{64}', p.name) and p.is_dir())
    return [(n, _index((racine / n / 'index.json').read_bytes(), n) if (racine / n / 'index.json').is_file() else None)
            for n in noms]


def retirer(cible, cle, motif, simulation=False):
    """Retire une ressource de toutes les versions publiées, par exemple si sa licence est contestée.

    Les index restent intacts, car leur empreinte les nomme. Le registre des retraits est écrit d'abord : dès cet
    instant l'outil refuse la ressource, même si la suppression des fichiers est coupée. Relancer la termine.
    Un fichier partagé avec une ressource encore permise est gardé pour elle.
    """
    if not affichable(motif) or prive(motif):
        raise Erreur('motif attendu, sur une ligne, sans adresse ni donnée personnelle')
    cible = Path(cible).resolve(strict=True)
    with contextlib.nullcontext() if simulation else verrou(cible):
        retraits = _retraits_du_dossier(cible)
        siennes, autres = set(), set()
        for _, index in _versions(cible):
            for r in index['resources'] if index else []:
                lot = {x['sha256'] for x in r['files']}
                if r['id'] == cle:
                    siennes |= lot
                elif r['id'] not in retraits:
                    autres |= lot
        if not siennes:
            raise Erreur(f'{cle} : aucun fichier publié sous cet identifiant')
        supprimees = sorted(siennes - autres)
        if not simulation:
            ancien = retraits.get(cle)
            retraits[cle] = dict(id=cle, date=ancien['date'] if ancien else dt.date.today().isoformat(), motif=motif,
                                 sha256=sorted(set(supprimees) | set(ancien['sha256'] if ancien else ())))
            ecrire_atomique(cible / 'retraits.json',
                            ecrire_json(dict(schema=1, retraits=[retraits[k] for k in sorted(retraits)])))
            for sha in supprimees:
                (cible / 'objets' / sha[:2] / sha).unlink(missing_ok=True)
    return supprimees, sorted(siennes & autres)


def verifier_depot(cible):
    """Compare tout ce qui est présent à ce qui est attendu. Sert aussi à prouver une restauration de sauvegarde."""
    cible = Path(cible).resolve(strict=True)
    anomalies, lus = [], {}
    retraits = _retraits_du_dossier(cible)
    bannies = {sha for r in retraits.values() for sha in r['sha256']}
    attendus = {'courant.json', 'retraits.json'}
    versions = _versions(cible)
    for nom, index in versions:
        attendus |= {f'versions/{nom}/index.json', f'versions/{nom}/CREDITS.md'}
        if index is None:
            anomalies.append(f'version incomplète, publication coupée : relancer publier ou supprimer versions/{nom}')
            continue
        credits = cible / 'versions' / nom / 'CREDITS.md'
        if not credits.is_file() or empreinte(credits) != index['credits']:
            anomalies.append(f'crédits absents ou altérés versions/{nom}/CREDITS.md')
        for r in index['resources']:
            for x in r['files']:
                if x['sha256'] not in bannies:
                    lus.setdefault((x['sha256'], x['bytes']), set()).add(x['name'])
    for (sha, taille), noms in lus.items():
        objet = cible / 'objets' / sha[:2] / sha
        attendus.add(f'objets/{sha[:2]}/{sha}')
        if not objet.is_file() or objet.stat().st_size != taille or empreinte(objet) != sha:
            anomalies.append(f'objet absent ou altéré {sha}')
            continue
        for nom in noms:
            try:
                controler_contenu(nom, objet.read_bytes())
            except Erreur as e:
                anomalies.append(str(e))
    courant = version_courante(cible)
    if courant not in {n for n, index in versions if index}:
        anomalies.append('courant.json désigne une version absente')

    def illisible(e):
        raise e
    for dossier, sous, fichiers in os.walk(cible, onerror=illisible):
        rel = Path(dossier).relative_to(cible)
        if rel == Path('.') and 'lost+found' in sous:
            sous.remove('lost+found')  # créé par Linux à la racine d'un disque dédié
        for nom in fichiers + [n for n in sous if (Path(dossier) / n).is_symlink()]:
            chemin = Path(dossier) / nom
            if chemin.is_symlink():
                anomalies.append(f'lien inattendu {(rel / nom).as_posix()}')
            elif (rel / nom).as_posix() not in attendus and nom.lower() not in BRUIT:
                anomalies.append(f'fichier inattendu {(rel / nom).as_posix()}')
    if anomalies:
        raise Erreur(f'dépôt partagé, anomalies trouvées : {len(anomalies)}\n' + '\n'.join(sorted(anomalies)))
    return len(versions), len(lus)


def _index(octets, version):
    if not re.fullmatch('[a-f0-9]{64}', str(version)) or hashlib.sha256(octets).hexdigest() != version:
        raise Erreur('index altéré ou version invalide')
    index = lire_json(octets)
    if not isinstance(index, dict) or index.get('schema') != 2:
        raise Erreur('schéma d’index non pris en charge')
    licences = {l['id']: l for l in index['licences']}
    for r in index['resources']:
        if r['files'] and not publiable(r, licences):
            raise Erreur(f'index invalide : {r["id"]} n’a pas le droit d’être partagée')
        for x in r['files']:
            chemin_relatif(x['name'])
            if not re.fullmatch('[a-f0-9]{64}', x['sha256']) or type(x['bytes']) is not int or not 0 < x['bytes'] <= MAX_FICHIER:
                raise Erreur('index invalide')
    return index


class Lecteur:
    """Accès en lecture seule, par HTTPS ou depuis un dossier. Tout ce qui est lu est vérifié."""

    def __init__(self, base, version=None):
        self.base = str(base)
        self.version = version or _version(self._lire('courant.json', 4096))
        if not re.fullmatch('[a-f0-9]{64}', str(self.version)):
            raise Erreur('version invalide')
        self.index = _index(self._lire(f'versions/{self.version}/index.json', MAX_INDEX), self.version)

    def _lire(self, rel, limite):
        if '://' in self.base:
            return telecharger_url(urljoin(self.base.rstrip('/') + '/', rel), limite)
        chemin = Path(self.base) / rel
        if chemin.stat().st_size > limite:
            raise Erreur(f'taille dépassée {rel}')
        return chemin.read_bytes()

    def credit(self, r):
        """Crédit complet d'une ressource, à garder avec ses fichiers."""
        l = next(l for l in self.index['licences'] if l['id'] == r['license']['id'])
        return '\n'.join([r['license']['attribution'], '', f'Ressource : {r["name"]} ({r["id"]})',
                          f'Auteur : {r["author"]}', f'Source : {r["source"]}', f'Licence : {l["name"]}, {l["url"]}',
                          f'Page de licence lue : {r["license"]["proof"]}', '', 'Conditions :',
                          *(f'- {c}' for c in l['conditions']), '',
                          'Fichier produit par recuperer. À garder avec la ressource.', '']).encode()

    def recuperer(self, cle, dest):
        r = trouver(self.index['resources'], cle)
        # Relu à chaque demande : un retrait compte aussi pour une version figée.
        retrait = lire_retraits(self._lire('retraits.json', MAX_INDEX)).get(cle)
        if retrait:
            raise Erreur(f'{cle} : ressource retirée le {retrait["date"]}, {retrait["motif"]}')
        if not r['files']:
            raise Erreur(f'{cle} : fiche sans fichier publié')
        base = Path(dest) / composant(r['category']) / composant(cle)
        credit = self.credit(r)
        for x in r['files']:
            cible = base / chemin_relatif(x['name'])
            if cible.exists():
                if empreinte(cible) != x['sha256']:
                    raise Erreur(f'fichier local différent, conservé : {cible}')
                continue
            donnees = self._lire(f'objets/{x["sha256"][:2]}/{x["sha256"]}', x['bytes'])
            if len(donnees) != x['bytes'] or hashlib.sha256(donnees).hexdigest() != x['sha256']:
                raise Erreur(f'objet altéré {x["sha256"]}')
            controler_contenu(x['name'], donnees)
            cible.parent.mkdir(parents=True, exist_ok=True)
            ecrire_atomique(base / CREDIT, credit)  # avant le fichier : jamais de ressource sans son crédit
            ecrire_atomique(cible, donnees)
        ecrire_atomique(base / CREDIT, credit)
        return base


# --- Qualité ---------------------------------------------------------------------------------------
def bilan_qualite(regles, fiches, stock=None):
    racine = Path(stock).resolve(strict=True) if stock else None
    mesures = {}
    for f in fiches if racine else []:
        base = sans_lien(racine, dossier_stock(racine, f))
        if base.is_dir():
            mesures[f['id']] = qualite.mesuree(base)
    return [qualite.bilan(regles, f, mesures.get(f['id'])) for f in fiches]


def tableau_qualite(bilans, details):
    lignes = ['| Catégorie | Fiches | Conformes | Trop basses | Trop hautes | À mesurer | Sans cible |', '|---|---|---|---|---|---|---|']
    for c in CATEGORIES:
        siens = [b['verdict'] for b in bilans if b['categorie'] == c]
        if siens:
            lignes.append(f'| {qualite.FRANCAIS[c]} | {len(siens)} | ' + ' | '.join(str(siens.count(v)) for v in qualite.VERDICTS) + ' |')
    for b in details:
        taille = 'taille inconnue' if b['taille_k'] is None else f'{b["taille_k"]:g}K, lu dans {"les fichiers" if b["source"] == "fichiers" else "la fiche"}'
        but = f', cible {b["min_k"]}K à {b["max_k"]}K' if b['classe'] else ''
        lignes.append(f'{b["id"]} : {taille}{but}' + (f', existe en {b["disponible_k"]:g}K' if b['disponible_k'] else ''))
    return '\n'.join(lignes)


# --- Commandes -------------------------------------------------------------------------------------
def main(argv=None):
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, 'reconfigure'):
            flux.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='cmd', required=True)
    s.add_parser('valider', help='Contrôler le catalogue du dépôt')
    s.add_parser('credits', help='Régénérer CREDITS.md')
    c = s.add_parser('chercher', help='Trouver des fiches')
    c.add_argument('texte', nargs='*')
    for o in ('categorie', 'classe', 'licence', 'validation', 'integration'):
        c.add_argument('--' + o)
    c.add_argument('--depuis', default=os.environ.get(ADRESSE), help=f'Adresse HTTPS ou dossier de la bibliothèque publiée. Par défaut, {ADRESSE}, sinon les fiches du dépôt')
    c.add_argument('--json', action='store_true')
    c = s.add_parser('qualite', help='Comparer la taille des textures aux cibles du projet')
    c.add_argument('--stock', type=Path, help='Mesurer les fichiers de ce stock, au lieu de croire la fiche')
    c.add_argument('--verdict', choices=qualite.VERDICTS)
    c.add_argument('--json', action='store_true')
    c = s.add_parser('acquerir', help='Télécharger des ressources Poly Haven et écrire leurs reçus')
    c.add_argument('ids', nargs='+')
    c.add_argument('--stock', type=Path, required=True)
    c = s.add_parser('enregistrer', help='Écrire le reçu d’une ressource récupérée à la main')
    c.add_argument('id')
    c.add_argument('--stock', type=Path, required=True)
    c = s.add_parser('publier', help='Publier vers un dossier déjà monté')
    c.add_argument('--stock', type=Path, required=True)
    c.add_argument('--cible', type=Path, required=True)
    c.add_argument('--simulation', action='store_true')
    c.add_argument('--remplace', metavar='VERSION', help='Version active que cette publication remplace')
    c = s.add_parser('retirer', help='Retirer une ressource de toutes les versions publiées. Sans --appliquer, ne fait que lister')
    c.add_argument('id')
    c.add_argument('--cible', type=Path, required=True)
    c.add_argument('--motif', required=True)
    c.add_argument('--appliquer', action='store_true', help='Supprime les fichiers. Seule une sauvegarde permet de revenir')
    c = s.add_parser('verifier', help='Relire toute la bibliothèque publiée')
    c.add_argument('cible', type=Path)
    c = s.add_parser('recuperer', help='Copier une ressource publiée, empreintes vérifiées')
    c.add_argument('id')
    c.add_argument('--depuis', default=os.environ.get(ADRESSE), required=ADRESSE not in os.environ, help=f'Par défaut, la valeur de {ADRESSE}')
    c.add_argument('--dest', type=Path, required=True)
    c.add_argument('--version', help='Figer une version précise')
    o = p.parse_args(argv)
    try:
        if o.cmd == 'valider':
            erreurs = valider()
            if erreurs:
                print('\n'.join(erreurs), file=sys.stderr)
                return 1
            fiches = charger()[1]
            print(len(fiches), 'fiches valides,', sum(f['integration']['status'] == 'integre' for f in fiches), 'intégrées')
        elif o.cmd == 'credits':
            ecrire_atomique(DEPOT / 'assets/library/CREDITS.md', rendre_credits(*charger()).encode())
        elif o.cmd == 'chercher':
            fiches = Lecteur(o.depuis).index['resources'] if o.depuis else viser(regles_qualite(), charger()[1])
            trouvees = rechercher(fiches, ' '.join(o.texte), categorie=o.categorie, classe=o.classe, licence=o.licence,
                                  validation=o.validation, integration=o.integration)
            if o.json:
                print(json.dumps(trouvees, ensure_ascii=False, indent=1))
            else:
                for f in trouvees:
                    print(f'{f["id"]:34} {f["license"]["id"]:26} {f["validation"]["status"]:19} {f["name"]}')
        elif o.cmd == 'qualite':
            fiches = charger()[1]
            bilans = bilan_qualite(regles_qualite(), fiches, o.stock)
            choisis = [b for b in bilans if not o.verdict or b['verdict'] == o.verdict]
            print(json.dumps(choisis, ensure_ascii=False, indent=1) if o.json else tableau_qualite(bilans, choisis if o.verdict else []))
        elif o.cmd == 'acquerir':
            for cle in o.ids:
                print(acquerir(DEPOT, o.stock, cle))
        elif o.cmd == 'enregistrer':
            print(enregistrer(DEPOT, o.stock, o.id))
        elif o.cmd == 'publier':
            actuelle = version_courante(o.cible)
            if o.simulation:
                version, index, *_ = preparer(o.stock)
                perdues = pertes(o.cible, actuelle, index) if actuelle else []
                print('Nouvelle version :', version)
                print('Ressources retirées ou changées :', ', '.join(perdues) or 'aucune')
            else:
                print('Nouvelle version :', publier(o.stock, o.cible, remplace=o.remplace))
            print('Version remplacée :', actuelle or 'aucune')
        elif o.cmd == 'retirer':
            supprimees, gardees = retirer(o.cible, o.id, o.motif, simulation=not o.appliquer)
            print(len(supprimees), 'objets supprimés' if o.appliquer else 'objets à supprimer, rien n’a été fait')
            if gardees:
                print(len(gardees), 'objets gardés, utilisés par une autre ressource')
        elif o.cmd == 'verifier':
            print('%d versions, %d objets vérifiés' % verifier_depot(o.cible))
        else:
            print(Lecteur(o.depuis, o.version).recuperer(o.id, o.dest))
    except (Erreur, OSError, KeyError) as e:
        print(f'Refusé : {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
