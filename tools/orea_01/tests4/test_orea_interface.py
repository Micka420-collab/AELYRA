"""Contrôles de la vue et de la maquette, avec une doublure d'Unreal."""
import json
import math
import sys
import unittest
from pathlib import Path

import orea_hud as h
import orea_maquette as mq
from orea_voies import VOIES
sys.path.insert(0,str(Path(__file__).parent))
import faux_unreal as faux
from test_orea_hud import ECRANS,TETE,BARRE

u=faux.installer(h.pilotes())
sys.modules.pop('orea_interface',None)
import orea_interface as oi

RACINE=Path(__file__).resolve().parents[1]
RUE=(TETE,BARRE,'Rue des Marées    /    Aube','I   Inventaire','','Voltebrise     10 / 10 PV',1.,'','')


def noms(arbre):return [n['nom'] for n,_ in mq.parcourir(arbre)]


class MaquetteTest(unittest.TestCase):
    def test_noms_uniques_et_format_json(self):
        for cle,arbre in mq.ECRANS.items():
            n=noms(arbre)
            self.assertEqual(len(n),len(set(n)),[x for x in n if n.count(x)>1][:4])
            self.assertEqual(json.loads(json.dumps(arbre)),arbre)

    def test_chaque_element_pilote_existe(self):
        for cle,pilotes in h.pilotes().items():self.assertLessEqual(pilotes,set(noms(mq.ECRANS[cle])))

    def test_chaque_etat_reste_dans_les_elements_pilotes(self):
        jeu=h.pilotes()['WBP_Exploration']
        for mode,cible,lieu,lignes in ECRANS:
            self.assertLessEqual({n for n,_ in h.etat(h.composer(mode,lignes,cible,lieu),'ICO_Butin')},jeu)
        for v in VOIES:self.assertLessEqual({n for n,_ in h.etat_voies(v)},h.pilotes()['WBP_ChoixVoie'])

    def test_textures_presentes(self):
        """Seuls les portraits manquent au dépôt : ils montrent des personnages d'Epic."""
        voulues={n[k] for a in mq.ECRANS.values() for n,_ in mq.parcourir(a) for k in ('texture','image') if k in n}
        for mode,cible,lieu,lignes in ECRANS:
            voulues|={v for (_,q),v in h.etat(h.composer(mode,lignes,cible,lieu)).items() if q=='image'}
        for cle in VOIES:voulues|={v for (_,q),v in h.etat_voies(cle).items() if q=='image'}
        voulues={v for v in voulues if not v.startswith(('Portrait_','Buste_'))}
        absentes=[v for v in voulues if not (RACINE/f'interface/textures/T_UI_{v}.png').exists()]
        self.assertFalse(absentes)

    def test_zones_cliquables_sur_les_cartes(self):
        plats={n['nom']:n for n,_ in mq.parcourir(mq.VOIES)}
        for i,y in enumerate(h.CARTES_Y):
            fond=plats[f'Carte{i}Fond']
            self.assertAlmostEqual(fond['y']+68.625-mq.HAUTEUR/2.,y)
            self.assertGreaterEqual(h.CARTE[0],fond['x'])
            self.assertLessEqual(h.CARTE[1],fond['x']+fond['l'])
        mot=plats['EntrerMotPlace']
        self.assertTrue(h.BOUTON[1]<mot['y']+mot['h']/2.-mq.HAUTEUR<h.BOUTON[2])

    def test_enfant_centre_dans_des_marges_egales(self):
        """Slate décale un enfant centré de tout l'écart entre ses marges, au lieu de la moitié."""
        for arbre in mq.ECRANS.values():
            for n,parent in mq.parcourir(arbre):
                if not parent or parent['type']!='Border':continue
                g,h,d,b=(x+y for x,y in zip(parent.get('marge',(0.,)*4),n.get('retrait',(0.,)*4)))
                self.assertFalse(n.get('valign')==mq.CENTRE and abs(h-b)>2.,n['nom']+' sortirait de son cadre')
                self.assertFalse(n.get('halign')==mq.CENTRE and abs(g-d)>2.,n['nom']+' sortirait de son cadre')

    def test_ecran_etroit(self):
        self.assertEqual((mq.echelle(1536.),mq.echelle(2064.)),(1.,1.))
        self.assertAlmostEqual(mq.echelle(1152.),.75)
        # Réduits ensemble, les groupes du haut ne se touchent pas en 4/3.
        haut={g['nom']:g for g in mq.EXPLORATION['enfants']}
        self.assertLess(haut['Joueur']['l'],mq.LARGEUR+haut['Ville']['x'])


