#include "AelyraEnemy.h"

#include "AelyraGameState.h"
#include "AelyraPlayerState.h"
#include "AIController.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Controller.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"

AAelyraEnemy::AAelyraEnemy()
{
    GetCapsuleComponent()->InitCapsuleSize(42.0f, 96.0f);
    AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
    SetReplicates(true);
}

void AAelyraEnemy::BeginPlay()
{
    Super::BeginPlay();
    if (HasAuthority())
    {
        Health = MaxHealth;
        if (!GetController())
        {
            SpawnDefaultController();
        }
        GetWorldTimerManager().SetTimer(AIThinkTimer, this, &AAelyraEnemy::UpdateAI, 0.25f, true, 0.25f);
    }
}

float AAelyraEnemy::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
    const float AppliedDamage = Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);
    const bool bWasDefeated = bDefeated;
    ReceiveAelyraDamage(AppliedDamage, DamageCauser);

    if (!bWasDefeated && bDefeated && EventInstigator)
    {
        if (AAelyraPlayerState* AelyraState = Cast<AAelyraPlayerState>(EventInstigator->PlayerState))
        {
            AelyraState->AddGold(DefeatGoldReward);
            if (!DefeatItemReward.IsNone())
            {
                AelyraState->GrantItem(DefeatItemReward);
            }
        }
    }
    return AppliedDamage;
}

void AAelyraEnemy::ReceiveAelyraDamage(float DamageAmount, AActor* DamageCauser)
{
    if (!HasAuthority() || bDefeated || DamageAmount <= 0.0f)
    {
        return;
    }

    Health = FMath::Clamp(Health - DamageAmount, 0.0f, MaxHealth);
    if (Health <= 0.0f)
    {
        bDefeated = true;
        if (!CompletionObjectiveId.IsNone())
        {
            if (AAelyraGameState* AelyraState = GetWorld()->GetGameState<AAelyraGameState>())
            {
                AelyraState->CompleteObjective(CompletionObjectiveId);
            }
        }
        OnRep_Defeated();
        BP_OnDefeated();
        SetActorEnableCollision(false);
        GetWorldTimerManager().ClearTimer(AIThinkTimer);
        if (AAIController* AIController = Cast<AAIController>(GetController()))
        {
            AIController->StopMovement();
        }
    }
}

void AAelyraEnemy::OnRep_Defeated()
{
    if (bDefeated)
    {
        SetActorEnableCollision(false);
    }
}

void AAelyraEnemy::OnRep_Health()
{
    Health = FMath::Clamp(Health, 0.0f, MaxHealth);
}

void AAelyraEnemy::UpdateAI()
{
    if (!HasAuthority() || bDefeated || !GetWorld())
    {
        return;
    }

    APawn* Target = UGameplayStatics::GetPlayerPawn(this, 0);
    if (!Target || Target == this)
    {
        return;
    }

    const float Distance = FVector::Dist(GetActorLocation(), Target->GetActorLocation());
    if (Distance > DetectionRadius)
    {
        if (AAIController* AIController = Cast<AAIController>(GetController()))
        {
            AIController->StopMovement();
        }
        return;
    }

    if (AAIController* AIController = Cast<AAIController>(GetController()))
    {
        if (Distance > AttackRange)
        {
            AIController->MoveToActor(Target, AttackRange * 0.75f);
        }
        else
        {
            AIController->StopMovement();
            const double Now = GetWorld()->GetTimeSeconds();
            if (Now - LastAttackSeconds >= static_cast<double>(AttackCooldownSeconds))
            {
                LastAttackSeconds = Now;
                UGameplayStatics::ApplyDamage(Target, AttackDamage, GetController(), this, UDamageType::StaticClass());
            }
        }
    }
}

void AAelyraEnemy::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAelyraEnemy, Health);
    DOREPLIFETIME(AAelyraEnemy, bDefeated);
}
