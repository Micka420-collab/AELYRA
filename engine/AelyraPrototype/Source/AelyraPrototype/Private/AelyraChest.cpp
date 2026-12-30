#include "AelyraChest.h"

#include "Components/StaticMeshComponent.h"
#include "AelyraPlayerState.h"
#include "GameFramework/Controller.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"

AAelyraChest::AAelyraChest()
{
    Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ChestMesh"));
    SetRootComponent(Mesh);
    Mesh->SetCollisionProfileName(TEXT("BlockAll"));
    SetReplicates(true);
}

void AAelyraChest::Interact_Implementation(AActor* InstigatorActor)
{
    if (!HasAuthority() || bOpened)
    {
        return;
    }

    bOpened = true;

    AController* RewardController = Cast<AController>(InstigatorActor);
    if (!RewardController)
    {
        if (const APawn* InstigatorPawn = Cast<APawn>(InstigatorActor))
        {
            RewardController = InstigatorPawn->GetController();
        }
    }
    if (RewardController)
    {
        if (AAelyraPlayerState* AelyraState = Cast<AAelyraPlayerState>(RewardController->PlayerState))
        {
            AelyraState->AddGold(GoldReward);
            AelyraState->GrantItem(RewardId);
        }
    }

    BP_OnOpened(InstigatorActor, RewardId, GoldReward);
    OnRep_Opened();
}

void AAelyraChest::OnRep_Opened()
{
    if (bOpened)
    {
        SetActorEnableCollision(false);
    }
}

void AAelyraChest::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAelyraChest, bOpened);
}
