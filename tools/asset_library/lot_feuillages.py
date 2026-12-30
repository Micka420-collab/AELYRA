"""Planches de feuillage 2K à partir de feuilles numérisées ambientCG (CC0).

    python lot_feuillages.py sources SPEC DOSSIER [Nom ...]    archive vérifiée, feuilles repérées et teintées
    blender … --python lot_feuillages_blender.py -- cuire    SPEC DOSSIER [Nom ...]
    python lot_feuillages.py finir   SPEC DOSSIER [Nom ...]    couleur + opacité, normale DirectX, ORM, translucidité
    blender … --python lot_feuillages_blender.py -- rameaux  SPEC DOSSIER [Nom ...]
    python lot_modeles.py manifeste|controler SPEC DOSSIER
"""
import argparse
import hashlib
import io
from pathlib import Path
import sys
import zipfile

from PIL import Image, ImageChops, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from aelyra_assets import Erreur, composant, ecrire_atomique, ecrire_json, empreinte, lire_json, telecharger_url  # noqa: E402
from lot_textures import UNREAL, enregistrer, etalonner  # noqa: E402

HOTES = {'ambientcg.com', 'acg-download.struffelproductions.com'}
CARTES = ('Color', 'NormalGL', 'Roughness', 'Opacity')
MAX_CARTE = 64 << 20


def extraire(donnees, cle):
    """Lit seulement les quatre cartes attendues, sans jamais écrire l'archive sur le disque."""
    with zipfile.ZipFile(io.BytesIO(donnees)) as z:
        sortie = {}
        for carte in CARTES:
            info = z.getinfo(f'{cle}_2K-PNG_{carte}.png')
            if info.file_size > MAX_CARTE:
                raise Erreur(f'{info.filename} : trop gros')
            image = Image.open(io.BytesIO(z.read(info)))
            image.load()
            sortie[carte] = image.convert('RGB' if carte in ('Color', 'NormalGL') else 'L')
        return sortie


def boites(opacite, marge=6):
    """Neuf feuilles rangées en trois lignes de trois : le rectangle utile de chacune, en pixels."""
    pas, sortie = opacite.width / 3, []
    for y in range(3):
        for x in range(3):
            case = tuple(round(v * pas) for v in (x, y, x + 1, y + 1))
            boite = opacite.crop(case).point(lambda v: 255 * (v > 127)).getbbox()
            if boite is None or min(boite[2] - boite[0], boite[3] - boite[1]) < 40:
                raise Erreur('feuille introuvable')
            sortie.append([max(0, case[0] + boite[0] - marge), max(0, case[1] + boite[1] - marge),
                           min(opacite.width, case[0] + boite[2] + marge), min(opacite.height, case[1] + boite[3] + marge)])
    return sortie


def teinter(couleur, masque, teinte):
    """Reporte les nervures et les taches d'origine sur un dégradé sombre, moyen, clair."""
    lumiere = couleur.convert('L')
    histogramme, vus, bas, haut = lumiere.histogram(masque), 0, 0, 255
    total = sum(histogramme)
    for v, n in enumerate(histogramme):
        if vus <= total * 0.03:
            bas = v
        if vus <= total * 0.97:
            haut = v
        vus += n
    lumiere = lumiere.point(lambda v: max(0, min(255, round((v - bas) * 255 / max(1, haut - bas)))))
    # Les zones encore vertes tirent vers le sombre, les zones déjà rousses vers le clair.
    r, g, _ = couleur.split()
    rousseur = ImageChops.subtract(r, g).point(lambda v: min(255, v * 2))
    mesure = Image.blend(lumiere, rousseur, 0.35)
    sombre, moyen, clair = teinte
    tables = [[round(s + (m - s) * v / 128) if v < 128 else round(m + (c - m) * (v - 128) / 127) for v in range(256)]
              for s, m, c in zip(sombre, moyen, clair)]
    return Image.blend(Image.merge('RGB', [mesure.point(t) for t in tables]), couleur, 0.08)


