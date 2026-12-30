"""Prépare les modèles d'un lot pour Unreal : acquisition et textures ici, géométrie dans Blender.

    python lot_modeles.py sources  lots/quai-01-modeles.json DOSSIER [Nom ...]
    blender --background --factory-startup --python-exit-code 1 --python lot_modeles_blender.py -- SPEC DOSSIER [Nom ...]
    python lot_modeles.py manifeste lots/quai-01-modeles.json DOSSIER
    python lot_modeles.py controler lots/quai-01-modeles.json DOSSIER

Chaque GLB contient un maillage SM_Quai_… et, pour les objets solides, ses collisions UCX_….
Les feuillages ont trois niveaux de détail : fichier principal, _LOD1 et _LOD2.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
from urllib.parse import quote

from PIL import Image, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aelyra_assets import Erreur, chemin_relatif, composant, ecrire_atomique, ecrire_json, empreinte, lire_json, telecharger_url  # noqa: E402
from lot_textures import UNREAL, enregistrer, etalonner  # noqa: E402

COTE = 2048
HOTES = {'dl.polyhaven.org', 'dl.polyhaven.com'}
MAX_CARTE = 48 << 20
TRIANGLES_MAX = {'opaque': 60000, 'feuillage': 16000}


def telecharger(base, x, lire):
    if type(x['size']) is not int or not 0 < x['size'] <= MAX_CARTE:
        raise Erreur('taille refusée')
    chemin = base / composant(x['url'].rsplit('/', 1)[1])
    donnees = chemin.read_bytes() if chemin.exists() else lire(x['url'], x['size'], HOTES)
    if len(donnees) != x['size'] or hashlib.md5(donnees, usedforsecurity=False).hexdigest() != x['md5']:
        raise Erreur(f'contenu inattendu pour {chemin.name}')
    if not chemin.exists():
        ecrire_atomique(chemin, donnees)
    return chemin, dict(url=x['url'], bytes=x['size'], sha256=hashlib.sha256(donnees).hexdigest())


def matieres(document, cle):
    """Suffixe de chaque matériau du glTF : '' pour un matériau unique, sinon barrel01, glass…"""
    suffixes = [m['name'].removeprefix(cle).strip('_') for m in document['materials']]
    if any(not re.fullmatch('[A-Za-z0-9]*', s) for s in suffixes) or len(set(suffixes)) != len(suffixes):
        raise Erreur(f'{cle} : matériaux inattendus {suffixes}')
    return suffixes


def carte(manifeste, suffixe, *noms):
    """Première carte disponible parmi les noms possibles, en 2K."""
    for nom in noms:
        x = manifeste.get(f'{suffixe}_{nom}' if suffixe else nom)
        if x and '2k' in x:
            return x['2k'].get('png' if nom.lower() in ('alpha', 'opacity') else 'jpg')
    return None


def sources(spec, dossier, noms=(), lire=telecharger_url):
    (dossier / 'textures-modeles').mkdir(parents=True, exist_ok=True)
    for nom in noms or spec['modeles']:
        r = spec['modeles'][nom]
        cle = composant(r['source'])
        base = dossier / 'sources' / cle
        base.mkdir(parents=True, exist_ok=True)
        fichier = base / 'polyhaven.json'
        if not fichier.exists():
            ecrire_atomique(fichier, lire('https://api.polyhaven.com/files/' + quote(cle), 4 << 20, {'api.polyhaven.com'}))
        manifeste = lire_json(fichier.read_bytes())
        entree = manifeste['gltf']['2k']['gltf']
        gltf, origine = telecharger(base, entree, lire)
        provenance = [origine]
        document = lire_json(gltf.read_bytes())
        tampons = [b['uri'] for b in document['buffers']]
        if len(tampons) != 1:
            raise Erreur(f'{nom} : plusieurs tampons')
        tampon, origine = telecharger(base, entree['include'][tampons[0]], lire)
        provenance.append(origine)
        document['buffers'][0]['uri'] = tampon.name
        suffixes, textures = matieres(document, cle), {}
        for suffixe in suffixes:
            prises = dict(Couleur=carte(manifeste, suffixe, 'Diffuse', 'diff'), Normale=carte(manifeste, suffixe, 'nor_dx'),
                          ORM=carte(manifeste, suffixe, 'arm'), Rugosite=carte(manifeste, suffixe, 'Rough', 'rough'),
                          Occlusion=carte(manifeste, suffixe, 'AO', 'ao'), Opacite=carte(manifeste, suffixe, 'Alpha', 'opacity'))
            if prises['ORM']:
                prises['Rugosite'] = prises['Occlusion'] = None
            images = {}
            for genre, x in prises.items():
                if x:
                    chemin, origine = telecharger(base, x, lire)
                    provenance.append(origine)
                    with Image.open(chemin) as image:
                        gris = genre in ('Rugosite', 'Occlusion', 'Opacite')
                        images[genre] = (image.getchannel(0) if len(image.getbands()) > 1 else image) if gris else image.convert('RGB')
                        images[genre].load()
            if 'ORM' not in images:
                rugosite = images.pop('Rugosite')
                images['ORM'] = Image.merge('RGB', (images.pop('Occlusion', None) or Image.new('L', rugosite.size, 255),
                                                    rugosite, Image.new('L', rugosite.size)))
            images['Couleur'] = etalonner(images['Couleur'], r['gain'], r['saturation'])
            opacite = images.pop('Opacite', None)
            if opacite:
                if opacite.mode != 'L':
                    opacite = opacite.convert('I').point(lambda v: v / 257).convert('L')
                images['Couleur'].putalpha(opacite)
            matiere = f'Quai_{nom}' + (f'_{suffixe}' if suffixe else '')
            textures[matiere] = {}
            for genre, image in images.items():
                if image.size != (COTE, COTE):
                    raise Erreur(f'{matiere} : taille {image.size}')
                chemin = dossier / 'textures-modeles' / f'T_{matiere}_{genre}.png'
                enregistrer(image, chemin)
                textures[matiere][genre] = dict(fichier=chemin.name, bytes=chemin.stat().st_size, sha256=empreinte(chemin),
                                                alpha=image.mode == 'RGBA', unreal=UNREAL[genre])
        # Blender ne reçoit que la géométrie et des noms de matériaux.
        for champ in ('images', 'textures', 'samplers', 'animations', 'cameras'):
            document.pop(champ, None)
        document['materials'] = [dict(name=f'M_{m}', doubleSided=r['genre'] == 'feuillage') for m in textures]
        document.pop('extensionsUsed', None)
        document.pop('extensionsRequired', None)
        ecrire_atomique(base / 'geometrie.gltf', json.dumps(document).encode())
        ecrire_atomique(base / 'recu.json', ecrire_json(dict(provenance=provenance, textures=textures)))
        print(nom, 'source prête', flush=True)


# --- Lecture et contrôle des GLB ---------------------------------------------------------------------
def lire_glb(octets):
    """Résumé d'un GLB : noms des maillages, triangles, matériaux et bornes en mètres (Y vers le haut)."""
    if len(octets) < 20:
        raise Erreur('GLB tronqué')
    magie, version, longueur = struct.unpack_from('<4sII', octets)
    taille, genre = struct.unpack_from('<I4s', octets, 12)
    if magie != b'glTF' or version != 2 or longueur != len(octets) or genre != b'JSON' or 20 + taille > longueur:
        raise Erreur('GLB invalide')
    d = lire_json(octets[20:20 + taille].rstrip(b' \0'))
    acces, resume = d.get('accessors', []), {}
    for noeud in d.get('nodes', []):
        if 'mesh' not in noeud:
            continue
        if any(k in noeud for k in ('matrix', 'rotation', 'scale', 'translation')):
            raise Erreur(f'{noeud.get("name")} : transformation non appliquée')
        triangles, bas, haut, noms, attributs = 0, [1e9] * 3, [-1e9] * 3, [], None
        for p in d['meshes'][noeud['mesh']]['primitives']:
            position = acces[p['attributes']['POSITION']]
            triangles += acces[p['indices']]['count'] // 3
            bas = [min(a, b) for a, b in zip(bas, position['min'])]
            haut = [max(a, b) for a, b in zip(haut, position['max'])]
            attributs = set(p['attributes']) if attributs is None else attributs & set(p['attributes'])
            if 'material' in p:
                noms.append(d['materials'][p['material']]['name'])
        resume[noeud['name']] = dict(triangles=triangles, bas=bas, haut=haut, matieres=noms, attributs=sorted(attributs or ()))
    if d.get('images'):
        raise Erreur('images incorporées : les textures doivent rester séparées')
    return resume


