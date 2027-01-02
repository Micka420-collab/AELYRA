#!/usr/bin/env python3
"""Un faux Proxmox, strict, pour les essais : qm, pvesh, pvesm, qmrestore… selon le nom sous lequel on l'appelle.

Il refuse toute option absente de la documentation de Proxmox 9.3 (qm(1), qmrestore(1), vzdump(1)) et garde son état dans
$FAUX_PVE/etat.json. Chaque appel est noté dans appels.txt. $FAUX_PVE/panne contient un motif : la commande qui y correspond échoue
une fois. Avec $FAUX_VM, « qm start » allume une vraie machine QEMU et « qm guest » lui parle par le vrai agent.
"""
import base64
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

ICI = Path(os.environ['FAUX_PVE'])
VRAIE = os.environ.get('FAUX_VM')
NOM = Path(sys.argv[0]).name
A = sys.argv[1:]

CREER = {'name', 'tags', 'ostype', 'machine', 'cpu', 'cores', 'memory', 'balloon', 'scsihw', 'scsi0', 'scsi1', 'ide2', 'boot', 'serial0', 'agent',
         'net0', 'net1', 'ciuser', 'ciupgrade', 'cicustom', 'ipconfig0', 'onboot', 'startup', 'protection', 'bios', 'vga', 'sshkeys', 'description'}
TRAVAIL = {'id', 'schedule', 'storage', 'vmid', 'mode', 'compress', 'prune-backups', 'enabled', 'repeat-missed', 'notes-template'}


def non(phrase):
    print(phrase, file=sys.stderr)
    sys.exit(255)


def options(args, permises):
    o = {}
    while args:
        cle = args.pop(0)
        if not cle.startswith('--') or cle[2:] not in permises:
            non(f'Unknown option: {cle}\n400 unable to parse option')
        if not args or args[0].startswith('--'):
            non(f'400 {cle}: valeur manquante')
        o[cle[2:]] = args.pop(0)
    return o


def lire():
    return json.loads((ICI / 'etat.json').read_text())


def ecrire(e):
    (ICI / 'etat.json').write_text(json.dumps(e, indent=1))


def reseau_agent(vmid, demande, delai=20):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(delai)
    s.connect(f'{VRAIE}/{vmid}.agent')
    marque = int(time.time() * 1000) % 10 ** 9
    s.sendall(b'\xff' + json.dumps({'execute': 'guest-sync-delimited', 'arguments': {'id': marque}}).encode() + b'\n')
    f = s.makefile('rb')
    while True:
        ligne = f.readline().split(b'\xff')[-1]
        if ligne.strip() and json.loads(ligne).get('return') == marque:
            break
    s.sendall(json.dumps(demande).encode() + b'\n')
    r = json.loads(f.readline())
    if 'error' in r:
        non(r['error']['desc'])
    return r['return']


def allume(vmid, vm):
    base = Path(VRAIE)
    disque = base / f'{vmid}.qcow2'
    if not disque.exists():
        subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', '-F', 'raw', '-b', str(base / 'racine.img'), str(disque)], check=True)
        graine = base / f'{vmid}.iso'
        (base / 'meta').write_text(f'instance-id: essai-{vmid}\nlocal-hostname: {vm["name"]}\n')
        (base / 'user').write_text('#cloud-config\nusers: [{name: aelyra}]\n')
        extrait = os.environ['AELYRA_RACINE'] + '/var/lib/vz/snippets/aelyra-base.yaml'
        subprocess.run(['cloud-localds', '-V', extrait, str(graine), str(base / 'user'), str(base / 'meta')], check=True)
    cmd = ['qemu-system-x86_64', '-machine', 'q35', '-accel', 'tcg,thread=multi', '-cpu', 'max', '-smp', '4', '-m', '2048', '-display', 'none', '-daemonize',
           '-kernel', str(base / 'vmlinuz'), '-initrd', str(base / 'initrd'), '-append', 'root=LABEL=racine ro console=ttyS0 net.ifnames=0',
           '-pidfile', f'{base}/{vmid}.pid', '-serial', f'file:{base}/{vmid}.console', '-device', 'virtio-scsi-pci',
           '-drive', f'file={disque},if=none,id=d0,cache=unsafe', '-device', 'scsi-hd,drive=d0,bootindex=1',
           '-drive', f'file={base}/{vmid}.iso,if=none,id=c0,format=raw,readonly=on', '-device', 'scsi-cd,drive=c0',
           '-netdev', 'user,id=n0', '-device', 'virtio-net-pci,netdev=n0', '-device', 'virtio-serial-pci',
           '-chardev', f'socket,path={base}/{vmid}.agent,server=on,wait=off,id=a0', '-device', 'virtserialport,chardev=a0,name=org.qemu.guest_agent.0']
    if 'scsi1' in vm:
        donnees = base / f'{vmid}-donnees.qcow2'
        if not donnees.exists():
            subprocess.run(['qemu-img', 'create', '-q', '-f', 'qcow2', str(donnees), '2G'], check=True)
        cmd += ['-drive', f'file={donnees},if=none,id=d1', '-device', 'scsi-hd,drive=d1,serial=aelyra-donnees']
    subprocess.run(cmd, check=True)


