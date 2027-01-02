"""Tests hors moteur des volumes, des supports et des commandes de l'atelier.

Les doubles de la dernière suite servent au contrôle de flux. Ils ne remplacent
ni la validation visuelle, ni la vérification des APIs sur le projet Unreal.
"""
import copy
import importlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
from types import SimpleNamespace
from orea_mobilier import (CATALOG,ROOM,MAX_ITEMS,search,overlaps,Box,candidate,validate,
                           lift,revised,child_of,reprise)
from orea_rules import Partie,check,default_layout,initial,DROPS,HOUSES
import orea_mobilier

BRAISE='MaisonBraise'
def layout(*items):
    return {**default_layout(),'items':list(items)}

def cur(kind='table',x=0,y=4.5,angle=0,base=(),key=BRAISE,grid=True):
    return candidate(key,kind,x,y,angle,base,grid)

class Volumes(unittest.TestCase):
    def test_catalogue(self):
        self.assertEqual(len(set(f.asset for f in CATALOG.values())),len(CATALOG))
        self.assertEqual(MAX_ITEMS,12)
        self.assertEqual(search('marees'),['harpe'])
        self.assertEqual(search('biblio','Favoris',['livres']),['livres'])
        self.assertEqual(search('SOUPER','Salon'),[])
        self.assertEqual(search('tabledecorail'),['table'])
        self.assertEqual(set(ROOM),set(HOUSES))
        for key in ROOM:
            _,x,y,_,cx,cy=HOUSES[key]
            self.assertAlmostEqual(ROOM[key][2],cx-x)
            self.assertAlmostEqual(ROOM[key][3],cy-y)
            for k in CATALOG:
                with self.subTest(key=key,k=k):
                    for px,py in [(0,4.5),(-1.5,4.5),(-3.5,4.5),(-2.5,1.25),(1.5,3.25),(1.5,4),(0,6.25)]:
                        try:
                            validate(layout(cur(k,px,py,key=key)),key);break
                        except ValueError:pass
                    else:self.fail('Aucune position valide')
    def test_grid(self):
        self.assertEqual(cur(x=.235,y=4.19,angle=-15),dict(kind='table',x=.25,y=4.25,z=0.,yaw=345))
        self.assertEqual(cur(x=.235,y=4.19,grid=False)['x'],.235)
        self.assertEqual(cur('siege',x=.5,base=[cur(x=.459,grid=False)])['x'],.459)
    def test_obstacles(self):
        for key,(w,d,cx,cy) in ROOM.items():
            for x,y in [(0,1.3),(cx,cy),(-.194*w,d-1),(.292*w,d-2),(-.286*w,3),
                        (.412*w,2.7),(w*.5,4.5),(0,d),(-19,0)]:
                with self.subTest(key=key,x=x,y=y):
                    with self.assertRaises(ValueError):
                        validate(layout(cur('siege',x,y,key=key)),key)
    def test_rotation(self):
        a,b=Box(0,0,1,.20,45),Box(.2,.2,1,.2,45)
        self.assertFalse(overlaps(a,b))
        self.assertTrue(overlaps(a,b._replace(yaw=-45)))
        self.assertFalse(overlaps(a,b._replace(z=4,yaw=-45)))
        self.assertFalse(overlaps(Box(0,0,1,1),Box(1,0,1,1),0))
        validate(layout(cur(),cur('siege',1,4.5)))
        with self.assertRaises(ValueError):
            validate(layout(cur(),cur('siege',.75,4.5)))
    def test_wall_and_ceiling(self):
        for key in ROOM:
            a=cur('banniere',-4.1,4.5,key=key)
            b=cur('lustre',-2.25,4.5,key=key)
            self.assertEqual(a['yaw'],90)
            self.assertEqual(b['z'],2.935)
            validate(layout(a,b),key)
            for item in (a,b):
                for field in ('x','z'):
                    with self.assertRaises(ValueError):
                        validate(layout({**item,field:item[field]-.03}),key)
            with self.assertRaises(ValueError):
                validate(layout(cur('lustre',0,3.5,key=key)),key)
    def test_support(self):
        t=cur()
        candle=cur('bougie',.25,4.5,base=[t])
        self.assertTrue(child_of(candle,t))
        self.assertEqual(lift(candle,[candle,t]),lift(t,[t]))
        validate(layout(candle,t))
        validate(layout(t,candle))
        for z in [0,.001,.565,.7,.84]:
            with self.assertRaises(ValueError):
                validate(layout(t,{**candle,'z':z}))
        with self.assertRaises(ValueError):
            validate(layout(candle))
        old=[t,candle]
        new=revised(old,0,cur(x=-.5,angle=90))
        self.assertEqual((new[1]['x'],new[1]['y'],new[1]['yaw']),(-.5,4.25,90))
        self.assertEqual(old,[t,candle])
        validate(layout(*new))
        with self.assertRaises(ValueError):
            validate(layout(*revised(new,0,None)))
        with self.assertRaises(ValueError):
            validate(layout(t,cur('atlas',.49,4.5,base=[t])))
    def test_rug(self):
        rug=cur('tapis')
        validate(layout(rug,cur()))
        self.assertGreater(lift(cur(),[rug,cur()]),lift(rug,[rug,cur()]))
        with self.assertRaises(ValueError):
            validate(layout(rug,cur('tapis',.5,4.5)))
    def test_coffre_degage(self):
        """Un meuble ne se pose ni dans le coffre de la maison, ni devant."""
        for x,label in ((3.25,'coffre'),(1.6,'accès au coffre')):
            with self.assertRaisesRegex(ValueError,'Obstacle • '+label+'$'):
                validate(layout(cur('siege' if x<2 else 'table',x,1.51,grid=False)))
    def test_sauge_07(self):
        """Les murs de la nouvelle Sauge : deux foyers, l'escalier et un pupitre, et plus de lit ni de tapis sculptés."""
        sauge='MaisonSauge'
        with patch.dict(orea_mobilier.BATI,{sauge:'sauge07'}):
            for x,y,label in ((-1.86,6.5,'cheminée'),(-3.2,1.8,'poêle'),(-4.3,3.,'escalier'),(-2.2,4.1,'escalier'),(1.45,4.7,'poteau'),
                              (-2.4,2.7,'pupitre'),(-1.5,2.7,'accès au pupitre'),(0,1.3,'entrée'),(3.3,1.5,'coffre')):
                with self.subTest(label),self.assertRaisesRegex(ValueError,'Obstacle • '+label+'$'):
                    validate(layout(cur('bougie',x,y,key=sauge,grid=False)),sauge)
            with self.assertRaisesRegex(ValueError,'fenêtre'):
                validate(layout(cur('livres',-3.2,.4,key=sauge,grid=False)),sauge)
            libre=[cur('siege',3.4,6.2,key=sauge),cur('tapis',0,4.5,key=sauge),cur('table',0,4.5,key=sauge),cur('lustre',-2.2,4.5,key=sauge),cur('banniere',4.8,3.2,key=sauge)]
            validate(layout(*libre),sauge)                                    # là où l'ancien lit tenait la place
            self.assertEqual((libre[3]['y'],libre[3]['z']),(2.62,1.97))
            self.assertEqual(lift(libre[0],[libre[0]],sauge),0.)
            self.assertEqual(lift(libre[2],libre,sauge),CATALOG['tapis'].hauteur)
            with self.assertRaisesRegex(ValueError,'mezzanine'):
                validate(layout(cur('banniere',4.8,6.2,key=sauge)),sauge)
            for k in CATALOG:
                with self.subTest(k):
                    for px,py in [(0,4),(2.5,4),(3.3,5.5),(4.8,3.2)]:
                        try:
                            validate(layout(cur(k,px,py,key=sauge)),sauge);break
                        except ValueError:pass
                    else:self.fail('Aucune position valide')
    def test_sauge_07_contre_le_mur(self):
        """Dans la Sauge 07, l'étoffe touche les poutres au lieu de flotter à trente centimètres, et un meuble s'adosse au mur."""
        sauge='MaisonSauge'
        w=orea_mobilier.ROOM[sauge][0]
        with patch.dict(orea_mobilier.BATI,{sauge:'sauge07'}):
            for x,y in ((w/2-.3,3.25),(-w/2+.3,.9),(1.9,.2)):
                b=candidate(sauge,'banniere',x,y,0.)
                plan={**default_layout(),'items':[b]}
                validate(plan,sauge)
                dos=min(w/2-abs(b['x']),b['y'])-orea_mobilier.CATALOG['banniere'].profondeur/2
                self.assertTrue(.05<=dos<=.07,(b,dos))                                 # les poutres sortent du mur de six centimètres
            validate({**default_layout(),'items':[cur('table',w/2-.55,3.6,90.,key=sauge)]},sauge)
            for x,y,kind in ((1.45,4.5,'bibliotheque'),(-3.5,.9,'bibliotheque')):
                with self.assertRaises(ValueError):validate({**default_layout(),'items':[cur(kind,x,y,key=sauge)]},sauge)
    def test_reprise(self):
        """Un plan d'avant les travaux garde tout ce que les nouveaux murs laissent en place."""
        sauge='MaisonSauge'
        table=cur('table',-2.,4.5,key=sauge)
        bougie=cur('bougie',-2.,4.5,base=[table],key=sauge)
        siege,lustre=cur('siege',.5,4.25,key=sauge),cur('lustre',2.25,4.5,key=sauge)
        avant=layout(bougie,table,siege,lustre)
        validate(avant,sauge)
        self.assertIs(reprise(avant,sauge),avant)
        with patch.dict(orea_mobilier.BATI,{sauge:'sauge07'}):
            with self.assertRaises(ValueError):validate(avant,sauge)
            apres=reprise(avant,sauge)
            validate(apres,sauge)
            self.assertEqual(apres['items'][0],siege)                          # la table et sa bougie étaient dans l'escalier
            self.assertEqual([i['kind'] for i in apres['items']],['siege','lustre'])
            self.assertEqual(len(avant['items']),4)
            self.assertIs(reprise(apres,sauge),apres)
            for bad in (None,{},layout({'kind':'table'}),layout(3),{**avant,'style':9},layout(*[siege]*13)):
                self.assertIs(reprise(bad,sauge),bad)
            d=initial()
            d['maisons'][sauge]=dict.fromkeys(d['sac'],0)
            d['sac']['or']-=HOUSES[sauge][3]
            d['prises']=['escale','brume']
            for k in d['prises']:
                d['sac']['or']+=DROPS[k][3];d['sac'][DROPS[k][4]]+=1
            d['plans'][sauge]={'actif':0,'configs':[avant,layout(),layout()]}
            lu=check(d)
            self.assertEqual(lu['plans'][sauge]['configs'][0],apres)
            self.assertIs(d['plans'][sauge]['configs'][0],avant)               # le fichier lu reste intact
    def test_sauge_07_comme_le_serveur(self):
        """Les mêmes murs, au centimètre, dans l'atelier d'Unreal et dans les règles du domaine."""
        root=Path(__file__).resolve().parents[3]
        houses=json.loads((root/'design/data/estate.json').read_text('utf-8'))['houses']
        room=next(r for h in houses if h['id']=='sage' for r in h['rooms'] if r['id']=='main')
        with patch.dict(orea_mobilier.BATI,{'MaisonSauge':'sauge07'}):
            ours={(n,b.x,round(b.y-ROOM['MaisonSauge'][1]/2,3),b.w,b.d) for n,b in orea_mobilier.fixed('MaisonSauge') if b.h==4}
        theirs={(n.replace('la ','').replace('le ','').replace('l’',''),x,z,w,d) for n,x,z,w,d in room['fixed']}
        self.assertEqual(ours,theirs)
    def test_invalid_input(self):
        bad=[None,True,{},'table',{**layout(),'style':True},{**layout(),'light':1.01},
             {**layout(),'grid':1},{**layout(),'favorites':['table','table']},
             {**layout(),'favorites':[{}]},layout(None),layout(cur(),{**cur(),'kind':['table']}),
             layout(*([cur()]*(MAX_ITEMS+1)))]
        for field in ('x','y','z','yaw'):
            for value in (True,'',float('nan'),-float('inf'),10**1000):
                bad.append(layout({**cur(),field:value}))
        for invalid in bad:
            with self.assertRaises(ValueError):
                validate(invalid)

