"""Contrôles de l'interface hors d'Unreal : lecture des textes, écrans complets, éléments vivants."""
import math
import re
import unittest

import orea_hud as h
from orea_rules import ARMES,DROPS,HOUSES,summary
from orea_rythmes import POSTES
from orea_veille import NOMS,VOIX,repliques
from orea_voies import VOIES

TETE='ORÉA    /    35 or    ·    0 maison'
BARRE='X  6 s   •   L  Lame de vent   •   K  Voies'
PIED='O    Examiner      B    Changer d’arme      I    Inventaire'
SAC='S A C    /    145 or\n\n01      Cristal\n00      Sceau\n00      Fiole\n02      Perle\n\nBanque    12 or\nI    Fermer'
ARSENAL='''A R S E N A L    /    2 sur 3

1    Lame de l’Aube   •
      Rare
2    Hache des marées
      Épique
3    Sabre du Phénix
      Coffre du passeur

B    Alterner     O    Examiner'''
CATALOGUE='''C    Tout     13 objets

    Table de corail
    Fauteuil astral  *
›  Bahut du phare
    Bibliothèque de sel
    Tapis solaire

Y   Chercher      F   Favori'''
OBJET='''Aperçu     /     Sol
Bahut du phare
0.93 × 0.43 × 0.84 m
X  0.25    Y  -0.40    90°

X    Sélectionner     B   Ôter
U    Annuler     J   Rétablir
V    Vue     Molette   Zoom
O    Orbite      N   Déplacer'''

# (mode, cible, lieu, lignes) : un exemplaire de chaque texte que le jeu sait composer.
ECRANS=[('exploration',None,'armurerie',(TETE,BARRE,'Armurerie du quai    /    Lame de l’Aube',PIED,'Pas du vent','Voltebrise     10 / 10 PV',1.,'','')),
    ('inventaire',None,'',(TETE,'Banque    12 or       ·       Butins    1 / 5','B    Équiper      O    Galerie      I    Fermer',
        'C   Portrait    V   Vue    P   Pluie    G   Nuages    T   Heure','','Lame de l’Aube     7.5 / 10 PV',.75,ARSENAL,SAC)),
    ('atelier',None,'',('3 / 12 meubles      ·      Grille   25 cm','K   Aurore     L   Ambre',
        'Flèches    Déplacer      R / T    Rotation      Maj    Précision','Tab   Parcourir      G   Grille      E   Valider      M   Fermer',
        'Maison de la Braise    ·    135 or    ·    P   Plan A','E    Valider','',CATALOGUE,OBJET)),
    ('atelier',None,'',('3 / 12 meubles      ·      Libre','K   Aurore     L   Ambre','Saisis le nom du meuble',
        'Retour arrière   Effacer     Entrée   Terminer','Maison de la Braise    ·    135 or    ·    P   Plan A','Tab    Ajouter un objet','',
        'Recherche    tab|\n\n›  Table de corail\n    Tapis solaire\n\nEntrée    Terminer',OBJET)),
    ('atelier',None,'',('0 / 12 meubles      ·      Libre','K   Origine     L   Éteinte',
        'Flèches    Déplacer      R / T    Rotation      Maj    Précision','Tab   Parcourir      G   Grille      E   Valider      M   Fermer',
        'Maison de la Sauge    ·    195 or    ·    P   Plan C','Place du personnage','',
        'Filtre    zz\n\nAucun résultat\nC   Filtrer   ·   Y   Chercher\n\nY   Chercher      F   Favori',OBJET)),
    ('reliques',None,'',('Hache des marées','Épique      /      E    Équiper','Gauche et droite    Tourner     ·     Molette    Zoom',
        'Tab   Suivant     Espace   Rotation auto     O   Fermer','A E L Y R A     /     Galerie des reliques','P I È C E     02   /   12','',
        'Atelier de Guilde du flot\n\nLe contrepoids de nacre\nsuit le roulis du Titan.\n\nÉpique','\n\n\n\nProvenance\nCristal du quai\nCourse    7.06 m/s\nÉcart    +0.30 m/s')),
    ('reliques',None,'',('Fiole de rosée','Inhabituel      /      À découvrir','Gauche et droite    Tourner     ·     Molette    Zoom',
        'Tab   Suivant     Espace   Rotation auto     O   Fermer','A E L Y R A     /     Galerie des reliques','P I È C E     05   /   12','',
        'Atelier de Herboristes du quai\n\nLa rosée garde le parfum.\n\nInhabituel','\n\n\n\nProvenance\nJardin des iris\nButin    100 or')),
    ('portrait',None,'',('','','Flèches    Tourner     ·     Molette    Zoom','B    Tenue      C    Retour      H    Interface','Lame de l’Aube'))]
