import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace as N
import unittest
from unittest.mock import patch
import wave

from orea_sons import BANQUE, BOUCLES, FAMILLE, PORTEES, RACINE, asset

EDITEUR=Path(__file__).resolve().parents[1]/'editor'
DEPOT=Path(__file__).resolve().parents[3]
FICHES=DEPOT/'assets/library/orea/astra/sources.json'


def editeur(nom,**connus):
    """Charge un script de l'éditeur. « connus » lui prête les modules voisins, retirés ensuite."""
    spec=importlib.util.spec_from_file_location(nom,EDITEUR/(nom+'.py'))
    module=importlib.util.module_from_spec(spec)
    sys.modules.update(connus)
    try:spec.loader.exec_module(module)
    finally:
        for k in connus:del sys.modules[k]
    return module


synthese=editeur('astra_synthese')
MOTEUR=next((p for p in (os.environ.get('AELYRA_AUDIO',''),DEPOT/'tools/audio')
             if p and (Path(p)/'moteur/nature.py').is_file()),None)


def bip(chemin,s=.1,cadence=48000,voies=1):
    with wave.open(str(chemin),'wb') as w:
        w.setnchannels(voies)
        w.setsampwidth(2)
        w.setframerate(cadence)
        w.writeframes(b'\1\0'*int(s*cadence)*voies)
    return synthese.empreinte(chemin)


class TestsPlan(unittest.TestCase):
    def test_banque_entiere(self):
        plan=synthese.plan()
        self.assertEqual(len(plan),sum(BANQUE.values()))
        self.assertEqual(len({f for _,_,f in plan}),len(plan))
        for table in (synthese.CIBLES,synthese.FABRIQUE):self.assertEqual(set(table),set(BANQUE))
        self.assertEqual(set(synthese.DUREES),set(BOUCLES))
        self.assertLessEqual({n.partition('_')[0] for n in BANQUE},set(synthese.METHODES))
        self.assertEqual([n for n,_,_ in synthese.plan(['Cloche'])],['Cloche']*BANQUE['Cloche'])
        # Le jeu entre dans une boucle jusqu'à 19 secondes après son début.
        self.assertGreater(min(synthese.DUREES.values()),19.+synthese.FONDU)

    def test_niveaux_convenus(self):
        self.assertEqual(synthese.CRETE,-1.)
        self.assertLessEqual(max(synthese.CIBLES.values()),-22.)

    def test_format_lu(self):
        with tempfile.TemporaryDirectory() as d:
            bip(d+'/a.wav',.25)
            self.assertEqual(synthese.controler(d+'/a.wav'),(1,2,48000,.25))


    def test_certificat_ajoute(self):
        """Un certificat d'origine ajouté au fichier ne change pas l'empreinte ; un son changé, si."""
        with tempfile.TemporaryDirectory() as d:
            avant=bip(d+'/a.wav')
            b=Path(d+'/a.wav').read_bytes()+b'C2PA\4\0\0\0cert'
            Path(d+'/a.wav').write_bytes(b[:4]+(len(b)-8).to_bytes(4,'little')+b[8:])
            self.assertEqual(synthese.empreinte(d+'/a.wav'),avant)
            self.assertNotEqual(bip(d+'/a.wav',.2),avant)


