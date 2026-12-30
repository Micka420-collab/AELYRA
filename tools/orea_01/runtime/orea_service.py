"""Oréa | autorité économique locale pour une partie en Play In Editor.

Le serveur est un processus Python distinct, joignable exclusivement via les deux
tubes hérités à son démarrage. Il sérialise les opérations et garde
la partie en mémoire. Les essais de lecture/écriture exigent un chemin explicite.
Le contrôle du déplacement et de la proximité reste dans la simulation Unreal.
"""
import json
from pathlib import Path
import queue
import subprocess
import sys
import threading
import weakref

if __name__ == '__main__':
    # Le processus isolé ignore PYTHONPATH et le répertoire courant.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from orea_voies import choisir, technique
from orea_rules import Lecture, Partie, check

MAX_COMMAND = 8192
MAX_REPLY = 65536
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


def serve(path,channel,output):
    def send(value):
        output.write(encode(value))
        output.flush()
    try:
        game=Partie(path)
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


def _exchange(proc,requests,replies):
    """Seul ce fil touche aux tubes. Aucun accès au moteur depuis le fil."""
    try:
        with proc.stdin,proc.stdout:
            while True:
                request=requests.get()
                if request is None:
                    return
                if request:
                    proc.stdin.write(request)
                    proc.stdin.flush()
                line=proc.stdout.readline(MAX_REPLY+1)
                if not line or len(line)>MAX_REPLY:
                    break
                replies.put(line)
    except (OSError,ValueError):
        pass
    replies.put(None)


def _shutdown(proc,requests,worker):
    requests.put(None)
    try:
        proc.wait(timeout=.65)
    except subprocess.TimeoutExpired:
        # Uniquement le fils créé pour cette session de jeu.
        proc.terminate()
        proc.wait(timeout=1.)
    worker.join(timeout=.25)


class Autorite(Lecture):
    """Vue locale des confirmations d'un serveur. Les écritures passent par les commandes."""
    def __init__(self,path,executable=None):
        self.path=Path(path).resolve() if path is not None else None
        exe=Path(executable) if executable else _python()
        if not exe.is_file():
            raise FileNotFoundError(str(exe))
        proc=subprocess.Popen(
            [str(exe),'-I','-S','-u',str(Path(__file__).resolve()),'--serve',str(self.path) if self.path is not None else '--memory'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.pid=proc.pid
        self._requests=queue.SimpleQueue()
        self._replies=queue.SimpleQueue()
        self._lock=threading.Lock()
        worker=threading.Thread(target=_exchange,args=(proc,self._requests,self._replies),
                                name='Orea-IPC',daemon=True)
        worker.start()
        self._cleanup=weakref.finalize(self,_shutdown,proc,self._requests,worker)
        try:
            self._receive(b'',timeout=6.)
        except Exception:
            self.close()
            raise
    def close(self):
        self._cleanup()
    def _receive(self,data,timeout=2.):
        with self._lock:
            if not self._cleanup.alive:
                raise OSError('Session terminée')
            self._requests.put(data)
            try:
                line=self._replies.get(timeout=timeout)
            except queue.Empty:
                self.close()
                raise OSError('Serveur sans réponse. Recharge le profil avant de continuer.') from None
            if line is None:
                self.close()
                raise OSError('Serveur Oréa déconnecté. Recharge le profil.')
            ok,msg,state=json.loads(line)
            if state is None:
                raise ValueError(msg)
            self.data=check(state)
            return ok,msg
    def _request(self,op,*args):
        try:
            data=encode([op,args])
        except (TypeError,ValueError,RecursionError):
            return False,'Commande non sérialisable'
        if len(data)>MAX_COMMAND:
            return False,'Commande trop longue'
        return self._receive(data)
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


if __name__=='__main__' and len(sys.argv)==3 and sys.argv[1]=='--serve':
    serve(None if sys.argv[2]=='--memory' else Path(sys.argv[2]),sys.stdin.buffer,sys.stdout.buffer)
