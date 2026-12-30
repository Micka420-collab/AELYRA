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

	// La direction voyage sur un octet : les deux côtés partent de la même valeur arrondie, jamais de leur état local.
	uint8 PackYaw(const FVector& Direction) { return FRotator::CompressAxisToByte(Direction.Rotation().Yaw); }
	FVector UnpackYaw(uint8 Yaw) { return FRotator(0, FRotator::DecompressAxisFromByte(Yaw), 0).Vector(); }
}

// ---------------------------------------------------------------- pas enregistrés par le client

class FAelyraSavedMove : public FSavedMove_Character
{
public:
	using Super = FSavedMove_Character;

	uint8 bSprint : 1;
	uint8 bDodge : 1;
	uint8 DodgeYaw = 0;
	float LungeTime = 0;
	FVector LungeVelocity = FVector::ZeroVector;

	FAelyraSavedMove() : bSprint(false), bDodge(false) {}

	virtual void Clear() override
	{
		Super::Clear();
		bSprint = bDodge = false;
		DodgeYaw = 0;
		LungeTime = 0;
		LungeVelocity = FVector::ZeroVector;
	}

	virtual uint8 GetCompressedFlags() const override
	{
		uint8 Flags = Super::GetCompressedFlags();
		if (bSprint) Flags |= FLAG_Sprint;
		if (bDodge) Flags |= FLAG_Dodge;
		return Flags;
	}

	virtual bool CanCombineWith(const FSavedMovePtr& NewMove, ACharacter* InCharacter, float MaxDelta) const override
	{
		const FAelyraSavedMove& Next = static_cast<const FAelyraSavedMove&>(*NewMove);
		return !bDodge && !Next.bDodge && LungeTime <= 0 && Next.LungeTime <= 0 && Super::CanCombineWith(NewMove, InCharacter, MaxDelta);
	}

	virtual void SetMoveFor(ACharacter* C, float InDeltaTime, FVector const& NewAccel, FNetworkPredictionData_Client_Character& ClientData) override
	{
		Super::SetMoveFor(C, InDeltaTime, NewAccel, ClientData);
		if (const UAelyraMovementComponent* Move = C->GetCharacterMovement<UAelyraMovementComponent>())
		{
			bSprint = Move->bSprint;
			bDodge = Move->bDodge;
			DodgeYaw = Move->DodgeYaw;
			LungeTime = Move->LungeTime;
			LungeVelocity = Move->LungeVelocity;
		}
	}

