"""Prend quelques notes tenues de VocalSet (Zenodo 1193957, CC BY 4.0), chanteuse par chanteuse.

Usage : python3 prendre_voix.py <sortie> <motif d'expression régulière> [maximum]
"""
import hashlib, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import zip_distant as zd

URL, TAILLE = 'https://zenodo.org/api/records/1193957/files/VocalSet.zip/content', 2077087366
sortie, motif = pathlib.Path(sys.argv[1]), re.compile(sys.argv[2]); maxi = int(sys.argv[3]) if len(sys.argv) > 3 else 40
z = zd.ZipDistant([URL], [TAILLE])
noms = sorted(n for n in z.entrees if n.endswith('.wav') and '__MACOSX' not in n and motif.search(n))[:maxi]
sortie.mkdir(parents=True, exist_ok=True); recus = []
for n in noms:
    cible = sortie / n.split('/')[-1]
    octets = cible.read_bytes() if cible.exists() else z.prendre(n)
    cible.write_bytes(octets)
    recus.append({'fichier_source': n, 'local': str(cible), 'octets': len(octets), 'sha256': hashlib.sha256(octets).hexdigest(), 'crc32_archive': f'{z.entrees[n][4]:08x}'})
(sortie / 'recus.json').write_text(json.dumps(recus, indent=1), encoding='utf-8')
print(len(recus), 'fichiers', sum(r['octets'] for r in recus) // 1000, 'ko')
