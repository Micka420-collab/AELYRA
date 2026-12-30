"""Oréa • gestes des habitants du quai.

Le choix (quand, quel geste, avec quelle priorité) se lit et s'éprouve sans Unreal. Seul « Habitant » parle au
moteur : il pose le Blueprint de déplacement d'Astra sur l'habitant, au repos, et joue chaque geste par-dessus
avec un fondu. Ce qui manque ou ne convient pas laisse l'habitant tel qu'il est aujourd'hui, avec sa boucle.
"""
import random

from orea_vue import vivant

# Le corps de chaque poste. Un poste absent n'a pas de silhouette sur le quai : rien n'est joué pour lui.
CORPS = {'Lame': 'Kwang', 'Courant': 'Yin'}
DOSSIERS = {k: f'/Game/Paragon{k}/Characters/Heroes/{k}/Animations/' for k in ('Kwang', 'Yin')}
# Un geste est nommé par son intention. Chaque corps dit avec quel clip il la rend.
CLIPS = {
    # Choisis sur planches d'images. « méditer » pose l'arme et s'agenouille dix-huit secondes : jamais devant le joueur.
    'Kwang': {'méditer': 'Emote_DeepBreath', 'rallier': 'Emote_RallyUp', 'montrer': 'Emote_SwordPoint_M1'},
    'Yin': {'patienter': 'Emote_Waiting', 'inviter': 'Emote_WannaPlay', 'chasser': 'Emote_SquashBug',
            'claquer': 'Emote_WhipCrack', 'contempler': 'Emote_Indie'},
}
# Gestes de métier de chaque service, dans les mots de orea_rythmes.POSTES. Les quatre derniers postes attendent
# leur silhouette : leurs intentions sont prêtes, il suffira de leur donner un corps et des clips.
METIERS = {
    'Lame': {'Aube': ('méditer', 'rallier'), 'Jour': ('montrer', 'rallier'), 'Crépuscule': ('rallier', 'montrer'),
             'Nuit': ('méditer', 'montrer'), 'Pluie': ('montrer',), 'Brume': ('rallier', 'montrer')},
    'Courant': {'Aube': ('inviter', 'patienter'), 'Jour': ('inviter', 'chasser'),
                'Crépuscule': ('contempler', 'chasser'), 'Nuit': ('contempler', 'patienter'), 'Pluie': ('patienter',),
                'Brume': ('claquer', 'patienter')},
    'Guet': {'Aube': ('étirer',), 'Jour': ('compter', 'guetter'), 'Crépuscule': ('héler', 'guetter'),
             'Nuit': ('guetter',), 'Pluie': ('manœuvrer',), 'Brume': ('sonner', 'écouter')},
    'Phare': {'Aube': ('étirer',), 'Jour': ('essuyer', 'compter'), 'Crépuscule': ('allumer', 'guetter'),
              'Nuit': ('compter', 'guetter'), 'Pluie': ('abriter',), 'Brume': ('allumer', 'écouter')},
    'Sylve': {'Aube': ('cueillir',), 'Jour': ('lire', 'cueillir'), 'Crépuscule': ('refermer',),
              'Nuit': ('écouter',), 'Pluie': ('recueillir',), 'Brume': ('sentir', 'écouter')},
    'Sondeur': {'Aube': ('sonder', 'étirer'), 'Jour': ('sonder', 'compter'), 'Crépuscule': ('remonter',),
                'Nuit': ('écouter',), 'Pluie': ('retenir',), 'Brume': ('écouter', 'sonder')},
}
# Variantes d'attente, réponse à une approche, puis pendant une conversation.
USAGES = {
    # Deux réponses possibles : le salut n'est pas perdu quand le garde vient de faire l'un des deux gestes.
    'Lame': {'repos': ('rallier',), 'accueil': ('rallier', 'montrer'), 'dialogue': ('montrer', 'rallier')},
    'Courant': {'repos': ('patienter',), 'accueil': ('inviter',), 'dialogue': ('inviter',)},
    'Guet': {'repos': ('étirer',), 'accueil': ('héler',), 'dialogue': ('compter',)},
    'Phare': {'repos': ('essuyer',), 'accueil': ('saluer',), 'dialogue': ('compter',)},
    'Sylve': {'repos': ('sentir',), 'accueil': ('saluer',), 'dialogue': ('lire',)},
    'Sondeur': {'repos': ('retenir',), 'accueil': ('saluer',), 'dialogue': ('compter',)},
}
RANG = {'repos': 0, 'métier': 1, 'accueil': 2, 'dialogue': 3, 'moment': 4}

ENTREE, SORTIE = .30, .40       # fondus d'un geste, en secondes
CEDER = .35                     # fondu d'un geste interrompu
ECART = 2.5                     # entre deux habitants, pour qu'ils ne bougent pas d'un même élan


def gestes(role, niveau, service):
    """Intentions possibles d'un poste, qu'il ait un corps ou non."""
    return METIERS[role][service] if niveau == 'métier' else USAGES[role][niveau]


