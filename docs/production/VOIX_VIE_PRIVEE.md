# Voix et vie privée

Ce que la [voix](VOIX.md) fait des données des joueurs, et ce que la loi demande. Textes lus le 30 décembre 2026 et le 2 janvier 2027. C'est un travail de préparation, pas un avis d'avocat.

Faire passer la voix de quelqu'un par un serveur est un traitement de données personnelles, même sans rien garder.

## Ce qui est gardé

| Donnée | Où | Combien de temps |
|---|---|---|
| Le son | Mémoire du relais | Le temps d'une tournée : 10 millisecondes, puis rien. Jamais enregistré, jamais transcrit |
| Adresse réseau, position, qui entend qui | Mémoire du relais | Le temps de la connexion. Aucun journal ne les écrit |
| Reçu d'une voix entendue | Le jeu de la personne qui l'a entendue, et lui seul | Deux minutes |
| Réglages, personnages coupés et bloqués | Mémoire du grand livre | Tant que la personne les garde. Un redémarrage du grand livre les efface, et ferme toutes les voix |
| Signalements, pour la règle des cinq | Mémoire du grand livre, sans aucun son | Comptés sur 24 heures, effacés au ménage du jour suivant |
| Signalements, pour l'équipe : qui signale, qui est signalé, l'heure et le canal | Un fichier par jour sur la machine du Royaume, `signalements-<jour>.jsonl`, lisible par son seul compte | 30 jours, puis effacé. La durée de garde d'un dossier relu se décide avant l'ouverture |
| Voix coupée, par la règle ou par l'équipe : le compte sous pseudonyme et l'heure de fin | Un fichier du grand livre, `books.silences`, pour qu'un redémarrage ne rende pas la voix | Jusqu'à la fin de la coupure, 30 jours au plus, puis effacé au ménage suivant |
| Permis montrés : le compte sous un numéro et l'heure de signature | Mémoire du Royaume | 48 heures, pour qu'un accord retiré ne revienne pas |
| Âge | Nulle part dans le jeu | Le service des comptes n'en tire qu'un permis, qui nomme des canaux |

Le relais n'écrit aucun fichier. En cas de panne, sa mémoire n'est pas copiée sur le disque. Ses mesures ne nomment personne. Une personne signalée n'apprend jamais par qui, et le relais ne connaît personne par son compte : le Royaume ne lui donne que des numéros, qui changent à chaque redémarrage.

## Ce que la loi demande, et la réponse du jeu

