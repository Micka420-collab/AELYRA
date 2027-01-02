#include "AelyraMovementComponent.h"

#include "AelyraBody.h"
#include "AelyraCombatComponent.h"
#include "AelyraData.h"
#include "AelyraNative.h"
#include "AelyraRealmSubsystem.h"
#include "Engine/World.h"

namespace
{
	constexpr uint8 FLAG_Sprint = FSavedMove_Character::FLAG_Custom_0;
	constexpr uint8 FLAG_Dodge = FSavedMove_Character::FLAG_Custom_1;

	// Délai laissé à un joueur pour appliquer un ordre dans ses pas. Au-delà, le serveur l'applique seul : un client modifié ne
	// repousse donc jamais plus longtemps un ralentissement, une entrave ou une projection. Un ordre reçu n'attend pas plus non plus.
	constexpr double Patience = .35;

	// Deux ordres gardent entre eux l'écart que le serveur leur a donné, compté en temps de pas vécu : la même horloge des deux
	// côtés, que ni la latence ni les images par seconde ne décalent. Sans cela, un client modifié appliquerait ensemble un
	// ralentissement et l'ordre qui le lève. La marge du joueur rattrape le retard d'une image ; celle du serveur est plus large,
	// pour ne jamais refuser ce qu'un joueur honnête vient d'appliquer.
	constexpr double GapShare = .97, GapSlack = .05, GapSlackServer = .1;

	// La direction voyage sur un octet : les deux côtés partent de la même valeur arrondie, jamais de leur état local.
	uint8 PackYaw(const FVector& Direction) { return FRotator::CompressAxisToByte(Direction.Rotation().Yaw); }
	FVector UnpackYaw(uint8 Yaw) { return FRotator(0, FRotator::DecompressAxisFromByte(Yaw), 0).Vector(); }

	// Le temps déjà passé dans une esquive voyage en cinquantièmes de milliseconde : elle va si vite qu'une milliseconde se verrait.
	constexpr float AgeUnit = 2.e-5f;
}

// ---------------------------------------------------------------- pas enregistrés par le client

class FAelyraSavedMove : public FSavedMove_Character
{
public:
	using Super = FSavedMove_Character;

	bool bSprint = false;
	FAelyraGait Gait;
	uint16 DodgeAge = 0;  // temps passé dans l'esquive à la fin de ce pas

	virtual void Clear() override
	{
		Super::Clear();
		bSprint = false;
		DodgeAge = 0;
		Gait = FAelyraGait();
	}

	virtual uint8 GetCompressedFlags() const override
	{
		uint8 Flags = Super::GetCompressedFlags();
		if (bSprint) Flags |= FLAG_Sprint;
		// Tous les pas de l'esquive la portent : si le paquet du premier se perd, le suivant la fait partir. Le serveur couvre alors
		// en un pas tout le temps manquant, et DodgeAge lui dit à quel moment de ce pas elle a commencé.
		if (Gait.bDodge || (Gait.bDodging && Gait.LungeTime > 0)) Flags |= FLAG_Dodge;
		return Flags;
	}

	virtual bool CanCombineWith(const FSavedMovePtr& NewMove, ACharacter* InCharacter, float MaxDelta) const override
	{
		const FAelyraSavedMove& Next = static_cast<const FAelyraSavedMove&>(*NewMove);
		if (Gait.bDodge || Next.Gait.bDodge || Gait.LungeTime > 0 || Next.Gait.LungeTime > 0 || Gait.Ledge > 0 || Next.Gait.Ledge > 0) return false;
		return Gait.Order == Next.Gait.Order && bSprint == Next.bSprint && Super::CanCombineWith(NewMove, InCharacter, MaxDelta);
	}

	virtual void SetMoveFor(ACharacter* C, float InDeltaTime, FVector const& NewAccel, FNetworkPredictionData_Client_Character& ClientData) override
	{
		Super::SetMoveFor(C, InDeltaTime, NewAccel, ClientData);
		const UAelyraMovementComponent* Move = C->GetCharacterMovement<UAelyraMovementComponent>();
		if (!Move) return;
		bSprint = Move->bSprint;
		Gait = Move->Gait;
		const aelyra::Library* Data = FAelyraData::Get();
		const float Spent = Gait.bDodge || !Data ? 0.f : float(Data->reference.rules.dodge_duration) - Gait.LungeTime;
		DodgeAge = uint16(FMath::Clamp(FMath::RoundToInt((Spent + InDeltaTime) / AgeUnit), 0, int32(MAX_uint16)));
	}