CAS=[('ZQSD   Marcher      Maj   Courir      Espace   Sauter','[E]   Interagir        [I]   Inventaire        [H]   Interface',None,''),
    ('Cœur du quai    ·    12 m','[I]   Inventaire        [H]   Interface',None,''),
    ('Rue des Marées    /    Crépuscule','I   Inventaire      O   Galerie      T   Heure      H   Interface',None,''),
    ('Le dernier fût de la treizième marée','E   Examiner le cerclage      F   Suivre la piste',('indice','Cerclage'),''),
    ('Le dernier fût de la treizième marée','Des traces de cuivre mènent à la dernière arche.',('indice','Cerclage'),''),
    ('Banque    /    '+summary({'or':1250,'Cristal':2,'Sceau':1,'Fiole':0,'Perle':1}),'[E]   Déposer      [F]   Retirer      [Tab]   Filtre   ·   objets',('store','banque'),''),
    ('Coffre    /    0 or','[E]   Déposer      [F]   Retirer      [Tab]   Filtre   ·   tout',('store','MaisonBraise'),'interieur'),
    ('Blason    /    Oiseau de feu','[F]    Précédent       [E]    Suivant       ·       Gratuit',('crest','MaisonBraise'),'interieur')]
CAS+=[(f'[E]    Ramasser    ·    {d[0]}',f'{d[3]} or    +    {d[4]}',('loot',k),'') for k,d in DROPS.items()]
for _cle,(_nom,_,_,_prix,*_) in HOUSES.items():
    CAS+=[(f'{_nom}     •     {_prix} or','[E]   Acheter la maison et son coffre privé',('buy',_cle),''),
        (f'{_nom}     •     {_prix} or','[E]   Confirmer l’achat    ·    Éloigne-toi pour annuler',('buy',_cle),''),
        (f'{_nom}    /    {_prix} or','M   Aménager    ·    R   Revendre    ·    Coffre rendu',None,'seuil'),
        (f'{_nom}    /    {_prix} or','R   Confirmer la vente    ·    S’éloigner pour annuler',None,'seuil'),
        (f'{_nom}    /    Plan 2','M    Aménager     ·     Blason au bureau',None,'interieur')]
for _k,_nom in NOMS.items():
    _long,_court=VOIX.get(_k,(_nom,_nom.partition(',')[0]))
    CAS+=[(_court+'    ·    '+x.tache,'E   Parler      F   Suivre la piste',('parler',_k),'') for x in POSTES[_k].values()]
    CAS+=[(_long+'    ·    E   Suite',x,('parler',_k),'') for prises in ((),('brume',)) for heure in (12.,22.) for x in repliques(_k,prises,heure)]
ECRANS+=[('exploration',c,l,(TETE,BARRE,a,b,'','Toumandre     3 / 10 PV',.3,'','')) for a,b,c,l in CAS]


def textes(v):
    if isinstance(v,str):return [v]
    if isinstance(v,(tuple,list)):return [t for x in v for t in textes(x)]
    return []


def mots(texte):
    """Mots comparables : casse, ponctuation, zéros de tête et virgule décimale mis à part."""
    texte=h.francais(h.resserrer(texte)).lower().replace('gauche et droite','← →').replace('retour arrière','retour')
    return [m.lstrip('0') or '0' for m in re.findall(r'[\w’−+,°%-]*\w[\w°%]*|[←→]',texte)]