def eteint(vmid):
    pid = Path(VRAIE) / f'{vmid}.pid'
    if pid.exists():
        try:
            os.kill(int(pid.read_text()), 15)
        except ProcessLookupError:
            pass
        time.sleep(1)
        pid.unlink(missing_ok=True)


def la_vm(e, vmid):
    if vmid not in e['vms']:
        non(f"Configuration file 'nodes/essai/qemu-server/{vmid}.conf' does not exist")
    return e['vms'][vmid]


def qm(e):
    verbe = A.pop(0)
    if verbe == 'guest':
        genre, vmid = A.pop(0), A.pop(0)
        vm = la_vm(e, vmid)
        if vm['_etat'] != 'running':
            non(f'VM {vmid} is not running')
        if genre == 'cmd':
            if VRAIE:
                r = reseau_agent(vmid, {'execute': 'guest-' + A[0]}, 5)
                return print(json.dumps(r))
            if A[0] == 'network-get-interfaces':
                if (Path(os.environ['FAUX_PVE']) / 'sans-dhcp').exists() and vm['ipconfig0'] == 'ip=dhcp':
                    return print(json.dumps([{'name': 'eth0', 'ip-addresses': [{'ip-address-type': 'ipv6', 'ip-address': '2001:db8::1'}]}]))
                return print(json.dumps([{'name': 'lo', 'ip-addresses': [{'ip-address-type': 'ipv4', 'ip-address': '127.0.0.1'}]},
                                         {'name': 'eth0', 'ip-addresses': [{'ip-address-type': 'ipv4', 'ip-address': f'192.0.2.{int(vmid) % 250}'}]}]))
            return None
        coupe = A.index('--')
        o = options(A[:coupe], {'timeout', 'pass-stdin', 'synchronous'})
        cmd, entree = A[coupe + 1:], sys.stdin.buffer.read() if o.get('pass-stdin') == '1' else b''
        if len(entree) > 1 << 20:
            non('400 stdin trop gros')
        if VRAIE:
            args = {'path': cmd[0], 'arg': cmd[1:], 'capture-output': True}
            if entree:
                args['input-data'] = base64.b64encode(entree).decode()
            pid = reseau_agent(vmid, {'execute': 'guest-exec', 'arguments': args})['pid']
            fin = time.monotonic() + int(o.get('timeout', 30))
            while time.monotonic() < fin:
                r = reseau_agent(vmid, {'execute': 'guest-exec-status', 'arguments': {'pid': pid}})
                if r['exited']:
                    for k in ('out-data', 'err-data'):
                        if k in r:
                            r[k] = base64.b64decode(r[k]).decode('utf-8', 'replace')
                    return print(json.dumps({**r, 'exited': 1}))
                time.sleep(.3)
            return print(json.dumps({'pid': pid}))
        (ICI / 'invites.txt').open('a').write(json.dumps([vmid, cmd, len(entree)]) + '\n')
        repond = json.loads((ICI / 'reponses.json').read_text()) if (ICI / 'reponses.json').exists() else {}
        for motif, r in repond.items():
            if re.search(motif, vmid + ' ' + ' '.join(cmd)):
                return print(json.dumps({'exited': 1, 'exitcode': 0, **r}))
        return print(json.dumps({'exited': 1, 'exitcode': 0, 'out-data': '0\n' if 'suivi' in cmd else ''}))
    if verbe == 'disk':
        if A.pop(0) != 'resize':
            non('disk ?')
        verbe = 'resize'
    vmid = A.pop(0)
    if not re.fullmatch(r'[1-9]\d{2,8}', vmid):
        non('400 vmid')
    if verbe == 'create':
        if vmid in e['vms']:
            non(f'unable to create VM {vmid} - VM {vmid} already exists')
        o = options(A, CREER)
        if not re.fullmatch(r'[a-z0-9-]+', o['name']) or 'cicustom' in o and 'snippets' not in e['stockages']['local']['content']:
            non('400 create')
        e['vms'][vmid] = {**o, '_etat': 'stopped', '_photos': []}
        return ecrire(e)
    vm = la_vm(e, vmid)
    if verbe == 'config':
        for k, v in vm.items():
            if k[0] != '_':
                print(f'{k}: {v}')
    elif verbe == 'status':
        print('status:', vm['_etat'])
    elif verbe == 'set':
        vm.update(options(A, CREER))
    elif verbe == 'resize':
        if A[0] not in vm or not re.fullmatch(r'\+?\d+G', A[1]):
            non('400 resize')
    elif verbe == 'start':
        if VRAIE:
            allume(vmid, vm)
        vm['_etat'] = 'running'
    elif verbe == 'reboot':
        options(A, {'timeout'})
        if vm['_etat'] != 'running':
            non(f'VM {vmid} not running')
    elif verbe in ('stop', 'shutdown'):
        options(A, {'timeout', 'forceStop'} if verbe == 'shutdown' else set())
        if VRAIE:
            eteint(vmid)
        vm['_etat'] = 'stopped'
    elif verbe == 'destroy':
        options(A, {'purge', 'destroy-unreferenced-disks'})
        if vm.get('protection') == '1' or vm['_etat'] == 'running':
            non(f"can't remove VM {vmid} - protection mode enabled or running")
        del e['vms'][vmid]
    elif verbe == 'snapshot':
        nom = A.pop(0)
        o = options(A, {'vmstate', 'description'})
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{1,39}', nom) or o['vmstate'] != '0':
            non(f'400 snapshot {nom}')
        vm['_photos'].append(nom)
    elif verbe == 'delsnapshot':
        vm['_photos'].remove(A[0])
    elif verbe == 'rollback':
        if A.pop(0) not in vm['_photos'] or options(A, {'start'}).get('start') != '1':
            non('400 rollback')
        vm['_etat'] = 'running'
    else:
        non(f'qm {verbe} ?')
    ecrire(e)