Les réponses qui passent par un écran sont [décrites](VOIX.md#ce-que-les-écrans-doivent-montrer) et restent à construire.

| Demande | Source | Réponse |
|---|---|---|
| Ne traiter que le nécessaire | RGPD, [article 5](https://www.cnil.fr/fr/reglement-europeen-protection-donnees/chapitre2) | Le son passe et disparaît. Une voix n'est envoyée qu'aux personnes qui peuvent l'entendre |
| Le réglage le plus protecteur par défaut | RGPD, [article 25](https://www.cnil.fr/fr/reglement-europeen-protection-donnees/chapitre4) | Voix coupée, micro fermé, adversaires non entendus, âge inconnu refusé |
| Prévenir avant d'utiliser le micro, et montrer qu'il est ouvert | [Recommandation de la CNIL sur les applications mobiles](https://www.cnil.fr/sites/cnil/files/2025-04/recommandation-applications-mobiles-modifiee.pdf), pages 10, 11 et 35 | Écran d'activation où rien n'est coché, signe permanent quand le micro est ouvert |
| Ne jamais faire entendre quelqu'un à son insu | [Sanction de Discord](https://www.dalloz-actualite.fr/document/cnil-10-nov-2022-delib-n-san-2022-020) par la CNIL, 800 000 € : l'application restait active une fois sa fenêtre fermée | Le micro ne s'ouvre que pendant l'appui, et se ferme quand on quitte la fenêtre |
| Ne pas capter ni transmettre des paroles privées sans accord | Code pénal, [article 226-1](https://droit.juan-branco.fr/codes/code-penal/article-226-1) | Chaque personne qui parle a activé sa voix et appuie pour parler. Rien dans le jeu n'enregistre ce que disent les autres |
| Sécurité | RGPD, article 32 | Chiffrement de chaque paquet, une clé par personne et par connexion, gardée en mémoire seulement |
| Protéger les mineurs de moins de 15 ans | Loi Informatique et Libertés, [article 45](https://www.cnil.fr/fr/le-cadre-national/la-loi-informatique-et-libertes) | Voix fermée avant 15 ans, sauf accord de l'enfant et d'un parent. L'accord choisit les canaux : groupe seul, par exemple |
| Vérifier l'âge sans tout savoir | CNIL, recommandations [4](https://cnil.fr/fr/recommandation-4-rechercher-le-consentement-dun-parent-pour-les-mineurs-de-moins-de-15-ans) et [7](https://cnil.fr/fr/recommandation-7-verifier-lage-de-lenfant-et-laccord-des-parents-dans-le-respect-de-sa-vie-privee) | Le jeu ne reçoit qu'un permis. La manière de vérifier est à choisir avec le service des comptes |
| Muet, blocage et signalement | [PEGI](https://better-internet-for-kids.europa.eu/sites/default/files/2026-06/PEGI%2025th%20June.pdf), depuis juin 2026 : un jeu où l'on se parle sans ces trois outils est classé 18 | Les trois existent, et agissent côté serveur |

**À dire aux joueurs** : « ta voix est chiffrée pendant le transport ». Jamais « de bout en bout » : le relais peut lire ce qu'il transporte.

**Sur quoi s'appuie le traitement** : transmettre la voix fait partie du service que la personne a demandé en l'activant ; les signalements et la sécurité relèvent de l'intérêt légitime, à mettre par écrit en pesant celui des enfants ([article 6](https://www.cnil.fr/fr/reglement-europeen-protection-donnees/chapitre2)). La voix ne sert jamais à reconnaître quelqu'un : ce serait une donnée biométrique, avec des règles bien plus strictes.

## Une sanction reste humaine

Une coupure automatique dure une heure, ne se prolonge pas seule et ne touche ni le groupe ni la guilde. L'écran doit en donner la durée et un moyen de la contester. Toute décision plus longue est prise par une personne.

## À écrire avant d'ouvrir à de vrais joueurs

Rien de tout cela n'existe encore, et rien n'est ouvert au public.

- [ ] Analyse d'impact. Elle se fait [avant de commencer](https://cnil.fr/fr/ce-quil-faut-savoir-sur-lanalyse-dimpact-relative-la-protection-des-donnees-aipd) dès que deux critères sur neuf sont réunis ; des enfants et un usage nouveau en font déjà deux.
- [ ] Registre des traitements (article 30).
- [ ] Notice de confidentialité, et sa version pour les plus jeunes.
- [ ] Contrat avec l'hébergeur, dans l'Union européenne (article 28).
- [ ] Mise en balance écrite de l'intérêt légitime, pour les signalements.
- [ ] Conditions d'utilisation, règles de modération, et deux points de contact : autorités et joueurs (règlement européen sur les services numériques, articles 11, 12 et 14).
- [ ] Durées de garde des signalements (30 jours aujourd'hui) et des journaux de sécurité.
- [ ] Procédure en cas de fuite : prévenir la CNIL si possible sous 72 heures (article 33).
- [ ] Procédure pour voir, corriger et effacer ses données.
- [ ] Manière de prouver l'accord d'un parent, si les moins de 15 ans sont admis.
- [ ] Choix des pays où la voix s'ouvre. Hors de l'Union européenne, d'autres lois s'appliquent et n'ont pas été étudiées.

## À relire avant l'ouverture

- Un [projet de loi](https://www.vie-publique.fr/loi/305805-projet-de-loi-encadrant-lacces-des-mineurs-aux-reseaux-sociaux) sur l'accès des mineurs aux réseaux sociaux a été déposé le 17 décembre 2026, et l'Assemblée nationale doit en débattre les 18 et 19 janvier 2027. Aucune des pages lues ne parle de jeux vidéo ni de voix.
- Légifrance n'était pas accessible depuis l'atelier : l'article 226-1 a été lu sur une copie.

## Qui s'en charge

La personne ou la société qui publie le jeu est responsable du traitement. L'hébergeur de la machine est son sous-traitant.
