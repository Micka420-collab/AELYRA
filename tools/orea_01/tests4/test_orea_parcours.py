"""Parties entières jouées avec la doublure du moteur et le vrai service local."""
import copy
import time
import unittest
import unittest.mock

from banc_quai import MORT,MUET,Banc,jeu,u
import orea_service
from orea_rules import initial
from orea_service import PERDUE
from orea_voies import VOIES

BRAISE='MaisonBraise'


class Partie(Banc):
    def test_du_menu_a_la_revente(self):
        s=self.s
        self.assertIsNone(jeu._failed)
        self.assertTrue(s.galerie.opened)
        self.assertEqual((u.PC.camera.tag,u.PC.mode,u.PC.deplacement),('Collection_Camera','menu',1))
        self.entrer('Two')
        self.assertEqual(s.galerie.active,'Yin')
        self.assertIs(u.PC.camera,u.HEROS)
        self.assertEqual((u.PC.mode,u.PC.deplacement,u.PC.regard,u.HEROS.saisie),('jeu',0,0,True))
        self.assertAlmostEqual(u.HEROS.character_movement.max_walk_speed,436*1.15)

        # Achat en deux appuis : le premier ne fait que prévenir.
        self.aller(-143.8,.47)
        self.touche('E')
        self.assertEqual(self.data['sac']['or'],145)
        self.assertTrue(s.objects['Butin_escale'].cache)
        self.aller(-153.70,10.18)
        self.touche('E')
        self.assertFalse(self.data['maisons'])
        self.assertEqual(s.confirm,BRAISE)
        self.touche('E')
        self.assertIn(BRAISE,self.data['maisons'])
        self.assertEqual(s.objects['Porte_'+BRAISE].static_mesh_component.blocage,'CollisionResponseType.ECR_IGNORE')
        self.image(80)

        # Coffre, blason, atelier.
        self.aller(-151.02,13.38)
        self.touche('E')
        self.assertEqual(self.data['maisons'][BRAISE]['Cristal'],1)
        self.touche('F')
        self.assertEqual(self.data['sac']['Cristal'],1)
        self.aller(-156.30,14.87)
        self.touche('E')
        self.assertEqual(self.data['blasons'][BRAISE],'Sauge')
        self.assertEqual(s.objects['Blason_'+BRAISE+'_Pignon'].static_mesh_component.static_mesh.get_name(),'Blason_MaisonSauge')
        self.aller(-153.70,12.55)
        self.touche('M')
        self.assertEqual((u.PC.camera.tag,u.PC.deplacement,u.PC.regard),('Meuble_Camera',1,1))
        self.assertFalse(u.HEROS.mesh.visible)
        self.touche('E')
        self.assertEqual(len(s.game.layout(BRAISE)['items']),1)
        self.assertFalse(s.objects['Meuble_'+BRAISE+'_0'].cache)
        self.touche('U')
        self.assertFalse(s.game.layout(BRAISE)['items'])
        self.touche('J','P')
        self.assertEqual(s.game.active(BRAISE),1)
        self.image(1,{'M'})
        self.assertFalse(s.atelier.enabled)
        self.assertTrue(u.HEROS.mesh.visible)
        self.image()
        self.assertEqual((u.PC.camera.tag,u.PC.deplacement,u.PC.regard),('Joueur',0,0))
        self.assertTrue(u.HEROS.mesh.visible)

        # Galerie des reliques et portrait rendent la caméra.
        for ouvrir,fermer,camera in (('O','O','Collection_Camera'),('C','C','Collection_Camera')):
            self.touche(ouvrir)
            self.assertEqual((u.PC.camera.tag,u.PC.deplacement),(camera,1))
            self.touche(fermer)
            self.assertEqual((u.PC.camera.tag,u.PC.deplacement,u.PC.regard),('Joueur',0,0))

        # Revente en deux appuis, porte close et blason d'origine.
        self.aller(-153.70,10.6)
        self.touche('R')
        self.assertIn(BRAISE,self.data['maisons'])
        self.touche('R')
        self.assertFalse(self.data['maisons'])
        self.assertEqual(self.data['sac']['or'],145)
        self.assertEqual(s.objects['Porte_'+BRAISE].static_mesh_component.blocage,'CollisionResponseType.ECR_BLOCK')
        self.assertEqual(self.prets()['portes'],self.initial['portes'])
        self.assertEqual(self.prets()['blasons'],self.initial['blasons'])

        # Banque.
        self.aller(-139.05,11.)
        self.touche('E')
        self.assertEqual(self.data['banque']['or'],145)
        self.touche('Tab','F')
        self.assertEqual((self.data['sac']['Cristal'],self.data['sac']['or']),(1,0))

        self.assertIsNone(jeu._failed)
        self.assertFalse([l for l in u.journal if l[0]=='erreur'])
        jeu.uninstall()
        self.assertEqual(self.prets(),self.initial)
        self.assertFalse(u.RAPPELS)

    def test_armes(self):
        self.entrer('Three')
        self.touche('Two')
        self.assertEqual(self.data['arme'],'aube')
        self.assertEqual(self.s.collection.worn,'aube')
        self.assertIn('À découvrir',self.s.notice)
        self.aller(-143.8,.47)
        self.touche('E','Two')
        self.assertEqual((self.data['arme'],self.s.collection.worn),('marees','marees'))
        self.assertEqual(u.HEROS.mesh.skeletal_mesh_asset.get_name(),'SK_RouteMarees')
        self.touche('B')
        self.assertEqual((self.data['arme'],self.s.collection.worn),('aube','aube'))
        # Pendant une frappe, la tenue attend la fin du mouvement.
        u.HEROS.mesh.montage=u.Asset('AM_ComboAttack')
        self.touche('B')
        self.assertEqual(self.data['arme'],'aube')
        u.HEROS.mesh.montage=None
        self.image(3)
        self.assertEqual((self.data['arme'],self.s.collection.worn),('marees','marees'))

    def test_arme_verrouillee(self):
        """La règle est gardée deux fois : l'écran prévient, le service refuse."""
        self.entrer()
        with unittest.mock.patch.object(self.s.game,'demander') as demande:
            self.touche('Three')
            demande.assert_not_called()
        self.assertFalse(self.s.game.equip('phenix')[0])

    def test_lumieres(self):
        """Lampe de la maison, brume sous la pluie, et pluie retenue par le toit."""
        lampe=self.s.objects['Ambiance_'+BRAISE].composants[u.PointLightComponent]
        brume=self.s.objects['Ciel_Brume'].composants[u.ExponentialHeightFogComponent]
        self.entrer()
        self.assertGreater(brume.p['fog_density'],.0126)
        self.assertLess(brume.p['fog_density'],.2)
        self.assertFalse(self.s.objects['Averse_Pluie'].cache)
        self.ouvrir_atelier()
        self.assertTrue(self.s.objects['Averse_Pluie'].cache)
        for attendu in (900*.89,0.,900.):
            self.touche('L')
            self.assertAlmostEqual(lampe.p['intensity'],attendu)
            self.assertIsNotNone(lampe.p['light_color'])

    def test_meteo(self):
        """La pluie finit seule, l'éclaircie aussi."""
        self.entrer()
        ciel=self.s.ciel
        for duree,cible in ((165.,0.),(218.,1.)):
            ciel.front=duree-.1
            self.image(3)
            self.assertNotEqual(ciel.target,cible)
            self.image(6)
            self.assertEqual(ciel.target,cible)

    def test_gardes(self):
        """Un garde se tourne vers le joueur, rit une fois, puis reprend sa pose une seule fois."""
        self.entrer()
        self.aller(-166.27,3.80)
        self.touche('E')
        self.assertIn('brume',self.data['prises'])
        garde=self.s.objects['Veille_Lame']
        corps=garde.skeletal_mesh_component
        self.aller(-141.6,5.6)
        cap=garde.cap.yaw
        self.image(60)
        self.assertGreater(abs(garde.cap.yaw-cap),5.)
        sons=len(u.SONS)
        self.touche('E','E','E')
        self.assertEqual((corps.anime,len(u.SONS)),(('Emote_Laugh',False),sons+1))
        with unittest.mock.patch.object(corps,'play_animation',wraps=corps.play_animation) as jouer:
            self.image(180)
            self.assertEqual([a.args[0].get_name() for a in jouer.call_args_list],['Repos'])
        # Six secondes de silence : le dialogue repart du début, sans nouveau rire avant trente secondes.
        self.image(240)
        self.touche('E','E','E')
        self.assertEqual(len(u.SONS),sons+1)

    def test_techniques(self):
        self.entrer('One')
        self.aller(-142.,2.18)
        self.touche('L')
        self.assertEqual(self.monde.garde.current_hp,5-VOIES['Kwang'].degats)
        self.touche('L')
        self.assertEqual(self.monde.garde.current_hp,5-VOIES['Kwang'].degats)
        self.assertEqual(self.s.notice,'Technique en recharge')
        self.touche('X')
        self.assertEqual(self.s.notice,'Vitalité au maximum')
        u.HEROS.p['Current HP']=4.
        self.touche('X')
        self.assertEqual(u.HEROS.current_hp,7.)
        # Changer de voie ne remet pas la recharge à zéro.
        self.touche('K','Two','Enter','X')
        self.assertEqual(self.s.notice,'Technique en recharge')
        self.assertFalse(u.HEROS.elans)

    def test_un_double_appui_ne_compte_qu_une_fois(self):
        self.entrer()
        self.aller(-139.05,11.)
        # La réponse est retenue : sur une machine chargée, elle arrivait parfois avant le second appui, qui comptait alors pour de bon.
        service,lien=self.s.game,self.s.game._lien
        with unittest.mock.patch.object(service,'relever'),unittest.mock.patch.object(lien,'demandes',unittest.mock.Mock(wraps=lien.demandes)) as demandes:
            for tenues in ({'E'},(),{'F'},()):self.image(1,tenues,attendre=False)
        # Le second appui n'est jamais parti. Le solde seul ne le dirait pas : il est lu avant la réponse à un second ordre.
        demandes.put.assert_called_once()
        self.attendre_reponse()
        self.image()
        self.assertEqual((self.data['banque']['or'],self.data['sac']['or']),(35,0))


