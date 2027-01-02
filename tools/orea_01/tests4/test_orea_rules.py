import unittest, tempfile, json, math, os, copy, io, gc, subprocess, sys, threading, time
from pathlib import Path
from unittest.mock import patch
from orea_rules import Partie, HOUSES, DROPS, check, hinge, initial, swing_door, transaction
from orea_service import Autorite, dispatch, serve, encode

class Economie(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'voyage.json'
        self.jeu=Partie(self.path)
    def test_achat(self):
        s=self.jeu
        self.assertFalse(s.buy('MaisonBraise')[0])
        self.assertFalse(s.transfer('MaisonBraise',True)[0])
        self.assertTrue(s.loot('escale')[0])
        self.assertFalse(s.loot('escale')[0])
        self.assertTrue(s.buy('MaisonBraise')[0])
        self.assertFalse(s.buy('MaisonBraise')[0])
        self.assertEqual(s.data['sac']['or'],10)
        self.assertTrue(s.transfer('MaisonBraise',True)[0])
        self.assertFalse(s.transfer('banque',False)[0])
        s=Partie(self.path)
        self.assertTrue(s.transfer('MaisonBraise',False)[0])
        self.assertEqual(s.data['sac']['or'],10)
    def test_etapes(self):
        s=self.jeu
        for k in DROPS: self.assertTrue(s.loot(k)[0])
        s.transfer('banque',True,'objets')
        self.assertEqual(s.data['sac']['Cristal'],0)
        self.assertEqual(s.data['banque']['Cristal'],2)
        for k in HOUSES:self.assertTrue(s.buy(k)[0])
        s.transfer('banque',True)
        s=Partie(self.path)
        self.assertEqual(s.data['banque']['or'],40)
        s.transfer('banque',False,'or')
        self.assertEqual(s.data['banque']['Cristal'],2)
        self.assertEqual(s.data['sac']['or'],40)
        self.assertTrue(s.transfer('banque',False)[0])
        self.assertFalse(s.transfer('banque',False)[0])
    def test_erreur(self):
        s=self.jeu
        with patch('os.replace',side_effect=OSError()):
            self.assertRaises(OSError,s.loot,'escale')
            self.assertEqual(s.data,initial())
        self.path.write_text('{')
        self.assertRaises(ValueError,s.loot,'brume')
        self.assertEqual(self.path.read_text(),'{')
        self.assertRaises(ValueError,Partie,self.path)
    def test_modification(self):
        old=Partie(self.path)
        self.jeu.loot('coffre')
        self.assertRaises(ValueError,old.loot,'escale')
        self.assertEqual(Partie(self.path).data['prises'],['coffre'])
    def test_corruption(self):
        s=initial()
        s['banque']['or']=9000
        self.assertRaises(ValueError,check,s)
        s=initial()
        s['prises']=['escale','escale']
        self.assertRaises(ValueError,check,s)
    def test_blasons(self):
        s=self.jeu
        k='MaisonBraise'
        self.assertFalse(s.decorate(k)[0])
        self.assertFalse(self.path.exists())
        s.loot('escale')
        s.buy(k)
        s.transfer(k,True)
        before=s.data
        self.assertEqual(s.crest(k),'Braise')
        self.assertTrue(s.decorate(k)[0])
        after=Partie(self.path)
        self.assertEqual(after.crest(k),'Sauge')
        self.assertEqual(before['maisons'],after.data['maisons'])
        self.assertEqual(after.crest('MaisonBrume'),'Brume')
        self.assertTrue(after.decorate(k,-1)[0])
        self.assertEqual(after.crest(k),'Braise')
        self.assertRaises(ValueError,check,{**before,'blasons':{k:'error'}})
        self.assertRaises(ValueError,check,{**before,'blasons':{'MaisonSauge':'Brume'}})
        with patch('os.replace',side_effect=OSError()):
            self.assertRaises(OSError,after.decorate,k)
        self.assertEqual(after.crest(k),'Braise')
    def test_ancien_profil(self):
        s=self.jeu
        for k in DROPS:s.loot(k)
        for k in HOUSES:s.buy(k)
        s.transfer('banque',True,'or')
        s.transfer('MaisonSauge',True,'objets')
        old={k:v for k,v in s.data.items() if k not in ('blasons','arme','plans')}
        old['version']=1
        self.path.write_text(json.dumps(old))
        p=Partie(self.path)
        self.assertEqual(p.data,s.data)
        self.assertEqual(json.loads(self.path.read_text()),old)
        p.decorate('MaisonSauge')
        p=Partie(self.path)
        self.assertEqual(p.data['version'],3)
        self.assertEqual(p.crest('MaisonSauge'),'Brume')
        self.assertEqual(p.data['maisons'],s.data['maisons'])
        self.assertEqual(p.data['banque'],s.data['banque'])
    def test_v2_blason_coffre_et_arme_debloquee(self):
        k='MaisonBraise'
        s=self.jeu
        s.loot('coffre')
        s.buy(k)
        s.transfer(k,True)
        s.decorate(k)
        old={k:v for k,v in s.data.items() if k not in ('arme','plans')}
        old['version']=2
        self.path.write_text(json.dumps(old))
        p=Partie(self.path)
        self.assertEqual(p.data,s.data)
        self.assertEqual(p.crest(k),'Sauge')
        self.assertEqual(p.data['maisons'][k]['Perle'],1)
        self.assertEqual(json.loads(self.path.read_text()),old)
        self.assertTrue(p.unlocked('phenix'))
        self.assertFalse(p.unlocked('marees'))
        self.assertTrue(p.equip('phenix')[0])
        self.assertEqual(Partie(self.path).data['arme'],'phenix')
        self.assertEqual(json.loads(self.path.read_text())['version'],3)
    def test_equipement(self):
        s=self.jeu
        self.assertTrue(s.unlocked('aube'))
        self.assertFalse(s.unlocked('marees'))
        self.assertFalse(s.equip('phenix')[0])
        self.assertFalse(self.path.exists())
        self.assertRaises(ValueError,check,{**initial(),'arme':'marees'})
        self.assertRaises(ValueError,check,{**initial(),'arme':'inconnue'})
        s.loot('escale')
        s.transfer('banque',True)
        self.assertTrue(s.unlocked('marees'))
        with patch('os.replace',side_effect=OSError()):
            self.assertRaises(OSError,s.equip,'marees')
        self.assertEqual(s.data['arme'],'aube')
        self.assertTrue(s.equip('marees')[0])
        self.assertEqual(Partie(self.path).data['arme'],'marees')
        self.assertTrue(s.loot('coffre')[0])
        self.assertTrue(s.equip('phenix')[0])
        self.assertTrue(s.equip('aube')[0])
        self.assertEqual(Partie(self.path).data['banque']['Cristal'],1)
    def test_revente_sans_duplication(self):
        k='MaisonBraise'
        s=self.jeu
        self.assertFalse(s.sell(k)[0])
        s.loot('escale')
        s.equip('marees')
        etat=s.data
        s.buy(k)
        s.decorate(k)
        s.transfer(k,True)
        with patch('os.replace',side_effect=OSError()):
            self.assertRaises(OSError,s.sell,k)
        self.assertEqual(s.data['maisons'][k]['Cristal'],1)
        self.assertEqual(s.data['maisons'][k]['or'],10)
        self.assertTrue(s.sell(k)[0])
        self.assertFalse(s.sell(k)[0])
        self.assertEqual(s.data,etat)
        self.assertTrue(s.buy(k)[0])
        self.assertFalse(s.transfer(k,False)[0])
        self.assertTrue(s.sell(k)[0])
        self.assertEqual(Partie(self.path).data,etat)
    def test_stabilite_autres_coffres(self):
        s=self.jeu
        for key in DROPS: s.loot(key)
        for key in HOUSES: s.buy(key)
        s.transfer('MaisonSauge',True,'objets')
        s.transfer('banque',True,'or')
        before=s.data
        self.assertTrue(s.sell('MaisonBrume')[0])
        self.assertEqual(s.data['sac']['or'],275)
        self.assertEqual(s.data['banque'],before['banque'])
        self.assertEqual(s.data['maisons']['MaisonSauge'],before['maisons']['MaisonSauge'])
        self.assertEqual(Partie(self.path).data,s.data)


BRAISE='MaisonBraise'
TABLE={'kind':'table','x':0.,'y':4.5,'z':0.,'yaw':0}

class Amenagements(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'voyage.json'
        self.jeu=Partie(self.path)
    def test_trois_plans(self):
        s=self.jeu
        base=s.layout(BRAISE)
        first={**base,'items':[dict(TABLE)],'style':1,'favorites':['table']}
        self.assertFalse(s.furnish(BRAISE,first)[0])
        self.assertFalse(s.activate(BRAISE,1)[0])
        s.loot('escale')
        s.buy(BRAISE)
        self.assertTrue(s.furnish(BRAISE,first)[0])
        first['items'][0]['x']=99
        self.assertEqual(s.layout(BRAISE)['items'],[TABLE])
        s.layout(BRAISE)['items'].clear()
        self.assertEqual(s.layout(BRAISE)['items'],[TABLE])
        self.assertTrue(s.activate(BRAISE,1)[0])
        self.assertEqual(s.layout(BRAISE),base)
        self.assertTrue(s.furnish(BRAISE,{**base,'light':2})[0])
        self.assertTrue(s.activate(BRAISE,2)[0])
        self.assertTrue(s.furnish(BRAISE,{**base,'grid':False})[0])
        p=Partie(self.path)
        self.assertEqual(p.active(BRAISE),2)
        self.assertFalse(p.layout(BRAISE)['grid'])
        self.assertTrue(p.activate(BRAISE,1)[0])
        self.assertEqual(p.layout(BRAISE)['light'],2)
        self.assertTrue(p.activate(BRAISE,0)[0])
        self.assertEqual(p.layout(BRAISE)['items'],[TABLE])
        self.assertEqual(p.layout(BRAISE)['favorites'],['table'])
        self.assertTrue(p.sell(BRAISE)[0])
        self.assertEqual(p.data['plans'],{})
        self.assertTrue(p.buy(BRAISE)[0])
        self.assertEqual(p.layout(BRAISE),base)
    def test_aménagement_invalide(self):
        s=self.jeu
        s.loot('escale')
        s.buy(BRAISE)
        before=self.path.read_bytes()
        base=s.layout(BRAISE)
        for idx in [-1,3,True,'0']:
            self.assertFalse(s.activate(BRAISE,idx)[0])
        for placement in [[TABLE,TABLE],[{**TABLE,'x':400}],[{**TABLE,'x':float('nan')}],
                          [{**TABLE,'kind':'inconnu'}],[{**TABLE,'z':-500}]]:
            self.assertFalse(s.furnish(BRAISE,{**base,'items':placement})[0])
        for fields in [{'grid':1},{'light':-2},{'style':7},{'obscur':{}},{'favorites':['nulle']}]:
            self.assertFalse(s.furnish(BRAISE,{**base,**fields})[0])
        self.assertEqual(self.path.read_bytes(),before)
        with patch('os.replace',side_effect=OSError()):
            self.assertRaises(OSError,s.furnish,BRAISE,{**base,'style':2})
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(s.layout(BRAISE),base)
    def test_plan_inactif_invalide(self):
        s=self.jeu
        s.loot('escale')
        s.buy(BRAISE)
        s.activate(BRAISE,2)
        d=copy.deepcopy(s.data)
        d['plans'][BRAISE]['configs'][0]['items']=[{**TABLE,'x':100.}]
        self.assertRaises(ValueError,check,d)
        d=copy.deepcopy(s.data)
        d['plans']['MaisonBrume']=d['plans'].pop(BRAISE)
        self.assertRaises(ValueError,check,d)


class Coherence(unittest.TestCase):
    """Un état trafiqué est refusé, même si le total de l'or reste juste."""
    def setUp(self):
        self.p=Partie(None)
        for k in DROPS:self.p.loot(k)
        self.p.buy(BRAISE)
    def refuse(self,change):
        d=copy.deepcopy(self.p.data)
        self.assertEqual(check(copy.deepcopy(d)),d)
        change(d)
        self.assertRaises(ValueError,check,d)
    def test_soldes(self):
        def negatif(d):
            d['sac']['Perle']-=2
            d['banque']['Perle']+=2
        self.refuse(negatif)
        self.refuse(lambda d:d['sac'].update(Perle=2))
        self.refuse(lambda d:d['sac'].update(Perle=0))
        self.refuse(lambda d:d['sac'].update(Perle=True))
        self.refuse(lambda d:d['sac'].update({'or':d['sac']['or']+1}))
    def test_butin_en_double(self):
        def double(d):
            d['prises'].append('coffre')
            d['sac']['or']+=DROPS['coffre'][3]
            d['sac']['Perle']+=1
        self.refuse(double)
    def test_maisons_et_armes(self):
        self.refuse(lambda d:d.update(arme='inconnue'))
        self.refuse(lambda d:d['blasons'].update({BRAISE:'Dragon'}))
        self.refuse(lambda d:d['blasons'].update(MaisonBrume='Brume'))
        self.assertEqual({k:v[3] for k,v in HOUSES.items()},{'MaisonBrume':275,BRAISE:135,'MaisonSauge':195})
    def test_arguments(self):
        avant=copy.deepcopy(self.p.data)
        for delta in (0,2,-2,True,1.):self.assertFalse(self.p.decorate(BRAISE,delta)[0])
        for sens in (1,0,None,'oui'):self.assertFalse(self.p.transfer('banque',sens)[0])
        self.assertEqual(self.p.data,avant)
    def test_plan_inchange(self):
        plan={**self.p.layout(BRAISE),'items':[TABLE]}
        self.assertTrue(self.p.furnish(BRAISE,plan)[0])
        self.assertEqual(self.p.furnish(BRAISE,plan),(False,'Plan inchangé'))
    def test_verrou(self):
        with tempfile.TemporaryDirectory() as t:
            chemin=Path(t)/'voyage.json'
            a=Partie(chemin)
            with transaction(chemin):
                self.assertRaises(OSError,a.loot,'escale')
            self.assertTrue(a.loot('escale')[0])


class Reprise(unittest.TestCase):
    """Un service neuf repart de l'état confirmé, et d'aucun autre."""
    def jouer(self,reprise,*commandes,path=None):
        sortie=io.BytesIO()
        serve(path,io.BytesIO(b''.join(map(encode,(reprise,*commandes)))),sortie,reprise=True)
        return list(map(json.loads,sortie.getvalue().splitlines()))
    def test_etat_voie_et_recharges(self):
        p=Partie(None)
        p.loot('escale')
        r=self.jouer(dict(data=p.data,voie='Yin',recharges={'X':3.}),['loot',['escale']],['technique',['X']],['technique',['L']])
        self.assertEqual(r[0][2],p.data)
        self.assertEqual([x[0] for x in r],[True,False,False,True])
    def test_reprise_trafiquee(self):
        bon=dict(data=initial(),voie=None,recharges={})
        self.assertTrue(self.jouer(bon)[0][0])
        riche=initial()
        riche['sac']['or']=9000
        for change in (dict(data=riche),dict(data=[]),dict(voie='Administrateur'),dict(voie=3),dict(recharges=[]),
                       dict(recharges={'X':-1}),dict(recharges={'Z':1}),dict(recharges={'X':1e9}),dict(autre=1)):
            r=self.jouer({**bon,**change},['loot',['escale']])
            self.assertEqual((len(r),r[0][0],r[0][2]),(1,False,None),change)
    def test_le_disque_fait_foi(self):
        with tempfile.TemporaryDirectory() as t:
            chemin=Path(t)/'voyage.json'
            Partie(chemin).loot('escale')
            r=self.jouer(dict(data=initial(),voie=None,recharges={}),path=chemin)
            self.assertFalse(r[0][0])
            r=self.jouer(dict(data=None,voie='Yin',recharges={}),path=chemin)
            self.assertEqual(r[0][2]['prises'],['escale'])
    def test_reprise_interdite_en_cours_de_partie(self):
        r=self.jouer(dict(data=initial(),voie=None,recharges={}),dict(data=initial(),voie=None,recharges={}),
                     ['reprendre',[initial()]])
        self.assertEqual([x[0] for x in r],[True,False,False])


class Lien(unittest.TestCase):
    """Le client ne croit pas un service incohérent et ne laisse aucun processus derrière lui."""
    def setUp(self):
        self.a=Autorite(None)
        self.addCleanup(self.a.close)
        self.a.loot('escale')
    def imposteur(self,reponse):
        lien=self.a._lien
        fin=time.monotonic()+5.
        while not lien.pret and time.monotonic()<fin:time.sleep(.001)
        code='import sys;sys.stdin.readline();sys.stdout.write('+repr(reponse)+');sys.stdout.flush();sys.stdin.read()'
        faux=subprocess.Popen([sys.executable,'-c',code],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        with lien.verrou:vrai,lien.proc=lien.proc,faux
        vrai.kill()
        vrai.communicate()
        return faux
    def test_reponses_incoherentes(self):
        riche=initial()
        riche['sac']['or']=9000
        for reponse in (json.dumps([True,'ok',riche])+'\n','pas du json\n','[1]\n','"'+'a'*70000+'"\n','[true,"coupé'):
            avant=copy.deepcopy(self.a.data)
            faux=self.imposteur(reponse)
            if not reponse.endswith('\n'):
                threading.Timer(.2,faux.kill).start()
            self.assertRaises(OSError,self.a.loot,'coffre')
            self.assertEqual(self.a.data,avant)
            self.assertIsNotNone(faux.poll())
        self.assertTrue(self.a.loot('coffre')[0])
        self.assertEqual(self.a.pannes,5)
    def test_service_muet(self):
        self.imposteur('')
        with patch('orea_service.DELAI',.15):
            t=time.monotonic()
            self.assertRaises(OSError,self.a.loot,'coffre')
        self.assertLess(time.monotonic()-t,3.)
        self.assertEqual(self.a.data['prises'],['escale'])
        self.assertTrue(self.a.loot('coffre')[0])
    def test_fermeture(self):
        proc=self.a._lien.proc
        self.a.close()
        self.assertIsNotNone(proc.poll())
        self.a.close()
        recu=[]
        self.assertTrue(self.a.demander('loot','coffre',suite=lambda *r:recu.append(r)))
        self.assertEqual(recu,[(False,'Session terminée')])
    def test_oubli(self):
        """Une session abandonnée sans fermeture ne laisse pas de service."""
        a=Autorite(None)
        proc=a._lien.proc
        del a
        gc.collect()
        self.assertIsNotNone(proc.wait(timeout=2.))
    def test_une_commande_a_la_fois(self):
        recu=[]
        self.assertTrue(self.a.demander('loot','coffre',suite=lambda *r:recu.append(r)))
        self.assertFalse(self.a.demander('loot','marin',suite=lambda *r:recu.append(r)))
        self.assertTrue(self.a.occupe)
        self.assertTrue(self.a.buy(BRAISE)[0])
        self.assertEqual(len(recu),1)
        self.assertEqual(self.a.data['prises'],['escale','coffre'])


class Serveur(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'voyage.json'
    def connect(self):
        a=Autorite(self.path)
        self.addCleanup(a.close)
        self.assertNotEqual(a.pid,os.getpid())
        return a
    def test_protocole(self):
        sorties=io.BytesIO()
        invalid=[['commit',[initial(),'achat']],['transfer',['banque',1,'tout']],
                 ['buy',[BRAISE,0]],['loot',['inconnu']],['activate',[BRAISE,True]],
                 ['__dict__',[]],['furnish',[BRAISE,{}]],{'path':'autre'},None]
        serve(self.path,io.BytesIO(b''.join(map(encode,invalid))),sorties)
        results=list(map(json.loads,sorties.getvalue().splitlines()))
        self.assertEqual(len(results),1+len(invalid))
        self.assertTrue(results[0][0])
        self.assertFalse(any(row[0] for row in results[1:]))
        self.assertFalse(self.path.exists())
    def test_types_et_taille(self):
        """Le service juge chaque argument avant les règles, et se tait après une ligne démesurée."""
        partie=Partie(None)
        with patch.dict('orea_service.OPERATIONS',{'loot':(lambda *a:self.fail('règle appelée'),(str,))}):
            for args in ([1],[None],[['escale']],[],['escale','escale'],'escale'):
                self.assertFalse(dispatch(partie,['loot',args])[0])
        sortie=io.BytesIO()
        longue=encode(['loot',['a'*9000]])
        serve(None,io.BytesIO(longue+encode(['loot',['escale']])),sortie)
        r=list(map(json.loads,sortie.getvalue().splitlines()))
        self.assertEqual([x[1] for x in r],['Oréa','Commande trop longue'])
    def test_serveur_et_redemarrage(self):
        a=self.connect()
        a.data['sac']['or']=9000
        self.assertFalse(a.buy(BRAISE)[0])
        self.assertEqual(a.data,initial())
        self.assertFalse(a.equip('marees')[0])
        self.assertTrue(a.loot('escale')[0])
        self.assertFalse(a.loot('escale')[0])
        self.assertTrue(a.equip('marees')[0])
        self.assertTrue(a.buy(BRAISE)[0])
        self.assertTrue(a.transfer(BRAISE,True)[0])
        self.assertTrue(a.decorate(BRAISE)[0])
        self.assertTrue(a.activate(BRAISE,1)[0])
        plan={**a.layout(BRAISE),'items':[TABLE]}
        self.assertTrue(a.furnish(BRAISE,plan)[0])
        self.assertFalse(a.furnish(BRAISE,{**plan,'items':[TABLE,TABLE]})[0])
        self.assertEqual(a.layout(BRAISE),plan)
        a.close()
        self.assertRaises(OSError,a.sell,BRAISE)
        b=self.connect()
        self.assertEqual(a.data,b.data)
        self.assertEqual(b.data['maisons'][BRAISE]['Cristal'],1)
        self.assertTrue(b.sell(BRAISE)[0])
        self.assertFalse(b.sell(BRAISE)[0])
        self.assertEqual(b.data['sac']['or'],145)
        self.assertEqual(b.data['sac']['Cristal'],1)
        self.assertEqual(Partie(self.path).data,b.data)
    def test_profil_invalide(self):
        self.path.write_text('{"version":3}')
        self.assertRaises(ValueError,Autorite,self.path)
        self.assertEqual(self.path.read_text(),'{"version":3}')
    def test_deux_clients(self):
        a=self.connect()
        b=self.connect()
        self.assertTrue(a.loot('coffre')[0])
        self.assertRaises(ValueError,b.loot,'escale')
        self.assertEqual(Partie(self.path).data,a.data)
    def test_absence_ecriture_directe(self):
        a=self.connect()
        self.assertFalse(hasattr(a,'commit'))
        self.assertFalse(a._request('commit',initial(),'solde')[0])
        self.assertFalse(a._request('buy',BRAISE,-3)[0])
        self.assertFalse(a._request('equip','a'*8200)[0])
        self.assertFalse(self.path.exists())
class Portes(unittest.TestCase):
    def test_trois_premieres_maisons_inchangees(self):
        gonds=hinge(['Porte_MaisonSauge'],12.)
        for q in (0.,.25,.5,.9,1.):
            angle=-176.*q*q*(3.-2.*q)
            t=math.radians(angle)
            for a,b in zip(swing_door(gonds,q),(-37.*math.sin(t),-37.*(1.-math.cos(t)),angle)):
                self.assertAlmostEqual(a,b,9)
    def test_etiquette_battant(self):
        gonds=hinge(['Porte_MaisonSauge','Battant=96,0'],30.)
        self.assertEqual(gonds,(30.,96.,0.))
        self.assertEqual(swing_door(gonds,0.),(0.,0.,30.))
        x,y,yaw=swing_door(gonds,1.)
        self.assertEqual((round(x,9),round(y,9),yaw),(0.,0.,126.))
    def test_maison_tournee(self):
        """La charnière décalée tourne avec la maison : même geste, vu d'un quart de tour."""
        x,y,_=swing_door((0.,-90.,37.),.6)
        a,b,_=swing_door((90.,-90.,37.),.6)
        self.assertAlmostEqual(a,-y)
        self.assertAlmostEqual(b,x)
    def test_etiquette_refusee(self):
        for tag in ('Battant=','Battant=96','Battant=a,b','Battant=200,0','Battant=90,-3','Battant=nan,0'):
            with self.assertRaises(ValueError,msg=tag):hinge([tag])
if __name__=='__main__':unittest.main()