def manifeste(spec, dossier):
    bilan = dict(lot=spec['lot'], modeles={}, matieres={})
    for nom, r in spec['modeles'].items():
        recu = lire_json((dossier / 'sources' / r['source'] / 'recu.json').read_bytes())
        for matiere, cartes in recu['textures'].items():
            bilan['matieres'][f'M_{matiere}'] = dict(
                textures=cartes, deux_faces=r['genre'] == 'feuillage',
                fusion='masquée' if r['genre'] == 'feuillage' else 'translucide' if matiere.endswith('_glass') else 'opaque',
                eclairage='Two Sided Foliage' if r['genre'] == 'feuillage' else 'Default Lit',
                adaptations=dict(gain=r['gain'], saturation=r['saturation']))
        for chemin in sorted((dossier / 'modeles').glob(f'SM_Quai_{nom}_*.glb')):
            contenu = lire_glb(chemin.read_bytes())
            principal = contenu.get(chemin.stem)
            if principal is None:
                raise Erreur(f'{chemin.name} : maillage absent')
            x = [round(h - b, 3) for b, h in zip(principal['bas'], principal['haut'])]
            bilan['modeles'][chemin.stem] = dict(
                usage=r['usage'], genre=r['genre'], bytes=chemin.stat().st_size, sha256=empreinte(chemin),
                triangles=principal['triangles'], taille_m=dict(largeur=x[0], hauteur=x[1], profondeur=x[2]),
                collisions=sorted(n for n in contenu if n.startswith('UCX_')), matieres=principal['matieres'],
                nanite=r['genre'] == 'opaque', licence='CC0-1.0', source=r.get('page', 'https://polyhaven.com/a/' + r['source']),
                provenance=recu['provenance'])
    ecrire_atomique(dossier / 'modeles.json', ecrire_json(bilan))
    return bilan


