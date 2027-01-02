// Objet utilisable tout fait, en volumes simples : personne, coffre, porte, établi, butin. Sert à essayer un lieu avant ses décors.
//
// Une vraie carte garde ses propres acteurs et leur ajoute UAelyraInteractableComponent.
#pragma once
#include "GameFramework/Actor.h"
#include "AelyraFixture.generated.h"

class UAelyraInteractableComponent;
class UStaticMeshComponent;

UCLASS()
class AELYRARUNTIME_API AAelyraFixture : public AActor
{
	GENERATED_BODY()
public:
	AAelyraFixture();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra") TObjectPtr<UAelyraInteractableComponent> Thing;
	virtual void Tick(float DeltaSeconds) override;
	// 0 fermé, 1 ouvert.
	float Opening() const { return Share; }

protected:
	virtual void BeginPlay() override;

private:
	UPROPERTY(VisibleAnywhere, Category = "Aelyra") TObjectPtr<UStaticMeshComponent> Base;
	UPROPERTY(VisibleAnywhere, Category = "Aelyra") TObjectPtr<USceneComponent> Hinge;
	UPROPERTY(VisibleAnywhere, Category = "Aelyra") TObjectPtr<UStaticMeshComponent> Leaf;
	float Share = 0;
	float Rest = 0;           // lacet de repos d'une personne
	double TalkUntil = 0;

	UFUNCTION() void Stir();
};
