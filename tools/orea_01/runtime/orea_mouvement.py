"""Oréa • présentation des déplacements. Toutes les distances sont en centimètres."""
from dataclasses import dataclass
from math import atan2, cos, degrees, sin, radians, hypot, exp, isfinite, pi
from statistics import median

# Repère de la capsule, avant et droite.
AXES = {'Fwd': (1, 0), 'Right': (0, 1), 'Bwd': (-1, 0), 'Left': (0, -1)}
# Un profil est une famille d'animations calibrée, pas un héros. Le Voyageur porte un corps
# de Kwang et partage son squelette : il emprunte son profil. Une voie absente de cette table
# garde le lecteur de base, par choix et non par échec.
REPOS = {'Kwang': 'Idle', 'Yin': 'Idle_Combat'}
PROFILS = {'Kwang': 'Kwang', 'Yin': 'Yin', 'Voyageur': 'Kwang'}
SAUTS = ('Jump_Start', 'Jump_Apex', 'Jump_Land')
RACINE = '/Game/Orea/Astra/Anim/'


def sequences(profil):
    return [REPOS[profil], *SAUTS, *('Jog_' + d + s for d in AXES for s in ('', '_Start', '_Stop'))]


def direction(vx, vy, yaw, precedent):
    angle = radians(yaw)
    av = vx*cos(angle) + vy*sin(angle)
    dr = -vx*sin(angle) + vy*cos(angle)
    scores = {k: av*x + dr*y for k, (x, y) in AXES.items()}
    candidat = max(scores, key=scores.get)
    # La diagonale garde sa direction précédente dans une fenêtre d'environ 6 degrés.
    if precedent in scores and scores[candidat]-scores[precedent] <= .15*hypot(vx, vy):
        return precedent
    return candidat


def tournure(vx, vy, yaw, cap):
    """Angle entre la course réelle et celle de l'animation jouée, en degrés vers la droite.

    Quatre animations ne couvrent que quatre directions. En diagonale, le corps tourne du reste de l'angle :
    sans cela, les pieds partent de travers et glissent sur tout l'appui.
    """
    avant, droite = AXES[cap]
    return tour(degrees(atan2(vy, vx)-atan2(droite, avant))-yaw)


def plages(piste, hz, allure, marge=3.):
    """Suites d'instants où le pied porte : près de son point bas et presque arrêté sur le sol."""
    bas = min(z for _, z in piste)
    suite, trouvees = [], []
    for i in range(1, len(piste)):
        recul = (piste[i-1][0]-piste[i][0])*hz
        if max(piste[i-1][1], piste[i][1]) <= bas+marge and abs(recul-allure) < .45*allure:
            suite = suite or [i-1]
            suite.append(i)
        else:
            trouvees.append(suite)
            suite = []
    trouvees.append(suite)
    return [s for s in trouvees if len(s) >= 3 and (s[-1]-s[0])/hz >= .05]


def mesurer_cycle(duree, pistes):
    """Pistes gauche/droite échantillonnées uniformément, dernier instant inclus.
    Par pied, couples (projection sur le cap relative à la racine, hauteur).
    Le pied porteur recule par rapport au bassin. Les phases de retour sont exclues.
    La médiane des reculs donne un premier ordre de grandeur : la pose et l'envol du pied, plus lents,
    la tirent vers le bas. L'allure retenue est celle qui laisse les pieds porteurs le plus immobiles.
    """
    if not isfinite(duree) or duree <= 0 or len(pistes) != 2:
        raise ValueError('Cycle manquant')
    vitesses = []
    for piste in pistes:
        if len(piste) < 12 or not all(isfinite(a) and isfinite(z) for a, z in piste):
            raise ValueError('Piste de pied invalide')
        bas = min(z for _, z in piste)
        hz = (len(piste)-1)/duree
        appuis = [(a-b)*hz for (a, z), (b, h) in zip(piste, piste[1:])
                  if max(z, h) <= bas+4 and (a-b)*hz > 30]
        if len(appuis) < 3:
            raise ValueError('Appui insuffisant')
        vitesses.append(median(appuis))
    depart = median(vitesses)
    if not 60 < depart < 1300 or abs(vitesses[0]-vitesses[1]) > .45*depart:
        raise ValueError('Foulée incohérente')

    def glisse(allure, appuis):
        total = 0.
        for piste, hz, suite in appuis:
            au_sol = [piste[i][0]+allure*i/hz for i in suite]
            total += max(au_sol)-min(au_sol)
        return total/len(appuis)

    allure = depart
    for _ in range(3):
        appuis = [(piste, (len(piste)-1)/duree, suite) for piste in pistes
                  for suite in plages(piste, (len(piste)-1)/duree, allure)]
        if not appuis:
            return depart*duree
        # Recherche bornée à un quart autour du premier ordre de grandeur, au demi-pour-cent.
        essais = [depart*(1+k/200) for k in range(-50, 51)]
        suivante = min(essais, key=lambda v: (round(glisse(v, appuis), 6), abs(v-depart)))
        if suivante == allure:
            break
        allure = suivante
    return allure*duree


