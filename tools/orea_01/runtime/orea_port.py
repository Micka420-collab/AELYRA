"""Oréa • vie du port : tient l'air du quai, puis les sons et les effets qui le lisent.

Chaque partie est créée, menée et fermée à part. Celle qui manque ou tombe en panne est retirée avec une ligne
de journal, et le quai continue sans elle. Rien ici n'appelle le moteur, sauf le journal.
"""
import importlib
import math

# Nom de la partie, module, classe et appels qu'elle doit offrir.
PARTIES=(('sons','orea_sons','Sons',('avancer','fermer')),
         ('effets','orea_ambiance','Effets',('avancer','pas','fermer')))


class Air:
    """Vent, sol mouillé et gouttières, partagés par les sons et les effets. Lit le ciel, ne le change pas."""
    def __init__(self):
        self.t=0.
        self.vent=.4
        self.mouille=self.gouttiere=0.
        self.pluie=self.brume=0.

    def avancer(self,dt,pluie,brume):
        self.t+=dt
        self.pluie,self.brume=pluie,brume
        t=self.t
        houle=.5+.28*math.sin(.137*t)+.15*math.sin(.311*t+1.7)+.07*math.sin(.83*t+.4)
        self.vent=min(1.,max(0.,.16+.42*houle+.40*pluie-.18*brume))
        # Le sol se mouille en quelques secondes et sèche en deux minutes. Les toits s'égouttent quarante secondes.
        self.mouille=min(1.,self.mouille+dt/7.) if pluie>.35 else max(0.,self.mouille-dt/120.)
        self.gouttiere=min(1.,self.gouttiere+dt/9.) if pluie>.35 else max(0.,self.gouttiere-dt/40.)


def avis(texte,exc):
    import unreal as u
    u.log_warning('Astra • '+texte+' • '+type(exc).__name__+' '+str(exc)[:120])


class Port:
    def __init__(self,s):
        self.s=s
        self.air=Air()
        self.parties={}
        for nom,module,classe,appels in PARTIES:
            try:
                partie=getattr(importlib.import_module(module),classe)(s)
                absents=[a for a in appels if not callable(getattr(partie,a,None))]
                if absents:raise AttributeError(classe+' sans '+', '.join(absents))
                self.parties[nom]=partie
            except Exception as exc:avis(nom+' absents du quai',exc)
        if len(self.parties)==len(PARTIES):
            try:self.parties['sons'].pas.echo=self.fouler
            except Exception as exc:avis('pas sans effets',exc)

    def fouler(self,lieu,sol,force,mouille):
        """Un pied vient de se poser : les effets répondent au son. Leur panne ne coupe pas les pas."""
        effets=self.parties.get('effets')
        if effets:
            try:effets.pas(lieu,sol,force,mouille)
            except Exception as exc:self.retirer('effets',exc)

    def avancer(self,dt):
        """Une image, menus compris. Le ciel illisible arrête tout le port, une partie en panne n'arrête qu'elle."""
        if not self.parties:return
        try:
            ciel=self.s.ciel
            self.air.avancer(dt,ciel.wet,ciel.clock.mist())
            grade=ciel.grade
        except Exception as exc:
            avis('ciel illisible, port arrêté',exc)
            return self.fermer()
        for nom in tuple(self.parties):
            partie=self.parties.get(nom)
            if partie:
                try:partie.avancer(dt,self.air,grade)
                except Exception as exc:self.retirer(nom,exc)

    def retirer(self,nom,exc):
        partie=self.parties.pop(nom)
        avis(nom+' arrêtés',exc)
        self.clore(nom,partie,False)

    @staticmethod
    def clore(nom,partie,monde_fini):
        try:partie.fermer(monde_fini)
        except Exception as exc:avis(nom+' mal fermés',exc)

    def bilan(self):
        """Compteurs de chaque partie en marche, pour les mesures."""
        r={}
        for nom,partie in self.parties.items():
            try:r[nom]=partie.bilan()
            except Exception as exc:r[nom]=str(exc)[:120]
        return r

    def fermer(self,monde_fini=False):
        """« monde_fini » : le monde du jeu est déjà détruit et a emporté ses composants."""
        parties,self.parties=self.parties,{}
        for nom,partie in parties.items():self.clore(nom,partie,monde_fini)