class TestsRecus(unittest.TestCase):
    """Un enregistrement n'entre qu'avec une licence reconnue, son empreinte, et assez de variantes."""
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d=Path(t.name)

    def lot(self,k,debut='lanterne',**champs):
        sons=[]
        for i in range(k):
            f=f'{debut}_{i+1:02d}.wav'
            sons.append({'fichier':f,'sha256_son':bip(self.d/f),'licence':'CC0-1.0','ia_generative':False,**champs})
        (self.d/'catalogue.json').write_text(json.dumps({'sons':sons}))
        return synthese.choisir_recus('Lanterne',self.d,synthese.fiches_recues(self.d))

    def test_assez(self):
        self.assertEqual(len(self.lot(4)),4)
        self.assertEqual(self.lot(3),[])

    def test_noms_du_jeu(self):
        """Les prises livrées sous leur nom d'asset passent avant les anciens noms de famille."""
        bons=self.lot(5,'S_Astra_Lanterne')
        self.assertEqual((len(bons),bons[0]),(5,'S_Astra_Lanterne_01.wav'))
        self.assertEqual(self.lot(3,'S_Astra_Lanterne'),[])

    def test_licence(self):
        self.assertEqual(self.lot(8,licence='CC-BY-NC-4.0'),[])
        self.assertEqual(self.lot(8,licence=None),[])
        self.assertEqual(self.lot(8,ia_generative=True),[])

    def test_prises_superposees(self):
        """Chaque enregistrement d'un son composé compte : sa licence est exigée et son auteur est cité."""
        prise=lambda auteur,n,licence='CC0-1.0':dict(auteur=auteur,page=f'https://exemple/{n}',licence=licence,sha256_original='e'+n)
        bottes,choc=prise('Ana','1'),prise('Bo','2')
        self.assertEqual(len(self.lot(8,couches=[bottes,bottes,choc])),8)
        self.assertEqual(self.lot(8,couches=[bottes,prise('Bo','2','CC-BY-NC-4.0')]),[])
        self.assertEqual(self.lot(8,couches=[bottes,prise('Bo','2',None)]),[])
        chemin=self.d/'lanterne_01.wav'
        f=synthese.fiche('Lanterne',0,chemin,'2026-12-30',{**bottes,'couches':[bottes,bottes,choc]})
        self.assertEqual((f['author'],f['original_sha256']),('Ana','e1'))
        self.assertEqual(f['layers'],[dict(author='Bo',url='https://exemple/2',license='CC0-1.0',original_sha256='e2')])
        self.assertNotIn('layers',synthese.fiche('Lanterne',0,chemin,'2026-12-30',{**bottes,'couches':[bottes]}))

    def test_fichier_change(self):
        self.lot(4)
        bip(self.d/'lanterne_02.wav',.3)
        self.assertEqual(synthese.choisir_recus('Lanterne',self.d,synthese.fiches_recues(self.d)),[])

    def test_sans_dossier(self):
        self.assertEqual(synthese.fiches_recues(self.d),{})
        self.assertEqual(synthese.choisir_recus('Primordial_Pas',self.d,{}),[])


