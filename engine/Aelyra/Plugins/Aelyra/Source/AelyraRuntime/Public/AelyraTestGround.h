// Sol, murets et lumière pour essayer un lieu sans carte.
#pragma once
#include "GameFramework/Actor.h"
#include "AelyraTestGround.generated.h"

UCLASS(NotBlueprintable)
class AAelyraTestGround : public AActor
{
	GENERATED_BODY()
public:
	AAelyraTestGround();

private:
	UPROPERTY() TArray<TObjectPtr<class UStaticMeshComponent>> Blocks;
	UPROPERTY() TObjectPtr<class UDirectionalLightComponent> Sun;
	UPROPERTY() TObjectPtr<class USkyLightComponent> Sky;
	UPROPERTY() TObjectPtr<class USkyAtmosphereComponent> Air;
};
