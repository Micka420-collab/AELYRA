# AELYRA sur Proxmox

Trois machines virtuelles Debian 13 (12 suffit pour une machine de ressources adoptée), séparées, créées et entretenues depuis la console de l'hyperviseur par un seul outil. Le guide pas à pas pour Micka est à part ; ce fichier s'adresse à qui relit ou modifie l'outil.

| Machine | Rôle | Proposé | Vu des joueurs |
|---|---|---|---|
| `aelyra-ressources` | bibliothèque de ressources, surveillance | 2 cœurs, 2 Go, 16 Go + 100 Go de données | rien |
| `aelyra-jeu` | le Royaume et le grand livre | 4 cœurs, 4 Go, 24 Go | rien pour l'instant |
| `aelyra-voix` | relais vocal | 2 cœurs, 1 Go, 12 Go | UDP 7100 |

Ces tailles sont des propositions, pas des mesures avec des joueurs. `reglages` les réduit si le serveur est petit et refuse de prendre la mémoire dont l'hyperviseur a besoin.

## Commandes

Sans `--appliquer`, une commande montre ce qu'elle ferait et ne change rien. Relancer une commande est sans danger.

```sh
./aelyra_proxmox.py releve                              # version, processeur, mémoire, disques ; aucune adresse ni nom de machine
./aelyra_proxmox.py reglages --appliquer                # écrit /etc/aelyra-proxmox/machines.json, hors du dépôt
./aelyra_proxmox.py creer [ressources jeu voix] --appliquer
./aelyra_proxmox.py adopter ressources VMID --appliquer # à la place de creer, pour une Debian déjà là
./aelyra_proxmox.py preparer ressources --appliquer
./aelyra_proxmox.py connecter ressources --appliquer    # donne un lien Tailscale à ouvrir ; relancer après l'avoir accepté
./aelyra_proxmox.py mot-de-passe --appliquer            # choisi et tapé par Micka, dans la console de Proxmox
./aelyra_proxmox.py parefeu --appliquer                 # puis, avant trois minutes : parefeu --confirmer --appliquer
./aelyra_proxmox.py sauvegardes --appliquer
./aelyra_proxmox.py essai-restauration ressources --appliquer
./aelyra_proxmox.py avant jeu --appliquer               # instantané ; revenir jeu [NOM] --appliquer pour y retourner
./aelyra_proxmox.py etat
```

Livrer une version du serveur, depuis un commit propre :

```sh
./fabriquer-livraison.sh jeu DOSSIER                    # sur le poste de construction
./aelyra_proxmox.py livrer --jeu ARCHIVE --appliquer    # sur l'hyperviseur ; --voix ARCHIVE pour livrer les deux ensemble
```

Une version qui ne répond pas est remplacée d'elle-même par la précédente. Jeu et voix partagent `server/contract.json` : l'outil refuse d'en livrer un seul si leurs contrats diffèrent, et les fait reculer ensemble. Pour revenir plus tard à la version d'avant sans toucher au reste : `qm guest exec 211 -- /usr/local/sbin/aelyra-livrer --retour`.

`relier-voix ADRESSE_PUBLIQUE` donne sa clé au relais et ouvre le passage entre les deux machines. Leurs adresses internes doivent rester fixes : les réserver dans la box, ou les écrire dans `machines.json`. Sinon, relancer cette commande.

## Sans Tailscale, depuis la maison

Avec `"reseau_local": "192.0.2.0/24"` (le réseau de la maison) dans `machines.json`, rien ne passe par Tailscale et `connecter` ne sert plus. Relancer `preparer` sur chaque machine, puis `parefeu`.

- La bibliothèque s'ouvre à ce seul réseau, sur `\\ADRESSE\aelyra-assets`, avec le compte `aelyra-publication` et son mot de passe. SMB3 chiffré reste obligatoire, et quatre barrages vérifient l'origine : Proxmox, la machine, systemd et Samba.
- La page de surveillance se lit sur `\\ADRESSE\aelyra-etat\\index.html`.
- La machine des ressources lit les mesures des autres sur le port 9100. Les autres ne peuvent rien lui demander.
- Hors de la maison, rien ne répond : c'est voulu. Ne pas rediriger ces ports sur la box.

