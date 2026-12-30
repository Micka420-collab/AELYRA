#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AelyraStoryTrigger.generated.h"

class UBoxComponent;

/** Server-authoritative volume that advances the vertical-slice route. */
UCLASS(Blueprintable)
class AELYRAPROTOTYPE_API AAelyraStoryTrigger : public AActor
{
    GENERATED_BODY()

public:
    AAelyraStoryTrigger();

protected:
    virtual void BeginPlay() override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra|Story")
    TObjectPtr<UBoxComponent> TriggerVolume;

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Story")
    FName StoryBeatId;

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Story")
    FName ObjectiveId;

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Story")
    bool bOneShot = true;

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Story")
    bool bSetsCheckpoint = false;

    UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra|Story")
    bool bTriggered = false;

    UFUNCTION()
    void HandleBeginOverlap(UPrimitiveComponent* OverlappedComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

    UFUNCTION(BlueprintCallable, Category = "Aelyra|Story")
    bool TriggerForActor(AActor* OtherActor);

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Story")
    void BP_OnTriggered(AActor* InstigatorActor, FName InStoryBeatId, FName InObjectiveId);

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
};
