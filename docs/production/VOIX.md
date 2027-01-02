# La voix

Entendre les joueurs proches, plus ou moins fort selon la distance et les murs. Parler à son groupe ou à sa guilde, où qu'ils soient. La voix est coupée par défaut, et rien n'est enregistré.

Le son passe par notre propre relais, choisi par Micka le 30 décembre 2026. Les règles du jeu sont dans [Rareté, voix et économie](RARETE_VOIX_ECONOMIE.md#voix-de-proximité) ; la vie privée, les mineurs et le droit dans [Voix et vie privée](VOIX_VIE_PRIVEE.md).

## État au 2 janvier 2027

| Partie | Où | État |
|---|---|---|
| Règles : qui entend qui, couper, bloquer, signaler | `tools/estate/voice.py`, `design/data/voice.json` | Testé avec limitations |
| Relais vocal | `server/crates/voice`, `server/crates/voiced` | Testé avec limitations |
| Places de voix, permis, liens entre personnes | `server/crates/realm/src/voice.rs` | Testé avec limitations |
| Réglages, sourdines, signalements, décisions de l'équipe | `server/ledger/voices.py` | Testé avec limitations |
| Permis et place de voix, dans le lien du jeu | `native/net/client_link` | Testé avec limitations |
| Micro, codec, chiffrement, écoute, sans Unreal | `native/voice` | Testé avec limitations |
| Branchement dans Unreal | [`Private/Voice`, `Public/Voice`](#dans-unreal) | Testé avec limitations |
| Prise réseau d'Unreal vers le Royaume | [les appels à faire](#ce-quil-reste-à-relier) | Non commencé |
| Touches T, B et Y, volume des voix, signe du micro | `design/interface/tables/reglages.json`, l'affichage en jeu | Implémenté mais non testé |
| Écrans : activation, choix du micro, qui parle | [ce qu'ils doivent montrer](#ce-que-les-écrans-doivent-montrer) | Non commencé |
| Machine du relais | [préparée par la mission Proxmox](../../deploy/proxmox/README.md) | Implémenté mais non testé |

« Avec limitations » : tout a tourné sur une seule machine, avec des voix de synthèse et des pannes de réseau simulées. Personne n'a encore parlé à personne. Dans Unreal 5.9, la voix se compile et ses cinq essais réussissent sur le poste de développement, avec un micro imité ; les corrections écrites depuis attendent la prochaine compilation. Voir [Limites](#limites).

## Ce que vit un joueur

- **Rien ne s'ouvre tout seul.** La voix s'active une fois, au niveau 5, dans un écran où rien n'est coché d'avance. Le micro ne s'ouvre ensuite que pendant l'appui sur une touche.
- **Trois touches, trois cercles** : autour de soi, son groupe, sa guilde. Une seule phrase à la fois.
- **Autour de soi**, la voix faiblit avec la distance, puis s'éteint : un murmure à 3,6 mètres, une parole à 14, un cri à 30. Un mur laisse passer environ un tiers du son. En lieu sûr, la voix porte un quart de moins et l'on ne crie pas : un cri s'arrête en y entrant.
- **Douze voix au plus** à la fois : le groupe, puis la guilde, puis les plus fortes autour. Quatre places restent toujours aux voix proches, et un groupe de huit s'entend en entier.
- **Couper** quelqu'un : je ne l'entends plus, il n'en sait rien. **Bloquer** : plus aucun des deux n'entend l'autre, sur tous les canaux. Les deux sont immédiats, et valent pour tous les personnages de cette personne, même si elle supprime celui qu'on a désigné. Le jeu ne montre que le personnage choisi et ne dit jamais lesquels vont ensemble.
- **Signaler** une voix entendue il y a moins de deux minutes, sans rien enregistrer : le relais joint à chaque voix un reçu signé, et ce reçu prouve qu'elle a bien été entendue.
- **Des adversaires** ne s'entendent que si les deux l'ont accepté.
- Le jeu entier reste jouable sans la voix.

## Qui décide de quoi

| Question | Qui répond | Comment |
|---|---|---|
| Ce compte a-t-il droit à la voix, et sur quels canaux ? | Le service des comptes, à écrire | Un permis signé qui nomme des canaux, jamais un âge |
| A-t-il activé sa voix ? Qui a-t-il coupé ou bloqué ? Est-il réduit au silence ? | Le grand livre | Il le dit au Royaume à chaque changement |
| Qui est dans quel groupe, quelle guilde, quelle zone ? Qui est l'adversaire de qui ? | Le Royaume et les serveurs de zone | Le Royaume donne au relais une fiche par personne |
| Où est chacun ? Combien de murs entre deux personnes ? | Le serveur de zone | Quatre fois par seconde, directement au relais |
| **Qui entend cette phrase, et à quel volume ?** | **Le relais** | Il n'envoie une voix qu'aux personnes désignées |
| À quel moment ouvrir le micro ? De quel côté vient le son ? | Le jeu | Jamais d'effet sur ce que les autres entendent |

Un jeu modifié ne reçoit que ce que le relais lui envoie. Ses mensonges sur sa position ou ses droits ne comptent pas : on ne les lui demande pas.

L'âge se règle à un seul endroit, `minors` dans `design/data/voice.json` : ouvert dès 15 ans, fermé avant sauf accord d'un parent, fermé si l'âge est inconnu.

## Le chemin d'une voix

1. **La touche.** Le jeu ouvre le micro et prévient aussitôt le relais, qui fait compter les murs : le premier mot n'a pas à attendre. Le son est découpé en tranches de 20 millisecondes, compressées avec Opus à 24 kb/s. Chaque tranche emporte une copie allégée de la précédente, au cas où celle-ci se perdrait.
2. **Le départ.** Chaque paquet est chiffré et signé avec une clé propre à cette personne, donnée par le Royaume pour cette connexion. Il part en UDP vers le relais. Toutes les cinq secondes, le relais fait prouver au jeu que son adresse est toujours la sienne ; après quinze secondes sans preuve, il n'y envoie plus rien.
3. **Le relais.** Il vérifie le sceau, le droit de parler, le débit et la forme du son. Toutes les 10 millisecondes, il fait sa tournée : pour chaque personne, les voix auxquelles elle a droit, leur volume, un reçu. Ce qu'il ne sait pas encore, comme un mur pas encore compté, vaut un silence. La tranche disparaît ensuite. Elle n'a jamais touché un disque.
4. **L'arrivée.** Le jeu remet chaque voix dans l'ordre et au bon rythme, malgré les retards et les pertes, puis mêle toutes les voix. Il choisit le côté d'où vient le son, d'après la place du personnage.

Le son n'est pas chiffré de bout en bout : le relais peut lire ce qu'il transporte. C'est le prix d'un serveur qui décide à qui va chaque voix. Il faut donc écrire « chiffré pendant le transport », jamais « de bout en bout ».

## Pourquoi notre propre relais

La règle du projet est que le serveur décide qui entend qui. Parmi les services étudiés, aucun ne documente une interdiction par auditeur, imposée par le serveur du jeu, qu'un client modifié ne pourrait pas défaire. Lecture du 30 décembre 2026 et du 2 janvier 2027.

| Solution | Ce que notre serveur peut imposer | Compte, prix affiché | À savoir |
|---|---|---|---|
| **Notre relais** | Chaque voix, pour chaque auditeur | Aucun compte. Une petite machine et son débit | À écrire, à surveiller et à maintenir nous-mêmes |
| [EOS Voice](https://dev.epicgames.com/docs/epic-online-services/multiplayer/voice-and-rtc-interface/voice-interface/voice-overview) | Entrer dans un salon, en sortir, couper quelqu'un pour tout le salon | Compte et organisation Epic pour le studio, pas pour les joueurs. Gratuit, classé « [Preview Service](https://onlineservices.epicgames.com/services/terms/agreements) » | [Cinq voix à la fois](https://dev.epicgames.com/community/learning/knowledge-base/WBwZG/epic-online-services-is-there-any-limit-on-the-number-of-players-that-can-be-speaking-at-once-using-the-eos-voice-service) sur la plupart des plateformes. Le choix par auditeur se fait dans le jeu du joueur |
| [LiveKit](https://docs.livekit.io/transport/self-hosting/) | Abonner ou désabonner un auditeur | Aucun compte si on l'héberge. [Offre en ligne](https://livekit.com/pricing.md) gratuite puis payante | Dans la version 1.14.1, l'auditeur peut redemander l'abonnement ; seul le jeu de celui qui parle peut le lui refuser. Un salon tient sur [une seule machine](https://docs.livekit.io/transport/self-hosting/benchmark/) |
| [Vivox](https://unity.com/products/gaming-services/pricing) | Entrer dans un canal, en sortir | Compte Unity. Gratuit jusqu'à 5 000 joueurs à la fois | Les positions sont annoncées par le jeu du joueur. La documentation indique que [la voix n'est pas chiffrée](https://docs.unity.com/en-us/vivox-unreal/google-data-safety) |
| [Mumble](https://www.mumble.info/) | Les salons, pas la distance | Aucun | FiveM l'abandonne pour une voix décidée par le serveur : chacun pouvait y [rejoindre n'importe quel canal](https://docs.fivem.net/docs/scripting-manual/voice/) |
| [Voix intégrée à Unreal](https://dev.epicgames.com/documentation/en-us/unreal-engine/voice-chat-interface-in-unreal-engine) | Chaque voix, pour chaque auditeur | Aucun | Liée au serveur de zone : pas de groupe ni de guilde entre deux zones |

Discord Social SDK, Steam Voice, ODIN, Photon Voice, Agora et mediasoup ont aussi été regardés. Aucun ne change la conclusion.

**Ce que coûte le choix.** Le logiciel est gratuit. Il reste la machine et son débit montant : compter environ 46 kb/s par voix entendue seule, 27 kb/s quand plusieurs voix partent ensemble. Rien n'est loué aujourd'hui.

### Le remplacer un jour

Le transport tient derrière deux frontières. Derrière elles, tout peut changer.

- **Côté serveur**, les messages `voice_up` et `voice_down` de `server/contract.json`. Le Royaume ne sait pas comment le son voyage : il donne des fiches, des places et des clés.
- **Côté jeu**, la classe `Headset` de `native/voice/headset.h`. Le jeu dit la place, la touche et les réglages, et lit l'état ; le micro apporte du son, le casque en prend. Unreal ne connaît rien d'autre, et le client simulé des essais passe par la même porte.

Les règles, les écrans, le grand livre et les permis n'en dépendent pas.

## Quand quelque chose tombe

La règle : sans personne pour dire qui bloque qui, on se tait.

| Panne | Ce qui se passe | Retour |
|---|---|---|
| Le Royaume ne répond plus | Le relais ferme toutes les places, au plus tard après 8 secondes | Chaque jeu se reconnecte, montre son permis, reçoit une place neuve |
| Le relais s'arrête | Le jeu affiche la voix comme indisponible. Le reste du jeu continue | Le Royaume donne une place et une clé neuves à chacun, sans rien demander au joueur |
| La connexion du jeu tombe | Le lien ferme le micro lui-même, sans attendre qu'un écran y pense | Le jeu remontre son permis, reçoit une place neuve |
| Le grand livre ne répond plus | On s'entend comme avant, avec les sourdines et les blocages déjà connus. Couper, bloquer et signaler repartent tout seuls à son retour | Immédiat |
| Le grand livre redémarre | Réglages, sourdines et blocages ne vivent qu'en mémoire : chaque voix se ferme. Une voix coupée par l'équipe le reste | Quand la personne rouvre sa voix |
| Un serveur de zone tombe | Plus de position après 2 secondes : les voix proches se taisent. Groupe et guilde continuent | À l'arrivée dans la nouvelle zone |
| Le joueur change de réseau | Un aller-retour pour prouver sa nouvelle adresse. L'ancienne ne reçoit plus rien | Immédiat |
| Des paquets se perdent | La tranche perdue se refait d'après la copie que porte la suivante, sinon elle est devinée | Continu |
| Le micro est débranché | La phrase s'arrête en un quart de seconde, et le jeu le dit | Au prochain appui |
| Le jeu se fige | Plus rien à l'écran ne dit que le micro est ouvert : il se ferme après une seconde et demie | Au prochain appui |

Le micro ne se rouvre jamais tout seul après une panne. Une clé ne sert que pendant une vie du relais.

Un permis vaut 48 heures au plus. Renouvelé, il prolonge la place sans couper une phrase ; un permis remplacé ne revient pas. Un accord retiré, par un parent par exemple, prend effet dès que le jeu montre le permis suivant, et au plus tard à la fin de l'ancien.

Un reçu de signalement ne survit pas à un redémarrage du Royaume, qui tient la clé. Il survit à celui du relais.

## Dans Unreal

| Classe | Où elle vit | Ce qu'elle fait |
|---|---|---|
| `UAelyraVoiceSubsystem` | chez le joueur | La place, les touches, les réglages, ce que les écrans montrent, et le côté d'où vient chaque voix |
| `UAelyraVoicePost` | sur le serveur de zone | Les positions et les murs, quatre fois par seconde |
| `UAelyraVoiceName` | sur chaque corps | Le nom public, `c:…`, pour que chaque jeu sache d'où vient une voix |

Le micro, le réseau et le son ont chacun leur fil : ouvrir une carte son ou chercher une adresse peut prendre une seconde, et le jeu n'attend jamais.

**Un mur**, c'est un objet qui coupe la ligne entre deux têtes, et aussi les deux lignes décalées de 40 centimètres de chaque côté. Un poteau ou un tronc ne compte donc pas : le son en fait le tour. Les corps ne comptent jamais. Au quatrième mur, aucune voix ne passe plus.

**S'écouter, sans serveur ni réseau** : un casque, `aelyra.voix.echo 1` dans la console du jeu, puis tenir T et parler. Ma voix revient un peu après, par le même chemin que celle d'un autre. `aelyra.voix.echo 0` arrête.

**Essais** : `Aelyra.Voix.*` dans la fenêtre Session Frontend. Leur micro est imité ; ils n'ouvrent jamais celui de la machine.

### Ce qu'il reste à relier

Sans ces appels, la voix reste fermée et se dit indisponible. Le lien du jeu, `native/net/client_link`, fait déjà le reste : il montre le permis dès qu'un personnage joue, le remontre après une coupure, et ferme la voix quand la liaison tombe.

| Quand | Appeler |
|---|---|
| Le service des comptes donne le passeport, puis à chaque renouvellement | `ClientLink::voice(maintenant, permis)`, avec le permis donné en même temps |
| Le lien annonce `Event::Voice` | `UAelyraVoiceSubsystem::Open(e.n, e.key, e.address, e.port)`. La même place, redite, ne change rien |
| Il annonce `Event::Voiceless` | `UAelyraVoiceSubsystem::Close(motif)`, avec le motif du lien, `e.off` |
| Le joueur signale une voix | `UAelyraVoiceSubsystem::Receipt(c:…)` rend l'heure, le canal et le reçu à joindre à `voice.report` |
| La zone reçoit ou perd sa place | `UAelyraVoicePost::Open`, `Close` |
| Une personne arrive, change d'époque, ouvre ou ferme sa voix | `UAelyraVoicePost::Follow(corps, c:…, époque, voix ouverte)` |

## Ce que les écrans doivent montrer

Pour la mission des interfaces. Le serveur envoie les motifs de refus tout écrits ; les phrases ci-dessous complètent ceux qui naissent dans le jeu.

### Activation, une seule fois

Rien n'est coché d'avance. Fermer l'écran laisse la voix coupée.

> **Ta voix dans le monde**
>
> La voix est coupée. Si tu l'actives, les joueurs proches t'entendront quand tu tiendras la touche pour parler, et tu les entendras. Le reste du temps, ton micro est fermé.
>
> Rien n'est enregistré : ta voix traverse notre serveur, puis disparaît. Tu peux couper, bloquer ou signaler quelqu'un à tout moment, et tout arrêter dans Réglages, Son.
>
> ☐ Activer la voix
> ☐ Entendre aussi mes adversaires, et être entendu d'eux
>
> **Valider** · **Plus tard**

### Touches

| Action | Nom affiché | Touche proposée |
|---|---|---|
| `parler` | Parler autour de moi | T |
| `parler_groupe` | Parler à mon groupe | B |
| `parler_guilde` | Parler à ma guilde | Y |

Les trois sont libres aujourd'hui, et G reste à l'écran de la guilde. T et B sont au même endroit sur un clavier français, anglais ou allemand ; Y l'est sur les deux premiers. Chacune a deux manières : « maintenir », par défaut, ou « une pression ouvre, une pression ferme ». Dans la seconde, une minute de silence referme le micro.

### Réglages, Son

- Le micro à utiliser, son volume, et une jauge. Regarder la jauge n'envoie rien.
- Le volume des voix de joueurs, de 0 à 200 %, et celui de chaque personne depuis sa fiche.
- « N'entendre personne », sans changer le reste.

### Pendant le jeu

- **Micro ouvert** : un signe toujours visible, avec le canal. Il suit `micro.ouvert`, jamais la touche.
- **Le micro s'ouvre** : un casque sans fil met parfois une seconde. Un autre signe tant que `micro.s_ouvre` est vrai : ce que l'on dit ne part pas encore.
- **Qui parle** : le nom et le canal de chaque voix entendue, et un geste pour couper cette personne.
- **Quitter la fenêtre** ferme le micro tout de suite.

### Données

Le flux `voix` garde tous ses champs actuels. Ceux-ci s'ajoutent, tous facultatifs :

| Champ | Valeurs | Sens |
|---|---|---|
| `permis` | `ouvert`, `amis`, `ferme` | `amis` : groupe ou guilde seulement |
| `canaux` | liste de `near`, `party`, `guild` | canaux ouverts à ce compte |
| `lien` | `ferme`, `appel`, `pret` | `appel` : le relais ne répond pas encore, ou plus |
| `retenue` | phrase, ou vide | pourquoi ma dernière phrase n'est pas partie |
| `micro` | `{ouvert, s_ouvre, canal, mode, niveau, refuse, muet, appareil, appareils: [{id, nom}]}` | `niveau` de 0 à 1 ; `refuse` : Windows ne donne pas accès au micro ; `muet` : aucun son n'en vient |
| `autour[].canal` | `near`, `party`, `guild` | par où vient cette voix |
| `autour[].son` | de 0 à 1 | niveau de sa voix en ce moment, pour un signe qui bouge |

Dans Unreal, tout cela se lit dans `UAelyraVoiceSubsystem::GetState()`. `OnChanged` prévient quand il change, et `Why()` rend la phrase à montrer.

Le compte sans permis ne lit qu'une phrase, sans motif : « La voix n'est pas disponible sur ce compte. » Seule la personne concernée la voit, et aucun écran ne parle de son âge.

| Situation | Phrase |
|---|---|
| Relais absent | La voix est indisponible pour le moment. Elle reviendra toute seule. |
| Réduit au silence | Ta voix est coupée pour le moment |
| Cri trop tôt | Reprends ton souffle |
| Cri en lieu sûr | On ne crie pas ici |
| Ni groupe ni guilde | Tu n'as pas de groupe · Tu n'as pas de guilde |
| Position pas encore connue | Ta voix revient dans un instant |
| Micro refusé par Windows | Windows n'a pas donné accès au micro. Ouvre Paramètres, Confidentialité et sécurité, Microphone. |
| Micro absent, débranché ou muet | Aucun son ne vient du micro. Vérifie qu'il est branché. |

### Demandes

| Demande | Arguments | Traitée par |
|---|---|---|
| `voice.set` | activer, accepter les adversaires | le grand livre |
| `voice.mute`, `voice.block` | `c:…`, oui ou non | le grand livre |
| `voice.report` | `c:…`. Le jeu ajoute lui-même l'heure, le canal et le reçu | le Royaume vérifie le reçu, le grand livre compte |
| `choisir_voix` | `whisper`, `speech`, `shout` | le jeu seul |

## Modération

Cinq personnes sans lien entre elles signalent la même voix en un jour : une heure de silence autour d'elle, puis une personne de l'équipe relit. Son groupe et sa guilde l'entendent toujours : des inconnus n'y décident rien. Plusieurs signalements venus d'un même groupe ou d'une même guilde n'en font qu'un, et des signalements déjà relus ne comptent plus.

Chaque signalement accepté s'écrit sur la machine du Royaume, dans `signalements-<jour>.jsonl` : qui signale, qui est signalé, l'heure et le canal. Jamais un son. Le grand livre le redit après chaque panne, tant que personne n'a tranché et pendant un jour au plus ; si le Royaume a redémarré entre-temps, la même ligne peut y être deux fois. La personne qui signale n'apprend jamais qu'elle était la cinquième.

L'équipe décide par la porte d'administration du Royaume, joignable depuis la machine seulement :

```
curl -X POST -H "Authorization: Bearer $(cat cles/admin.key)" http://127.0.0.1:<admin>/ordre \
  -d '{"command": "voice.decide", "args": ["c:…", 24]}'
```

De 0 heure, qui rend la voix, à 720. La réponse est « fait » une fois la décision prise, sinon la raison. Elle vaut pour tous les personnages de cette personne, même si celui qu'on désigne est supprimé, et un redémarrage ne l'efface pas : `books.silences`, dans le dossier de clés du grand livre, garde les comptes sous pseudonyme et l'heure de fin, rien d'autre. L'équipe n'a pas de copie du son : elle juge sur les signalements, pas sur un enregistrement.

## Faire tourner le relais

```
aelyra-realmd cle cles/voice-voix.key      # une clé, copiée chez le Royaume et chez le relais, jamais dans Git
aelyra-voiced /etc/aelyra/voix.json
```

```json
{
  "realm": "royaume.interne:7002", "name": "royaume", "ca": "ca.pem",
  "id": "voix", "keys": "cles", "design": "design/data",
  "listen": "0.0.0.0:7100", "address": "voix.exemple.fr:7100", "inner": "192.0.2.5:7100",
  "admin": "127.0.0.1:7110"
}
```

- Un seul port à ouvrir : UDP, celui de `listen`. Le relais appelle le Royaume, jamais l'inverse.
- `ca` est obligatoire dès que le Royaume est sur une autre machine. `admin` refuse toute adresse extérieure.
- La clé peut venir de systemd, avec `LoadCredential`.
- `GET /sante` et `GET /mesures` sur la porte `admin`. Les mesures s'appellent `aelyra_voice_…` et ne nomment personne.
- Le relais et le Royaume se mettent à jour ensemble : une version différente est renvoyée.
- Le relais n'écrit aucun fichier, et une panne n'écrit pas sa mémoire sur le disque. La machine ne doit pas non plus la copier : ni mémoire d'échange sur disque, ni instantané avec la mémoire.

## Mesures

Une seule machine, des joueurs simulés immobiles qui parlent sans s'arrêter, le 2 janvier 2027. Ce sont des mesures du relais, pas du jeu.

| Scène | Processeur | Mémoire | Envoyé | Retard ajouté, médian / 99 % / pire |
|---|---:|---:|---:|---:|
| 100 personnes au même endroit, 20 parlent, 12 voix chacune | 4 % d'un cœur | 6 Mio | 36 Mb/s | 7,5 / 12,2 / 12,8 ms |
| 500 personnes en groupes de 5, une sur cinq parle | 8 % | 7 Mio | 19 Mb/s | 6,1 / 11,9 / 13,2 ms |
| 500 personnes en cercles de 10, deux sur dix parlent | 9 % | 7 Mio | 37 Mb/s | 7,8 / 11,9 / 13,2 ms |
| 2 000 personnes en cercles de 10 dans 20 lieux | 41 % | 11 Mio | 157 Mb/s | 9,8 / 16,0 / 20,5 ms |
| 200 personnes en groupes, et 20 000 faux paquets par seconde | 6 % | 6 Mio | 8 Mb/s | 5,9 / 11,7 / 12,2 ms |
| 2 000 personnes, dont cent jeux modifiés pour l'épuiser | 61 % | non relevée | non relevé | 4,0 / 13,4 / 17,9 ms |

Aucune voix perdue dans ces scènes. **Le débit montant de la machine limite bien avant son processeur.**

De la bouche à l'oreille, avec tous les vrais programmes : 66 ms sur une seule machine ; 167 ms avec 100 ms d'aller-retour et 2 % de pertes, le réseau demandé par le GDD. Sur ce réseau, 18 tranches sur 579 ont été refaites d'après leur copie et deux devinées. Couper ou bloquer fait taire en moins de 100 ms. La carte son et Unreal ajouteront leur propre retard, non mesuré.

## Limites

- Une seule machine, pas de vrai réseau, pas de vraie voix, pas de vrai micro. Le réglage de la portée demande des essais dans le jeu.
- Un seul relais pour tout le monde. Le débit mesuré laisse de la marge ; en avoir plusieurs demandera d'attribuer chaque personne à l'un d'eux et de relier les canaux de groupe.
- Le service des comptes n'existe pas. En attendant, `aelyra-realmd permis` signe des permis de développement.
- Couper ou bloquer fait taire tous les personnages d'une personne. Qui bloque l'un d'eux peut donc deviner, en croisant un autre, qu'ils vont ensemble. L'inverse laisserait revenir quelqu'un de bloqué en changeant de personnage.
- Ni réduction de bruit ni annulation d'écho : au casque, aucun écho ; sur haut-parleurs, la touche maintenue limite les dégâts.
- Pas de transcription. Elle aiderait les joueurs sourds ou malentendants ; `voice.json` ne la prévoit que sur leur propre machine.
- Personne n'a encore entendu la voix dans un vrai casque, et les touches T, B et Y n'ont pas d'essai automatique dans Unreal.
- Les réglages, sourdines et blocages s'oublient quand le grand livre redémarre, comme le reste des joueurs tant que la sauvegarde n'est pas en place. Toutes les voix se ferment alors, pour que personne n'entende quelqu'un qu'il avait bloqué.
- Un Royaume redémarré ne sait plus quels permis ont été remplacés : un ancien permis encore valable pourrait resservir jusqu'à sa fin. Plus le service des comptes les signera courts, moins cela durera.
- Le relais choisit qui reçoit une voix et à quel volume. Mais c'est le jeu du joueur qui règle le son : le volume n'est garanti que dans un jeu non modifié.
- On signale une voix avec le personnage qui l'a entendue, pas avec un autre du même compte.
- Quitter le jeu attend la fin d'une recherche d'adresse en cours, et cesser de « s'écouter » attend la carte son.
- Le temps d'ouverture d'un vrai micro n'est pas mesuré. Un casque sans fil change souvent de mode à ce moment-là, et le premier mot peut se perdre : l'écran dit quand parler.
- Un objet du décor fait d'un seul morceau compte pour un seul mur, même s'il a plusieurs parois.
- `native/voice` demande libopus 1.1.4 au moins et refuse de démarrer avec une version plus ancienne, à cause d'[une lecture hors limites corrigée dans celle-ci](https://opus-codec.org/release/stable/2017/01/20/libopus-1_1_4.html). Unreal 5.9 fournit la 1.3.1 pour Windows 64 bits ; elle ne dit pas son numéro, et le plugin la reconnaît à son dossier. Pour Linux, Mac, Android et Windows ARM, il en est resté à la 1.1 : la voix y reste fermée tant qu'une version plus récente n'y est pas ajoutée.

## Vérifier

```
# Le côté jeu : micro, chiffrement, codec, écoute, casque
make -C native/voice -j4 essais

# Le lien du jeu avec le Royaume, permis et place de voix compris
make -C native/net -j4 check

# Le relais, ses attaques, les places au Royaume, puis le grand livre
(cd server && cargo test --locked -p aelyra-voice -p aelyra-voiced -p aelyra-realm)
python3 -m unittest tests.server.test_voices

# La chaîne entière, de la touche au casque
(cd server && cargo build --release --locked -p aelyra-realmd -p aelyra-voiced -p aelyra-voice -p aelyra-storm --bins --examples)
make -C native/host -j4 && make -C native/voice -j4
python3 -m unittest tests.voice.test_native tests.voice.test_parity
python3 -m unittest -v tests.voice.test_whole

# Trente mondes en panne, puis le relais face à cent personnes
server/target/release/aelyra-storm 1 30 120
python3 -m tests.voice.load place
```

Il faut Rust, un compilateur C++17, `libopus-dev` et Python 3.12. GitHub le refait à chaque changement : le côté jeu et la chaîne entière dans `voice-validation.yml`, le relais, le Royaume et le grand livre dans `server-validation.yml`.
