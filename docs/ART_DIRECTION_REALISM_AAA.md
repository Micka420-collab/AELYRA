# Aelyra — direction artistique réaliste AAA

## Décision

La première phase de production vise un rendu réaliste AAA comparable en exigence de finition à un MMO moderne,
avec une identité Aelyra originale. La phase “détail maximal sans contrainte” sera une expérimentation distincte,
pas une promesse de budget runtime.

## Ce que le joueur doit percevoir

- Des personnages crédibles par leur anatomie, posture, poids et mouvement.
- Des matières immédiatement identifiables : peau, cuir, métal, bois, pierre, tissu, verre, eau et magie.
- Des lieux construits par couches : silhouette lointaine, architecture moyenne, petits détails proches.
- Une lumière qui raconte l'heure, la météo, la température et le danger de la zone.
- Des objets qui semblent fabriqués, usés et utilisés, jamais simplement décorés.

## Règles visuelles

### Formes

Les proportions, articulations et masses suivent une base crédible. Les exceptions fantastiques doivent avoir une
logique de conception : adaptation, culture, magie ou biologie fictive documentée. La silhouette reste lisible à la
distance de jeu avant l'ajout de détails.

### Matériaux

Les assets utilisent une chaîne PBR cohérente : base color, roughness, metallic, normal et AO lorsque pertinent.
Les micro-détails sont sculptés ou procéduraux puis cuits sur la retopologie. Les textures 4K sont limitées aux
assets héros et aux plans rapprochés ; les assets courants commencent en 1K ou 2K.

### Lumière

La lumière principale est motivée par le soleil, la lune, le feu, la magie ou les sources architecturales visibles.
Les accents lumineux servent la lecture du gameplay. Le bloom, la brume et les particules ne doivent pas masquer les
silhouettes ni les télégraphes de combat.

### Animation

Chaque créature possède une masse et une anticipation propres. Les pieds, les mains, le regard et le centre de
gravité sont vérifiés en mouvement. Les attaques, dégâts, morts et interactions ont une pose de départ, une action
lisible et une sortie stable.

## Budgets de départ

Ces valeurs sont des cibles de production à mesurer dans Unreal, pas des garanties :

| Catégorie | LOD0 | LOD1 | LOD2 | Textures principales |
|---|---:|---:|---:|---|
| Personnage héros | 80–150k tris | 45–80k | 15–35k | 2K, 4K pour visage/équipement héros |
| Créature majeure | 60–140k tris | 35–75k | 12–30k | 2K, 4K si plan rapproché |
| PNJ courant | 35–80k tris | 20–45k | 8–18k | 1K–2K |
| Prop héros | 20–60k tris | 10–30k | 3–12k | 2K–4K |
| Prop courant | 3–20k tris | 1–10k | 300–3k | 1K–2K |

Les budgets seront révisés après une scène de référence avec caméra de jeu, combat et village peuplé. Nanite ne sera
pas le seul plan : les LOD, collisions, instancing, streaming et textures compressées restent obligatoires pour le
profil GTX 1050 Ti défini dans le GDD.

## Definition of done d'un asset héros

1. Concept approuvé et provenance enregistrée.
2. Sculpt haute résolution et retopologie propre.
3. UV, texel density, maps PBR et matériaux vérifiés.
4. Rig, skinning, poses extrêmes et animations principales vérifiés.
5. LOD, collision, pivot, échelle et export Unreal vérifiés.
6. Capture en jeu à la caméra de gameplay et en gros plan.
7. Test sur le profil faible et le profil intermédiaire.
8. Fiche de licence et statut QA dans le manifeste.

## Expérimentation phase 3

La phase 3 reprendra un seul asset et une seule scène, avec budgets désactivés temporairement : textures maximales,
géométrie de proximité, éclairage et VFX poussés. Elle servira à comparer le gain perceptible au coût GPU, mémoire,
streaming et production. Aucun résultat de cette phase ne sera intégré en masse avant mesure.
