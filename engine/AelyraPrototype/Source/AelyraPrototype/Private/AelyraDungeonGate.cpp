#include "AelyraDungeonGate.h"

#include "AelyraGameState.h"
#include "Components/StaticMeshComponent.h"
#include "Net/UnrealNetwork.h"

AAelyraDungeonGate::AAelyraDungeonGate()
{
    Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DungeonGateMesh"));
    SetRootComponent(Mesh);
    Mesh->SetCollisionProfileName(TEXT("BlockAll"));
    SetReplicates(true);
}

void AAelyraDungeonGate::Interact_Implementation(AActor* InstigatorActor)
{
    if (!HasAuthority() || bOpen)
    {
        return;
    }

    const AAelyraGameState* AelyraState = GetWorld() ? GetWorld()->GetGameState<AAelyraGameState>() : nullptr;
    if (!AelyraState || (!RequiredObjectiveId.IsNone() && !AelyraState->HasCompletedObjective(RequiredObjectiveId)))
    {
        return;
    }

    bOpen = true;
    OnRep_Open();
    if (AAelyraGameState* MutableState = GetWorld()->GetGameState<AAelyraGameState>())
    {
        MutableState->SetStoryBeat(OpenStoryBeatId);
    }
    BP_OnOpened(InstigatorActor);
}

void AAelyraDungeonGate::OnRep_Open()
{
    if (bOpen)
    {
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetRelativeLocation(OpenOffset);
    }
}

void AAelyraDungeonGate::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAelyraDungeonGate, bOpen);
}