def fondus(duree):
    """Un geste très court garde au moins la moitié de sa durée à pleine force."""
    return min(ENTREE, .22*duree), min(SORTIE, .28*duree)


class Choix:
    """Décide du prochain geste d'un poste. La conversation prime sur l'accueil, puis le métier, puis l'attente."""
    ATTENTES = {'métier': (16., 34.), 'repos': (9., 19.)}
    DELAIS = {'accueil': .45, 'dialogue': .25}
    SILENCES = {'accueil': 45., 'dialogue': 9.}
    REDITE = 40.        # avant de rejouer le même geste, s'il est le seul possible
    RETOUR = 4.         # calme après le départ du joueur, ou entre deux gestes de poste
    PERIME = 3.5        # une réponse retenue plus longtemps ne répond plus à rien

    def __init__(self, role, connus, hasard):
        self.role, self.connus, self.hasard = role, frozenset(connus), hasard
        self.t = 0.
        self.etat = 'poste'
        self.niveau = None          # niveau du geste en cours
        self.attendu = None         # geste promis au joueur : son niveau et son heure
        self.dernier, self.joue = None, -1e9
        self.libre = dict.fromkeys(self.SILENCES, 0.)
        # Le premier geste vient plus tôt, à une heure propre à chaque habitant.
        self.horloges = {n: hasard.uniform(.35*a, b) for n, (a, b) in self.ATTENTES.items()}

    def tirer(self, niveau, service):
        """Jamais deux fois le même geste de suite. Seul possible, il attend d'être un peu oublié."""
        possibles = [g for g in gestes(self.role, niveau, service) if g in self.connus]
        autres = [g for g in possibles if g != self.dernier]
        if not autres and self.t-self.joue >= self.REDITE:
            autres = possibles
        if not autres:
            return None
        self.dernier, self.joue, self.niveau = self.hasard.choice(autres), self.t, niveau
        return self.dernier

    def avancer(self, dt, etat, service, occupe, permis=True):
        """Rend ('jouer', intention), ('cesser', None) ou None.

        « occupe » : un geste joue, le nôtre ou celui d'un autre. « permis » : un voisin ne vient pas de bouger.
        """
        self.t += dt
        if not occupe:
            self.niveau = None
        proche = etat if etat in self.DELAIS else None
        if etat != self.etat:
            avant, self.etat = self.etat, etat
            if not proche:
                self.attendu = None
                if avant in self.DELAIS:
                    self.horloges = {n: max(h, self.t+self.RETOUR) for n, h in self.horloges.items()}
            elif RANG[proche] > RANG.get(avant, 0):
                self.attendu = (proche, self.t+self.DELAIS[proche]) if self.t >= self.libre[proche] else None
        if occupe:
            # Le temps d'un geste ne compte pas dans l'attente du suivant.
            self.horloges = {n: h+dt for n, h in self.horloges.items()}
            if proche and self.niveau and RANG[self.niveau] < RANG[proche]:
                self.niveau = None
                return 'cesser', None
            return None
        if self.attendu:
            niveau, heure = self.attendu
            # Deux voisins saluent l'un après l'autre. Une réplique, elle, n'attend personne.
            if self.t < heure or niveau == 'accueil' and not permis and self.t < heure+self.PERIME:
                return None
            self.attendu = None
            if self.t >= heure+self.PERIME:
                return None
            self.libre[niveau] = self.t+self.SILENCES[niveau]
            geste = self.tirer(niveau, service)
            return ('jouer', geste) if geste else None
        if proche or not permis:
            return None
        for niveau in ('métier', 'repos'):
            if self.t < self.horloges[niveau]:
                continue
            self.horloges[niveau] = self.t+self.hasard.uniform(*self.ATTENTES[niveau])
            geste = self.tirer(niveau, service)
            if geste:
                self.horloges = {n: max(h, self.t+self.RETOUR) for n, h in self.horloges.items()}
                return 'jouer', geste
        return None


