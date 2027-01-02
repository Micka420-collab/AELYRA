#include "AelyraBody.h"

#include "AelyraAnimInstance.h"
#include "AelyraCombatComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraPresentation.h"
#include "AelyraRealmSubsystem.h"
#include "AelyraSettings.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "PhysicsEngine/PhysicsAsset.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

AAelyraBody::AAelyraBody(const FObjectInitializer& Init) : Super(Init.SetDefaultSubobjectClass<UAelyraMovementComponent>(ACharacter::CharacterMovementComponentName))
{
	Combat = CreateDefaultSubobject<UAelyraCombatComponent>(TEXT("Combat"));
	bUseControllerRotationYaw = false;
	SetNetUpdateFrequency(30);
	// Les corps se traversent. Client et serveur ne voient jamais les autres au même endroit : se bloquer mutuellement ferait
	// corriger la position de chacun à chaque contact. Un trait de vue ne s'arrête pas non plus sur un corps.
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	GetMesh()->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	GetMesh()->bEnableUpdateRateOptimizations = true;
	// Comme tous les modèles faits sur Manny : ils regardent vers Y, l'origine entre les pieds.
	GetMesh()->SetRelativeLocationAndRotation(FVector(0, 0, -GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight()), FRotator(0, -90, 0));
	Stand = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Stand"));
	Stand->SetupAttachment(RootComponent);
	Stand->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Stand->SetCanEverAffectNavigation(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Shape(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (Shape.Succeeded()) Stand->SetStaticMesh(Shape.Object);
}

void AAelyraBody::BeginPlay()
{
	Super::BeginPlay();
	Dressed();
	Combat->OnVitals.AddDynamic(this, &AAelyraBody::Settle);
	Settle();
	if (GetNetMode() == NM_DedicatedServer) return;
	if (UClass* Kind = GetDefault<UAelyraSettings>()->Effects.LoadSynchronous())
	{
		UActorComponent* Effects = NewObject<UActorComponent>(this, Kind, NAME_None, RF_Transient);
		Effects->RegisterComponent();
	}
}

void AAelyraBody::Dressed()
{
	USkeletalMeshComponent* Skin = GetMesh();
	const bool bModel = Skin->GetSkeletalMeshAsset() != nullptr;
	Stand->SetVisibility(!bModel);
	// Un modèle sans animations à lui marche et se bat quand même : les gestes savent tout faire sur un squelette comme celui de Manny.
	if (bModel && !Skin->GetAnimClass() && Skin->GetAnimationMode() == EAnimationMode::AnimationBlueprint && GetNetMode() != NM_DedicatedServer) Skin->SetAnimInstanceClass(UAelyraAnimInstance::StaticClass());
}

// Tant qu'on est au sol, c'est le saut du moteur ; un peu trop tôt ou juste après un bord, le déplacement s'en souvient.
void AAelyraBody::Jump()
{
	Super::Jump();
	GetMovement()->WantJump();
}

bool AAelyraBody::CanJumpWhileFalling() const { return GetMovement()->IsOnLedge(); }

// Sans modèle, on voit au moins qui est à terre.
void AAelyraBody::Settle()
{
	const float Half = GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight(), Radius = GetCapsuleComponent()->GetUnscaledCapsuleRadius();
	Stand->SetRelativeScale3D(FVector(Radius / 50, Radius / 50, Half / 50));
	Stand->SetRelativeRotation(Combat->bAlive ? FRotator::ZeroRotator : FRotator(90, 0, 0));
	Stand->SetRelativeLocation(FVector(0, 0, Combat->bAlive ? 0.f : Radius - Half));

	USkeletalMeshComponent* Skin = GetMesh();
	if (GetNetMode() == NM_DedicatedServer) return;
	if (!Combat->bAlive)
	{
		if (!bFallen && Skin->GetPhysicsAsset() && !GetWorldTimerManager().IsTimerActive(Fall))
			GetWorldTimerManager().SetTimer(Fall, this, &AAelyraBody::Collapse, FMath::Max(FallAfter, .01f), false);
		return;
	}
	GetWorldTimerManager().ClearTimer(Fall);
	if (!bFallen) return;
	// Il se relève : le modèle retourne à sa place sous la capsule.
	bFallen = false;
	Skin->SetAllBodiesSimulatePhysics(false);
	Skin->SetCollisionProfileName(Solid);
	Skin->AttachToComponent(GetCapsuleComponent(), FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	Skin->SetRelativeLocationAndRotation(GetBaseTranslationOffset(), GetBaseRotationOffset());
}

void AAelyraBody::Collapse()
{
	USkeletalMeshComponent* Skin = GetMesh();
	if (Combat->bAlive || bFallen) return;
	bFallen = true;
	Solid = Skin->GetCollisionProfileName();
	Skin->SetCollisionProfileName(TEXT("Ragdoll"));
	Skin->SetAllBodiesSimulatePhysics(true);
	// Il garde l'élan de sa course ; au-delà, ce serait un corps lancé, pas un corps qui tombe.
	Skin->SetAllPhysicsLinearVelocity(GetVelocity().GetClampedToMaxSize(600), false);
}

UAelyraMovementComponent* AAelyraBody::GetMovement() const { return CastChecked<UAelyraMovementComponent>(GetCharacterMovement()); }
FText AAelyraBody::Title() const { return FText::FromName(Combat->Kind); }
FVector AAelyraBody::Feet() const { return GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight()); }

void AAelyraBody::Show(const FAelyraCue& Cue)
{
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	if (const UAelyraPresentation* Looks = Zone ? Zone->GetLooks() : nullptr) Looks->Play(this, Cue);
	Stir(Cue);
	OnShown(Cue);
}

void AAelyraBody::Stir(const FAelyraCue& Cue)
{
	static const FName Damage = TEXT("damage"), Zone = TEXT("zone"), Interrupt = TEXT("interrupt"), Stagger = TEXT("stagger"), Guard = TEXT("guard");
	UAelyraAnimInstance* Moves = Cast<UAelyraAnimInstance>(GetMesh()->GetAnimInstance());
	if (!Moves) return;
	if (Cue.Kind == Guard && Cue.bFlag) return Moves->Parry();
	const bool bHeavy = Cue.Kind == Interrupt || Cue.Kind == Stagger;
	// Un poison ou un sol qui brûle n'ébranle personne : seul un vrai coup se voit.
	if (!bHeavy && (Cue.Kind != Damage || Cue.What.IsNone() || Cue.What == Zone)) return;
	const FVector Way = Cue.Source && Cue.Source != this ? (GetActorLocation() - Cue.Source->GetActorLocation()).GetSafeNormal2D() : -GetActorForwardVector();
	const float Share = Cue.Amount / FMath::Max(Combat->HealthMax, 1.f);
	Moves->Hit(Way, bHeavy ? 1.f : FMath::Clamp(Share * (Cue.bFlag ? 7.f : 5.f), .2f, 1.f), bHeavy);
}
