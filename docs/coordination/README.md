# État de production

Ce dossier dit où en est le jeu, qui fait quoi, et ce qui le prouve. Commencer par [PROJECT_STATE.md](PROJECT_STATE.md).

| Question | Page |
|---|---|
| Où en est-on, et que manque-t-il au prochain lancement ? | [PROJECT_STATE.md](PROJECT_STATE.md) |
| Qui tient quoi, sur quelle branche, à quel commit ? | [AGENT_REGISTRY.md](AGENT_REGISTRY.md) |
| Que faire ensuite ? | [NEXT_ACTIONS.md](NEXT_ACTIONS.md) |
| Qu'est-ce qui ne va pas ? | [KNOWN_ISSUES.md](KNOWN_ISSUES.md) |
| Quels essais ont été joués, avec quel résultat ? | [TEST_RESULTS.md](TEST_RESULTS.md) |
| Le jeu ressemble-t-il aux références ? | [QUALITY_REPORT.md](QUALITY_REPORT.md) |
| Dans quel ordre avance-t-on ? | [La feuille de route](../BACKLOG.md) |
| À quoi doit-il ressembler ? | [La bible d'identité](../production/ORIGINALITE.md) |
| Quelles ressources existent, sous quelle licence ? | [Le catalogue](../../assets/README.md), [les crédits](../../assets/library/CREDITS.md) |

## Les six états

Un état s'appuie sur des preuves que `python -m tools.coordination` rouvre à chaque pull request. Une déclaration n'en est pas une.

| État | Ce qu'il veut dire ici |
|---|---|
| Non commencé | Ni branche, ni preuve |
| En développement | Le travail avance, hors de `main` |
| Implémenté mais non testé | Dans `main`, mais jamais essayé là où il doit servir. Pour ce qui se voit ou s'entend en jeu, seul le moteur compte |
| Testé avec limitations | Un contrôle de GitHub au vert, ou un journal d'Unreal qui dit « Réussi », et les limites écrites |
| Validé | La même chose, sans limite ouverte, et relu par une autre mission |
| Bloqué | Rien ne peut avancer avant autre chose, et la fiche dit quoi |

Un lieu qui fonctionne mais reste médiocre à l'œil n'est pas validé : c'est [le rapport de qualité](QUALITY_REPORT.md) qui le dit.

## Tenir sa fiche

Chaque mission a un fichier dans [`missions`](missions). **Une pull request qui change l'état d'une mission change sa fiche, et rien d'autre dans ce dossier.** Les pages sont refaites après coup, à partir des fiches : deux pull requests ne se les disputent donc jamais.

- `etat`, `visible` : l'un des six états ; `true` si le résultat se voit ou s'entend en jeu.
- `preuves` : `{"controle": "World validation"}`, `{"moteur": "logs/….json", "le": "2026-12-30"}`, `{"page": "docs/….md", "dit": "phrase exacte"}`, `{"relecture": 40, "par": "mission qui a relu"}`.
- `limites`, `suite` : ce qui ne va pas, et la suite dans l'ordre. `annonce` : ce qui est fait mais pas encore prouvé dans `main`.
- `branche`, ou `ailleurs` quand le travail n'est pas encore sur GitHub. `dossiers` : ce que la mission tient.

## Avant de pousser, avant de fusionner

GitHub juge une pull request réunie au `main` du jour de sa dernière poussée, pas à celui du jour où elle entre. Deux pull requests vertes peuvent donc casser `main` ensemble : le 2 janvier 2027, l'atelier des personnages (46) et les monstres (49) cassaient neuf essais une fois réunis, et aucun avant.

```
python -m tools.coordination.repetition                  ton dernier commit réuni à main
python -m tools.coordination.repetition --avec 57 62     réuni en plus à ces pull requests, dans cet ordre
python -m tools.coordination.prive                       rien de privé, ni dans le dossier, ni dans tes commits
```

[`repetition.py`](../../tools/coordination/repetition.py) lit les séries dans `.github/workflows` et les rejoue sur place : compilations, contrôles de mémoire, paquets aux versions demandées. Rien n'est poussé, aucune branche ne bouge. Elle ne joue que les séries que le changement regarde ; `--tout` les joue toutes. « À voir sur GitHub » veut dire qu'il manque ici un outil du système : pour cette étape, seul GitHub répond. Dans un conteneur, `apt-get update` puis `apt-get install shellcheck` suffisent à rejouer presque toute la série du Proxmox.

[`prive.py`](../../tools/coordination/prive.py) cherche les clés, les jetons, les adresses de machines, les dossiers personnels d'un PC, les courriels personnels et les mots de passe écrits dans du code, dans une phrase ou un tableau, ou donnés à une commande. Il lit aussi ce qu'écrit « > » dans PowerShell, les jetons cachés dans une image, le message des étiquettes et, sur GitHub, le titre et la description de la pull request. Le dépôt est public : pousser, c'est déjà publier, et ce qu'un commit suivant retire reste lisible dans l'historique. GitHub le rejoue sur chaque pull request, mais il arrive alors après coup : le lancer avant. Un mot de passe seul n'a pas de forme : il n'est reconnu que si « mot de passe » est écrit juste avant, ou par la commande qui le reçoit. Ailleurs, comme dans « nom / mot », rien ne le verra à ta place. Pour un exemple, prendre une adresse dans 192.0.2.0/24, réservé à cet usage, et « nom » à la place du nom d'une personne.

## La protection de `main`

Décision de Micka, le 2 janvier 2027 : une pull request n'entre que contrôles au vert, même depuis son compte, et `main` ne peut être ni effacée ni réécrite.

- GitHub exige un seul contrôle, **« Tout est vert »** ([`garde.py`](../../tools/coordination/garde.py)). Il attend toutes les autres séries du commit, y compris celles qu'une pull request vient d'ajouter, et n'est vert que si elles le sont. Il vit au bout de la série la plus longue, pour n'occuper une machine qu'à la fin.
- Il est rouge ? Son journal nomme chaque coupable. Une fois la réparation poussée, il repart seul. Après une simple relance, le relancer aussi.
- La règle est dans [`protection-main.json`](protection-main.json). Pour l'installer : réglages du dépôt, *Rules*, *Rulesets*, *New ruleset*, *Import a ruleset*. Pour revenir en arrière : même page, passer la règle sur *Disabled*.
- Elle peut s'importer à tout moment : le 2 janvier 2027, toutes les pull requests ouvertes portent déjà ce contrôle, sauf la 43, remplacée. Une plus ancienne attendrait « Tout est vert » jusqu'à son prochain commit.
- Elle ne remplace pas la relecture : GitHub ne sait pas si une autre mission a lu le commit.

## Reprendre après une interruption

1. `git fetch`, puis `python -m tools.coordination --releve` : GitHub dit où en sont `main`, les contrôles et chaque branche. Il faut `gh`, connecté.
2. Lire [PROJECT_STATE.md](PROJECT_STATE.md), puis sa mission dans [NEXT_ACTIONS.md](NEXT_ACTIONS.md).
3. Avant de toucher à un fichier : `python -m tools.coordination --qui chemin`.
4. À chaque étape stable, pousser sa branche. Ce qui n'est pas sur GitHub se perd avec la machine.
