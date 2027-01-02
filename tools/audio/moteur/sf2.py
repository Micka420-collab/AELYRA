"""Lecteur de banques SoundFont 2 : échantillons, zones et réglages, sans dépendance hors numpy.

Seul ce qui sert à AELYRA est lu : les hauteurs, les boucles, les vélocités, l'atténuation et le
panoramique. Les enveloppes, filtres et modulateurs du fichier sont ignorés, car le moteur a les siens.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import struct

import numpy as np

# Numéros des réglages (« generators ») de la norme SoundFont 2.04, section 8.1.2.
DEBUT, FIN, DEBUT_BOUCLE, FIN_BOUCLE = 0, 1, 2, 3
DEBUT_GROS, FIN_GROS, DEBUT_BOUCLE_GROS, FIN_BOUCLE_GROS = 4, 12, 45, 50
PAN, INSTRUMENT, TOUCHES, VELOCITES = 17, 41, 43, 44
ATTENUATION, ACCORD_DEMI_TONS, ACCORD_CENTIEMES = 48, 51, 52
ECHANTILLON, MODE_BOUCLE, ECHELLE, TOUCHE_RACINE = 53, 54, 56, 58
SIGNES = {DEBUT, FIN, DEBUT_BOUCLE, FIN_BOUCLE, DEBUT_GROS, FIN_GROS, DEBUT_BOUCLE_GROS, FIN_BOUCLE_GROS,
          PAN, ACCORD_DEMI_TONS, ACCORD_CENTIEMES, TOUCHE_RACINE, ATTENUATION}
TAILLE_MAX = 1024 * 1024 * 1024


class BanqueInvalide(ValueError):
    """Le fichier ne respecte pas la norme : on refuse de le lire plutôt que de deviner."""


@dataclass
class Zone:
    """Un échantillon posé sur une plage de touches et de vélocités."""
    nom: str
    debut: int
    fin: int
    boucle: tuple[int, int] | None
    frequence: int
    racine: float
    touches: tuple[int, int]
    velocites: tuple[int, int]
    pan: float
    gain_db: float
    cote: int  # 1 mono, 2 droite, 4 gauche
    jumeau: int = -1
    index: int = -1


@dataclass
class Prereglage:
    banque: int
    numero: int
    nom: str
    zones: list[Zone] = field(default_factory=list)


def _blocs(donnees: memoryview, debut: int, fin: int):
    """Parcourt les blocs RIFF d'une plage, en contrôlant chaque longueur annoncée."""
    p = debut
    while p + 8 <= fin:
        nom = bytes(donnees[p:p + 4]).decode('ascii', 'replace')
        taille = struct.unpack_from('<I', donnees, p + 4)[0]
        if p + 8 + taille > fin:
            raise BanqueInvalide(f'bloc {nom!r} plus long que le fichier')
        yield nom, p + 8, taille
        p += 8 + taille + (taille & 1)


def _texte(brut: bytes) -> str:
    return brut.split(b'\0', 1)[0].decode('latin-1').strip()


