// Déplacement prédit. Le Character Movement d'Unreal fait le travail ; ce composant y ajoute la course, l'esquive et les élans.
//
// Un joueur distant bouge chez lui sans attendre, et le serveur refait chacun de ses pas. Les deux ne tombent d'accord que si
// chaque pas est refait avec la même allure et le même élan. L'esquive naît chez le joueur : elle voyage dans ses pas. Tout le
// reste naît sur le serveur (ralenti d'une incantation, projection, charge) : il part sous forme d'ordre numéroté, le joueur
// l'applique au début d'un pas, et ce pas porte le numéro. Le serveur l'applique au même pas, ou de lui-même passé un court délai.
// Deux ordres gardent leur écart : un joueur ne peut pas appliquer d'un coup un ralentissement et sa fin.
//
// Un élan est une vitesse imposée pendant un temps donné, sans source de root motion : celles d'Unreal ne démarrent pas au même
// instant des deux côtés quand elles se suivent.
#pragma once
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/CharacterMovementReplication.h"
#include "AelyraMovementComponent.generated.h"

class UAelyraCombatComponent;

// Ce que les règles imposent à un corps : son allure et, parfois, un élan.
USTRUCT()
struct FAelyraOrder
{
	GENERATED_BODY()
	UPROPERTY() uint8 Number = 0;
	UPROPERTY() float Walk = 0;      // cm/s
	UPROPERTY() float Sprint = 1;    // multiplicateur
	UPROPERTY() FVector_NetQuantize10 Push = FVector_NetQuantize10(ForceInitToZero);  // cm/s
	UPROPERTY() float Duration = 0;  // zéro : pas d'élan
	UPROPERTY() float After = 0;     // secondes écoulées depuis l'ordre précédent
};

struct FAelyraMoveData : public FCharacterNetworkMoveData
{
	uint8 Order = 0;       // dernier ordre appliqué
	uint8 Dodge = 0;       // numéro de l'esquive en cours
	uint8 DodgeYaw = 0;
	uint16 DodgeAge = 0;   // temps passé dans cette esquive à la fin du pas
	virtual void ClientFillNetworkMoveData(const FSavedMove_Character& ClientMove, ENetworkMoveType MoveType) override;
	virtual bool Serialize(UCharacterMovementComponent& CharacterMovement, FArchive& Ar, UPackageMap* PackageMap, ENetworkMoveType MoveType) override;
};

struct FAelyraMoveDataContainer : public FCharacterNetworkMoveDataContainer
{
	FAelyraMoveDataContainer();
	FAelyraMoveData Moves[3];
};

// Ce dont dépend le résultat d'un pas, en plus de ce que le moteur retient déjà. Gardé avec chaque pas, remis avant de le rejouer.
struct FAelyraGait
{
	uint8 Order = 0;
	float Walk = 0, Sprint = 1;
	float LungeTime = 0;       // reste à parcourir, en secondes
	FVector LungeVelocity = FVector::ZeroVector;
	bool bDodging = false;     // l'élan en cours est une esquive
	bool bDodge = false;       // une esquive commence à ce pas
	uint8 Dodge = 0, DodgeYaw = 0;
	float Ledge = 0;           // le pied vient de quitter un bord : temps pendant lequel un saut reste permis
};

UCLASS()
class AELYRARUNTIME_API UAelyraMovementComponent : public UCharacterMovementComponent
{
	GENERATED_BODY()
public:
	UAelyraMovementComponent();

	void Sprint(bool bOn) { bSprint = bOn; }
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsSprinting() const;
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsLunging() const;
	// Allure permise en ce moment, en cm/s, sans la course.
	UFUNCTION(BlueprintPure, Category = "Aelyra") float GetWalk() const { return Gait.Walk; }
	float GetLungeLeft() const { return FMath::Max(0.f, Gait.LungeTime); }
	bool IsOnLedge() const { return Gait.Ledge > 0; }

	// -- poids et confort. Le joueur et le serveur refont le même pas : à changer dans la classe du corps, jamais en jeu.
	// Au-delà du pas, le corps lancé prend sa vitesse et change de direction moins vite. Parts gardées à pleine course.
	UPROPERTY(EditDefaultsOnly, Category = "Aelyra", meta = (ClampMin = "0.1", ClampMax = "1")) float SprintPush = .5f;
	UPROPERTY(EditDefaultsOnly, Category = "Aelyra", meta = (ClampMin = "0.1", ClampMax = "1")) float SprintGrip = .55f;
	UPROPERTY(EditDefaultsOnly, Category = "Aelyra") float LedgeTime = .12f;     // saut permis juste après un bord
	UPROPERTY(EditDefaultsOnly, Category = "Aelyra") float JumpEarly = .13f;     // saut pressé juste avant de toucher le sol
	UPROPERTY(EditDefaultsOnly, Category = "Aelyra") float GestureTurn = 1800;   // vers une cible, degrés par seconde
	UPROPERTY(EditDefaultsOnly, Category = "Aelyra") float GestureHold = .35f;   // après un coup, le corps reste tourné vers lui

