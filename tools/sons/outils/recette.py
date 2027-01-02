"""De quoi écrire une recette de sons isolés et les règles que controler.py vérifiera ensuite."""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import RECETTES

class Recette:
    """Une famille par appel : une prise ou plus, toutes ramenées au même niveau perçu."""
    def __init__(self, lot): self.lot, self.lignes, self.regles = lot, [], {}
    def famille(self, nom, duree, lignes, attendu=(), depart_ms=120, canaux=None, **commun):
        """lignes : (source, debut, fin, geste[, réglages]). attendu : mots que les juges peuvent confondre avec ce geste."""
        self.regles[nom] = {**dict(n=len(lignes), duree=list(duree), attendu=list(attendu), depart_ms=depart_ms), **({'canaux': canaux} if canaux else {})}
        for k, (source, debut, fin, geste, *reste) in enumerate(lignes, 1):
            self.lignes.append(dict(nom=f'{nom}_{k:02d}', source=source, debut=debut, fin=fin, geste=geste, **{**dict(entree_ms=1, sortie_ms=45, seuil_db=28), **commun, **(reste[0] if reste else {})}))
    def ecrire(self):
        for nom, contenu in ((self.lot, self.lignes), (f'regles_{self.lot}', self.regles)):
            (RECETTES / f'{nom}.json').write_text(json.dumps(contenu, ensure_ascii=False, indent=1), encoding='utf-8')
        print(len(self.lignes), 'sons,', len(self.regles), 'familles')
