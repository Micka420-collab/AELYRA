"""Essai du modele : construit la tete et le cou, en ebauche ou en fin, et garde le resultat dans la carte."""
import sys, time
import numpy as np
from . import tete as T
from .sol import Sol
from .lieux import ici
fin = "fin" in sys.argv[1:]; lisse = "lisse" in sys.argv[1:]
E = T.echine(); base = T.maillage_fin(E, not fin)
V, F, N, A = base
np.savez(ici("base%s.npz" % ("_fin" if fin else "")), V=T.vers_carte(V).astype(np.float32), F=F, Q=T.Deplie(V, *A[:4]).astype(np.float32))
if not lisse:
    R = T.construit_tete(E, base)
    M, pas_ = Sol().epouser(T.vers_carte(R["W"]), R["F"])
    R["col"][:, 1] *= 1 - pas_
    np.savez(ici("tete%s.npz" % ("_fin" if fin else "")), V=M.astype(np.float32), F=R["F"], col=R["col"].astype(np.float32), Q=R["Q"].astype(np.float32))
T.dire("fini")
