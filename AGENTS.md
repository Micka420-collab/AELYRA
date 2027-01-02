# Règles des agents AELYRA
Lire docs/GDD.md et docs/production/ORIGINALITE.md avant tout changement. Le GDD reste la référence; toute contradiction exige une décision humaine explicite. Décision du 1er janvier 2027: le jeu est photoréaliste, ce qui remplace la « fantasy stylisée » du GDD.
- Chaque mission a sa fiche dans docs/coordination/missions. Une PR qui change l'état d'une mission change sa fiche, avec la preuve, et rien d'autre dans ce dossier. Mode d'emploi: docs/coordination/README.md.
- Une mission, une branche ou worktree, une PR; jamais de push forcé sur main. Synchroniser avant édition; verrouiller les binaires UE via l'outil de collaboration configuré.
- Ne pas modifier les fichiers appartenant à une autre mission sans coordination. Ne pas écraser les sources graphiques. Pas de secrets, de données privées, ni de dépendance payante sans autorisation.
- Toute création doit porter un identifiant, une provenance, un état, une licence à vérifier, un budget et un test. Aucun asset extrait d'un jeu tiers; pas de prompt demandant de reproduire un personnage, un emblème, une carte ou un style identifiable d'une franchise.
- L'agent architecte fixe les interfaces; l'agent gameplay implémente; l'agent art produit; QA vérifie indépendamment. Les agents n'approuvent pas leurs propres PR.
- L'autorité réseau est serveur. Tester les invariants d'inventaire et de mort. Pas de changement de règles de jeu implicite.
- Rapporter fichiers, tests réellement exécutés, résultats, limites et régressions. Une cible FPS n'est pas une mesure. Les modèles proxy ne sont pas de l'art final. Dire pour chaque image si c'est un concept, un rendu Blender, une capture de l'éditeur ou une capture du jeu compilé.
