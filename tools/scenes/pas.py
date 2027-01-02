"""Le pas d'Oréa : ce que sa marche fait au quai, calculé depuis l'heure, sans rien retenir.

    python tools/scenes/pas.py            vérifie les promesses du calcul, puis les dit

Un pied se pose toutes les huit secondes. Tout ce qui pend, flotte ou tient debout lit le même nombre : le temps
passé depuis le dernier pas. Quand Oréa s'arrête, aucun cas spécial : le dernier pas vieillit, et tout s'éteint.
Le module n'a besoin que de Python : il tourne tel quel dans l'éditeur d'Unreal. Jumeau : native/scenes/gait.h.
Repère : x vers l'est, y vers le nord, z en haut, mètres, secondes, degrés. Oréa marche vers l'ouest.
"""
import math

PERIODE = 8.0          # un pied toutes les huit secondes
MEMOIRE = 10.0         # au-delà, une chose qui balançait est tout à fait immobile
FROTTEMENT = .45       # par seconde, au crochet
ELAN_PAS = .20         # m/s rendus au quai par un pied qui se pose
ELAN_ARRET = .42       # m/s perdus d'un coup quand la marche cesse
CREUX = .35            # m, de la mer au quai, de part et d'autre du milieu
ROULIS = .35           # degrés
ONDE = 90.0            # m/s : le pas traverse le quai d'ouest en est
OUEST = -175.0         # m, là où l'onde commence


class Marche:
    """« arret » est l'instant du pas qui ne vient pas. Sans lui, Oréa marche toujours."""
    def __init__(self, arret=None):
        if arret is not None and abs(arret / PERIODE - round(arret / PERIODE)) > 1e-9:
            raise ValueError("Oréa s'arrête à l'instant où un pas était dû")
        self.arret = arret

    def elans(self, t):
        """Les élans encore sensibles : (temps passé, vitesse donnée)."""
        fin = t if self.arret is None else min(t, self.arret - PERIODE)
        k = math.floor(fin / PERIODE)
        while t - k * PERIODE < MEMOIRE:
            yield t - k * PERIODE, ELAN_PAS
            k -= 1
        if self.arret is not None and 0 <= t - self.arret < MEMOIRE:
            yield t - self.arret, ELAN_ARRET

    def age(self, t):
        """Secondes depuis le dernier pas posé."""
        k = math.floor(t / PERIODE)
        if self.arret is not None:
            k = min(k, round(self.arret / PERIODE) - 1)
        return t - k * PERIODE

    def onde(self, x):
        """Retard du pas à cet endroit du quai."""
        return (x - OUEST) / ONDE

    def balance(self, t, longueur, frottement=FROTTEMENT):
        """Angle d'une chose pendue, en degrés, positif vers l'ouest. « longueur » : du crochet au centre de la chose."""
        w = math.sqrt(9.81 / longueur)
        reste = math.exp(-frottement * MEMOIRE)
        a = 0.0
        for s, elan in self.elans(t):
            a += elan / (longueur * w) * (math.exp(-frottement * s) - reste) / (1 - reste) * math.sin(w * s)
        return math.degrees(a)

    def hauteur(self, t):
        """Hauteur du quai au-dessus de son milieu, en mètres, vue de la mer. Le pied se pose au plus bas."""
        if self.arret is not None and t >= self.arret:
            return -CREUX
        return -CREUX * math.cos(2 * math.pi * t / PERIODE)

    def roulis(self, t):
        """Inclinaison du quai, en degrés : un pas à gauche, un pas à droite."""
        if self.arret is not None and t >= self.arret:
            u = t - self.arret
            sens = math.cos(math.pi * self.arret / PERIODE)
            return ROULIS * math.pi / PERIODE * sens * u * math.exp(-u / .5)
        return ROULIS * math.sin(math.pi * t / PERIODE)

    def genoux(self, t, retard=0.0):
        """De 0 à 1 : la flexion qui avale le pas. Ceux d'Oréa partent 0,35 s avant lui, les nouveaux venus 0,30 s trop tard.

        Le corps attend le pas suivant : il plie aussi pour celui qui ne viendra pas."""
        u = t - retard
        s = u - round(u / PERIODE) * PERIODE
        if self.arret is not None and u - s > self.arret:
            return 0.0
        if s < -.35 or s > .70:
            return 0.0
        k = (s + .35) / .45 if s < .10 else 1 - (s - .10) / .60
        return k * k * (3 - 2 * k)

    def souffle(self, t):
        """Le vent de la marche, de 0 à 1 et un peu plus : c'est lui qui gonfle la voile."""
        if self.arret is not None and t >= self.arret:
            u = (t - self.arret) / 1.0
            return max(0.0, 1 - u) ** 2 * (1 + 2 * u) if u < 1 else 0.0
        return 1 - .12 * math.cos(2 * math.pi * t / PERIODE - .9) * (1 if self.arret is None else min(1, (self.arret - t) / 1.5))