	virtual void PrepMoveFor(ACharacter* C) override
	{
		Super::PrepMoveFor(C);
		if (UAelyraMovementComponent* Move = C->GetCharacterMovement<UAelyraMovementComponent>()) Move->Gait = Gait;
	}
};

class FAelyraPredictionData : public FNetworkPredictionData_Client_Character
{
public:
	explicit FAelyraPredictionData(const UCharacterMovementComponent& ClientMovement) : FNetworkPredictionData_Client_Character(ClientMovement) {}
	virtual FSavedMovePtr AllocateNewMove() override { return FSavedMovePtr(new FAelyraSavedMove()); }
};

void FAelyraMoveData::ClientFillNetworkMoveData(const FSavedMove_Character& ClientMove, ENetworkMoveType MoveType)
{
	FCharacterNetworkMoveData::ClientFillNetworkMoveData(ClientMove, MoveType);
	const FAelyraSavedMove& Mine = static_cast<const FAelyraSavedMove&>(ClientMove);
	Order = Mine.Gait.Order;
	Dodge = Mine.Gait.Dodge;
	DodgeYaw = Mine.Gait.DodgeYaw;
	DodgeAge = Mine.DodgeAge;
}

bool FAelyraMoveData::Serialize(UCharacterMovementComponent& CharacterMovement, FArchive& Ar, UPackageMap* PackageMap, ENetworkMoveType MoveType)
{
	FCharacterNetworkMoveData::Serialize(CharacterMovement, Ar, PackageMap, MoveType);
	Ar << Order;
	if (CompressedMoveFlags & FLAG_Dodge) Ar << Dodge << DodgeYaw << DodgeAge;
	return !Ar.IsError();
}

FAelyraMoveDataContainer::FAelyraMoveDataContainer()
{
	NewMoveData = &Moves[0];
	PendingMoveData = &Moves[1];
	OldMoveData = &Moves[2];
}

// ---------------------------------------------------------------- composant

UAelyraMovementComponent::UAelyraMovementComponent() : bSprint(false)
{
	SetNetworkMoveDataContainer(MoveData);
	bOrientRotationToMovement = true;
	RotationRate = FRotator(0, 720, 0);
	MaxAcceleration = 2400;
	BrakingDecelerationWalking = 2400;
	// Le frein est à part de l'adhérence : on s'arrête en un pas, sans s'immobiliser net.
	bUseSeparateBrakingFriction = true;
	BrakingFriction = 3;
	BrakingFrictionFactor = 1;
	AirControl = .3f;
	NavAgentProps.bCanCrouch = false;
}

void UAelyraMovementComponent::BeginPlay()
{
	Super::BeginPlay();
	Combat = GetOwner() ? GetOwner()->FindComponentByClass<UAelyraCombatComponent>() : nullptr;
	if (const aelyra::Library* Data = FAelyraData::Get()) JumpZVelocity = float(Data->rules.jump * AelyraNative::Meter);
}

// Le corps d'un autre joueur ou d'une créature ne rejoue aucun pas ici : le serveur dit ce qu'il fait.
bool UAelyraMovementComponent::IsSprinting() const
{
	if (GetOwnerRole() == ROLE_SimulatedProxy) return Combat && Combat->bRuns;
	return bSprint && Gait.Sprint > 1 && Velocity.SizeSquared2D() > 100;
}

bool UAelyraMovementComponent::IsLunging() const { return GetOwnerRole() == ROLE_SimulatedProxy ? Combat && Combat->bLunges : Gait.LungeTime > 0; }

float UAelyraMovementComponent::GetMaxSpeed() const
{
	if (!IsMovingOnGround() && !IsFalling()) return Super::GetMaxSpeed();
	return Gait.Walk * (bSprint ? Gait.Sprint : 1.f);
}

