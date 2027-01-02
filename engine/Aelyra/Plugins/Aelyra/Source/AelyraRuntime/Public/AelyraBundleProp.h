// Ce que l'on voit d'un baluchon laissé au sol. N'existe que sur l'écran de qui peut le dénouer : rien ne voyage.
//
// Volumes simples en attendant son modèle : un Blueprint enfant, choisi dans les réglages, le remplace.
#pragma once
#include "GameFramework/Actor.h"
#include "AelyraTypes.h"
#include "AelyraBundleProp.generated.h"

class UStaticMeshComponent;

UCLASS()
class AELYRARUNTIME_API AAelyraBundleProp : public AActor
{
	GENERATED_BODY()
public:
	AAelyraBundleProp();

	// Connu dès la création, avant BeginPlay.
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FAelyraBundle Bundle;

private:
	UPROPERTY(VisibleAnywhere, Category = "Aelyra") TObjectPtr<UStaticMeshComponent> Cloth;
	UPROPERTY(VisibleAnywhere, Category = "Aelyra") TObjectPtr<UStaticMeshComponent> Knot;
};
