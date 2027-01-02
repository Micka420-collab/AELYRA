#!/usr/bin/env python3
"""AELYRA sur Proxmox : relever, créer les machines, les préparer, les protéger, les sauvegarder.

À lancer en root dans la console de l'hyperviseur. Python 3.11 ou supérieur, aucune dépendance.
Sans --appliquer, chaque commande montre ce qu'elle ferait et ne change rien.
Relancer une commande est sans danger : ce qui est déjà en place est laissé tel quel, et l'outil
ne modifie jamais une machine qui ne porte pas son étiquette « aelyra ».
"""
from __future__ import annotations

import argparse
import getpass
import hashlib
import io
import ipaddress
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import time
import urllib.parse
import urllib.request
import zlib
from pathlib import Path

ICI = Path(__file__).resolve().parent
RACINE = Path(os.environ.get('AELYRA_RACINE', '/'))  # les essais donnent un faux système de fichiers
REGLAGES = RACINE / 'etc/aelyra-proxmox/machines.json'
IMAGES = RACINE / 'var/lib/aelyra-proxmox'
PAREFEU = RACINE / 'etc/pve/firewall'
MARQUE = '# Écrit par aelyra_proxmox.py : toute retouche à la main sera refusée puis signalée.'
ROLES = ('ressources', 'jeu', 'voix')
PRIVES = ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16', '169.254.0.0/16', '100.64.0.0/10')
# Toute l'IPv6 : adresses de lien, que l'hyperviseur possède toujours, privées, publiques (celles des appareils de la maison) et de groupe.
IPV6 = ('fe80::/10', 'fc00::/7', '2000::/3', 'ff00::/8')
# Ports vus des joueurs, par rôle. Tout le reste est fermé, dans la machine et devant elle.
PORTS_JOUEURS = {'ressources': (), 'jeu': (), 'voix': (('udp', 7100),)}
PORT_SERVICES = 7102  # porte « services » du Royaume, ouverte à la seule machine de la voix
PORT_SANTE = 9100  # mesures d'une machine, lues par la seule machine des ressources
PORT_PARTAGE = 445  # bibliothèque, chiffrée par SMB3 et protégée par mot de passe
TAILSCALE = 41641
MAX_STDIN = 3 << 18  # « qm guest exec --pass-stdin » accepte 1 Mio au plus ; on reste nettement dessous
VERSION_MIN = (8, 0)
DEBIAN_MIN = {'ressources': 12, 'jeu': 13, 'voix': 13}  # le jeu demande Python 3.12, et son installation un tarfile récent
GARDE_JOURS = 30  # au-delà, un instantané garderait des signalements que le jeu a effacés


class Refus(Exception):
    """Une raison claire de ne rien faire."""


class Hote:
    """Lance les commandes de Proxmox. Lire est toujours permis ; changer demande --appliquer."""

    def __init__(self, appliquer: bool = False):
        self.appliquer = appliquer

    def lire(self, *cmd: str, entree: bytes | None = None, delai: float = 60) -> str:
        try:
            # Sans entrée voulue, rien à lire : sinon une commande avalerait la suite du script qui a lancé l'outil.
            source = {'input': entree} if entree is not None else {'stdin': subprocess.DEVNULL}
            r = subprocess.run(cmd, **source, capture_output=True, timeout=delai)
        except FileNotFoundError:
            raise Refus(f'commande absente : {cmd[0]}. Est-ce bien la console de Proxmox ?') from None
        except subprocess.TimeoutExpired:
            raise Refus(f'{cmd[0]} {cmd[1] if len(cmd) > 1 else ""} ne répond pas après {delai:.0f} s') from None
        if r.returncode:
            raise Refus(f'{shlex.join(cmd[:4])} : {r.stderr.decode("utf-8", "replace").strip() or "échec"}')
        return r.stdout.decode('utf-8', 'replace')

    def json(self, *cmd: str):
        return json.loads(self.lire(*cmd, '--output-format', 'json') or 'null')

    def faire(self, *cmd: str, delai: float = 1800) -> str:
        print('  +', shlex.join(cmd))
        return self.lire(*cmd, delai=delai) if self.appliquer else ''

    def ecrire(self, chemin: Path, texte: str) -> None:
        print('  + écrire', chemin)
        if self.appliquer:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            # /etc/pve est un système de fichiers particulier : on y remplace le fichier entier, comme ses outils.
            provisoire = chemin.with_name(chemin.name + '.tmp')
            provisoire.write_text(texte, encoding='utf-8')
            os.replace(provisoire, chemin)


# -- réglages ---------------------------------------------------------------------------------------

def lire_reglages(chemin: Path) -> dict:
    if not chemin.exists():
        raise Refus(f'{chemin} manque. Lancer d’abord « releve », puis « reglages --appliquer ».')
    try:
        r = json.loads(chemin.read_text('utf-8'))
    except ValueError as e:
        raise Refus(f'{chemin} : {e}') from None
    controle_reglages(r)
    return r


def controle_reglages(r: dict) -> None:
    modele = json.loads((ICI / 'machines.exemple.json').read_text('utf-8'))
    r.setdefault('reseau_local', '')  # réglages d'avant cette clé
    if set(r) != set(modele):
        raise Refus(f'réglages : clés attendues {sorted(modele)}')
    for cle in ('stockage', 'stockage_sauvegarde', 'stockage_extraits', 'pont'):
        if not isinstance(r[cle], str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9._-]*', r[cle]):
            raise Refus(f'réglages : « {cle} » invalide')
    if r['passerelle']:
        ipaddress.ip_address(r['passerelle'])
    if r['reseau_local']:
        try:
            maison = ipaddress.IPv4Network(r['reseau_local'])
        except ValueError:
            maison = None
        # Ni Internet, ni un masque trop large : ce réseau pourra demander la bibliothèque.
        if not maison or str(maison) != r['reseau_local'] or not maison.is_private or maison.prefixlen < 16:
            raise Refus('réglages : « reseau_local » est vide, ou le réseau de la maison avec son masque, comme 192.0.2.0/24')
    if not r['image'].startswith('https://cloud.debian.org/images/cloud/') or not r['image'].endswith('.qcow2'):
        raise Refus('réglages : « image » doit être une image officielle de cloud.debian.org')
    if not isinstance(r['ram_libre_min_mo'], int) or r['ram_libre_min_mo'] < 1024:
        raise Refus('réglages : garder au moins 1024 Mo libres pour l’hyperviseur')
    if not r['machines'] or not set(r['machines']) <= set(ROLES):
        raise Refus(f'réglages : machines permises {ROLES}')
    bornes = {'vmid': (100, 999_999_999), 'coeurs': (1, 64), 'ram_mo': (1024, 1 << 20), 'systeme_go': (8, 2000), 'donnees_go': (0, 60_000)}
    for nom, m in r['machines'].items():
        if set(m) != {*bornes, 'ip'}:
            raise Refus(f'{nom} : clés attendues {sorted({*bornes, "ip"})}')
        for cle, (bas, haut) in bornes.items():
            if type(m[cle]) is not int or not bas <= m[cle] <= haut:
                raise Refus(f'{nom} : « {cle} » doit être un entier de {bas} à {haut}')
        if m['ip'] != 'dhcp':
            try:
                if '/' not in m['ip']:
                    raise ValueError
                adresse = ipaddress.ip_interface(m['ip'])
            except ValueError:
                raise Refus(f'{nom} : « ip » vaut "dhcp" ou une adresse avec son masque, comme 192.0.2.10/24') from None
            if not r['passerelle'] or ipaddress.ip_address(r['passerelle']) not in adresse.network:
                raise Refus(f'{nom} : une adresse fixe demande une « passerelle » du même réseau')
    ids = [m['vmid'] for m in r['machines'].values()]
    if len(set(ids)) != len(ids):
        raise Refus('réglages : deux machines ont le même vmid')


# -- relevé -----------------------------------------------------------------------------------------

def version_pve(h: Hote) -> tuple[int, ...]:
    m = re.search(r'pve-manager/(\d+)\.(\d+)', h.lire('pveversion'))
    if not m:
        raise Refus('version de Proxmox illisible')
    return int(m[1]), int(m[2])


def noeud() -> str:
    return os.uname().nodename.split('.')[0]


