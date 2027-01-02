#include "AelyraBody.h"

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
	const bool bDressed = GetMesh() && GetMesh()->GetSkeletalMeshAsset();
	Stand->SetVisibility(!bDressed);
	Combat->OnVitals.AddDynamic(this, &AAelyraBody::Settle);
	Settle();
	if (GetNetMode() == NM_DedicatedServer) return;
	if (UClass* Kind = GetDefault<UAelyraSettings>()->Effects.LoadSynchronous())
	{
		UActorComponent* Effects = NewObject<UActorComponent>(this, Kind, NAME_None, RF_Transient);
		Effects->RegisterComponent();
	}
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
}

UAelyraMovementComponent* AAelyraBody::GetMovement() const { return CastChecked<UAelyraMovementComponent>(GetCharacterMovement()); }
FText AAelyraBody::Title() const { return FText::FromName(Combat->Kind); }
FVector AAelyraBody::Feet() const { return GetActorLocation() - FVector(0, 0, GetCapsuleComponent()->GetScaledCapsuleHalfHeight()); }

void AAelyraBody::Show(const FAelyraCue& Cue)
{
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	if (const UAelyraPresentation* Looks = Zone ? Zone->GetLooks() : nullptr) Looks->Play(this, Cue);
	OnShown(Cue);
}
