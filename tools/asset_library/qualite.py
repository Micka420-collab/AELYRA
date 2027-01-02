"""Classes de qualité de l'Asset Library : quelle taille de texture vise chaque ressource, et ce qu'elle a vraiment.

Les cibles viennent de Micka et vivent dans assets/library/qualite.json. Une famille sans cible le dit : rien n'est inventé.
"""
from __future__ import annotations

from pathlib import Path
import re

# Noms français des catégories, acceptés partout où l'outil attend une catégorie.
FRANCAIS = {
    'Textures & Materials': 'Textures et matériaux',
    'Characters & NPCs': 'Personnages et PNJ',
    'Animals & Creatures': 'Animaux et créatures',
    'Weapons & Armor': 'Armes et armures',
    'Buildings & Architecture': 'Bâtiments',
    'Housing & Furniture': 'Mobilier et décorations',
    'Nature & Vegetation': 'Nature et végétation',
    'Animations': 'Animations',
    'Magic & VFX': 'Magie et effets visuels',
    'Audio & Music': 'Audio et musique',
    'Licenses & Credits': 'Licences et crédits',
    'Plugins & Tools': 'Plugins et outils',
}
IMAGES = {'.png', '.jpg', '.jpeg', '.tga', '.exr', '.hdr'}
VERDICTS = ('conforme', 'trop_basse', 'trop_haute', 'a_mesurer', 'sans_cible')


def controler_regles(regles, categories, ids):
    """Anomalies de qualite.json, en clair."""
    if not isinstance(regles, dict) or set(regles) != {'classes', 'categories', 'ressources'} or not all(isinstance(v, dict) for v in regles.values()):
        return ['qualite.json : classes, categories et ressources attendues']
    e = []
    for cle, c in regles['classes'].items():
        if (not isinstance(c, dict) or set(c) != {'nom', 'min_k', 'max_k'} or not isinstance(c['nom'], str)
                or type(c['min_k']) is not int or type(c['max_k']) is not int or not 1 <= c['min_k'] <= c['max_k'] <= 16):
            e.append(f'qualite.json : classe {cle} mal formée')
    for bloc, permis in (('categories', categories), ('ressources', ids)):
        for cle, classe in regles[bloc].items():
            if cle not in permis:
                e.append(f'qualite.json : {cle} inconnu dans {bloc}')
            if classe is not None and (not isinstance(classe, str) or classe not in regles['classes']):
                e.append(f'qualite.json : classe inconnue pour {cle}')
    return e


def cible(regles, fiche):
    """{classe, nom, min_k, max_k} ou None quand aucune cible n'a été fixée."""
    classe = regles['ressources'].get(fiche['id'], regles['categories'].get(fiche['category']))
    return dict(classe=classe, **regles['classes'][classe]) if classe else None


def _en_k(pixels):
    return round(pixels / 1024, 2)


def annoncee(texte):
    """(taille retenue, plus grande disponible) en K, lues dans le champ « resolution ». None si rien n'est lisible."""
    retenue, disponible = None, None
    for part in re.split(r',(?!\d)', texte or ''):
        if re.search(r'\b(?:kHz|bits)\b', part):
            continue
        tailles = [float(n) for n in re.findall(r'\b(\d{1,2})K\b', part)] + [_en_k(int(n)) for n in re.findall(r'\b(\d{3,5})\b(?=\s*(?:×|px|$))', part)]
        if not tailles:
            continue
        if 'disponible' in part:
            disponible = max(tailles)
        else:
            retenue = max(tailles + ([retenue] if retenue else []))
    return retenue, disponible


def dimensions(nom, d):
    """(largeur, hauteur) lues dans l'en-tête du fichier, sans décoder l'image. None si l'en-tête ne les donne pas."""
    ext, gros, petit = Path(nom).suffix.lower(), (lambda i, n: int.from_bytes(d[i:i + n], 'big')), (lambda i, n: int.from_bytes(d[i:i + n], 'little'))
    if ext == '.png' and d[:8] == b'\x89PNG\r\n\x1a\n' and d[12:16] == b'IHDR':
        taille = gros(16, 4), gros(20, 4)
    elif ext in ('.jpg', '.jpeg') and d[:2] == b'\xff\xd8':
        i, taille = 2, None
        while i + 9 <= len(d) and d[i] == 0xff:
            marque = d[i + 1]
            if marque == 0xff:  # octet de remplissage permis
                i += 1
                continue
            if 0xc0 <= marque <= 0xcf and marque not in (0xc4, 0xc8, 0xcc):
                taille = gros(i + 7, 2), gros(i + 5, 2)
                break
            i += 2 + gros(i + 2, 2)
    elif ext == '.tga' and len(d) >= 18:
        taille = petit(12, 2), petit(14, 2)
    elif ext == '.exr' and d[:4] == b'\x76\x2f\x31\x01':
        i = d.find(b'dataWindow\0box2i\0\x10\0\0\0', 0, 1 << 16)
        x0, y0, x1, y1 = (int.from_bytes(d[i + 21 + 4 * j:i + 25 + 4 * j], 'little', signed=True) for j in range(4)) if i > 0 else (0, 0, -1, -1)
        taille = x1 - x0 + 1, y1 - y0 + 1
    elif ext == '.hdr':
        m = re.search(rb'\n[-+]Y (\d{1,6}) [-+]X (\d{1,6})\n', d[:1 << 16])
        taille = (int(m[2]), int(m[1])) if m else None
    else:
        taille = None
    return taille if taille and min(taille) > 0 else None


def _debut(fichier, taille=1 << 20):
    """Le début suffit : la taille est dans l'en-tête, même derrière un gros profil de couleurs JPEG."""
    with fichier.open('rb') as f:
        return f.read(taille)


def mesuree(dossier):
    """Plus grand côté, en K, des images d'un dossier du stock. None s'il n'y en a pas."""
    cotes = [max(t) for f in Path(dossier).rglob('*') if f.is_file() and not f.is_symlink() and f.suffix.lower() in IMAGES
             and (t := dimensions(f.name, _debut(f)))]
    return _en_k(max(cotes)) if cotes else None


def bilan(regles, fiche, mesure=None):
    """Compare la ressource à sa cible. Une mesure sur les fichiers l'emporte sur ce que la fiche annonce."""
    but = cible(regles, fiche)
    retenue, disponible = annoncee(fiche['resolution'])
    a = mesure if mesure is not None else retenue
    if but is None:
        verdict = 'sans_cible'
    elif a is None:
        verdict = 'a_mesurer'
    else:
        verdict = 'trop_basse' if a < but['min_k'] else 'trop_haute' if a > but['max_k'] else 'conforme'
    return dict(id=fiche['id'], categorie=fiche['category'], classe=but and but['classe'], min_k=but and but['min_k'], max_k=but and but['max_k'],
                taille_k=a, source='fichiers' if mesure is not None else 'fiche' if a is not None else None, disponible_k=disponible, verdict=verdict,
                rattrapable=verdict == 'trop_basse' and (disponible or 0) >= but['min_k'])
