#pragma once

#include "CoreMinimal.h"
#include "InputActionValue.h"
#include "GameFramework/Character.h"
#include "AelyraCharacter.generated.h"

class UCameraComponent;
class UInputAction;
class UInputMappingContext;
class USpringArmComponent;

UCLASS(config = Game)
class AELYRAPROTOTYPE_API AAelyraCharacter : public ACharacter
{
    GENERATED_BODY()

public:
    AAelyraCharacter();

    virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
    virtual void BeginPlay() override;
    virtual float TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

    UFUNCTION(BlueprintCallable, Category = "Aelyra|Combat")
    void PrimaryAttack();

    UFUNCTION(BlueprintCallable, Category = "Aelyra|Interaction")
    void Interact();

    UFUNCTION(BlueprintPure, Category = "Aelyra|Combat")
    bool IsAttackOnCooldown() const;

    UFUNCTION(BlueprintPure, Category = "Aelyra|Combat")
    float GetHealth() const { return Health; }

    UFUNCTION(BlueprintPure, Category = "Aelyra|Combat")
    bool IsDefeated() const { return bDefeated; }

    UFUNCTION(BlueprintCallable, Category = "Aelyra|World")
    void SetCheckpointHere();

protected:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra|Camera")
    TObjectPtr<USpringArmComponent> CameraBoom;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra|Camera")
    TObjectPtr<UCameraComponent> FollowCamera;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Aelyra|Input")
    TObjectPtr<UInputMappingContext> DefaultMappingContext;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Aelyra|Input")
    TObjectPtr<UInputAction> MoveAction;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Aelyra|Input")
    TObjectPtr<UInputAction> LookAction;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Aelyra|Input")
    TObjectPtr<UInputAction> JumpAction;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Aelyra|Input")
    TObjectPtr<UInputAction> AttackAction;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Aelyra|Input")
    TObjectPtr<UInputAction> InteractAction;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Combat")
    float AttackDamage = 25.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Combat")
    float AttackRange = 220.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Combat")
    float AttackCooldownSeconds = 0.45f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Interaction")
    float InteractionRange = 350.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, ReplicatedUsing = OnRep_Health, Category = "Aelyra|Combat")
    float Health = 100.0f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra|Combat")
    float MaxHealth = 100.0f;

    UPROPERTY(ReplicatedUsing = OnRep_Defeated, BlueprintReadOnly, Category = "Aelyra|Combat")
    bool bDefeated = false;

    UFUNCTION(Server, Reliable)
    void ServerPrimaryAttack();

    UFUNCTION(Server, Reliable)
    void ServerInteract(AActor* TargetActor);

    UFUNCTION()
    void OnRep_Health();

    UFUNCTION()
    void OnRep_Defeated();

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|Combat")
    void BP_OnDefeated();

    UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra|World")
    void BP_OnRespawned();

    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
    double LastAttackSeconds = -1000.0;

    void Move(const FInputActionValue& Value);
    void Look(const FInputActionValue& Value);
    void JumpStarted(const FInputActionValue& Value);
    void MoveForwardLegacy(float Value);
    void MoveRightLegacy(float Value);
    void LookRightLegacy(float Value);
    void LookUpLegacy(float Value);
    void PerformPrimaryAttack();
    void PerformInteraction(AActor* TargetActor);
    AActor* FindInteractableInFront() const;
    void RespawnAtCheckpoint();

    FTimerHandle RespawnTimer;
    FVector CheckpointLocation = FVector::ZeroVector;
};