class Habitant:
    """Un corps du quai sous le Blueprint d'Astra. Rien n'est modifié avant que tout ait été contrôlé."""
    def __init__(self, u, role, acteur, dossier, hasard):
        import json
        from orea_mouvement import RACINE, REPOS
        self.u, self.montage = u, None
        profil = CORPS[role]
        corps = self.corps = acteur.skeletal_mesh_component
        fiche = json.loads((dossier/('Foulees_'+profil+'.json')).read_text(encoding='utf-8'))
        squelette = corps.skeletal_mesh_asset.get_editor_property('skeleton')
        if not squelette or squelette.get_path_name() != fiche.get('squelette'):
            raise RuntimeError('autre squelette que ' + profil)
        # La boucle d'origine et le repos du Blueprint sont le même clip : l'habitant ne change pas d'allure.
        self.repos = corps.get_editor_property('animation_data').get_editor_property('anim_to_play')
        if not self.repos or self.repos.get_name() != REPOS[profil]:
            raise RuntimeError('boucle d’attente inattendue')
        self.clips = {}
        for intention, nom in CLIPS[profil].items():
            clip = self.clips[intention] = u.load_asset(DOSSIERS[profil]+nom)
            if not clip or clip.get_editor_property('skeleton') != squelette:
                raise RuntimeError('geste absent ou d’un autre squelette, ' + nom)
            # Un clip additif ne contient que des écarts : joué seul, il déformerait le corps.
            if clip.get_editor_property('additive_anim_type') != u.AdditiveAnimationType.AAT_NONE:
                raise RuntimeError('geste additif, ' + nom)
        abp = u.load_asset(RACINE+'ABP_Astra_'+profil)
        classe = abp and abp.generated_class()
        if not classe:
            raise RuntimeError('Blueprint de déplacement manquant')
        self.choix = Choix(role, self.clips, hasard)
        try:
            (getattr(corps, 'set_anim_class', None) or corps.set_anim_instance_class)(classe)
            self.instance = corps.get_anim_instance()
            if not self.instance:
                raise RuntimeError('instance absente')
            # Au repos, pieds laissés au clip : l'habitant est posé à la main sur un sol plat.
            for nom, valeur in (('AstraIndice', 0), ('AstraCadence', 1.), ('AstraPoids0', 0.), ('AstraPoids1', 0.)):
                self.instance.set_editor_property(nom, valeur)
            # Un geste ne déplace jamais l'habitant hors de son poste, même si son clip avance.
            self.instance.set_root_motion_mode(u.RootMotionMode.IGNORE_ROOT_MOTION)
        except Exception:
            self.rendre()
            raise

    def jouer(self, clip, allure):
        entree, sortie = fondus(clip.get_play_length())
        self.montage = self.instance.play_slot_animation_as_dynamic_montage(
            clip, 'DefaultSlot', entree, sortie, allure, 1)
        if not self.montage:
            raise RuntimeError('geste refusé, ' + clip.get_name())

    def avancer(self, dt, rythme, vitesse, service, permis):
        """Une image. « vitesse » est la nouvelle allure du poste, ou None. Rend True si un geste commence."""
        occupe = self.instance.is_slot_active('DefaultSlot')
        if not occupe:
            self.montage = None
        if vitesse is not None:
            self.instance.set_editor_property('AstraCadence', vitesse)
            if self.montage:
                self.instance.montage_set_play_rate(self.montage, vitesse)
        ordre = self.choix.avancer(dt, rythme.etat, service, occupe, permis)
        if not ordre:
            return False
        if ordre[0] == 'cesser':
            if self.montage:
                self.instance.montage_stop(CEDER, self.montage)
                self.montage = None
            return False
        self.jouer(self.clips[ordre[1]], rythme.vitesse)
        return True

    def rendre(self, allure=1.):
        """Boucle d'origine, comme avant Astra."""
        self.montage = self.instance = None
        self.corps.play_animation(self.repos, True)
        self.corps.set_play_rate(allure)


class Habitants:
    """Tous les habitants d'une partie. Une panne n'en retire qu'un, qui retrouve sa boucle."""
    def __init__(self, s, pnj, voix=(), graine=None):
        import unreal as u
        from pathlib import Path
        self.u, self.s = u, s
        self.corps, self.pause = {}, 0.
        hasard = random.Random(graine)
        pannes = []
        for role, (acteur, *_) in pnj.items():
            if role not in CORPS or role in voix or not vivant(acteur):
                continue
            try:
                racine = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()))
                self.corps[role] = Habitant(u, role, acteur, racine/'Orea/Astra/Anim', hasard)
            except Exception as exc:
                pannes.append(role + ' : ' + str(exc)[:120])
        if pannes:
            u.log_warning('Astra • habitants gardés sur leur boucle • ' + ' • '.join(pannes))

    def avancer(self, role, dt, rythme, vitesse, phase):
        """Conduit un habitant. False si sa boucle d'origine est aux commandes."""
        h = self.corps.get(role)
        if not h:
            return False
        try:
            if h.avancer(dt, rythme, vitesse, rythme.temps or phase, self.s.now >= self.pause):
                self.pause = self.s.now+ECART
            return True
        except Exception as exc:
            self.retirer(role, rythme.vitesse, exc)
            return False

    def moment(self, role, clip):
        """Geste demandé par une scène, comme un rire. Il passe avant tout et va à son terme."""
        h = self.corps.get(role)
        if not h:
            return False
        try:
            h.jouer(clip, 1.)
            h.choix.niveau = 'moment'
            return True
        except Exception as exc:
            self.retirer(role, 1., exc)
            return False

    def retirer(self, role, allure, exc):
        h = self.corps.pop(role)
        self.u.log_warning('Astra • ' + role + ' retrouve sa boucle • ' + str(exc)[:120])
        try:
            h.rendre(allure)
        except Exception as suite:
            self.u.log_warning('Astra • ' + role + ' déjà parti • ' + str(suite)[:120])

    def fermer(self, monde_fini=False):
        """Fin de partie. Un monde détruit a déjà emporté ses habitants."""
        corps, self.corps = self.corps, {}
        for role, h in () if monde_fini else corps.items():
            try:
                h.rendre()
            except Exception as exc:
                self.u.log_warning('Astra • ' + role + ' déjà parti • ' + str(exc)[:120])
