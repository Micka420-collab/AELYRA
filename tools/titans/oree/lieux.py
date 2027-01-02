"""Où l'atelier d'Oréa lit et écrit. Rien de ce qui est lourd n'entre dans le dépôt."""
import os
from pathlib import Path

RACINE = Path(__file__).resolve().parents[3]
TRAVAIL = Path(os.environ.get("AELYRA_OREE", RACINE / "build/titans/oree"))


def ici(nom: str) -> str:
    """Un fichier de travail (build/ est ignoré par git)."""
    TRAVAIL.mkdir(parents=True, exist_ok=True)
    return f"{TRAVAIL}/{nom}"


def carte() -> str:
    """Le dossier où le fil de la carte dépose les volumes du Titan : cou.json, champ-de-distance.npz, sol-ou-l-on-marche.npz, SM_Oree_*.npz."""
    return os.environ.get("AELYRA_CARTE_TITAN", "/mnt/project-files/monde/pont-coupe/titan").rstrip("/") + "/"
