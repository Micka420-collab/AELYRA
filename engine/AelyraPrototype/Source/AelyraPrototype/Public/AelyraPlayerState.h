#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerState.h"
#include "AelyraPlayerState.generated.h"

/** Small authoritative RPG state used by the first playable slice. */
UCLASS(Blueprintable)
class AELYRAPROTOTYPE_API AAelyraPlayerState : public APlayerState
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category = "Aelyra|Economy")
    void AddGold(int32 Amount);

    UFUNCTION(BlueprintCallable, Category = "Aelyra|Inventory")
    bool GrantItem(FName ItemId);

    UFUNCTION(BlueprintCallable, Category = "Aelyra|Risk")
    void ApplyDeathPenalty();

    UFUNCTION(BlueprintPure, Category = "Aelyra|Economy")
    int32 GetGold() const { return Gold; }

    UFUNCTION(BlueprintPure, Category = "Aelyra|Risk")
    int32 GetDeathCount() const { return DeathCount; }

    UFUNCTION(BlueprintPure, Category = "Aelyra|Risk")
    bool HasRebirthSeal() const { return bHasRebirthSeal; }

    UFUNCTION(BlueprintCallable, Category = "Aelyra|Risk")
    void GrantRebirthSeal();

    UFUNCTION(BlueprintPure, Category = "Aelyra|Inventory")
    int32 GetCarriedItemCount() const { return CarriedItemIds.Num(); }

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
    UPROPERTY(ReplicatedUsing = OnRep_Gold, BlueprintReadOnly, Category = "Aelyra|Economy")
    int32 Gold = 0;

    UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra|Inventory")
    TArray<FName> CarriedItemIds;

    UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra|Inventory")
    TArray<FName> EquippedItemIds;

    UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra|Inventory")
    TArray<FName> StoredItemIds;

    UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra|Risk")
    int32 DeathCount = 0;

    UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra|Risk")
    bool bHasRebirthSeal = false;

    UFUNCTION()
    void OnRep_Gold();

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Economy")
    void BP_OnGoldChanged(int32 NewGold);

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Inventory")
    void BP_OnItemGranted(FName ItemId);

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Risk")
    void BP_OnDeathPenaltyApplied(bool bSealConsumed, int32 NewDeathCount);
};
