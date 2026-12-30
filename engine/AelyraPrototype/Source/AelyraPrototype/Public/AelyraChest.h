#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AelyraInteractable.h"
#include "AelyraChest.generated.h"

class UStaticMeshComponent;

UCLASS(Blueprintable)
class AELYRAPROTOTYPE_API AAelyraChest : public AActor, public IAelyraInteractable
{
    GENERATED_BODY()

public:
    AAelyraChest();

    virtual void Interact_Implementation(AActor* InstigatorActor) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    UFUNCTION(BlueprintPure, Category = "Aelyra|Chest")
    bool IsOpened() const { return bOpened; }

protected:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra|Chest")
    TObjectPtr<UStaticMeshComponent> Mesh;

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Chest")
    FName RewardId = TEXT("village_first_chest");

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Chest")
    int32 GoldReward = 10;

    UPROPERTY(ReplicatedUsing = OnRep_Opened, BlueprintReadOnly, Category = "Aelyra|Chest")
    bool bOpened = false;

    UFUNCTION()
    void OnRep_Opened();

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Chest")
    void BP_OnOpened(AActor* InstigatorActor, FName InRewardId, int32 InGoldReward);
};