class VueTest(unittest.TestCase):
    def setUp(self):
        u.journal.clear();u.avis.clear();u.vue.poses.clear();u.acteurs[:]=[]
        u.taille=(3040.,1507.)
        self.s=faux.session()
        self.v=oi.Vue(self.s)

    def el(self,nom):
        for p in (self.v.jeu,self.v.menu.p):
            if nom in p.elements:return p.elements[nom]

    def vivre(self,secondes,lignes=None):
        if lignes is not None:self.v.render(lignes)
        for _ in range(round(secondes*60)):self.v.vivre(1/60)

    def test_au_repos_rien_n_est_ecrit(self):
        self.vivre(2.,RUE)
        self.assertEqual(self.el('CtxTitre').vu['set_text'],'Rue des Marées')
        u.journal.clear()
        self.vivre(1.,RUE)
        self.assertEqual(u.journal,[])

    def test_seul_le_texte_change_est_ecrit(self):
        self.vivre(2.,RUE)
        u.journal.clear()
        self.vivre(1.,(TETE.replace('35 or','60 or'),*RUE[1:]))
        self.assertEqual(u.journal,[('VilleOr','set_text',('60 or',))])

    def test_groupes_en_place_apres_le_fondu(self):
        self.vivre(1.,RUE)
        for g in ('Joueur','Ville','Boussole','Techniques','Contexte'):
            vu=self.el(g).vu
            self.assertEqual((vu['set_visibility'],vu['set_render_opacity'],vu['set_render_translation']),('visible',1.,(0.,0.)),g)
        self.assertEqual(self.el('Gauche').vu['set_visibility'],'repli')
        self.vivre(1.,('',)*9)
        self.assertEqual(self.el('Joueur').vu['set_visibility'],'repli')

    def test_un_ecran_n_affiche_pas_les_lignes_d_un_autre(self):
        self.vivre(1.,RUE)
        self.s.atelier.enabled=True
        self.vivre(.1)
        self.assertFalse(self.v.jeu.groupes['Contexte'].but)
        self.vivre(1.,next(l for m,_,_,l in ECRANS if m=='atelier'))
        self.assertEqual(self.el('GaucheTitre').vu['set_text'],'Maison de la Braise')
        self.s.atelier.enabled=False
        self.vivre(.1)
        self.assertFalse(self.v.jeu.groupes['Gauche'].but)

    def test_tous_les_ecrans(self):
        for mode,cible,lieu,lignes in ECRANS:
            self.s.atelier.enabled,self.s.collection.enabled=mode=='atelier',mode=='reliques'
            self.s.portrait,self.s.overview=mode=='portrait',mode=='inventaire'
            self.s.contexte=(cible,lieu)
            self.v.badge('SM_Hache' if mode=='reliques' else None)
            self.vivre(.05,lignes)
        self.assertFalse(u.avis)

    def test_recharge_et_eclat(self):
        self.vivre(1.,RUE)
        t=oi.time.monotonic()
        self.s.galerie.actions['X']=t+6.
        self.vivre(.02)
        self.assertGreater(self.v.jeu.valeurs['TechXIcone','Recharge'],.98)
        self.s.galerie.actions['X']=t-.1
        self.v.recharges.fins['X']=t-.1
        self.vivre(.02)
        self.assertEqual(self.v.jeu.valeurs['TechXIcone','Recharge'],0.)
        self.assertGreater(self.v.jeu.valeurs['TechXIcone','Eclat'],.5)

    def test_vie_portrait_et_techniques_suivent_la_voie(self):
        self.s.galerie.active='Kwang'
        self.vivre(1.,(*RUE[:5],'Toumandre     2 / 10 PV',.2,'',''))
        v=self.v.jeu.valeurs
        self.assertEqual((v['JoueurVie','Vie'],v['JoueurVie','Alerte']>.5,v['JoueurPortrait','image'],v['TechXIcone','image']),
                         (.2,True,'Portrait_Kwang','Sort_Kwang_X'))

    def test_carte_et_repere(self):
        self.vivre(.1,RUE)
        v=self.v.jeu.valeurs
        self.assertEqual(v['BoussoleCarte','Centre'][:2],(.5,.5))
        self.assertEqual((v['BoussoleCarte','Caps'][0],v['BoussoleCarte','Repere'][2]),(0.,0.))
        self.s.guet.piste=True
        self.vivre(.1)
        dx,dy,vu,bord=v['BoussoleCarte','Repere']
        self.assertTrue(abs(dx)<1e-9 and math.isclose(dy,-.86) and vu==1. and bord==1.)

    def test_menu_des_voies(self):
        self.s.galerie.opened=True
        m=self.v.menu
        m.choisir('Kwang')
        self.vivre(1.,())
        self.assertTrue(self.v.jeu.vide)
        self.assertEqual((self.el('PanneauNom').vu['set_text'],self.el('Carte0Choisie').vu['set_render_opacity'],
                          self.el('Titre').vu['set_visibility']),('Toumandre',1.,'visible'))
        m.survoler('valider')
        self.vivre(1.)
        self.assertAlmostEqual(self.el('EntrerFond').vu['set_render_scale'][0],1.028,places=3)
        m.annoncer('Attends un instant')
        self.vivre(.1)
        self.assertEqual(self.el('EntrerMot').vu['set_text'],'Attends un instant')
        self.vivre(3.)
        self.assertEqual(self.el('EntrerMot').vu['set_text'],'Entrer dans Oréa')
        m.choisir('Yin')
        self.vivre(1.)
        self.assertEqual([self.el(f'Carte{i}Choisie').vu['set_render_opacity'] for i in range(3)],[0.,1.,0.])
        u.journal.clear()
        self.vivre(1.)
        self.assertEqual(u.journal,[],'Le menu au repos ne redessine rien')
        self.s.galerie.opened=False
        self.vivre(1.,RUE)
        self.assertTrue(m.p.vide and not self.v.jeu.vide)

    def test_ecran_4_3(self):
        u.taille=(1440.,1080.);u.echelle,avant=1.,u.echelle
        try:self.vivre(1.,RUE)
        finally:u.echelle=avant
        e=.75
        self.assertEqual(self.el('Ville').vu['set_render_scale'],(e,e))
        g=self.v.jeu.fiches['Ville']
        self.assertAlmostEqual(self.el('Ville').vu['set_render_translation'][0],(e-1.)*g['x']*1.25)

    def test_barres_de_vie_des_gardes(self):
        proche,loin,mur=faux.Garde('Duel_01',-143.,10.),faux.Garde('Duel_02',-143.,40.),faux.Garde('Duel_03',-143.,5.)
        mur.mur=True
        u.acteurs[:]=[proche,loin,mur,faux.Garde('Passant',-143.,1.)]
        self.v=oi.Vue(self.s)
        self.vivre(.3,RUE)
        self.assertEqual((proche.barre,loin.barre,mur.barre,u.acteurs[3].barre),(True,False,False,None))
        mur.mur=False
        self.vivre(.3)
        self.assertTrue(mur.barre)

    def test_image_absente_et_fermeture(self):
        self.v.jeu.poser({('CtxIcone','image'):'Absente'})
        self.assertEqual(self.el('CtxIcone').vu['set_visibility'],'repli')
        self.assertTrue(u.avis)
        self.v.clear()
        self.assertFalse(u.vue.poses)

    def test_widget_blueprint_manquant(self):
        charger=u.load_class
        self.v.clear()
        u.load_class=lambda o,c:None if 'ChoixVoie' in c else charger(o,c)
        try:
            with self.assertRaises(RuntimeError):oi.Vue(self.s)
        finally:u.load_class=charger
        self.assertFalse(u.vue.poses,'Rien ne reste à l’écran avant de passer à l’interface de secours')

    def test_element_manquant(self):
        self.v.clear()
        incomplet=h.pilotes()
        incomplet['WBP_Exploration'].discard('CtxTitre')
        creer=u.new_object
        u.new_object=lambda classe,outer=None:faux.Planche(incomplet[classe],u.journal)
        try:
            with self.assertRaises(Exception):oi.Vue(self.s)
        finally:u.new_object=creer
        self.assertFalse(u.vue.poses,'L’erreur se voit à l’ouverture et rien ne reste à l’écran')


if __name__=='__main__':unittest.main()
