"""Prépare et contrôle les textures raccordables d'un lot pour Unreal.

    python lot_textures.py preparer lots/quai-01.json DOSSIER [Nom ...]
    python lot_textures.py controler lots/quai-01.json DOSSIER

Python 3.11 et Pillow. Les fichiers viennent de Poly Haven (CC0) ; taille et MD5 annoncés sont contrôlés.
Le dossier de sortie reste hors du dépôt. Chaque texture est traitée seule, pour ménager la mémoire.
"""
import argparse
from array import array
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import quote

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps, ImageStat

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aelyra_assets import Erreur, chemin_relatif, composant, ecrire_atomique, ecrire_json, empreinte, lire_json, telecharger_url  # noqa: E402

Image.MAX_IMAGE_PIXELS = 8192 * 8192
PIXELS = {'2k': 2048, '4k': 4096}
CARTES = {'Couleur': ('Diffuse', 'jpg'), 'Normale': ('nor_dx', 'jpg'), 'ORM': ('arm', 'jpg'), 'Hauteur': ('Displacement', 'png')}
UNREAL = {
    'Couleur': dict(srgb=True, compression='TC_Default', groupe='TEXTUREGROUP_World'),
    'Normale': dict(srgb=False, compression='TC_Normalmap', groupe='TEXTUREGROUP_WorldNormalMap', inverser_vert=False),
    'ORM': dict(srgb=False, compression='TC_Masks', groupe='TEXTUREGROUP_WorldSpecular', canaux='R occlusion, V rugosité, B métal'),
    'Hauteur': dict(srgb=False, compression='TC_Displacementmap', groupe='TEXTUREGROUP_World'),
}
RACCORD_MAX = 1.3
MAX_CARTE = 160 * 1024 * 1024


def source(dossier, cle, definition, carte, lire=telecharger_url):
    """Fichier d'origine, téléchargé une seule fois et contrôlé à chaque usage. Renvoie (chemin, provenance)."""
    base = dossier / 'sources' / composant(cle)
    base.mkdir(parents=True, exist_ok=True)
    manifeste = base / 'polyhaven.json'
    if not manifeste.exists():
        ecrire_atomique(manifeste, lire('https://api.polyhaven.com/files/' + quote(cle), 4 << 20, {'api.polyhaven.com'}))
    canal, extension = CARTES[carte]
    x = lire_json(manifeste.read_bytes())[canal][definition][extension]
    if type(x['size']) is not int or not 0 < x['size'] <= MAX_CARTE:
        raise Erreur(f'{cle} : taille refusée')
    chemin = base / chemin_relatif(x['url'].rsplit('/', 1)[1])
    donnees = chemin.read_bytes() if chemin.exists() else lire(x['url'], x['size'], {'dl.polyhaven.org', 'dl.polyhaven.com'})
    if len(donnees) != x['size'] or hashlib.md5(donnees, usedforsecurity=False).hexdigest() != x['md5']:
        raise Erreur(f'{cle} : contenu inattendu pour {chemin.name}')
    if not chemin.exists():
        ecrire_atomique(chemin, donnees)
    return chemin, dict(url=x['url'], bytes=x['size'], sha256=hashlib.sha256(donnees).hexdigest())


def etalonner(image, gain, saturation):
    """Accorde la teinte sans toucher au relief ni à la rugosité."""
    if saturation != 1:
        image = ImageEnhance.Color(image).enhance(saturation)
    return Image.merge('RGB', [c.point([min(255, round(v * g)) for v in range(256)]) for c, g in zip(image.split(), gain)])


def redresser(normale):
    """Retire l'inclinaison moyenne, qui assombrirait toute la surface d'un côté."""
    ecarts = [128 - m for m in ImageStat.Stat(normale).mean[:2]] + [0]
    return Image.merge('RGB', [c.point([min(255, max(0, round(v + e))) for v in range(256)])
                               for c, e in zip(normale.split(), ecarts)])