class Mesh:
    def __init__(self,name):
        self.name=name
    def get_editor_property(self,key):
        if key=='static_materials':
            return [SimpleNamespace(get_editor_property=lambda k:'sea' if k=='material_slot_name' else 'SeaMat')]
        raise AttributeError(key)

class Actor:
    def __init__(self):
        c=self.static_mesh_component=MagicMock()
        c.static_mesh=Mesh('Vide')
        c.get_material.side_effect=lambda i:getattr(self,'material','SeaMat')
        def change(i,m):self.material=m
        c.set_material.side_effect=change
        c.set_static_mesh.side_effect=lambda m:setattr(c,'static_mesh',m)
        self.light=MagicMock()
        self.light.get_editor_property.return_value=900.
    def get_component_by_class(self,cls):return self.light
    def set_actor_hidden_in_game(self,hidden):self.hidden=hidden
    def set_actor_enable_collision(self,on):self.solid=on
    def set_actor_location_and_rotation(self,p,r,*args):self.p,self.r=p,r

class Matiere:
    """Ce que rend une matière d'Unreal : son nom et son chemin."""
    def __init__(self,chemin):self.chemin=chemin
    def get_name(self):return self.chemin.rsplit('/',1)[1]
    def get_path_name(self):return self.chemin+'.'+self.get_name()