bool UAelyraMovementComponent::CanAttemptJump() const { return Super::CanAttemptJump() && Gait.LungeTime <= 0 && Gait.Walk > 0; }

void UAelyraMovementComponent::WantJump() { JumpUntil = GetWorld()->GetTimeSeconds() + JumpEarly; }

bool UAelyraMovementComponent::DoJump(bool bReplayingMoves, float DeltaTime)
{
	const bool bDone = Super::DoJump(bReplayingMoves, DeltaTime);
	if (bDone && !bReplayingMoves) JumpUntil = 0;
	return bDone;
}

// Un pas de trop au bord d'un quai ne prend pas le saut : il reste permis un instant. Le serveur laisse un peu plus, pour ne jamais
// refuser un joueur honnête dont les pas lui arrivent groupés.
void UAelyraMovementComponent::OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode)
{
	Super::OnMovementModeChanged(PreviousMovementMode, PreviousCustomMode);
	const bool bWalked = PreviousMovementMode == MOVE_Walking || PreviousMovementMode == MOVE_NavWalking;
	Gait.Ledge = bWalked && MovementMode == MOVE_Falling && Velocity.Z <= 0 ? LedgeTime + (IsRemote() ? .05f : 0.f) : 0.f;
}

void UAelyraMovementComponent::WantDodge(const FVector& Direction)
{
	FVector Way = Direction.GetSafeNormal2D();
	if (Way.IsZero() && CharacterOwner) Way = -CharacterOwner->GetActorForwardVector();
	Gait.DodgeYaw = PackYaw(Way);
	Gait.bDodge = true;
	++Gait.Dodge;
}

// ---------------------------------------------------------------- ordres du serveur

bool UAelyraMovementComponent::IsRemote() const
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	return Pawn && Pawn->IsPlayerControlled() && !Pawn->IsLocallyControlled();
}

void UAelyraMovementComponent::Allow(float Walk, float SprintRate)
{
	const double Now = GetWorld()->GetTimeSeconds(), Since = Now - Allowed;
	Allowed = Now;
	while (!Orders.IsEmpty() && Now - Orders[0].Key > Patience) TakeNext();
	// Un joueur qui n'envoie plus aucun pas n'est plus déplacé par le moteur au bout d'une seconde. Une projection l'emporte quand même.
	if (Gait.LungeTime > 0 && IsRemote() && GetOwner()->GetRemoteRole() == ROLE_AutonomousProxy && HasPredictionData_Server())
	{
		const FNetworkPredictionData_Server_Character* Server = GetPredictionData_Server_Character();
		if (Server->bForcedUpdateDurationExceeded && !Server->bLastRequestNeedsForcedUpdates) ForcePositionUpdate(float(FMath::Clamp(Since, 0., .25)));
	}
	if (Walk == Given.Walk && SprintRate == Given.Sprint) return;
	FAelyraOrder Order;
	Order.Walk = Walk;
	Order.Sprint = SprintRate;
	Give(Order);
}

void UAelyraMovementComponent::Lunge(const FVector& Push, float Duration)
{
	if (Duration <= 0) return;
	FAelyraOrder Order;
	Order.Walk = FMath::Max(0.f, Given.Walk);
	Order.Sprint = Given.Sprint;
	Order.Push = FVector(Push.X, Push.Y, 0);
	Order.Duration = Duration;
	Give(Order);
}

void UAelyraMovementComponent::Give(FAelyraOrder Order)
{
	const double Now = GetWorld()->GetTimeSeconds();
	Order.Number = uint8(Given.Number + 1);
	Order.After = GivenAt >= 0 ? float(Now - GivenAt) : 0.f;
	GivenAt = Now;
	Given = Order;
	if (!IsRemote())
	{
		Orders.Reset();
		return Take(Order);
	}
	Orders.Emplace(Now, Order);
	ClientOrder(Order);
}

