"""L'écriture : un morceau, ses pupitres, une notation compacte vérifiée mesure par mesure, et l'export MIDI."""
from __future__ import annotations

from dataclasses import dataclass, field
import re
import struct

import numpy as np

from .moteur.base import courbe
from .moteur.jeu import Jeu, Note
from .theorie import disposer, hauteur, interdites

JETON = re.compile(r'(\[[^\]]+\]|[A-G][#b]?-?\d|-)(?::(\d*\.?\d+))?([_>.!~]*)')

# Le profil d'une note tenue : elle naît, s'ouvre, puis se referme un peu.
SOUFFLET = ((0.0, 0.80), (0.45, 1.0), (1.0, 0.84))
PLAT = ((0.0, 1.0), (1.0, 1.0))
MONTE = ((0.0, 0.35), (1.0, 1.0))
DESCEND = ((0.0, 1.0), (1.0, 0.45))


class FauteDePartition(ValueError):
    pass


@dataclass
class Evenement:
    debut: float      # en temps
    duree: float
    hauteur: int
    nuance: float
    liee: bool = False
    vif: bool = False
    forme: tuple = SOUFFLET
    depuis: int | None = None
    options: dict = field(default_factory=dict)


class Pupitre:
    """Un instrument, sa place dans la salle, sa couche de mixage et ce qu'il joue."""

    def __init__(self, morceau: 'Morceau', nom: str, jeu: Jeu, couche: str, place=(0.0, 9.0), *, salle: str | None = None,
                 envoi: float = 0.0, sec: float = 0.0, largeur: float = 0.35, gain: float = 0.0, egal: tuple = (), role: str | float | None = None):
        self.morceau, self.nom, self.jeu, self.couche, self.place = morceau, nom, jeu, couche, place
        self.salle, self.envoi, self.sec, self.largeur, self.gain, self.egal = salle, envoi, sec, largeur, gain, tuple(egal)
        self.role = role        # la place qu'il doit tenir dans le mixage (moteur/equilibre.py)
        self.evenements: list[Evenement] = []
        self.expression: list[tuple[float, float]] = [(0.0, 1.0)]

    # -- Écrire -------------------------------------------------------------------------------

    def nuances(self, *points: tuple[float, float]) -> 'Pupitre':
        """Courbe d'expression du pupitre : (mesure, valeur), interpolée."""
        self.expression = [((m - 1) * self.morceau.mesure, v) for m, v in points]
        return self

    def chante(self, mesure: float, texte: str, nuance: float = 0.55, *, octave: int = 0, phrase: float = 0.10,
               detache: float = 1.0, forme=None, options: dict | None = None) -> 'Pupitre':
        """Joue une ligne écrite : « D4:2 -:2 | G4:1.5 A4:.5_ E4:2_ | ».

        `_` lie la note à la précédente, `>` l'accentue, `.` la pique, `!` l'attaque nettement, `~` prolonge
        la précédente. Chaque barre `|` vérifie que la mesure est juste : une faute de rythme arrête tout.
        """
        t0 = t = (mesure - 1) * self.morceau.mesure
        lus: list[Evenement] = []
        for mot in texte.replace('|', ' | ').split():
            if mot == '|':
                if abs((t - t0) / self.morceau.mesure - round((t - t0) / self.morceau.mesure)) > 1e-6:
                    raise FauteDePartition(f'{self.morceau.nom}/{self.nom} : mesure fausse avant « {mot} » au temps {t - t0}')
                continue
            m = JETON.fullmatch(mot)
            if not m:
                raise FauteDePartition(f'{self.morceau.nom}/{self.nom} : jeton illisible {mot!r}')
            quoi, duree, marques = m[1], float(m[2] or 1), m[3] or ''
            if quoi != '-':
                if '~' in marques:
                    if not lus:
                        raise FauteDePartition('rien à prolonger')
                    lus[-1].duree += duree
                else:
                    for note in quoi.strip('[]').split(','):
                        h = hauteur(note) + 12 * octave
                        d = duree * (0.5 if '.' in marques else detache)
                        liee = '_' in marques and bool(lus)
                        lus.append(Evenement(t, d, h, nuance + (0.13 if '>' in marques else 0.0), liee,
                                             '!' in marques or '>' in marques or '.' in marques,
                                             forme or (SOUFFLET if d >= 1.5 else PLAT), lus[-1].hauteur if liee else None, dict(options or {})))
            t += duree
        # Une note qu'on laisse sonner s'arrête quand la suivante est à un demi-ton d'elle.
        for e, suivante in zip(lus, lus[1:]):
            if abs(e.hauteur - suivante.hauteur) % 12 in (1, 11) and suivante.debut > e.debut:
                e.duree = min(e.duree, suivante.debut - e.debut)
        # Le phrasé : la ligne enfle vers son milieu et vers ses notes hautes.
        if lus and phrase:
            a, b = lus[0].debut, lus[-1].debut + lus[-1].duree
            hs = [e.hauteur for e in lus]
            etendue = max(max(hs) - min(hs), 1)
            for e in lus:
                u = (e.debut - a) / max(b - a, 1e-6)
                e.nuance *= 1 + phrase * (np.sin(np.pi * u) - 0.5) + 0.6 * phrase * ((e.hauteur - min(hs)) / etendue - 0.5)
        self.evenements += lus
        return self

    def tient(self, mesure: float, duree: float, notes, nuance: float = 0.4, *, forme=SOUFFLET, vif: bool = False,
              options: dict | None = None) -> 'Pupitre':
        for h in notes:
            h = hauteur(h) if isinstance(h, str) else int(h)
            self.evenements.append(Evenement((mesure - 1) * self.morceau.mesure, duree, h, nuance, False, vif, forme, None, dict(options or {})))
        return self

    def accords(self, mesure: float, suite: str, nuance: float = 0.4, *, voix: int = 3, centre: float = 60, bas: int = 0,
                haut: int = 127, forme=SOUFFLET, lie: bool = True, vif: bool = False) -> 'Pupitre':
        """Tient une suite d'accords « Dsus2:4 C:2 Em:2 », en déplaçant chaque voix le moins possible."""
        t0 = t = (mesure - 1) * self.morceau.mesure
        avant = None
        for mot in suite.replace('|', ' | ').split():
            if mot == '|':
                if abs((t - t0) / self.morceau.mesure - round((t - t0) / self.morceau.mesure)) > 1e-6:
                    raise FauteDePartition(f'{self.morceau.nom}/{self.nom} : accords, mesure fausse au temps {t - t0}')
                continue
            symbole, _, d = mot.partition(':')
            duree = float(d or self.morceau.mesure)
            if symbole != '-':
                pos = disposer(symbole, voix, centre, avant, bas, haut)
                for k, h in enumerate(pos):
                    suivi = lie and avant is not None and len(avant) == voix
                    # Une voix qui garde sa note la tient au lieu de la rejouer.
                    tenue = next((e for e in reversed(self.evenements[-3 * voix:]) if suivi and e.hauteur == h
                                  and abs(e.debut + e.duree - t) < 1e-6), None)
                    if tenue is not None and tenue.duree + duree <= 2 * self.morceau.mesure:
                        tenue.duree += duree
                    else:
                        self.evenements.append(Evenement(t, duree, h, nuance, suivi and avant[k] != h, vif, forme, avant[k] if suivi else None))
                avant = pos
            else:
                avant = None
            t += duree
        return self

    # -- Vers le son --------------------------------------------------------------------------

    def notes(self) -> list[Note]:
        ex = self.expression
        sortie = []
        for e in sorted(self.evenements, key=lambda e: (e.debut, e.hauteur)):
            a, b = self.morceau.seconde(e.debut), self.morceau.seconde(e.debut + e.duree)
            # L'expression du pupitre se fond dans la forme de chaque note.
            u = np.linspace(0, 1, 5 if e.duree >= 1 else 2)
            v = courbe(ex, e.debut + u * e.duree) * courbe(e.forme, u)
            ref = float(v.max()) or 1.0
            sortie.append(Note(a, b - a, e.hauteur, float(np.clip(e.nuance * ref, 0.02, 1.0)), e.liee,
                               tuple((float(x), float(y / ref)) for x, y in zip(u, v)), e.vif, e.depuis, e.options))
        return sortie


