# Serveur : construire, lancer, essayer, exploiter

Ce qu'il fait, ce qu'il promet et ce qu'il ne sait pas encore faire : [docs/production/SERVEUR.md](../docs/production/SERVEUR.md).

| Dossier | Contenu |
|---|---|
| `contract.json` | Tous les messages, une seule fois. `wire.py` le lit ; `contract.py` en tire le Rust (`crates/wire`), le C++ (`native/net/contract.h`) et les messages témoins (`tests/net/witness.txt`) |
| `crates/realm` | Les règles du Royaume, sans réseau ni horloge : une heure et un événement entrent, des actions sortent |
| `crates/realmd` | Le programme : connexions, TLS, passeports, débits, disque, mesures |
| `crates/link` | Les liens C++ (`native/net`) appelés depuis Rust, pour que les essais jouent le vrai code |
| `crates/bots` | Les joueurs simulés |
| `crates/storm` | Le simulateur de pannes : des mondes entiers, en accéléré |
| `ledger` | Le grand livre : les règles de `tools/`, appelées telles quelles |
| `parcel.py`, `licences.py` | Ce que le paquet livré emporte, et les licences des bibliothèques ([LICENCES.md](LICENCES.md)) |

## Construire et essayer

Rust 1.89 ou plus récent (les essais et GitHub emploient 1.100.1), un compilateur C, g++ 13, clang 18, Python 3.12. Aucun paquet Python.

```bash
make -C native/host -j4                                   # le serveur de zone d'essai, sans Unreal
make -C native/net -j4 check                              # les deux liens C++ et le contrat
cd server && cargo build -p aelyra-realmd -p aelyra-bots
cargo test --workspace --exclude aelyra-storm             # le Royaume et ses portes
cargo test --release -p aelyra-storm                      # le simulateur de pannes
cd .. && python3 -m server.contract --check               # le contrat et ce qui en est tiré vont ensemble
python3 -m unittest discover -s tests/server -t .         # le grand livre, puis la partie entière avec les vrais programmes
python3 -m tests.server.chaos 7 20000                     # 20 000 demandes au hasard, graine 7
server/target/release/aelyra-storm 1 200 60               # 200 mondes à partir de la graine 1, pendant 60 secondes au plus
server/target/release/aelyra-storm rejouer 1234           # une graine, à l'identique
python3 -m tests.server.load mixte --players 200 --zones 2 --seconds 60 --brief     # la charge ; programmes de target/release avec AELYRA_BIN
```

`AELYRA_BIN` et `AELYRA_ZONE` désignent d'autres programmes que ceux de `server/target/debug` et `native/host/build`. `AELYRA_KEEP=1` garde les journaux d'un essai.

**Changer un message** : modifier `contract.json`, lancer `python3 -m server.contract`, corriger ce que les compilateurs refusent. Le numéro du contrat est l'empreinte de son contenu : deux programmes qui n'ont pas le même se refusent poliment à la connexion, au lieu de mal se comprendre. Le Royaume, le grand livre, la voix, les serveurs de zone et le jeu se livrent donc ensemble.

**Brancher une règle de plus** : une commande de `tools/estate/game.py` est connue du grand livre dès qu'elle est dans sa table ; une lecture pour l'écran s'ajoute dans `ledger/screens.py` ; un fait que constate un serveur de zone s'ajoute dans `FACTS` (`ledger/books.py`). Si elle dépend d'un lieu, l'ajouter aussi à `attested` dans `design/data/network.json` : seul un serveur de zone pourra alors la demander.

## Lancer

```bash
aelyra-realmd cle keys/ledger-livre.key                   # une clé par service : ledger-…, zone-…, voice-…
aelyra-realmd emetteur essai.key passeports.pub           # la paire de clés des passeports
aelyra-realmd passeport essai.key compte-1 12             # un passeport d'essai, valable 12 heures
aelyra-realmd royaume.json
python3 -s -m server.ledger livre.json
```