void UAelyraMovementComponent::Forget()
{
	FAelyraOrder Stop;
	Stop.Number = uint8(Given.Number + 1);
	Given = Stop;
	Orders.Reset();
	Gait.LungeTime = 0;
	Gait.bDodge = Gait.bDodging = false;
	LastDodge = 0;
	GivenAt = GetWorld()->GetTimeSeconds();
	Taken = Clock;
	Take(Stop);  // sans attendre le joueur : plus personne ne relancerait un ordre resté en suspens
	if (IsRemote() && !GetOwner()->IsActorBeingDestroyed()) ClientOrder(Stop);
}

void UAelyraMovementComponent::Renew()
{
	Orders.Reset();
	Given = FAelyraOrder();
	GivenAt = -1;
	Clock = Taken = 0;
	LastDodge = 0;
	Gait.Order = Gait.Dodge = 0;
	Gait.Walk = 0;  // comme chez qui arrive : la prochaine allure permise suit au pas de zone suivant
	Gait.Sprint = 1;
	Gait.bDodge = false;
	bSprint = false;
}

void UAelyraMovementComponent::ClientOrder_Implementation(const FAelyraOrder& Order)
{
	if (GetOwnerRole() != ROLE_Authority) Orders.Emplace(GetWorld()->GetTimeSeconds(), Order);
}

// Les numéros tournent sur un octet : seul leur écart compte.
void UAelyraMovementComponent::Obey(uint8 Upto)
{
	while (!Orders.IsEmpty() && int8(uint8(Upto - Orders[0].Value.Number)) >= 0 && IsDue(GapSlackServer)) TakeNext();
}

bool UAelyraMovementComponent::IsDue(double Slack) const
{
	return Clock - Taken >= Orders[0].Value.After * GapShare - Slack || GetWorld()->GetTimeSeconds() - Orders[0].Key > Patience;
}

void UAelyraMovementComponent::TakeNext()
{
	const FAelyraOrder Order = Orders[0].Value;
	Orders.RemoveAt(0);
	Taken = Clock;
	Take(Order);
}

void UAelyraMovementComponent::Take(const FAelyraOrder& Order)
{
	Gait.Order = Order.Number;
	Gait.Walk = Order.Walk;
	Gait.Sprint = Order.Sprint;
	if (Order.Duration <= 0) return;
	if (Gait.bDodge && Combat) Combat->ForgetDodge();
	Gait.bDodge = false;  // emporté avant d'avoir pu esquiver : les règles la refuseraient
	BeginLunge(Order.Push, Order.Duration, false);
}

void UAelyraMovementComponent::BeginLunge(const FVector& Push, float Duration, bool bIsDodge)
{
	Gait.LungeVelocity = FVector(Push.X, Push.Y, 0);
	Gait.LungeTime = Duration;
	Gait.bDodging = bIsDodge;
}

// ---------------------------------------------------------------- un pas

// Un ordre reçu prend effet ici, avant que le moteur ne lise la touche de saut et ne prépare son pas : le serveur, lui aussi,
// l'applique avant de juger le saut. Jamais au milieu d'un pas, jamais pendant un rejeu.
void UAelyraMovementComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	if (GetOwnerRole() == ROLE_AutonomousProxy)
	{
		while (!Orders.IsEmpty() && IsDue(GapSlack)) TakeNext();
		// Le moteur borne de même la durée d'un pas : une image trop longue ne compte pas plus chez l'un que chez l'autre.
		const FNetworkPredictionData_Client_Character* Client = GetPredictionData_Client_Character();
		Clock += FMath::Min(DeltaTime, Client ? Client->MaxMoveDeltaTime : DeltaTime);
	}
	// Un saut pressé un rien avant de toucher le sol, ou à la fin d'une esquive, part dès qu'il le peut. Comme une touche : il voyage
	// dans les pas.
	if (JumpUntil > 0 && CharacterOwner && IsMovingOnGround() && CharacterOwner->IsLocallyControlled())
	{
		const bool bLate = GetWorld()->GetTimeSeconds() > JumpUntil;
		if (bLate) JumpUntil = 0;
		else if (!CharacterOwner->bPressedJump && CharacterOwner->CanJump()) CharacterOwner->bPressedJump = true;
	}
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
}

