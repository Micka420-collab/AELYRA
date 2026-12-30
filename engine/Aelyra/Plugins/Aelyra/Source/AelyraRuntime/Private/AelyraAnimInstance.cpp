#include "AelyraAnimInstance.h"

#include "AelyraBody.h"
#include "AelyraCombatComponent.h"
#include "AelyraMovementComponent.h"

void UAelyraAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	const AAelyraBody* Body = Cast<AAelyraBody>(TryGetPawnOwner());
	if (!Body) return;
	const UAelyraMovementComponent* Move = Body->GetMovement();
	const UAelyraCombatComponent* Combat = Body->GetCombat();
	Velocity = Body->GetVelocity();
	Speed = float(Velocity.Size2D());
	bMoving = Speed > 5;
	Direction = bMoving ? float(FMath::FindDeltaAngleDegrees(Body->GetActorRotation().Yaw, Velocity.Rotation().Yaw)) : 0.f;
	bSprinting = Move->IsSprinting();
	bFalling = Move->IsFalling();
	bLunging = Move->IsLunging();
	bFighting = Combat->bFighting;
	bAlive = Combat->bAlive;
	bStunned = Combat->HasStatus(EAelyraStatus::Stun);
	bGuarding = Combat->HasStatus(EAelyraStatus::Guard);
	Casting = Combat->Casting.Ability;
	Kind = Combat->Kind;
}
