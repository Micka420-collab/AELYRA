#include "AelyraPlayerState.h"

#include "AelyraCombatRules.h"
#include "Net/UnrealNetwork.h"

void AAelyraPlayerState::AddGold(int32 Amount)
{
    if (!HasAuthority() || Amount == 0)
    {
        return;
    }

    Gold = FMath::Max(0, Gold + Amount);
    BP_OnGoldChanged(Gold);
}

bool AAelyraPlayerState::GrantItem(FName ItemId)
{
    if (!HasAuthority() || ItemId.IsNone())
    {
        return false;
    }

    CarriedItemIds.Add(ItemId);
    BP_OnItemGranted(ItemId);
    return true;
}

void AAelyraPlayerState::GrantRebirthSeal()
{
    if (HasAuthority())
    {
        bHasRebirthSeal = true;
    }
}

void AAelyraPlayerState::ApplyDeathPenalty()
{
    if (!HasAuthority())
    {
        return;
    }

    AelyraRules::FDeathInventoryPolicy Policy;
    bool bSealConsumed = false;
    if (bHasRebirthSeal)
    {
        AelyraRules::ConsumeRebirthSeal(Policy);
        bHasRebirthSeal = false;
        bSealConsumed = true;
    }

    EquippedItemIds.Reset();
    if (AelyraRules::CanLoseCarriedItems(Policy))
    {
        CarriedItemIds.Reset();
    }

    ++DeathCount;
    BP_OnDeathPenaltyApplied(bSealConsumed, DeathCount);
}

void AAelyraPlayerState::OnRep_Gold()
{
    BP_OnGoldChanged(Gold);
}

void AAelyraPlayerState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAelyraPlayerState, Gold);
    DOREPLIFETIME(AAelyraPlayerState, CarriedItemIds);
    DOREPLIFETIME(AAelyraPlayerState, EquippedItemIds);
    DOREPLIFETIME(AAelyraPlayerState, StoredItemIds);
    DOREPLIFETIME(AAelyraPlayerState, DeathCount);
    DOREPLIFETIME(AAelyraPlayerState, bHasRebirthSeal);
}
