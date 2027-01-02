#include "AelyraBody.h"

#include "AelyraAnimInstance.h"
#include "AelyraBeast.h"
#include "AelyraCombatComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraPresentation.h"
#include "AelyraRealmSubsystem.h"
#include "AelyraSettings.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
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
	Combat->OnKind.AddDynamic(this, &AAelyraBody::Outfit);
	Outfit();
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

FName AAelyraBody::Shape() const { return Combat->Kind; }

void AAelyraBody::Outfit()
{
	const FName Form = Shape(), School = Combat->Kind;
	if (GetNetMode() == NM_DedicatedServer || Form.IsNone() || School.IsNone() || (Form == Shown && School == Worn)) return;
	Shown = Form;
	Worn = School;
	const UAelyraSettings* Choices = GetDefault<UAelyraSettings>();
	TSoftObjectPtr<USkeletalMesh> Model;
	TSoftObjectPtr<UAelyraBeast> Kin;
	if (bLent || !GetMesh()->GetSkeletalMeshAsset())
	{
		Kin = Choices->Beasts.FindRef(Form);
		if (Kin.IsNull()) Model = Choices->Models.FindRef(Form);
	}
	const TSoftObjectPtr<UStaticMesh> Weapon = Choices->Weapons.FindRef(Worn);
	TArray<FSoftObjectPath> Paths;
	if (!Kin.IsNull() && !Kin.Get()) Paths.Add(Kin.ToSoftObjectPath());
	if (!Model.IsNull() && !Model.Get()) Paths.Add(Model.ToSoftObjectPath());
	if (!Weapon.IsNull() && !Weapon.Get()) Paths.Add(Weapon.ToSoftObjectPath());
	const auto Wear = [this, Kin, Model, Weapon]
	{
		if (Kin.Get()) Become(Kin.Get());
		Equip(Model.Get(), Weapon.Get());
	};
	if (Paths.IsEmpty()) return Wear();
	UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths), FStreamableDelegate::CreateWeakLambda(this, [this, Kin, Model, Weapon, Form, School, Wear]()
	{
		if (Form != Shown || School != Worn) return;  // il a changé entre-temps
		if ((!Kin.IsNull() && !Kin.Get()) || (!Model.IsNull() && !Model.Get()) || (!Weapon.IsNull() && !Weapon.Get())) UE_LOG(LogAelyra, Warning, TEXT("Modèle ou arme introuvable pour « %s » : %s %s %s"), *Form.ToString(), *Kin.ToString(), *Model.ToString(), *Weapon.ToString());
		Wear();
	}));
}

void AAelyraBody::Become(UAelyraBeast* Kin)
{
	if (!Kin || !Kin->Mesh || GetNetMode() == NM_DedicatedServer) return;
	USkeletalMeshComponent* Skin = GetMesh();
	bLent = true;
	Beast = Kin;
	// Ces modèles regardent vers X, comme la capsule ; ceux faits sur Manny, vers Y.
	Skin->SetRelativeRotation(FRotator::ZeroRotator);
	CacheInitialMeshOffset(Skin->GetRelativeLocation(), FRotator::ZeroRotator);
	Skin->SetSkeletalMeshAsset(Kin->Mesh);
	Skin->SetAnimInstanceClass(UAelyraBeastAnim::StaticClass());
	// Une image sautée par économie décalerait ce qui se joue à côté d'elle.
	if (!Kin->Parts.IsEmpty()) Skin->bEnableUpdateRateOptimizations = false;
	Dressed();

	for (USkeletalMeshComponent* Part : Parts) if (Part) Part->DestroyComponent();
	Parts.Reset();
	for (const FAelyraBeastPart& Piece : Kin->Parts)
	{
		USkeletalMeshComponent* Part = Parts.Add_GetRef(Piece.Mesh ? NewObject<USkeletalMeshComponent>(this, NAME_None, RF_Transient) : nullptr);
		if (!Part) continue;
		Part->SetupAttachment(Skin);
		Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Part->SetCanEverAffectNavigation(false);
		Part->SetVisibility(false);
		// Caché, il continue de suivre l'attaque : il apparaît dans la bonne pose, pas dans celle de son dernier coup.
		Part->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		Part->RegisterComponent();
		Part->AddTickPrerequisiteComponent(Skin);
		Part->SetSkeletalMeshAsset(Piece.Mesh);
		Part->SetAnimInstanceClass(UAelyraBeastAnim::StaticClass());
		if (UAelyraBeastAnim* Moves = Cast<UAelyraBeastAnim>(Part->GetAnimInstance())) Moves->Part = Parts.Num() - 1;
		Part->SetComponentTickEnabled(false);
	}
}

