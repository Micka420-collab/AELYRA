// Réglages du projet : Paramètres du projet > Jeu > AELYRA.
#pragma once
#include "Engine/DeveloperSettings.h"
#include "AelyraSettings.generated.h"

class AAelyraBundleProp;
class AAelyraCreature;
class UActorComponent;
class UAelyraBeast;
class UAelyraPresentation;
class USkeletalMesh;
class UStaticMesh;

// Où une carte d'Unreal se pose dans le monde d'Oréa.
USTRUCT(BlueprintType)
struct FAelyraMap
{
	GENERATED_BODY()
	// Mètres du monde à l'origine de la carte : x vers l'est, y vers le sud, z vers le haut.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") FVector Origin = FVector::ZeroVector;
	// Direction de l'axe X de la carte, en degrés : 0 à l'est, 90 au sud.
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") double Yaw = 0;
	// Zone de zones.json où se trouve toute la carte (« orea_quay »).
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") FName Zone;
};

UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "AELYRA"))
class AELYRARUNTIME_API UAelyraSettings : public UDeveloperSettings
{
	GENERATED_BODY()
public:
	// Lieu de places.json posé par le serveur au démarrage d'une carte. Vide : la carte pose elle-même ses objets et ses camps.
	UPROPERTY(Config, EditAnywhere, Category = "Zone") FName Place;
	// Pose un sol et une lumière sous ce lieu. Pour essayer sans carte.
	UPROPERTY(Config, EditAnywhere, Category = "Zone") bool bTestGround = false;
	// Chaque carte par son nom (« L_Quai ») : sa place dans le monde et sa zone. Voir AAelyraGameState.
	UPROPERTY(Config, EditAnywhere, Category = "Zone") TMap<FName, FAelyraMap> Maps;

	// Corps de chaque créature, par identifiant (« keel_crab »). Les absentes prennent la classe par défaut.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TMap<FName, TSoftClassPtr<AAelyraCreature>> Creatures;
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TSoftClassPtr<AAelyraCreature> DefaultCreature;
	// Modèle et arme de chaque école ou créature, par identifiant (« blade »). Le modèle a le squelette de Manny ou un proche ; l'arme a son
	// origine dans la main, Z vers la pointe, X vers le tranchant. Un Blueprint de personnage qui porte déjà un modèle garde le sien.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TMap<FName, TSoftObjectPtr<USkeletalMesh>> Models;
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TMap<FName, TSoftObjectPtr<UStaticMesh>> Weapons;
	// Corps animé de chaque monstre qui n'a pas un squelette d'homme, par identifiant (« keel_crab ») : maillage, marche, attaques, mort.
	// Passe avant « Models » ; un Blueprint qui porte déjà un modèle garde le sien, et peut appeler Become lui-même.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TMap<FName, TSoftObjectPtr<UAelyraBeast>> Beasts;
	// Animations, effets et sons de chaque fait de jeu.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TSoftObjectPtr<UAelyraPresentation> Presentation;
	// Ajouté à chaque corps, là où il y a un écran : il écoute les gestes, les états et les sols du corps et en montre les effets.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TSoftClassPtr<UActorComponent> Effects;
	// Ce que l'on voit d'un baluchon laissé au sol. Vide : des volumes simples.
	UPROPERTY(Config, EditAnywhere, Category = "Présentation") TSoftClassPtr<AAelyraBundleProp> Bundle;
};