class PartieSecours(Partie):
    """La même partie avec l'interface de secours, quand les Widget Blueprints manquent."""
    planches=False


class Clavier(Banc):
    CHIFFRES={'One':'Ampersand','Two':'E_AccentAigu','Three':'Quote'}

    def test_rangee_de_chiffres(self):
        """Un clavier français nomme la rangée 1, 2, 3 autrement. Le pavé numérique ne change pas."""
        for nom in ('One','Two','Three'):
            for touche in (nom,self.CHIFFRES[nom],'NumPad'+nom):
                self.touche('NumPadOne' if nom!='One' else 'NumPadThree')
                self.touche(touche)
                self.assertEqual(self.s.galerie.index,('One','Two','Three').index(nom),touche)
        self.entrer('E_AccentAigu')
        self.aller(-143.8,.47)
        self.touche('E','E_AccentAigu')
        self.assertEqual(self.data['arme'],'marees')
        self.touche('Ampersand')
        self.assertEqual(self.data['arme'],'aube')


class InterfaceMasquee(Banc):
    def visibles(self):return [t for t in self.s.last_text if t]

    def test_vente(self):
        self.entrer()
        self.acheter_braise()
        self.aller(-153.70,10.6)
        self.image(200)
        self.touche('H')
        self.image(20)
        self.assertFalse(self.visibles())
        self.touche('R')
        self.assertIn(BRAISE,self.data['maisons'])
        self.assertIn('Vente    •    Les trois plans seront effacés',self.visibles())
        # Masquer de nouveau l'interface reprend la confirmation au début.
        self.touche('H','R')
        self.assertIn(BRAISE,self.data['maisons'])
        self.assertTrue(self.visibles())
        self.touche('R')
        self.assertFalse(self.data['maisons'])

    def test_achat(self):
        self.entrer()
        self.aller(-143.8,.47)
        self.touche('E')
        self.aller(-153.70,10.18)
        self.touche('H','E')
        self.assertFalse(self.data['maisons'])
        self.assertTrue(any('Confirmer l’achat' in str(t) for t in self.visibles()))
        self.touche('H','E')
        self.assertFalse(self.data['maisons'])
        self.touche('E')
        self.assertIn(BRAISE,self.data['maisons'])


