"""Cherche des mots reconnaissables avec Whisper (OpenAI, small). Moins il en trouve, mieux c'est.
Un son plus court que le pas est lu en entier.

Usage : python -I mots.py <pas_s> <fils d.exécution> <fichier[@debut:duree]>...
"""
import pathlib, sys, warnings; warnings.filterwarnings('ignore')
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import MODELES
import numpy as np, torch
from transformers import WhisperForConditionalGeneration, WhisperProcessor
from transformers.utils import logging as L; L.set_verbosity_error()
from mesurer import lire
D = MODELES / 'whisper-small'; torch.set_num_threads(2)
if __name__ == '__main__':
    pas = float(sys.argv[1]); torch.set_num_threads(int(sys.argv[2]))
    m = WhisperForConditionalGeneration.from_pretrained(D, local_files_only=True).eval(); p = WhisperProcessor.from_pretrained(D, local_files_only=True); sot = m.config.decoder_start_token_id
    ns = [p.tokenizer.convert_tokens_to_ids(t) for t in ('<|nocaptions|>', '<|nospeech|>')]; ns = [i for i in ns if i is not None and i != p.tokenizer.unk_token_id]
    for e in sys.argv[3:]:
        f, _, q = e.partition('@'); d, _, u = q.partition(':'); x = lire(f, float(d or 0), float(u) if u else None, 16000, 1)[:, 0]; n = int(pas * 16000); R = []
        S = [x[k:k + n] for k in range(0, len(x) - n + 1, n)] or [x]; S = [np.clip(s / (np.sqrt((s ** 2).mean()) + 1e-9) * .08, -1, 1) for s in S]
        for k in range(0, len(S), 4):
            h = p(S[k:k + 4], sampling_rate=16000, return_tensors='pt').input_features
            with torch.no_grad():
                enc = m.model.encoder(h); vide = m(encoder_outputs=enc, decoder_input_ids=torch.full((len(h), 1), sot)).logits[:, -1].softmax(-1)[:, ns].sum(-1)
                o = m.generate(encoder_outputs=enc, max_new_tokens=48, num_beams=1, do_sample=False, return_dict_in_generate=True, output_scores=True)
            lp = torch.stack([z.log_softmax(-1).max(-1).values for z in o.scores], 1)
            for j in range(len(h)):
                t = o.sequences[j][-lp.shape[1]:]; fin = (t == m.config.eos_token_id).nonzero(); c = int(fin[0]) + 1 if len(fin) else len(t)
                R.append((float(vide[j]), float(lp[j, :c].mean()), p.tokenizer.decode(o.sequences[j], skip_special_tokens=True).strip()))
        nets = [r for r in R if r[0] < .5 and r[1] > -.6]
        print(f"## {pathlib.Path(f).stem[:34]:<35} {q:<8} « rien à transcrire » {np.mean([r[0] for r in R]):.2f} en moyenne, {min(r[0] for r in R):.2f} au pire ; confiance {np.mean([r[1] for r in R]):5.2f} ; passages nets : {len(nets)} sur {len(R)}", flush=True)
        for i, r in enumerate(R): print(f"     {i*pas:4.0f} s  vide {r[0]:.2f}  confiance {r[1]:5.2f}  « {r[2][:110]} »")
