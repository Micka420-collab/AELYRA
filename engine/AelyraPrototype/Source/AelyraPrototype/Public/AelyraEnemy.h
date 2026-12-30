#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "AelyraEnemy.generated.h"

UCLASS(Blueprintable)
class AELYRAPROTOTYPE_API AAelyraEnemy : public ACharacter
{
    GENERATED_BODY()

public:
    AAelyraEnemy();

    virtual void BeginPlay() override;

    virtual float TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

    UFUNCTION(BlueprintCallable, Category = "Aelyra|Combat")
    void ReceiveAelyraDamage(float DamageAmount, AActor* DamageCauser);

    UFUNCTION(BlueprintPure, Category = "Aelyra|Combat")
    float GetHealth() const { return Health; }

    UFUNCTION(BlueprintPure, Category = "Aelyra|Combat")
    bool IsDefeated() const { return bDefeated; }

protected:
    UPROPERTY(EditAnywhere, BlueprintReadWrite, ReplicatedUsing = OnRep_Health, Category = "Aelyra|Combat")
    float Health = 100.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Combat")
    float MaxHealth = 100.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Reward")
    int32 DefeatGoldReward = 15;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Reward")
    FName DefeatItemReward;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Story")
    FName CompletionObjectiveId;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|AI")
    float DetectionRadius = 1400.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|AI")
    float AttackRange = 180.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|AI")
    float AttackDamage = 10.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|AI")
    float AttackCooldownSeconds = 1.2f;

    UPROPERTY(ReplicatedUsing = OnRep_Defeated, BlueprintReadOnly, Category = "Aelyra|Combat")
    bool bDefeated = false;

    UFUNCTION()
    void OnRep_Defeated();

    UFUNCTION()
    void OnRep_Health();

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Combat")
    void BP_OnDefeated();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
    void UpdateAI();

    FTimerHandle AIThinkTimer;
    double LastAttackSeconds = -1000.0;
};