def flou_raccord(image, rayon):
    """Flou qui respecte le raccord : les bords voient le côté opposé."""
    l, h = image.size
    marge = rayon * 4
    grand = Image.new(image.mode, (l + 2 * marge, h + 2 * marge))
    for x in (marge - l, marge, marge + l):
        for y in (marge - h, marge, marge + h):
            grand.paste(image, (x, y))
    return grand.filter(ImageFilter.GaussianBlur(rayon)).crop((marge, marge, marge + l, marge + h))


def repeter(image, taille, fois):
    """Carreau répété un nombre entier de fois, pour que le résultat reste raccordable."""
    cote = taille // fois
    if cote * fois != taille:
        raise Erreur('la répétition doit diviser la taille')
    petit = image.resize((cote, cote), Image.Resampling.LANCZOS)
    grand = Image.new(image.mode, (taille, taille))
    for x in range(fois):
        for y in range(fois):
            grand.paste(petit, (x * cote, y * cote))
    return grand


def en_8_bits(hauteur):
    """Relief 16 bits ramené à 0..255 entre ses extrêmes."""
    if hauteur.mode == 'L':
        return hauteur
    bas, haut = hauteur.getextrema()
    ecart = max(1, haut - bas)
    return hauteur.convert('I').point(lambda v: v * (255 / ecart) - bas * 255 / ecart).convert('L')


def quantile(image, part):
    histogramme, cumul = image.histogram(), 0
    for valeur, nombre in enumerate(histogramme):
        cumul += nombre
        if cumul >= part * sum(histogramme):
            return valeur
    return 255


def masque_creux(hauteur, creux, etendue):
    """Blanc dans les joints, noir sur les parties hautes. « creux » donne deux quantiles du relief."""
    relief = en_8_bits(hauteur)
    bas, haut = quantile(relief, creux[0]), quantile(relief, creux[1])
    haut = max(haut, bas + 1)

    def pente(v):
        t = min(1, max(0, (haut - v) / (haut - bas)))
        return round(255 * t * t * (3 - 2 * t))
    net = relief.point([pente(v) for v in range(256)])
    return ImageChops.lighter(net, flou_raccord(net, etendue).point([min(255, round(v * 1.15)) for v in range(256)]))


def moussue(cartes, mousse, masque, r):
    """Ajoute terre et mousse dans les creux, assombrit et lustre le reste comme un sol humide."""
    taille = masque.width
    sombre = cartes['Couleur'].point([round(v * r['humidite']) for v in range(256)] * 3)
    pose = etalonner(repeter(mousse['Couleur'], taille, r['repetitions']), r['gain'], r['saturation'])
    couleur = Image.composite(pose, sombre, masque)
    normale = Image.composite(repeter(mousse['Normale'], taille, r['repetitions']), cartes['Normale'], masque)
    o, v, b = cartes['ORM'].split()
    v = Image.composite(Image.new('L', masque.size, 235), v.point([round(x * r['rugosite']) for x in range(256)]), masque)
    return dict(Couleur=couleur, Normale=normale, ORM=Image.merge('RGB', (o, v, b)))


def defaut_raccord(image):
    """Saut entre bords opposés, rapporté au plus fort saut entre deux lignes voisines de l'image.

    Au plus 1 : le raccord ne ressort pas plus qu'un joint ou qu'une rainure du motif.
    """
    if image.mode != 'RGB':
        image = en_8_bits(image).convert('RGB')
    l, h = image.size
    pire = 0
    for pas, forme in (((1, 0), (l, 1)), ((0, 1), (1, h))):
        sauts = ImageChops.difference(image, ImageChops.offset(image, *pas)).convert('L').convert('F')
        profil = array('f', sauts.resize(forme, Image.Resampling.BOX).tobytes())
        # Un saut moyen de moins de deux niveaux sur 255 ne se voit pas, même sur une neige très lisse.
        pire = max(pire, profil[0] / max(2.0, *profil[1:]))
    return round(pire, 2)


