// État de combat d'un corps, recopié du moteur de zone, et porte d'entrée des techniques de son joueur.
//
// Le serveur écrit, tout le monde lit la vie, les états et le geste en cours ; seul le propriétaire reçoit son endurance et ses
// recharges. Un client ne fait que demander.
#pragma once
#include "Components/ActorComponent.h"
#include "Templates/PimplPtr.h"
#include "AelyraTypes.h"
#include "AelyraCombatComponent.generated.h"

class UAelyraProfileComponent;
class UAelyraRealmSubsystem;
namespace aelyra { class Beats; struct Ability; }

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FAelyraCueSignature, const FAelyraCue&, Cue);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FAelyraRefusedSignature, FName, What, const FString&, Why);
DECLARE_DYNAMIC_MULTICAST_DELEGATE(FAelyraVitalsSignature);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FAelyraGestureSignature, const FAelyraGesture&, Gesture, EAelyraBeat, Beat);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_ThreeParams(FAelyraStatusSignature, EAelyraStatus, State, bool, bOn, float, Until);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FAelyraGroundSignature, const FAelyraGround&, Ground, bool, bOn);

UCLASS(ClassGroup = "Aelyra", meta = (BlueprintSpawnableComponent))
class AELYRARUNTIME_API UAelyraCombatComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UAelyraCombatComponent();

	// -- visible de tous
	UPROPERTY(ReplicatedUsing = OnRep_Vitals, BlueprintReadOnly, Category = "Aelyra") float Health = 1;
	UPROPERTY(ReplicatedUsing = OnRep_Vitals, BlueprintReadOnly, Category = "Aelyra") float HealthMax = 1;
	UPROPERTY(ReplicatedUsing = OnRep_Vitals, BlueprintReadOnly, Category = "Aelyra") float Shield = 0;
	UPROPERTY(ReplicatedUsing = OnRep_Vitals, BlueprintReadOnly, Category = "Aelyra") bool bAlive = true;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") bool bFighting = false;
	UPROPERTY(ReplicatedUsing = OnRep_Kind, BlueprintReadOnly, Category = "Aelyra") FName Kind;     // classe ou créature
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") FName Variant;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int32 Level = 1;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") bool bReturning = false;  // créature qui rentre chez elle : on ne la vise plus
	UPROPERTY(ReplicatedUsing = OnRep_Statuses, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraStatusRow> Statuses;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") FAelyraCast Casting;
	// Le geste tel qu'il se montre ici, à jour à tout instant. Pour notre propre corps, sa préparation devance le serveur (bPredicted).
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FAelyraGesture Gesture;
	// Posture d'une créature, en centièmes : à 100 elle s'ouvre, jusqu'à `OpenUntil`. Un joueur n'en a pas : toujours 0.
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") uint8 Poise = 0;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") float OpenUntil = 0;  // heure du serveur
	UPROPERTY(ReplicatedUsing = OnRep_Grounds, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraGround> Grounds;  // sols posés par ce corps
	UPROPERTY(Replicated) uint32 Id = 0;                                           // jamais réutilisé tant que la zone vit
	// Course et élan, pour les animations de ceux qui regardent : lire plutôt IsSprinting et IsLunging du déplacement.
	UPROPERTY(Replicated) bool bRuns = false;
	UPROPERTY(Replicated) bool bLunges = false;

	// -- propriétaire seul
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") float Endurance = 0;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") float EnduranceMax = 0;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int32 Gauge = 0;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int32 GaugeMax = 0;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") FAelyraBelt Belt;
	// Techniques connues : celles de la voie d'abord, puis celles de la classe dans l'ordre où elles s'apprennent.
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FName> Abilities;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraCooldown> Cooldowns;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") float Riposte = 0;  // heure du serveur : jusque-là, une garde récente permet de riposter

	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraCueSignature OnCue;
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraRefusedSignature OnRefused;
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraVitalsSignature OnVitals;
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraVitalsSignature OnKind;      // ce corps vient de dire son école ou son espèce, ou d'en changer
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraVitalsSignature OnGrounds;
	// Chaque temps d'un geste, une fois et dans l'ordre : Ready, puis Strike et Done, ou Broken. Les heures peuvent changer en route :
	// relire `Gesture`.
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraGestureSignature OnGesture;
	// Un état commence, est prolongé, ou finit. Une seule annonce, même posé par plusieurs à la fois.
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraStatusSignature OnState;
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraGroundSignature OnGround;

	// -- demandes du joueur local. Refusées d'emblée si l'état connu suffit à le savoir.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") bool UseAbility(FName Ability, AActor* Target);
	UFUNCTION(BlueprintCallable, Category = "Aelyra") bool UseAbilityAt(FName Ability, FVector Point);
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void DrinkPotion();
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void DrinkRemedy();
	// Direction voulue, nulle pour reculer. Prédite : le geste part sans attendre le serveur.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") bool Dodge(FVector Direction);

	// -- lecture pour les écrans
	UFUNCTION(BlueprintPure, Category = "Aelyra") float ServerTime() const;
	UFUNCTION(BlueprintPure, Category = "Aelyra") float CooldownLeft(FName Ability) const;
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool HasStatus(EAelyraStatus Status) const;
	// Technique d'une touche : 0 à 7 pour la classe, 8 et 9 pour la voie. Vide si elle n'est pas encore apprise.
	UFUNCTION(BlueprintPure, Category = "Aelyra") FName AbilityAt(int32 Slot) const;
	// Secondes avant que ce corps soit libre : geste, retour en garde, élan.
	UFUNCTION(BlueprintPure, Category = "Aelyra") float BusyLeft() const;
	// Ce que ce joueur sait suffit à dire si cette technique partirait maintenant. `Early` : avance permise sur la fin d'un geste.
	bool CanUse(const aelyra::Ability& Ability, float Early = 0) const;
	bool CanDodge() const;
	void ForgetDodge() { DodgeReady = 0; }                                         // l'esquive demandée n'a pas eu lieu
	bool IsCasting() const { return !Casting.Ability.IsNone(); }
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsOpen() const { return OpenUntil > ServerTime(); }

	// -- appelé par le moteur de zone, sur le serveur
	void SetId(uint32 Fresh);
	void Mirror(const UAelyraRealmSubsystem& Zone);
	void Act(const UAelyraRealmSubsystem& Zone);                                   // le geste seul, sans attendre le pas suivant
	void Lay(TArray<FAelyraGround>&& Now);
	void Refit() { bRefit = true; }                                                // classe, techniques ou niveau à relire
	void Queue(const FAelyraCue& Cue) { Cues.Add(Cue); }
	void Flush();
	// Le corps disparaît. Vrai s'il reste des faits à montrer : le laisser à terre un instant, le temps qu'ils arrivent.
	bool Depart();
	void Refuse(FName What, const FString& Why);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
	UPROPERTY(ReplicatedUsing = OnRep_Told) FAelyraGesture Told;                   // ce que le serveur dit du geste
	TPimplPtr<aelyra::Beats> Beats;                                                // ce qui en a déjà été montré ici
	TArray<FAelyraCue> Cues;
	bool bRefit = true;
	double AskReady = 0;                                                           // une demande à la fois tant que la réponse voyage
	double DodgeReady = 0;                                                         // prédiction locale, en temps du monde

	bool Ask(FName Ability, AActor* Target, bool bPoint, const FVector& Point);
	void Guess(const aelyra::Ability& Ability, AActor* Target, bool bPoint, const FVector& Point);
	void DropGuess();
	float Ping() const;                                                            // aller-retour, en secondes
	const UAelyraProfileComponent* Profile() const;                                // joueur local seulement
	void Wear(TArray<FAelyraStatusRow>&& Now);
	// `Slot` : place dans `Abilities`. Un octet, et aucun nom venu d'un client n'entre dans la table des noms du serveur.
	UFUNCTION(Server, Reliable, WithValidation) void ServerCast(uint8 Slot, AActor* Target, bool bPoint, FVector_NetQuantize10 Point);
	UFUNCTION(Server, Reliable) void ServerDrink(bool bRemedy);
	UFUNCTION(Client, Unreliable) void ClientRefused(FName What, const FString& Why);
	UFUNCTION(NetMulticast, Unreliable) void MulticastCues(const TArray<FAelyraCue>& Batch);
	UFUNCTION() void OnRep_Vitals();
	UFUNCTION() void OnRep_Kind();
	UFUNCTION() void OnRep_Told();
	UFUNCTION() void OnRep_Statuses(const TArray<FAelyraStatusRow>& Before);
	UFUNCTION() void OnRep_Grounds(const TArray<FAelyraGround>& Before);
};