## Ce qui protège

- L'outil ne touche qu'aux machines qui portent son étiquette. Une création interrompue garde l'étiquette `aelyra-en-cours`.
- Aucune machine n'est supprimée sans une option qui le dit : `creer --effacer-ebauche`, `essai-restauration --effacer-copie`.
- L'image Debian et la clé des paquets Tailscale sont comparées à leurs empreintes publiées.
- Aucun port d'administration n'est ouvert : l'hyperviseur parle aux machines par l'agent QEMU. SSH ne répond que par Tailscale, et la politique fournie le ferme. Sans Tailscale, SSH ne répond pas du tout.
- Deux pare-feu, un dans chaque machine et un devant elle. Une machine compromise n'atteint ni la maison, ni l'hyperviseur, sauf pour les noms et l'heure. Elles vivent en IPv4 : aucune trame IPv6 n'en sort, car Proxmox 9.2 ne sait pas nommer l'IPv6 dans la liste des trames permises.
- Le pare-feu général laisse les accès de l'hyperviseur ouverts et s'éteint seul après trois minutes sans confirmation. S'il devait réveiller les règles d'une autre machine, l'outil la nomme et refuse, sauf avec `--reveiller-les-autres`.
- Les clés naissent dans la machine qui s'en sert. Aucune n'est affichée, écrite sur l'hyperviseur ou présente ici.
- La voix n'est ni sauvegardée, ni photographiée avec sa mémoire.
- **Aucun joueur n'est sauvegardé.** Le Royaume garde de quoi redémarrer et les signalements ; il n'y a pas de base de données. Aucun instantané du jeu ne dépasse 30 jours, comme les signalements.

## Surveillance

Chaque machine contrôle ses services, son disque et son pare-feu toutes les minutes. Prometheus, dans la machine des ressources, relit ces points, par Tailscale ou par le réseau de la maison, et `surveillance/alertes.yml` les traduit en phrases. La page `https://aelyra-ressources.<réseau>.ts.net/etat/` les affiche. Personne n'est prévenu par message : il faut l'ouvrir, ou lancer `etat`.

## Ce qui a été essayé, et ce qui ne l'a pas été

`python -m unittest discover -s deploy/proxmox/tests` fait tourner l'outil contre un faux Proxmox qui refuse toute option inconnue, coupe chaque commande de la création une fois, puis relance.

Le 30 décembre 2026, l'outil a aussi piloté de vraies machines QEMU par leur agent, sous **Ubuntu 24.04** : création, installation, seconde installation, livraison du vrai serveur (commit `3c0f8fa6d24b`, encore hors de `main`), version défectueuse avec retour automatique, archive abîmée, coupure brutale puis redémarrage. La machine de la voix a été installée et reliée au jeu, sans son programme. Pour refaire l'essai, donner à `tests/faux_pve.py` un dossier `FAUX_VM` contenant `racine.img`, `vmlinuz` et `initrd`, avec `AELYRA_ESSAI=1` dans la machine.

Le 2 janvier 2027, sur un vrai Proxmox 9.2, avec Debian 13 : création et installation des machines des ressources et du jeu, sauvegarde, restauration d'une copie qui démarre (bibliothèque encore vide), pare-feu allumé puis confirmé. Depuis chaque machine, l'hyperviseur, la box et un autre serveur de la maison ne répondent plus, et Internet répond. Deux défauts trouvés ce jour-là ont leur essai : une box qui ne donne pas d'adresse IPv4, et l'option de trames que Proxmox refusait.

Pas encore essayé : une trame marquée VLAN 0 envoyée depuis une de ces machines, la connexion Tailscale, une livraison du jeu sur ce serveur, la machine de la voix, des joueurs.

Si la box ne donne pas d'adresse, écrire `ip` et `passerelle` dans `machines.json`, puis `adresse ROLE --appliquer`. Prendre une adresse libre, hors de la plage que la box distribue.