void UAelyraMovementComponent::Face(const FVector& Point, float Duration)
{
	const FVector Way = UpdatedComponent ? (Point - UpdatedComponent->GetComponentLocation()).GetSafeNormal2D() : FVector::ZeroVector;
	if (Way.IsZero()) return;
	FaceYaw = float(Way.Rotation().Yaw);
	FaceUntil = GetWorld()->GetTimeSeconds() + Duration;
}

bool UAelyraMovementComponent::Gaze(double& Yaw) const
{
	const FVector Here = UpdatedComponent->GetComponentLocation();
	const FAelyraGesture* Act = Combat ? &Combat->Gesture : nullptr;
	const float Now = Combat ? Combat->ServerTime() : 0.f;
	if (Act && (Act->Beat == EAelyraBeat::Ready || (Act->Beat == EAelyraBeat::Strike && Now < FMath::Min(Act->End, Act->Strike + GestureHold))))
	{
		// Un coup qui suit sa cible la regarde ; les autres gardent la direction annoncée, et l'on peut s'en écarter.
		const AActor* Goal = Act->Shape == EAelyraShape::Target || Act->Shape == EAelyraShape::Ally ? Act->Goal.Get() : nullptr;
		FVector To = Goal && Goal != CharacterOwner ? Goal->GetActorLocation() - Here : Act->bPlaced ? FVector(Act->At) - Here : FVector::ZeroVector;
		if (To.SizeSquared2D() < 400 && Act->bTurned) To = FVector(Act->Way);  // dessus : sa direction ne veut plus rien dire
		if (To.SizeSquared2D() > .01)
		{
			Yaw = To.Rotation().Yaw;
			return true;
		}
	}
	if (GetWorld()->GetTimeSeconds() < FaceUntil)
	{
		Yaw = FaceYaw;
		return true;
	}
	// Une garde ne couvre que devant soi : elle suit le regard.
	if (!Combat || !CharacterOwner->IsPlayerControlled() || !Combat->HasStatus(EAelyraStatus::Guard)) return false;
	Yaw = CharacterOwner->GetControlRotation().Yaw;
	return true;
}

FRotator UAelyraMovementComponent::ComputeOrientToMovementRotation(const FRotator& CurrentRotation, float DeltaTime, FRotator& DeltaRotation) const
{
	if (double Yaw = 0; Gaze(Yaw))
	{
		DeltaRotation.Yaw = GestureTurn * DeltaTime;  // le moteur tourne d'autant, au plus court
		return FRotator(CurrentRotation.Pitch, Yaw, CurrentRotation.Roll);
	}
	// À terre, étourdi ou déséquilibré, on ne se tourne pas non plus. Une entrave, elle, ne tient que les pieds.
	if (Gait.Walk <= 0 && Combat && !Combat->HasStatus(EAelyraStatus::Root)) return CurrentRotation;
	return Super::ComputeOrientToMovementRotation(CurrentRotation, DeltaTime, DeltaRotation);
}

