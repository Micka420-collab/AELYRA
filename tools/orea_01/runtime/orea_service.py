"""Oréa | autorité économique locale pour une partie en Play In Editor.

Le serveur est un processus Python distinct, joignable exclusivement via les deux
tubes hérités à son démarrage. Il sérialise les opérations et garde
la partie en mémoire. Les essais de lecture/écriture exigent un chemin explicite.
Le contrôle du déplacement et de la proximité reste dans la simulation Unreal.

Le jeu n'attend jamais ce processus : il dépose une demande, puis relève la réponse à une image
suivante. Un service muet ou mort est remplacé, et le nouveau repart du dernier état confirmé.
"""
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
from time import monotonic
from typing import NamedTuple
import weakref

if __name__ == '__main__':
    # Le processus isolé ignore PYTHONPATH et le répertoire courant.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from orea_voies import VOIES, choisir, technique
from orea_rules import Lecture, Partie, check, initial

MAX_COMMAND = 8192
MAX_REPLY = 65536
DELAI = 2.          # réponse à une commande
DEMARRAGE = 6.      # lancement de Python et lecture du profil
PERDUE = 'Action non prise en compte, recommence.'
OPERATIONS = {
    'voie': (choisir, (str,)),
    'technique': (technique, (str,)),
    'loot': (Partie.loot, (str,)),
    'equip': (Partie.equip, (str,)),
    'buy': (Partie.buy, (str,)),
    'sell': (Partie.sell, (str,)),
    'decorate': (Partie.decorate, (str, int)),
    'transfer': (Partie.transfer, (str, bool, str)),
    'furnish': (Partie.furnish, (str, dict)),
    'activate': (Partie.activate, (str, int)),
}


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode('utf-8') + b'\n'


def dispatch(game, command):
    """Les seules entrées réseau locales admissibles sont des intentions nommées."""
    if type(command) is not list or len(command)!=2:
        return False, 'Commande invalide'
    op,args=command
    if type(op) is not str or op not in OPERATIONS or type(args) is not list:
        return False, 'Commande inconnue'
    rule,signature=OPERATIONS[op]
    if len(args)!=len(signature) or any(type(a) is not t for a,t in zip(args,signature)):
        return False, 'Arguments invalides'
    if op=='transfer' and args[2] not in ('tout','objets','or'):
        return False, 'Filtre inconnu'
    return rule(game,*args)


def reprendre(game,line):
    """Rend à un service neuf ce que le précédent avait confirmé. Lu une seule fois, avant toute commande."""
    if len(line)>MAX_REPLY or not line.endswith(b'\n'):
        raise ValueError('Reprise illisible')
    reprise=json.loads(line)
    if type(reprise) is not dict or set(reprise)!={'data','voie','recharges'}:
        raise ValueError('Reprise invalide')
    data,voie,recharges=reprise['data'],reprise['voie'],reprise['recharges']
    if voie is not None and (type(voie) is not str or voie not in VOIES):
        raise ValueError('Voie inconnue')
    if type(recharges) is not dict or not all(
            slot in ('X','L') and type(reste) in (int,float) and 0<=reste<=60 for slot,reste in recharges.items()):
        raise ValueError('Recharges invalides')
    # Un profil sur disque fait foi : seule une partie en mémoire revient par ce message.
    if data is not None:
        if game.path is not None:
            raise ValueError('Le profil sur disque fait foi')
        game.data=check(data)
    if voie:
        choisir(game,voie)
    now=monotonic()
    game.recharges={slot:now+reste for slot,reste in recharges.items()}


def serve(path,channel,output,reprise=False):
    def send(value):
        output.write(encode(value))
        output.flush()
    try:
        game=Partie(path)
        if reprise:
            reprendre(game,channel.readline(MAX_REPLY+1))
        send([True,'Oréa',game.data])
    except (ValueError,OSError,RecursionError):
        send([False,'Lecture impossible. Le profil de jeu a été préservé.',None])
        return
    while True:
        line=channel.readline(MAX_COMMAND+1)
        if not line:
            return
        if len(line)>MAX_COMMAND or not line.endswith(b'\n'):
            send([False,'Commande trop longue',None])
            return
        try:
            ok,msg=dispatch(game,json.loads(line))
            send([ok,msg,game.data])
        except OSError:
            send([False,'Écriture impossible. Vérifie le profil local.',None])
        except ValueError as exc:
            send([False,str(exc)[:180],None])
        except (TypeError,KeyError,OverflowError,RecursionError):
            send([False,'Données d’aménagement invalides.',None])


def _python():
    """Python externe de l'éditeur si le processus appelant est Unreal."""
    exe=Path(sys.executable)
    if exe.stem.lower().startswith('python') and exe.is_file():
        return exe
    for base in (Path(sys.prefix),Path(sys.base_prefix)):
        if (base/'python.exe').is_file():
            return base/'python.exe'
    roots=exe.parent.parent/'ThirdParty'/'Python3'
    runtime=f'{sys.version_info.major}.{sys.version_info.minor}'
    for base in (roots/runtime,roots):
        candidate=base/'Win64'/'python.exe'
        if candidate.is_file():
            return candidate
    raise FileNotFoundError('Interpréteur Python distinct introuvable pour le serveur Oréa.')


