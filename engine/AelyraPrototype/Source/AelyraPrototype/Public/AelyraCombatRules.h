#pragma once

#include "CoreMinimal.h"

namespace AelyraRules
{
    enum class EDeathLossPolicy : uint8
    {
        Retain,
        Lose,
        ProtectedOnce
    };

    struct FDeathInventoryPolicy
    {
        EDeathLossPolicy EquippedItems = EDeathLossPolicy::Lose;
        EDeathLossPolicy CarriedInventory = EDeathLossPolicy::Lose;
        EDeathLossPolicy StoredItems = EDeathLossPolicy::Retain;
        EDeathLossPolicy BankGold = EDeathLossPolicy::Retain;
        bool bRebirthSealConsumed = false;
    };

    inline bool CanLoseCarriedItems(const FDeathInventoryPolicy& Policy)
    {
        return Policy.CarriedInventory == EDeathLossPolicy::Lose && !Policy.bRebirthSealConsumed;
    }

    inline void ConsumeRebirthSeal(FDeathInventoryPolicy& Policy)
    {
        Policy.bRebirthSealConsumed = true;
    }

    inline bool IsAttackReady(const double NowSeconds, const double LastAttackSeconds, const float CooldownSeconds)
    {
        return NowSeconds - LastAttackSeconds >= static_cast<double>(CooldownSeconds);
    }
}
