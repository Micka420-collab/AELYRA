// Corps présent dans une zone : personnage ou créature. Porte l'état de combat et joue ce qu'on lui montre.
#pragma once
#include "GameFramework/Character.h"
#include "AelyraTypes.h"
#include "AelyraBody.generated.h"

class UAelyraBeast;
class UAelyraCombatComponent;
class UAelyraMovementComponent;
class UAnimSequence;
class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;

UCLASS(Abstract)
class AELYRARUNTIME_API AAelyraBody : public ACharacter
{
	GENERATED_BODY()
public:
	explicit AAelyraBody(const FObjectInitializer& Init);

	UFUNCTION(BlueprintPure, Category = "Aelyra") UAelyraCombatComponent* GetCombat() const { return Combat; }
	UAelyraMovementComponent* GetMovement() const;
	UFUNCTION(BlueprintPure, Category = "Aelyra") virtual FText Title() const;
	FVector Feet() const;
	virtual void Jump() override;

	// Fait à montrer, chez tous ceux qui voient ce corps. Le réglage « Présentation » s'en charge ; un Blueprint peut y ajouter.
	virtual void Show(const FAelyraCue& Cue);
	UFUNCTION(BlueprintImplementableEvent, Category = "Aelyra") void OnShown(const FAelyraCue& Cue);

	// Le corps vient de recevoir son modèle : il prend ses gestes, et le volume d'attente disparaît. Fait tout seul au départ.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Dressed();
	// Il devient cette bête : son maillage, ses animations, et ce qui n'apparaît que le temps d'un coup. Sans effet sur un serveur dédié.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Become(UAelyraBeast* Kin);
	const UAelyraBeast* GetBeast() const { return Beast; }
	// Montre les maillages à part que demande cette attaque, à cette seconde de son animation. Appelé par l'animation de la bête.
	void ShowParts(FName Attack, const UAnimSequence* Sequence, double Time);
	// Secondes pendant lesquelles un corps vaincu s'affaisse avant de tomber selon son poids. Sans volumes physiques, il s'étend simplement.
	UPROPERTY(EditDefaultsOnly, Category = "Aelyra", meta = (Units = "s")) float FallAfter = .4f;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra") TObjectPtr<UAelyraCombatComponent> Combat;
	// Volume visible tant qu'aucun modèle n'est posé. Il disparaît dès que le corps en a un.
	UPROPERTY(VisibleAnywhere, Category = "Aelyra") TObjectPtr<UStaticMeshComponent> Stand;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual bool CanJumpWhileFalling() const override;
	UFUNCTION() void Settle();
	// Demande le modèle de son corps et l'arme de son école, sans arrêter l'image.
	UFUNCTION() void Outfit();
	// Corps à montrer : l'espèce d'une créature, le héros d'un joueur.
	virtual FName Shape() const;

private:
	UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> Held;  // l'arme de son école, si les réglages en donnent une
	UPROPERTY(Transient) TObjectPtr<UAelyraBeast> Beast;
	UPROPERTY(Transient) TArray<TObjectPtr<USkeletalMeshComponent>> Parts;  // dans l'ordre de ceux de la bête ; nul s'il en manque un
	FName Worn, Shown;                    // école dont il porte l'arme, corps dont il porte le modèle, ou qu'il attend
	bool bLent = false;                   // modèle pris dans les réglages, pas dans un Blueprint
	FTimerHandle Fall;
	FName Solid;                          // collisions du modèle avant la chute
	bool bFallen = false;
	float Falling = 0;                    // secondes depuis que son poids l'emporte
	double Carried = 0;                   // élan qu'il avait alors, en cm/s
	void Equip(USkeletalMesh* Model, UStaticMesh* Weapon);
	void Grip(bool bHand);                // l'arme suit sa fiche ou, quand le corps tombe, la main qui la tenait
	void Collapse();                      // le corps vaincu suit son poids, chez ceux qui le voient seulement
	void Stir(const FAelyraCue& Cue);     // le corps accuse le coup
};
