// Ce que les animations ont besoin de savoir, et rien d'autre. Astra dérive son Blueprint d'animation de cette classe.
#pragma once
#include "Animation/AnimInstance.h"
#include "AelyraAnimInstance.generated.h"

class AAelyraBody;

UCLASS()
class AELYRARUNTIME_API UAelyraAnimInstance : public UAnimInstance
{
	GENERATED_BODY()
public:
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector Velocity = FVector::ZeroVector;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Speed = 0;       // au sol, cm/s
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Direction = 0;   // degrés entre le corps et sa marche
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bMoving = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bSprinting = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bFalling = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bLunging = false;  // esquive, charge ou bond
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bFighting = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bAlive = true;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bStunned = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bGuarding = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Casting;          // technique en cours
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Kind;             // classe, donc arme, ou créature

	virtual void NativeUpdateAnimation(float DeltaSeconds) override;
};