class Morceau:
    """Une partition complète."""

    def __init__(self, nom: str, titre: str, tempo, mesures: int, *, mesure: int = 4, boucle: bool = False, salle: str = 'nef',
                 revelee: bool = False, transposition: int = 0, sonie: float = -16.0, notes: str = ''):
        self.nom, self.titre, self.mesures, self.mesure, self.boucle, self.salle = nom, titre, mesures, mesure, boucle, salle
        self.revelee, self.transposition, self.sonie, self.commentaire = revelee, transposition, sonie, notes
        # (mesure, battements par minute) ; entre deux points le tempo glisse.
        self.tempo = [(1.0, float(tempo))] if np.isscalar(tempo) else [(float(m), float(v)) for m, v in tempo]
        self.pupitres: list[Pupitre] = []
        if boucle and len(self.tempo) > 1:
            raise FauteDePartition('une boucle garde un tempo constant')
        n = (mesures + 8) * mesure * 24
        t = np.arange(n + 1) / 24
        v = np.interp(t / mesure + 1, [m for m, _ in self.tempo], [v for _, v in self.tempo])
        self._t, self._s = t, np.concatenate([[0.0], np.cumsum(60 / (0.5 * (v[1:] + v[:-1])) / 24)])

    def seconde(self, temps: float) -> float:
        return float(np.interp(temps, self._t, self._s))

    @property
    def duree(self) -> float:
        return self.seconde(self.mesures * self.mesure)

    def pupitre(self, nom: str, jeu: Jeu | str, couche: str = 'fond', place=(0.0, 9.0), **k) -> Pupitre:
        p = Pupitre(self, nom, Jeu(jeu) if isinstance(jeu, str) else jeu, couche, place, **k)
        self.pupitres.append(p)
        return p

    def couches(self) -> list[str]:
        return list(dict.fromkeys(p.couche for p in self.pupitres))

    # Percussions sans hauteur et souffles : leur numéro de note n'est qu'une consigne de grosseur.
    SANS_HAUTEUR = {'grosse_caisse', 'cymbale', 'cymbale_montee', 'caisse_claire', 'triangle', 'bois', 'fer', 'taiko', 'peau', 'grande_peau',
                    'petite_peau', 'coup', 'metal', 'cadre_grave', 'cadre_clair', 'mains', 'planches'}

    def fautes(self) -> list[str]:
        """La règle du monde : aucune note de Halmyre avant la révélation, aucune note étrangère."""
        sortie = []
        for p in self.pupitres:
            if p.jeu.instrument in self.SANS_HAUTEUR:
                continue
            for e in p.evenements:
                h = e.hauteur + round(p.jeu.transposer)
                rendue = self.revelee or p.couche == 'tierce'   # la couche que le jeu n'ouvre qu'après la semaine 43
                if interdites([h], self.transposition) and not (rendue and (h - self.transposition) % 12 == 6):
                    sortie.append(f'{p.nom} : note {h} au temps {e.debut}')
                if e.debut < 0 or e.debut >= self.mesures * self.mesure:
                    sortie.append(f'{p.nom} : note hors du morceau au temps {e.debut}')
        return sortie

    def frottements(self, minimum: float = 0.75, ecarts=(1, 13)) -> list[str]:
        """Passages où deux notes tenues frottent (demi-ton ou neuvième mineure, si contre do), à relire de près.

        La septième majeure (11) est plus douce : elle fait partie de la couleur de certains accords.
        """
        tenues = [(e.debut, e.debut + e.duree, e.hauteur + round(p.jeu.transposer), p.nom) for p in self.pupitres
                  if p.jeu.instrument not in self.SANS_HAUTEUR and p.couche != 'tierce' for e in p.evenements if e.duree >= minimum]
        tenues.sort()
        sortie = []
        for i, (a, b, h, n) in enumerate(tenues):
            for a2, b2, h2, n2 in tenues[i + 1:]:
                if a2 >= b - 1e-6:
                    break
                if abs(h - h2) in ecarts and min(b, b2) - a2 >= minimum - 1e-6:
                    sortie.append(f'mesure {a2 / self.mesure + 1:.2f}, {min(b, b2) - a2:.1f} t. : {n} {h} / {n2} {h2}')
        return sortie

    # -- MIDI ---------------------------------------------------------------------------------

    def midi(self) -> bytes:
        """Fichier MIDI de type 1 : une piste de tempo, puis une piste par pupitre avec son expression."""
        PPQ = 480

        def var(n: int) -> bytes:
            s = [n & 127]
            while n := n >> 7:
                s.append((n & 127) | 128)
            return bytes(reversed(s))

        def bloc(ev: list[tuple[int, int, bytes]]) -> bytes:
            corps, avant = b'', 0
            for t, _, d in sorted(ev, key=lambda x: (x[0], x[1])):
                corps += var(t - avant) + d
                avant = t
            corps += b'\x00\xff\x2f\x00'
            return b'MTrk' + struct.pack('>I', len(corps)) + corps

        def texte(genre: int, s: str) -> bytes:
            b = s.encode('utf-8')
            return bytes([0xff, genre]) + var(len(b)) + b

        t0 = [(0, 0, texte(3, self.titre)), (0, 0, bytes([0xff, 0x58, 4, self.mesure, 2, 24, 8]))]
        fin = self.mesures * self.mesure
        pas = 1.0 if len(self.tempo) > 1 else fin
        for b in np.arange(0, fin, pas):
            v = np.interp(b / self.mesure + 1, [m for m, _ in self.tempo], [v for _, v in self.tempo])
            t0.append((int(b * PPQ), 1, b'\xff\x51\x03' + int(round(6e7 / v)).to_bytes(3, 'big')))
        pistes = [bloc(t0)]
        canaux = [c for c in range(16) if c != 9]
        for i, p in enumerate(self.pupitres):
            c = 9 if p.jeu.instrument in self.SANS_HAUTEUR else canaux[i % 15]
            ev = [(0, 0, texte(3, f'{p.nom} ({p.jeu.instrument})'))]
            for t, v in p.expression:
                ev.append((max(0, int(t * PPQ)), 1, bytes([0xb0 | c, 11, int(np.clip(v * 127, 1, 127))])))
            for e in p.evenements:
                h = int(np.clip(e.hauteur + round(p.jeu.transposer), 0, 127))
                a, b = int(e.debut * PPQ), max(int((e.debut + e.duree) * PPQ) - 4, int(e.debut * PPQ) + 10)
                ev += [(a, 3, bytes([0x90 | c, h, int(np.clip(e.nuance * 127, 1, 127))])), (b, 2, bytes([0x80 | c, h, 64]))]
            pistes.append(bloc(ev))
        return b'MThd' + struct.pack('>IHHH', 6, 1, len(pistes), PPQ) + b''.join(pistes)