`royaume.json` : `design` (le dossier `design/data`), `data`, `keys`, `passports`, `players` et `services` (`address`, `cert`, `key`), `admin`. Sans certificat, une porte n'accepte que la machine elle-même. `livre.json` : `realm`, `id`, `keys`, `design`, `name` et `ca` pour vérifier le certificat du Royaume, `words` : un fichier facultatif de mots refusés dans les noms, un par ligne, à garder **hors du dépôt**.

L'ordre de démarrage est indifférent. `SIGTERM` arrête proprement. Les réglages du jeu en ligne sont dans `design/data/network.json` : régions, portes, débits, durées.

## Livrer

`deploy/proxmox/fabriquer-livraison.sh jeu DOSSIER` fabrique l'archive à partir d'un commit propre. Le grand livre dit lui-même de quelles règles il a besoin (`python3 -m server.parcel`) : rien à tenir à la main. La suite est dans [deploy/proxmox/README.md](../deploy/proxmox/README.md).

`tests/server/install.py` joue toute la vie de ce paquet sur un vrai systemd. Il écrit dans `/etc` et `/opt` : seulement sur une machine jetable. Le 2 janvier 2027, hors ligne, sur Ubuntu 24.04 et 4 processeurs virtuels, avec 40 joueurs simulés :

| Étape | Résultat |
|---|---|
| Première livraison | en service en 3,3 s |
| Mise à jour pendant la partie | 3,3 s, tous les joueurs de retour avant la fin du contrôle de santé |
| Version à qui il manque un dossier de règles | refusée en 26 s, l'ancienne remise en place toute seule |
| Royaume tué net, puis grand livre tué net | de retour en 4,4 s et 2,5 s |
| Arrêt propre | 0,3 s |
| Promesses rompues pendant tout l'essai | aucune |

## Exploiter

**Les portes.** 7101 : les joueurs. 7102 : les services, réseau interne seulement. 7103 : l'équipe, sur la machine elle-même, le programme refuse toute autre adresse.

| Demande sur 7103 | Effet |
|---|---|
| `GET /sante` | 200 quand des joueurs peuvent entrer, sinon 503 et la raison en une phrase |
| `GET /mesures` | Mesures pour Prometheus |
| `POST /annonce {"text"}` | Une phrase montrée à tout le monde |
| `POST /vidage {"zone", "on"}` | Vide un serveur de zone avant de l'arrêter : plus personne n'y entre |
| `POST /expulsion {"who", "hours"}` | `who` : un personnage, ou `@compte`. Répond quand la décision est sur le disque |
| `POST /ordre {"command", "args"}` | Une décision sur les règles : annuler une première victoire (`first.annul` : donjon, numéro de l'expédition, raison), renommer un personnage (`hero.rename` : personnage, nouveau nom), annuler ou rendre un exploit (`vow.annul`, `vow.restore` : exploit, raison) |

Les `POST` demandent `Authorization: Bearer` et la clé de `keys/admin.key`.

**À surveiller** : `aelyra_awake` à 0 depuis plus de 90 secondes ; `aelyra_ledger_up` à 0 depuis plus de 30 ; `aelyra_disk_refuses` à 1 ; `aelyra_journal_lost_total`, `aelyra_overflowed_total` ou `aelyra_chat_dropped_total` qui montent ; `aelyra_service_key_bad_total` qui monte : quelqu'un frappe à la porte des services. `aelyra_zone_people` et `aelyra_zone_layers` disent ce que porte chaque serveur.

**Ce que le Royaume écrit** dans `data` : `world.json`, `zones.json`, `ledger.json`, `expulsions.json`, `sceau.key` et `verrou`, quelques centaines d'octets en tout ; trois journaux par jour, plafonnés et effacés après trente jours : `signaux-…` (conduites étranges vues par les zones), `signalements-…` (ceux des joueurs, avec leurs phrases), `equipe-…` (les décisions de l'équipe). Aucun personnage, aucun inventaire, aucune adresse IP. Le grand livre n'écrit que dans son dossier de clés : `books.key`, à garder, sinon les tirages déjà annoncés ne se vérifient plus, et `books.births`, son verrou.

**Un seul grand livre par dossier de clés, un seul serveur de zone par nom.** Un second programme du même nom ne démarre pas tant que le premier vit ; relancé après sa mort, il le prouve et personne n'attend.