// Début de chaque pas, chez le client, chez le serveur et pendant un rejeu.
void UAelyraMovementComponent::UpdateCharacterStateBeforeMovement(float DeltaSeconds)
{
	Super::UpdateCharacterStateBeforeMovement(DeltaSeconds);
	if (CharacterOwner->HasAuthority()) Clock += DeltaSeconds;
	const aelyra::Library* Data = FAelyraData::Get();
	LeadShare = 0;
	if (Gait.bDodge && Data)
	{
		const FVector Way = UnpackYaw(Gait.DodgeYaw);
		bool bAllowed = true;
		if (CharacterOwner->HasAuthority())
		{
			// Les règles ont le dernier mot : endurance, recharge, entrave. Un élan en cours aussi : une esquive ne l'efface pas.
			UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
			bAllowed = Gait.LungeTime <= DeltaSeconds && Zone && Zone->Dodge(CastChecked<AAelyraBody>(CharacterOwner), Way);
			// Refusée, elle n'a rien coûté : la touche répond de nouveau tout de suite.
			if (!bAllowed && !CharacterOwner->IsLocallyControlled()) ClientDodgeRefused(Gait.Dodge);
			else if (!bAllowed && Combat) Combat->ForgetDodge();
		}
		const aelyra::Rules& Rules = Data->reference.rules;
		if (bAllowed)
		{
			// Des paquets perdus font de ce pas la somme de plusieurs : jusqu'à l'esquive, le joueur a continué comme il allait. L'âge
			// vient de lui : quoi qu'il annonce, l'élan en cours est mené au bout avant.
			const float Lead = IsRemote() ? FMath::Max(DeltaSeconds - DodgeAge, Gait.LungeTime) : 0.f;
			if (Lead > 1.e-4f)
			{
				const float Rest = FMath::Min(1.f, FMath::Max(0.f, Gait.LungeTime) / Lead);
				LeadShare = Lead / DeltaSeconds;
				LeadVelocity = Rest > 0 ? Gait.LungeVelocity * Rest + Exit() * (1 - Rest) : FVector(Velocity.X, Velocity.Y, 0);
			}
			BeginLunge(Way * Rules.dodge_distance / Rules.dodge_duration * AelyraNative::Meter, float(Rules.dodge_duration), true);
		}
	}
	Gait.bDodge = false;
	LungeShare = Gait.LungeTime > 0 && DeltaSeconds > 0 ? FMath::Min(1 - LeadShare, Gait.LungeTime / DeltaSeconds) : 0.f;
	// Une pente se monte et se descend à la même allure, mesurée le long du sol. Un élan, lui, couvre à plat la distance des règles.
	bMaintainHorizontalGroundVelocity = LungeShare > 0 || LeadShare > 0;
}

// Un élan rend la main à l'allure du joueur s'il tient une direction, à l'arrêt sinon.
FVector UAelyraMovementComponent::Exit() const { return Acceleration.IsNearlyZero() ? FVector::ZeroVector : Gait.LungeVelocity.GetClampedToMaxSize2D(GetMaxSpeed()); }

void UAelyraMovementComponent::CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration)
{
	// Un élan qui finit au milieu d'un pas n'en couvre que sa part, le reste se fait déjà à la vitesse de sortie : le chemin ne
	// dépend ni du nombre d'images par seconde, ni d'un temps restant de quelques microsecondes d'un côté et pas de l'autre.
	if (LeadShare > 0 || LungeShare > 0)
	{
		Velocity = LeadVelocity * LeadShare + Gait.LungeVelocity * LungeShare + Exit() * (1 - LeadShare - LungeShare);
		return;
	}
	// Courir a du poids : plus le corps est lancé au-delà du pas, moins il accélère et moins il tourne court. Les premiers mètres et
	// l'arrêt répondent comme à la marche.
	const double Top = Gait.Walk * (bSprint ? Gait.Sprint : 1.f), Over = Velocity.Size2D() - Gait.Walk;
	const float Rush = IsMovingOnGround() && Top > Gait.Walk + 1 ? float(FMath::Clamp(Over / (Top - Gait.Walk), 0., 1.)) : 0.f;
	const TGuardValue<FVector> Pushed(Acceleration, Acceleration * FMath::Lerp(1.f, SprintPush, Rush));
	const TGuardValue<float> Grip(BrakingFriction, IsMovingOnGround() ? BrakingFriction : Friction);  // en l'air, lâcher la touche garde l'élan
	Super::CalcVelocity(DeltaTime, Friction * FMath::Lerp(1.f, SprintGrip, Rush), bFluid, BrakingDeceleration);
}

void UAelyraMovementComponent::OnMovementUpdated(float DeltaSeconds, const FVector& OldLocation, const FVector& OldVelocity)
{
	Super::OnMovementUpdated(DeltaSeconds, OldLocation, OldVelocity);
	Gait.Ledge = FMath::Max(0.f, Gait.Ledge - DeltaSeconds);
	if (Gait.LungeTime <= 0) return;
	Gait.LungeTime -= DeltaSeconds * (1 - LeadShare);
	if (Gait.LungeTime > 1.e-4f) return;
	Gait.LungeTime = LungeShare = 0;
	Gait.bDodging = false;
	// Jamais plus vite que ce qui vient d'être parcouru : un mur a pu arrêter l'élan.
	const FVector Run = Velocity.GetClampedToMaxSize2D(Exit().Size2D());
	Velocity = FVector(Run.X, Run.Y, Velocity.Z);
}

