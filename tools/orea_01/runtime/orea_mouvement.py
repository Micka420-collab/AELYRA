"""Oréa • présentation des déplacements. Toutes les distances sont en centimètres."""
from dataclasses import dataclass
from math import cos, sin, radians, hypot, exp, isfinite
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


def mesurer_cycle(duree, pistes):
    """Pistes gauche/droite échantillonnées uniformément, dernier instant inclus.
    Par pied, couples (projection sur le cap relative à la racine, hauteur).
    Le pied porteur recule par rapport au bassin. Les phases de retour sont exclues.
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
    allure = median(vitesses)
    if not 60 < allure < 1300 or abs(vitesses[0]-vitesses[1]) > .45*allure:
        raise ValueError('Foulée incohérente')
    return allure*duree


def cadence(distance, duree, vitesse):
    if not all(isfinite(v) and v > 0 for v in (distance, duree)) or not isfinite(vitesse):
        raise ValueError('Cadence sans mesure')
    return min(2.4, max(.18, vitesse*duree/distance))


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
        nom, taux, fondu = self.repos, 1., .16
        if action:
            nom, fondu = action, .065
        elif air:
            nom = 'Jump_Start' if vz > 120 and (not self.air or ancien == 'Jump_Start') else 'Jump_Apex'
            fondu = .085
        elif self.air or ancien == 'Jump_Land' and age < min(.14, duree*.6):
            nom, fondu = 'Jump_Land', .075
        elif mobile:
            depart = course + '_Start'
            if not self.marche or ancien == depart and age < min(.19, duree*.55):
                nom, fondu = depart, .10
            else:
                nom, fondu = course, .125
                m = self.mesures[nom]
                taux = cadence(m['distance'], m['duree'], vitesse)
        elif self.marche or ancien.endswith('_Stop') and age < min(.24, duree*.7):
            nom, fondu = course + '_Stop', .115
        self.clip, self.temps = nom, age if nom == ancien else 0.
        self.air, self.marche, self.cap = air, mobile, cap
        return Lecture(nom, taux, fondu, nom in (course, 'Jump_Apex', self.repos))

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
        self.dernier = self.montage = None
        self.poids = [0., 0.]
        self.cibles = [None, None]
        self.attente = 0.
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
        self.corps.set_anim_instance_class(abp.generated_class())
        self.instance = self.corps.get_anim_instance()
        if not self.instance:
            raise RuntimeError('Instance absente')

    def sol(self, g, dt, air):
        u, s = self.u, g.s
        base = g.actor.get_actor_location()
        distance = (u.GameplayStatics.get_player_camera_manager(s.world, 0).get_camera_location()-base).length()
        poids = poids_ik(distance, air)
        self.attente -= dt
        if poids and self.attente > 0.:
            return
        self.attente = .05 if distance > 900 else 0.
        for i, pied in enumerate(self.pieds):
            facteur = 0.
            cible = self.cibles[i]
            if poids:
                pos = self.corps.get_socket_location(pied['sonde'])
                haut = u.Vector(pos.x, pos.y, base.z+39.)
                bas = u.Vector(pos.x, pos.y, base.z-38.)
                hit = u.SystemLibrary.line_trace_single_by_profile(
                    s.world, haut, bas, 'Pawn', False, [s.pawn, g.actor], u.DrawDebugTrace.NONE, True)
                if hit:
                    point = hit.to_tuple()[4]
                    delta = point.z-base.z
                    if abs(delta) <= 32.:
                        hauteur = pos.z-base.z-pied['hauteur']
                        facteur = poids*max(0., min(1., (13.-hauteur)/8.))
                        cible = u.Vector(pos.x, pos.y, point.z+pied['hauteur']+max(0., hauteur))
            if cible is not None and facteur:
                self.cibles[i] = cible
                self.instance.set_editor_property('AstraPied'+str(i), cible)
            # Une trace perdue ou un saut doit libérer le pied immédiatement.
            self.poids[i] = 0. if not facteur else self.poids[i]+(facteur-self.poids[i])*(1.-exp(-32.*dt))
            self.instance.set_editor_property('AstraPoids'+str(i), self.poids[i])

    def suivre(self, g, index, vitesse, air):
        dt = max(0., g.s.now-self.temps)
        self.temps = g.s.now
        action = g.anim[g.active][index].get_name() if index in (5, 6, 7) else None
        lecture = self.pilote.avancer(dt, vitesse.x, vitesse.y, vitesse.z,
                                      g.s.pawn.get_actor_rotation().yaw, air, action)
        inst = self.instance
        if self.dernier != lecture.nom or (lecture.boucle and not inst.montage_is_playing(self.montage)):
            self.montage = inst.play_slot_animation_as_dynamic_montage(
                self.clips[lecture.nom], 'DefaultSlot', lecture.fondu, .12, lecture.vitesse,
                10000 if lecture.boucle else 1)
            if not self.montage:
                raise RuntimeError('Montage refusé pour ' + lecture.nom)
            self.dernier = lecture.nom
        elif lecture.boucle:
            inst.montage_set_play_rate(self.montage, lecture.vitesse)
        self.sol(g, dt, air)
        g.last = index


def suivre(g, i, vitesse, air):
    """Le contrôleur d’origine reprend la main si la copie est incomplète."""
    if getattr(g, '_astra_echec', False):
        return False
    # Voie sans profil, ou passage de référence d'une mesure : le lecteur de base est choisi, pas subi.
    if g.active not in PROFILS or getattr(g, 'astra_interdit', False):
        if getattr(g, '_astra_actif', False):
            g.last = ''
        g._astra, g._astra_actif = None, False
        return False
    try:
        # g.last redevient vide au retour de la galerie et au début du spécial.
        if getattr(g, '_astra', None) is None or g._astra.voie != g.active or (
                g.last == '' and i != 7):
            g._astra = Animation(g)
        g._astra.suivre(g, i, vitesse, air)
        g._astra_actif = True
        # Nombre d'images réellement conduites, relevé par les mesures.
        g._astra_pas = getattr(g, '_astra_pas', 0)+1
        return True
    except Exception as exc:
        import unreal as u
        g._astra_actif = False
        g._astra_echec = True
        g.last = ''
        u.log_warning('Astra • retour au lecteur de base • ' + str(exc))
        return False
