#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "AelyraGameState.generated.h"

/** Replicated story and world state shared by every player in the slice. */
UCLASS(Blueprintable)
class AELYRAPROTOTYPE_API AAelyraGameState : public AGameStateBase
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category = "Aelyra|Story")
    void SetStoryBeat(FName NewStoryBeat);

    UFUNCTION(BlueprintCallable, Category = "Aelyra|Story")
    bool CompleteObjective(FName ObjectiveId);

    UFUNCTION(BlueprintPure, Category = "Aelyra|Story")
    bool HasCompletedObjective(FName ObjectiveId) const;

    UFUNCTION(BlueprintPure, Category = "Aelyra|Story")
    FName GetStoryBeat() const { return StoryBeat; }

    UFUNCTION(BlueprintPure, Category = "Aelyra|World")
    float GetWorldThreat() const { return WorldThreat; }

    UFUNCTION(BlueprintCallable, Category = "Aelyra|World")
    void SetWorldThreat(float NewThreat);

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
    UPROPERTY(ReplicatedUsing = OnRep_StoryBeat, BlueprintReadOnly, Category = "Aelyra|Story")
    FName StoryBeat = TEXT("village_arrival");

    UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra|Story")
    TArray<FName> CompletedObjectives;

    UPROPERTY(ReplicatedUsing = OnRep_WorldThreat, BlueprintReadOnly, Category = "Aelyra|World")
    float WorldThreat = 0.0f;

    UFUNCTION()
    void OnRep_StoryBeat();

    UFUNCTION()
    void OnRep_WorldThreat();

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Story")
    void BP_OnStoryBeatChanged(FName NewStoryBeat);

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Story")
    void BP_OnObjectiveCompleted(FName ObjectiveId);

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|World")
    void BP_OnWorldThreatChanged(float NewThreat);
};
