"""AELYRA Asset Library : contrôle, recherche, acquisition, publication et lecture vérifiée.

Bibliothèque standard uniquement, Python 3.11 ou supérieur. Aucune commande ne se connecte à
Proxmox : `publier` écrit dans un dossier déjà monté, `recuperer` lit une adresse HTTPS ou un dossier.
"""
from __future__ import annotations

import argparse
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
from urllib.parse import quote, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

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
                  'conditions', 'checked_at', 'basis'}
SEUIL_TRIANGLES = 30_000
# Formats de données. Archives, .blend et binaires du moteur peuvent embarquer du code ou masquer leur contenu.
EXTENSIONS = {'.gltf', '.bin', '.glb', '.fbx', '.obj', '.mtl', '.png', '.jpg', '.jpeg', '.tga', '.exr', '.hdr',
              '.wav', '.ogg', '.mp3', '.flac', '.txt'}
MAX_FICHIER = 128 * 1024**2
MAX_RESSOURCE = 512 * 1024**2
MAX_INDEX = 32 * 1024**2
RESERVES = {'con', 'prn', 'aux', 'nul', *(f'com{i}' for i in range(1, 10)), *(f'lpt{i}' for i in range(1, 10))}
# Le dépôt est public : aucune adresse privée ni chemin personnel dans les fiches.
PRIVE = re.compile(r'(?i)[a-z]:[\\/]users|/home/|/users/|\\\\[\w.-]+\\|\.ts\.net|'
                   r'\b(?:10\.\d+|192\.168|172\.(?:1[6-9]|2\d|3[01])|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7]))\.\d+\.\d+\b')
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
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise Erreur(f'JSON illisible : {e}') from e


def ecrire_json(valeur):
    return (json.dumps(valeur, ensure_ascii=False, indent=1) + '\n').encode()


def empreinte(chemin):
    with chemin.open('rb') as flux:
        return hashlib.file_digest(flux, 'sha256').hexdigest()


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
        u = urlsplit(url)
        return u.scheme == 'https' and bool(u.hostname) and not (u.username or u.password or u.port)
    except ValueError:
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
        if not isinstance(f[champ], str) or not f[champ].strip():
            e.append(f'{champ} vide')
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

    lic, droits = f['license'], licences.get(f['license']['id'])
    verifie = lic['verified'] is True
    if droits is None:
        e.append(f'licence absente du registre {lic["id"]!r}')
        droits = {}
    if verifie:
        if not date_passee(lic['verified_at']) or not lien_https(lic['proof']):
            e.append('licence vérifiée sans date ni page lue')
        if droits.get('redistribution') == 'inconnue':
            e.append('licence vérifiée alors que ses droits sont inconnus')
    elif lic['verified'] is not False or lic['verified_at'] or lic['proof']:
        e.append('licence non vérifiée : date et preuve doivent rester vides')
    if not lic['attribution']:
        e.append('mention de crédit vide')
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
    if PRIVE.search(json.dumps(f, ensure_ascii=False).replace('\\\\', '\\')):
        e.append('adresse privée ou chemin personnel dans un dépôt public')
    return e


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
        lire_recus(depot, licences, fiches)
    except (Erreur, KeyError, TypeError) as e:
        erreurs.append(f'reçus : {e}')
    credits = racine / 'CREDITS.md'
    if not credits.is_file() or credits.read_text(encoding='utf-8') != rendre_credits(licences, fiches):
        erreurs.append('CREDITS.md périmé : lancer la commande credits')
    for chemin in racine.rglob('*'):
        if chemin.is_file() and chemin.suffix not in ('.json', '.md'):
            erreurs.append(f'binaire hors de propos dans le dépôt {chemin.relative_to(depot)}')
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
    def plat(v):
        return ''.join(c for c in unicodedata.normalize('NFKD', str(v)) if not unicodedata.combining(c)).lower()
    mots = plat(texte).split()
    lus = {'categorie': lambda f: (f['category'], CATEGORIES[f['category']]), 'licence': lambda f: (f['license']['id'],),
           'validation': lambda f: (f['validation']['status'],), 'integration': lambda f: (f['integration']['status'],)}
    return [f for f in fiches
            if all(not v or v in lus[k](f) for k, v in filtres.items())
            and all(m in plat(' '.join(str(f[c]) for c in ('id', 'name', 'category', 'author', 'use', 'notes'))) for m in mots)]


# --- Reçus -----------------------------------------------------------------------------------------
def publiable(fiche, licences):
    l = licences[fiche['license']['id']]
    return (fiche['license']['verified'] is True and l['commercial_use'] is True and l['redistribution'] == 'libre'
            and not fiche['ai']['generated'] and fiche['validation']['status'] in AVEC_LICENCE)