class Cadence:
    """Combien durera l'image suivante ? La médiane des neuf dernières.

    Les cibles des pieds servent une image plus tard. Prolonger le geste d'autant que l'image passée le lance trop
    loin juste après un à-coup, quand une image a duré trois fois les autres : 15 cm de trop en pleine course.
    """
    def __init__(self):
        self.durees = []

    def part(self, dt):
        """L'image suivante comparée à celle qui vient de passer, qui a duré `dt`."""
        if dt <= 0.:
            return 1.
        self.durees = [*self.durees[-8:], dt]
        return sorted(self.durees)[(len(self.durees)-1)//2]/dt


class Ancre:
    """Tient un pied porteur là où il s'est posé, et le relâche sans à-coup.

    Un pied se pose sur le talon, bascule, puis pousse sur la pointe. Une cheville clouée ferait donc
    glisser la semelle : c'est le point qui touche le sol qui est tenu, et la cheville tourne autour.

    Tout est en monde, en centimètres. Un corps attaché à la capsule avance avant que le graphe n'évalue
    sa pose : la cible est alors le point voulu. Un corps replacé après coup par le script a une image de
    retard : la cible retire ce déplacement, sinon le pied file d'une image de course vers l'avant.
    """
    PRISE, LACHE = 3., 4.5
    BASCULE = 1.
    ECART = 9.
    RETOUR = .07

    def __init__(self, attache=False):
        self.attache = attache
        self.oublier()

    def oublier(self):
        self.cheville = self.points = self.hauteurs = self.prevues = self.base = self.point = self.porteur = None
        self.reste = (0., 0.)

    def avancer(self, dt, cheville, contacts, base, tenir, part=1.):
        """`cheville` vient de l'animation seule. Rend sa cible, x, y et z.

        `contacts` décrit le talon puis la pointe : place dans l'animation, hauteur au-dessus de sa
        position au repos, place réellement affichée. Le pied est pris là où on le voit, donc sans saut.
        `prevues` garde la hauteur de ces deux points à l'image suivante. `base` est la place du corps, x, y et z :
        le sol, lui, ne monte ni ne descend avec le corps, et la hauteur visée ne prolonge donc que le geste.
        `part` est la durée prévue de l'image suivante, comparée à `dt`.
        """
        points, hauteurs = [c[0] for c in contacts], [c[1] for c in contacts]
        cheville_avant, avant, hautes, base_avant = self.cheville, self.points, self.hauteurs, self.base
        self.cheville, self.points, self.hauteurs, self.base = cheville, points, hauteurs, base
        self.prevues = hauteurs
        if (avant is None or not 0. < dt < .12
                or hypot(base[0]-base_avant[0], base[1]-base_avant[1]) > 150.):
            # Première image, longue pause ou téléportation : aucune vitesse connue.
            self.point, self.reste = None, (0., 0.)
            return cheville
        pas = [a-b for a, b in zip(base, base_avant)]
        bas = min(range(len(contacts)), key=lambda k: contacts[k][1])
        if self.point is not None:
            if contacts[bas][1] < contacts[self.porteur][1]-self.BASCULE:
                self.porteur, self.point = bas, contacts[bas][2]
            ici = points[self.porteur]
            ecart = (self.point[0]-ici[0], self.point[1]-ici[1])
            if tenir and contacts[self.porteur][1] < self.LACHE and hypot(*ecart) <= self.ECART:
                self.reste = ecart
            else:
                self.point = None
        elif tenir and contacts[bas][1] < self.PRISE:
            elan = hypot(points[bas][0]-avant[bas][0], points[bas][1]-avant[bas][1])
            vu = contacts[bas][2]
            ecart = (vu[0]-points[bas][0], vu[1]-points[bas][1])
            if elan/dt < 60.+.4*hypot(*pas)/dt and hypot(*ecart) <= self.ECART:
                self.porteur, self.point, self.reste = bas, vu, ecart
        # La cible sert à l'image suivante : l'animation y est prolongée d'une image.
        suite = [c+part*(c-a) for c, a in zip(cheville, cheville_avant)]
        suite[2] -= part*pas[2]
        self.prevues = [h+part*(h-a) for h, a in zip(hauteurs, hautes)]
        if self.point is None:
            fonte = exp(-dt/self.RETOUR)
            self.reste = (self.reste[0]*fonte, self.reste[1]*fonte)
            x, y = suite[0]+self.reste[0], suite[1]+self.reste[1]
        else:
            ici, avant = points[self.porteur], avant[self.porteur]
            ecart = [self.point[k]-ici[k]-part*(ici[k]-avant[k]) for k in (0, 1)]
            # L'animation repart : la jambe la suit au lieu de s'étirer derrière elle.
            court = min(1., self.ECART/max(hypot(*ecart), 1e-6))
            x, y = suite[0]+ecart[0]*court, suite[1]+ecart[1]*court
        if not self.attache:
            x, y, suite[2] = x-part*pas[0], y-part*pas[1], suite[2]-part*pas[2]
        return x, y, suite[2]


def tour(angle):
    """Le même angle entre -180 et 180 degrés."""
    return (angle+180.) % 360.-180.


class Pivot:
    """Le corps et les pieds d'un héros immobile pendant que la visée tourne.

    Un héros debout suit la visée : sans rien faire, ses semelles patinent en rond. Ici le corps garde son cap,
    puis se retourne en deux pas quand la visée s'en écarte. Un pied se lève et va droit à sa place d'arrivée,
    puis l'autre. Le côté où il tourne part le premier, donc les jambes ne se croisent pas.

    Un pied posé garde aussi son propre cap. Quand le corps le dépasse de plus d'OUVERTURE, la cheville ne suit
    plus : le pied tourne alors sur sa pointe, talon levé, comme le fait une vraie personne.
    """
    SEUIL, DUREE = 50., .44
    # Un geste demande d'être face à la visée tout de suite.
    SEUIL_GESTE, DUREE_GESTE = 8., .28
    LEVEE = 6.
    LIMITE = 110.
    # Écart le plus grand entre un pied et le corps, et angle du talon levé, en degrés.
    OUVERTURE, TALON = 55., 12.
    # Au-delà, le corps reviendrait en arrière pendant le second pas.
    AVANCE = .6875

    def __init__(self):
        self.oublier()

    def oublier(self):
        self.cap = self.vise = self.temps = None

    def avancer(self, dt, vise, cap, geste=False):
        """Rend le cap du corps. `cap` est celui qu'il montre, lu seulement à l'arrivée au repos."""
        if self.cap is None:
            self.vise, self.cap, self.temps = vise, vise+tour(cap-vise), None
            # Pour le pied gauche puis le droit : cap où il s'est posé, et cap qu'il montre.
            self.poses, self.caps = [self.cap]*2, [self.cap]*2
        self.vise += tour(vise-self.vise)
        ecart = self.vise-self.cap
        if self.temps is None and abs(ecart) > (self.SEUIL_GESTE if geste else self.SEUIL):
            self.temps, self.depart, self.arrivee = 0., self.cap, self.vise
            self.duree = self.DUREE_GESTE if geste else self.DUREE
            self.droite = ecart > 0.
            self.envols = [None, None]
        if self.temps is not None:
            self.temps += max(0., dt)
            part = min(1., self.temps/self.duree)
            if part < .5:
                # Tant que le premier pied est en l'air, sa place d'arrivée peut encore suivre la visée.
                self.arrivee = self.vise
            angle = self.arrivee-self.depart
            # Un grand tour avance davantage au premier pas : le pied qui se pose reste à portée du corps.
            milieu = min(self.AVANCE, max(.5, 1.-self.OUVERTURE/max(abs(angle), 1e-6)))
            self.cap = self.depart+angle*(doux(part)+(milieu-.5)*16.*(part*(1.-part))**2)
        self.cap = max(self.vise-self.LIMITE, min(self.vise+self.LIMITE, self.cap))
        if self.temps is not None:
            for i in (0, 1):
                p, voulu = self._part(i), self.caps[i]
                if p >= 1.:
                    self.poses[i] = voulu = self.arrivee
                elif p > 0.:
                    if self.envols[i] is None:
                        self.envols[i] = self.poses[i], voulu
                    voulu = self.envols[i][1]
                    voulu += (self.arrivee-voulu)*doux(p)
                self.caps[i] = max(self.cap-self.OUVERTURE, min(self.cap+self.OUVERTURE, voulu))
            if part >= 1.:
                self.temps = None
        return self.cap

    def _part(self, i):
        """Où en est le pas d'un pied : 0 avant, 1 une fois posé."""
        return min(1., max(0., 2.*self.temps/self.duree-(bool(i) != self.droite)))

    def pied(self, droit, pointe, base):
        """Où mettre la pointe d'un pied, de combien la lever, le tour du pied et l'angle de son talon.

        `pointe` est celle de l'animation, sous le cap que `avancer` vient de rendre. None quand elle suffit.
        """
        if self.cap is None:
            return None
        i, p = int(droit), 0. if self.temps is None else self._part(droit)
        if not 0. < p < 1. and self.poses[i] == self.caps[i] == self.cap:
            return None
        def sous(cap):
            x, y = tourner(pointe[0]-base[0], pointe[1]-base[1], cap-self.cap)
            return base[0]+x, base[1]+y
        def talon(pose, cap):
            return self.TALON*doux(min(1., abs(cap-pose)/self.TALON))
        ecart = self.caps[i]-self.cap
        if not 0. < p < 1.:
            return (*sous(self.poses[i]), 0., ecart, talon(self.poses[i], self.caps[i]))
        (x0, y0), (x1, y1), e = sous(self.envols[i][0]), sous(self.arrivee), doux(p)
        return x0+(x1-x0)*e, y0+(y1-y0)*e, self.LEVEE*sin(pi*p), ecart, talon(*self.envols[i])*(1.-e)


class Recalage:
    """Les deux pieds d'un héros qui vient de s'arrêter.

    La capsule s'arrête net, mais l'animation ramène encore ses pieds sous le corps, au ras du sol : ils
    glissaient d'un demi-mètre. Ici un pied au sol reste où on le voit. S'il est trop loin de sa place, il se
    lève et y va d'un pas, un pied après l'autre.
    """
    PRISE = 3.
    ECART, LOIN = 4., 45.      # cm : un pas part au-delà du premier, sans attendre l'autre pied au-delà du second
    DUREE, LEVEE = .17, 6.
    DEGRE = .2                 # cm comptés pour un degré de travers

    def __init__(self):
        self.oublier()

    def oublier(self):
        self.tenus, self.pas, self.restes = [None, None], [None, None], [None, None]

    def avancer(self, dt, i, cible, hauteur, vu, pivote=False, leve=False):
        """Où montrer la pointe d'un pied : x, y, cap, et la hauteur à ajouter à celle de l'animation.

        `cible` et `vu` sont sa place voulue et sa place affichée, en x, y et cap. Un demi-tour mène ce pied
        quand il `pivote`, posé ou levé : aucun pas ne part alors d'ici.
        """
        tenu = self.tenus[i]
        if tenu is None:
            # Un pied encore en l'air finit son pas dans l'animation.
            if hauteur >= self.PRISE:
                return (*cible, 0.)
            tenu = self.tenus[i] = vu
        if pivote and self.pas[i] is None and self.restes[i]:
            # Le petit écart qui restait suit le pied, et s'efface pendant qu'il est en l'air.
            fonte = exp(-dt/.05) if leve else 1.
            tenu = self.tenus[i] = tuple(c-e*fonte for c, e in zip(cible, self.restes[i]))
        ecart = self.restes[i] = [cible[0]-tenu[0], cible[1]-tenu[1], tour(cible[2]-tenu[2])]
        loin = hypot(ecart[0], ecart[1])+self.DEGRE*abs(ecart[2])
        if self.pas[i] is None and not pivote and loin > self.ECART and (self.pas[1-i] is None or loin > self.LOIN):
            self.pas[i] = 0., self.LEVEE*min(1., loin/15.)
        if self.pas[i] is None:
            return (*tenu, -max(0., hauteur))
        temps, haut = self.pas[i]
        part = min(1., (temps+max(0., dt))/self.DUREE)
        place = tuple(t+e*doux(part) for t, e in zip(tenu, ecart))
        self.pas[i] = part*self.DUREE, haut
        if part >= 1.:
            self.tenus[i], self.pas[i], self.restes[i] = place, None, [0., 0., 0.]
        return (*place, haut*sin(pi*part)-max(0., hauteur)*(1.-part))


def doux(x):
    return x*x*(3.-2.*x)


def tourner(x, y, angle):
    a = radians(angle)
    return x*cos(a)-y*sin(a), x*sin(a)+y*cos(a)


def tordre(v, avant, tour, talon):
    """Un point du pied, vu de la cheville, quand le talon se lève puis que le pied tourne. Angles en degrés.

    `avant` est la direction à plat de la cheville vers la pointe, longue de 1.
    """
    a, c, s = v[0]*avant[0]+v[1]*avant[1], cos(radians(talon)), sin(radians(talon))
    suite = a*c+v[2]*s-a
    return (*tourner(v[0]+suite*avant[0], v[1]+suite*avant[1], tour), v[2]*c-a*s)


def detordre(points, tour, talon):
    """L'inverse, pour le talon et la pointe affichés. Rend aussi la direction du pied sans sa torsion."""
    droits = [(*tourner(x, y, -tour), z) for x, y, z in points]
    x, y, _ = droits[-1]
    long = hypot(x, y)
    avant = (x/long, y/long) if long > 1e-3 else (1., 0.)
    return [tordre(v, avant, 0., -talon) for v in droits], avant


def angles(avant, tour, talon):
    """La même torsion en angles d'Unreal : roulis, tangage, lacet. `avant` est dans le repère du corps."""
    x, y, z = (tordre(v, avant, tour, talon) for v in ((1., 0., 0.), (0., 1., 0.), (0., 0., 1.)))
    return (degrees(atan2(-y[2], z[2])), degrees(atan2(x[2], hypot(x[0], x[1]))), degrees(atan2(x[1], x[0])))


def contacts(u, corps, pied):
    """La cheville affichée, puis le talon et la pointe : trois points du monde.

    Les modèles Paragon portent sous la semelle un repère d'accroche du même nom que l'os du pied, et c'est
    lui que rendent `get_socket_transform` et `get_bone_transform`. Seule cette fonction lit l'os lui-même.
    """
    def lire(os, x=0., y=0., z=0.):
        return corps.transform_from_bone_space(os, u.Vector(x, y, z), u.Rotator())[0]
    return lire(pied['os']), lire(pied['os'], *pied['talon']), lire(pied['pointe'])


def plancher(u, monde, x, y, z, ignores, dessus=39., dessous=38.):
    """Hauteur où une semelle repose, None sans sol. Une bille de 3 cm passe sur les joints entre deux pavés,
    où un simple rayon tomberait."""
    hit = u.SystemLibrary.sphere_trace_single_by_profile(
        monde, u.Vector(x, y, z+dessus), u.Vector(x, y, z-dessous), 3., 'Pawn', False, ignores,
        u.DrawDebugTrace.NONE, True)
    return hit.to_tuple()[4].z-3. if hit else None


# Jusqu'où un pied suit un sol plus haut ou plus bas que le corps : trois marches derrière, dans une descente.
HAUT, BAS = 50., 44.
GARDE = 3.          # cm laissés entre une marche et un pied qui passe au-dessus
AVANCE = .04        # secondes : le pied se lève pour la marche où sa pointe arrive, avant d'être dedans


BASSIN = 24.        # cm dont le bassin peut descendre pour qu'un pied resté plus bas garde sa marche


def manque(hanche, cible, longueur, anime):
    """De combien abaisser la hanche pour que la jambe atteigne `cible`, en cm. Zéro si l'animation l'atteint déjà.

    La jambe garde un rien de pli. `anime` est la hauteur de la cheville dans l'animation : sur un sol plat la
    cible n'est pas plus basse qu'elle, et des pavés inégaux de deux centimètres ne font pas bouger le bassin.
    """
    cote = hypot(cible[0]-hanche[0], cible[1]-hanche[1])
    portee = (max(0., (.985*longueur)**2-cote*cote))**.5
    plus_bas = anime-cible[2]
    return min(1., max(0., (plus_bas-2.)/3.))*max(0., min(plus_bas, hanche[2]-cible[2]-portee, BASSIN))


def levee(sols, hauteurs):
    """De combien relever un pied pour que son point le plus bas soit à sa hauteur voulue sur le vrai sol.

    `sols` et `hauteurs` donnent, pour le talon et la pointe, le sol et l'animation au-dessus de la base du
    corps. Une pointe qui pousse descend parfois sous le sol dans l'animation : elle est ramenée dessus.
    """
    return max(0., min(hauteurs))-min(h-s for h, s in zip(hauteurs, sols))


def cadence(distance, duree, vitesse):
    if not all(isfinite(v) and v > 0 for v in (distance, duree)) or not isfinite(vitesse):
        raise ValueError('Cadence sans mesure')
    return min(2.4, max(0., vitesse*duree/distance))


def poids_ik(distance, en_air):
    if en_air:
        return 0.
    return min(1., max(0., (1850.-distance)/950.))


def derive(points):
    """Écart horizontal maximal en cm entre deux relevés du même appui au sol."""
    if len(points) < 2:
        raise ValueError('Appui trop court')
    return max(hypot(a-x, b-y) for a, b in points for x, y in points)


@dataclass(frozen=True)
class Lecture:
    nom: str
    vitesse: float
    fondu: float
    boucle: bool


def transition(nom):
    """Temps d'entrée et répétition, communs au graphe et au pilote."""
    if nom in REPOS.values():
        return .16, True
    if nom in SAUTS:
        return (.075 if nom == 'Jump_Land' else .085), nom == 'Jump_Apex'
    if nom.startswith('Jog_'):
        if nom.endswith('_Start'):
            return .10, False
        if nom.endswith('_Stop'):
            return .115, False
        return .125, True
    raise ValueError('Pose de déplacement inconnue')


REPRISE = .15
# Au-dessus de cette allure, en cm/s, un geste de tout le corps ferait patiner les jambes.
MARCHE = 120.


class Pilote:
    def __init__(self, profil, mesures):
        self.repos = REPOS[profil]
        self.mesures = mesures
        self.cap = None
        self.clip = self.repos
        self.temps = 0.
        self.air = self.marche = False

    def avancer(self, dt, vx, vy, vz, yaw, air, action=None):
        vitesse = hypot(vx, vy)
        mobile = vitesse > (7 if self.marche else 17)
        cap = direction(vx, vy, yaw, self.cap) if mobile else self.cap
        course = 'Jog_' + (cap or 'Fwd')
        ancien = self.clip
        duree = self.mesures.get(ancien, {}).get('duree', 0.)
        age = self.temps + max(0., dt)
        nom, taux = self.repos, 1.
        if action:
            nom = action
        elif air:
            nom = 'Jump_Start' if vz > 120 and (not self.air or ancien == 'Jump_Start') else 'Jump_Apex'
        elif self.air or ancien == 'Jump_Land' and age < min(.14, duree*.6):
            nom = 'Jump_Land'
        elif mobile:
            depart = course + '_Start'
            if not self.marche or ancien == depart and age < min(.19, duree*.55):
                nom = depart
            else:
                nom = course
                m = self.mesures[nom]
                taux = cadence(m['distance'], m['duree'], vitesse)
        elif self.marche or ancien.endswith('_Stop') and age < min(.24, duree*.7):
            nom = course + '_Stop'
        self.clip, self.temps = nom, age if nom == ancien else 0.
        self.air, self.marche, self.cap = air, mobile, cap
        return Lecture(nom, taux, .065, False) if action else Lecture(nom, taux, *transition(nom))


class Animation:
    """Instance par incarnation. Le Blueprint de combat et la capsule restent inchangés."""
    def __init__(self, g):
        import json
        import unreal as u
        from pathlib import Path
        self.u = u
        self.corps = g.actor.skeletal_mesh_component
        self.voie = g.active
        self.profil = PROFILS[self.voie]
        self.temps = g.s.now
        self.indices = {nom: i for i, nom in enumerate(sequences(self.profil))}
        self.geste = None
        self.derniere_pose = self.derniere_cadence = None
        self.poids = [0., 0.]
        self.cibles = [None, None]
        self.gardes = [0., 0.]
        self.cadence = Cadence()
        # Descente du bassin en cm, et longueur de chaque jambe. None : Blueprint d'avant, sans bassin.
        self.bassin, self.chute, self.jambes, self.lieu = 0., 0., [None, None], None
        self.attente = self.tour = 0.
        self.pivot, self.recalage, self.fixe = Pivot(), Recalage(), False
        # Tour et talon levé montrés par chaque pied. None : ce Blueprint est antérieur et ne sait pas les tordre.
        self.torsions = [(0., 0.), (0., 0.)]
        self.cap = 0.
        # Instant où un geste de tout le corps a été lancé d'ici, None sinon.
        self.grand = None
        racine = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
        fichier = racine/'Orea/Astra/Anim'/('Foulees_'+self.profil+'.json')
        donnees = json.loads(fichier.read_text(encoding='utf-8'))
        # Le Blueprint et les séquences ne valent que pour le squelette sur lequel ils ont été calibrés.
        squelette = self.corps.skeletal_mesh_asset.get_editor_property('skeleton')
        if not squelette or squelette.get_path_name() != donnees.get('squelette'):
            raise RuntimeError(self.voie + ' ne porte pas le squelette du profil ' + self.profil)
        self.pilote = Pilote(self.profil, donnees['clips'])
        self.pieds = donnees['pieds']
        self.clips = {nom: u.load_asset(m['asset']) for nom, m in donnees['clips'].items()}
        self.clips.update({c.get_name(): c for c in g.anim[self.voie]})
        if any(not self.clips.get(k) for k in sequences(self.profil)):
            raise RuntimeError('Séquence manquante')
        abp = u.load_asset(RACINE+'ABP_Astra_'+self.profil)
        if not abp or not abp.generated_class():
            raise RuntimeError('Blueprint de déplacement manquant')
        changer = getattr(self.corps, 'set_anim_class', None) or self.corps.set_anim_instance_class
        changer(abp.generated_class())
        self.instance = self.corps.get_anim_instance()
        if not self.instance:
            raise RuntimeError('Instance absente')
        try:
            self.instance.get_editor_property('AstraTour0')
        except Exception:
            self.torsions = None
        try:
            self.instance.get_editor_property('AstraBassin')
        except Exception:
            self.bassin = None
        self.porteur = g.s.pawn
        try:
            attache = self.attacher(g.actor)
        except Exception:
            # Pris à moitié, le héros suivrait la capsule jusque dans le menu.
            self.detacher(g.actor)
            raise
        self.ancres = [Ancre(attache), Ancre(attache)]

    def attacher(self, acteur):
        """Le corps avance avec la capsule, avant l'évaluation de la pose : un point tenu au sol le reste."""
        garder = self.u.AttachmentRule.KEEP_WORLD
        acteur.attach_to_component(self.porteur.capsule_component, '', garder, garder, garder, False)
        self.corps.add_tick_prerequisite_component(self.porteur.character_movement)
        return acteur.get_attach_parent_actor() == self.porteur

    def detacher(self, acteur):
        """Au menu, le héros quitte le joueur et reprend sa place sur le quai."""
        self.fixer(False)
        garder = self.u.DetachmentRule.KEEP_WORLD
        self.corps.remove_tick_prerequisite_component(self.porteur.character_movement)
        acteur.detach_from_actor(garder, garder, garder)

    def fixer(self, oui):
        """Attaché à la capsule, le corps tournerait avec elle une image avant que le script ne le retienne."""
        if self.fixe != oui:
            # Sans cette fonction, le corps aurait une image de retard : mieux vaut cela que perdre tout le lecteur.
            getattr(self.corps, 'set_absolute', lambda *_: None)(False, oui, False)
            self.fixe = oui

    def sol(self, g, dt, air, tenir=False, arret=False):
        u, s = self.u, g.s
        base = g.actor.get_actor_location()
        distance = (u.GameplayStatics.get_player_camera_manager(s.world, 0).get_camera_location()-base).length()
        poids = poids_ik(distance, air)
        self.attente -= dt
        # Le corps avance encore d'autant avant la pose où ces cibles serviront.
        part = self.cadence.part(dt)
        elan = (part*(base.x-self.lieu[0]), part*(base.y-self.lieu[1])) if self.lieu and hypot(
            base.x-self.lieu[0], base.y-self.lieu[1]) < 150. else (0., 0.)
        self.lieu = base.x, base.y
        if poids and self.attente > 0.:
            return
        descente = 0.
        self.attente = .05 if distance > 900 else 0.
        # De loin les pieds ne sont relevés que vingt fois par seconde : rien n'y est tenu.
        proche = poids and distance <= 900
        if not (proche and arret):
            self._repartir()
        for i, pied in enumerate(self.pieds):
            facteur, sol, pas = 0., False, None
            cible, avant = self.cibles[i], (1., 0.)
            if poids:
                pos = self.corps.get_socket_location(pied['sonde'])
                hauteur = pos.z-base.z-pied['hauteur']
                x, y, z = pos.x, pos.y, pos.z
                if proche:
                    # La jambe garde l'orientation du pied : une fois sa torsion ôtée, le talon et la pointe de
                    # l'animation s'obtiennent en reportant le pied affiché sur la cheville de l'animation.
                    pivot, *touches = contacts(u, self.corps, pied)
                    bras, avant = detordre([(t.x-pivot.x, t.y-pivot.y, t.z-pivot.z) for t in touches],
                                           *(self.torsions[i] if self.torsions else (0., 0.)))
                    appuis = [((x+b[0], y+b[1]), z+b[2]-base.z-repos, (t.x, t.y))
                              for b, t, repos in zip(bras, touches, (0., pied['hauteur_pointe']))]
                    hauteur = min(a[1] for a in appuis)
                    x, y, z = self.ancres[i].avancer(dt, (x, y, z), appuis, (base.x, base.y, base.z), tenir, part)
                    prevues = self.ancres[i].prevues
                    pas = self.pivot.pied(pied['os'].endswith('_r'), appuis[1][0], (base.x, base.y))
                    if arret:
                        pas = self._recaler(dt, i, pas, appuis, avant, touches, pivot)
                        hauteur += pas[2]
                    if pas:
                        # Le pied tourne autour de sa pointe : la cheville et le talon prennent place autour d'elle.
                        px, py, leve, *torsion = pas
                        talon, pointe = (tordre(b, avant, *torsion) for b in bras)
                        pz = pos.z+bras[1][2]+leve
                        x, y, z = px-pointe[0], py-pointe[1], pz-pointe[2]
                        bras = [talon, pointe]
                        prevues = [z+talon[2]-base.z, pz-base.z-pied['hauteur_pointe']]
                    sous = [(x+b[0], y+b[1]) for b in bras]
                else:
                    sous, prevues = [(x, y)], [z-base.z-pied['hauteur']]
                sols = [plancher(u, s.world, *p, base.z, [s.pawn, g.actor], HAUT+6., BAS+6.) for p in sous]
                sol = all(p is not None and -BAS <= p-base.z <= HAUT for p in sols)
                if sol:
                    sols = [p-base.z for p in sols]
                    if proche and abs(sols[0]-sols[1]) > 5.:
                        # À cheval sur une arête : la semelle entre le talon et la pointe ne la traverse pas.
                        milieu = plancher(u, s.world, *(.5*(a+b) for a, b in zip(*sous)), base.z, [s.pawn, g.actor],
                                          HAUT+6., BAS+6.)
                        if milieu is not None and -BAS <= milieu-base.z <= HAUT:
                            sols.append(milieu-base.z)
                            prevues = [*prevues, .5*sum(prevues)]
                    # La jambe est déjà prise quand le pied touche : sinon il glisse encore deux images.
                    porte = max(0., min(1., (24.-hauteur)/12.))
                    # Un pied qui passe au-dessus d'une marche plus haute que le corps est levé juste ce qu'il faut.
                    garde = max(0., GARDE-min(h-s for h, s in zip(prevues, sols)))
                    vise, libre = garde, 0.
                    devant = [(a-b)*AVANCE/(part*dt) if dt > 0. else 0. for a, b in ((x, pos.x), (y, pos.y))]
                    if proche and not pas and self.ancres[i].point is None and hypot(*devant) > 150.*AVANCE:
                        loin = plancher(u, s.world, sous[1][0]+devant[0], sous[1][1]+devant[1], base.z,
                                        [s.pawn, g.actor], HAUT+6., BAS+6.)
                        # Une marche, pas une pente. Un pied qui ralentit pour se poser ne la regarde plus.
                        if loin is not None and loin-base.z <= HAUT and loin-base.z-sols[1] > 4.+.3*hypot(*devant):
                            vise = max(garde, GARDE-prevues[1]+loin-base.z)
                            libre = min(1., hypot(*devant)/(200.*AVANCE)-.75)
                    # Le pied monte vers cette marche en quelques images, et redescend de même.
                    self.gardes[i] += (vise-self.gardes[i])*(1.-exp(-dt/.015))
                    garde = self.gardes[i] = max(garde, self.gardes[i])
                    # Un bassin abaissé emporte le pied que rien ne tient : la jambe est prise plus tôt.
                    bas = GARDE-min(h-s for h, s in zip(prevues, sols))-(self.bassin or 0.)
                    facteur = poids*max(porte, min(1., max(garde, bas)/GARDE))
                    monte = porte*levee(sols, prevues)+(1.-porte)*garde
                    cible = u.Vector(pos.x+(x-pos.x)*porte, pos.y+(y-pos.y)*porte,
                                     z+monte+libre*max(0., garde-monte))
                    if proche and porte and self.bassin is not None:
                        descente = max(descente, porte*self._manque(i, pied['os'], cible, pos.z, elan))
            if not proche or not sol:
                self.ancres[i].oublier()
                self.gardes[i] = 0.
            if cible is not None and facteur:
                self.cibles[i] = cible
                self.instance.set_editor_property('AstraPied'+str(i), cible)
            # Une trace perdue ou un saut doit libérer le pied immédiatement.
            self.poids[i] = 0. if not facteur else self.poids[i]+(facteur-self.poids[i])*(1.-exp(-60.*dt))
            self.instance.set_editor_property('AstraPoids'+str(i), self.poids[i])
            if self.torsions:
                self._tordre(i, pas, avant, dt)
        if self.bassin is not None:
            # Un ressort sans rebond : il descend vite pour que le pied tienne, remonte plus lentement, et ne
            # change jamais de vitesse d'un coup, ce que l'œil lirait comme un à-coup du corps entier.
            raideur = 28. if -descente < self.bassin else 11.
            ecart = self.bassin+descente
            pousse = self.chute+raideur*ecart
            fonte = exp(-raideur*dt)
            suite, self.chute = min(0., -descente+(ecart+pousse*dt)*fonte), (self.chute-raideur*pousse*dt)*fonte
            if not descente and abs(suite) < .02:
                suite = self.chute = 0.
            if suite != self.bassin:
                self.bassin = suite
                self.instance.set_editor_property('AstraBassin', u.Vector(0., 0., suite))

    def _manque(self, i, os, cible, anime, elan):
        """Ce qui manque à cette jambe pour atteindre sa cible, hanche remise à sa hauteur d'animation."""
        lire = lambda nom: self.corps.transform_from_bone_space(nom, self.u.Vector(0., 0., 0.), self.u.Rotator())[0]
        hanche = lire(os.replace('foot', 'thigh'))
        if self.jambes[i] is None:
            genou, cheville = lire(os.replace('foot', 'calf')), lire(os)
            self.jambes[i] = sum(hypot(a.x-b.x, a.y-b.y, a.z-b.z) for a, b in ((hanche, genou), (genou, cheville)))
        return manque((hanche.x+elan[0], hanche.y+elan[1], hanche.z-self.bassin), (cible.x, cible.y, cible.z),
                      self.jambes[i], anime)

    def _recaler(self, dt, i, pas, appuis, avant, touches, pivot):
        """Le pas d'un pied à l'arrêt, par-dessus celui du demi-tour. Même forme que `Pivot.pied`."""
        x, y, leve, ecart, talon = pas or (*appuis[1][0], 0., 0., 0.)
        cap = degrees(atan2(avant[1], avant[0]))+ecart
        vu = touches[1].x, touches[1].y, degrees(atan2(touches[1].y-pivot.y, touches[1].x-pivot.x))
        if not self.torsions:
            vu = (*vu[:2], cap)
        x, y, montre, haut = self.recalage.avancer(dt, i, (x, y, cap), min(a[1] for a in appuis), vu,
                                                pas is not None, leve > 0.)
        return x, y, leve+haut, ecart+tour(montre-cap), talon

    def _repartir(self):
        """La course reprend les pieds là où l'arrêt les tenait, et cet écart fond en quelques images."""
        for ancre, cible, tenu in zip(self.ancres, self.cibles, self.recalage.tenus):
            if tenu is not None and cible is not None and ancre.cheville is not None:
                ancre.reste = cible.x-ancre.cheville[0], cible.y-ancre.cheville[1]
        self.recalage.oublier()

    def _tordre(self, i, pas, avant, dt):
        """Le tour du pied suit sa jambe. Un demi-tour interrompu par une course se défait sans à-coup."""
        fonte = exp(-dt/.05)
        tour, talon = [v*self.poids[i] for v in pas[3:]] if pas else [v*fonte for v in self.torsions[i]]
        if max(abs(tour), abs(talon)) < .05:
            tour = talon = 0.
        if (tour, talon) != self.torsions[i]:
            self.torsions[i] = tour, talon
            # Le modèle est orienté à -90 degrés de son cap.
            roulis, tangage, lacet = angles(tourner(*avant, 90.-self.cap), tour, talon)
            self.instance.set_editor_property('AstraTour'+str(i), self.u.Rotator(
                roll=roulis, pitch=tangage, yaw=lacet))

    def suivre(self, g, index, vitesse, air):
        dt = max(0., g.s.now-self.temps)
        self.temps = g.s.now
        # La pose de base avance également sous les montages. Un changement de
        # direction, une chute ou une réception n'interrompt donc jamais un geste.
        lecture = self.pilote.avancer(dt, vitesse.x, vitesse.y, vitesse.z,
                                      g.s.pawn.get_actor_rotation().yaw, air)
        inst = self.instance
        if self.derniere_pose != lecture.nom:
            inst.set_editor_property('AstraIndice', self.indices[lecture.nom])
            self.derniere_pose = lecture.nom
        if self.derniere_cadence != lecture.vitesse:
            inst.set_editor_property('AstraCadence', lecture.vitesse)
            self.derniere_cadence = lecture.vitesse

        # Relais transitoire des seuls clips historiques. Ne jamais remplacer un
        # montage de présentation ni rejouer son début à la fin de l'occupation.
        geste = index if index in (5, 6, 7) else None
        corps = inst.is_slot_active('DefaultSlot')
        haut = inst.is_slot_active('UpperBody')
        allure = hypot(vitesse.x, vitesse.y)
        court = allure > MARCHE
        if geste != 7:
            self.grand = None
        if geste is not None and geste != self.geste and not (corps or haut):
            slot = 'DefaultSlot' if geste == 7 and not court else 'UpperBody'
            self.jouer(g, geste, slot)
            corps, haut = slot == 'DefaultSlot', slot == 'UpperBody'
            self.grand = g.s.now if corps else None
        elif self.grand is not None and corps and court:
            # Le héros part en courant au milieu d'un geste de tout le corps : ses jambes lui sont rendues.
            self.jouer(g, geste, 'UpperBody', -1., g.s.now-self.grand)
            corps, haut, self.grand = False, True, None
        self.geste = geste
        # Un geste garde le héros face à sa visée. Le reste du temps, il se tourne vers sa course.
        libre = lecture.nom.startswith('Jog_') and not (corps or haut or air)
        yaw = g.s.pawn.get_actor_rotation().yaw
        pose = lecture.nom == self.pilote.repos and not (corps or air)
        self.fixer(pose)
        if pose:
            self.tour = self.pivot.avancer(dt, yaw, yaw+self.tour, haut)-self.pivot.vise
        else:
            self.pivot.oublier()
            # Presque arrêté, le héros n'a plus de direction de course : il garde son tour jusqu'au repos.
            voulu = 0. if not libre else tournure(vitesse.x, vitesse.y, yaw, self.pilote.cap) if allure > 17. else self.tour
            self.tour += ((voulu if abs(voulu) <= 60. else 0.)-self.tour)*(1.-exp(-12.*dt))
        if pose or abs(self.tour) > .05:
            # Le quai remet le corps face à la visée à chaque image, modèle tourné de -90 degrés.
            g.actor.set_actor_rotation(self.u.Rotator(roll=0., pitch=0., yaw=yaw-90.+self.tour), True)
        self.cap = yaw+self.tour
        # L'IK se trouve en amont des deux emplacements. Même pendant le fondu
        # de sortie, elle ne peut donc pas corriger les pieds d'un montage.
        arret = lecture.nom == self.pilote.repos or lecture.nom.endswith('_Stop')
        self.sol(g, dt, air or corps, lecture.nom.startswith('Jog_'), arret)
        g.last = index

    def jouer(self, g, geste, slot, *depart):
        if not self.instance.play_slot_animation_as_dynamic_montage(
                g.anim[self.voie][geste], slot, .065, REPRISE, 1., 1, *depart):
            raise RuntimeError('Geste de la galerie refusé')


def quitter(g):
    """Le lecteur de base place le héros lui-même : le corps quitte la capsule avant de lui être rendu."""
    astra, g._astra, g._astra_actif = getattr(g, '_astra', None), None, False
    if astra:
        g.last = ''
        try:
            astra.detacher(g.actor)
        except Exception as exc:
            astra.u.log_warning('Astra • le héros n’a pas pu quitter la capsule • ' + str(exc))


def suivre(g, i, vitesse, air):
    """Le contrôleur d’origine reprend la main si la copie est incomplète."""
    if getattr(g, '_astra_echec', False):
        return False
    # Voie sans profil, ou passage de référence d'une mesure : le lecteur de base est choisi, pas subi.
    if g.active not in PROFILS or getattr(g, 'astra_interdit', False):
        quitter(g)
        return False
    try:
        if (getattr(g, '_astra', None) is None or g._astra.voie != g.active
                or g._astra.corps != g.actor.skeletal_mesh_component
                or g._astra.porteur != g.s.pawn):
            g._astra = Animation(g)
        g._astra.suivre(g, i, vitesse, air)
        g._astra_actif = True
        # Nombre d'images réellement conduites, relevé par les mesures.
        g._astra_pas = getattr(g, '_astra_pas', 0)+1
        return True
    except Exception as exc:
        import unreal as u
        g._astra_echec = True
        g.last = ''
        u.log_warning('Astra • retour au lecteur de base • ' + str(exc))
        quitter(g)
        return False