	virtual void PrepMoveFor(ACharacter* C) override
	{
		Super::PrepMoveFor(C);
		if (UAelyraMovementComponent* Move = C->GetCharacterMovement<UAelyraMovementComponent>())
		{
			Move->DodgeYaw = DodgeYaw;
			Move->LungeTime = LungeTime;
			Move->LungeVelocity = LungeVelocity;
		}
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
	DodgeYaw = static_cast<const FAelyraSavedMove&>(ClientMove).DodgeYaw;
}

bool FAelyraMoveData::Serialize(UCharacterMovementComponent& CharacterMovement, FArchive& Ar, UPackageMap* PackageMap, ENetworkMoveType MoveType)
{
	FCharacterNetworkMoveData::Serialize(CharacterMovement, Ar, PackageMap, MoveType);
	if (CompressedMoveFlags & FLAG_Dodge) Ar << DodgeYaw;
	return !Ar.IsError();
}

FAelyraMoveDataContainer::FAelyraMoveDataContainer()
{
	NewMoveData = &Moves[0];
	PendingMoveData = &Moves[1];
	OldMoveData = &Moves[2];
}

// ---------------------------------------------------------------- composant

UAelyraMovementComponent::UAelyraMovementComponent() : bSprint(false), bDodge(false)
{
	SetNetworkMoveDataContainer(MoveData);
	bOrientRotationToMovement = true;
	RotationRate = FRotator(0, 720, 0);
	MaxAcceleration = 2400;
	BrakingDecelerationWalking = 2400;
	AirControl = .3f;
	NavAgentProps.bCanCrouch = false;
}

void UAelyraMovementComponent::BeginPlay()
{
	Super::BeginPlay();
	Combat = GetOwner() ? GetOwner()->FindComponentByClass<UAelyraCombatComponent>() : nullptr;
	if (const aelyra::Library* Data = FAelyraData::Get()) JumpZVelocity = float(Data->rules.jump * AelyraNative::Meter);
}

bool UAelyraMovementComponent::IsSprinting() const { return bSprint && Combat && Combat->SprintRate > 1 && Velocity.SizeSquared2D() > 100; }

float UAelyraMovementComponent::GetMaxSpeed() const
{
	if (!Combat || !(IsMovingOnGround() || IsFalling())) return Super::GetMaxSpeed();
	return Combat->WalkSpeed * (bSprint ? Combat->SprintRate : 1.f);
}

bool UAelyraMovementComponent::CanAttemptJump() const { return Super::CanAttemptJump() && LungeTime <= 0 && Combat && Combat->WalkSpeed > 0; }

void UAelyraMovementComponent::WantDodge(const FVector& Direction)
{
	FVector Way = Direction.GetSafeNormal2D();
	if (Way.IsZero() && CharacterOwner) Way = -CharacterOwner->GetActorForwardVector();
	DodgeYaw = PackYaw(Way);
	bDodge = true;
}

void UAelyraMovementComponent::BeginLunge(const FVector& Push, float Duration)
{
	LungeVelocity = FVector(Push.X, Push.Y, 0);
	LungeTime = Duration;
}

void UAelyraMovementComponent::Lunge(const FVector& Push, float Duration)
{
	if (Duration <= 0) return;
	BeginLunge(Push, Duration);
	const APawn* Pawn = CharacterOwner;
	if (!Pawn || !Pawn->IsPlayerControlled() || Pawn->IsLocallyControlled()) return;
	// Le joueur distant part avec un aller de retard : on patiente jusqu'à ce que son propre élan ait eu le temps de finir.
	ForgiveUntil = GetWorld()->GetTimeSeconds() + 2 * Duration + .3;
	ForgiveDistance = float(LungeVelocity.Size() * Duration) + 100;
	ClientLunge(LungeVelocity, Duration);
}

void UAelyraMovementComponent::ClientLunge_Implementation(FVector_NetQuantize10 Push, float Duration)
{
	if (CharacterOwner && !CharacterOwner->HasAuthority()) BeginLunge(Push, Duration);
}

void UAelyraMovementComponent::Face(const FVector& Point, float Duration)
{
	const FVector Way = UpdatedComponent ? (Point - UpdatedComponent->GetComponentLocation()).GetSafeNormal2D() : FVector::ZeroVector;
	if (Way.IsZero()) return;
	FaceYaw = float(Way.Rotation().Yaw);
	FaceUntil = GetWorld()->GetTimeSeconds() + Duration;
}

FRotator UAelyraMovementComponent::ComputeOrientToMovementRotation(const FRotator& CurrentRotation, float DeltaTime, FRotator& DeltaRotation) const
{
	if (GetWorld()->GetTimeSeconds() < FaceUntil) return FRotator(CurrentRotation.Pitch, FaceYaw, CurrentRotation.Roll);
	return Super::ComputeOrientToMovementRotation(CurrentRotation, DeltaTime, DeltaRotation);
}

// Début de chaque pas, chez le client, chez le serveur et pendant un rejeu.
void UAelyraMovementComponent::UpdateCharacterStateBeforeMovement(float DeltaSeconds)
{
	Super::UpdateCharacterStateBeforeMovement(DeltaSeconds);
	const aelyra::Library* Data = FAelyraData::Get();
	if (bDodge && Data)
	{
		const FVector Way = UnpackYaw(DodgeYaw);
		bool bAllowed = true;
		if (CharacterOwner->HasAuthority())
		{
			// Les règles ont le dernier mot : endurance, recharge, entrave.
			UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
			bAllowed = Zone && Zone->Dodge(CastChecked<AAelyraBody>(CharacterOwner), Way);
			if (!bAllowed && !CharacterOwner->IsLocallyControlled()) ClientDodgeRefused();
		}
		const aelyra::Rules& Rules = Data->reference.rules;
		if (bAllowed) BeginLunge(Way * Rules.dodge_distance / Rules.dodge_duration * AelyraNative::Meter, float(Rules.dodge_duration));
	}
	bDodge = false;
	// Un élan qui finit au milieu d'un pas ne couvre que sa part : la distance ne dépend pas du nombre d'images par seconde.
	LungeShare = LungeTime > 0 && DeltaSeconds > 0 ? FMath::Min(1.f, LungeTime / DeltaSeconds) : 0.f;
}

void UAelyraMovementComponent::CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration)
{
	if (LungeShare > 0) Velocity = LungeVelocity * LungeShare;
	else Super::CalcVelocity(DeltaTime, Friction, bFluid, BrakingDeceleration);
}