class TestsFiches(unittest.TestCase):
    def test_inscription(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'s.json'
            p.write_text(json.dumps({'sources':[{'id':'Kwang_Idle'},{'id':'S_Astra_Cloche_01','sha256_son':'vieux'},{'id':'S_Astra_Retire'}]}))
            neuf=bip(d+'/a.wav')
            for _ in range(2):synthese.inscrire(p,[synthese.fiche('Cloche',0,d+'/a.wav','2026-12-30')])
            sources=json.loads(p.read_text(encoding='utf-8'))['sources']
            self.assertEqual([s['id'] for s in sources],['Kwang_Idle','S_Astra_Cloche_01'])
            self.assertEqual(sources[1]['sha256_son'],neuf)

    def test_credit_conserve(self):
        with tempfile.TemporaryDirectory() as d:
            bip(d+'/a.wav')
            f=synthese.fiche('Lanterne',0,d+'/a.wav','2026-12-30',{'auteur':'A. Nom','page':'https://exemple.org/1','licence':'CC-BY-4.0','sha256':'0'*64})
        self.assertEqual((f['author'],f['url'],f['license'],f['original_sha256']),('A. Nom','https://exemple.org/1','CC-BY-4.0','0'*64))

    def test_depot(self):
        sources={s['id']:s for s in json.loads(FICHES.read_text(encoding='utf-8'))['sources']}
        for nom,i,_ in synthese.plan():
            s=sources[asset(nom,i)]
            self.assertRegex(s['sha256_son'],'^[0-9a-f]{64}$')
            self.assertGreater(s['duration_s'],.1)
            for champ in ('author','url','license','date','usage'):self.assertTrue(s[champ])
        self.assertEqual(len({sources[asset(n,i)]['sha256_son'] for n,i,_ in synthese.plan()}),sum(BANQUE.values()))
        self.assertEqual(sum(not k.startswith('S_Astra_') for k in sources),38)
        self.assertEqual([p for p in DEPOT.glob('tools/orea_01/**/*') if p.suffix.lower() in ('.wav','.mp3','.ogg')],[])


# Doublure d'Unreal -------------------------------------------------------------------------------
class Objet:
    """N'accepte que les champs déclarés : une faute de frappe dans un nom se voit."""
    champs=()
    def __init__(self,**v):self.v=dict(v)
    def set_editor_property(self,k,v):
        if k not in self.champs:raise AttributeError(type(self).__name__+' : '+k)
        self.v[k]=v
    def get_editor_property(self,k):
        if k not in self.champs:raise AttributeError(type(self).__name__+' : '+k)
        return self.v.get(k)


class Onde(Objet):champs=('bLooping','NumChannels','Duration','SoundSubmixObject','bEnableBaseSubmix')
class Fabrique(Objet):champs=('bAutoCreateCue',)
class Tache(Objet):champs=('filename','destination_path','destination_name','automated','save','replace_existing','factory')
class Attenuation(Objet):champs=('Attenuation',)
class Reglages(Objet):
    champs=('bAttenuate','bSpatialize','FalloffDistance','dBAttenuationAtMax','bAttenuateWithLPF','LPFRadiusMin','LPFRadiusMax',
            'LPFFrequencyAtMin','LPFFrequencyAtMax','bEnableOcclusion','bUseComplexCollisionForOcclusion',
            'OcclusionLowPassFilterFrequency','OcclusionVolumeAttenuation','OcclusionInterpolationTime','DistanceAlgorithm',
            'AttenuationShape','AttenuationShapeExtents','OcclusionTraceChannel')


class Editeur:
    def __init__(self,projet):
        self.assets,self.marques,self.ecrits,self.imports,self.sales={},{},[],0,[]
        self.jeu=False
        fait=lambda nom,dossier,classe,fabrique:self.assets.setdefault(dossier+'/'+nom,Attenuation(Attenuation=Reglages()))
        ed=N(does_asset_exist=self.assets.__contains__,save_loaded_asset=self.enregistrer,
             get_metadata_tag=lambda a,k:self.marques.get((id(a),k),''),
             set_metadata_tag=lambda a,k,v:self.marques.__setitem__((id(a),k),v))
        self.u=N(Paths=N(project_dir=lambda:str(projet),convert_relative_path_to_full=lambda p:p),
                 get_editor_subsystem=lambda c:N(is_in_play_in_editor=lambda:self.jeu),LevelEditorSubsystem=None,
                 EditorAssetLibrary=ed,load_asset=self.assets.get,SoundWave=Onde,SoundFactory=Fabrique,AssetImportTask=Tache,
                 SoundAttenuation=Attenuation,SoundAttenuationFactory=object,Vector=lambda *a:a,
                 AttenuationDistanceModel=N(NATURAL_SOUND='naturel'),AttenuationShape=N(SPHERE='sphère'),
                 CollisionChannel=N(ECC_VISIBILITY='visible'),log=lambda m:None,
                 AssetToolsHelpers=N(get_asset_tools=lambda:N(create_asset=fait,import_asset_tasks=self.importer)),
                 EditorLoadingAndSavingUtils=N(get_dirty_content_packages=lambda:[N(get_name=lambda n=n:n) for n in self.sales],
                                               get_dirty_map_packages=lambda:[]))

    def enregistrer(self,a,seulement_si_sale):
        self.ecrits.append(next(k for k,v in self.assets.items() if v is a))
        return True

    def importer(self,taches):
        for t in taches:
            self.imports+=1
            voies,_,_,duree=synthese.controler(t.v['filename'])
            self.assets[t.v['destination_path']+'/'+t.v['destination_name']]=Onde(NumChannels=voies,Duration=duree,bLooping=False)


class TestsImport(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.projet=Path(t.name)/'AelyraOrea-Claude'
        self.lot=Path(t.name)/'lot'
        for d in (self.projet,self.lot):d.mkdir()
        (self.projet/'AelyraOrea.uproject').write_text('{}')
        self.sons=editeur('astra_sons',astra_synthese=synthese)
        (self.lot/'Sons.json').write_text(json.dumps({f[:-4]:bip(self.lot/f,.01) for _,_,f in synthese.plan()}))
        self.e=Editeur(self.projet)
        actif=patch.dict(sys.modules,unreal=self.e.u)
        actif.start()
        self.addCleanup(actif.stop)

    def test_lot_complet_puis_rien(self):
        b=self.sons.construire(self.lot)
        self.assertEqual((len(b['importes']),b['ecarts'],b['paquets_salis'],b['melanges']),(sum(BANQUE.values()),[],[],[]))
        self.assertTrue(all(k.startswith(RACINE) for k in self.e.ecrits))
        for nom in BANQUE:self.assertEqual(self.e.assets[RACINE+asset(nom)].v['bLooping'],nom in BOUCLES)
        self.assertEqual(self.sons.construire(self.lot)['importes'],[])
        self.assertEqual(self.e.imports,sum(BANQUE.values()))
        self.assertTrue((self.projet/'Saved/Automation/Astra-Sons.json').is_file())

    def test_son_change(self):
        self.sons.construire(self.lot)
        f=self.lot/'S_Astra_Cloche_02.wav'
        empreintes=json.loads((self.lot/'Sons.json').read_text())
        empreintes['S_Astra_Cloche_02']=bip(f,.02)
        (self.lot/'Sons.json').write_text(json.dumps(empreintes))
        self.assertEqual(self.sons.construire(self.lot)['importes'],['S_Astra_Cloche_02'])

    def test_lot_refuse_avant_tout_import(self):
        for abime in (lambda:bip(self.lot/'S_Astra_Foyer.wav',.03),lambda:(self.lot/'S_Astra_Foyer.wav').unlink()):
            abime()
            with self.assertRaises(ValueError):self.sons.construire(self.lot)
        self.assertEqual((self.e.imports,self.e.ecrits),(0,[]))

    def test_format_refuse(self):
        empreintes=json.loads((self.lot/'Sons.json').read_text())
        empreintes['S_Astra_Foyer']=bip(self.lot/'S_Astra_Foyer.wav',.02,44100)
        (self.lot/'Sons.json').write_text(json.dumps(empreintes))
        with self.assertRaisesRegex(ValueError,'format'):self.sons.construire(self.lot)

    def test_garde(self):
        self.e.jeu=True
        with self.assertRaisesRegex(RuntimeError,'partie'):self.sons.construire(self.lot)
        original=self.projet.with_name('AelyraOrea')
        self.projet.rename(original)
        self.e.jeu=False
        self.e.u.Paths.project_dir=lambda:str(original)
        with self.assertRaisesRegex(RuntimeError,'Copie'):self.sons.construire(self.lot)
        self.assertEqual(self.e.ecrits,[])

    def test_asset_d_un_autre(self):
        self.e.assets[RACINE+'S_Astra_Foyer']=Onde()
        with self.assertRaisesRegex(RuntimeError,'autre origine'):self.sons.construire(self.lot)

    def test_attenuations(self):
        self.sons.construire(self.lot)
        for famille,(portee,mur) in PORTEES.items():
            r=self.e.assets[RACINE+'ATT_Astra_'+famille].v['Attenuation'].v
            self.assertAlmostEqual(r['AttenuationShapeExtents'][0]+r['FalloffDistance'],portee*100.)
            self.assertEqual(r['bEnableOcclusion'],mur)
            self.assertLess(r['LPFFrequencyAtMax'],r['LPFFrequencyAtMin'])
        self.assertEqual(set(FAMILLE.values()),set(PORTEES))

    def test_reglages_communs(self):
        ici='/Game/Aelyra/Musique/Reglages/'
        commun=Reglages(FalloffDistance=6000.)
        self.e.assets.update({ici+'ATT_Lieu':Attenuation(Attenuation=commun),ici+'SMX_Effets':'effets',ici+'SMX_Ambiance':'ambiance'})
        b=self.sons.construire(self.lot)
        self.assertEqual(b['attenuations'],{'Pas':'Astra','Detail':'Astra','Lieu':'ATT_Lieu','Horizon':'Astra'})
        self.assertIs(self.e.assets[RACINE+'ATT_Astra_Lieu'].v['Attenuation'],commun)
        self.assertEqual(self.e.assets[RACINE+'S_Astra_Pas_Bois_01'].v['SoundSubmixObject'],'effets')
        self.assertEqual(self.e.assets[RACINE+'S_Astra_Foyer'].v['SoundSubmixObject'],'ambiance')
        self.assertTrue(all(self.e.assets[RACINE+k].v['bEnableBaseSubmix'] for k in ('S_Astra_Pas_Bois_01','S_Astra_Foyer')))
        self.assertFalse([k for k in self.e.ecrits if not k.startswith(RACINE)])

    def test_paquet_sali_ailleurs(self):
        importer=self.e.importer
        def salir(taches):
            importer(taches)
            self.e.sales=['/Game/Orea/L_Quai']
        outils=self.e.u.AssetToolsHelpers.get_asset_tools()
        outils.import_asset_tasks=salir
        self.e.u.AssetToolsHelpers.get_asset_tools=lambda:outils
        with self.assertRaisesRegex(RuntimeError,'revoir'):self.sons.construire(self.lot)


@unittest.skipUnless(MOTEUR and synthese.np,'moteur sonore, numpy et scipy nécessaires')
class TestsSons(unittest.TestCase):
    """Ce que la mesure sait dire. Elle ne dit pas si c'est beau."""
    @classmethod
    def setUpClass(cls):
        synthese.brancher(MOTEUR)

    def test_rejouable_et_au_niveau(self):
        for nom in ('Pas_Pierre','Pas_Bois','Pas_Terre','Pas_Mouille','Pas_Armure','Reception_Bois','Lanterne','Goutte','Cloche'):
            with self.subTest(nom):
                x,_=synthese.rendre(nom,1)
                self.assertTrue((x==synthese.rendre(nom,1)[0]).all())
                self.assertAlmostEqual(synthese.niveau(x),synthese.CIBLES[nom],delta=.1)
                self.assertLessEqual(synthese.Q.crete_vraie(x),synthese.CRETE+.05)
                self.assertLess(abs(x[0]),1e-3)
                self.assertLess(abs(x[-1]),1e-3)

    def test_variantes_differentes(self):
        np=synthese.np
        def empreinte(x):
            y=np.zeros(9600)
            y[:min(9600,len(x))]=x[:9600]
            s=np.abs(np.fft.rfft(y.reshape(10,960)*np.hanning(960),axis=1))[:,2:200]
            return 20*np.log10(s+s.max()*1e-2)
        for nom in ('Pas_Pierre','Pas_Bois','Pas_Terre'):
            e=[empreinte(synthese.rendre(nom,i)[0]) for i in range(BANQUE[nom])]
            for i in range(len(e)):
                for j in range(i):self.assertGreater(np.abs(e[i]-e[j]).mean(),1.,(nom,i,j))

    def test_boucle_sans_accroc(self):
        for nom in BOUCLES:
            with self.subTest(nom):
                x,_=synthese.rendre(nom,0)
                self.assertAlmostEqual(len(x)/synthese.SR,synthese.DUREES[nom],places=3)
                self.assertLess(synthese.Q.raccord(x)['saut'],2.)
                self.assertAlmostEqual(synthese.Q.sonie(x),synthese.CIBLES[nom],delta=.1)

    def test_cloche_sans_tierce(self):
        np=synthese.np
        for i in range(BANQUE['Cloche']):
            x,_=synthese.rendre('Cloche',i)
            s=np.abs(np.fft.rfft(x[:4*synthese.SR]*np.hanning(4*synthese.SR)))
            f=np.fft.rfftfreq(4*synthese.SR,1/synthese.SR)
            pic=lambda h:s[abs(f-h)<h*.012].max()
            for octave in (.5,1.,2.):
                for tierce in (6/5,5/4):self.assertLess(pic(293.66*octave*tierce),pic(293.66)*.05)

    def test_primordial(self):
        np=synthese.np
        for nom in ('Primordial_Pas','Primordial_Arret'):
            x,_=synthese.rendre(nom,0)
            o=synthese.Q.spectre_octaves(x)
            self.assertGreater(o[31.5],-6.)                  # ressenti
            self.assertGreater(max(o[125],o[250]),-18.)      # et deviné sur de petites enceintes
            self.assertLess(o[2000],-35.)
        # Un seul départ, puis plus rien qui frappe : il ne repart pas.
        e=np.sqrt(np.convolve(x**2,np.ones(4800)/4800,'same'))[::480]
        self.assertLess(e[900:].max(),e.max()*.12)
        self.assertLess(e[-20:].max(),e.max()*.01)


if __name__=='__main__':unittest.main()
