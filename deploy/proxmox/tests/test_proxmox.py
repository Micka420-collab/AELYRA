"""L'outil contre un faux Proxmox strict : simulation muette, relances, pannes à chaque commande, refus. Aucun réseau."""
import contextlib
import hashlib
import http.server
import importlib.util
import io
import json
import os
import re
import stat
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ICI = Path(__file__).resolve().parent
PROXMOX = ICI.parent
GO = 1024 ** 3


def charge(chemin, nom):
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader(nom, SourceFileLoader(nom, str(chemin)))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def etat_neuf():
    return {
        'version': 'pve-manager/9.3.2/abcdef (running kernel: 7.0.1-1-pve)', 'vms': {
            '100': {'name': 'perso', 'tags': 'maison', 'memory': '2048', '_etat': 'running', '_photos': []}}, 'travaux': [], 'copies': [],
        'stockages': {'local': {'type': 'dir', 'path': '/var/lib/vz', 'content': 'iso,backup,vztmpl'},
                      'local-lvm': {'type': 'lvmthin', 'content': 'images,rootdir'}, 'coffre': {'type': 'dir', 'path': '/mnt/coffre', 'content': 'backup'}},
        'lsblk': {'blockdevices': [{'name': 'sda', 'size': 500 * GO, 'rota': False, 'type': 'disk'}, {'name': 'sdb', 'size': 2000 * GO, 'rota': True, 'type': 'disk'},
                                   {'name': 'zd0', 'size': GO, 'rota': False, 'type': 'disk'}]},
        'fixe': {
            '/status': {'cpuinfo': {'model': 'Processeur d’essai', 'cpus': 8, 'hvm': '1'}, 'loadavg': ['0.1'], 'memory': {'total': 32 * GO, 'free': 2 * GO, 'available': 20 * GO}},
            '/storage': [{'storage': 'local', 'type': 'dir', 'content': 'iso,backup,vztmpl', 'avail': 60 * GO, 'total': 90 * GO, 'active': 1},
                         {'storage': 'local-lvm', 'type': 'lvmthin', 'content': 'images,rootdir', 'avail': 380 * GO, 'total': 400 * GO, 'active': 1},
                         {'storage': 'coffre', 'type': 'dir', 'content': 'backup', 'avail': 1500 * GO, 'total': 1900 * GO, 'active': 1},
                         {'storage': 'mort', 'type': 'nfs', 'content': 'images', 'active': 0}],
            '/lxc': [], '/network': [{'iface': 'vmbr0', 'type': 'bridge', 'active': 1, 'address': '192.0.2.1'}, {'iface': 'eno1', 'type': 'eth', 'active': 1}],
            '/cluster/status': [{'type': 'node', 'name': 'essai'}]}}


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)
        self.racine = self.d / 'racine'
        (self.racine / 'etc/pve').mkdir(parents=True)
        for nom in ('qm', 'pvesh', 'pvesm', 'pveversion', 'lsblk', 'qmrestore', 'systemd-run', 'systemctl'):
            (self.d / 'bin').mkdir(exist_ok=True)
            (self.d / 'bin' / nom).symlink_to(ICI / 'faux_pve.py')
        self.enterContext(mock.patch.dict(os.environ, {
            'FAUX_PVE': str(self.d), 'PATH': f'{self.d}/bin:{os.environ["PATH"]}', 'AELYRA_RACINE': str(self.racine), 'AELYRA_NOEUD': 'essai', 'AELYRA_PAUSE': '0'}))
        self.p = charge(PROXMOX / 'aelyra_proxmox.py', 'aelyra_proxmox')
        self.enterContext(mock.patch.object(self.p.os, 'geteuid', lambda: 0))
        self.image = b'image Debian'
        def telecharge(url, vers=None, limite=0):
            if vers:
                vers.write_bytes(self.image)
                return hashlib.sha512(self.image).hexdigest().encode()
            return f'{hashlib.sha512(b"image Debian").hexdigest()}  debian-13-genericcloud-amd64.qcow2\n'.encode()
        self.enterContext(mock.patch.object(self.p, 'telecharge', telecharge))
        self.ecrit(etat_neuf())

    def ecrit(self, e):
        (self.d / 'etat.json').write_text(json.dumps(e))

    def etat(self):
        return json.loads((self.d / 'etat.json').read_text())

    def appels(self):
        f = self.d / 'appels.txt'
        lignes = f.read_text().splitlines() if f.exists() else []
        f.write_text('')
        return lignes

    def lance(self, *a, code=0):
        sortie = io.StringIO()
        with contextlib.redirect_stdout(sortie), contextlib.redirect_stderr(sortie):
            rendu = self.p.principal(list(a))
        self.assertEqual(rendu, code, sortie.getvalue())
        return sortie.getvalue()

    def monte(self):
        self.lance('reglages', '--appliquer')
        self.lance('creer', '--appliquer')


CHANGE = re.compile(r'^(qm (create|set|start|stop|shutdown|destroy|disk|snapshot|delsnapshot|rollback|guest exec)|pvesh (create|set|delete)|pvesm|qmrestore|systemd-run|systemctl (start|stop|enable|reload|restart))')


