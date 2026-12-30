#include "AelyraCombatRules.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraRiskPolicyTest, "Aelyra.Rules.RiskPolicy", EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::ProductFilter)

bool FAelyraRiskPolicyTest::RunTest(const FString& Parameters)
{
    AelyraRules::FDeathInventoryPolicy Policy;
    TestTrue(TEXT("equipped items are lost in a risk death"), Policy.EquippedItems == AelyraRules::EDeathLossPolicy::Lose);
    TestTrue(TEXT("stored items are retained"), Policy.StoredItems == AelyraRules::EDeathLossPolicy::Retain);
    TestTrue(TEXT("carried items can be lost before seal use"), AelyraRules::CanLoseCarriedItems(Policy));

    AelyraRules::ConsumeRebirthSeal(Policy);
    TestTrue(TEXT("rebirth seal is consumed exactly once"), Policy.bRebirthSealConsumed);
    TestFalse(TEXT("carried items are protected after seal use"), AelyraRules::CanLoseCarriedItems(Policy));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraAttackCooldownTest, "Aelyra.Rules.AttackCooldown", EAutomationTestFlags::ApplicationContextMask | EAutomationTestFlags::ProductFilter)

bool FAelyraAttackCooldownTest::RunTest(const FString& Parameters)
{
    TestTrue(TEXT("attack is ready before first use"), AelyraRules::IsAttackReady(1.0, 0.0, 0.45f));
    TestFalse(TEXT("attack is blocked during cooldown"), AelyraRules::IsAttackReady(1.20, 1.0, 0.45f));
    TestTrue(TEXT("attack is ready at cooldown boundary"), AelyraRules::IsAttackReady(1.45, 1.0, 0.45f));
    return true;
}

#endif
