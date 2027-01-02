#include "AelyraCharacter.h"

#include "AelyraCameraArm.h"
#include "AelyraCombatComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/PlayerState.h"
#include "Net/Core/PushModel/PushModel.h"
#include "Net/UnrealNetwork.h"

namespace
{
	const float Shoulder = 420;
	const FVector Aside(0, 40, 60);
}

AAelyraCharacter::AAelyraCharacter(const FObjectInitializer& Init) : Super(Init)
{
	GetCapsuleComponent()->InitCapsuleSize(35, 90);
	GetMesh()->SetRelativeLocation(FVector(0, 0, -90));
	Arm = CreateDefaultSubobject<UAelyraCameraArm>(TEXT("Arm"));
	Arm->SetupAttachment(RootComponent);
	Arm->TargetArmLength = Shoulder;
	Arm->SocketOffset = Aside;
	Arm->bUsePawnControlRotation = true;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(Arm, USpringArmComponent::SocketName);
}

void AAelyraCharacter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	FDoRepLifetimeParams All;
	All.bIsPushBased = true;
	DOREPLIFETIME_WITH_PARAMS_FAST(AAelyraCharacter, Guise, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(AAelyraCharacter, Absent, All);
}

void AAelyraCharacter::BeginPlay()
{
	if (HasAuthority()) GetCombat()->OnKind.AddDynamic(this, &AAelyraCharacter::Recognize);
	Super::BeginPlay();
}

void AAelyraCharacter::Recognize()
{
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	const aelyra::Hero* Known = Zone && Zone->GetRealm() ? Zone->GetRealm()->hero(GetCombat()->Id) : nullptr;
	if (!Known) return;
	FAelyraGuise Now;
	Now.Hero = AelyraNative::ToName(Known->record->hero);
	Now.School = AelyraNative::ToName(Known->record->class_id);
	const std::string& Bytes = Known->record->look;
	Now.Look.Append(reinterpret_cast<const uint8*>(Bytes.data()), int32(Bytes.size()));
	if (Guise == Now) return;
	Guise = MoveTemp(Now);
	MARK_PROPERTY_DIRTY_FROM_NAME(AAelyraCharacter, Guise, this);
	OnRep_Guise();
}

void AAelyraCharacter::OnRep_Guise()
{
	Outfit();
	OnLook.Broadcast();
}

void AAelyraCharacter::SwitchView()
{
	bEyes = !bEyes;
	Arm->SetEyes(bEyes);
}

// Vu de l'intérieur, son propre corps boucherait la vue. Son ombre et ce que voient les autres ne changent pas.
void AAelyraCharacter::Veil(bool bOn)
{
	if (bVeiled == bOn) return;
	bVeiled = bOn;
	for (UPrimitiveComponent* Part : TInlineComponentArray<UPrimitiveComponent*>(this)) Part->SetOwnerNoSee(bOn);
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
	if (!Zone || !Profile || Zone->Reclaim(this, Profile) || GetCombat()->Id) return;
	FString Why;
	if (Zone->Join(this, Profile->Sheet, Profile, Why)) return;
	UE_LOG(LogAelyra, Warning, TEXT("%s n'entre pas dans la zone : %s"), *GetNameSafe(GetController()), *Why);
	Profile->Answer(TEXT("join"), false, Why, NAME_None);
}

void AAelyraCharacter::Quit()
{
	if (UAelyraRealmSubsystem* Zone = HasAuthority() ? UAelyraRealmSubsystem::Get(this) : nullptr) Zone->Leave(this);
}

// Sans connexion, un corps garde son poids : il finit sa chute et l'élan qu'il subissait.
void AAelyraCharacter::SetAbsent(const FString& Name)
{
	if (Absent == Name) return;
	Absent = Name;
	MARK_PROPERTY_DIRTY_FROM_NAME(AAelyraCharacter, Absent, this);
	GetCharacterMovement()->bRunPhysicsWithNoController = IsAbsent();
}

void AAelyraCharacter::UnPossessed()
{
	if (const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this); !Zone || !Zone->IsAbandoned(this)) Quit();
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

FText AAelyraCharacter::Title() const
{
	if (IsAbsent()) return FText::Format(NSLOCTEXT("Aelyra", "Absent", "{0} (absent)"), FText::FromString(Absent));
	return GetPlayerState() ? FText::FromString(GetPlayerState()->GetPlayerName()) : Super::Title();
}