class Outil(Base):
    def test_n_avale_pas_le_script_appelant(self):
        r = subprocess.run([sys.executable, '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import aelyra_proxmox as p; '
                            'print(repr(p.Hote().lire("cat"))); print(sys.stdin.read())', str(PROXMOX)], input='la suite', capture_output=True, text=True)
        self.assertEqual(r.stdout.splitlines(), ["''", 'la suite'], r.stderr)

    def test_releve_sans_donnee_privee(self):
        texte = self.lance('releve')
        self.assertNotIn('192.0.2', texte)
        self.assertNotIn('perso', texte)
        r = json.loads(self.lance('releve', '--json'))
        self.assertEqual((r['proxmox'], r['memoire_go']['libre'], len(r['disques']), r['ponts']), ('9.3', 20.0, 2, ['vmbr0']))
        self.assertFalse([a for a in self.appels() if CHANGE.match(a)])

    def test_conseils(self):
        e = etat_neuf()
        e['version'] = 'pve-manager/7.4-1/x'
        e['fixe']['/status']['cpuinfo']['hvm'] = '0'
        e['lsblk']['blockdevices'] = e['lsblk']['blockdevices'][:1]
        self.ecrit(e)
        texte = self.lance('releve')
        for mot in ('trop ancien', 'BIOS', 'un seul disque'):
            self.assertIn(mot, texte)

    def test_reglages_proposes(self):
        self.lance('reglages')
        self.assertFalse(self.p.REGLAGES.exists())
        self.lance('reglages', '--appliquer')
        r = json.loads(self.p.REGLAGES.read_text())
        self.assertEqual((r['stockage'], r['stockage_sauvegarde']), ('local-lvm', 'coffre'))
        avant = self.p.REGLAGES.read_bytes()
        self.lance('reglages', '--appliquer')
        self.assertEqual(self.p.REGLAGES.read_bytes(), avant)

    def test_petit_serveur(self):
        e = etat_neuf()
        e['fixe']['/status']['memory'] = {'total': 8 * GO, 'free': GO, 'available': 6.2 * GO}
        e['fixe']['/storage'][1]['avail'] = 80 * GO
        self.ecrit(e)
        self.monte()
        self.assertEqual(self.etat()['vms']['211']['memory'], '2048')
        self.assertNotIn('scsi1', self.etat()['vms']['210'])

    def test_trop_petit(self):
        e = etat_neuf()
        e['fixe']['/status']['memory']['available'] = 3 * GO
        self.ecrit(e)
        self.lance('reglages', '--appliquer')
        self.assertIn('mémoire', self.lance('creer', '--appliquer', code=2))
        self.assertEqual(set(self.etat()['vms']), {'100'})

    def test_simulation_ne_change_rien(self):
        self.lance('reglages', '--appliquer')
        self.appels()
        self.assertIn('qm create 210', self.lance('creer'))
        self.assertEqual(self.etat(), etat_neuf())
        self.monte()
        photo, fichiers = self.etat(), {f: f.read_bytes() for f in self.racine.rglob('*') if f.is_file()}
        self.appels()
        for c in (['preparer', 'ressources'], ['preparer', 'jeu'], ['preparer', 'voix'], ['connecter', 'jeu'], ['parefeu'], ['sauvegardes'], ['avant', 'jeu'],
                  ['relier-voix', 'voix.exemple.fr']):
            with self.subTest(c=c):
                self.assertIn('rien n’a été modifié', self.lance(*c))
        self.assertFalse([a for a in self.appels() if CHANGE.match(a)])
        self.assertEqual(self.etat(), photo)
        self.assertEqual({f: f.read_bytes() for f in self.racine.rglob('*') if f.is_file()}, fichiers)

    def test_creation_puis_relance(self):
        self.monte()
        vms = self.etat()['vms']
        self.assertEqual(set(vms), {'100', '210', '211', '212'})
        for v in ('210', '211', '212'):
            self.assertEqual((vms[v]['tags'], vms[v]['protection'], vms[v]['_etat']), ('aelyra', '1', 'running'))
            self.assertIn('firewall=1', vms[v]['net0'])
        self.assertIn('serial=aelyra-donnees', vms['210']['scsi1'])
        self.assertIn('snippets', self.etat()['stockages']['local']['content'])
        self.assertIn('backup', self.etat()['stockages']['local']['content'])
        photo = self.etat()
        self.appels()
        self.lance('creer', '--appliquer')
        self.assertEqual(self.etat(), photo)
        self.assertFalse([a for a in self.appels() if CHANGE.match(a)])

    def test_panne_a_chaque_commande(self):
        """Chaque commande de la création échoue une fois ; relancer donne toujours le même résultat."""
        self.monte()
        attendu, commandes = self.etat(), [a for a in self.appels() if CHANGE.match(a)]
        self.assertGreater(len(commandes), 12)
        for c in commandes:
            with self.subTest(c=c[:60]):
                self.ecrit(etat_neuf())
                for f in (self.racine / 'etc/pve').rglob('*.fw'):
                    f.unlink()
                (self.d / 'panne').write_text('^' + re.escape(c) + '$')
                self.lance('creer', '--appliquer', code=2)
                self.assertEqual(self.etat()['vms']['100'], etat_neuf()['vms']['100'])
                self.lance('creer', '--effacer-ebauche', '--appliquer')
                self.assertEqual(self.etat(), attendu)

    def test_guide_une_seule_machine(self):
        """Les lignes du guide de Micka, dans l'ordre, avec la seule machine des ressources."""
        self.lance('releve')
        self.lance('reglages', '--appliquer')
        self.assertIn('commencer par', self.lance('sauvegardes', '--appliquer', code=2))
        self.assertIn('machine inconnue', self.lance('creer', 'resources', '--appliquer', code=2))
        self.assertIn('ressources : prête', self.lance('creer', 'ressources', '--appliquer'))
        for c in (['preparer', 'ressources'], ['connecter', 'ressources'], ['parefeu'], ['parefeu', '--confirmer'], ['sauvegardes']):
            self.lance(*c, '--appliquer')
        self.assertEqual([t['id'] for t in self.etat()['travaux']], ['aelyra-ressources'])
        texte = self.lance('etat', code=1)
        self.assertIn('OK     ressources', texte)
        self.assertIn('jeu : pas encore créée', texte)
        self.lance('creer', 'jeu', 'voix', '--appliquer')  # plus tard, le reste s'ajoute
        self.lance('sauvegardes', '--appliquer')
        self.assertEqual([t['id'] for t in self.etat()['travaux']], ['aelyra-ressources', 'aelyra-jeu'])

    def test_ne_touche_pas_a_la_machine_d_un_autre(self):
        self.lance('reglages', '--appliquer')
        e = etat_neuf()
        e['vms']['211'] = {'name': 'photos-famille', 'memory': '1024', '_etat': 'running', '_photos': []}
        self.ecrit(e)
        self.lance('creer', '--appliquer', code=2)
        for c in (['preparer', 'jeu'], ['avant', 'jeu'], ['essai-restauration', 'jeu'], ['connecter', 'jeu'], ['revenir', 'jeu', 'x']):
            self.assertIn('je n’y touche pas', self.lance(*c, '--appliquer', code=2))
        self.assertEqual(self.etat()['vms'], e['vms'])

    def test_adopter(self):
        """La machine de Micka garde son nom, ses étiquettes, son SSH et son pare-feu ; les autres machines ne bougent pas."""
        self.lance('reglages', '--appliquer')
        e = etat_neuf()
        self.ecrit(e)
        self.assertIn('Guest Agent', self.lance('adopter', 'ressources', '100', '--appliquer', code=2))
        e['vms']['100']['agent'] = '1'
        self.ecrit(e)
        rep = self.d / 'reponses.json'
        rep.write_text(json.dumps({'os-release': {'out-data': 'ID=ubuntu\nVERSION_ID="24.04"\n'}}).replace('24.04', '24'))
        self.assertIn('Debian 12', self.lance('adopter', 'ressources', '100', '--appliquer', code=2))
        rep.write_text(json.dumps({'os-release': {'out-data': 'ID=debian\nVERSION_ID="12"\n'}}))
        self.assertIn('Debian 13', self.lance('adopter', 'jeu', '100', '--appliquer', code=2))
        for c, attendu in ((['ressources', '777'], 'n’est pas une machine'), (['ressources', '105'], 'n’est pas une machine')):
            self.assertIn(attendu, self.lance('adopter', *c, '--appliquer', code=2))
        self.lance('adopter', 'ressources', '100')
        self.assertEqual(self.etat(), e)
        self.lance('adopter', 'ressources', '100', '--appliquer')
        vm = self.etat()['vms']['100']
        self.assertEqual((vm['name'], vm['tags']), ('perso', 'aelyra;aelyra-adoptee-ressources;maison'))
        self.appels()
        self.assertIn('son adresse se règle dedans', self.lance('adresse', 'ressources', '--appliquer', code=2))
        self.assertEqual(self.etat()['vms']['100'], vm)
        self.assertFalse([a for a in self.appels() if 'reboot' in a or a.startswith('qm set')])
        self.assertIn('SSH gardé', self.lance('preparer', 'ressources'))
        self.lance('preparer', 'ressources', '--appliquer')
        self.assertIn('--garder-ssh', (self.d / 'invites.txt').read_text())
        self.lance('creer', '--appliquer')
        self.assertEqual(set(self.etat()['vms']), {'100', '211', '212'})
        self.lance('parefeu', '--appliquer')
        self.assertFalse((self.racine / 'etc/pve/firewall/100.fw').exists())
        self.assertIn('déjà sa machine', self.lance('adopter', 'jeu', '100', '--appliquer', code=2))

    def test_image_alteree(self):
        self.lance('reglages', '--appliquer')
        self.image = b'image piegee'
        self.assertIn('empreinte différente', self.lance('creer', '--appliquer', code=2))
        self.assertEqual(set(self.etat()['vms']), {'100'})
        self.assertFalse(list(self.p.IMAGES.iterdir()))

    def test_reglages_refuses(self):
        bon = json.loads((PROXMOX / 'machines.exemple.json').read_text())
        self.p.controle_reglages(bon)
        for chemin, valeur in ((('stockage',), 'a;reboot'), (('pont',), '-x'), (('image',), 'http://cloud.debian.org/images/cloud/x.qcow2'),
                               (('image',), 'https://exemple.fr/x.qcow2'), (('machines', 'jeu', 'vmid'), 210), (('machines', 'jeu', 'vmid'), 12),
                               (('machines', 'jeu', 'ram_mo'), '4096'), (('machines', 'jeu', 'ip'), '192.0.2.4'), (('machines', 'jeu', 'ip'), '192.0.2.4/24'),
                               (('ram_libre_min_mo',), 0), (('reseau_local',), '0.0.0.0/0'), (('reseau_local',), '192.0.2.7/24'), (('reseau_local',), '8.8.8.0/24'),
                               (('reseau_local',), '10.0.0.0/8'), (('reseau_local',), 'fd00::/64'), (('reseau_local',), '192.0.2.0/24; reboot'), (('reseau_local',), 7), (('inconnu',), 1), (('machines', 'autre'), {})):
            r = json.loads(json.dumps(bon))
            cible = r
            for c in chemin[:-1]:
                cible = cible[c]
            cible[chemin[-1]] = valeur
            with self.subTest(chemin=chemin, valeur=valeur), self.assertRaises(self.p.Refus):
                self.p.controle_reglages(r)

    def test_parefeu(self):
        self.monte()
        grappe = self.racine / 'etc/pve/firewall/cluster.fw'
        self.appels()
        self.lance('parefeu', '--appliquer')
        appels = self.appels()
        self.assertTrue(any(a.startswith('systemd-run --on-active=180') for a in appels))
        self.assertIn('policy_in: ACCEPT', grappe.read_text())  # l'hyperviseur garde ses accès
        voix, jeu = ((self.racine / f'etc/pve/firewall/{v}.fw').read_text() for v in ('212', '211'))
        self.assertIn('IN ACCEPT -p udp -dport 7100 ', voix)
        self.assertIn('IN ACCEPT -source 192.0.2.212 -p tcp -dport 7102', jeu)
        for reseau in self.p.PRIVES[:3]:  # sans « reseau_local », un poste de la maison joint Tailscale en direct
            self.assertIn(f'IN ACCEPT -source {reseau} -p udp -dport 41641 ', jeu)
        self.assertNotIn('IN ACCEPT -p', jeu)  # rien d'ouvert à Internet pour le jeu
        for t in (voix, jeu):
            self.assertIn('policy_in: DROP', t)
            self.assertIn('layer2_protocols: ARP,IPv4\n', t)  # avec IPv6, Proxmox oublie la ligne
            regles = [l for l in t.splitlines() if l.startswith('OUT')]
            fin = len(self.p.PRIVES) + len(self.p.IPV6)
            self.assertTrue(all('DROP' in l or 'REJECT' in l for l in regles[-fin:]))
            self.assertTrue(all('-dest' in l for l in regles))  # une règle sans adresse vaudrait aussi pour l'IPv6
            self.assertFalse([l for l in regles if 'ACCEPT' in l and ':' in l])
            for reseau in ('fe80::/10', 'fc00::/7', '2000::/3', 'ff00::/8'):
                self.assertIn(f'OUT REJECT -dest {reseau} ', t)
        self.lance('parefeu', '--confirmer', '--appliquer')
        self.assertIn('systemctl stop aelyra-parefeu-retour.timer', self.appels())
        self.assertIn('déjà allumé', self.lance('parefeu', '--appliquer'))
        grappe.write_text('[OPTIONS]\nenable: 0\n[RULES]\nIN SSH(ACCEPT)\n')
        self.lance('parefeu', '--appliquer', code=2)
        self.assertIn('IN SSH', grappe.read_text())
        (self.racine / 'etc/pve/firewall/212.fw').write_text('[RULES]\nà moi\n')
        self.lance('parefeu', '--appliquer', code=2)
        self.assertIn('à moi', (self.racine / 'etc/pve/firewall/212.fw').read_text())

    def test_reseau_local(self):
        """Sans Tailscale : la bibliothèque s'ouvre à la maison, la surveillance passe entre nos machines, et rien d'autre."""
        self.monte()
        f = self.p.REGLAGES
        r = json.loads(f.read_text())
        del r['reseau_local']  # un fichier écrit avant cette clé reste lisible
        f.write_text(json.dumps(r))
        self.assertEqual(self.p.lire_reglages(f)['reseau_local'], '')
        f.write_text(json.dumps({**r, 'reseau_local': '192.0.2.0/24'}))
        self.lance('parefeu', '--appliquer')
        res, jeu, voix = ((self.racine / f'etc/pve/firewall/{v}.fw').read_text().splitlines() for v in ('210', '211', '212'))
        def entrees(t):
            return [l.removesuffix(' -log nolog') for l in t if l.startswith('IN ')]
        def voisines(t):
            return [l.removesuffix(' -log nolog') for l in t if l.startswith('OUT ACCEPT -dest 192.0.2.')]
        self.assertEqual(entrees(res), ['IN ACCEPT -source 192.0.2.0/24 -p tcp -dport 445'])
        self.assertEqual(voisines(res), [f'OUT ACCEPT -dest 192.0.2.{v} -p tcp -dport 9100' for v in (211, 212)])
        self.assertEqual(entrees(jeu), ['IN ACCEPT -source 192.0.2.212 -p tcp -dport 7102', 'IN ACCEPT -source 192.0.2.210 -p tcp -dport 9100'])
        self.assertEqual(entrees(voix), ['IN ACCEPT -p udp -dport 7100', 'IN ACCEPT -source 192.0.2.210 -p tcp -dport 9100'])
        for t in (jeu, voix):
            self.assertFalse([l for l in voisines(t) if '.210' in l])  # une machine exposée ne remonte pas vers la bibliothèque
        (self.d / 'invites.txt').unlink(missing_ok=True)
        self.lance('preparer', 'ressources', '--appliquer')
        lu = (self.d / 'invites.txt').read_text()
        for option in ('--reseau-local=192.0.2.0/24', '--voisin=jeu:192.0.2.211', '--voisin=voix:192.0.2.212'):
            self.assertIn(option, lu)
        self.assertIn('sans Tailscale', self.lance('connecter', 'ressources', code=2))
        for v, reste in (('211', '212'), ('212', '211')):  # l'une s'éteint : son passage se ferme, sans prendre l'adresse de l'autre
            e = self.etat()
            for x in ('211', '212'):
                e['vms'][x]['_etat'] = 'stopped' if x == v else 'running'
            self.ecrit(e)
            sortie = self.lance('preparer', 'ressources')
            self.assertIn('relancer « preparer ressources »', sortie)
            self.p.ecrire_parefeu(self.p.Hote(True), self.p.lire_reglages(f), 'ressources')
            self.assertEqual(voisines((self.racine / 'etc/pve/firewall/210.fw').read_text().splitlines()), [f'OUT ACCEPT -dest 192.0.2.{reste} -p tcp -dport 9100'])

    def test_parefeu_a_l_essai(self):
        self.monte()
        self.lance('parefeu', '--appliquer')
        self.assertIn('à l’essai', self.lance('parefeu', '--appliquer', code=2))
        e = self.etat()
        e['minuteur'] = False  # le minuteur a sonné
        self.ecrit(e)
        (self.racine / 'etc/pve/firewall/cluster.fw').unlink()
        self.assertIn('trop tard', self.lance('parefeu', '--confirmer', '--appliquer', code=2))

    def test_parefeu_voisine_eteinte(self):
        self.monte()
        self.lance('parefeu', '--appliquer')
        self.lance('parefeu', '--confirmer', '--appliquer')
        f = [self.racine / f'etc/pve/firewall/{v}.fw' for v in ('211', '212')]
        avant = [x.read_bytes() for x in f]
        for v in ('211', '212'):
            e = self.etat()
            e['vms'][v]['_etat'] = 'stopped'
            self.ecrit(e)
            self.assertIn('je garde le passage', self.lance('parefeu', '--appliquer'))
        self.assertEqual([x.read_bytes() for x in f], avant)

    def test_parefeu_ne_reveille_pas_les_autres(self):
        self.monte()
        autre = self.racine / 'etc/pve/firewall/100.fw'
        autre.write_text('[OPTIONS]\n\nenable: 1\npolicy_in: DROP\n')
        self.assertIn('100 (perso)', self.lance('parefeu', '--appliquer', code=2))
        self.assertFalse((self.racine / 'etc/pve/firewall/cluster.fw').exists())
        self.lance('parefeu', '--reveiller-les-autres', '--appliquer')
        self.assertTrue((self.racine / 'etc/pve/firewall/cluster.fw').exists())

    def test_sauvegardes(self):
        self.monte()
        self.lance('sauvegardes', '--appliquer')
        t = {x['id']: x for x in self.etat()['travaux']}
        self.assertEqual(set(t), {'aelyra-ressources', 'aelyra-jeu'})  # jamais la voix
        self.appels()
        self.lance('sauvegardes', '--appliquer')
        self.assertFalse([a for a in self.appels() if CHANGE.match(a)])
        e = self.etat()
        e['travaux'][0]['enabled'] = '0'
        self.ecrit(e)
        self.lance('sauvegardes', '--appliquer')
        self.assertEqual(self.etat()['travaux'][0]['enabled'], '1')

    def test_instantanes(self):
        self.monte()
        with mock.patch.object(self.p.time, 'strftime', side_effect=[f'2027010{i}-000000' for i in range(1, 7)]):
            for _ in range(5):
                self.lance('avant', 'jeu', '--appliquer')
        photos = self.etat()['vms']['211']['_photos']
        self.assertEqual(len(photos), 3)
        self.assertEqual(photos[-1], 'aelyra-main-20270105-000000')
        self.lance('revenir', 'jeu', 'inconnu', '--appliquer', code=2)
        self.lance('revenir', 'jeu', photos[0], '--appliquer')

    def test_instantanes_trop_vieux(self):
        """Les signalements des joueurs s'effacent après 30 jours : leurs instantanés aussi."""
        self.monte()
        self.lance('avant', 'jeu', '--appliquer')
        e = self.etat()
        vieux = e['vms']['211']['_photos'][0]
        e['prises'] = {vieux: time.time() - 31 * 86400}
        e['copies'] = [{'volid': 'x', 'vmid': v, 'ctime': time.time()} for v in (210, 211)]
        self.ecrit(e)
        self.assertIn('plus de 30 jours', self.lance('etat', code=1))
        with mock.patch.object(self.p.time, 'strftime', return_value='20270301-000000'):
            self.lance('avant', 'jeu', '--appliquer')
        self.assertEqual(self.etat()['vms']['211']['_photos'], ['aelyra-main-20270301-000000'])
        self.lance('etat')

    def test_aucune_machine_effacee_sans_le_dire(self):
        """Décision de Micka : éteindre et créer, oui ; supprimer, non."""
        self.lance('reglages', '--appliquer')
        (self.d / 'panne').write_text('^qm start 210$')
        self.lance('creer', '--appliquer', code=2)
        self.assertIn('--effacer-ebauche', self.lance('creer', '--appliquer', code=2))
        self.lance('creer', '--effacer-ebauche', '--appliquer')
        e = self.etat()
        e['copies'] = [{'volid': 'coffre:backup/b', 'vmid': 210, 'ctime': time.time()}]
        self.ecrit(e)
        self.appels()
        self.assertIn('éteinte et débranchée', self.lance('essai-restauration', 'ressources', '--appliquer'))
        copie = self.etat()['vms']['9900']
        self.assertEqual((copie['_etat'], copie['tags'], copie['onboot']), ('stopped', 'aelyra-essai', '0'))
        self.assertFalse([a for a in self.appels() if 'destroy' in a])
        self.assertIn('déjà là', self.lance('essai-restauration', 'ressources', '--appliquer', code=2))

    def test_essai_restauration_vide_ou_deux_cartes(self):
        self.monte()
        e = self.etat()
        e['vms']['210']['net1'] = 'virtio=AA:BB,bridge=vmbr1'
        e['copies'] = [{'volid': 'coffre:backup/b', 'vmid': 210, 'ctime': time.time()}]
        self.ecrit(e)
        (self.d / 'reponses.json').write_text(json.dumps({'^9900 .*--compte': {'out-data': '0\n'}, '^210 .*--compte': {'out-data': '12\n'}}))
        self.appels()
        self.assertIn('ne protège rien', self.lance('essai-restauration', 'ressources', '--effacer-copie', '--appliquer', code=2))
        appels = self.appels()
        pose = next(a for a in appels if 'link_down=1' in a)
        self.assertIn('--net1 virtio=AA:BB,bridge=vmbr1,link_down=1', pose)
        self.assertEqual(pose.count('link_down=1'), 2)
        self.assertNotIn('9900', self.etat()['vms'])

    def test_essai_restauration(self):
        self.monte()
        self.assertIn('aucune sauvegarde', self.lance('essai-restauration', 'ressources', '--appliquer', code=2))
        e = self.etat()
        e['copies'] = [{'volid': 'coffre:backup/a', 'vmid': 210, 'ctime': 1}, {'volid': 'coffre:backup/b', 'vmid': 210, 'ctime': time.time()}]
        self.ecrit(e)
        self.appels()
        self.assertIn('se restaure et démarre', self.lance('essai-restauration', 'ressources', '--effacer-copie', '--appliquer'))
        appels = self.appels()
        self.assertTrue(any(a.startswith('qmrestore coffre:backup/b 9900') for a in appels))
        debranche = next(i for i, a in enumerate(appels) if 'link_down=1' in a)
        self.assertLess(debranche, next(i for i, a in enumerate(appels) if a == 'qm start 9900'))
        self.assertEqual(self.etat()['vms'], e['vms'])
        (self.d / 'reponses.json').write_text(json.dumps({'^9900 .*controle': {'exitcode': 1, 'out-data': 'MAUVAIS'}}))
        self.assertIn('MAUVAIS', self.lance('essai-restauration', 'ressources', '--effacer-copie', '--appliquer', code=2))
        self.assertNotIn('9900', self.etat()['vms'])

    def livraison(self, role, contrat='a' * 64):
        chemin = self.d / f'{role}.tgz'
        with tarfile.open(chemin, 'w:gz') as t:
            for nom, donnees in (('./livraison.json', json.dumps({'role': role, 'commit': 'c' * 40, 'contrat': contrat}).encode()), ('./gros', os.urandom(3 << 20))):
                i = tarfile.TarInfo(nom)
                i.size = len(donnees)
                t.addfile(i, io.BytesIO(donnees))
        return chemin

    def test_livraison(self):
        self.monte()
        jeu, voix = self.livraison('jeu'), self.livraison('voix')
        reponses = {'^212 .*--version': {'out-data': json.dumps({'contrat': 'b' * 64})}, '--version': {'out-data': '{}'}}
        (self.d / 'reponses.json').write_text(json.dumps(reponses))
        self.assertIn('même contrat', self.lance('livrer', '--jeu', str(jeu), '--appliquer', code=2))
        self.lance('livrer', '--jeu', str(voix), '--appliquer', code=2)
        (self.d / 'reponses.json').write_text(json.dumps({'--version': {'out-data': '{}'}}))
        self.assertIn('ATTENTION : voix ne répond pas', self.lance('livrer', '--jeu', str(jeu)))
        (self.d / 'reponses.json').write_text(json.dumps(reponses))
        for i, donnees in enumerate((jeu.read_bytes()[:100000], b'', b'pas une archive', bytes([31, 139, 8, 0]) + os.urandom(500))):
            (self.d / 'abimee').write_bytes(donnees)
            with self.subTest(i=i):
                self.assertIn('Refus', self.lance('livrer', '--jeu', str(self.d / 'abimee'), '--appliquer', code=2))
        self.lance('livrer', '--jeu', str(jeu), '--voix', str(voix), '--appliquer')
        envois = [json.loads(l) for l in (self.d / 'invites.txt').read_text().splitlines()]
        self.assertEqual(sum(n for v, c, n in envois if v == '211'), jeu.stat().st_size)
        self.assertTrue(self.etat()['vms']['211']['_photos'])

    def test_jeu_et_voix_reculent_ensemble(self):
        self.monte()
        jeu, voix = self.livraison('jeu'), self.livraison('voix')
        meme = hashlib.sha256(jeu.read_bytes()).hexdigest()[:16]
        for avant, attendu in (('1' * 16, [['211', '1' * 16]]), (meme, []), (None, [])):  # autre version, déjà celle-ci, première livraison
            with self.subTest(avant=avant):
                version = json.dumps({'contrat': 'a' * 64, 'dossier': avant} if avant else {})
                (self.d / 'reponses.json').write_text(json.dumps({'^212 .*suivi': {'out-data': '1\nne répond pas'}, '--version': {'out-data': version}}))
                (self.d / 'invites.txt').write_text('')
                self.assertIn('ne répond pas', self.lance('livrer', '--jeu', str(jeu), '--voix', str(voix), '--appliquer', code=2))
                lignes = [json.loads(l) for l in (self.d / 'invites.txt').read_text().splitlines()]
                self.assertEqual([[v, c[-1]] for v, c, n in lignes if '--retour' in c], attendu)

    def test_travail_long(self):
        """L'agent qui redémarre n'est pas un échec ; une machine qui redémarre en est un."""
        self.monte()
        h, vus = self.p.Hote(appliquer=True), []
        reponses = iter(['', 'en-cours\n', self.p.Refus('PID absent'), 'en-cours\n', '0\nfini'])
        def dans(*a, **k):
            vus.append(a)
            r = next(reponses)
            if isinstance(r, Exception):
                raise r
            return r
        with mock.patch.object(self.p, 'dans', dans):
            self.assertEqual(self.p.dans_long(h, 211, 'essai', 'x'), 'fini')
            reponses = iter(['deja\n', '3\ncassé'])
            with self.assertRaisesRegex(self.p.Refus, 'cassé'):
                self.p.dans_long(h, 211, 'essai', 'x')
            reponses = iter(['autre\n'])
            with self.assertRaisesRegex(self.p.Refus, 'un autre travail'):
                self.p.dans_long(h, 211, 'essai', 'y')
            reponses = iter(['', 'perdu\n'])
            with self.assertRaisesRegex(self.p.Refus, 'sans danger'):
                self.p.dans_long(h, 211, 'essai', 'x')

    def test_cle_de_la_voix_jamais_affichee(self):
        self.monte()
        secret = '5ec7e7' * 10
        (self.d / 'reponses.json').write_text(json.dumps({'cat .*voice-voix.key$': {'out-data': secret}, 'cat .*ca.pem$': {'out-data': 'CA'}}))
        texte = self.lance('relier-voix', 'voix.exemple.fr', '--appliquer')
        self.assertNotIn(secret, texte + ''.join(self.appels()))
        self.assertFalse([f for f in self.racine.rglob('*') if f.is_file() and secret.encode() in f.read_bytes()])
        self.lance('relier-voix', 'x; reboot', '--appliquer', code=2)

    def test_mot_de_passe_nulle_part(self):
        self.monte()
        secret = 'quatre mots au hasard'
        for reponses, code in (([secret, secret], 0), (['court'], 2), ([secret, secret + 'x'], 2)):
            with mock.patch.object(self.p.getpass, 'getpass', side_effect=reponses):
                self.assertNotIn(secret, self.lance('mot-de-passe', '--appliquer', code=code) + ''.join(self.appels()))
        envois = [json.loads(l) for l in (self.d / 'invites.txt').read_text().splitlines()]
        self.assertEqual([n for v, c, n in envois if c[0] == 'smbpasswd'], [2 * len(secret) + 2])

    def test_erreur_dans_la_machine(self):
        self.monte()
        (self.d / 'reponses.json').write_text(json.dumps({'suivi /run/aelyra/preparer': {'out-data': '1\nplus de place'}}))
        self.assertIn('plus de place', self.lance('preparer', 'jeu', '--appliquer', code=2))

    def test_box_sans_adresse(self):
        # Vu sur le vrai serveur : la machine s'installe par l'IPv6, puis le pare-feu la coupe de tout.
        self.lance('reglages', '--appliquer')
        (self.d / 'sans-dhcp').touch()
        self.assertIn('pas d’adresse IPv4', self.lance('creer', 'jeu', '--appliquer', code=2))
        self.assertEqual(self.etat()['vms']['211']['tags'], 'aelyra')  # créée pour de bon : il ne manque que l'adresse
        self.assertRegex(self.lance('etat', code=1), 'ERREUR jeu .*pas d’adresse IPv4')
        f = next((self.racine / 'etc/aelyra-proxmox').glob('*.json'))
        r = json.loads(f.read_text())
        r['passerelle'], r['machines']['jeu']['ip'] = '192.0.2.1', '192.0.2.50/24'
        f.write_text(json.dumps(r))
        photo = self.etat()
        self.lance('adresse', 'jeu')
        self.assertEqual(self.etat(), photo)
        self.appels()
        self.lance('adresse', 'jeu', '--appliquer')
        self.assertEqual(self.etat()['vms']['211']['ipconfig0'], 'ip=192.0.2.50/24,gw=192.0.2.1')
        self.assertTrue(any(a.startswith('qm reboot 211') for a in self.appels()))
        photo = self.etat()
        self.assertIn('déjà', self.lance('adresse', 'jeu', '--appliquer'))
        self.assertFalse([a for a in self.appels() if CHANGE.match(a) or 'reboot' in a])  # pas de redémarrage pour rien
        self.assertEqual(self.etat(), photo)

    def test_adresse_attend_la_machine(self):
        """Redémarrée mais muette ou sans IPv4 : l'outil le dit, au lieu d'annoncer qu'elle est reliée."""
        self.monte()
        r = json.loads(self.p.REGLAGES.read_text())
        r['passerelle'], r['machines']['jeu']['ip'] = '192.0.2.1', '192.0.2.50/24'
        self.p.REGLAGES.write_text(json.dumps(r))
        for fonction in ('attend_agent', 'attend_adresse'):
            e = self.etat()
            e['vms']['211']['ipconfig0'] = 'ip=dhcp'
            self.ecrit(e)
            def muette(*a, **k):
                raise self.p.Refus('ne répond pas')
            with self.subTest(fonction), mock.patch.object(self.p, fonction, muette):
                sortie = self.lance('adresse', 'jeu', '--appliquer', code=2)
                self.assertIn('ne répond pas', sortie)
                self.assertNotIn('reliée', sortie)

    def test_etat(self):
        self.monte()
        self.assertIn('aucune', self.lance('etat', code=1))
        e = self.etat()
        e['copies'] = [{'volid': 'x', 'vmid': v, 'ctime': time.time()} for v in (210, 211)]
        self.ecrit(e)
        self.lance('etat')

    def test_refuse_hors_proxmox(self):
        (self.racine / 'etc/pve').rmdir()
        self.assertIn('pas un serveur Proxmox', self.lance('creer', '--appliquer', code=2))


