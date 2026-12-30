import unittest, tempfile, json, os, copy, io
from pathlib import Path
from unittest.mock import patch
from orea_rules import Partie, HOUSES, DROPS, check, initial
from orea_service import Autorite, serve, encode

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
if __name__=='__main__':unittest.main()

