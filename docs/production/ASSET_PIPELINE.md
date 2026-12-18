# Chaîne 3D — contrat de production
1. Brief: ID catalogue, usage, taille réelle, silhouette, matière, références autorisées, variantes, budget.
2. Concept original: vues face/profil/dos, fond neutre ou transparent, échelle; validation art.
3. Maillage Blender ou générateur image-vers-3D choisi après comparaison des licences et coûts. Les sorties IA sont des brouillons, pas automatiquement utilisables.
4. Nettoyage: géométrie non-manifold, normales, UV, matériaux PBR, origine, unités, rig et animations selon besoin. Conserver source et exporter FBX ou glTF selon le flux UE testé; OBJ proxy sans rig.
5. LOD, collisions simples, mips et textures compressées. Cibles provisoires: prop commun 0.1–2k triangles, arme 0.5–3k, créature 10–30k LOD0 (selon GDD), texture 1K commun, 2K héros. Exceptions motivées par profilage; pas de Nanite/Lumen obligatoire en mode faible.
6. Import UE: vérifier échelle (UE centimètres, proxy OBJ ici en mètres), axe vertical, pivot, matériaux, collisions et nommage. Ne pas supposer que l'import automatique est validé.
7. Test packagé sur profil GTX 1050 Ti: 900p/30 FPS cible non mesurée, frame time 33.3 ms; tester caméra proche, foule, ombres, mémoire. QA et art signent avant état approved.
## États
brief -> concept_review -> mesh_draft -> tech_review -> game_test -> approved. Proxies disponibles = mesh_draft seulement.
## Organisation
assets/source (sources), assets/concepts (images), assets/prototypes (maillages de test), assets/exports (exports), catalogue versionné. Utiliser Git LFS pour binaires lourds; ne pas stocker caches ni tokens. Le dépôt actuel est public: ne pas y placer de ressources dont la publication n'est pas autorisée.
