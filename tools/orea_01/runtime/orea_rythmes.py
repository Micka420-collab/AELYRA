"""Occupations des six postes du Quai. Temps du monde, sans accès disque ni moteur."""
from math import atan2, degrees
from typing import NamedTuple


class Service(NamedTuple):
    tache: str
    phrase: str
    angle: float  # écart au cap initial, en degrés
    allure: float  # vitesse de la boucle du poste


# Les quatre phases viennent directement de Horloge.phase. Les deux derniers
# services par poste prennent le relais quand le front du large arrive.
POSTES = {
    'Lame': {
        'Aube': Service('Relève de la garde', 'J’ai trouvé du sel au fond du fourreau.', 6, .97),
        'Jour': Service('Garde du seuil', 'Le poinçon du guet porte treize traits.', 9, 1.01),
        'Crépuscule': Service('Appel de la relève', 'Qui garde le quai quand le Titan plonge ?', -6, .97),
        'Nuit': Service('Garde de nuit', 'La lame vibre à chaque pas du Titan.', -11, .89),
        'Pluie': Service('Garde sous la pluie', 'La pluie efface tout, sauf le poinçon.', -5, .99),
        'Brume': Service('Appel au fanal', 'Deux feux. On voit encore la jetée.', 13, .92),
    },
    'Courant': {
        'Aube': Service('Ouverture du coffre', 'Le premier dépôt vient des pêcheurs.', -7, .97),
        'Jour': Service('Accueil des marins', 'Ton sac pèse lourd. La chambre forte est là.', 5, .98),
        'Crépuscule': Service('Relevé des entrées', 'Il manque une ligne au registre du port.', 7, .94),
        'Nuit': Service('Veille du registre', 'On dépose aussi des secrets, ici.', 10, .89),
        'Pluie': Service('Tri des quittances', 'Une quittance trempée vaut toujours son or.', -10, 1.04),
        'Brume': Service('Guet des passeurs', 'Les passeurs avancent au son de ma chaîne.', -8, .93),
    },
    'Guet': {
        'Nuit': Service('Veille des vannes', 'Deux feux rouges, et je ferme les écluses.', -12, .91),
        'Aube': Service('Relève du guet', 'Lampyrelle me donne la relève au premier feu.', 8, 1.05),
        'Jour': Service('Contrôle des barges', 'Les barges de sel passent avant les drapiers.', -5, 1.),
        'Crépuscule': Service('Dernier passage', 'Encore une voile avant la fermeture.', 13, .96),
        'Pluie': Service('Crue des écluses', 'Une paume de plus et l’eau franchit la vanne.', -16, 1.10),
        'Brume': Service('Guet à la cloche', 'Deux coups pour entrer, trois pour repartir.', 11, .89),
    },
    'Phare': {
        'Nuit': Service('Garde du feu', 'Compte les éclats. Le troisième indique le sud.', 10, .97),
        'Aube': Service('Relève du phare', 'Digueval lit la houle au reflet des vitres.', -9, 1.06),
        'Jour': Service('Examen des lentilles', 'Un grain de sel suffit à dédoubler le feu.', 6, 1.),
        'Crépuscule': Service('Premier signal', 'Vois ce point sur la digue ? Il va répondre.', -14, 1.08),
        'Pluie': Service('Veille des mèches', 'La mèche grésille quand le vent tourne.', 8, 1.04),
        'Brume': Service('Feu de brume', 'Si ma lumière se perd, écoute le guet.', -11, .91),
    },
    'Sylve': {
        'Nuit': Service('Écoute des racines', 'La sève bat au même rythme que le Titan.', -7, .86),
        'Aube': Service('Rosée du calice', 'Une goutte pour chaque graine endormie.', 11, .98),
        'Jour': Service('Lecture des feuilles', 'Les nervures dessinent les courants du large.', 5, 1.03),
        'Crépuscule': Service('Veille des fleurs', 'Les fleurs se ferment avant la cloche.', -10, .94),
        'Pluie': Service('Récolte de pluie', 'Le calice déborde. Les racines vont boire.', -13, 1.02),
        'Brume': Service('Écoute de la brume', 'Ce voile sent le varech des profondeurs.', 9, .88),
    },
    'Sondeur': {
        'Nuit': Service('Sonde de fond', 'Le fond répond. Pose ta main sur la chaîne.', 8, .89),
        'Aube': Service('Mesure du reflux', 'À l’aube, ma sonde remonte du sable bleu.', -11, .96),
        'Jour': Service('Sondage du chenal', 'Trois brasses ici, le double sous la proue.', 12, 1.04),
        'Crépuscule': Service('Rappel de sonde', 'Dernière sonde avant le signal du phare.', -6, .99),
        'Pluie': Service('Tension de chaîne', 'La chaîne tire à bâbord. Le grain arrive.', -9, 1.08),
        'Brume': Service('Écoute du lest', 'Le choc du plomb me dit où finit le quai.', 15, .87),
    },
}


class Rythme:
    """Un poste fixe et quatre états. L'approche prime sur le quart et le temps."""
    __slots__ = ('postes', 'service', 'etat', 'temps', 'vitesse', '_envoyee')

    def __init__(self, role):
        self.postes = POSTES[role]
        self.service = self.postes['Jour']
        self.etat = 'poste'
        self.temps = ''
        self.vitesse = self._envoyee = 1.

    def avance(self, phase, pluie, brume, distance, dialogue, dt):
        """Retourne la nouvelle vitesse à appliquer, ou None si le clip reste inchangé."""
        # Seuils distincts en entrée et en sortie pour ne pas osciller aux limites.
        if brume >= (.50 if self.temps == 'Brume' else .75):
            self.temps = 'Brume'
        elif pluie >= (.35 if self.temps == 'Pluie' else .60):
            self.temps = 'Pluie'
        else:
            self.temps = ''
        self.service = self.postes[self.temps or phase]
        proche = distance <= (5. if self.etat in ('accueil', 'dialogue') else 4.5)
        if proche:
            self.etat = 'dialogue' if dialogue else 'accueil'
        else:
            self.etat = 'veille' if self.temps or phase == 'Nuit' else 'poste'

        # En cas d'intempéries le rythme du quart reste perceptible.
        cible = self.service.allure
        if self.temps:
            cible += .5 * (self.postes[phase].allure - 1.)
        if self.etat == 'dialogue':
            cible -= .09
        elif self.etat == 'accueil':
            cible += .04
        cible = max(.84, min(1.12, cible))
        pas = .30 * max(0., min(dt, .1))
        self.vitesse += max(-pas, min(pas, cible - self.vitesse))
        if (abs(self.vitesse - self._envoyee) >= .015 or
                (self.vitesse == cible and self._envoyee != cible)):
            self._envoyee = self.vitesse
            return self.vitesse
        return None

    def cap(self, origine, actuel, dx, dy, dt):
        """Cap suivant en degrés, ou None. dx,dy vont du poste au joueur en axes UE."""
        if self.etat in ('accueil', 'dialogue'):
            if dx*dx + dy*dy <= .17**2:
                return None
            but = degrees(atan2(dy, dx)) - 90.
            vitesse = 133.
        else:
            but = origine + self.service.angle
            vitesse = 28.
        ecart = (but - actuel + 180.) % 360. - 180.
        if abs(ecart) <= .7 or dt <= 0.:
            return None
        # Revenir rapidement d'un demi-tour, puis ralentir en fin de course.
        if vitesse == 28. and abs(ecart) > 35.:
            vitesse = 78.
        pas = vitesse * min(.1, dt)
        return actuel + max(-pas, min(pas, ecart))
