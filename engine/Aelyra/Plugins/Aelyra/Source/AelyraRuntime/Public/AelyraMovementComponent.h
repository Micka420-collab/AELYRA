// Déplacement prédit. Le Character Movement d'Unreal fait le travail ; ce composant y ajoute la course, l'esquive et les élans.
//
// La vitesse vient du moteur de zone. L'esquive voyage dans le flux de déplacement, au pas exact où elle commence : client et
// serveur la rejouent donc au même endroit. Un élan est une vitesse imposée pendant un temps donné, sans source de root motion :
// celles d'Unreal ne démarrent pas au même instant des deux côtés quand elles se suivent.
#pragma once
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/CharacterMovementReplication.h"
#include "AelyraMovementComponent.generated.h"

class UAelyraCombatComponent;

struct FAelyraMoveData : public FCharacterNetworkMoveData
{
	uint8 DodgeYaw = 0;
	virtual void ClientFillNetworkMoveData(const FSavedMove_Character& ClientMove, ENetworkMoveType MoveType) override;
	virtual bool Serialize(UCharacterMovementComponent& CharacterMovement, FArchive& Ar, UPackageMap* PackageMap, ENetworkMoveType MoveType) override;
};

struct FAelyraMoveDataContainer : public FCharacterNetworkMoveDataContainer
{
	FAelyraMoveDataContainer();
	FAelyraMoveData Moves[3];
};

UCLASS()
class AELYRARUNTIME_API UAelyraMovementComponent : public UCharacterMovementComponent
{
	GENERATED_BODY()
public:
	UAelyraMovementComponent();

	void Sprint(bool bOn) { bSprint = bOn; }
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsSprinting() const;
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsLunging() const { return LungeTime > 0; }

	// Joueur local : demande une esquive au prochain pas. `Direction` nulle : reculer.
	void WantDodge(const FVector& Direction);
	// Serveur : élan décidé par les règles (charge, bond). `Push` en cm/s.
	void Lunge(const FVector& Push, float Duration);
	// Tourne le corps vers un point le temps d'un geste.
	void Face(const FVector& Point, float Duration);

	// Corrections reçues du serveur depuis le début : la mesure d'une bonne prédiction, montrée par l'écran d'essai.
	int32 GetCorrections() const { return Corrections; }

	virtual void BeginPlay() override;
	virtual float GetMaxSpeed() const override;
	virtual bool CanAttemptJump() const override;
	virtual void CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration) override;
	virtual void UpdateCharacterStateBeforeMovement(float DeltaSeconds) override;
	virtual FRotator ComputeOrientToMovementRotation(const FRotator& CurrentRotation, float DeltaTime, FRotator& DeltaRotation) const override;
	virtual FNetworkPredictionData_Client* GetPredictionData_Client() const override;

protected:
	virtual void OnMovementUpdated(float DeltaSeconds, const FVector& OldLocation, const FVector& OldVelocity) override;
	virtual void UpdateFromCompressedFlags(uint8 Flags) override;
	virtual bool ServerExceedsAllowablePositionError(float ClientTimeStamp, float DeltaTime, const FVector& Accel, const FVector& ClientWorldLocation, const FVector& RelativeClientLocation, FMovementBaseInterfaceData* ClientMovementBaseInterfaceData, FName ClientBaseBoneName, uint8 ClientMovementMode) override;
	using UCharacterMovementComponent::ServerExceedsAllowablePositionError;
	virtual void OnClientCorrectionReceived(FNetworkPredictionData_Client_Character& ClientData, float TimeStamp, FVector NewLocation, FVector NewVelocity, FMovementBaseInterfaceData* NewMovementBaseInterfaceData, FName NewBaseBoneName, bool bHasBase, bool bBaseRelativePosition, uint8 ServerMovementMode, FVector ServerGravityDirection) override;
	using UCharacterMovementComponent::OnClientCorrectionReceived;

private:
	friend class FAelyraSavedMove;

	uint8 bSprint : 1;
	uint8 bDodge : 1;
	uint8 DodgeYaw = 0;
	float LungeTime = 0;                 // reste à parcourir, en secondes
	float LungeShare = 0;                // part de ce pas couverte par l'élan
	FVector LungeVelocity = FVector::ZeroVector;
	double ForgiveUntil = 0;             // le client apprend un élan du serveur après coup : on attend qu'il l'ait joué
	float ForgiveDistance = 0;
	double FaceUntil = 0;
	float FaceYaw = 0;
	int32 Corrections = 0;
	UPROPERTY(Transient) TObjectPtr<UAelyraCombatComponent> Combat;
	FAelyraMoveDataContainer MoveData;

	void BeginLunge(const FVector& Push, float Duration);
	UFUNCTION(Client, Reliable) void ClientLunge(FVector_NetQuantize10 Push, float Duration);
	UFUNCTION(Client, Reliable) void ClientDodgeRefused();
};
