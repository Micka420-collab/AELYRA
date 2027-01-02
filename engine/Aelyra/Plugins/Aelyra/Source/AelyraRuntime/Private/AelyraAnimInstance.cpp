#include "AelyraAnimInstance.h"

#include "AelyraBody.h"
#include "AelyraCombatComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraPose.h"

FAnimInstanceProxy* UAelyraAnimInstance::CreateAnimInstanceProxy() { return new FAelyraAnimProxy(this); }
void UAelyraAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) { delete static_cast<FAelyraAnimProxy*>(InProxy); }

void UAelyraAnimInstance::Hit(const FVector& Way, float Force, bool bHeavy)
{
	if (Blows.Num() < 8) Blows.Add({Way, Force, bHeavy});  // un corps hors de vue ne les montre pas : inutile de tous les garder
}

const aelyra::gesture::Show& UAelyraAnimInstance::GetShow() const { return GetProxyOnGameThread<FAelyraAnimProxy>().Last(); }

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

	FAelyraAnimProxy& Proxy = GetProxyOnGameThread<FAelyraAnimProxy>();
	const aelyra::gesture::Show& Last = Proxy.Last();
	Showing = Last.gesture ? AelyraNative::ToName(Last.gesture->id) : FName();
	ShowingTime = float(Last.time);
	HipYaw = float(Last.hips);
	bBackward = Last.backward;
	bRightDown = Last.down[0];
	bLeftDown = Last.down[1];
	for (const FBlow& Blow : Blows) Proxy.Hit(Blow.Way, Blow.Force, Blow.bHeavy);
	if (bParry) Proxy.Parry();
	Blows.Reset();
	bParry = false;
	Proxy.Gather(*this, *Body, DeltaSeconds);
}
