#include "AelyraGameState.h"

#include "Net/UnrealNetwork.h"

void AAelyraGameState::SetStoryBeat(FName NewStoryBeat)
{
    if (!HasAuthority() || NewStoryBeat.IsNone() || StoryBeat == NewStoryBeat)
    {
        return;
    }

    StoryBeat = NewStoryBeat;
    BP_OnStoryBeatChanged(StoryBeat);
}

bool AAelyraGameState::CompleteObjective(FName ObjectiveId)
{
    if (!HasAuthority() || ObjectiveId.IsNone() || CompletedObjectives.Contains(ObjectiveId))
    {
        return false;
    }

    CompletedObjectives.Add(ObjectiveId);
    BP_OnObjectiveCompleted(ObjectiveId);
    return true;
}

bool AAelyraGameState::HasCompletedObjective(FName ObjectiveId) const
{
    return !ObjectiveId.IsNone() && CompletedObjectives.Contains(ObjectiveId);
}

void AAelyraGameState::SetWorldThreat(float NewThreat)
{
    if (!HasAuthority())
    {
        return;
    }

    WorldThreat = FMath::Clamp(NewThreat, 0.0f, 1.0f);
    BP_OnWorldThreatChanged(WorldThreat);
}

void AAelyraGameState::OnRep_StoryBeat()
{
    BP_OnStoryBeatChanged(StoryBeat);
}

void AAelyraGameState::OnRep_WorldThreat()
{
    BP_OnWorldThreatChanged(WorldThreat);
}

void AAelyraGameState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAelyraGameState, StoryBeat);
    DOREPLIFETIME(AAelyraGameState, CompletedObjectives);
    DOREPLIFETIME(AAelyraGameState, WorldThreat);
}