class Pannes(Banc):
    """Le service meurt ou se tait pendant chacune des dix opérations. La partie continue."""
    def voie(self):
        return ('Enter',),lambda:self.s.galerie.active=='Kwang'
    def technique(self):
        self.entrer()
        u.HEROS.p['Current HP']=4.
        return ('X',),lambda:u.HEROS.current_hp==7.
    def loot(self):
        self.entrer()
        self.aller(-143.8,.47)
        return ('E',),lambda:self.data['prises']==['escale']
    def equip(self):
        self.entrer()
        self.aller(-143.8,.47)
        self.touche('E')
        return ('Two',),lambda:self.data['arme']==self.s.collection.worn=='marees'
    def buy(self):
        self.entrer()
        self.aller(-143.8,.47)
        self.touche('E')
        self.aller(-153.70,10.18)
        return ('E','E'),lambda:BRAISE in self.data['maisons']
    def sell(self):
        self.entrer()
        self.acheter_braise()
        self.aller(-153.70,10.6)
        return ('R','R'),lambda:not self.data['maisons']
    def decorate(self):
        self.entrer()
        self.acheter_braise()
        self.aller(-156.30,14.87)
        return ('E',),lambda:self.data['blasons']=={BRAISE:'Sauge'}
    def transfer(self):
        self.entrer()
        self.aller(-139.05,11.)
        return ('E',),lambda:self.data['banque']['or']==35
    def furnish(self):
        self.entrer()
        self.ouvrir_atelier()
        return ('E',),lambda:len(self.s.game.layout(BRAISE)['items'])==1
    def activate(self):
        self.entrer()
        self.ouvrir_atelier()
        return ('P',),lambda:self.s.game.active(BRAISE)==1

    def eprouver(self,preparer,code):
        touches,faite=preparer()
        s=self.s
        avant=copy.deepcopy(self.data)
        pannes=s.game.pannes
        self.touche(*touches[:-1])
        self.remplacer_service(code)
        lignes=len(u.journal)
        self.plus_long=0.
        # Des images serrées, sans jamais laisser d'avance au service.
        self.image(1,{touches[-1]},attendre=False)
        fin=time.monotonic()+5.
        while s.game.occupe:
            self.assertLess(time.monotonic(),fin)
            self.image(attendre=False)
            time.sleep(.002)
        orea_service.DELAI=5.
        self.assertLess(self.plus_long,self.DELAI/2,'une image a attendu le service')
        self.assertIs(self.s,s,jeu._failed)
        self.assertEqual(s.game.pannes,pannes+1)
        self.assertEqual(self.data,avant)
        self.assertFalse(faite())
        # D'autres modules écrivent au journal pendant la panne : l'annonce peut ne pas être la dernière ligne.
        self.assertTrue(any('OREA service relancé' in l[1] for l in u.journal[lignes:]),u.journal[lignes:])
        # Le même geste réussit ensuite, avec l'état d'avant la panne.
        self.touche(*touches)
        self.assertTrue(faite(),s.notice)
        self.assertIsNone(jeu._failed)

    def test_arret_annonce(self):
        self.loot()
        self.remplacer_service(MORT)
        self.touche('E')
        self.assertEqual(self.s.notice,PERDUE)

    def test_mort_au_repos(self):
        """Un service mort entre deux commandes est remplacé avant l'envoi : rien n'est perdu."""
        touches,faite=self.loot()
        self.s.game._lien.proc.kill()
        self.s.game._lien.proc.wait()
        self.touche(*touches)
        self.assertTrue(faite())
        self.assertEqual(self.s.game.pannes,0)

    def test_voie_et_recharges_survivent(self):
        touches,faite=self.technique()
        self.touche(*touches)
        self.assertTrue(faite())
        self.s.game._lien.proc.kill()
        self.s.game._lien.proc.wait()
        self.touche('X')
        self.assertEqual(self.s.notice,'Technique en recharge')
        self.assertEqual(u.HEROS.current_hp,7.)

    def test_fermer_l_atelier_pendant_l_attente(self):
        self.furnish()
        self.remplacer_service(MUET)
        self.image(1,{'E'},attendre=False)
        self.image(1,{'M'},attendre=False)
        self.assertFalse(self.s.atelier.enabled)
        self.assertEqual((u.PC.camera.tag,u.PC.deplacement),('Joueur',0))
        self.attendre_reponse()
        self.image(2)
        self.assertEqual(self.s.notice,PERDUE)

    def test_l_atelier_attend_sa_reponse(self):
        """Le meuble envoyé ne bouge plus tant que le service n'a pas répondu."""
        self.furnish()
        avant=self.s.atelier.draft
        self.remplacer_service(MUET)
        for tenues in ({'E'},{'Right'},(),{'Right'},{'Tab'}):self.image(1,tenues,attendre=False)
        self.assertEqual(self.s.atelier.draft,avant)
        self.attendre_reponse()
        self.touche('Right')
        self.assertNotEqual(self.s.atelier.draft,avant)

    def test_le_menu_attend_sa_reponse(self):
        self.remplacer_service(MUET)
        for tenues in ({'Enter'},{'Two'},()):self.image(1,tenues,attendre=False)
        self.assertEqual(self.s.galerie.index,0)
        self.attendre_reponse()
        self.touche('Two','Enter')
        self.assertEqual(self.s.galerie.active,'Yin')

    def test_frappe_commencee_pendant_l_attente(self):
        self.equip()
        self.image(1,{'Two'},attendre=False)
        u.HEROS.mesh.montage=u.Asset('AM_ComboAttack')
        self.attendre_reponse()
        self.image(3)
        self.assertEqual((self.data['arme'],self.s.collection.worn),('marees','aube'))
        u.HEROS.mesh.montage=None
        self.image(3)
        self.assertEqual(self.s.collection.worn,'marees')

    def test_quitter_pendant_l_attente(self):
        self.loot()
        faux=self.remplacer_service(MUET)
        self.image(1,{'E'},attendre=False)
        while self.s.game._lien.limite is None:time.sleep(.001)
        t=time.monotonic()
        jeu.uninstall()
        self.assertIsNotNone(faux.poll())
        self.assertLess(time.monotonic()-t,self.DELAI)
        self.assertEqual(self.prets(),self.initial)


