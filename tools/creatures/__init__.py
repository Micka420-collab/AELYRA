"""Atelier des créatures : sculpture, squelette, mouvement et export des monstres et des boss."""
import os
import sys

# Nos étapes longues se partagent entre processus. Les fils d'OpenMP ne survivent pas à cette copie : ceux de numba, si.
if "NUMBA_THREADING_LAYER" not in os.environ:
    os.environ["NUMBA_THREADING_LAYER"] = "workqueue"
    if "numba" in sys.modules:
        sys.modules["numba"].config.THREADING_LAYER = "workqueue"