void UAelyraMovementComponent::OnMovementUpdated(float DeltaSeconds, const FVector& OldLocation, const FVector& OldVelocity)
{
	Super::OnMovementUpdated(DeltaSeconds, OldLocation, OldVelocity);
	if (LungeTime <= 0) return;
	LungeTime -= DeltaSeconds;
	if (LungeTime > 1.e-4f) return;
	LungeTime = LungeShare = 0;
	const FVector Run = Velocity.GetClampedToMaxSize2D(GetMaxSpeed());
	Velocity = FVector(Run.X, Run.Y, Velocity.Z);
}

void UAelyraMovementComponent::UpdateFromCompressedFlags(uint8 Flags)
{
	Super::UpdateFromCompressedFlags(Flags);
	bSprint = (Flags & FLAG_Sprint) != 0;
	bDodge = (Flags & FLAG_Dodge) != 0;
	if (bDodge)
		if (const FCharacterNetworkMoveData* Received = GetCurrentNetworkMoveData()) DodgeYaw = static_cast<const FAelyraMoveData*>(Received)->DodgeYaw;
}

bool UAelyraMovementComponent::ServerExceedsAllowablePositionError(float ClientTimeStamp, float DeltaTime, const FVector& Accel, const FVector& ClientWorldLocation, const FVector& RelativeClientLocation, FMovementBaseInterfaceData* ClientMovementBaseInterfaceData, FName ClientBaseBoneName, uint8 ClientMovementMode)
{
	// On suspend la correction, jamais l'autorité : la position du serveur ne bouge pas, et l'écart est corrigé dès la fin du délai.
	if (GetWorld()->GetTimeSeconds() < ForgiveUntil && FVector::DistSquared(ClientWorldLocation, UpdatedComponent->GetComponentLocation()) < FMath::Square(ForgiveDistance)) return false;
	return Super::ServerExceedsAllowablePositionError(ClientTimeStamp, DeltaTime, Accel, ClientWorldLocation, RelativeClientLocation, ClientMovementBaseInterfaceData, ClientBaseBoneName, ClientMovementMode);
}

void UAelyraMovementComponent::OnClientCorrectionReceived(FNetworkPredictionData_Client_Character& ClientData, float TimeStamp, FVector NewLocation, FVector NewVelocity, FMovementBaseInterfaceData* NewMovementBaseInterfaceData, FName NewBaseBoneName, bool bHasBase, bool bBaseRelativePosition, uint8 ServerMovementMode, FVector ServerGravityDirection)
{
	++Corrections;
	Super::OnClientCorrectionReceived(ClientData, TimeStamp, NewLocation, NewVelocity, NewMovementBaseInterfaceData, NewBaseBoneName, bHasBase, bBaseRelativePosition, ServerMovementMode, ServerGravityDirection);
}

// Le serveur n'a pas esquivé : sans cela, les pas gardés par le client rejoueraient son esquive à chaque correction.
void UAelyraMovementComponent::ClientDodgeRefused_Implementation()
{
	bDodge = false;
	LungeTime = LungeShare = 0;
	if (!ClientPredictionData) return;
	auto Forget = [](const FSavedMovePtr& Move)
	{
		if (!Move.IsValid()) return;
		FAelyraSavedMove& Saved = static_cast<FAelyraSavedMove&>(*Move);
		Saved.bDodge = false;
		Saved.LungeTime = 0;
	};
	for (const FSavedMovePtr& Move : ClientPredictionData->SavedMoves) Forget(Move);
	Forget(ClientPredictionData->PendingMove);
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