def controler(spec, dossier):
    erreurs = []
    bilan = lire_json((dossier / 'modeles.json').read_bytes())
    for nom, r in spec['modeles'].items():
        if not any(m.startswith(f'SM_Quai_{nom}_') for m in bilan['modeles']):
            erreurs.append(f'{nom} : aucun maillage')
    declares = set()
    for nom, m in bilan['modeles'].items():
        chemin = dossier / 'modeles' / chemin_relatif(nom + '.glb')
        declares.add(chemin.name)
        if not chemin.is_file() or empreinte(chemin) != m['sha256']:
            erreurs.append(f'{nom} : absent ou modifié')
            continue
        try:
            contenu = lire_glb(chemin.read_bytes())
        except Erreur as e:
            erreurs.append(f'{nom} : {e}')
            continue
        principal = contenu[nom]
        if not (4 if '_LOD' in nom else 12) <= principal['triangles'] <= TRIANGLES_MAX[m['genre']]:
            erreurs.append(f'{nom} : {principal["triangles"]} triangles')
        if not {'NORMAL', 'POSITION', 'TEXCOORD_0'} <= set(principal['attributs']):
            erreurs.append(f'{nom} : normales ou UV absentes')
        if any(x not in bilan['matieres'] for x in principal['matieres']) or not principal['matieres']:
            erreurs.append(f'{nom} : matériau inconnu')
        if abs(principal['bas'][1]) > 0.002 and m['genre'] == 'opaque':
            erreurs.append(f'{nom} : le pivot n’est pas au sol')
        if not 0.02 <= max(m['taille_m'].values()) <= 9:
            erreurs.append(f'{nom} : échelle douteuse {m["taille_m"]}')
        ucx = [n for n in contenu if n != nom]
        if any(not re.fullmatch(f'UCX_{nom}_[0-9]{{2}}', n) for n in ucx) or bool(ucx) != (m['genre'] == 'opaque'):
            erreurs.append(f'{nom} : collisions {ucx}')
        for n in ucx:
            c = contenu[n]
            if c['triangles'] > 120:
                erreurs.append(f'{n} : collision trop lourde')
        if ucx:
            for axe in range(3):
                bas = min(contenu[n]['bas'][axe] for n in ucx)
                haut = max(contenu[n]['haut'][axe] for n in ucx)
                ecart = max(abs(bas - principal['bas'][axe]), abs(haut - principal['haut'][axe]))
                if ecart > 0.03 + 0.08 * (principal['haut'][axe] - principal['bas'][axe]):
                    erreurs.append(f'{nom} : collision mal ajustée sur l’axe {axe} ({ecart:.3f} m)')
        niveau = re.fullmatch('(.+)_LOD([12])', nom)
        if niveau:
            precedent = niveau[1] if niveau[2] == '1' else niveau[1] + '_LOD1'
            if precedent not in bilan['modeles'] or bilan['modeles'][precedent]['triangles'] <= m['triangles']:
                erreurs.append(f'{nom} : niveau de détail incohérent')
        elif m['genre'] == 'feuillage' and nom + '_LOD2' not in bilan['modeles']:
            erreurs.append(f'{nom} : niveaux de détail absents')
    for nom, m in bilan['matieres'].items():
        if set(m['textures']) - {'Translucidite'} != {'Couleur', 'Normale', 'ORM'}:
            erreurs.append(f'{nom} : cartes {sorted(m["textures"])}')
        for f in m['textures'].values():
            chemin = dossier / 'textures-modeles' / chemin_relatif(f['fichier'])
            declares.add(chemin.name)
            if not chemin.is_file() or empreinte(chemin) != f['sha256']:
                erreurs.append(f'{f["fichier"]} : absent ou modifié')
        if m['fusion'] == 'masquée':
            chemin = dossier / 'textures-modeles' / m['textures']['Couleur']['fichier']
            with Image.open(chemin) as image:
                if image.mode != 'RGBA' or not 2 < ImageStat.Stat(image.getchannel('A')).mean[0] < 253:
                    erreurs.append(f'{nom} : découpe des feuilles absente')
    for sous in ('modeles', 'textures-modeles'):
        erreurs += [f'{p.name} : fichier non déclaré' for p in sorted((dossier / sous).iterdir()) if p.name not in declares]
    return erreurs


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=('sources', 'manifeste', 'controler'))
    p.add_argument('spec', type=Path)
    p.add_argument('dossier', type=Path)
    p.add_argument('noms', nargs='*')
    a = p.parse_args(argv)
    spec = lire_json(a.spec.read_bytes())
    try:
        if a.action == 'sources':
            sources(spec, a.dossier, a.noms)
            return 0
        if a.action == 'manifeste':
            print(len(manifeste(spec, a.dossier)['modeles']), 'maillages décrits')
            return 0
        erreurs = controler(spec, a.dossier)
    except Erreur as e:
        print('ÉCHEC', e, file=sys.stderr)
        return 1
    print('\n'.join(erreurs) or 'modèles conformes')
    return bool(erreurs)


if __name__ == '__main__':
    sys.exit(main())