// ---------------------------------------------------------------- réseau

void UAelyraMovementComponent::UpdateFromCompressedFlags(uint8 Flags)
{
	Super::UpdateFromCompressedFlags(Flags);
	bSprint = (Flags & FLAG_Sprint) != 0;
	if (!CharacterOwner || !CharacterOwner->HasAuthority()) return;  // rejeu chez le client : PrepMoveFor a déjà tout remis
	const FAelyraMoveData* Received = static_cast<const FAelyraMoveData*>(GetCurrentNetworkMoveData());
	Gait.bDodge = false;
	if (!Received) return;
	Obey(Received->Order);
	if (!(Flags & FLAG_Dodge) || Received->Dodge == LastDodge) return;
	LastDodge = Gait.Dodge = Received->Dodge;
	Gait.DodgeYaw = Received->DodgeYaw;
	DodgeAge = Received->DodgeAge * AgeUnit;
	Gait.bDodge = true;
}

// Le rejeu repasse par d'anciens pas et laisse leur état derrière lui. Une touche pressée depuis doit lui survivre.
bool UAelyraMovementComponent::ClientUpdatePositionAfterServerUpdate()
{
	const bool bHeld = bSprint;
	const FAelyraGait Now = Gait;
	const bool bReplayed = Super::ClientUpdatePositionAfterServerUpdate();
	bSprint = bHeld;
	Gait = Now;
	return bReplayed;
}

// Une esquive ou un ordre appliqué part tout de suite : le serveur l'attend.
bool UAelyraMovementComponent::CanDelaySendingMove(const FSavedMovePtr& NewMove)
{
	const FAelyraGait& Next = static_cast<const FAelyraSavedMove&>(*NewMove).Gait;
	const bool bNews = Next.bDodge || Next.Order != SentOrder;
	SentOrder = Next.Order;
	return !bNews && Super::CanDelaySendingMove(NewMove);
}

void UAelyraMovementComponent::OnClientCorrectionReceived(FNetworkPredictionData_Client_Character& ClientData, float TimeStamp, FVector NewLocation, FVector NewVelocity, FMovementBaseInterfaceData* NewMovementBaseInterfaceData, FName NewBaseBoneName, bool bHasBase, bool bBaseRelativePosition, uint8 ServerMovementMode, FVector ServerGravityDirection)
{
	++Corrections;
	Super::OnClientCorrectionReceived(ClientData, TimeStamp, NewLocation, NewVelocity, NewMovementBaseInterfaceData, NewBaseBoneName, bHasBase, bBaseRelativePosition, ServerMovementMode, ServerGravityDirection);
}

// Le serveur n'a pas esquivé : sans cela, les pas gardés par le client rejoueraient son esquive à chaque correction. Un élan venu
// du serveur entre-temps, lui, continue.
void UAelyraMovementComponent::ClientDodgeRefused_Implementation(uint8 Number)
{
	auto Drop = [Number](FAelyraGait& One)
	{
		if (One.Dodge != Number) return;
		if (One.bDodging) One.LungeTime = 0;
		One.bDodge = One.bDodging = false;
	};
	Drop(Gait);
	if (Combat) Combat->ForgetDodge();
	if (!ClientPredictionData) return;
	for (const FSavedMovePtr& Move : ClientPredictionData->SavedMoves) if (Move.IsValid()) Drop(static_cast<FAelyraSavedMove&>(*Move).Gait);
	if (ClientPredictionData->PendingMove.IsValid()) Drop(static_cast<FAelyraSavedMove&>(*ClientPredictionData->PendingMove).Gait);
}

FNetworkPredictionData_Client* UAelyraMovementComponent::GetPredictionData_Client() const
{
	if (!ClientPredictionData)
	{
		UAelyraMovementComponent* Mutable = const_cast<UAelyraMovementComponent*>(this);
		Mutable->ClientPredictionData = new FAelyraPredictionData(*this);
	}
	return ClientPredictionData;
}
