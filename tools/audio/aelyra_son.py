"""L'outil de la musique d'AELYRA : relire les partitions, les rendre, les livrer au jeu, nommer ceux à qui l'on doit les sons.

    python tools/audio/aelyra_son.py liste
    python tools/audio/aelyra_son.py verifier
    python tools/audio/aelyra_son.py rendre heaume_rouge maillons_entree --vers DOSSIER
    python tools/audio/aelyra_son.py livrer arrivee choix haltes --vers DOSSIER
    python tools/audio/aelyra_son.py ranger --maitres DOSSIER DOSSIER --vers DOSSIER
    python tools/audio/aelyra_son.py midi le_serment --vers DOSSIER
    python tools/audio/aelyra_son.py tables
    python tools/audio/aelyra_son.py banques --archives DOSSIER

`liste`, `verifier`, `midi` et `tables` ne demandent aucun enregistrement. Rendre demande les banques d'instruments et les prises de son,
qui ne sont pas dans le dépôt : variables AELYRA_BANQUES, AELYRA_SONS et AELYRA_PRISES, voir docs/production/MUSIQUE.md.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys
import time

if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from audio import droits  # noqa: E402
from audio.repertoire import Piece, pieces  # noqa: E402

# Ce qui frotte et qu'on a voulu, ou qui attend d'être réécrit : une demi-ton ou une neuvième mineure tenue presque un temps.
FROTTEMENTS = {'le_serment': 1, 'vannes_basses': 4}


def relire(p: Piece) -> list[str]:
    """Les fautes d'une pièce : une note que le monde n'a pas encore retrouvée, une dissonance que personne n'a voulue."""
    fautes = []
    for m in p.relire():
        fautes += [f'{m.nom} : {f}' for f in m.fautes()]
        frotte = m.frottements(0.9)
        if len(frotte) > FROTTEMENTS.get(p.id, 0):
            fautes += [f'{m.nom} : {f}' for f in frotte]
    return fautes


def choisir(ids: list[str]) -> list[Piece]:
    toutes = pieces()
    inconnues = [i for i in ids if i not in toutes]
    if inconnues:
        raise SystemExit(f'pièce inconnue : {", ".join(inconnues)}. Voir la commande « liste ».')
    return [toutes[i] for i in ids] or list(toutes.values())


def rendre(p: Piece, dossier: Path, processus: int) -> dict:
    """Le maître d'une pièce, en FLAC 24 bits, avec sa fiche : mesures, couches, crédits."""
    from audio import produire
    if p.genre in ('exploration', 'ville', 'combat', 'boss', 'fete', 'choix'):
        return produire.poser(produire.boucler(p.ecrire(), p.genre, processus), dossier)
    if p.genre == 'passage':
        from audio.oeuvres import zones
        return produire.passer(next(z for z in zones.toutes().values() if f'{z.nom}_passage' == p.id), dossier, processus)
    if p.genre == 'signal':
        return produire.poser_signal(p.ecrire(), p.id, dossier, processus)
    if p.genre == 'theme':
        return produire.poser_theme(p.ecrire(), p.id, dossier, processus)
    if p.id == 'arrivee_scene':
        raise SystemExit("l'arrivée se livre en pistes : aelyra_son.py livrer arrivee")
    if p.genre == 'ambiance' or p.id == 'haltes_entree':
        raise SystemExit('les haltes se livrent en pistes : aelyra_son.py livrer haltes')
    moment = p.id.rsplit('_', 1)[1]
    return produire.sceller(p.ecrire(processus), dossier, produire.FORT[moment], maitre=produire.MAITRE.get(moment, -16.0))