def _panne(operation,code):
    return lambda self:self.eprouver(getattr(self,operation),code)
for _op in ('voie','technique','loot','equip','buy','sell','decorate','transfer','furnish','activate'):
    for _nom,_code in (('muet',MUET),('mort',MORT)):
        setattr(Pannes,f'test_{_op}_{_nom}',_panne(_op,_code))


class Restitution(Banc):
    """Après une erreur dans n'importe quel écran, le joueur retrouve tout ce qu'il avait au début."""
    def ecrans(self):
        return dict(
            voies=lambda:None,
            quai=self.entrer,
            subjective=lambda:(self.entrer(),self.touche('V')),
            course=lambda:(self.entrer('Two'),self.image(2,{'LeftShift'})),
            inventaire=lambda:(self.entrer(),self.touche('I')),
            portrait=lambda:(self.entrer(),self.touche('C')),
            reliques=lambda:(self.entrer(),self.touche('O')),
            atelier=lambda:(self.entrer(),self.ouvrir_atelier()),
            achat=lambda:(self.entrer(),self.acheter_braise()))

    def casser(self):
        def erreur(*a):raise TypeError('panne simulée')
        self.s.ciel.update=self.s.galerie.panel_tick=self.s.vivre=erreur
        self.image()
        self.assertIsNone(self.s)
        self.assertIn('panne simulée',jeu._failed)

    def recommencer(self):
        jeu.uninstall()
        self.setUp()

    def test_erreur_dans_chaque_ecran(self):
        for nom,ouvrir in self.ecrans().items():
            with self.subTest(nom):
                ouvrir()
                self.casser()
                self.assertEqual(self.prets(),self.initial)
                self.assertTrue(all(x.arrete for x in u.SONS))
            self.recommencer()

    def test_une_etape_qui_echoue_n_arrete_pas_les_autres(self):
        def refus(*a,**k):raise RuntimeError('refus')
        s=self.s
        s.galerie.close=s.ciel.close=refus
        with unittest.mock.patch.object(u.WidgetLibrary,'set_input_mode_game_only',refus):self.casser()
        attendu={**self.initial,'mode':'menu'}
        self.assertEqual(self.prets(),attendu)
        self.assertIsNotNone(s.game._lien.proc is None or s.game._lien.proc.poll())

    def test_verrous_d_un_autre_systeme(self):
        """Le compteur d'Unreal est partagé : ne rendre que ce que la partie a pris."""
        u.PC.set_ignore_move_input(True)
        self.s.figer(True)
        self.assertEqual((u.PC.deplacement,u.PC.regard),(2,1))
        jeu.uninstall()
        self.assertEqual((u.PC.deplacement,u.PC.regard),(1,0))

    def test_relancer_pendant_la_partie(self):
        self.entrer('Two')
        vitesse=u.HEROS.character_movement.max_walk_speed
        self.acheter_braise()
        for _ in range(3):
            jeu.install()
            self.image(3)
            self.entrer('Two')
            self.assertEqual(self.data,initial())
            self.assertEqual(u.HEROS.character_movement.max_walk_speed,vitesse)
        self.assertEqual(len(u.RAPPELS),1)
        jeu.uninstall()
        self.assertEqual(self.prets(),self.initial)

    def test_changer_de_carte(self):
        self.entrer()
        proc=self.s.game._lien.proc
        ancien,u.MONDE=u.MONDE,u.World('/Game/Autre/UEDPIE_0_L_Autre.L_Autre')
        ancien.valide=False
        self.image()
        self.assertIsNone(self.s)
        self.assertIsNotNone(proc.poll())
        self.assertTrue(all(x.arrete for x in u.SONS))
        self.assertFalse(u.VUE.poses)
        u.MONDE,ancien.valide=ancien,True
        self.image(2)
        self.assertTrue(self.s.galerie.opened)

    def test_fin_de_jeu(self):
        self.entrer()
        proc=self.s.game._lien.proc
        u.EN_JEU=False
        self.image()
        self.assertIsNone(self.s)
        self.assertIsNotNone(proc.poll())

    def test_fin_de_jeu_apres_le_ramassage(self):
        """Unreal a déjà repris la mémoire des écrans quand la partie se ferme."""
        self.touche('Enter','I')
        for w in (*u.VUE.poses,u.HEROS,self.monde):w.valide=None
        u.journal.clear()
        u.EN_JEU=False
        self.image()
        self.assertIsNone(self.s)
        self.assertEqual([x for x in u.journal if 'fermeture' in str(x)],[])

    def test_garde_vaincu_puis_oublie_par_le_moteur(self):
        """Le corps du garde disparaît, puis sa mémoire est reprise : la partie continue."""
        self.entrer()
        interface=self.s.ui
        for etat in (False,None):
            self.monde.garde.valide=etat
            self.image(40)
            self.assertIsNone(jeu._failed)
            self.assertIs(self.s.ui,interface,'la belle interface reste en place')
        self.aller(-143.8,.47)
        self.touche('E')
        self.assertEqual(self.data['prises'],['escale'])

    def test_ouverture_interrompue(self):
        """Une erreur au montage de la partie referme aussi ce qui était déjà ouvert."""
        jeu.uninstall()
        liens=[]
        class Temoin(jeu.Autorite):
            def __init__(self,chemin):
                super().__init__(chemin)
                liens.append(self._lien)
        def refus(s):raise RuntimeError('étiquette invalide')
        with unittest.mock.patch.multiple(jeu,Guet=refus,Autorite=Temoin):
            jeu.install()
            self.image(2)
        self.assertIn('étiquette invalide',jeu._failed)
        self.assertEqual(len(liens),1)
        self.assertTrue(liens[0].ferme)
        self.assertEqual(self.prets(),self.initial)
        self.assertTrue(all(x.arrete for x in u.SONS))


if __name__=='__main__':unittest.main()