class Reponse(NamedTuple):
    ok: bool
    msg: str
    data: dict | None
    nature: str = ''    # vide, 'refus' si le service n'a rien changé faute de pouvoir, 'panne' s'il n'a pas répondu


class _Lien:
    """Processus du service et fil qui lui parle. Aucun accès au moteur depuis ce fil.

    Le fil fait tout ce qui peut durer : lancer, écrire, lire, contrôler l'état reçu, relancer. Le jeu
    dépose une ligne dans « demandes », lit « reponses » et appelle « surveiller » à chaque image.
    """
    def __init__(self,executable,path):
        self.executable=str(executable)
        self.path=path
        self.demandes=queue.SimpleQueue()
        self.reponses=queue.SimpleQueue()
        self.accueil=queue.SimpleQueue()
        # Réentrant : le ramasse-miettes peut fermer la session depuis n'importe quel fil.
        self.verrou=threading.RLock()
        self.ferme=False
        self.limite=None
        self.proc=None
        self.pid=None
        self.pret=False
        self.etat=None
        self.voie=None
        self.recharges={}
        self.pannes=0
        self.motif=''
        self._lancer()
        self.fil=threading.Thread(target=self._travailler,name='Orea-IPC',daemon=True)
        self.fil.start()

    # Côté jeu : aucune de ces deux méthodes n'attend une réponse ------------------------------
    def surveiller(self):
        """Abat un service muet. Le fil, libéré, rend la panne au jeu puis relance un service."""
        with self.verrou:
            if self.limite is not None and monotonic()>self.limite:
                self.limite=None
                self.motif='sans réponse'
                self.proc.kill()

    def fermer(self):
        with self.verrou:
            self.ferme=True
            proc=self.proc
        self.demandes.put(None)
        if proc:
            # Uniquement le fils créé pour cette session de jeu. Une écriture du profil est atomique.
            proc.kill()
            try:proc.wait(timeout=1.)
            except subprocess.TimeoutExpired:pass
        if threading.current_thread() is not self.fil:
            self.fil.join(timeout=.25)

    # Côté fil ---------------------------------------------------------------------------------
    def _lancer(self):
        ligne=[self.executable,'-I','-S','-u',str(Path(__file__).resolve()),'--serve',
               str(self.path) if self.path is not None else '--memory']
        if self.etat is not None:
            ligne.append('--reprise')
        with self.verrou:
            if self.ferme:
                raise OSError('Session terminée')
            self.pret=False
            self.proc=subprocess.Popen(ligne,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                       creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            self.pid=self.proc.pid

    def _abattre(self):
        with self.verrou:
            proc,self.proc,self.pret=self.proc,None,False
        if proc is None:
            return
        proc.kill()
        for tube in (proc.stdin,proc.stdout):
            try:tube.close()
            except OSError:pass
        proc.wait()

    def _echanger(self,ligne,delai):
        with self.verrou:
            self.limite=monotonic()+delai
        try:
            if ligne:
                self.proc.stdin.write(ligne)
                self.proc.stdin.flush()
            recu=self.proc.stdout.readline(MAX_REPLY+1)
        finally:
            with self.verrou:
                self.limite=None
        if len(recu)>MAX_REPLY or not recu.endswith(b'\n'):
            raise OSError(self.motif or 'connexion fermée')
        ok,msg,data=json.loads(recu)
        if data is None:
            return Reponse(False,msg,None,'refus')
        data=check(data)
        self.etat=encode(data)
        return Reponse(bool(ok),msg,data)

    def _preparer(self):
        """Un service vivant et accueilli. Il a pu mourir depuis la dernière commande."""
        if self.proc is not None and self.proc.poll() is not None:
            self._abattre()
        if self.proc is None:
            self._lancer()
        if self.pret:
            return None
        reprise=b''
        if self.etat is not None:
            now=monotonic()
            reprise=encode(dict(data=json.loads(self.etat) if self.path is None else None,voie=self.voie,
                                recharges={k:round(fin-now,3) for k,fin in self.recharges.items() if fin>now}))
        accueil=self._echanger(reprise,DEMARRAGE)
        if accueil.data is not None:
            self.pret=True
        return accueil

    def _repondre(self,demande):
        self.motif=''
        try:
            accueil=self._preparer()
            if not self.pret:
                self._abattre()
                return accueil
            if demande is None:
                return accueil
            r=self._echanger(demande,DELAI)
            if r.ok:
                self._retenir(*json.loads(demande))
            return r
        except Exception as exc:
            # Service mort, muet ou incohérent : l'état confirmé reste ici, la commande est rendue comme perdue.
            self.motif=self.motif or type(exc).__name__+' '+str(exc)[:120]
            self.pannes+=1
            self._abattre()
            return Reponse(False,PERDUE,None,'panne')

    def _retenir(self,op,args):
        """La voie et les recharges ne sont pas dans l'état : un service neuf doit les recevoir."""
        if op=='voie':
            self.voie=args[0]
        elif op=='technique':
            v=VOIES[self.voie]
            self.recharges[args[0]]=monotonic()+(v.delai if args[0]=='X' else v.recharge)

    def _travailler(self):
        try:
            self.accueil.put(self._repondre(None))
            while True:
                demande=self.demandes.get()
                if demande is None or self.ferme:
                    return
                r=self._repondre(demande)
                self.reponses.put(r)
                if r.nature=='panne' and not self.ferme:
                    # Un seul essai ici. S'il échoue, la prochaine commande en fera un autre.
                    self._repondre(None)
        finally:
            self._abattre()


class Autorite(Lecture):
    """Vue locale des confirmations d'un serveur. Les écritures passent par les commandes.

    En jeu : « demander » puis « relever » à chaque image, sans attente. Les méthodes loot, buy, sell…
    attendent la réponse : elles servent aux tests et aux outils, jamais dans une image du jeu.
    """
    def __init__(self,path,executable=None):
        self.path=Path(path).resolve() if path is not None else None
        exe=Path(executable) if executable else _python()
        if not exe.is_file():
            raise FileNotFoundError(str(exe))
        self._attente=None
        self._lien=_Lien(exe,self.path)
        self._cleanup=weakref.finalize(self,self._lien.fermer)
        if self.path is None:
            # Une partie neuve est connue d'avance : le jeu commence sans attendre le démarrage du service.
            self.data=initial()
            return
        try:
            r=self._lien.accueil.get(timeout=DEMARRAGE)
        except queue.Empty:
            self.close()
            raise OSError('Serveur Oréa sans réponse au démarrage.') from None
        if r.data is None:
            self.close()
            raise (ValueError if r.nature=='refus' else OSError)(r.msg)
        self.data=r.data
    @property
    def pid(self):
        return self._lien.pid
    @property
    def occupe(self):
        """Une commande attend sa réponse. Une seule à la fois : un double appui ne s'exécute pas deux fois."""
        return self._attente is not None
    @property
    def pannes(self):
        return self._lien.pannes
    @property
    def motif(self):
        return self._lien.motif
    def close(self):
        self._attente=None
        self._cleanup()
    @staticmethod
    def _ligne(op,args):
        try:
            data=encode([op,args])
        except (TypeError,ValueError,RecursionError):
            return None,'Commande non sérialisable'
        return (None,'Commande trop longue') if len(data)>MAX_COMMAND else (data,'')
    def demander(self,op,*args,suite):
        """Dépose une commande et rend la main. suite(ok,msg) est appelée par « relever ».

        Rend False, sans rien faire, si une commande attend encore sa réponse.
        """
        if self.occupe:
            return False
        data,erreur=self._ligne(op,args)
        if data is None or not self._cleanup.alive:
            suite(False,erreur or 'Session terminée')
            return True
        self._attente=lambda r:suite(r.ok,r.msg)
        self._lien.demandes.put(data)
        return True
    def relever(self):
        """Une fois par image : applique la réponse si elle est là. Ne bloque jamais."""
        try:
            self._recevoir(self._lien.reponses.get_nowait())
        except queue.Empty:
            self._lien.surveiller()
    def _recevoir(self,r):
        if r.data is not None:
            self.data=r.data
        attente,self._attente=self._attente,None
        if attente:
            attente(r)
    def _attendre(self):
        while self.occupe:
            try:
                self._recevoir(self._lien.reponses.get(timeout=.05))
            except queue.Empty:
                self._lien.surveiller()
    def _request(self,op,*args):
        if not self._cleanup.alive:
            raise OSError('Session terminée')
        data,erreur=self._ligne(op,args)
        if data is None:
            return False,erreur
        self._attendre()
        recu=[]
        self._attente=recu.append
        self._lien.demandes.put(data)
        self._attendre()
        r=recu[0]
        if r.nature:
            raise (OSError if r.nature=='panne' else ValueError)(r.msg)
        return r.ok,r.msg
    def voie(self,key):
        return self._request('voie',key)
    def technique(self,slot):
        return self._request('technique',slot)
    def loot(self,key):
        return self._request('loot',key)
    def equip(self,arme):
        return self._request('equip',arme)
    def buy(self,key):
        return self._request('buy',key)
    def sell(self,key):
        return self._request('sell',key)
    def decorate(self,key,delta=1):
        return self._request('decorate',key,delta)
    def transfer(self,key,deposit,mode='tout'):
        return self._request('transfer',key,deposit,mode)
    def furnish(self,key,config):
        return self._request('furnish',key,config)
    def activate(self,key,index):
        return self._request('activate',key,index)


if __name__=='__main__' and len(sys.argv) in (3,4) and sys.argv[1]=='--serve':
    serve(None if sys.argv[2]=='--memory' else Path(sys.argv[2]),sys.stdin.buffer,sys.stdout.buffer,
          reprise=sys.argv[3:]==['--reprise'])