class Piece:
    """Une pièce de la maison assemblée, avec ses matières et ses étiquettes."""
    def __init__(self,*matieres,tags=()):
        self.m,self.tags=[Matiere('/Game/Orea/Maisons/Sauge07/Matieres/MI_Sauge07_'+n) for n in matieres],['Sauge07',*tags]
    def get_editor_property(self,k):return self.tags
    def get_num_materials(self):return len(self.m)
    def get_material(self,i):return self.m[i]
    def set_material(self,i,m):self.m[i]=m if isinstance(m,Matiere) else Matiere(m.name)
    def noms(self):return [m.get_name() for m in self.m]

class Lampe:
    def __init__(self,nom,*tags):self.nom,self.tags,self.force,self.teinte=nom,tags,10.,'ambre'
    def get_editor_property(self,k):return self.tags if k=='component_tags' else self.force
    def get_path_name(self):return self.nom
    def get_light_color(self):return self.teinte
    def set_light_color(self,t,srgb):self.teinte=t
    def set_intensity(self,f):self.force=f

class Commandes(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        game=self.game=Partie(Path(tmp.name)/'test.json')
        game.loot('escale')
        game.buy(BRAISE)
        actor_tags=['Meuble_Apercu','Meuble_Camera','Ambiance_'+BRAISE,'Maison_'+BRAISE]
        self.pool={k:Actor() for k in actor_tags+['Meuble_'+BRAISE+'_'+str(i) for i in range(MAX_ITEMS)]}
        module=MagicMock()
        module.Vector.side_effect=lambda x,y,z:SimpleNamespace(x=x,y=y,z=z)
        module.Rotator.side_effect=lambda **k:SimpleNamespace(**k)
        module.load_asset.side_effect=lambda p:Mesh(p)
        module.LinearColor.side_effect=lambda *k:k
        with patch.dict(sys.modules,{'unreal':module}):
            atelier=importlib.import_module('orea_deco').Atelier
        s=self.session=MagicMock()
        s.game=game
        game.occupe=False
        def demander(op,*args,suite):
            # Comme la vraie session : une panne revient en refus.
            try:reponse=getattr(game,op)(*args)
            except (OSError,ValueError) as exc:reponse=False,str(exc)
            suite(*reponse)
        s.demander.side_effect=demander
        s.objects=self.pool
        s.deco_row=7
        s.ui.rows=[None]*11
        s.pawn.get_actor_location.return_value=module.Vector(-15370.,-1240.,7900.)
        self.a=atelier(s)
        self.assertTrue(self.a.open(BRAISE))
        self.assertEqual(self.a.error,'')
        self.assertFalse(self.pool['Meuble_Apercu'].solid)
        self.assertFalse(self.pool['Meuble_Apercu'].hidden)
    def key(self,*keys):
        for k in keys:
            self.a.update(.1,{k},{k})
            self.a.update(.1,set(),set())
    def last(self):
        return self.game.layout(BRAISE)
    def test_salon(self):
        self.key('E','Tab','Right','Right','Right','Right','E')
        self.assertEqual(self.last()['items'],[cur(),cur('siege',1,4.5)])
        self.assertTrue(self.pool['Meuble_'+BRAISE+'_0'].solid)
        self.key('U')
        self.assertEqual(self.last()['items'],[cur()])
        self.key('J')
        self.assertEqual(len(self.last()['items']),2)
        self.key('P')
        self.assertEqual(self.last(),default_layout())
        self.assertTrue(self.pool['Meuble_'+BRAISE+'_0'].hidden)
        self.key('P','P','X','B')
        self.assertEqual(self.last()['items'],[cur('siege',1,4.5)])
        self.key('X','Left','R','E')
        self.assertEqual(self.last()['items'],[cur('siege',.75,4.5,15)])
        self.key('M')
        self.assertFalse(self.a.enabled)
        self.assertFalse(self.session.figer.call_args.args[0])
        self.assertIsNone(self.session.regarder.call_args.args[0])
        self.assertIsNone(self.session.last_text)
        self.assertEqual(Partie(self.game.path).layout(BRAISE),self.last())
    def test_couleur_recherche(self):
        self.key('E','Y','A','T','L','A','S','Enter','F','E','G','K','L')
        self.assertEqual(self.last()['items'][1]['kind'],'atlas')
        self.assertEqual(self.last()['items'][1]['z'],.56)
        self.assertEqual(self.last()['favorites'],['atlas'])
        self.assertEqual(self.last()['style'],1)
        self.assertEqual(self.last()['light'],2)
        self.assertFalse(self.last()['grid'])
        self.assertIn('wine',self.pool['Maison_'+BRAISE].material.name)
        self.key('M')
        self.game.sell(BRAISE)
        self.a.refresh(BRAISE)
        self.assertEqual(self.pool['Maison_'+BRAISE].material,'SeaMat')
        self.assertTrue(self.pool['Meuble_'+BRAISE+'_0'].hidden)
    def test_decor_de_demonstration(self):
        """La Sauge 07 est un assemblage : rien à reteindre, et son décor d'exemple s'efface devant les meubles du propriétaire."""
        Actor=type(self.pool['Maison_'+BRAISE])
        show=self.pool['Exemple_'+BRAISE]=Actor()
        mur,volet,rideau=Piece('Enduit_Bati'),Piece('Volet_Dehors','Fer_Dehors',tags=['Finitions=Volet']),Piece('Lin_Vent','LinSauge_Vent',tags=['Finitions=LinSauge'])
        rue,lampe,feu=Lampe('rue','Lumiere','Bati'),Lampe('lampe','Lumiere','Vie'),Lampe('feu','Lumiere','Vie','Feu')
        mesh=object()
        deco=self.a.__class__.__init__.__globals__                             # le même faux moteur pour les deux modules, quel que soit l'ordre des essais
        moteur=SimpleNamespace(StaticMeshComponent=mesh,PointLightComponent=object(),LinearColor=lambda *k:k,load_asset=Mesh,log_warning=self.fail)
        remplace=patch.object(deco['orea_finitions'],'u',moteur)
        remplace.start();self.addCleanup(remplace.stop)
        house=self.pool['Maison_'+BRAISE]=SimpleNamespace(get_components_by_class=lambda k:[mur,volet,rideau] if k is mesh else [rue,lampe,feu])
        with patch.dict(orea_mobilier.BATI,{BRAISE:'sauge07'}):
            self.key('E','K')
            self.assertEqual(self.last()['style'],1)
            self.assertEqual(volet.noms(),['MI_Sauge07_Volet_Dehors_Aurore','MI_Sauge07_Fer_Dehors'])
            self.assertEqual(rideau.noms(),['MI_Sauge07_Lin_Vent','MI_Sauge07_LinSauge_Vent_Aurore'])
            self.assertEqual(mur.noms(),['MI_Sauge07_Enduit_Bati'])
            self.assertEqual([l.force for l in (rue,lampe,feu)],[10.]*3)
            self.key('K','L')                                                    # crépuscule et clair de lune
            self.assertEqual(volet.noms()[0],'MI_Sauge07_Volet_Dehors_Crepuscule')
            self.assertEqual([l.force for l in (rue,lampe,feu)],[10.,7.5,5.5])
            self.assertEqual((lampe.teinte[2],feu.teinte),(1.,'ambre'))
            self.key('L')                                                        # éteinte : la rue et le feu veillent
            self.assertEqual([l.force for l in (rue,lampe,feu)],[10.,0.,3.5])
            self.assertTrue(show.hidden)
            self.assertFalse(show.solid)
            self.key('M')
            self.game.sell(BRAISE)
            self.a.refresh(BRAISE)
            self.assertFalse(show.hidden)
            self.assertTrue(show.solid)
            self.assertEqual(volet.noms()[0],'MI_Sauge07_Volet_Dehors')
            self.assertEqual(([l.force for l in (rue,lampe,feu)],lampe.teinte),([10.]*3,'ambre'))
    def test_fin_de_partie(self):
        """Une partie finie rend la maison comme la carte l'a posée : la suivante relit ses lampes et la croit dans son habit d'origine."""
        volet,lampe=Piece('Volet_Dehors',tags=['Finitions=Volet']),Lampe('lampe','Lumiere','Vie')
        mesh=object()
        deco=self.a.__class__.__init__.__globals__
        moteur=SimpleNamespace(StaticMeshComponent=mesh,PointLightComponent=object(),LinearColor=lambda *k:k,load_asset=Mesh,log_warning=self.fail)
        remplace=patch.object(deco['orea_finitions'],'u',moteur)
        remplace.start();self.addCleanup(remplace.stop)
        self.pool['Maison_'+BRAISE]=SimpleNamespace(get_components_by_class=lambda k:[volet] if k is mesh else [lampe])
        with patch.dict(orea_mobilier.BATI,{BRAISE:'sauge07'}):
            self.key('K','K','L','L')                                            # crépuscule, lumière éteinte
            self.assertEqual((volet.noms(),lampe.force),(['MI_Sauge07_Volet_Dehors_Crepuscule'],0.))
            self.key('M')
            self.a.deshabille(BRAISE)
            self.assertEqual((volet.noms(),lampe.force,lampe.teinte),(['MI_Sauge07_Volet_Dehors'],10.,'ambre'))
            self.assertEqual(self.a.dressed,{})
            self.a.deshabille(BRAISE)                                            # deux fois ne change rien
            self.assertEqual(lampe.force,10.)
    def test_sous_la_mezzanine(self):
        """La caméra ne monte pas dans le plancher haut de la Sauge 07 quand le meuble est dessous."""
        sauge='MaisonSauge'
        self.assertEqual(orea_mobilier.plafond(sauge,6.),3.41)
        with patch.dict(orea_mobilier.BATI,{sauge:'sauge07'}):
            plancher=min(b.z for n,b in orea_mobilier.fixed(sauge) if n=='mezzanine')
            self.assertEqual(orea_mobilier.plafond(sauge,2.),3.41)
            self.assertLess(orea_mobilier.plafond(sauge,5.),plancher-.1)
    def test_refus_et_reprise(self):
        old=copy.deepcopy(self.last())
        with patch.object(self.game,'furnish',side_effect=OSError('panne')):
            self.key('E')
        self.assertEqual(self.last(),old)
        self.assertTrue(self.pool['Meuble_'+BRAISE+'_0'].hidden)
        self.key('E','Tab','E')
        self.assertEqual(len(self.last()['items']),1)
        self.assertIn('Obstacle',self.a.error)
        self.key('X','Right','M')
        self.assertEqual(self.last()['items'],[cur()])
        self.assertAlmostEqual(self.pool['Meuble_'+BRAISE+'_0'].p.x,-15370.)
    def test_joueur(self):
        self.session.pawn.get_actor_location.return_value=SimpleNamespace(x=-15370.,y=-1637.)
        self.key('E')
        self.assertEqual(self.last(),default_layout())
        self.assertTrue(self.a.enabled)

if __name__=='__main__':unittest.main()
