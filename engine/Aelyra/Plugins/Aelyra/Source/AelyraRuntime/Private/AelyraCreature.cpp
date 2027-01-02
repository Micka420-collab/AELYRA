#include "AelyraCreature.h"

#include "AelyraCombatComponent.h"
#include "AelyraData.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraRealmSubsystem.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "NavigationSystem.h"
#include "Navigation/CrowdFollowingComponent.h"
#include "Navigation/PathFollowingComponent.h"
#include "Net/UnrealNetwork.h"

using namespace AelyraNative;

AAelyraCreature::AAelyraCreature(const FObjectInitializer& Init) : Super(Init)
{
	AIControllerClass = AAelyraCreatureController::StaticClass();
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	SetNetUpdateFrequency(20);
	GetMovement()->GestureTurn = 900;
	SetNetCullDistanceSquared(FMath::Square(9000.f));
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
}

void AAelyraCreature::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(AAelyraCreature, Build, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(AAelyraCreature, bAlly, COND_InitialOnly);
}

void AAelyraCreature::SetBuild(float Radius, bool bFriend)
{
	Build = Radius;
	bAlly = bFriend;
	OnRep_Build();
}

void AAelyraCreature::OnRep_Build()
{
	const float Radius = FMath::Clamp(Build, 20.f, 400.f);
	const float Before = GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight(), Half = FMath::Max(Radius, 60.f);
	GetCapsuleComponent()->SetCapsuleSize(Radius, Half);
	// La capsule change de taille, pas le modèle : ses pieds restent au sol.
	GetMesh()->AddRelativeLocation(FVector(0, 0, Before - Half));
	CacheInitialMeshOffset(GetMesh()->GetRelativeLocation(), GetMesh()->GetRelativeRotation());
	if (HasActorBegunPlay()) Settle();
}

FText AAelyraCreature::Title() const { return FAelyraData::CreatureName(GetCombat()->Kind); }

void AAelyraCreature::Drive(const UAelyraRealmSubsystem& Zone)
{
	AAelyraCreatureController* Mind = Cast<AAelyraCreatureController>(GetController());
	const aelyra::Realm* Realm = Zone.GetRealm();
	if (!Mind || !Realm) return;
	const uint32 Id = GetCombat()->Id;
	const aelyra::Beast* Beast = Realm->beast(Id);
	if (Beast && Beast->life == aelyra::Life::Returning)
	{
		const FVector Home = ToVector(Beast->home);
		Mind->Go(nullptr, Home, (Home - GetActorLocation()).GetSafeNormal2D());
		return;
	}
	const aelyra::Unit* Unit = Realm->unit(Id);
	const AActor* Prey = Unit && Unit->focus ? Zone.Find(Realm->id_of(Unit->focus)) : nullptr;
	if (!Unit || !Unit->alive || (Unit->wx == 0 && Unit->wy == 0))
	{
		Mind->Halt();
		if (!Unit || !Unit->alive) return;
		// Pendant un geste, le déplacement tourne déjà le corps vers le coup annoncé.
		if (Prey) GetMovement()->Face(Prey->GetActorLocation(), .15f);
		return;
	}
	Mind->Go(const_cast<AActor*>(Prey), GetActorLocation(), FVector(Unit->wx, Unit->wy, 0));
}

// ---------------------------------------------------------------- contrôleur

AAelyraCreatureController::AAelyraCreatureController(const FObjectInitializer& Init) : Super(Init.SetDefaultSubobjectClass<UCrowdFollowingComponent>(TEXT("PathFollowingComponent")))
{
	PrimaryActorTick.bCanEverTick = true;
	bSetControlRotationFromPawnOrientation = false;
}

void AAelyraCreatureController::Go(AActor* Goal, const FVector& Point, const FVector& Way)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(GetWorld());
	const bool bMap = Nav && Nav->GetMainNavData();
	const bool bIdle = GetMoveStatus() == EPathFollowingStatus::Idle;
	// Suivre un acteur se recalcule tout seul dans Unreal : on ne redemande un chemin que si la cible change ou si l'on s'est arrêté.
	if (bMap && Now >= NextPath && (bIdle || Heading != Goal))
	{
		NextPath = Now + .5;
		Heading = Goal;
		const EPathFollowingRequestResult::Type Asked = Goal ? MoveToActor(Goal, 5, false) : MoveToLocation(Point, 40, false);
		bPath = Asked != EPathFollowingRequestResult::Failed;
	}
	Straight = bMap && bPath && GetMoveStatus() == EPathFollowingStatus::Moving ? FVector::ZeroVector : Way;
}

void AAelyraCreatureController::Halt()
{
	Straight = FVector::ZeroVector;
	if (GetMoveStatus() != EPathFollowingStatus::Idle) StopMovement();
	Heading = nullptr;
}

void AAelyraCreatureController::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	// La zone pense vingt fois par seconde, le corps avance à chaque image.
	if (APawn* Body = GetPawn(); Body && !Straight.IsZero()) Body->AddMovementInput(Straight);
}
