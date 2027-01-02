"""Prend des fichiers choisis dans un gros ZIP distant, par blocs voisins, pour faire peu de requêtes.

Usage : python3 -I prendre_zip.py <adresse> <taille> <sortie> <manifeste.json> <motif> [travailleurs]
Les fichiers proches dans l'archive partent dans une seule requête. Chaque fichier est contrôlé
par la somme CRC-32 de l'archive. Le nom rangé reprend le chemin, pour ne jamais écraser un homonyme.
"""
import concurrent.futures as cf, hashlib, json, pathlib, re, struct, sys, zlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import zip_distant as zd

BLOC, TROU = 48 * 1024 * 1024, 700 * 1024


def groupes(z, noms):
    E = sorted((z.entrees[n][1], n) for n in noms); G = []
    for pos, n in E:
        fin = pos + 30 + len(n.encode()) + 400 + z.entrees[n][2]
        if G and pos - G[-1][1] < TROU and fin - G[-1][0] < BLOC: G[-1][1] = max(G[-1][1], fin); G[-1][2].append((pos, n))
        else: G.append([pos, fin, [(pos, n)]])
    return G


def extraire(bloc, d, n, entree):
    _, _, comp, brut, crc, methode = entree
    if bloc[d:d + 4] != b'PK\x03\x04': raise RuntimeError(f'{n} : en-tête absent')
    ln, le = struct.unpack('<2H', bloc[d + 26:d + 30]); a = d + 30 + ln + le; x = bloc[a:a + comp]
    if len(x) < comp: raise RuntimeError(f'{n} : incomplet')
    x = x if methode == 0 else zlib.decompressobj(-15).decompress(x, brut + 1)
    if len(x) != brut or zlib.crc32(x) & 0xFFFFFFFF != crc: raise RuntimeError(f'{n} : somme fausse')
    return x


def main():
    url, taille, sortie, manifeste, motif = sys.argv[1], int(sys.argv[2]), pathlib.Path(sys.argv[3]), pathlib.Path(sys.argv[4]), re.compile(sys.argv[5])
    z = zd.ZipDistant([url], [taille]); noms = [n for n in z.entrees if motif.search(n) and '__MACOSX' not in n and not n.endswith('/') and '..' not in n]
    sortie.mkdir(parents=True, exist_ok=True); recus = json.loads(manifeste.read_text(encoding='utf-8')) if manifeste.exists() else []
    faits = {r['fichier_source'] for r in recus if pathlib.Path(r['local']).exists()}; reste = [n for n in noms if n not in faits]; G = groupes(z, reste)
    print(len(noms), 'voulus,', len(reste), 'à prendre,', len(G), 'requêtes,', round(sum(g[1] - g[0] for g in G) / 1e6, 1), 'Mo', flush=True)
    def un(g):
        bloc = zd.tranche(url, g[0], min(g[1], taille) - g[0]); R = []
        for pos, n in g[2]:
            x = extraire(bloc, pos - g[0], n, z.entrees[n]); c = sortie / n.split('/')[-1]
            if c.exists() and c.read_bytes() != x: c = sortie / n.replace('/', '__')
            c.write_bytes(x); R.append({'fichier_source': n, 'local': str(c), 'octets': len(x), 'sha256': hashlib.sha256(x).hexdigest(), 'crc32_archive': f'{z.entrees[n][4]:08x}'})
        return R
    with cf.ThreadPoolExecutor(int(sys.argv[6]) if len(sys.argv) > 6 else 3) as ex:
        for f in cf.as_completed([ex.submit(un, g) for g in G]):
            try: recus += f.result()
            except Exception as e: print('ÉCHEC', e, flush=True)
            manifeste.write_text(json.dumps(sorted(recus, key=lambda r: r['fichier_source']), ensure_ascii=False, indent=1), encoding='utf-8')
    print(len(recus), 'fichiers au manifeste', round(sum(r['octets'] for r in recus) / 1e6, 1), 'Mo')


if __name__ == '__main__': main()
