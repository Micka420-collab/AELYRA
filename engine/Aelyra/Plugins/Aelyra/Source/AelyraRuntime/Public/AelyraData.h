// Données de règles, lues une fois puis partagées en lecture seule par le serveur, le client et les écrans.
#pragma once
#include "CoreMinimal.h"

namespace aelyra { class Library; namespace gesture { class Book; } }

struct AELYRARUNTIME_API FAelyraData
{
	// Nul si un fichier manque ou ne respecte pas les règles ; la raison est dans le journal. À appeler du fil de jeu.
	static const aelyra::Library* Get() { return Share().Get(); }
	// Pour garder les règles aussi longtemps qu'une zone tourne.
	static const TSharedPtr<const aelyra::Library>& Share();
	// Gestes et postures de design/vfx, lus une fois. Nul s'ils manquent ou sont faux : le jeu marche sans eux, les corps restent raides.
	static const TSharedPtr<const aelyra::gesture::Book>& Gestures();
	// Raison du dernier échec, vide si tout va bien.
	static const FString& Error();
	// Relit les fichiers à la prochaine demande. Une zone déjà ouverte garde ses règles.
	static void Forget();

	static FText ItemName(FName Item);
	static FText NpcName(FName Npc);
	static FText CreatureName(FName Creature);
};
