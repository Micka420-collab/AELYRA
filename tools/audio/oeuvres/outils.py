"""De quoi écrire vite sans écrire pauvre : une grille d'accords, puis des façons de la faire vivre.

Un `Cadre` est une partition en boucle qui connaît son harmonie. Chaque méthode ajoute un pupitre à une couche.
Couches d'exploration : fond (toujours), vie (le mouvement), chant (la mélodie, une fois sur deux ou trois),
ombre (un danger est proche), tierce (après le retour de Halmyre). Couches de combat : pouls, combat, chant, peril.
"""
from __future__ import annotations

from ..moteur.jeu import Jeu
from ..partition import PLAT, SOUFFLET, FauteDePartition, Morceau, Pupitre
from ..theorie import accord, basse

# Où s'assoit chaque instrument : (mètres à droite, mètres de distance).
PLACES = {
    'violons': (-4.8, 7.0), 'violons_trem': (-4.6, 7.4), 'violons_pizz': (-4.4, 7.0), 'violons2': (-2.2, 8.0), 'altos': (2.0, 8.0),
    'altos_trem': (2.2, 8.2), 'altos_pizz': (2.0, 7.6), 'violoncelles': (4.6, 7.2), 'violoncelles_trem': (4.6, 7.6), 'violoncelles_spic': (4.0, 7.2),
    'violoncelles_pizz': (4.4, 7.0), 'contrebasses': (6.2, 10.0), 'contrebasses_trem': (6.2, 10.2), 'contrebasses_pizz': (5.8, 9.0), 'violon_seul': (-1.4, 4.2),
    'flute': (-1.2, 8.5), 'flute_a_bec': (-1.4, 5.5), 'ocarina': (1.2, 6.0), 'shakuhachi': (-0.8, 6.0), 'hautbois': (0.9, 9.0), 'cor_anglais': (0.9, 8.5),
    'clarinette': (-1.4, 9.0), 'basson': (1.6, 9.5), 'cornemuse': (-2.4, 12.0), 'accordeon': (1.6, 5.0), 'orgue': (0.0, 18.0),
    'cor': (-4.0, 13.0), 'trompette': (1.6, 14.0), 'trombone': (3.8, 14.0), 'tuba': (5.6, 14.0),
    'choeur_ah': (0.0, 16.0), 'choeur_ou': (0.0, 16.0), 'voix_a': (0.0, 14.0), 'voix_o': (0.0, 14.0), 'voix_ou': (-1.0, 13.0), 'voix_ou_a': (-1.0, 14.0), 'voix_seule': (-0.6, 6.5),
    'soliste': (-0.4, 5.5), 'soliste_ou': (-0.4, 5.5), 'soliste_a': (-0.4, 5.5), 'soliste_autre': (1.6, 6.5), 'femmes': (0.0, 14.0), 'femmes_ou': (0.0, 14.0), 'femmes_a': (0.0, 14.0),
    'grand_choeur': (0.0, 15.0), 'grand_choeur_ou': (0.0, 15.0), 'grand_choeur_o': (0.0, 15.0), 'grand_choeur_a': (0.0, 15.0), 'soliste_homme': (1.0, 6.5),
    'hommes': (0.0, 15.0), 'hommes_ou': (0.0, 15.0), 'hommes_a': (0.0, 15.0), 'violoncelle_seul': (1.2, 4.0), 'cor_seul': (-3.0, 9.0),
    'harpe': (-6.0, 8.0), 'luth': (-2.4, 4.6), 'piano': (-3.0, 6.0), 'tympanon': (3.0, 6.0), 'marimba': (3.4, 8.0), 'glockenspiel': (-5.0, 10.0),
    'filament': (0.0, 4.5), 'filament_clair': (0.4, 4.8), 'verre': (-2.6, 10.0), 'cloche': (-6.0, 13.0), 'cloche_rouillee': (5.0, 14.0), 'cloche_entiere': (-6.0, 13.0),
    'timbales': (2.0, 14.0), 'timbales_roulement': (2.0, 14.0), 'grosse_caisse': (-1.0, 14.5), 'taiko': (-1.8, 11.0), 'peau': (1.4, 10.0),
    'grande_peau': (0.0, 13.0), 'petite_peau': (2.6, 8.5), 'cymbale': (-3.0, 15.0), 'cymbale_montee': (-3.0, 15.0), 'caisse_claire': (-2.0, 13.0),
    'triangle': (3.6, 12.0), 'bois': (2.8, 9.0), 'metal': (3.0, 12.0), 'fer': (3.0, 11.0), 'coup': (0.0, 9.0), 'souffle': (0.0, 10.0), 'souffle_arrete': (0.0, 10.0),
}
# Corrections de timbre qui valent partout : moins de boue entre 200 et 400 Hz, un peu d'archet, moins de cuivre dur.
TIMBRES = {
    'violoncelles': (('cloche', 320, 0.9, -1.5), ('cloche', 2400, 0.8, 1.5)), 'contrebasses': (('cloche', 180, 0.8, -1.5),),
    'altos': (('cloche', 350, 0.8, -2.0),), 'violons2': (('plateau_haut', 6000, 0.7, -1.5),), 'violons': (('plateau_haut', 7500, 0.7, -1.5),),
    'violoncelle_seul': (('cloche', 210, 0.8, -1.5), ('cloche', 2600, 0.8, 2.0), ('cloche', 2650, 4.0, -6.0), ('plateau_haut', 6000, 0.7, 2.0)),
    'violoncelles_spic': (('cloche', 250, 0.8, -2.0), ('cloche', 3000, 0.8, 2.5)), 'cor': (('cloche', 500, 0.8, -1.0),),
    'trompette': (('cloche', 1100, 0.9, -1.0), ('plateau_haut', 6000, 0.7, -2.0)), 'trombone': (('cloche', 300, 0.8, -2.0),), 'tuba': (('cloche', 160, 0.8, -2.0),),
    'grande_peau': (('cloche', 60, 0.8, 1.5), ('cloche', 260, 0.9, -3.0)), 'taiko': (('cloche', 240, 0.8, -2.0), ('cloche', 3500, 0.8, 1.5)),
    'accordeon': (('cloche', 1800, 0.8, -2.0), ('plateau_haut', 5000, 0.7, -3.0)), 'cornemuse': (('cloche', 2600, 0.8, -4.0), ('plateau_haut', 5000, 0.7, -5.0)),
    'piano': (('cloche', 280, 0.8, -1.5), ('plateau_haut', 5000, 0.7, 1.0)),
}
VIBRATO = {'violons': (4, 5.4, 0.4), 'violoncelles': (5, 5.1, 0.4), 'violon_seul': (12, 5.3, 0.35), 'flute': (13, 5.3, 0.3), 'hautbois': (12, 5.4, 0.35),
           'cor_anglais': (13, 5.0, 0.45), 'clarinette': (5, 5.0, 0.5), 'basson': (8, 5.0, 0.4), 'flute_a_bec': (8, 5.0, 0.4), 'ocarina': (8, 4.8, 0.4),
           'shakuhachi': (20, 4.4, 0.5), 'cor': (3, 4.8, 0.6), 'trompette': (5, 5.2, 0.6)}
