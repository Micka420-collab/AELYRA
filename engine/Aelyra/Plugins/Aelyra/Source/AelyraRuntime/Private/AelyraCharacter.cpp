#include "AelyraCharacter.h"

#include "AelyraCombatComponent.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/PlayerState.h"
#include "GameFramework/SpringArmComponent.h"

namespace
{
	const float Shoulder = 420;
	const FVector Aside(0, 40, 60);
}

AAelyraCharacter::AAelyraCharacter(const FObjectInitializer& Init) : Super(Init)
{
	GetCapsuleComponent()->InitCapsuleSize(35, 90);
	GetMesh()->SetRelativeLocation(FVector(0, 0, -90));
	Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
	Arm->SetupAttachment(RootComponent);
	Arm->TargetArmLength = Shoulder;
	Arm->SocketOffset = Aside;
	Arm->bUsePawnControlRotation = true;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(Arm, USpringArmComponent::SocketName);
}

void AAelyraCharacter::SwitchView()
{
	bEyes = !bEyes;
	Arm->TargetArmLength = bEyes ? 0 : Shoulder;
	Arm->SocketOffset = bEyes ? FVector::ZeroVector : Aside;
	Arm->SetRelativeLocation(FVector(0, 0, bEyes ? BaseEyeHeight : 0));
	// Vu de l'intérieur, son propre corps boucherait la vue. Son ombre et ce que voient les autres ne changent pas.
	for (UPrimitiveComponent* Part : TInlineComponentArray<UPrimitiveComponent*>(this)) Part->SetOwnerNoSee(bEyes);
}

void AAelyraCharacter::PossessedBy(AController* NewController)
{
	Super::PossessedBy(NewController);
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	// Seul en jeu ou hôte d'une partie, le joueur reçoit son corps avant l'ouverture de la zone : elle l'appellera.
	if (Zone && !Zone->Expect(this)) Enter();
}

void AAelyraCharacter::Enter()
{
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	UAelyraProfileComponent* Profile = GetController() ? GetController()->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
	if (!Zone || !Profile || GetCombat()->Id) return;
	FString Why;
	if (Zone->Join(this, Profile->Sheet, Profile, Why)) return;
	UE_LOG(LogAelyra, Warning, TEXT("%s n'entre pas dans la zone : %s"), *GetNameSafe(GetController()), *Why);
	Profile->Answer(TEXT("join"), false, Why, NAME_None);
}

void AAelyraCharacter::Quit()
{
	if (UAelyraRealmSubsystem* Zone = HasAuthority() ? UAelyraRealmSubsystem::Get(this) : nullptr) Zone->Leave(this);
}

void AAelyraCharacter::UnPossessed()
{
	Quit();
	Super::UnPossessed();
}

void AAelyraCharacter::EndPlay(const EEndPlayReason::Type Reason)
{
	Quit();
	Super::EndPlay(Reason);
}

// Le moteur détruit un acteur tombé sous la carte : le joueur resterait sans corps.
void AAelyraCharacter::FellOutOfWorld(const UDamageType& Cause)
{
	UAelyraRealmSubsystem* Zone = HasAuthority() ? UAelyraRealmSubsystem::Get(this) : nullptr;
	if (!Zone || !Zone->Rescue(this)) Super::FellOutOfWorld(Cause);
}

FText AAelyraCharacter::Title() const { return GetPlayerState() ? FText::FromString(GetPlayerState()->GetPlayerName()) : Super::Title(); }