class LectureTest(unittest.TestCase):
    def test_touches_et_actions(self):
        self.assertEqual(h.lire('[E]   Déposer      [F]   Retirer      [Tab]   Filtre   ·   tout').commandes,
                         (('E','Déposer'),('F','Retirer'),('Tab','Filtre : tout')))
        self.assertEqual(h.lire('M   Aménager    ·    R   Revendre    ·    Coffre rendu').suites,('Coffre rendu',))
        self.assertEqual(h.lire(BARRE).touches,(('X','6 s'),('L','Lame de vent'),('K','Voies')))

    def test_une_coordonnee_ne_devient_pas_une_touche(self):
        l=h.lire('X  1.25    Y  -0.30    90°')
        self.assertFalse(l.touches)
        self.assertEqual(l.mentions,('X','1,25','Y','−0,30','90°'))

    def test_typographie(self):
        self.assertEqual(h.propre('A E L Y R A     /     Allée des Nomades'),'AELYRA · Allée des Nomades')
        self.assertEqual(h.francais('Écart    -0.30 m/s'),'Écart    −0,30 m/s')
        self.assertEqual(h.francais('Hauts-Fonds, plan 2'),'Hauts-Fonds, plan 2')

    def test_dialogue(self):
        f=h.fiche('Seuillan, garde du seuil    ·    E   Suite','Cherche le cuivre.',('parler','Lame'))
        self.assertEqual((f.titre,f.sous_titre,f.texte,f.rangs,f.icone),('Seuillan','Garde du seuil','Cherche le cuivre.',((('E','Suite'),),),'Parole'))

    def test_icones(self):
        vues={h.fiche(a,b,c,l).icone for a,b,c,l in CAS}|{h.fiche('Armurerie du quai    /    Lame','O    Examiner',None,'armurerie').icone}
        self.assertEqual(vues,{'Rose','Loupe','Pieces','Coffre','Blason','Butin','Maison','Foyer','Parole','Enclume'})

    def test_avis(self):
        for v in VOIES.values():self.assertEqual(h.avis(v.frappe),(v.frappe,'Souffle',v.teinte,''))
        self.assertEqual(h.avis('Il manque 100 or dans ton sac').icone,'Pieces')
        self.assertEqual(h.avis('Sceau du guet    •    Devant   ·   45 m').texte,'Sceau du guet · Devant · 45 m')
        self.assertEqual(h.avis('E    Valider'),('Valider','Rose',(1.,1.,1.),'E'))
        self.assertIsNone(h.avis(''))


class EcranTest(unittest.TestCase):
    def test_rien_n_est_perdu(self):
        """Chaque mot, chiffre et touche composé par le jeu se retrouve à l'écran."""
        for mode,cible,lieu,lignes in ECRANS:
            with self.subTest(mode=mode,titre=lignes[2],corps=lignes[3]):
                e=h.composer(mode,lignes,cible,lieu)
                vus={m for t in textes(e) for m in mots(t)}
                attendus={m for x in lignes if isinstance(x,str) for m in mots(x)}-{'aelyra'}
                self.assertFalse(attendus-vus,attendus-vus)

    def test_deux_rangs_de_touches_au_plus(self):
        for mode,cible,lieu,lignes in ECRANS:
            e=h.composer(mode,lignes,cible,lieu)
            self.assertLessEqual(len(e.aide),2)
            if e.fiche:
                self.assertLessEqual(len(e.fiche.rangs),2)
                self.assertLessEqual(max(map(len,e.fiche.rangs),default=0),4)

    def test_groupes_visibles(self):
        e=h.composer(*ECRANS[0][:1],ECRANS[0][3],None,'armurerie')
        self.assertEqual((e.joueur,e.ville),(('Voltebrise','10 / 10 PV',1.),('ORÉA','35 or','0 maison')))
        self.assertTrue(e.barre and e.fiche and not e.gauche and not e.droite and not e.aide)
        for mode in ('atelier','reliques'):
            e=h.composer(mode,next(x[3] for x in ECRANS if x[0]==mode))
            self.assertTrue(e.gauche and e.droite and e.aide and not e.joueur and not e.fiche)

    def test_interface_masquee(self):
        for mode in ('exploration','cache','voies'):self.assertEqual(h.composer(mode,('',)*9),h.Ecran(mode))
        self.assertEqual(h.composer('voies',ECRANS[0][3]),h.Ecran('voies'))

    def test_quai_sans_voie(self):
        e=h.composer('exploration',(TETE,'Banque    0 or       ·       Butins    0 / 5','Rue des Marées    /    Jour',PIED,'','Lame de l’Aube     10 / 10 PV',1.,'',''))
        self.assertFalse(e.barre)
        self.assertEqual(e.avis.texte,'Banque 0 or · Butins 0 / 5')

    def test_inventaire(self):
        e=h.composer('inventaire',ECRANS[1][3])
        self.assertEqual((e.gauche.titre,e.gauche.detail,e.droite.titre,e.droite.detail),('Arsenal','2 sur 3','Sac','145 or'))
        self.assertEqual(e.gauche.rangees[0],('1','Lame de l’Aube','','équipée','choix'))
        self.assertIn(('','Perle','','× 2','valeur'),e.droite.rangees)
        self.assertEqual(e.joueur.points,'7,5 / 10 PV')