def pvesh(e):
    verbe, chemin = A.pop(0), A.pop(0)
    if A[-2:] == ['--output-format', 'json']:
        del A[-2:]
    if verbe == 'get':
        s = '/nodes/essai'
        photo = re.fullmatch(s + r'/qemu/(\d+)/snapshot', chemin)
        contenu = re.fullmatch(s + r'/storage/([a-z-]+)/content', chemin)
        if photo:
            r = [{'name': p, 'snaptime': e.get('prises', {}).get(p, time.time() - 100 + i)} for i, p in enumerate(e['vms'][photo[1]]['_photos'])] + [{'name': 'current'}]
        elif contenu:
            o = options(A, {'content', 'vmid'})
            r = [c for c in e['copies'] if str(c['vmid']) == o['vmid']]
        elif chemin == '/cluster/resources':
            r = [{'vmid': int(k), 'type': 'qemu', 'name': v['name'], 'tags': v.get('tags', '')} for k, v in e['vms'].items()] + [{'vmid': 105, 'type': 'lxc', 'name': 'boite'}]
        elif chemin == '/cluster/backup':
            r = e['travaux']
        elif chemin.startswith('/storage/'):
            r = {'storage': chemin[9:], **e['stockages'][chemin[9:]]}
        elif chemin == s + '/qemu':
            r = [{'vmid': int(k), 'status': v['_etat'], 'maxmem': int(v['memory']) << 20} for k, v in e['vms'].items()]
        else:
            r = e['fixe'][chemin.replace(s, '')]
        return print(json.dumps(r))
    o = options(A, TRAVAIL)
    if verbe == 'create' and chemin == '/cluster/backup':
        if any(t['id'] == o['id'] for t in e['travaux']):
            non('job already exists')
        e['travaux'].append(o)
    elif verbe == 'set' and chemin.startswith('/cluster/backup/'):
        next(t for t in e['travaux'] if t['id'] == chemin[16:]).update(o)
    else:
        non(f'pvesh {verbe} {chemin} ?')
    ecrire(e)


def principal():
    with (ICI / 'appels.txt').open('a') as f:
        f.write(' '.join([NOM, *A]) + '\n')
    panne = ICI / 'panne'
    if panne.exists() and re.search(panne.read_text(), ' '.join([NOM, *A])):
        panne.unlink()
        non('panne voulue par l’essai')
    e = lire()
    if NOM == 'pveversion':
        print(e['version'])
    elif NOM == 'lsblk':
        print(json.dumps(e['lsblk']))
    elif NOM == 'qm':
        qm(e)
    elif NOM == 'pvesh':
        pvesh(e)
    elif NOM == 'pvesm':
        assert A[0] == 'set' and A[2] == '--content'
        e['stockages'][A[1]]['content'] = A[3]
        ecrire(e)
    elif NOM == 'qmrestore':
        volid, vmid = A.pop(0), A.pop(0)
        options(A, {'unique', 'storage', 'force', 'start'})
        source = next(c for c in e['copies'] if c['volid'] == volid)
        e['vms'][vmid] = {**e['vms'][str(source['vmid'])], '_etat': 'stopped', '_photos': []}
        ecrire(e)
    elif NOM in ('systemd-run', 'systemctl'):
        if NOM == 'systemd-run':
            e['minuteur'] = True
        elif A[0] == 'is-active':
            sys.exit(0 if e.get('minuteur') else 3)
        elif A[0] == 'stop':
            e['minuteur'] = False
        ecrire(e)
    else:
        non(f'{NOM} ?')


principal()
