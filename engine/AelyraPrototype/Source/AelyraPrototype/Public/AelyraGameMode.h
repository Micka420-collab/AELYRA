#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "AelyraGameMode.generated.h"

UCLASS(Blueprintable)
class AELYRAPROTOTYPE_API AAelyraGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AAelyraGameMode();

    virtual void StartPlay() override;
};
