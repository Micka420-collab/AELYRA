#include "AelyraCameraArm.h"

#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraPlayerController.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "Interface/AelyraReglages.h"

THIRD_PARTY_INCLUDES_START
#include "camera/rig.h"
THIRD_PARTY_INCLUDES_END

struct FAelyraCameraBody { aelyra::camera::Rig Rig; aelyra::camera::Settings Settings; };

UAelyraCameraArm::UAelyraCameraArm() : Body(MakePimpl<FAelyraCameraBody>()) {}

void UAelyraCameraArm::Shake(const FVector& Eye, const FVector& Aim, float Roll, float Narrow)
{
	Push = Eye;
	Turn = Aim;
	Tilt = Roll;
	Squeeze = FMath::Clamp(Narrow, 0.f, .5f);
}

void UAelyraCameraArm::Cut() { Body->Rig.cut(); }

void UAelyraCameraArm::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	// Personne ne regarde par le corps d'un autre joueur : rien à placer.
	if (GetOwnerRole() == ROLE_SimulatedProxy) { UActorComponent::TickComponent(DeltaTime, TickType, ThisTickFunction); return; }
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
}

void UAelyraCameraArm::UpdateDesiredArmLocation(bool bDoTrace, bool, bool, float DeltaTime)
{
	AAelyraCharacter* Owner = Cast<AAelyraCharacter>(GetOwner());
	const APlayerController* Who = Owner ? Cast<APlayerController>(Owner->GetController()) : nullptr;
	if (!Who || !Who->IsLocalController()) return Super::UpdateDesiredArmLocation(false, false, false, DeltaTime);

	const FRotator Look = GetTargetRotation();
	const auto ToVec = [](const FVector& V) { return aelyra::body::Vec{V.X, V.Y, V.Z}; };
	aelyra::camera::Settings& Taste = Body->Settings;
	Taste.arm = TargetArmLength;
	Taste.aside = SocketOffset.Y;
	Taste.above = SocketOffset.Z;
	const UAelyraMovementComponent* Legs = Owner->GetMovement();
	aelyra::camera::Scene Now;
	Now.dt = DeltaTime;
	Now.at = ToVec(GetComponentLocation() + TargetOffset);
	Now.yaw = FMath::DegreesToRadians(Look.Yaw);
	Now.pitch = FMath::DegreesToRadians(FRotator::NormalizeAxis(Look.Pitch));
	Now.grounded = Legs->IsMovingOnGround();
	Now.sprinting = Legs->IsSprinting() && Legs->Velocity.SizeSquared2D() > FMath::Square(Legs->GetWalk());
	Now.dashing = Legs->IsLunging();
	Now.eyes = bEyes;
	Now.eyes_up = Owner->BaseEyeHeight;
	const AAelyraPlayerController* Player = Cast<AAelyraPlayerController>(Who);
	if (const AAelyraBody* Foe = Player ? Player->GetTarget() : nullptr)
	{
		const USkeletalMeshComponent* Model = Foe->GetMesh();
		const double Feet = Foe->GetActorLocation().Z - Foe->GetSimpleCollisionHalfHeight();
		Now.foe = FMath::Max(Foe->GetSimpleCollisionHalfHeight() * 2., Model && Model->GetSkeletalMeshAsset() ? Model->Bounds.GetBox().Max.Z - Feet : 0);
		Now.apart = FVector::Dist2D(Foe->GetActorLocation(), Owner->GetActorLocation());
	}
	const UAelyraReglages* Choices = ULocalPlayer::GetSubsystem<UAelyraReglages>(Who->GetLocalPlayer());
	Now.calm = Choices && Choices->IsOn(TEXT("mouvements"));
	Now.jolt = ToVec(Push);

	// Un autre joueur, une créature ou un corps à terre passent devant l'œil sans ramener la caméra : en mêlée, elle ne cesserait de sauter.
	FCollisionQueryParams Query(SCENE_QUERY_STAT(AelyraCamera), false, Owner);
	FCollisionResponseParams Answers(ECR_Block);
	Answers.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	Answers.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);
	const UWorld* World = GetWorld();
	const auto Free = [&](const aelyra::body::Vec& From, const aelyra::body::Vec& To) -> double
	{
		FHitResult Hit;
		if (!World->SweepSingleByChannel(Hit, FVector(From.x, From.y, From.z), FVector(To.x, To.y, To.z), FQuat::Identity, ProbeChannel, FCollisionShape::MakeSphere(ProbeSize), Query, Answers)) return 1;
		return Hit.bStartPenetrating ? 0 : Hit.Time;
	};
	const aelyra::camera::View& Seen = Body->Rig.step(Taste, Now, bDoTrace ? aelyra::camera::Free(Free) : aelyra::camera::Free());

	const FVector Eye(Seen.eye.x, Seen.eye.y, Seen.eye.z);
	FRotator Way = Look;
	if (!Push.IsZero() || !Turn.IsZero()) Way = (Look.Vector() * FMath::Max(TargetArmLength, 100.f) + Turn - Push).Rotation();
	Way.Roll += Tilt;
	const FTransform Place = FTransform(Way, Eye).GetRelativeTransform(GetComponentTransform());
	RelativeSocketLocation = Place.GetLocation();
	RelativeSocketRotation = Place.GetRotation();
	UpdateChildTransforms();
	for (USceneComponent* Child : GetAttachChildren())
		if (UCameraComponent* Lens = Cast<UCameraComponent>(Child))
			Lens->SetFieldOfView((CastChecked<UCameraComponent>(Lens->GetArchetype())->FieldOfView + Seen.widen) * (1 - Squeeze));
	Owner->Veil(Seen.hide);
	Push = Turn = FVector::ZeroVector;
	Tilt = Squeeze = 0;
}
