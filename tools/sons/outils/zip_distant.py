"""Prend quelques fichiers dans une grosse archive ZIP distante, sans la télécharger entière.

Lit le sommaire de l'archive, puis seulement les octets des fichiers demandés
(requêtes HTTP partielles). Gère les archives en plusieurs volumes (.z01, .z02, .zip).
Chaque fichier extrait est contrôlé par la somme CRC-32 inscrite dans l'archive.
"""
import re, struct, subprocess, time, zlib

ATTENTE = 1.2  # secondes entre deux requêtes : Zenodo limite à 133 par minute


def tranche(url, debut, longueur, essais=4):
    for n in range(essais):
        r = subprocess.run(['curl', '-sS', '-L', '--proto', '=https', '-m', '240', '-A', 'curl', '-r', f'{debut}-{debut + longueur - 1}',
                            '-w', '\n%{http_code}', url], capture_output=True)
        corps, _, code = r.stdout.rpartition(b'\n')
        if r.returncode == 0 and code == b'206' and len(corps) == longueur:
            time.sleep(ATTENTE)
            return corps
        if code not in (b'429', b'503', b'500', b'502', b'504', b'000', b''):
            raise RuntimeError(f'réponse {code.decode()} pour {longueur} octets')
        time.sleep(20 * (n + 1))
    raise RuntimeError('pas de réponse complète')


class ZipDistant:
    def __init__(self, volumes, tailles):
        """volumes : adresses dans l'ordre des disques ; tailles : octets de chaque volume."""
        self.v, self.t = volumes, tailles
        fin = tranche(volumes[-1], max(0, tailles[-1] - 66000), min(66000, tailles[-1]))
        i = fin.rfind(b'PK\x05\x06')
        if i < 0:
            raise RuntimeError('sommaire introuvable')
        disque, disque_som, _, total, taille, debut = struct.unpack('<4H2L', fin[i + 4:i + 20])
        j = fin.rfind(b'PK\x06\x06', 0, i)
        if j >= 0 and (total == 0xFFFF or debut == 0xFFFFFFFF or taille == 0xFFFFFFFF):
            disque, disque_som, _, total, taille, debut = struct.unpack('<2L4Q', fin[j + 16:j + 56])
        if disque_som != len(volumes) - 1:
            raise RuntimeError(f'sommaire réparti sur plusieurs volumes ({disque_som})')
        som, self.entrees, p = tranche(volumes[-1], debut, taille), {}, 0
        for _ in range(total):
            if som[p:p + 4] != b'PK\x01\x02':
                raise RuntimeError('sommaire illisible')
            methode, = struct.unpack('<H', som[p + 10:p + 12])
            crc, comp, brut, ln, le, lc, dq = struct.unpack('<3L4H', som[p + 16:p + 36])
            pos, = struct.unpack('<L', som[p + 42:p + 46])
            nom = som[p + 46:p + 46 + ln].decode('utf-8', 'replace')
            extra, q = som[p + 46 + ln:p + 46 + ln + le], 0
            while q + 4 <= len(extra):
                ident, lon = struct.unpack('<2H', extra[q:q + 4])
                if ident == 1:
                    z = extra[q + 4:q + 4 + lon]; k = 0
                    if brut == 0xFFFFFFFF: brut, = struct.unpack('<Q', z[k:k + 8]); k += 8
                    if comp == 0xFFFFFFFF: comp, = struct.unpack('<Q', z[k:k + 8]); k += 8
                    if pos == 0xFFFFFFFF: pos, = struct.unpack('<Q', z[k:k + 8]); k += 8
                    if dq == 0xFFFF: dq, = struct.unpack('<L', z[k:k + 4])
                q += 4 + lon
            self.entrees[nom] = (dq, pos, comp, brut, crc, methode)
            p += 46 + ln + le + lc

    def _lire(self, disque, pos, n):
        r = b''
        while n:
            if pos >= self.t[disque]:
                pos -= self.t[disque]; disque += 1; continue
            k = min(n, self.t[disque] - pos)
            r += tranche(self.v[disque], pos, k); pos += k; n -= k
        return r

    def prendre(self, nom, maxi=60 * 1024 * 1024):
        dq, pos, comp, brut, crc, methode = self.entrees[nom]
        if comp > maxi or brut > 4 * maxi:
            raise RuntimeError(f'{nom} : trop gros')
        marge = 30 + len(nom.encode()) + 400
        bloc = self._lire(dq, pos, marge + comp) if pos + marge + comp <= self.t[dq] or dq + 1 < len(self.v) else self._lire(dq, pos, self.t[dq] - pos)
        if bloc[:4] != b'PK\x03\x04':
            raise RuntimeError(f'{nom} : en-tête absent')
        ln, le = struct.unpack('<2H', bloc[26:30]); d = 30 + ln + le
        donnees = bloc[d:d + comp]
        if len(donnees) < comp:
            donnees += self._lire(dq, pos + len(bloc), comp - len(donnees))
        sortie = donnees if methode == 0 else zlib.decompressobj(-15).decompress(donnees, brut + 1)
        if len(sortie) != brut or zlib.crc32(sortie) != crc:
            raise RuntimeError(f'{nom} : somme de contrôle fausse')
        return sortie