def releve(h: Hote) -> dict:
    """Ce qu'il faut savoir de l'hyperviseur, sans adresse, nom de machine ni numéro de série."""
    n = os.environ.get('AELYRA_NOEUD', noeud())
    etat = h.json('pvesh', 'get', f'/nodes/{n}/status')
    stockages = h.json('pvesh', 'get', f'/nodes/{n}/storage')
    vms = h.json('pvesh', 'get', f'/nodes/{n}/qemu') + h.json('pvesh', 'get', f'/nodes/{n}/lxc')
    ponts = [i['iface'] for i in h.json('pvesh', 'get', f'/nodes/{n}/network') if i.get('type') in ('bridge', 'OVSBridge') and i.get('active')]
    disques = json.loads(h.lire('lsblk', '--json', '--bytes', '--nodeps', '--output', 'NAME,SIZE,ROTA,TYPE') or '{}')
    grappe = h.json('pvesh', 'get', '/cluster/status')
    cpu = etat['cpuinfo']
    go = lambda octets: round(octets / 1024 ** 3, 1)
    return {
        'proxmox': '.'.join(map(str, version_pve(h))),
        'processeur': {'modele': cpu['model'], 'fils': cpu['cpus'], 'sockets': cpu.get('sockets', 1),
                       'virtualisation': str(cpu.get('hvm', '0')) == '1', 'charge': etat.get('loadavg', [])},
        'memoire_go': {'totale': go(etat['memory']['total']), 'libre': go(etat['memory'].get('available', etat['memory']['free'])),
                       'promise_aux_machines': go(sum(v.get('maxmem', 0) for v in vms if v.get('status') == 'running'))},
        'stockages': [{'nom': s['storage'], 'type': s['type'], 'contenu': sorted(filter(None, s['content'].split(','))),
                       'libre_go': go(s.get('avail', 0)), 'total_go': go(s.get('total', 0))} for s in stockages if s.get('active')],
        'disques': [{'nom': d['name'], 'go': go(int(d['size'])), 'rotatif': bool(d['rota']) and d['rota'] != '0'}
                    for d in disques.get('blockdevices', []) if d['type'] == 'disk' and not d['name'].startswith(('zd', 'loop', 'zram'))],
        'ponts': ponts,
        'machines': len(vms),
        'vmid_pris': sorted(int(v['vmid']) for v in vms),
        'noeuds': max(1, sum(1 for g in grappe if g.get('type') == 'node')),
    }


def conseils(r: dict) -> list[str]:
    dit = []
    if tuple(map(int, r['proxmox'].split('.'))) < VERSION_MIN:
        dit.append(f'BLOQUANT : Proxmox {r["proxmox"]} est trop ancien. Il faut la version {VERSION_MIN[0]} ou plus récente.')
    if not r['processeur']['virtualisation']:
        dit.append('BLOQUANT : la virtualisation du processeur est éteinte. Elle s’active dans le BIOS.')
    if not any('images' in s['contenu'] for s in r['stockages']):
        dit.append('BLOQUANT : aucun stockage n’accepte les disques de machines.')
    if not r['ponts']:
        dit.append('BLOQUANT : aucun pont réseau actif, comme vmbr0.')
    if r['noeuds'] > 1:
        dit.append('À savoir : plusieurs serveurs Proxmox en grappe. L’outil ne travaille que sur celui-ci.')
    if len(r['disques']) < 2:
        dit.append('À savoir : un seul disque physique. S’il casse, les sauvegardes locales partent avec. Prévoir un disque externe ou un autre appareil.')
    if not any('backup' in s['contenu'] for s in r['stockages']):
        dit.append('À régler : aucun stockage n’accepte les sauvegardes.')
    return dit


