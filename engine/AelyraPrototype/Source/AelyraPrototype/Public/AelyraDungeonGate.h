#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AelyraInteractable.h"
#include "AelyraDungeonGate.generated.h"

class UStaticMeshComponent;

/** Objective-gated dungeon entrance used by the Aube-Rive critical path. */
UCLASS(Blueprintable)
class AELYRAPROTOTYPE_API AAelyraDungeonGate : public AActor, public IAelyraInteractable
{
    GENERATED_BODY()

public:
    AAelyraDungeonGate();

    virtual void Interact_Implementation(AActor* InstigatorActor) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    UFUNCTION(BlueprintPure, Category = "Aelyra|Gate")
    bool IsOpen() const { return bOpen; }

protected:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra|Gate")
    TObjectPtr<UStaticMeshComponent> Mesh;

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Gate")
    FName RequiredObjectiveId = TEXT("defeat_ruins_guardian");

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Gate")
    FName OpenStoryBeatId = TEXT("dungeon_threshold");

    UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "Aelyra|Gate")
    FVector OpenOffset = FVector(0.0f, 0.0f, 500.0f);

    UPROPERTY(ReplicatedUsing = OnRep_Open, BlueprintReadOnly, Category = "Aelyra|Gate")
    bool bOpen = false;

    UFUNCTION()
    void OnRep_Open();

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Gate")
    void BP_OnOpened(AActor* InstigatorActor);
};
