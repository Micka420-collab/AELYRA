#include "AelyraStoryTrigger.h"

#include "AelyraCharacter.h"
#include "AelyraGameState.h"
#include "Components/BoxComponent.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"

AAelyraStoryTrigger::AAelyraStoryTrigger()
{
    TriggerVolume = CreateDefaultSubobject<UBoxComponent>(TEXT("StoryTriggerVolume"));
    SetRootComponent(TriggerVolume);
    TriggerVolume->SetBoxExtent(FVector(220.0f, 220.0f, 160.0f));
    TriggerVolume->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    TriggerVolume->SetCollisionResponseToAllChannels(ECR_Ignore);
    TriggerVolume->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
    SetReplicates(true);
}

void AAelyraStoryTrigger::BeginPlay()
{
    Super::BeginPlay();
    TriggerVolume->OnComponentBeginOverlap.AddDynamic(this, &AAelyraStoryTrigger::HandleBeginOverlap);
}

void AAelyraStoryTrigger::HandleBeginOverlap(UPrimitiveComponent* OverlappedComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
    TriggerForActor(OtherActor);
}

bool AAelyraStoryTrigger::TriggerForActor(AActor* OtherActor)
{
    if (!HasAuthority() || bTriggered || !IsValid(Cast<APawn>(OtherActor)))
    {
        return false;
    }

    AAelyraGameState* AelyraState = GetWorld() ? GetWorld()->GetGameState<AAelyraGameState>() : nullptr;
    if (!AelyraState)
    {
        return false;
    }

    if (!StoryBeatId.IsNone())
    {
        AelyraState->SetStoryBeat(StoryBeatId);
    }
    if (!ObjectiveId.IsNone())
    {
        AelyraState->CompleteObjective(ObjectiveId);
    }

    if (bSetsCheckpoint)
    {
        if (AAelyraCharacter* AelyraCharacter = Cast<AAelyraCharacter>(OtherActor))
        {
            AelyraCharacter->SetCheckpointHere();
        }
    }

    bTriggered = true;
    BP_OnTriggered(OtherActor, StoryBeatId, ObjectiveId);
    if (bOneShot)
    {
        TriggerVolume->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    return true;
}

void AAelyraStoryTrigger::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAelyraStoryTrigger, bTriggered);
}