def propose(r: dict) -> dict:
    """Des réglages prudents pour ce matériel. Jamais plus de la moitié d'un stockage, ni toute la mémoire."""
    reglages = json.loads((ICI / 'machines.exemple.json').read_text('utf-8'))
    images = sorted((s for s in r['stockages'] if 'images' in s['contenu']), key=lambda s: -s['libre_go'])
    if not images or not r['ponts']:
        raise Refus('ce serveur n’a pas de stockage ou de réseau utilisable, voir les conseils du relevé')
    reglages['stockage'] = images[0]['nom']
    copies = sorted((s for s in r['stockages'] if 'backup' in s['contenu']), key=lambda s: (s['nom'] == images[0]['nom'], -s['libre_go']))
    if copies:
        reglages['stockage_sauvegarde'] = copies[0]['nom']
    dossiers = [s['nom'] for s in r['stockages'] if s['type'] in ('dir', 'nfs', 'cifs', 'btrfs')]
    if dossiers and 'local' not in dossiers:
        reglages['stockage_extraits'] = dossiers[0]
    reglages['pont'] = 'vmbr0' if 'vmbr0' in r['ponts'] else r['ponts'][0]
    pris = set(r['vmid_pris'])
    libre = next(b for b in range(210, 100_000, 10) if not pris & {b, b + 1, b + 2})
    machines = reglages['machines']
    for i, nom in enumerate(ROLES):
        machines[nom]['vmid'] = libre + i
        machines[nom]['coeurs'] = max(1, min(machines[nom]['coeurs'], r['processeur']['fils']))
    marge = r['memoire_go']['libre'] * 1024 - reglages['ram_libre_min_mo']
    if marge >= 11 * 1024:
        machines['jeu']['ram_mo'] = 8192
    elif marge < 7 * 1024:
        machines['jeu']['ram_mo'], machines['ressources']['ram_mo'] = 2048, 1024
    systeme = sum(m['systeme_go'] for m in machines.values())
    machines['ressources']['donnees_go'] = max(0, min(500, int((images[0]['libre_go'] / 2 - systeme) // 10 * 10)))
    controle_reglages(reglages)
    return reglages


def verifie_place(h: Hote, reglages: dict, a_creer: list[str]) -> None:
    r = releve(h)
    bloque = [c for c in conseils(r) if c.startswith('BLOQUANT')]
    if bloque:
        raise Refus(' '.join(bloque))
    machines = [reglages['machines'][n] for n in a_creer]
    s = {s['nom']: s for s in r['stockages']}
    for nom, contenu in ((reglages['stockage'], 'images'),):
        if nom not in s or contenu not in s[nom]['contenu']:
            raise Refus(f'le stockage « {nom} » n’est pas actif ou n’accepte pas « {contenu} »')
    besoin = sum(m['systeme_go'] + m['donnees_go'] for m in machines)
    if besoin > s[reglages['stockage']]['libre_go'] * .8:
        raise Refus(f'{besoin} Go demandés, {s[reglages["stockage"]]["libre_go"]} Go libres sur « {reglages["stockage"]} » : il faut garder 20 % de marge')
    ram = sum(m['ram_mo'] for m in machines)
    if ram + reglages['ram_libre_min_mo'] > r['memoire_go']['libre'] * 1024:
        raise Refus(f'{ram} Mo de mémoire demandés et {reglages["ram_libre_min_mo"]} à garder, {r["memoire_go"]["libre"]} Go libres')
    if reglages['pont'] not in r['ponts']:
        raise Refus(f'le pont « {reglages["pont"]} » n’existe pas. Ponts actifs : {r["ponts"]}')


# -- machines ---------------------------------------------------------------------------------------

def nom_vm(role: str) -> str:
    return f'aelyra-{role}'


def fiche(h: Hote, vmid: int) -> dict | None:
    """La configuration d'une machine, ou None si le numéro est libre dans toute la grappe."""
    prises = {int(v['vmid']): v for v in h.json('pvesh', 'get', '/cluster/resources', '--type', 'vm')}
    if vmid not in prises:
        return None
    if prises[vmid].get('type') != 'qemu':
        return {'name': prises[vmid].get('name', '?'), 'tags': ''}
    lignes = (l.partition(':') for l in h.lire('qm', 'config', str(vmid)).splitlines())
    return {k.strip(): v.strip() for k, _, v in lignes if v}


def etiquettes(f: dict) -> set[str]:
    return set(re.split(r'[;, ]+', f.get('tags', ''))) - {''}


def la_notre(h: Hote, reglages: dict, role: str) -> int:
    if role not in reglages['machines']:
        raise Refus(f'« {role} » n’est pas dans les réglages')
    vmid = reglages['machines'][role]['vmid']
    f = fiche(h, vmid)
    if f is None:
        raise Refus(f'la machine {vmid} ({role}) n’existe pas encore : commande « creer »')
    if 'aelyra' not in etiquettes(f) or (f.get('name') != nom_vm(role) and not adoptee(f, role)):
        raise Refus(f'la machine {vmid} s’appelle « {f.get("name")} » et n’a pas été créée par cet outil : je n’y touche pas. '
                    f'Si elle est à consacrer au jeu : commande « adopter {role} {vmid} »')
    if 'aelyra-en-cours' in etiquettes(f):
        raise Refus(f'la création de {vmid} a été interrompue : relancer « creer {role} --effacer-ebauche --appliquer »')
    return vmid


def adoptee(f: dict, role: str) -> bool:
    """Une machine de Micka, confiée à l'outil par la commande « adopter ». Son nom et ses accès restent les siens."""
    return f'aelyra-adoptee-{role}' in etiquettes(f)


def adopter(h: Hote, reglages: dict, role: str, vmid: int, chemin: Path) -> None:
    f = fiche(h, vmid)
    if f is None or 'scsihw' not in f and 'memory' not in f:
        raise Refus(f'{vmid} n’est pas une machine virtuelle de ce serveur')
    if role in reglages['machines'] and reglages['machines'][role]['vmid'] != vmid and fiche(h, reglages['machines'][role]['vmid']):
        raise Refus(f'« {role} » a déjà sa machine, la {reglages["machines"][role]["vmid"]}')
    autres = {r: m['vmid'] for r, m in reglages['machines'].items() if r != role}
    if vmid in autres.values():
        raise Refus(f'{vmid} sert déjà à une autre partie du jeu')
    if not re.match(r'(1|enabled=1)\b', f.get('agent', '')):
        raise Refus(f'dans Proxmox, machine {vmid}, Options : activer « QEMU Guest Agent », puis l’éteindre et la rallumer')
    systeme = dict(l.partition('=')[::2] for l in dans(h, vmid, 'cat', '/etc/os-release', delai=30).splitlines())
    if systeme.get('ID', '').strip('"') != 'debian' or int(float(systeme.get('VERSION_ID', '0').strip('"') or 0)) < DEBIAN_MIN[role]:
        raise Refus(f'il faut Debian {DEBIAN_MIN[role]} ou plus récente, et {vmid} est « {systeme.get("PRETTY_NAME", "?")} ». Le plus simple : créer une machine neuve')
    print(f'{role} : la machine {vmid}, « {f.get("name")} », sera consacrée au jeu. Son nom, son SSH et son pare-feu Proxmox ne changent pas.')
    m = reglages['machines'].get(role) or json.loads((ICI / 'machines.exemple.json').read_text('utf-8'))['machines'][role]
    nouveaux = {**reglages, 'machines': {**reglages['machines'], role: {**m, 'vmid': vmid, 'ip': 'dhcp'}}}
    controle_reglages(nouveaux)
    h.ecrire(chemin, json.dumps(nouveaux, ensure_ascii=False, indent=2) + '\n')
    h.faire('qm', 'set', str(vmid), '--tags', ';'.join(sorted(etiquettes(f) | {'aelyra', f'aelyra-adoptee-{role}'})))


def presentes(h: Hote, reglages: dict) -> list[str]:
    """Les machines déjà créées. Les autres viendront plus tard : ce n'est pas une erreur."""
    la = [r for r in reglages['machines'] if fiche(h, reglages['machines'][r]['vmid']) is not None]
    for r in reglages['machines']:
        if r not in la:
            print(f'{r} : pas encore créée, laissée de côté')
    if not la:
        raise Refus('aucune machine créée : commencer par « creer »')
    return la


def telecharge(url: str, vers: Path | None = None, limite: int = 4 << 30) -> bytes:
    """Télécharge en HTTPS seulement. Vers un fichier, rend son SHA-512."""
    class SansDetour(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, nouvelle):
            if not nouvelle.startswith('https://'):
                raise Refus(f'redirection vers une adresse non chiffrée refusée : {nouvelle}')
            return super().redirect_request(req, fp, code, msg, headers, nouvelle)
    somme, lu, morceaux = hashlib.sha512(), 0, []
    with urllib.request.build_opener(SansDetour).open(url, timeout=60) as r:
        sortie = vers.open('wb') if vers else None
        try:
            while bloc := r.read(1 << 20):
                lu += len(bloc)
                if lu > limite:
                    raise Refus(f'{url} : trop gros')
                somme.update(bloc)
                sortie.write(bloc) if sortie else morceaux.append(bloc)
        finally:
            if sortie:
                sortie.close()
    return somme.hexdigest().encode() if vers else b''.join(morceaux)


def image(h: Hote, url: str) -> Path:
    """L'image Debian, contrôlée par le SHA-512 publié à côté d'elle. Gardée d'une fois sur l'autre."""
    nom = urllib.parse.urlparse(url).path.rsplit('/', 1)[1]
    chemin = IMAGES / nom
    print(f'  + télécharger {url} et contrôler son empreinte')
    if not h.appliquer:
        return chemin
    IMAGES.mkdir(parents=True, exist_ok=True)
    sommes = telecharge(url.rsplit('/', 1)[0] + '/SHA512SUMS', limite=1 << 20).decode()
    attendue = next((l.split()[0] for l in sommes.splitlines() if l.split()[1:] == [nom]), None)
    if not attendue or not re.fullmatch(r'[0-9a-f]{128}', attendue):
        raise Refus(f'{nom} absent de SHA512SUMS')
    if chemin.exists():
        with chemin.open('rb') as f:
            if hashlib.file_digest(f, 'sha512').hexdigest() == attendue:
                return chemin
    provisoire = chemin.with_suffix('.partiel')
    recue = telecharge(url, provisoire).decode()
    if recue != attendue:
        provisoire.unlink()
        raise Refus(f'{nom} : empreinte différente de celle de Debian, fichier jeté. Réessayer plus tard')
    os.replace(provisoire, chemin)
    return chemin


def extrait_demarrage(h: Hote, stockage: str) -> str:
    """Dépose le petit fichier qui installe l'agent au premier démarrage, seul lien entre Proxmox et la machine."""
    infos = h.json('pvesh', 'get', f'/storage/{stockage}')
    contenu = set(filter(None, infos['content'].split(',')))
    if 'snippets' not in contenu:
        h.faire('pvesm', 'set', stockage, '--content', ','.join(sorted(contenu | {'snippets'})))
    volume = f'{stockage}:snippets/aelyra-base.yaml'
    chemin = Path(infos.get('path') or f'/mnt/pve/{stockage}') / 'snippets/aelyra-base.yaml'
    h.ecrire(RACINE / chemin.relative_to('/'), (ICI / 'invites/premier-demarrage.yaml').read_text('utf-8'))
    return volume


def creer(h: Hote, reglages: dict, roles: list[str], effacer: bool = False) -> None:
    absentes = []
    for role in roles:
        vmid = reglages['machines'][role]['vmid']
        f = fiche(h, vmid)
        if f and f.get('name') == nom_vm(role) and {'aelyra', 'aelyra-en-cours'} <= etiquettes(f):
            if not effacer:
                raise Refus(f'{role} : la création de {vmid} a été interrompue. Cette ébauche n’a jamais servi. Je n’efface aucune machine sans le dire : '
                            f'« creer {role} --effacer-ebauche --appliquer » la retire et recommence')
            print(f'{role} : je retire l’ébauche {vmid} et je recommence')
            h.faire('qm', 'stop', str(vmid))
            h.faire('qm', 'destroy', str(vmid), '--purge', '1')
        elif f:
            la_notre(h, reglages, role)  # refuse si le numéro sert à autre chose
            print(f'{role} : la machine {vmid} existe déjà, je n’y touche pas')
            continue
        absentes.append(role)
    if not absentes:
        return
    verifie_place(h, reglages, absentes)
    source = image(h, reglages['image'])
    volume = extrait_demarrage(h, reglages['stockage_extraits'])
    for role in absentes:
        creer_une(h, reglages, role, source, volume)


def creer_une(h: Hote, reglages: dict, role: str, source: Path, extrait: str) -> None:
    m, st = reglages['machines'][role], reglages['stockage']
    vmid = str(m['vmid'])
    print(f'{role} : je crée la machine {vmid}')
    options = 'discard=on,iothread=1,ssd=1'
    cmd = ['qm', 'create', vmid, '--name', nom_vm(role), '--tags', 'aelyra;aelyra-en-cours', '--ostype', 'l26', '--machine', 'q35',
           '--cpu', 'x86-64-v2-AES', '--cores', str(m['coeurs']), '--memory', str(m['ram_mo']), '--balloon', '0',
           '--scsihw', 'virtio-scsi-single', '--scsi0', f'{st}:0,import-from={source},{options}',
           '--ide2', f'{st}:cloudinit', '--boot', 'order=scsi0', '--serial0', 'socket', '--agent', 'enabled=1,fstrim_cloned_disks=1',
           '--net0', f'virtio,bridge={reglages["pont"]},firewall=1', '--ciuser', 'aelyra', '--ciupgrade', '1',
           '--cicustom', f'vendor={extrait}', '--ipconfig0', config_ip(reglages, role),
           '--onboot', '1', '--startup', f'order={20 + ROLES.index(role)},up=30,down=120']
    if m['donnees_go']:
        cmd += ['--scsi1', f'{st}:{m["donnees_go"]},{options},serial=aelyra-donnees']
    try:
        h.faire(*cmd)
        h.faire('qm', 'disk', 'resize', vmid, 'scsi0', f'{m["systeme_go"]}G')
        ecrire_parefeu(h, reglages, role)  # avant le premier démarrage
        h.faire('qm', 'start', vmid)
        h.faire('qm', 'set', vmid, '--tags', 'aelyra', '--protection', '1')  # en dernier : jusque-là, c'est une ébauche
    except Refus as e:
        raise Refus(f'{role} : {e}\nRien d’autre n’a été touché. « creer {role} --effacer-ebauche --appliquer » reprend proprement') from None
    if h.appliquer:
        attend_agent(h, int(vmid))
        attend_adresse(h, reglages, role)
        print(f'{role} : prête')


SANS_IPV4 = ('pas d’adresse IPv4 : la box ne lui en a pas donné. Choisir une adresse libre, la mettre avec la « passerelle » dans machines.json, '
             'puis lancer « adresse {role} --appliquer »')


def attend_adresse(h: Hote, reglages: dict, role: str) -> None:
    """Sans IPv4, tout a l'air de marcher par l'IPv6 de la box, jusqu'au jour où le pare-feu la ferme."""
    for _ in range(12):
        if adresse_reelle(h, reglages, role):
            return
        time.sleep(float(os.environ.get('AELYRA_PAUSE', 5)))
    raise Refus(f'{role} : ' + SANS_IPV4.format(role=role))


def change_adresse(h: Hote, reglages: dict, role: str) -> None:
    """Donne à une machine créée par l'outil l'adresse écrite dans les réglages. Elle redémarre."""
    vmid, voulue = la_notre(h, reglages, role), config_ip(reglages, role)
    f = fiche(h, vmid)
    if adoptee(f, role):
        raise Refus(f'{role} : machine adoptée, son adresse se règle dedans')
    if f.get('ipconfig0') == voulue and (not h.appliquer or adresse_reelle(h, reglages, role)):
        print(f'{role} : son adresse est déjà celle des réglages')
        return
    h.faire('qm', 'set', str(vmid), '--ipconfig0', voulue)
    h.faire('qm', 'reboot', str(vmid), '--timeout', '120', delai=300)
    if h.appliquer:
        attend_agent(h, vmid)
        attend_adresse(h, reglages, role)
        print(f'{role} : reliée. Relancer « parefeu » si le jeu ou la voix a changé d’adresse')


def config_ip(reglages: dict, role: str) -> str:
    ip = reglages['machines'][role]['ip']
    return 'ip=dhcp' if ip == 'dhcp' else f'ip={ip},gw={reglages["passerelle"]}'


def attend_agent(h: Hote, vmid: int, delai: float = 900) -> None:
    print(f'  … premier démarrage de {vmid}, quelques minutes', flush=True)
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        try:
            h.lire('qm', 'guest', 'cmd', str(vmid), 'ping', delai=20)
            return
        except Refus:
            time.sleep(float(os.environ.get('AELYRA_PAUSE', 5)))
    raise Refus(f'la machine {vmid} ne répond pas après {delai / 60:.0f} minutes. Regarder sa console dans Proxmox : a-t-elle Internet ?')


def dans(h: Hote, vmid: int, *cmd: str, entree: bytes | None = None, delai: int = 1800) -> str:
    """Lance une commande dans la machine, par l'agent : aucun port SSH à ouvrir. Une erreur de la machine est une erreur ici."""
    if entree is not None and len(entree) > MAX_STDIN:
        raise Refus('envoi trop gros pour l’agent')
    options = ['--timeout', str(delai)] + (['--pass-stdin', '1'] if entree is not None else [])
    sortie = json.loads(h.lire('qm', 'guest', 'exec', str(vmid), *options, '--', *cmd, entree=entree, delai=delai + 30))
    if not sortie.get('exited'):
        raise Refus(f'{cmd[0]} tourne encore dans {vmid} après {delai} s')
    texte = sortie.get('out-data', '')
    if sortie.get('exitcode', 1) or sortie.get('signal'):
        raise Refus(f'dans la machine {vmid}, {shlex.join(cmd[:3])} a échoué :\n{(texte + sortie.get("err-data", "")).strip()[-3000:]}')
    return texte


# L'agent peut redémarrer pendant une mise à jour de paquets et emporter ce qu'il avait lancé. Le travail long vit donc dans sa propre unité,
# écrit son journal et son code de fin sur place, et l'hyperviseur vient les lire.
TRAVAIL = 'umask 022; b="$1"; shift; "$@" > "$b.journal" 2>&1 < /dev/null; echo $? > "$b.neuf"; mv "$b.neuf" "$b.code"'
SUIVI = ('a=$(systemctl is-active "$2.service" || true); if [ -e "$1.code" ]; then cat "$1.code"; tail -c 60000 "$1.journal"; '
         'elif [ "$a" = active ] || [ "$a" = activating ]; then echo en-cours; else echo perdu; fi')
LANCE = ('set -eu; mkdir -p -m 0700 /run/aelyra; b="/run/aelyra/$1"; u="aelyra-travail-$1"; shift; '
         'if systemctl is-active --quiet "$u.service"; then if [ "$(cat "$b.quoi" 2>/dev/null)" = "$*" ]; then echo deja; else echo autre; fi; exit 0; fi; '
         'rm -f "$b.code" "$b.journal"; printf "%s\\n" "$*" > "$b.quoi"; '
         'systemd-run --quiet --collect --unit="$u" sh -c "$0" travail "$b" "$@"')


def dans_long(h: Hote, vmid: int, nom: str, *cmd: str, delai: float = 2400) -> str:
    """Comme dans(), mais survit à un redémarrage de l'agent. Coupé en route ? Relancer rejoint le travail déjà commencé."""
    deja = dans(h, vmid, 'sh', '-c', LANCE, TRAVAIL, nom, *cmd).strip()
    if deja == 'autre':
        raise Refus(f'dans la machine {vmid}, un autre travail « {nom} » n’est pas fini. Attendre, puis relancer')
    if deja == 'deja':
        print(f'  … ce travail tourne déjà dans {vmid}, je le rejoins')
    fin, pause = time.monotonic() + delai, float(os.environ.get('AELYRA_PAUSE', 5))
    while time.monotonic() < fin:
        try:
            etat, _, journal = dans(h, vmid, 'sh', '-c', SUIVI, 'suivi', f'/run/aelyra/{nom}', f'aelyra-travail-{nom}', delai=30).partition('\n')
        except Refus:
            etat, journal = 'en-cours', ''  # l'agent redémarre
        if etat == 'perdu':
            raise Refus(f'dans la machine {vmid}, « {nom} » a été coupé, sans doute par un redémarrage. Relancer la même commande est sans danger')
        if etat == '0':
            return journal
        if etat != 'en-cours':
            raise Refus(f'dans la machine {vmid}, « {nom} » a échoué :\n{journal.strip()[-3000:]}')
        time.sleep(pause)
    raise Refus(f'dans la machine {vmid}, « {nom} » tourne encore après {delai / 60:.0f} minutes. Relancer la même commande le rejoint')


def premier_demarrage(h: Hote, vmid: int) -> None:
    """Attend la fin des mises à jour du premier démarrage. Une machine qui existait avant n'a pas forcément cloud-init."""
    texte = dans_long(h, vmid, 'demarrage', 'sh', '-c', 'command -v cloud-init >/dev/null || exit 0; cloud-init status --wait --long || true')
    if 'status: error' in texte:
        print(f'  attention : le premier démarrage de {vmid} signale une erreur, que l’installation va peut-être corriger :\n{texte.strip()[-800:]}')


def paquet() -> bytes:
    """Les fichiers à poser dans la machine, toujours identiques octet pour octet pour les mêmes sources."""
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode='w:xz') as t:
        for dossier, base in ((ICI / 'invites', 'invites'), (ICI / 'surveillance', 'surveillance'), (ICI.parent / 'asset-library', 'asset-library')):
            for f in sorted(p for p in dossier.rglob('*') if p.is_file() and '__pycache__' not in p.parts):
                donnees = f.read_bytes().replace(b'\r\n', b'\n')
                info = tarfile.TarInfo(f'{base}/{f.relative_to(dossier).as_posix()}')
                info.size, info.mode = len(donnees), 0o755 if donnees.startswith(b'#!') else 0o644
                t.addfile(info, io.BytesIO(donnees))
    return tampon.getvalue()


def preparer(h: Hote, reglages: dict, role: str) -> None:
    vmid = la_notre(h, reglages, role)
    garde = ['--garder-ssh'] if adoptee(fiche(h, vmid), role) else []
    if reglages['reseau_local']:
        garde.append(f'--reseau-local={reglages["reseau_local"]}')
        for r in voisines(role, True):
            if r in reglages['machines'] and (ip := adresse(h, reglages, r)):
                garde.append(f'--voisin={r}:{ip}')
            else:
                print(f'  {r} n’a pas encore d’adresse : relancer « preparer {role} » quand elle en aura une, pour la surveillance')
    envoi = paquet()
    empreinte = hashlib.sha256(envoi).hexdigest()
    dossier = f'/opt/aelyra/installation/{empreinte[:16]}'
    print(f'{role} : envoyer {len(envoi) // 1024 + 1} Ko dans la machine {vmid}, puis lancer {dossier}/invites/preparer.sh {role}')
    if not h.appliquer:
        for ligne in simulation_invite(role, *garde).splitlines():
            print('   ', ligne)
        return
    attend_agent(h, vmid)
    premier_demarrage(h, vmid)
    pose = ('set -eu; umask 022; d="$1"; rm -rf "$d.neuf"; mkdir -p "$d.neuf"; cat > "$d.neuf.txz"; '
            'echo "$2  $d.neuf.txz" | sha256sum --check --quiet; tar -xJf "$d.neuf.txz" -C "$d.neuf"; rm -rf "$d"; mv "$d.neuf" "$d"; rm "$d.neuf.txz"')
    dans(h, vmid, 'sh', '-c', pose, 'pose', dossier, empreinte, entree=envoi)
    print(dans_long(h, vmid, 'preparer', f'{dossier}/invites/preparer.sh', role, '--appliquer', *garde).rstrip())


def simulation_invite(role: str, *options: str) -> str:
    r = subprocess.run(['bash', str(ICI / 'invites/preparer.sh'), role, *options], capture_output=True, text=True, timeout=60,
                       env={**os.environ, 'AELYRA_SIMULATION': '1'})
    return r.stdout + r.stderr


def connecter(h: Hote, reglages: dict, role: str) -> None:
    """Relie la machine au réseau Tailscale. Aucune clé à copier : Micka ouvre un lien et accepte."""
    if reglages['reseau_local']:
        raise Refus('« reseau_local » est réglé : ces machines se joignent depuis la maison, sans Tailscale')
    vmid = la_notre(h, reglages, role)
    if not h.appliquer:
        print(f'{role} : demander à Tailscale un lien de connexion, avec l’étiquette tag:aelyra-{"assets" if role == "ressources" else role}')
        return
    print(dans(h, vmid, '/usr/local/sbin/aelyra-tailscale', role, delai=60).rstrip())


# -- programmes -------------------------------------------------------------------------------------

def lire_livraison(chemin: Path, role: str) -> dict:
    try:
        with tarfile.open(chemin, 'r:*') as t:
            f = next((m for m in t if m.name.removeprefix('./') == 'livraison.json' and m.isfile() and m.size < 4096), None)
            d = json.loads(t.extractfile(f).read()) if f else {}
    except (OSError, ValueError, EOFError, zlib.error, tarfile.TarError) as e:
        raise Refus(f'{chemin} : {e}') from None
    if d.get('role') != role or not re.fullmatch('[0-9a-f]{64}', str(d.get('contrat'))):
        raise Refus(f'{chemin} n’est pas une livraison pour « {role} »')
    return d


def livrer(h: Hote, reglages: dict, archives: dict[str, Path]) -> None:
    """Pose de nouvelles versions. Le jeu et la voix doivent parler le même contrat : sinon la voix se tait, donc refus ici."""
    neuves = {r: lire_livraison(a, r) for r, a in archives.items()}
    contrats = {r: f['contrat'] for r, f in neuves.items()}
    en_place = {}
    for role in ('jeu', 'voix'):
        if role in reglages['machines'] and fiche(h, reglages['machines'][role]['vmid']):
            try:
                en_place[role] = json.loads(dans(h, la_notre(h, reglages, role), '/usr/local/sbin/aelyra-livrer', '--version', delai=30))
            except (Refus, ValueError):
                en_place[role] = {}  # machine pas encore préparée : rien à accorder
            if role not in neuves and en_place[role]:
                contrats[role] = en_place[role]['contrat']
            elif role not in neuves:
                print(f'ATTENTION : {role} ne répond pas ou n’est pas encore préparée, son contrat n’est pas comparé. '
                      'Si elle servait déjà, l’allumer et relancer avant d’ouvrir aux joueurs')
    if len(set(contrats.values())) > 1:
        raise Refus('le jeu et la voix n’auraient plus le même contrat. Livrer les deux ensemble : livrer --jeu … --voix …')
    posees = []
    for role, archive in archives.items():
        vmid = la_notre(h, reglages, role)
        with archive.open('rb') as f:
            empreinte = hashlib.file_digest(f, 'sha256').hexdigest()
        print(f'{role} : version {neuves[role]["commit"][:12]}, {archive.stat().st_size / 2**20:.1f} Mo, retour automatique si elle ne va pas')
        instantane(h, vmid, 'livraison')
        menage_instantanes(h, vmid)
        if not h.appliquer:
            continue
        recu = f'/var/tmp/aelyra-{empreinte[:16]}.tar.gz'
        dans(h, vmid, 'rm', '-f', recu)
        with archive.open('rb') as f:
            while bloc := f.read(MAX_STDIN):
                dans(h, vmid, 'sh', '-c', 'umask 077; cat >> "$1"', 'recoit', recu, entree=bloc, delai=120)
        try:
            print(dans_long(h, vmid, 'livrer', '/usr/local/sbin/aelyra-livrer', recu, empreinte, delai=600).rstrip())
            if en_place[role].get('dossier') != empreinte[:16]:  # déjà à cette version : rien n'a changé, rien à reculer
                posees.append((role, vmid, en_place[role].get('dossier')))
        except Refus as e:
            for autre, v, d in posees:  # jeu et voix reculent ensemble, chacun vers ce qu'il avait avant cette commande
                if not d:
                    print(f'{autre} : c’était sa première version, elle reste en place')
                    continue
                try:
                    print(f'{autre} : ' + dans_long(h, v, 'livrer', '/usr/local/sbin/aelyra-livrer', '--retour', d, delai=600).rstrip())
                except Refus as f:
                    print(f'{autre} : pas de retour possible : {f}')
            raise e
        finally:
            dans(h, vmid, 'rm', '-f', recu)


def relier_voix(h: Hote, reglages: dict, publique: str) -> None:
    """Donne au relais vocal son unique clé et l'adresse du Royaume. Rien n'est affiché ni gardé ici."""
    jeu, voix = la_notre(h, reglages, 'jeu'), la_notre(h, reglages, 'voix')
    if not re.fullmatch(r'[A-Za-z0-9.-]{1,253}|\[[0-9a-fA-F:]+\]', publique):
        raise Refus('l’adresse publique est un nom ou une adresse, sans port')
    print('voix : copier la clé du relais et le certificat interne, écrire ses réglages')
    if not h.appliquer:
        return
    ici = {r: adresse(h, reglages, r) for r in ('jeu', 'voix')}
    if not all(ici.values()):
        raise Refus('adresse interne d’une des machines inconnue')
    fichiers = {
        'ca.pem': dans(h, jeu, 'cat', '/etc/aelyra/ca.pem', delai=30),
        'voice-voix.key': dans(h, jeu, 'cat', '/etc/aelyra/royaume/keys/voice-voix.key', delai=30),
        'voix.json': json.dumps({'realm': f'{ici["jeu"]}:{PORT_SERVICES}', 'name': 'aelyra-jeu', 'ca': 'ca.pem', 'id': 'voix', 'keys': '.',
                                 'design': '/opt/aelyra/voix/actuel/design/data', 'listen': '[::]:7100', 'address': f'{publique}:7100',
                                 'inner': f'{ici["voix"]}:7100', 'admin': '127.0.0.1:7110'}, indent=2) + '\n'}
    for nom, texte in fichiers.items():
        dans(h, voix, 'sh', '-c', 'umask 077; cat > "$1.neuf"; mv "$1.neuf" "$1"', 'pose', f'/etc/aelyra/voix/{nom}', entree=texte.encode(), delai=30)
    for role in ('jeu', 'voix'):  # les deux adresses sont maintenant connues
        ecrire_parefeu(h, reglages, role)


def mot_de_passe(h: Hote, reglages: dict) -> None:
    """Choisit le mot de passe de publication. Tapé ici sans s'afficher, il va droit dans la machine : ni commande, ni fichier, ni journal."""
    vmid = la_notre(h, reglages, 'ressources')
    print('ressources : choisir le mot de passe du compte aelyra-publication, celui qui permet de déposer des fichiers')
    if not h.appliquer:
        return
    un = getpass.getpass('Mot de passe (rien ne s’affiche, c’est normal) : ')
    if len(un) < 14 or not un.isprintable():
        raise Refus('au moins 14 caractères. Quatre mots au hasard font très bien l’affaire')
    if un != getpass.getpass('Encore une fois : '):
        raise Refus('les deux ne sont pas pareils')
    dans(h, vmid, 'smbpasswd', '-s', '-a', 'aelyra-publication', entree=f'{un}\n{un}\n'.encode(), delai=60)
    print('Mot de passe enregistré. Le garder dans un gestionnaire de mots de passe : personne ne peut le relire.')


# -- pare-feu ---------------------------------------------------------------------------------------

def adresse(h: Hote, reglages: dict, role: str) -> str | None:
    m = reglages['machines'].get(role)
    if not m:
        return None
    if m['ip'] != 'dhcp':
        return str(ipaddress.ip_interface(m['ip']).ip)
    return adresse_reelle(h, reglages, role)


def adresse_reelle(h: Hote, reglages: dict, role: str) -> str | None:
    """L'IPv4 que la machine porte vraiment, dite par son agent."""
    m = reglages['machines'][role]
    try:
        cartes = json.loads(h.lire('qm', 'guest', 'cmd', str(m['vmid']), 'network-get-interfaces', delai=20))
    except (Refus, ValueError):
        return None
    for c in cartes:
        if c.get('name') != 'lo' and not c.get('name', '').startswith('tailscale'):
            for a in c.get('ip-addresses', []):
                if a['ip-address-type'] == 'ipv4' and not a['ip-address'].startswith('169.254.'):
                    return a['ip-address']
    return None


def passages(role: str, local: bool) -> list[tuple[str, str, str, int]]:
    """Ce qu'une machine AELYRA peut échanger avec une autre : sens, voisine, protocole, port. Rien d'autre ne passe entre elles."""
    l = {'jeu': [('IN', 'voix', 'tcp', PORT_SERVICES), ('OUT', 'voix', 'udp', 7100)], 'voix': [('OUT', 'jeu', 'tcp', PORT_SERVICES)], 'ressources': []}[role]
    if local:  # avec Tailscale, les mesures passent par lui
        l += [('OUT', r, 'tcp', PORT_SANTE) for r in ('jeu', 'voix')] if role == 'ressources' else [('IN', 'ressources', 'tcp', PORT_SANTE)]
    return l


def voisines(role: str, local: bool) -> list[str]:
    return list(dict.fromkeys(r for _, r, _, _ in passages(role, local)))


def debut_regle(sens: str, ip: str, proto: str, port: int) -> str:
    return f'{sens} ACCEPT {"-source" if sens == "IN" else "-dest"} {ip} -p {proto} -dport {port} '


def regles(role: str, voisins: dict[str, str | None], reseau_local: str = '') -> str:
    """Règles posées devant la machine, hors de sa portée : même prise par un intrus, elle ne voit pas la maison."""
    l = [MARQUE, '[OPTIONS]', '', 'enable: 1', 'policy_in: DROP', 'policy_out: ACCEPT', 'dhcp: 1', 'ndp: 1', 'radv: 0', 'macfilter: 1',
         # Sans elle, une trame marquée VLAN 0 passe à côté des règles. L'IPv6 ne peut pas y figurer : Proxmox 9.2 ne lit que les numéros
         # sans lettre de /etc/ethertypes, rejette « IPv6 » (86DD) et oublie alors toute la ligne. Ces machines vivent donc en IPv4.
         'layer2_protocols: ARP,IPv4',
         'log_level_in: nolog', 'log_level_out: nolog', '', '[RULES]', '']
    for proto, port in PORTS_JOUEURS[role]:
        l.append(f'IN ACCEPT -p {proto} -dport {port} -log nolog')
    if reseau_local and role == 'ressources':
        l.append(debut_regle('IN', reseau_local, 'tcp', PORT_PARTAGE) + '-log nolog')
    for reseau in () if reseau_local else PRIVES[:3]:  # un poste de la maison peut joindre Tailscale en direct, sans détour par Internet
        l.append(f'IN ACCEPT -source {reseau} -p udp -dport {TAILSCALE} -log nolog')
    l += [debut_regle(sens, voisins[r], proto, port) + '-log nolog' for sens, r, proto, port in passages(role, bool(reseau_local)) if voisins.get(r)]
    for proto, port in (('udp', 53), ('tcp', 53), ('udp', 67), ('udp', 123)):  # noms, adresse, heure : souvent donnés par la box
        l += [f'OUT ACCEPT -dest {reseau} -p {proto} -dport {port} -log nolog' for reseau in PRIVES[:3]]
    l += [f'OUT DROP -dest {reseau} -log nolog' for reseau in PRIVES]
    # Second barrage contre l'IPv6, si la liste des trames permises venait à manquer. REJECT : les programmes passent aussitôt en IPv4.
    l += [f'OUT REJECT -dest {reseau} -log nolog' for reseau in IPV6]
    return '\n'.join(l) + '\n'


def ecrire_parefeu(h: Hote, reglages: dict, role: str) -> None:
    vmid = reglages['machines'][role]['vmid']
    chemin = PAREFEU / f'{vmid}.fw'
    local = reglages['reseau_local']
    voisins = {r: adresse(h, reglages, r) for r in voisines(role, bool(local))}
    for r, ip in voisins.items():
        if ip is None and r in reglages['machines']:
            # Éteinte : son adresse d'avant reste la bonne jusqu'à preuve du contraire.
            sens, _, proto, port = next(x for x in passages(role, bool(local)) if x[1] == r)
            avant = re.search('^' + debut_regle(sens, r'(\S+)', proto, port), chemin.read_text('utf-8'), re.M) if chemin.exists() else None
            # Deux machines surveillées ont la même règle, à l'adresse près : impossible de dire laquelle était laquelle.
            avant = None if role == 'ressources' else avant
            voisins[r] = avant[1] if avant else None
            print(f'  {r} ne donne pas son adresse : ' + ('je garde le passage déjà ouvert' if avant else
                  f'pas de passage entre {role} et {r} pour l’instant. Relancer « parefeu » quand elle sera allumée'))
    voulu = regles(role, voisins, local)
    if chemin.exists():
        actuel = chemin.read_text('utf-8')
        if actuel == voulu:
            print(f'  = {chemin} déjà en place')
            return
        if not actuel.startswith(MARQUE):
            raise Refus(f'{chemin} n’a pas été écrit par cet outil : le relire et l’enlever à la main d’abord')
    h.ecrire(chemin, voulu)


def allume(texte: str) -> bool:
    return bool(re.search(r'^\s*enable:\s*1\b', texte, re.M))


def endormis(h: Hote) -> list[str]:
    """Les pare-feu déjà prêts, chez d'autres que nous, qui se réveilleraient avec le pare-feu général."""
    noms = {str(v['vmid']): v.get('name', '?') for v in h.json('pvesh', 'get', '/cluster/resources', '--type', 'vm')}
    la = []
    for f in sorted(PAREFEU.glob('*.fw')):
        t = f.read_text('utf-8')
        if f.stem.isdigit() and allume(t) and not t.startswith(MARQUE):
            la.append(f'{f.stem} ({noms.get(f.stem, "machine absente")})')
    for f in sorted(PAREFEU.parent.glob('nodes/*/host.fw')):  # celui d'un serveur est allumé sauf mention contraire
        if f.read_text('utf-8').strip() and not re.search(r'^\s*enable:\s*0\b', f.read_text('utf-8'), re.M):
            la.append(f'serveur {f.parent.name}')
    return la


def attend_confirmation(h: Hote, minuteur: str) -> bool:
    try:
        h.lire('systemctl', 'is-active', '--quiet', f'{minuteur}.timer')
        return True
    except Refus:
        return False


def parefeu(h: Hote, reglages: dict, confirmer: bool, reveiller: bool = False) -> None:
    """Pose les règles, puis allume le pare-feu général. L'hyperviseur lui-même garde ses accès : sa politique reste « tout accepter »."""
    grappe = PAREFEU / 'cluster.fw'
    minuteur = 'aelyra-parefeu-retour'
    if confirmer:
        if attend_confirmation(h, minuteur):
            h.faire('systemctl', 'stop', f'{minuteur}.timer')
        if not grappe.exists() or not allume(grappe.read_text('utf-8')):
            raise Refus('trop tard : le pare-feu s’est éteint tout seul après trois minutes. Relancer « parefeu --appliquer », puis confirmer')
        print('Pare-feu gardé.' if h.appliquer else 'Simulation : ajouter --appliquer.')
        return
    contenu = grappe.read_text('utf-8') if grappe.exists() else ''
    if not allume(contenu) and (autres := endormis(h)) and not reveiller:
        raise Refus('allumer le pare-feu général réveillerait aussi ceux-ci, prêts mais endormis : ' + ', '.join(autres) + '. Leurs services pourraient se '
                    'couper. Relire leurs règles, puis ajouter --reveiller-les-autres, ou éteindre leur pare-feu dans Proxmox')
    for role in presentes(h, reglages):
        if adoptee(fiche(h, la_notre(h, reglages, role)), role):
            print(f'{role} : machine adoptée, je laisse son pare-feu Proxmox. Celui posé dans la machine la protège.')
        else:
            ecrire_parefeu(h, reglages, role)
    if contenu.strip():
        if allume(contenu) and attend_confirmation(h, minuteur):
            raise Refus('le pare-feu est allumé à l’essai et va s’éteindre tout seul. Vérifier l’accès à Proxmox dans un nouvel onglet, puis : '
                        'parefeu --confirmer --appliquer')
        if allume(contenu):
            print('Le pare-feu général est déjà allumé : je garde ses réglages, les machines AELYRA sont protégées.')
            return
        raise Refus(f'{grappe} contient déjà des réglages, pare-feu éteint. Je ne les remplace pas : les relire ensemble avant d’allumer')
    # S'il coupait un accès, le pare-feu s'éteindrait seul : personne ne reste enfermé dehors.
    h.faire('systemd-run', '--on-active=180', f'--unit={minuteur}', '--collect', 'rm', '-f', str(grappe))
    h.ecrire(grappe, f'{MARQUE}\n[OPTIONS]\n\nenable: 1\npolicy_in: ACCEPT\npolicy_out: ACCEPT\n')
    print('Vérifier maintenant que l’interface de Proxmox s’ouvre toujours dans un NOUVEL onglet, puis lancer dans les trois minutes :\n'
          '  ./aelyra_proxmox.py parefeu --confirmer --appliquer\nSans cela, le pare-feu s’éteint tout seul.')


# -- sauvegardes et retours -------------------------------------------------------------------------

# La voix n'a rien à sauver. Le jeu garde peu : les signalements des joueurs s'effacent après 30 jours, leurs copies aussi.
SAUVEGARDES = {'ressources': ('sun 03:15', 'keep-last=4,keep-monthly=3'), 'jeu': ('04:15', 'keep-daily=7')}


def sauvegardes(h: Hote, reglages: dict) -> None:
    st = reglages['stockage_sauvegarde']
    infos = h.json('pvesh', 'get', f'/storage/{st}')
    if 'backup' not in infos['content'].split(','):
        raise Refus(f'le stockage « {st} » n’accepte pas les sauvegardes')
    deja, la = {j['id']: j for j in h.json('pvesh', 'get', '/cluster/backup')}, presentes(h, reglages)
    for role, (quand, garde) in SAUVEGARDES.items():
        if role not in la:
            continue
        vmid = la_notre(h, reglages, role)
        voulu = {'schedule': quand, 'storage': st, 'vmid': str(vmid), 'mode': 'snapshot', 'compress': 'zstd', 'prune-backups': garde, 'enabled': '1',
                 'repeat-missed': '1', 'notes-template': '{{guestname}} AELYRA'}
        options = [x for k, v in voulu.items() for x in (f'--{k}', v)]
        actuel = deja.get(f'aelyra-{role}')
        if actuel is None:
            h.faire('pvesh', 'create', '/cluster/backup', '--id', f'aelyra-{role}', *options)
        elif any(not pareil(actuel.get(k), v) for k, v in voulu.items()):
            h.faire('pvesh', 'set', f'/cluster/backup/aelyra-{role}', *options)
        else:
            print(f'  = sauvegarde de {role} déjà programmée')
    if st == reglages['stockage']:
        print('ATTENTION : sauvegardes et machines sur le même stockage. Une panne de disque emporterait les deux.')


def pareil(actuel, voulu: str) -> bool:
    if isinstance(actuel, dict):  # Proxmox rend parfois « prune-backups » en objet
        actuel = ','.join(f'{k}={v}' for k, v in actuel.items())
    return sorted(str(actuel).split(',')) == sorted(voulu.split(','))


def instantane(h: Hote, vmid: int, motif: str) -> str:
    """Toujours sans la mémoire : celle du relais vocal contient des voix."""
    nom = f'aelyra-{motif}-{time.strftime("%Y%m%d-%H%M%S")}'
    h.faire('qm', 'snapshot', str(vmid), nom, '--vmstate', '0', '--description', 'Avant un changement, par aelyra_proxmox.py')
    return nom


def instantanes(h: Hote, vmid: int) -> list[str]:
    n = os.environ.get('AELYRA_NOEUD', noeud())
    liste = h.json('pvesh', 'get', f'/nodes/{n}/qemu/{vmid}/snapshot')
    return [s['name'] for s in sorted(liste, key=lambda s: s.get('snaptime', 0)) if s['name'].startswith('aelyra-')]


def perimes(h: Hote, vmid: int) -> list[str]:
    n = os.environ.get('AELYRA_NOEUD', noeud())
    limite = time.time() - GARDE_JOURS * 86400
    return [s['name'] for s in h.json('pvesh', 'get', f'/nodes/{n}/qemu/{vmid}/snapshot') if s['name'].startswith('aelyra-') and s.get('snaptime', 0) < limite]


def menage_instantanes(h: Hote, vmid: int) -> None:
    """Garde les trois derniers, et aucun de plus de 30 jours. À appeler juste après en avoir pris un."""
    for vieux in dict.fromkeys(instantanes(h, vmid)[:-3] + perimes(h, vmid)):
        h.faire('qm', 'delsnapshot', str(vmid), vieux)


def avant(h: Hote, reglages: dict, role: str) -> None:
    vmid = la_notre(h, reglages, role)
    instantane(h, vmid, 'main')
    menage_instantanes(h, vmid)


def revenir(h: Hote, reglages: dict, role: str, nom: str | None) -> None:
    vmid = la_notre(h, reglages, role)
    liste = instantanes(h, vmid)
    if not nom:
        print('\n'.join(liste) or 'Aucun instantané. La commande « avant » en crée un.')
        return
    if nom not in liste:
        raise Refus(f'instantané inconnu : {nom}. Disponibles : {liste}')
    print(f'{role} : tout ce qui a changé dans la machine depuis {nom} sera perdu')
    h.faire('qm', 'shutdown', str(vmid), '--timeout', '120', '--forceStop', '1')
    h.faire('qm', 'rollback', str(vmid), nom, '--start', '1')


def essai_restauration(h: Hote, reglages: dict, role: str, effacer: bool = False) -> None:
    """Restaure la dernière sauvegarde dans une machine à part, sans réseau, et vérifie ses données. La copie n'est effacée que sur demande."""
    vmid = la_notre(h, reglages, role)
    n = os.environ.get('AELYRA_NOEUD', noeud())
    st = reglages['stockage_sauvegarde']
    copies = sorted(h.json('pvesh', 'get', f'/nodes/{n}/storage/{st}/content', '--content', 'backup', '--vmid', str(vmid)), key=lambda c: c['ctime'])
    if not copies:
        raise Refus(f'aucune sauvegarde de {role} sur « {st} »')
    vms = h.json('pvesh', 'get', '/cluster/resources', '--type', 'vm')
    pris = {int(v['vmid']) for v in vms}
    if restes := [v['vmid'] for v in vms if 'aelyra-essai' in etiquettes(v)]:
        raise Refus(f'une copie d’essai est déjà là, éteinte : {restes}. L’effacer dans Proxmox avant d’en faire une autre, pour ne pas remplir le disque')
    essai = next(i for i in range(9900, 99_999) if i not in pris)
    age = (time.time() - copies[-1]['ctime']) / 86400
    print(f'{role} : dernière sauvegarde vieille de {age:.1f} jours, restaurée dans la machine d’essai {essai}')
    # Sa mémoire est réduite et son réseau débranché : elle ne peut ni gêner la vraie, ni parler à sa place.
    h.faire('qmrestore', copies[-1]['volid'], str(essai), '--unique', '1', '--storage', reglages['stockage'], delai=6 * 3600)
    try:
        f = fiche(h, essai) if h.appliquer else {'net0': 'virtio=…'}
        cartes = [x for k, v in sorted(f.items()) if re.fullmatch(r'net\d+', k)
                  for x in (f'--{k}', ','.join(p for p in v.split(',') if not p.startswith('link_down=')) + ',link_down=1')]
        h.faire('qm', 'set', str(essai), '--name', f'essai-{role}', '--tags', 'aelyra-essai', '--protection', '0', '--onboot', '0',
                '--memory', '1024', *cartes)
        h.faire('qm', 'start', str(essai))
        if h.appliquer:
            attend_agent(h, essai)
            print(dans(h, essai, '/usr/local/sbin/aelyra-controle', role, '--restauration').rstrip())
            if role == 'ressources':
                rendus, vrais = (int(dans(h, v, '/usr/local/sbin/aelyra-controle', role, '--compte', delai=300).strip() or 0) for v in (essai, vmid))
                print(f'{rendus} fichiers dans la copie, {vrais} dans la vraie bibliothèque')
                if vrais and not rendus:
                    raise Refus('la copie est vide alors que la bibliothèque ne l’est pas : cette sauvegarde ne protège rien')
            print(f'{role} : la sauvegarde se restaure et démarre')
    finally:
        # Redit ici, au cas où la première fois aurait échoué : la copie ne doit jamais redémarrer seule ni passer pour la vraie.
        h.faire('qm', 'set', str(essai), '--tags', 'aelyra-essai', '--protection', '0', '--onboot', '0')
        h.faire('qm', 'stop', str(essai))
        if effacer:
            h.faire('qm', 'destroy', str(essai), '--purge', '1')
        else:
            print(f'La copie {essai} reste là, éteinte et débranchée. Elle occupe de la place : l’effacer dans Proxmox quand elle ne sert plus.')


# -- état -------------------------------------------------------------------------------------------

def etat(h: Hote, reglages: dict) -> bool:
    n = os.environ.get('AELYRA_NOEUD', noeud())
    tout_va, la = True, presentes(h, reglages)
    for role in la:
        m = reglages['machines'][role]
        try:
            vmid = la_notre(h, reglages, role)
            allumee = 'running' in h.lire('qm', 'status', str(vmid))
            detail = dans(h, vmid, '/usr/local/sbin/aelyra-controle', role, delai=60).strip() if allumee else 'éteinte'
            va = allumee
        except Refus as e:
            va, detail = False, str(e)
        if va and not adresse_reelle(h, reglages, role):
            va, detail = False, SANS_IPV4.format(role=role)
        tout_va &= va
        print(f'{"OK    " if va else "ERREUR"} {role} ({m["vmid"]}) : ' + detail.replace('\n', '\n         '))
        if role != 'ressources' and (vieux := perimes(h, m['vmid'])):
            tout_va = False
            print(f'ERREUR {role} : {len(vieux)} instantanés de plus de {GARDE_JOURS} jours. « avant {role} --appliquer » en prend un neuf et les retire')
    st = reglages['stockage_sauvegarde']
    for role in SAUVEGARDES:
        if role in la:
            copies = h.json('pvesh', 'get', f'/nodes/{n}/storage/{st}/content', '--content', 'backup', '--vmid', str(reglages['machines'][role]['vmid']))
            age = (time.time() - max((c['ctime'] for c in copies), default=0)) / 86400
            limite = 8 if role == 'ressources' else 2
            va = bool(copies) and age < limite
            tout_va &= va
            print(f'{"OK    " if va else "ERREUR"} sauvegarde de {role} : ' + (f'{len(copies)} copies, la dernière a {age:.1f} jours' if copies else 'aucune'))
    return tout_va


def principal(arguments: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--reglages', type=Path, default=REGLAGES)
    s = p.add_subparsers(dest='commande', required=True)
    def commande(nom, aide, role=None, ecrit=True):
        c = s.add_parser(nom, help=aide)
        if role:
            c.add_argument('role', choices=ROLES) if role == '1' else c.add_argument('role', nargs=role, metavar='|'.join(ROLES))
        if ecrit:
            c.add_argument('--appliquer', action='store_true', help='faire vraiment, au lieu de montrer')
        return c
    commande('releve', 'décrit ce serveur, sans rien changer', ecrit=False).add_argument('--json', action='store_true')
    commande('reglages', 'écrit des réglages adaptés à ce serveur')
    commande('creer', 'crée les machines absentes', role='*').add_argument('--effacer-ebauche', action='store_true', help='retirer une création interrompue')
    commande('adopter', 'confie à l’outil une machine Debian qui existe déjà', role='1').add_argument('vmid', type=int)
    commande('adresse', 'donne à une machine l’adresse écrite dans les réglages, et la redémarre', role='1')
    commande('preparer', 'installe ce qu’il faut dans une machine', role='1')
    commande('connecter', 'relie une machine à Tailscale', role='1')
    commande('mot-de-passe', 'choisit le mot de passe pour déposer des ressources')
    c = commande('livrer', 'installe une version du jeu, de la voix, ou des deux')
    c.add_argument('--jeu', type=Path)
    c.add_argument('--voix', type=Path)
    commande('relier-voix', 'donne sa clé au relais vocal').add_argument('adresse_publique')
    c = commande('parefeu', 'ferme tout sauf le nécessaire')
    c.add_argument('--confirmer', action='store_true')
    c.add_argument('--reveiller-les-autres', action='store_true', help='accepter que les pare-feu endormis d’autres machines s’allument')
    commande('sauvegardes', 'programme les sauvegardes')
    commande('avant', 'prend un instantané avant un changement', role='1')
    commande('revenir', 'revient à un instantané, ou les liste', role='1').add_argument('instantane', nargs='?')
    commande('essai-restauration', 'prouve qu’une sauvegarde se restaure', role='1').add_argument('--effacer-copie', action='store_true')
    commande('etat', 'dit si tout va bien', ecrit=False)
    a = p.parse_args(arguments)
    h = Hote(getattr(a, 'appliquer', False))
    try:
        if not (RACINE / 'etc/pve').is_dir():
            raise Refus('ce n’est pas un serveur Proxmox (/etc/pve absent). Ouvrir la console de l’hyperviseur.')
        if h.appliquer and os.geteuid() != 0:
            raise Refus('à lancer en root')
        if a.commande == 'releve':
            r = releve(h)
            print(json.dumps(r, ensure_ascii=False, indent=2))
            if not a.json:
                print('\n'.join(conseils(r)) or 'Rien à signaler.')
            return 0
        if a.commande == 'reglages':
            if a.reglages.exists():
                lire_reglages(a.reglages)
                print(f'{a.reglages} existe déjà et il est valide. Je le garde.')
            else:
                texte = json.dumps(propose(releve(h)), ensure_ascii=False, indent=2) + '\n'
                print(texte, end='')
                h.ecrire(a.reglages, texte)
        else:
            r = lire_reglages(a.reglages)
            if a.commande == 'creer':
                if inconnus := set(a.role) - set(ROLES):  # argparse de Python 3.11 refuse une liste vide avec « choices »
                    raise Refus(f'machine inconnue : {", ".join(sorted(inconnus))}. Les choix : {", ".join(ROLES)}')
                creer(h, r, [x for x in ROLES if x in (a.role or r['machines']) and x in r['machines']], a.effacer_ebauche)
            elif a.commande == 'adopter':
                adopter(h, r, a.role, a.vmid, a.reglages)
            elif a.commande == 'livrer':
                archives = {x: getattr(a, x) for x in ('jeu', 'voix') if getattr(a, x)}
                if not archives:
                    raise Refus('donner --jeu ARCHIVE, --voix ARCHIVE, ou les deux')
                livrer(h, r, archives)
            elif a.commande == 'mot-de-passe':
                mot_de_passe(h, r)
            elif a.commande == 'relier-voix':
                relier_voix(h, r, a.adresse_publique)
            elif a.commande == 'parefeu':
                parefeu(h, r, a.confirmer, a.reveiller_les_autres)
            elif a.commande == 'sauvegardes':
                sauvegardes(h, r)
            elif a.commande == 'revenir':
                revenir(h, r, a.role, a.instantane)
            elif a.commande == 'essai-restauration':
                essai_restauration(h, r, a.role, a.effacer_copie)
            elif a.commande == 'etat':
                return 0 if etat(h, r) else 1
            else:
                {'adresse': change_adresse, 'preparer': preparer, 'connecter': connecter, 'avant': avant}[a.commande](h, r, a.role)
        if not h.appliquer:
            print('\nSimulation : rien n’a été modifié. Ajouter --appliquer pour le faire vraiment.')
        return 0
    except Refus as e:
        print(f'Refus : {e}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(principal())