def etendre(image, alpha):
    """Prolonge les couleurs sous les zones transparentes, pour éviter les liserés dans les mipmaps."""
    etages = [Image.merge('RGBA', (*image.split(), alpha))]
    while etages[-1].width > 1:
        etages.append(etages[-1].resize((etages[-1].width // 2,) * 2, Image.Resampling.BOX))
    # Le dernier étage, un seul pixel, est la teinte moyenne des feuilles.
    fond = etages[-1].convert('RGB')
    for etage in reversed(etages[:-1]):
        fond = fond.resize(etage.size, Image.Resampling.BILINEAR)
        fond.paste(etage.convert('RGB'), mask=etage.getchannel('A').point(lambda v: 255 * (v > 8)))
    return fond


def sources(spec, dossier, noms=(), lire=telecharger_url):
    for nom in noms or spec['modeles']:
        r = spec['modeles'][nom]
        cle = composant(r['source'])
        base = dossier / 'sources' / cle
        base.mkdir(parents=True, exist_ok=True)
        archive = base / f'{cle}_2K-PNG.zip'
        url = f'https://ambientcg.com/get?file={archive.name}'
        donnees = archive.read_bytes() if archive.exists() else lire(url, r['zip']['bytes'], HOTES)
        if len(donnees) != r['zip']['bytes'] or hashlib.sha256(donnees).hexdigest() != r['zip']['sha256']:
            raise Erreur(f'contenu inattendu pour {archive.name}')
        if not archive.exists():
            ecrire_atomique(archive, donnees)
        cartes = extraire(donnees, cle)
        couleur = etalonner(cartes['Color'], r['gain'], r['saturation'])
        if r['teinte']:
            couleur = teinter(couleur, cartes['Opacity'].point(lambda v: 255 * (v > 127)), r['teinte'])
        enregistrer(Image.merge('RGBA', (*couleur.split(), cartes['Opacity'])), base / 'feuilles_couleur.png')
        enregistrer(cartes['NormalGL'], base / 'feuilles_normale.png')
        enregistrer(cartes['Roughness'], base / 'feuilles_rugosite.png')
        ecrire_atomique(base / 'feuilles.json', ecrire_json(dict(cote=couleur.width, boites=boites(cartes['Opacity']))))
        ecrire_atomique(base / 'origine.json', ecrire_json([dict(url=url, **r['zip'])]))
        print(nom, 'feuilles prêtes', flush=True)


def finir(spec, dossier, noms=()):
    sortie = dossier / 'textures-modeles'
    sortie.mkdir(exist_ok=True)
    for nom in noms or spec['modeles']:
        base = dossier / 'sources' / spec['modeles'][nom]['source']
        cuite = {k: Image.open(base / f'cuite_{k}.png') for k in ('couleur', 'normale', 'orm')}
        alpha = cuite['couleur'].getchannel('A')
        if any(i.mode != 'RGBA' or i.size != (spec['cote'],) * 2 for i in cuite.values()):
            raise Erreur(f'{nom} : planche cuite inattendue')
        couleur = etendre(cuite['couleur'].convert('RGB'), alpha)
        r, v, b = etendre(cuite['normale'].convert('RGB'), alpha).split()
        occlusion, rugosite, feuille = etendre(cuite['orm'].convert('RGB'), alpha).split()
        zero = Image.new('L', alpha.size)
        # La lumière traverse les feuilles, pas le bois, et moins là où elles se superposent.
        passe = ImageChops.multiply(feuille, occlusion.point(lambda x: 90 + x * 165 // 255))
        claire = ImageOps.autocontrast(couleur.convert('L'), cutoff=1).point(lambda x: 150 + x * 105 // 255)
        vive = etalonner(couleur, (1.35, 1.35, 1.1), 1.15)
        images = dict(Couleur=Image.merge('RGBA', (*couleur.split(), alpha)), Normale=Image.merge('RGB', (r, ImageOps.invert(v), b)),
                      ORM=Image.merge('RGB', (occlusion, rugosite, zero)),
                      Translucidite=Image.composite(vive, Image.new('RGB', vive.size), ImageChops.multiply(passe, claire)))
        textures = {}
        for genre, image in images.items():
            chemin = sortie / f'T_Quai_{nom}_{genre}.png'
            enregistrer(image, chemin)
            reglages = dict(UNREAL.get(genre, dict(srgb=True, compression='TC_Default', groupe='TEXTUREGROUP_World')))
            if genre == 'Couleur':
                reglages['couverture_alpha_mipmaps'] = 0.33
            textures[genre] = dict(fichier=chemin.name, bytes=chemin.stat().st_size, sha256=empreinte(chemin),
                                   alpha=image.mode == 'RGBA', unreal=reglages)
        ecrire_atomique(base / 'recu.json', ecrire_json(dict(provenance=lire_json((base / 'origine.json').read_bytes()),
                                                             textures={f'Quai_{nom}': textures})))
        print(nom, 'planche finie', flush=True)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('action', choices=('sources', 'finir'))
    p.add_argument('spec', type=Path)
    p.add_argument('dossier', type=Path)
    p.add_argument('noms', nargs='*')
    a = p.parse_args(argv)
    try:
        (sources if a.action == 'sources' else finir)(lire_json(a.spec.read_bytes()), a.dossier, a.noms)
    except (Erreur, KeyError, zipfile.BadZipFile) as e:
        print('ÉCHEC', e, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