class VivantTest(unittest.TestCase):
    def test_trainee_de_vie(self):
        j=h.Jauge()
        self.assertEqual(j.avancer(.016,1.),(1.,1.))
        self.assertEqual(j.avancer(.016,.6),(.6,1.))
        for _ in range(20):j.avancer(.016,.6)
        self.assertEqual(j.traine,1.)
        for _ in range(80):j.avancer(.016,.6)
        self.assertAlmostEqual(j.traine,.6,places=6)
        self.assertEqual(j.avancer(.016,.9)[1],.9)
        self.assertGreater(j.soin,.9)

    def test_alerte_de_vie(self):
        j=h.Jauge()
        releves=[]
        for v in (1.,.31,.2,.1,0.):
            j.avancer(.016,v)
            releves.append(j.alerte)
        self.assertEqual(releves[:2],[0.,0.])
        self.assertTrue(0.<releves[2]<1.)
        self.assertEqual(releves[3:],[1.,0.])

    def test_recharge(self):
        r=h.Recharges()
        self.assertEqual(r.lire('X',0.,100.),(0.,0.))
        self.assertEqual(r.lire('X',106.,100.),(1.,0.))
        self.assertAlmostEqual(r.lire('X',106.,103.)[0],.5)
        reste,eclat=r.lire('X',106.,106.1)
        self.assertEqual(reste,0.)
        self.assertTrue(.7<eclat<1.)
        self.assertEqual(r.lire('X',106.,107.),(0.,0.))
        self.assertEqual(r.lire('L',0.,107.),(0.,0.))

    def test_mouvements_independants_de_la_cadence(self):
        for vitesse in (3.,11.):
            a=b=0.
            for _ in range(30):a=h.approche(a,1.,1/30,vitesse)
            for _ in range(120):b=h.approche(b,1.,1/120,vitesse)
            self.assertAlmostEqual(a,b,places=9)
        f=h.Fondu()
        for _ in range(12):f.avancer(1/60,True)
        self.assertEqual((f.v,f.doux),(1.,1.))
        self.assertFalse(f.avancer(1/60),'Un groupe en place ne demande plus rien')
        self.assertTrue(f.avancer(1.,False))
        self.assertEqual(f.v,0.)
        self.assertFalse(f.avancer(1.))

    def test_carte_et_boussole(self):
        self.assertEqual(h.plan_uv(-143.,0.),(.5,.5))
        self.assertAlmostEqual(h.plan_uv(-143.+51.2,51.2)[0],1.)
        self.assertAlmostEqual(h.plan_uv(-143.+51.2,51.2)[1],0.)
        # Unreal : lacet 0 vers l'est, 90 vers le sud, -90 vers le nord.
        self.assertEqual([h.gisement(x) for x in (0.,90.,-90.,180.)],[90.,180.,0.,270.])
        self.assertEqual(h.repere(0.,0.,0.,11.5),(0.,-.5,False))
        dx,dy,bord=h.repere(0.,0.,500.,0.)
        self.assertTrue(bord and math.isclose(math.hypot(dx,dy),.86))

    def test_zones_de_l_ecran_des_voies(self):
        for largeur in (1728.,1920.,2180.,2580.):
            for cle,c in zip(VOIES,h.CARTES_Y):self.assertEqual(h.zone_menu(200*1.25,540.+c*1.25,largeur,1080.),cle)
            self.assertEqual(h.zone_menu(largeur/2,1080.-97*1.25,largeur,1080.),'valider')
            self.assertIsNone(h.zone_menu(largeur/2,540.,largeur,1080.))
            self.assertIsNone(h.zone_menu(200*1.25,60.,largeur,1080.))
        # En 4/3, l'écran est réduit et les zones avec lui.
        for cle,c in zip(VOIES,h.CARTES_Y):self.assertEqual(h.zone_menu(200*1.25*.75,540.+c*1.25*.75,1440.,1080.),cle)
        self.assertEqual(h.zone_menu(720.,1080.-97*1.25*.75,1440.,1080.),'valider')
        self.assertFalse(any(b-a<2*h.CARTE[2] for a,b in zip(h.CARTES_Y,h.CARTES_Y[1:])),'Deux cartes se chevauchent')


if __name__=='__main__':unittest.main()
