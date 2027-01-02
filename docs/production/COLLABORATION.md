# Studio à deux, plusieurs IA
## Configuration
PC A et B: même version UE, compilateur compatible, Blender, Git LFS, client Anchorpoint si retenu, Codex ou agent équivalent. Consigner versions exactes après installation et tester sur les deux machines. GitHub source de vérité; Anchorpoint est un client/flux Git, non une deuxième copie indépendante. Vérifier quotas LFS, accès et verrouillage avant les binaires.
Proxmox: VM Linux de test isolée, Tailscale avec ACL limitées à cette VM et services nécessaires. Pas d'accès au réseau personnel, à l'hyperviseur ou à PostgreSQL pour le collaborateur. Rendu et builds lourds sur PC au départ. VM initiale proposée 2–4 vCPU, 4–6 Go RAM uniquement si marge réelle disponible; surveiller l'hôte. Sauvegardes hors VM, test de restauration. Aucune installation effectuée ; l'outil est prêt : [deploy/proxmox](../../deploy/proxmox/README.md).
## Cycle de travail
1. Issue avec objectif, fichiers autorisés, critères d'acceptation, dépendances et budget.
2. Un humain prend la responsabilité, agent en worktree/branche isolé; pour .uasset/.umap, réserver le fichier avant modification. Une carte partagée ne se fusionne pas comme du code.
3. Agent récupère les références et modèles par identifiant catalogue; pas de lecture de secrets ou d'autres espaces privés.
4. Tests et preuves: logs, captures du jeu réel, mesures; pull request petite et indépendante.
5. Revue par l'autre humain/agent QA; validation humaine avant fusion. Tester à deux sur build de même commit.
## Répartition sprint
A: gameplay, configuration UE, build client. B: modèles proxy, import, scène et tests. IA réseau: réplication et serveur; IA QA: cas de test indépendants; IA art: variantes et provenance. L'architecte arbitre les interfaces avant travail parallèle. Aucun agent ne doit avoir de jeton administrateur.
## Intégration agents
Commencer par catalogue JSON + commandes Git + scripts Blender; n'ajouter MCP que lorsque recherche, réservation et dépôt d'assets sont répétables. Les outils externes et leurs API restent à vérifier sur les comptes de l'équipe. Les opérations d'écriture, de publication et d'achat ont des droits et validations distincts.
