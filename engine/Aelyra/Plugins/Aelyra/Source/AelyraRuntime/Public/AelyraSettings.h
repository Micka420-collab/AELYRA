// Réglages du projet : Paramètres du projet > Jeu > AELYRA.
#pragma once
#include "Engine/DeveloperSettings.h"
#include "AelyraSettings.generated.h"

class AAelyraCreature;
class UActorComponent;
class UAelyraPresentation;
class USkeletalMesh;
class UStaticMesh;

UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "AELYRA"))
class AELYRARUNTIME_API UAelyraSettings : public UDeveloperSettings
{
	GENERATED_BODY()
public:
	// Lieu de places.json posé par le serveur au démarrage d'une carte. Vide : la carte pose elle-même ses objets et ses camps.
	UPROPERTY(Config, EditAnywhere, Category = "Zone") FName Place;
	// Pose un sol et une lumière sous ce lieu. Pour essayer sans carte.
	UPROPERTY(Config, EditAnywhere, Category = "Zone") bool bTestGround = false;

	// Corps de chaque créature, par identifiant (« keel_crab »). Les absentes prennent la classe par défaut.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TMap<FName, TSoftClassPtr<AAelyraCreature>> Creatures;
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TSoftClassPtr<AAelyraCreature> DefaultCreature;
	// Modèle et arme de chaque école ou créature, par identifiant (« blade »). Le modèle a le squelette de Manny ou un proche ; l'arme a son
	// origine dans la main, Z vers la pointe, X vers le tranchant. Un Blueprint de personnage qui porte déjà un modèle garde le sien.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TMap<FName, TSoftObjectPtr<USkeletalMesh>> Models;
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TMap<FName, TSoftObjectPtr<UStaticMesh>> Weapons;
	// Animations, effets et sons de chaque fait de jeu.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TSoftObjectPtr<UAelyraPresentation> Presentation;
	// Ajouté à chaque corps, là où il y a un écran : il écoute les gestes, les états et les sols du corps et en montre les effets.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TSoftClassPtr<UActorComponent> Effects;
};