class Banque:
    """Une banque ouverte en lecture seule. Les échantillons restent sur le disque."""

    def __init__(self, chemin: str | Path):
        self.chemin = Path(chemin)
        taille = self.chemin.stat().st_size
        if not 12 < taille <= TAILLE_MAX:
            raise BanqueInvalide('taille de fichier inattendue')
        self._octets = np.memmap(self.chemin, dtype=np.uint8, mode='r')
        vue = memoryview(self._octets)
        if bytes(vue[:4]) != b'RIFF' or bytes(vue[8:12]) != b'sfbk':
            raise BanqueInvalide("ce n'est pas une banque SoundFont")
        fin = min(taille, 8 + struct.unpack_from('<I', vue, 4)[0])
        tables: dict[str, tuple[int, int]] = {}
        self._smpl = self._sm24 = None
        for nom, p, t in _blocs(vue, 12, fin):
            if nom != 'LIST':
                continue
            for sous, q, u in _blocs(vue, p + 4, p + t):
                if sous == 'smpl':
                    self._smpl = (q, u)
                elif sous == 'sm24':
                    self._sm24 = (q, u)
                elif sous in ('phdr', 'pbag', 'pgen', 'inst', 'ibag', 'igen', 'shdr'):
                    tables[sous] = (q, u)
        manquants = {'phdr', 'pbag', 'pgen', 'inst', 'ibag', 'igen', 'shdr'} - set(tables)
        if manquants or self._smpl is None:
            raise BanqueInvalide(f'tables absentes : {sorted(manquants)}')
        self.longueur = self._smpl[1] // 2

        def lire(nom: str, forme: str) -> list[tuple]:
            q, u = tables[nom]
            pas = struct.calcsize(forme)
            if u % pas:
                raise BanqueInvalide(f'table {nom} de longueur inattendue')
            return [struct.unpack_from(forme, vue, q + i * pas) for i in range(u // pas)]

        self._shdr = lire('shdr', '<20sIIIIIBbHH')
        self._pgen, self._igen = lire('pgen', '<HH'), lire('igen', '<HH')
        self._pbag, self._ibag = lire('pbag', '<HH'), lire('ibag', '<HH')
        self._phdr, self._inst = lire('phdr', '<20sHHHIII'), lire('inst', '<20sH')

    # -- Réglages -----------------------------------------------------------------------------

    @staticmethod
    def _reglages(table: list[tuple], debut: int, fin: int) -> dict[int, int]:
        sortie: dict[int, int] = {}
        for code, valeur in table[debut:fin]:
            if code in SIGNES and valeur >= 32768:
                valeur -= 65536
            sortie[code] = valeur
        return sortie

    def _zones_brutes(self, sacs: list[tuple], gen: list[tuple], debut: int, fin: int, cible: int):
        """Renvoie (réglages communs, liste des zones) ; la zone commune est celle sans cible."""
        commun: dict[int, int] = {}
        zones = []
        for i in range(debut, fin):
            r = self._reglages(gen, sacs[i][0], sacs[i + 1][0])
            if cible in r:
                zones.append(r)
            elif i == debut:
                commun = r
        return commun, zones

    def prereglages(self) -> list[tuple[int, int, str]]:
        return sorted((b, n, _texte(nom)) for nom, n, b, *_ in self._phdr[:-1])

    def prereglage(self, banque: int, numero: int) -> Prereglage:
        for k, (nom, n, b, sac, *_) in enumerate(self._phdr[:-1]):
            if (b, n) == (banque, numero):
                break
        else:
            raise KeyError(f'préréglage {banque}:{numero} absent')
        sortie = Prereglage(banque, numero, _texte(nom))
        commun_p, zones_p = self._zones_brutes(self._pbag, self._pgen, sac, self._phdr[k + 1][3], INSTRUMENT)
        for zp in zones_p:
            zp = {**commun_p, **zp}
            i = zp[INSTRUMENT]
            commun_i, zones_i = self._zones_brutes(self._ibag, self._igen, self._inst[i][1],
                                                   self._inst[i + 1][1], ECHANTILLON)
            for zi in zones_i:
                z = self._zone({**commun_i, **zi}, zp)
                if z is not None:
                    sortie.zones.append(z)
        return sortie

    @staticmethod
    def _plage(r: dict[int, int], code: int) -> tuple[int, int]:
        v = r.get(code, 127 << 8)
        return v & 255, v >> 8

    def _zone(self, zi: dict[int, int], zp: dict[int, int]) -> Zone | None:
        s = zi[ECHANTILLON]
        nom, debut, fin, b0, b1, freq, racine, corr, lien, genre = self._shdr[s]
        if genre & 0x8000 or fin <= debut:
            return None  # échantillon en mémoire morte d'une carte son, ou vide
        touches = [f(a, b) for f, a, b in zip((max, min), self._plage(zi, TOUCHES), self._plage(zp, TOUCHES))]
        velocites = [f(a, b) for f, a, b in zip((max, min), self._plage(zi, VELOCITES), self._plage(zp, VELOCITES))]
        if touches[0] > touches[1] or velocites[0] > velocites[1]:
            return None
        debut += zi.get(DEBUT, 0) + 32768 * zi.get(DEBUT_GROS, 0)
        fin += zi.get(FIN, 0) + 32768 * zi.get(FIN_GROS, 0)
        b0 += zi.get(DEBUT_BOUCLE, 0) + 32768 * zi.get(DEBUT_BOUCLE_GROS, 0)
        b1 += zi.get(FIN_BOUCLE, 0) + 32768 * zi.get(FIN_BOUCLE_GROS, 0)
        if not 0 <= debut < fin <= self.longueur:
            raise BanqueInvalide(f'échantillon {_texte(nom)!r} hors du fichier')
        boucle = (b0 - debut, b1 - debut) if zi.get(MODE_BOUCLE, 0) & 1 and debut <= b0 < b1 <= fin else None
        cle = zi.get(TOUCHE_RACINE, -1)
        demi = zi.get(ACCORD_DEMI_TONS, 0) + zp.get(ACCORD_DEMI_TONS, 0)
        cent = zi.get(ACCORD_CENTIEMES, 0) + zp.get(ACCORD_CENTIEMES, 0) + corr
        base = cle if 0 <= cle <= 127 else (racine if racine <= 127 else 60)
        return Zone(_texte(nom), debut, fin, boucle, freq, base - demi - cent / 100.0, tuple(touches),
                    tuple(velocites), float(np.clip((zi.get(PAN, 0) + zp.get(PAN, 0)) / 500.0, -1, 1)),
                    -0.04 * (zi.get(ATTENUATION, 0) + zp.get(ATTENUATION, 0)), genre & 7, lien, s)

    # -- Son ----------------------------------------------------------------------------------

    def son(self, z: Zone) -> np.ndarray:
        """Échantillon en virgule flottante, entre -1 et 1. Utilise les 8 bits de précision en plus s'ils y sont."""
        q = self._smpl[0]
        brut = np.frombuffer(self._octets[q + 2 * z.debut:q + 2 * z.fin].tobytes(), '<i2').astype(np.float32)
        if self._sm24 is not None and self._sm24[1] >= self.longueur:
            fins = self._octets[self._sm24[0] + z.debut:self._sm24[0] + z.fin]
            brut = brut + np.asarray(fins, np.float32) / 256.0
        return brut / 32768.0