void AAelyraBody::ShowParts(FName Attack, const UAnimSequence* Sequence, double Time)
{
	for (int32 I = 0; I < Parts.Num(); ++I)
	{
		USkeletalMeshComponent* Part = Parts[I];
		if (!Part || !Beast->Parts.IsValidIndex(I)) continue;
		const FAelyraBeastPart& Piece = Beast->Parts[I];
		const bool bPlays = Sequence && Piece.Attacks.FindRef(Attack);
		const bool bSeen = bPlays && (Piece.Curve.IsNone() || Sequence->EvaluateCurveData(Piece.Curve, FAnimExtractContext(Time)) > .5f);
		if (Part->IsComponentTickEnabled() != bPlays) Part->SetComponentTickEnabled(bPlays);
		if (Part->GetVisibleFlag() != bSeen) Part->SetVisibility(bSeen);
	}
}

void AAelyraBody::Equip(USkeletalMesh* Model, UStaticMesh* Weapon)
{
	USkeletalMeshComponent* Skin = GetMesh();
	if (Model)
	{
		bLent = true;
		Skin->SetSkeletalMeshAsset(Model);
		Dressed();
	}
	if (!Weapon || !Skin->GetSkeletalMeshAsset())
	{
		if (Held) Held->DestroyComponent();
		Held = nullptr;
		return;
	}
	if (!Held)
	{
		Held = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		Held->SetupAttachment(Skin);
		Held->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Held->SetCanEverAffectNavigation(false);
		Held->RegisterComponent();
	}
	Held->SetStaticMesh(Weapon);
	Held->SetOwnerNoSee(Skin->bOwnerNoSee);
	Grip(bFallen);
}

void AAelyraBody::Grip(bool bHand)
{
	if (!Held) return;
	USkeletalMeshComponent* Skin = GetMesh();
	if (!bHand)
	{
		const UAelyraAnimInstance* Moves = Cast<UAelyraAnimInstance>(Skin->GetAnimInstance());
		if (!Moves) Moves = GetDefault<UAelyraAnimInstance>();
		Held->AttachToComponent(Skin, FAttachmentTransformRules::SnapToTargetNotIncludingScale, Moves->WeaponBone);
		return;
	}
	const FName Right(TEXT("hand_r")), Left(TEXT("hand_l"));
	const FVector At = Held->GetComponentLocation();
	const bool bLeft = FVector::DistSquared(Skin->GetSocketLocation(Left), At) < FVector::DistSquared(Skin->GetSocketLocation(Right), At);
	Held->AttachToComponent(Skin, FAttachmentTransformRules::KeepWorldTransform, bLeft ? Left : Right);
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
		const bool bPlayed = Beast && Beast->Death;  // une bête qui sait mourir tombe comme elle a été animée
		if (!bFallen && !bPlayed && Skin->GetPhysicsAsset() && !GetWorldTimerManager().IsTimerActive(Fall))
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
	Grip(false);
}

