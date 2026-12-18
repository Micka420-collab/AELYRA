# Import des fichiers binaires restants

Le dépôt https://github.com/Micka420-collab/AELYRA existe. La documentation textuelle est publiée. Pour importer le PDF et les visuels depuis l'archive Aelyra_Kit_Preproduction.zip : extraire l'archive dans un dossier séparé, cloner le dépôt, copier uniquement les fichiers binaires depuis le dossier extrait vers les mêmes chemins du clone, sans écraser les documents existants, puis :

```sh
git add assets/ docs/Aelyra_GDD.pdf
git commit -m "art: import illustrated preproduction kit"
git push origin main
```

Le dépôt est public au moment de la publication, conformément à la demande du créateur. Installer Git LFS avant de créer/importer des fichiers Unreal et Blender. Protéger main et activer les revues dès que l'équipe s'agrandit.
