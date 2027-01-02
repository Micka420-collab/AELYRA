"""Deuxième avis : modèle AST (MIT, AudioSet), fenêtres de 10 s. Sert surtout à distinguer le vent d'un moteur.

Usage : python -I oreille2.py <fichier@debut:duree>...
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import MODELES
import numpy as np, torch
from transformers import ASTFeatureExtractor, ASTForAudioClassification
from mesurer import lire
D = MODELES / 'ast'; torch.set_num_threads(4)

class Avis:
    def __init__(self):
        self.m = ASTForAudioClassification.from_pretrained(D, local_files_only=True).eval()
        try: self.f = ASTFeatureExtractor.from_pretrained(D, local_files_only=True)
        except Exception: self.f = ASTFeatureExtractor()
        self.classes = [self.m.config.id2label[i] for i in range(self.m.config.num_labels)]
    def notes(self, x16, pas=5.):
        n = 160000; L = [x16[d:d + n] for d in range(0, max(1, len(x16) - n + 1), int(pas * 16000))]; r = []
        for i in range(0, len(L), 8):
            e = self.f([np.asarray(a, np.float32) for a in L[i:i + 8]], sampling_rate=16000, return_tensors='pt')
            with torch.no_grad(): r.append(torch.sigmoid(self.m(**e).logits).numpy())
        return np.concatenate(r)

if __name__ == '__main__':
    a = Avis()
    for e in sys.argv[1:]:
        f, _, q = e.partition('@'); d, _, u = q.partition(':'); x = lire(f, float(d or 0), float(u) if u else None, 16000, 1)[:, 0]; x = x / (np.sqrt((x ** 2).mean()) + 1e-9) * .1
        N = a.notes(np.clip(x, -1, 1)); t = np.argsort(-N.mean(axis=0))[:8]; print(pathlib.Path(f).stem[:36].ljust(37), ', '.join(f'{a.classes[k]} {N[:, k].mean():.2f}' for k in t))