def controler_recu(recu, par_id, licences):
    cle = recu['id']
    f = par_id.get(cle)
    if not f:
        raise Erreur(f'reçu sans fiche {cle}')
    if not publiable(f, licences):
        raise Erreur(f'{cle} : droits insuffisants pour un stockage partagé')
    if (recu['license'], recu['source'], recu['category']) != (f['license']['id'], f['source'], f['category']):
        raise Erreur(f'{cle} : reçu et fiche divergents')
    vus, total = set(), 0
    for x in recu['files']:
        rel = chemin_relatif(x['name'])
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
    recus = []
    ancien = racine / 'orea' / 'sources-quai.json'
    if ancien.is_file():
        recus += lire_json(ancien.read_bytes())
    for chemin in sorted((racine / 'recus').glob('*.json')):
        recu = lire_json(chemin.read_bytes())
        if recu['id'] != chemin.stem:
            raise Erreur(f'{chemin.name} : nom et identifiant différents')
        recus.append(recu)
    par_id = {f['id']: f for f in fiches}
    if len({r['id'].lower() for r in recus}) != len(recus):
        raise Erreur('deux reçus pour la même ressource')
    for recu in recus:
        controler_recu(recu, par_id, licences)
    return recus


def dossier_stock(stock, fiche):
    return Path(stock) / composant(fiche['category']) / composant(fiche['id'])


def ecrire_recu(depot, stock, fiche, licences, noms):
    base = dossier_stock(stock, fiche)
    recu = dict(id=fiche['id'], credit=fiche['license']['attribution'], license=fiche['license']['id'],
                source=fiche['source'], terms=fiche['license']['proof'], category=fiche['category'],
                files=[dict(name=n, bytes=(base / n).stat().st_size, sha256=empreinte(base / n)) for n in sorted(noms)])
    controler_recu(recu, {fiche['id']: fiche}, licences)
    cible = depot / 'assets/library/recus' / (fiche['id'] + '.json')
    if cible.exists() and lire_json(cible.read_bytes()) != recu:
        raise Erreur(f'{cible.name} existe avec un autre contenu : le retirer après revue')
    cible.parent.mkdir(exist_ok=True)
    ecrire_atomique(cible, ecrire_json(recu))
    return cible


def enregistrer(depot, stock, cle):
    """Reçu d'une ressource récupérée à la main et rangée dans <stock>/<catégorie>/<id>/."""
    licences, fiches = charger(depot)
    fiche = trouver(fiches, cle)
    if not publiable(fiche, licences):
        raise Erreur(f'{cle} : droits insuffisants pour un stockage partagé')
    base = dossier_stock(stock, fiche)
    noms = []
    for chemin in base.rglob('*'):
        if chemin.is_symlink():
            raise Erreur(f'lien symbolique refusé {chemin.name}')
        if chemin.is_file():
            noms.append(chemin_relatif(chemin.relative_to(base).as_posix()).as_posix())
    return ecrire_recu(depot, stock, fiche, licences, noms)


def trouver(fiches, cle):
    for f in fiches:
        if f['id'] == cle:
            return f
    raise Erreur(f'aucune fiche {cle!r}')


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
    licences, fiches = charger(depot)
    fiche = trouver(fiches, cle)
    if fiche['provider'] != 'Poly Haven':
        raise Erreur(f'{cle} : récupération manuelle, puis commande enregistrer')
    if not publiable(fiche, licences):
        raise Erreur(f'{cle} : droits insuffisants pour un stockage partagé')
    plan = plan_polyhaven(lire_json(lire('https://api.polyhaven.com/files/' + quote(cle), MAX_INDEX, {'api.polyhaven.com'})), fiche['category'])
    base = dossier_stock(stock, fiche)
    for nom, (url, taille, md5) in plan.items():
        cible = base / chemin_relatif(nom)
        donnees = (cible.read_bytes() if cible.exists()
                   else lire(url, taille, {'dl.polyhaven.org', 'dl.polyhaven.com'}))
        if len(donnees) != taille or hashlib.md5(donnees, usedforsecurity=False).hexdigest() != md5:
            raise Erreur(f'{cle} : contenu inattendu pour {nom}')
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


def publier(stock, cible, depot=DEPOT, simulation=False):
    """Publie objets, version immuable, puis pointeur. Un arrêt à tout moment laisse l'ancienne version lisible."""
    erreurs = valider(depot)
    if erreurs:
        raise Erreur('catalogue refusé :\n' + '\n'.join(erreurs))
    licences, fiches = charger(depot)
    recus = {r['id']: r for r in lire_recus(depot, licences, fiches)}
    cible = Path(cible).resolve(strict=True)
    if not cible.is_dir():
        raise Erreur(f'dossier attendu {cible}')
    racine_stock = Path(stock).resolve(strict=True)
    sources = {}
    for cle, recu in recus.items():
        base = dossier_stock(racine_stock, trouver(fiches, cle))
        for x in recu['files']:
            chemin = (base / chemin_relatif(x['name'])).resolve()
            if (not chemin.is_relative_to(racine_stock) or not chemin.is_file()
                    or chemin.stat().st_size != x['bytes'] or empreinte(chemin) != x['sha256']):
                raise Erreur(f'source absente ou altérée {cle}/{x["name"]}')
            sources[x['sha256']] = chemin
    index = ecrire_json(dict(schema=1, licences=list(licences.values()), resources=[
        dict(f, files=[{k: x[k] for k in ('name', 'bytes', 'sha256')} for x in recus.get(f['id'], {}).get('files', [])])
        for f in sorted(fiches, key=lambda f: f['id'])]))
    version = hashlib.sha256(index).hexdigest()
    if simulation:
        return version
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
    for nom, donnees in (('index.json', index), ('CREDITS.md', rendre_credits(licences, fiches).encode())):
        fichier = dossier / nom
        if not fichier.exists():
            ecrire_atomique(fichier, donnees)
        elif fichier.read_bytes() != donnees:
            raise Erreur(f'version altérée sur le stockage {version}/{nom}')
    ecrire_atomique(cible / 'courant.json', ecrire_json(dict(schema=1, version=version)))
    return version