	// Joueur local : demande une esquive au prochain pas. `Direction` nulle : reculer.
	void WantDodge(const FVector& Direction);
	// Joueur local : la touche de saut vient d'être pressée.
	void WantJump();
	// Serveur : allure permise par les règles. À appeler à chaque pas de zone.
	void Allow(float Walk, float SprintRate);
	// Serveur : élan décidé par les règles (projection, charge, bond). `Push` en cm/s.
	void Lunge(const FVector& Push, float Duration);
	// Serveur : le corps quitte la zone. Immobile jusqu'à la prochaine allure permise.
	void Forget();
	// Serveur : une nouvelle connexion prend ce corps. Ses ordres et ses pas se recomptent depuis le début ; un élan subi, lui, va au bout.
	void Renew();
	// Tourne le corps vers un point le temps d'un geste.
	void Face(const FVector& Point, float Duration);

	// Corrections reçues du serveur depuis le début : la mesure d'une bonne prédiction, montrée par l'écran d'essai.
	int32 GetCorrections() const { return Corrections; }
	// Dernier ordre du serveur appliqué dans les pas.
	uint8 GetOrder() const { return Gait.Order; }

	// Publics pour qu'un essai puisse jouer un client modifié : ses ordres, et ce qu'il écrit dans ses pas. Chez le serveur, sans effet.
	UFUNCTION(Client, Reliable) void ClientOrder(const FAelyraOrder& Order);
	using UCharacterMovementComponent::GetNetworkMoveDataContainer;
	using UCharacterMovementComponent::SetNetworkMoveDataContainer;

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
	virtual float GetMaxSpeed() const override;
	virtual bool CanAttemptJump() const override;
	virtual bool DoJump(bool bReplayingMoves, float DeltaTime) override;
	virtual void CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration) override;
	virtual void UpdateCharacterStateBeforeMovement(float DeltaSeconds) override;
	virtual FRotator ComputeOrientToMovementRotation(const FRotator& CurrentRotation, float DeltaTime, FRotator& DeltaRotation) const override;
	virtual FNetworkPredictionData_Client* GetPredictionData_Client() const override;

protected:
	virtual void OnMovementUpdated(float DeltaSeconds, const FVector& OldLocation, const FVector& OldVelocity) override;
	virtual void OnMovementModeChanged(EMovementMode PreviousMovementMode, uint8 PreviousCustomMode) override;
	virtual void UpdateFromCompressedFlags(uint8 Flags) override;
	virtual bool ClientUpdatePositionAfterServerUpdate() override;
	virtual bool CanDelaySendingMove(const FSavedMovePtr& NewMove) override;
	virtual void OnClientCorrectionReceived(FNetworkPredictionData_Client_Character& ClientData, float TimeStamp, FVector NewLocation, FVector NewVelocity, FMovementBaseInterfaceData* NewMovementBaseInterfaceData, FName NewBaseBoneName, bool bHasBase, bool bBaseRelativePosition, uint8 ServerMovementMode, FVector ServerGravityDirection) override;
	using UCharacterMovementComponent::OnClientCorrectionReceived;

private:
	friend class FAelyraSavedMove;

	uint8 bSprint : 1;
	FAelyraGait Gait;
	float LungeShare = 0;                // part de ce pas couverte par l'élan
	float LeadShare = 0;                 // serveur : part de ce pas vécue avant l'esquive qui y commence
	FVector LeadVelocity = FVector::ZeroVector;
	float DodgeAge = 0;                  // serveur : temps que le joueur a déjà passé dans l'esquive qu'il annonce
	TArray<TPair<double, FAelyraOrder>> Orders;  // pas encore appliqués, et l'heure où ils ont été donnés ou reçus
	FAelyraOrder Given;                  // serveur : dernier ordre donné
	double GivenAt = -1;                 // serveur : son heure
	double Allowed = 0;                  // serveur : heure du dernier pas de zone
	double Clock = 0;                    // temps de pas vécu depuis le début, le même chez le joueur et chez le serveur
	double Taken = 0;                    // `Clock` au dernier ordre appliqué
	uint8 LastDodge = 0;                 // serveur : dernière esquive jugée, acceptée ou non
	uint8 SentOrder = 0;                 // client : dernier ordre annoncé au serveur
	double FaceUntil = 0;
	float FaceYaw = 0;
	double JumpUntil = 0;                // joueur local : saut pressé un peu tôt, gardé jusque-là
	int32 Corrections = 0;
	UPROPERTY(Transient) TObjectPtr<UAelyraCombatComponent> Combat;
	FAelyraMoveDataContainer MoveData;

	bool IsRemote() const;               // serveur : un joueur distant mène ce corps
	void Give(FAelyraOrder Order);
	void Obey(uint8 Upto);
	void Take(const FAelyraOrder& Order);
	void TakeNext();
	bool IsDue(double Slack) const;      // le premier ordre en attente a laissé au précédent le temps qui lui revient
	void BeginLunge(const FVector& Push, float Duration, bool bIsDodge);
	FVector Exit() const;                // vitesse au sortir d'un élan
	bool Gaze(double& Yaw) const;        // vers où se tourne un corps qui agit ; faux : comme il marche
	UFUNCTION(Client, Reliable) void ClientDodgeRefused(uint8 Number);
};
