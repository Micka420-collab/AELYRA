"""Où travaille l'atelier : originaux, coupes, modèles, index des recueils. Rien de lourd n'entre dans le dépôt.

La variable AELYRA_ATELIER_SONS choisit ce dossier ; sans elle, ~/.cache/aelyra/atelier-sons.
"""
import os, pathlib

ATELIER = pathlib.Path(os.environ.get('AELYRA_ATELIER_SONS') or pathlib.Path.home() / '.cache' / 'aelyra' / 'atelier-sons').resolve()
BRUT = ATELIER / 'brut'            # enregistrements d'origine, jamais modifiés
RAPPORTS = ATELIER / 'rapports'    # reçus des téléchargements et résultats des contrôles
MODELES = ATELIER / 'modeles'      # modèles d'écoute automatique
RESEAU = ATELIER / 'reseau'        # index des recueils, fiches d'archive.org, textes de licence
ICI = pathlib.Path(__file__).resolve().parents[1]
RECETTES, TEXTES = ICI / 'recettes', ICI / 'textes'