class Fichiers(unittest.TestCase):
    def test_rien_de_prive(self):
        """Ni clé, ni adresse de la maison, ni jeton dans ce dossier public."""
        permises = {'10.0.0.0', '172.16.0.0', '192.168.0.0', '169.254.0.0', '100.64.0.0', '127.0.0.1', '0.0.0.0', '10.0.0.12', '8.8.8.0'}
        for f in PROXMOX.rglob('*'):
            if f.is_file() and '__pycache__' not in f.parts and f != Path(__file__):
                t = f.read_text('utf-8')
                with self.subTest(f=f.name):
                    self.assertNotRegex(t, r'-----BEGIN|tskey-|ghp_|(?i:password\s*=\s*\S)')
                    ips = set(re.findall(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', t))
                    self.assertFalse({i for i in ips if not i.startswith('192.0.2.')} - permises)

    def test_scripts(self):
        for f in [*PROXMOX.glob('*.sh'), *PROXMOX.glob('invites/*.sh'), *PROXMOX.glob('invites/roles/*.sh'), PROXMOX / 'invites/aelyra-tailscale', PROXMOX / 'invites/aelyra-cles-jeu']:
            subprocess.run(['bash', '-n', f], check=True)
        for f in PROXMOX.rglob('*'):
            if f.is_file() and f.read_bytes().startswith(b'#!') and f.suffix != '.nft':
                self.assertTrue(f.stat().st_mode & stat.S_IXUSR, f.name)

    def simule(self, role, *options, code=0):
        r = subprocess.run(['bash', '-x', PROXMOX / 'invites/preparer.sh', role, *options], capture_output=True, text=True, env={**os.environ, 'AELYRA_SIMULATION': '1'})
        self.assertEqual(r.returncode, code, r.stderr[-800:])
        return r.stdout, r.stderr

    def test_invite_reseau_local(self):
        """Ce que la machine écrirait : on relit le vrai texte des fichiers dans la trace du script."""
        maison = '--reseau-local=192.0.2.0/24'
        dit, res = self.simule('ressources', maison, '--voisin=jeu:192.0.2.11')
        regles = re.search(r'table inet aelyra.*?\n  \}\n\}', res, re.S)[0]
        self.assertIn('ip saddr 192.0.2.0/24 tcp dport 445 accept', regles)
        self.assertNotIn('tailscale0', regles)
        self.assertNotIn('41641', regles)
        self.assertNotIn('install -yq --no-install-recommends tailscale', dit)
        cibles = res[res.index('scrape_configs'):]
        self.assertIn("'192.0.2.11:9100'", cibles)
        self.assertNotIn("['aelyra-voix:9100']", cibles)
        _, jeu = self.simule('jeu', maison, '--voisin=ressources:192.0.2.10')
        self.assertIn('ip saddr 192.0.2.10 tcp dport 9100 accept', jeu)
        self.assertNotIn('dport 445 accept', jeu)
        dit, avant = self.simule('ressources')
        self.assertIn('iifname "tailscale0" tcp dport { 443, 445 } accept', avant)
        self.assertIn('no-install-recommends tailscale', dit)
        for faux in ('--reseau-local=0.0.0.0/0', '--reseau-local=10.0.0.0/8', '--reseau-local=', '--voisin=jeu:x;y', '--voisin=box:192.0.2.1'):
            with self.subTest(faux):
                self.simule('ressources', faux, code=2)

    def test_ports_accordes(self):
        """Le même port des deux côtés : pare-feu de Proxmox, pare-feu de la machine, réglages, contrôles."""
        p = charge(PROXMOX / 'aelyra_proxmox.py', 'p2')
        for role, ports in p.PORTS_JOUEURS.items():
            t = (PROXMOX / f'invites/parefeu/{role}.nft').read_text()
            ouverts = {(m[0], int(m[1])) for m in re.findall(r'^\s+(udp|tcp) dport (\d+) accept', t, re.M)}
            self.assertEqual(ouverts, set(ports))
        self.assertIn(f'tcp dport {p.PORT_SERVICES}', (PROXMOX / 'invites/parefeu/jeu.nft').read_text())
        self.assertIn(f'"0.0.0.0:{p.PORT_SERVICES}"', (PROXMOX / 'invites/roles/jeu.sh').read_text())
        self.assertIn(str(p.TAILSCALE), (PROXMOX / 'invites/parefeu/debut.nft').read_text())

    def test_paquet_stable_et_leger(self):
        p = charge(PROXMOX / 'aelyra_proxmox.py', 'p3')
        self.assertEqual(p.paquet(), p.paquet())
        self.assertLess(len(p.paquet()), p.MAX_STDIN)


class Invite(unittest.TestCase):
    """Les scripts posés dans les machines, tels quels, avec seulement leurs chemins remplacés."""
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)
        (self.d / 'bin').mkdir()
        self.env = {**os.environ, 'PATH': f'{self.d}/bin:{os.environ["PATH"]}', 'AELYRA_BASE': str(self.d / 'base'), 'AELYRA_DELAI': '4'}

    def programme(self, nom, texte):
        (self.d / 'bin' / nom).write_text(texte)
        (self.d / 'bin' / nom).chmod(0o755)

    def livreur(self):
        d, tourne = self.d, self.d / 'tourne'
        class Sante(http.server.BaseHTTPRequestHandler):
            def do_GET(s):
                t = tourne.read_text() if tourne.exists() else ''
                s.send_response(200)
                s.end_headers()
                s.wfile.write(b'aelyra_awake 1\naelyra_ledger_up 1\n' if t and not t.startswith('bad') else b'aelyra_awake 0\n')
            def log_message(s, *a):
                pass
        serveur = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Sante)
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        self.addCleanup(serveur.server_close)
        self.addCleanup(serveur.shutdown)
        (d / 'role').write_text('jeu')
        texte = (PROXMOX / 'invites/aelyra-livrer').read_text().replace("'/etc/aelyra/role'", repr(str(d / 'role')))
        # Hors root, les fichiers sont déjà au bon compte.
        (d / 'livrer').write_text(texte.replace('127.0.0.1:7103', f'127.0.0.1:{serveur.server_port}').replace('os.chown(', '(lambda *a, **k: None)('))
        self.programme('journalctl', '#!/bin/sh\n')
        self.programme('systemctl', f"""#!{sys.executable}
import json, sys
from pathlib import Path
d = Path({str(d)!r})
if sys.argv[1] == 'restart': (d / 'tourne').write_text(json.loads((d / 'base/jeu/actuel/livraison.json').read_text())['commit'])
if sys.argv[1] == 'disable': (d / 'tourne').write_text('')
sys.exit(sys.argv[1] == 'is-failed')
""")

    def version(self, commit):
        a = self.d / f'{commit[:4]}.tgz'
        with tarfile.open(a, 'w:gz') as t:
            b = json.dumps({'role': 'jeu', 'commit': commit, 'contrat': 'a' * 64}).encode()
            i = tarfile.TarInfo('./livraison.json')
            i.size = len(b)
            t.addfile(i, io.BytesIO(b))
        return str(a), hashlib.sha256(a.read_bytes()).hexdigest()

    def livre(self, *a, coupe=False):
        p = subprocess.Popen([sys.executable, str(self.d / 'livrer'), *a], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if coupe:
            fin = time.monotonic() + 10
            while not (self.d / 'tourne').read_text().startswith('bad') and time.monotonic() < fin:
                time.sleep(.05)
            p.kill()
        texte = p.communicate()[0]
        return p.returncode, texte, (self.d / 'tourne').read_text()[:4]

    def test_livraison_coupee(self):
        self.livreur()
        bon, mauvais = self.version('900d' + '0' * 36), self.version('bad0' + '0' * 36)
        self.assertEqual(self.livre(*bon)[::2], (0, '900d'))
        self.assertEqual(self.livre(*mauvais, coupe=True)[2], 'bad0')
        code, texte, tourne = self.livre(*mauvais)  # relancer la même commande
        self.assertEqual((code, tourne), (1, '900d'), texte)
        self.livre(*mauvais, coupe=True)
        self.assertEqual(self.livre('--retour')[::2], (0, '900d'))
        self.assertFalse((self.d / 'base/jeu/essai-depuis').is_symlink())

    def test_retour_vers_une_version_precise(self):
        self.livreur()
        v = [self.version(c * 40) for c in 'abc']
        for x in v:
            self.assertEqual(self.livre(*x)[0], 0)
        self.assertEqual(json.loads(self.livre('--version')[1])['dossier'], v[2][1][:16])
        self.assertEqual(self.livre('--retour', v[0][1][:16])[::2], (0, 'aaaa'))
        self.assertIn('plus sur le disque', self.livre('--retour', '0' * 16)[1])

    def controle(self, *a, fstab='', role='ressources'):
        (self.d / 'srv').mkdir(exist_ok=True)
        (self.d / 'role').write_text(role)
        (self.d / 'fstab').write_text(fstab)
        t = (PROXMOX / 'invites/aelyra-controle').read_text()
        for de, vers in (('/etc/aelyra/role', 'role'), ('/srv/aelyra-assets', 'srv'), ('/etc/fstab', 'fstab')):
            self.assertIn(repr(de), t)
            t = t.replace(repr(de), repr(str(self.d / vers)))
        (self.d / 'controle').write_text(t)
        r = subprocess.run([sys.executable, str(self.d / 'controle'), role, *a], capture_output=True, text=True, env=self.env)
        return r.returncode, r.stdout

    def test_disque_de_la_bibliotheque_absent(self):
        monte = 'LABEL=aelyra-donnees /srv/aelyra-assets ext4 defaults,nofail 0 2\n'
        texte = self.controle('--restauration', fstab=monte)[1]
        self.assertRegex(texte, 'MAUVAIS +le disque de la bibliothèque')
        self.assertRegex(self.controle('--restauration')[1], 'bon +bibliothèque')
        (self.d / 'srv/a').write_text('x')
        self.assertEqual(self.controle('--compte'), (0, '1\n'))
        self.assertEqual(self.controle('--compte', fstab=monte), (0, '0\n'))

    def test_disque_illisible_jamais_formate(self):
        """Une erreur de lecture n'est pas un disque vide."""
        (self.d / 'disque').write_text('')
        role = re.sub(r'(?m)^DISQUE=.*', f'DISQUE={self.d}/disque', (PROXMOX / 'invites/roles/ressources.sh').read_text(), count=1)
        (self.d / 'role.sh').write_text(role)
        essai = """set -euo pipefail
APPLIQUER=true; ICI=/nulle/part; etape() { :; }; ecrire() { cat > /dev/null; }; poser() { :; }
faire() { if [[ $1 == mkfs.ext4 ]]; then echo FORMATE; exit 0; fi; }
. "$1"
"""
        for programme, formate in (('#!/bin/sh\nexit 1\n', False), ('#!/bin/sh\necho 0x438 ext4\n', False), ('#!/bin/sh\n', True)):
            self.programme('wipefs', programme)
            r = subprocess.run(['bash', '-c', essai, 'essai', str(self.d / 'role.sh')], capture_output=True, text=True, env=self.env)
            with self.subTest(programme=programme):
                self.assertEqual('FORMATE' in r.stdout, formate)
                self.assertEqual(r.returncode == 0, formate)

    def test_relancer_ne_coupe_pas_les_joueurs(self):
        """Le Royaume et la voix exigent le pare-feu : le redémarrer les redémarrerait."""
        t = (PROXMOX / 'invites/preparer.sh').read_text()
        self.assertIn('systemctl reload-or-restart aelyra-parefeu.service', t)
        self.assertNotIn('systemctl restart aelyra-parefeu', t)
        self.assertIn('ExecReload=', (PROXMOX / 'invites/systemd/aelyra-parefeu.service').read_text())


class Page(unittest.TestCase):
    def test_page(self):
        m = charge(PROXMOX / 'surveillance/etat.py', 'etat_page')
        def demande(chemin, **p):
            if chemin == 'alerts':
                return {'alerts': [{'state': 'firing', 'annotations': {'phrase': 'Panne <b>'}}, {'state': 'pending', 'annotations': {'phrase': 'attente'}}]}
            return {'result': [{'metric': {'machine': 'jeu'}, 'value': [0, '1']}]}
        with mock.patch.object(m, 'demande', demande):
            t = m.page()
        self.assertIn('1 point à regarder', t)
        self.assertIn('Panne &lt;b&gt;', t)
        self.assertNotIn('attente', t)
        with mock.patch.object(m, 'demande', side_effect=OSError):
            self.assertIn('surveillance elle-même', m.page())


if __name__ == '__main__':
    unittest.main()