def banques(archives: Path | None) -> int:
    """Dit quelles archives il faut, et vérifie celles qu'on a déjà, octet par octet."""
    tout = True
    for nom, b in droits.sources()['banques'].items():
        print(f"{nom} : {b['titre']}, {b['auteur']}, {b['licence']}, {b['page']}")
        for a in b.get('archives', ()):
            trouvees = [f for f in archives.rglob('*') if f.is_file() and f.stat().st_size == a['octets']] if archives else []
            bonne = any(hashlib.sha256(f.read_bytes()).hexdigest() == a['sha256'] for f in trouvees)
            tout &= bonne or not archives
            print(f"   {'vérifiée' if bonne else 'absente ou différente' if archives else 'à prendre'} : {a['paquet']}, {a['octets']} octets")
    return 0 if tout else 1


def main(arguments: list[str] | None = None) -> int:
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ordres = lecteur.add_subparsers(dest='ordre', required=True)
    for nom, aide in (('liste', 'chaque pièce, son usage et son état'), ('verifier', 'relit les partitions'), ('rendre', 'écrit les maîtres en FLAC'), ('midi', 'écrit les partitions en MIDI'), ('livrer', 'écrit les fichiers du jeu')):
        o = ordres.add_parser(nom, help=aide)
        o.add_argument('ids', nargs='+' if nom in ('rendre', 'livrer') else '*')
        if nom in ('rendre', 'midi', 'livrer'):
            o.add_argument('--vers', type=Path, required=True)
        if nom in ('rendre', 'livrer'):
            o.add_argument('--processus', type=int, default=4)
    ordres.add_parser('tables', help='réécrit ce que le chef d’orchestre du jeu sait de chaque pièce')
    o = ordres.add_parser('ranger', help='met les maîtres en forme pour le jeu : raccords, noms, droits')
    o.add_argument('--maitres', type=Path, nargs='+', required=True)
    o.add_argument('--vers', type=Path, required=True)
    o.add_argument('--processus', type=int, default=4)
    o = ordres.add_parser('banques', help="les banques d'instruments : où les prendre, et si les archives sont les bonnes")
    o.add_argument('--archives', type=Path)
    a = lecteur.parse_args(arguments)
    if a.ordre == 'banques':
        return banques(a.archives)
    if a.ordre == 'tables':
        from audio import tables
        tables.FICHIER.write_text(tables.texte(), encoding='utf-8')
        print(f'{tables.FICHIER.name} réécrit')
        return 0
    if a.ordre == 'ranger':
        from audio import ranger
        lot = ranger.ranger(a.maitres, a.vers, a.processus)
        print(f"{len(lot['pieces'])} pièces, {len(lot['sons'])} fichiers, {sum(s['images'] for s in lot['sons'].values()) / 48000 / 60:.0f} minutes")
        return 0
    if a.ordre == 'livrer':
        from audio import livrer
        for i in a.ids:
            if i not in ('arrivee', 'choix', 'haltes'):
                raise SystemExit(f'{i} : pas encore livrable, utiliser « rendre »')
            suite = {'musique': a.vers / 'choix' / 'boucle'} if i == 'haltes' else {}      # l'écoute se fait avec la musique du choix, si elle est déjà là
            getattr(livrer, i)(a.vers / ('choix/haltes' if i == 'haltes' else i), a.processus, **suite)
        return 0
    fautes = []
    for p in choisir(a.ids):
        if a.ordre == 'liste':
            print(f'{p.id:28} {p.genre:12} {p.etat:10} {p.titre} : {p.usage}')
        elif a.ordre == 'verifier':
            fautes += relire(p)
        elif a.ordre == 'midi':
            a.vers.mkdir(parents=True, exist_ok=True)
            for m in p.relire():
                (a.vers / f'{m.nom}.mid').write_bytes(m.midi())
        else:
            t = time.time()
            f = rendre(p, a.vers, a.processus)
            print(f"{p.id} : {f['duree_s']} s, {f['sonie_lufs']} LUFS, crête {f['crete_dbtp']} dBTP, {time.time() - t:.0f} s de calcul")
    if a.ordre == 'verifier':
        print('\n'.join(fautes) or f'{len(choisir(a.ids))} pièces relues, aucune faute')
    return 1 if fautes else 0


if __name__ == '__main__':
    raise SystemExit(main())