FORCE = {'X': 0.17, 'x': 0.0, 'o': -0.16, '-': -0.28}


class Cadre(Morceau):
    """Une boucle et sa grille : « Dsus2:4 | G/B:2 C:2 | … ». Une mesure sans durée dure toute la mesure."""

    def __init__(self, nom: str, titre: str, tempo: float, grille: str, *, mesure: int = 4, boucle: bool = True, **k):
        self.grille: list[tuple[float, float, str]] = []
        t = 0.0
        barres = [b for b in grille.replace('\n', ' ').split('|') if b.strip()]
        for i, b in enumerate(barres):
            mots = b.split()
            debut = t
            for mot in mots:
                s, _, d = mot.partition(':')
                duree = float(d) if d else mesure / len(mots)
                self.grille.append((t, duree, s))
                t += duree
            if abs(t - debut - mesure) > 1e-6:
                raise FauteDePartition(f'{nom} : mesure {i + 1} de la grille fausse ({b.strip()})')
        super().__init__(nom, titre, tempo, len(barres), mesure=mesure, boucle=boucle, **k)

    def hors_accord(self, minimum: float = 1.5) -> list[str]:
        """Notes de mélodie posées longtemps à côté de leur accord : à garder seulement si c'est voulu."""
        sortie = []
        for p in self.pupitres:
            if p.couche == 'chant':
                for e in p.evenements:
                    s = self._accord_a(e.debut)
                    if e.duree >= minimum and s != '-' and e.hauteur % 12 not in accord(s)[0]:
                        sortie.append(f'mesure {e.debut / self.mesure + 1:.2f} : {p.nom}, {e.hauteur} sur {s}')
        return sortie

    def tenir(self, t: float, duree: float, h: int) -> float:
        """Raccourcit une note qui déborderait sur un accord qui la contredit d'un demi-ton (un do sur un si)."""
        for a, _, s in self.grille:
            if t + 1e-6 < a < t + duree - 1e-6:
                classes = accord(s)[0] if s != '-' else (h % 12,)
                if h % 12 not in classes and any((h - c) % 12 in (1, 11) for c in classes):
                    return a - t
        return duree

    # -- Pupitres -------------------------------------------------------------------------------

    def voix(self, nom: str, instrument: str, couche: str, role=None, *, effectif: int = 1, justesse: float | None = None, placement: float | None = None,
             place=None, options=None, egal=None, relache=None, **k) -> Pupitre:
        calme = instrument in ('cloche', 'timbales', 'grosse_caisse', 'grande_peau', 'coup', 'cymbale', 'verre', 'bois', 'fer')
        jeu = Jeu(instrument, effectif=effectif, justesse=(1.5 if calme else 4.0) if justesse is None else justesse,
                  placement=(0.004 if calme else 0.008) if placement is None else placement, vibrato=VIBRATO.get(instrument, (0.0, 5.2, 0.35)),
                  relache=relache, options=dict(options or {}))
        return self.pupitre(nom, jeu, couche, place or PLACES.get(instrument, (0.0, 9.0)), egal=TIMBRES.get(instrument, ()) if egal is None else egal, role=role, **k)

    def _portions(self, mesures):
        """Les accords de la grille compris entre deux mesures (incluses)."""
        a, b = (1, self.mesures) if mesures is None else mesures
        for t, d, s in self.grille:
            if (a - 1) * self.mesure - 1e-6 <= t < b * self.mesure - 1e-6 and s != '-':
                yield t, d, s

    def _temps(self, t: float) -> float:
        return t / self.mesure + 1

    def nappe(self, p: Pupitre, nuance: float = 0.38, *, voix: int = 2, centre: float = 60, mesures=None, forme=SOUFFLET, bas: int = 0, haut: int = 127,
              couleur: dict[str, str] | None = None) -> Pupitre:
        """Tient la grille en déplaçant chaque voix le moins possible. `couleur` remplace un accord par un autre pour ce pupitre seul."""
        portions = [(t, d, (couleur or {}).get(s, s)) for t, d, s in self._portions(mesures)]
        i = 0
        while i < len(portions):   # une suite continue d'accords forme une phrase
            j = i + 1
            while j < len(portions) and abs(portions[j - 1][0] + portions[j - 1][1] - portions[j][0]) < 1e-6:
                j += 1
            p.accords(self._temps(portions[i][0]), ' '.join(f'{s}:{d}' for _, d, s in portions[i:j]), nuance, voix=voix, centre=centre, forme=forme, bas=bas, haut=haut)
            i = j
        return p

    def rythme(self, motif: str, mesures=None):
        """Lit « X..x..o. | x.x. » : une chaîne par mesure, reprise en boucle ; rend (temps, durée d'une case, force)."""
        a, b = (1, self.mesures) if mesures is None else mesures
        barres = [''.join(m.split()) for m in motif.split('|') if m.strip()]
        for m in range(a, b + 1):
            cases = barres[(m - a) % len(barres)]
            pas = self.mesure / len(cases)
            for i, c in enumerate(cases):
                if c in FORCE:
                    yield (m - 1) * self.mesure + i * pas, pas, FORCE[c]

    def _accord_a(self, t: float) -> str:
        for a, d, s in self.grille:
            if a - 1e-6 <= t < a + d - 1e-6:
                return s
        return '-'

    def basses(self, p: Pupitre, motif: str = 'x', nuance: float = 0.45, *, centre: int = 38, tenue: float = 1.0, mesures=None, quinte: str = '') -> Pupitre:
        """Basse rythmée sur la grille. `quinte` : cases (numéros) où elle saute à la quinte ou à l'octave."""
        sauts = {int(q) for q in quinte.split()} if quinte else set()
        evs = list(self.rythme(motif, mesures))
        for i, (t, pas, f) in enumerate(evs):
            s = self._accord_a(t)
            if s == '-':
                continue
            b = b0 = basse(s, centre)
            if round((t % self.mesure) / pas) in sauts:
                q = next((h for h in (b + 7, b + 5, b + 12) if h % 12 in accord(s)[0]), b)
                b = q
            suite = evs[i + 1][0] - t if i + 1 < len(evs) else self.mesures * self.mesure - t
            # Une basse ne déborde jamais sur un accord qui a une autre basse : ce serait la seule vraie faute d'oreille.
            limite = next((a for a, _, s2 in self.grille if a > t + 1e-6 and (s2 == '-' or basse(s2, centre) != b0)), 1e9) - t
            d = min(min(suite, 2 * self.mesure) * tenue, limite)
            p.tient(self._temps(t), d, [b], nuance + f, forme=PLAT if d < 1.5 else SOUFFLET, vif=d < 1.0)
        return p

    # Les couleurs qui frottent d'un demi-ton restent aux nappes et aux mélodies : un arpège les ferait sonner côte à côte.
    SIMPLES = {'Am9': 'Am7', 'Cmaj7': 'C'}

    def echelle(self, symbole: str, centre: int, taille: int = 12) -> list[int]:
        """La basse, puis les notes de l'accord en montant."""
        symbole = self.SIMPLES.get(symbole, symbole)
        classes = accord(symbole)[0]
        b = basse(symbole, centre)
        return [b] + [h for h in range(b + 3, b + 60) if h % 12 in classes][:taille]

    def arpege(self, p: Pupitre, motif: str, nuance: float = 0.42, *, pas: float = 0.5, centre: int = 50, tenue: float = 2.2, mesures=None, accent: int = 4,
               silences=(), couleur: dict[str, str] | None = None) -> Pupitre:
        """Accords brisés. `motif` donne des rangs dans l'accord (« 0 2 3 4 - 3 ») ; « - » se tait."""
        rangs = motif.split()
        for t, d, s in self._portions(mesures):
            e = self.echelle((couleur or {}).get(s, s), centre)
            for k in range(int(round(d / pas))):
                r = rangs[int(round((t % (len(rangs) * pas)) / pas) + k) % len(rangs)]
                u = t + k * pas
                if r == '-' or any(a - 1e-6 <= u < b - 1e-6 for a, b in silences):
                    continue
                for q in r.split('+'):
                    h = e[min(int(q), len(e) - 1)]
                    p.tient(self._temps(u), self.tenir(u, pas * tenue, h), [h], nuance + (0.06 if k % accent == 0 else 0), forme=PLAT, vif=pas < 0.4)
        return p

    def ostinato(self, p: Pupitre, motif: str, notes: str, nuance: float = 0.5, *, centre: int = 45, tenue: float = 0.8, mesures=None) -> Pupitre:
        """Une figure rythmique sur les notes de l'accord : `motif` dit quand, `notes` dit lesquelles (rangs, en boucle)."""
        rangs = [int(r) for r in notes.split()]
        k, avant = 0, None
        for t, pas, f in self.rythme(motif, mesures):
            s = self._accord_a(t)
            if s == '-':
                continue
            m = int(t // self.mesure)
            if m != avant:
                k, avant = 0, m
            e = self.echelle(s, centre)
            h = e[min(rangs[k % len(rangs)], len(e) - 1)]
            p.tient(self._temps(t), self.tenir(t, pas * tenue, h), [h], nuance + f, forme=PLAT, vif=True)
            k += 1
        return p

    def tambour(self, p: Pupitre, motif: str, nuance: float = 0.55, *, note: str | int = 'D2', mesures=None, duree: float = 1.0) -> Pupitre:
        for t, _, f in self.rythme(motif, mesures):
            p.tient(self._temps(t), duree, [note], nuance + f, forme=PLAT, vif=True)
        return p

    def tierce(self, instrument: str = 'verre', nuance: float = 0.36, *, note: str = 'F#5') -> Pupitre:
        """La couche d'après : la note de Halmyre, posée là où l'accord de ré l'attendait depuis le début."""
        p = self.voix('la note de Halmyre', instrument, 'tierce', 'reponse', envoi=3)
        pose = False
        for t, d, s in self._portions(None):
            if s[0] == 'D' and d >= 2:
                p.tient(self._temps(t), d, [note], nuance)
                pose = True
        if not pose:
            raise FauteDePartition(f'{self.nom} : aucun accord de ré pour recevoir la tierce')
        return p


def serment_dans(p: Pupitre, mesure: float, pas: float = 1.0, nuance: float = 0.5, octave: int = 0, **k) -> Pupitre:
    """Cite les huit temps, blanc compris."""
    return p.chante(mesure, f'D4:{pas} -:{pas} G4:{pas} E4:{pas} A4:{pas} C5:{pas} B4:{pas} D5:{pas}', nuance, octave=octave, **k)
