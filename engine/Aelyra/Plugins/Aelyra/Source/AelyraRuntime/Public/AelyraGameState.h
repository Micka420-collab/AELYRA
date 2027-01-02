// Ce que tout le monde lit de la même façon, le serveur comme chaque joueur : l'heure du monde et l'endroit où l'on se trouve. Le ciel, la
// nuit, les habitants, la course des Titans et la musique s'y fient ; l'horloge de chaque PC n'entre jamais en jeu.
#pragma once
#include "GameFramework/GameStateBase.h"
#include "AelyraGameState.generated.h"

UCLASS()
class AELYRARUNTIME_API AAelyraGameState : public AGameStateBase
{
	GENERATED_BODY()
public:
	virtual void PostInitializeComponents() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// Celui de ce monde, ou nul : menu, carte d'une autre partie, client qui n'a encore rien reçu.
	static const AAelyraGameState* Get(const UObject* Context);

	// Heure UTC du serveur, en secondes depuis 1970. Elle avance à chaque image, sans attendre le réseau, et ne recule jamais chez le
	// serveur. Zéro tant qu'elle n'est pas arrivée : ne rien jouer, ne rien dessiner qui en dépende.
	UFUNCTION(BlueprintPure, Category = "Aelyra") double ServerUtc() const;
	// D'un point d'Unreal aux mètres du monde d'Oréa, x vers l'est et y vers le sud, et retour. Voir UAelyraSettings::Maps.
	UFUNCTION(BlueprintPure, Category = "Aelyra") FVector ToWorld(const FVector& Point) const;
	UFUNCTION(BlueprintPure, Category = "Aelyra") FVector FromWorld(const FVector& Metres) const;
	// Zone de zones.json où tombe ce point. Aucune : la carte n'est pas déclarée dans les réglages, l'appelant doit le supporter.
	UFUNCTION(BlueprintPure, Category = "Aelyra") FName ZoneAt(const FVector& Point) const;

protected:
	virtual void UpdateServerTimeSeconds() override;

private:
	// Heure qu'il était quand le monde du serveur a commencé. Envoyée à l'arrivée, puis seulement quand elle bouge.
	UPROPERTY(Replicated) double Began = 0;
	FName Chart;  // nom de la carte, sans ce que l'éditeur y ajoute quand on joue
	const struct FAelyraMap* Map() const;
};