// Un pied enfoncé de quelques centimètres, une jambe plus pliée que son modèle ne le permet : le moteur les remet d'aplomb en une image,
// et le corps bondirait à trois mètres. Or un corps qui s'affaisse ne monte pas, et rien ne tombe plus vite que son poids ne le veut :
// la première seconde, chaque partie est tenue dans ces bornes, le temps que tout se dénoue sans élan.
void AAelyraBody::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bFallen || Falling > 1) return;
	Falling += DeltaSeconds;
	const double Most = Carried + FMath::Abs(GetWorld()->GetGravityZ()) * Falling + 60, Up = 80 + Carried / 2, Spin = 12;
	for (FBodyInstance* Part : GetMesh()->Bodies)
	{
		if (!Part) continue;
		const FVector Had = Part->GetUnrealWorldVelocity(), Turn = Part->GetUnrealWorldAngularVelocityInRadians();
		const FVector Kept = FVector(Had.X, Had.Y, FMath::Min(Had.Z, Up)).GetClampedToMaxSize(Most);
		if (Kept != Had) Part->SetLinearVelocity(Kept, false);
		if (Turn.SizeSquared() > FMath::Square(Spin)) Part->SetAngularVelocityInRadians(Turn.GetClampedToMaxSize(Spin), false);
	}
}

void AAelyraBody::Collapse()
{
	USkeletalMeshComponent* Skin = GetMesh();
	if (Combat->bAlive || bFallen) return;
	bFallen = true;
	Grip(true);
	Solid = Skin->GetCollisionProfileName();
	Skin->SetCollisionProfileName(TEXT("Ragdoll"));
	// Certains modèles ont un volume au-dessus du bassin, sur l'os posé au sol : à demi enfoui, il lancerait le corps à 7 m de haut.
	// Il suit donc sans rien toucher ni peser. Et ce qui s'affaisse en touchant déjà le sol s'en écarte doucement.
	static const FName Hips(TEXT("pelvis"));
	for (FBodyInstance* Part : Skin->Bodies)
	{
		if (!Part) continue;
		Part->SetMaxDepenetrationVelocity(50);
		const FName Bone = Skin->GetBoneName(Part->InstanceBoneIndex);
		if (Skin->GetBoneIndex(Hips) == INDEX_NONE || Bone == Hips || Skin->BoneIsChildOf(Bone, Hips)) continue;
		Part->SetResponseToAllChannels(ECR_Ignore);
		Part->SetEnableGravity(false);
		Part->SetMassScale(.05f);
	}
	Skin->SetAllBodiesSimulatePhysics(true);
	// Il garde l'élan de sa course ; au-delà, ce serait un corps lancé, pas un corps qui tombe.
	const FVector Run = GetVelocity().GetClampedToMaxSize(600);
	Carried = Run.Size();
	Falling = 0;
	Skin->SetAllPhysicsLinearVelocity(Run, false);
	Skin->SetAllPhysicsAngularVelocityInRadians(FVector::ZeroVector, false);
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
	UAelyraBeastAnim* Wild = Cast<UAelyraBeastAnim>(GetMesh()->GetAnimInstance());
	if (!Moves && !Wild) return;
	if (Cue.Kind == Guard && Cue.bFlag) { if (Moves) Moves->Parry(); return; }
	const bool bHeavy = Cue.Kind == Interrupt || Cue.Kind == Stagger;
	// Un poison ou un sol qui brûle n'ébranle personne : seul un vrai coup se voit.
	if (!bHeavy && (Cue.Kind != Damage || Cue.What.IsNone() || Cue.What == Zone)) return;
	const FVector Way = Cue.Source && Cue.Source != this ? (GetActorLocation() - Cue.Source->GetActorLocation()).GetSafeNormal2D() : -GetActorForwardVector();
	const float Share = Cue.Amount / FMath::Max(Combat->HealthMax, 1.f);
	const float Force = bHeavy ? 1.f : FMath::Clamp(Share * (Cue.bFlag ? 7.f : 5.f), .2f, 1.f);
	if (Wild) Wild->Hit(Force, bHeavy);
	else Moves->Hit(Way, Force, bHeavy);
}