def verifier_depot(cible):
    """Relit chaque version et chaque objet. Sert aussi à prouver une restauration de sauvegarde."""
    cible = Path(cible).resolve(strict=True)
    lus = set()
    versions = sorted((cible / 'versions').iterdir())
    for dossier in versions:
        for r in _index((dossier / 'index.json').read_bytes(), dossier.name)['resources']:
            lus |= {(x['sha256'], x['bytes']) for x in r['files']}
    for sha, taille in lus:
        objet = cible / 'objets' / sha[:2] / sha
        if not objet.is_file() or objet.stat().st_size != taille or empreinte(objet) != sha:
            raise Erreur(f'objet absent ou altéré {sha}')
    courant = lire_json((cible / 'courant.json').read_bytes())['version']
    if courant not in {v.name for v in versions}:
        raise Erreur('courant.json désigne une version absente')
    return len(versions), len(lus)


def _index(octets, version):
    if not re.fullmatch('[a-f0-9]{64}', str(version)) or hashlib.sha256(octets).hexdigest() != version:
        raise Erreur('index altéré ou version invalide')
    index = lire_json(octets)
    if index.get('schema') != 1:
        raise Erreur('schéma d’index non pris en charge')
    for r in index['resources']:
        for x in r['files']:
            chemin_relatif(x['name'])
            if not re.fullmatch('[a-f0-9]{64}', x['sha256']) or type(x['bytes']) is not int or not 0 < x['bytes'] <= MAX_FICHIER:
                raise Erreur('index invalide')
    return index


class Lecteur:
    """Accès en lecture seule, par HTTPS ou depuis un dossier. Tout ce qui est lu est vérifié."""

    def __init__(self, base, version=None):
        self.base = str(base)
        self.version = version or lire_json(self._lire('courant.json', 4096))['version']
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

    def recuperer(self, cle, dest):
        r = trouver(self.index['resources'], cle)
        if not r['files']:
            raise Erreur(f'{cle} : fiche sans fichier publié')
        base = Path(dest) / composant(r['category']) / composant(cle)
        for x in r['files']:
            cible = base / chemin_relatif(x['name'])
            if cible.exists():
                if empreinte(cible) != x['sha256']:
                    raise Erreur(f'fichier local différent, conservé : {cible}')
                continue
            donnees = self._lire(f'objets/{x["sha256"][:2]}/{x["sha256"]}', x['bytes'])
            if len(donnees) != x['bytes'] or hashlib.sha256(donnees).hexdigest() != x['sha256']:
                raise Erreur(f'objet altéré {x["sha256"]}')
            cible.parent.mkdir(parents=True, exist_ok=True)
            ecrire_atomique(cible, donnees)
        return base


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
    for o in ('categorie', 'licence', 'validation', 'integration'):
        c.add_argument('--' + o)
    c.add_argument('--depuis', help='Adresse HTTPS ou dossier de la bibliothèque publiée')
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
    c = s.add_parser('verifier', help='Relire toute la bibliothèque publiée')
    c.add_argument('cible', type=Path)
    c = s.add_parser('recuperer', help='Copier une ressource publiée, empreintes vérifiées')
    c.add_argument('id')
    c.add_argument('--depuis', required=True)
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
            fiches = Lecteur(o.depuis).index['resources'] if o.depuis else charger()[1]
            trouvees = rechercher(fiches, ' '.join(o.texte), categorie=o.categorie, licence=o.licence,
                                  validation=o.validation, integration=o.integration)
            if o.json:
                print(json.dumps(trouvees, ensure_ascii=False, indent=1))
            else:
                for f in trouvees:
                    print(f'{f["id"]:34} {f["license"]["id"]:26} {f["validation"]["status"]:19} {f["name"]}')
        elif o.cmd == 'acquerir':
            for cle in o.ids:
                print(acquerir(DEPOT, o.stock, cle))
        elif o.cmd == 'enregistrer':
            print(enregistrer(DEPOT, o.stock, o.id))
        elif o.cmd == 'publier':
            print(publier(o.stock, o.cible, simulation=o.simulation))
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