def raccorder(image, bande):
    """Fond chaque bord avec le bord opposé, sur quelques pixels. Les deux côtés finissent identiques."""
    l, h = image.size
    rampe = [round(127.5 * max(0, 1 - i / bande)) for i in range(max(l, h))]
    for retourner, forme in ((ImageOps.mirror, (l, 1)), (ImageOps.flip, (1, h))):
        n = max(forme)
        masque = Image.new('L', forme)
        masque.putdata([max(rampe[i], rampe[n - 1 - i]) for i in range(n)])
        image = Image.composite(retourner(image), image, masque.resize((l, h), Image.Resampling.NEAREST))
    return image


def enregistrer(image, chemin):
    provisoire = chemin.with_suffix('.part')
    image.save(provisoire, 'PNG', compress_level=6)
    provisoire.replace(chemin)


def preparer(spec, dossier, noms=(), lire=telecharger_url):
    sortie = dossier / 'textures'
    sortie.mkdir(parents=True, exist_ok=True)
    manifeste = dossier / 'textures.json'
    bilan = lire_json(manifeste.read_bytes()) if manifeste.exists() else dict(lot=spec['lot'], textures={})
    for nom in noms or spec['textures']:
        r = spec['textures'][nom]
        taille, provenance, cartes = PIXELS[r['definition']], [], {}
        for carte in CARTES:
            chemin, origine = source(dossier, r['source'], r['definition'], carte, lire)
            provenance.append(origine)
            with Image.open(chemin) as image:
                image.load()
                if carte != 'Hauteur':
                    image = image.convert('RGB')
                elif len(image.getbands()) > 1:  # certains reliefs sont livrés en gris codé sur trois canaux
                    image = image.getchannel(0)
                # Les tissus Poly Haven ne font pas exactement une puissance de deux.
                cartes[carte] = image if image.size == (taille, taille) else image.resize((taille, taille), Image.Resampling.LANCZOS)
        if any(c.size != (taille, taille) for c in cartes.values()):
            raise Erreur(f'{nom} : taille inattendue')
        cartes['Couleur'] = etalonner(cartes['Couleur'], r['gain'], r['saturation'])
        if r.get('redresser'):
            cartes['Normale'] = redresser(cartes['Normale'])
        if 'mousse' in r:
            mousse = {}
            for carte in ('Couleur', 'Normale'):
                chemin, origine = source(dossier, r['mousse']['source'], '2k', carte, lire)
                provenance.append(origine)
                with Image.open(chemin) as image:
                    mousse[carte] = image.convert('RGB')
            masque = masque_creux(cartes['Hauteur'], r['mousse']['creux'], r['mousse']['etendue_px'])
            cartes.update(moussue(cartes, mousse, masque, r['mousse']))
        fichiers, repris = {}, []
        for carte, image in cartes.items():
            if image.mode == 'RGB' and defaut_raccord(image) > RACCORD_MAX:
                image = raccorder(image, taille // 256)
                repris.append(carte)
            chemin = sortie / f'T_Quai_{nom}_{carte}.png'
            enregistrer(image, chemin)
            fichiers[carte] = dict(fichier=chemin.name, bytes=chemin.stat().st_size, sha256=empreinte(chemin), pixels=taille,
                                   unreal=UNREAL[carte])
        sources = [r['source']] + ([r['mousse']['source']] if 'mousse' in r else [])
        bilan['textures'][nom] = dict(
            usage=r['usage'], carreau_m=r['carreau_m'], relief_conseille_m=r['relief_conseille_m'], fichiers=fichiers,
            licence='CC0-1.0', sources=['https://polyhaven.com/a/' + s for s in sources], provenance=provenance,
            adaptations=dict(gain=r['gain'], saturation=r['saturation'], mousse=r.get('mousse'),
                             normale_redressee=bool(r.get('redresser')), raccords_repris=repris))
        apercu(cartes, dossier / 'apercus' / f'{nom}.jpg')
        ecrire_atomique(manifeste, ecrire_json(bilan))
        print(nom, 'prête', flush=True)
        del cartes


def apercu(cartes, chemin, cote=512):
    """Vue de contrôle, éclairée de biais, sur deux carreaux de large. Ce n'est pas un rendu Unreal."""
    couleur, normale, orm = (cartes[c].resize((cote, cote), Image.Resampling.LANCZOS) for c in ('Couleur', 'Normale', 'ORM'))
    # n = 2c/255 - 1 ; lumière venant du haut à gauche, axe vert vers le bas comme en DirectX.
    lx, ly, lz = -0.45, -0.45, 0.77
    lumiere = normale.convert('L', (2 * lx * .8, 2 * ly * .8, 2 * lz * .8, -255 * .8 * (lx + ly + lz) + 40))
    lumiere = ImageChops.multiply(lumiere, orm.getchannel(0))
    image = ImageChops.multiply(couleur, Image.merge('RGB', [lumiere] * 3))
    image = ImageEnhance.Brightness(image).enhance(1.35)
    grand = Image.new('RGB', (cote * 2, cote * 2))
    for x in (0, cote):
        for y in (0, cote):
            grand.paste(image, (x, y))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    grand.save(chemin, quality=88)


def controler(spec, dossier):
    """Renvoie les anomalies du lot livré. Liste vide si tout est conforme."""
    erreurs, vus = [], set()
    bilan = lire_json((dossier / 'textures.json').read_bytes())['textures']
    for nom in sorted(set(spec['textures']) ^ set(bilan)):
        erreurs.append(f'{nom} : absente du lot ou inconnue')
    for nom, t in bilan.items():
        if nom not in spec['textures']:
            continue
        for carte, f in t['fichiers'].items():
            chemin = dossier / 'textures' / chemin_relatif(f['fichier'])
            vus.add(chemin.name)
            if not chemin.is_file() or empreinte(chemin) != f['sha256']:
                erreurs.append(f'{f["fichier"]} : absent ou modifié')
                continue
            with Image.open(chemin) as image:
                image.load()
                attendu = PIXELS[spec['textures'][nom]['definition']]
                if image.size != (attendu, attendu) or (image.mode == 'RGB') != (carte != 'Hauteur'):
                    erreurs.append(f'{f["fichier"]} : format {image.size} {image.mode}')
                    continue
                raccord = defaut_raccord(image)
                if raccord > RACCORD_MAX:
                    erreurs.append(f'{f["fichier"]} : raccord visible ({raccord})')
                if carte == 'Normale':
                    x, y, z = ImageStat.Stat(image.resize((256, 256))).mean
                    if abs(x - 128) > 12 or abs(y - 128) > 12 or z < 170:
                        erreurs.append(f'{f["fichier"]} : normale anormale {x:.0f} {y:.0f} {z:.0f}')
                if carte == 'ORM' and ImageStat.Stat(image.getchannel(2)).mean[0] > 8:
                    erreurs.append(f'{f["fichier"]} : métal inattendu')
    en_trop = {p.name for p in (dossier / 'textures').iterdir()} - vus
    erreurs += [f'{n} : fichier non déclaré' for n in sorted(en_trop)]
    return erreurs


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=('preparer', 'controler'))
    p.add_argument('spec', type=Path)
    p.add_argument('dossier', type=Path)
    p.add_argument('noms', nargs='*')
    a = p.parse_args(argv)
    spec = lire_json(a.spec.read_bytes())
    try:
        if a.action == 'preparer':
            preparer(spec, a.dossier, a.noms)
            return 0
        erreurs = controler(spec, a.dossier)
    except Erreur as e:
        print('ÉCHEC', e, file=sys.stderr)
        return 1
    print('\n'.join(erreurs) or f'{len(spec["textures"])} textures conformes')
    return bool(erreurs)


if __name__ == '__main__':
    sys.exit(main())