# Les coups viennent d'en dessous : le rond part du centre du verre. Un pas secoue le verre : le rond part du bord.
def rond(age, rayon, du_centre, vitesse=.34):
    """(rayon du rond, force de 0 à 1) dans un verre, une flaque ou un seau ; rien après 1,6 s."""
    if age < 0 or age > 1.6:
        return 0.0, 0.0
    parcouru = age * vitesse / rayon
    aller = parcouru % 2
    r = aller if aller <= 1 else 2 - aller
    return rayon * (r if du_centre else 1 - r), (1 - age / 1.6) ** 2


def verifier():
    m, sans_fin = Marche(80.0), Marche()
    for t in (0, 3.3, 41.7, 71.999, 79.5):
        assert abs(m.balance(t, .5) - sans_fin.balance(t, .5)) < 1e-12, "rien ne doit annoncer l'arrêt"
        assert abs(m.hauteur(t) - sans_fin.hauteur(t)) < 1e-12 and abs(m.roulis(t) - sans_fin.roulis(t)) < 1e-12
    assert m.age(79.9) < 8 and abs(m.age(80) - 8) < 1e-9 and abs(m.age(120) - 48) < 1e-9
    for l in (.18, .25, .5, .9):  # la même courbe partout, sans saut, et plus rien dix secondes après
        pas = .002
        saut = max(abs(m.balance(i * pas + pas, l) - m.balance(i * pas, l)) for i in range(int(75 / pas), int(92 / pas)))
        assert saut < 2 * .002 * math.degrees(ELAN_ARRET / l), f"à-coup de {saut:.2f} degré à {l} m"  # jamais plus vite que l'élan reçu
        assert all(m.balance(t, l) == 0 for t in (90.01, 95, 119)), "après dix secondes, tout est immobile"
        assert max(abs(m.balance(86 + i * .01, l)) for i in range(400)) < 1.1
    assert m.genoux(79.9) > .9 * sans_fin.genoux(79.9) > .5, "le corps attend encore le pas"
    assert all(m.genoux(t) == 0 for t in (81, 87.9, 88, 96)), "personne ne plie pour le pas d'après"
    assert m.hauteur(80 - 1e-6) - m.hauteur(80) < 1e-9 and abs(m.roulis(80 - 1e-6) - m.roulis(80)) < 1e-6
    assert m.souffle(79.999) > .95 and m.souffle(81) == 0
    assert rond(.01, .04, True)[0] < .01 < .03 < rond(.01, .04, False)[0]
    fort = max(abs(m.balance(80 + i * .01, .5)) for i in range(200))
    avant = max(abs(m.balance(64 + i * .01, .5)) for i in range(800))
    print(f"Lanterne de 50 cm : {avant:.1f} degrés à chaque pas, {fort:.1f} à l'arrêt, {max(abs(m.balance(86 + i * .01, .5)) for i in range(100)):.2f} six secondes après, 0 à dix.")


if __name__ == "__main__":
    verifier()
