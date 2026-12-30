#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "AelyraInteractable.generated.h"

UINTERFACE(BlueprintType)
class AELYRAPROTOTYPE_API UAelyraInteractable : public UInterface
{
    GENERATED_BODY()
};

class AELYRAPROTOTYPE_API IAelyraInteractable
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Aelyra|Interaction")
    void Interact(AActor* InstigatorActor);
};
