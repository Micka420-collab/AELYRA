// Corps d'un joueur. Entre dans la zone quand un contrôleur le prend, en sort quand il le lâche.
#pragma once
#include "AelyraBody.h"
#include "AelyraCharacter.generated.h"

class UCameraComponent;
class UAelyraCameraArm;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FAelyraLookSignature);

UCLASS()
class AELYRARUNTIME_API AAelyraCharacter : public AAelyraBody
{
	GENERATED_BODY()
public:
	explicit AAelyraCharacter(const FObjectInitializer& Init);

	virtual void PossessedBy(AController* NewController) override;
	virtual void UnPossessed() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void FellOutOfWorld(const UDamageType& Cause) override;
	virtual FText Title() const override;
	void Enter();
	// De l'épaule aux yeux du personnage, et retour. Chez ce joueur seulement : les autres et le serveur n'en savent rien.
	void SwitchView();
	bool SeesFromEyes() const { return bEyes; }
	void Veil(bool bOn);                  // son propre corps ne lui cache pas la vue ; les autres le voient toujours
	UFUNCTION(BlueprintPure, Category = "Aelyra") UAelyraCameraArm* GetArm() const { return Arm; }

	// Héros, école et apparence, chez tous ceux qui voient ce personnage. Ils arrivent ensemble, et `OnLook` ne sonne qu'une fois.
	UPROPERTY(ReplicatedUsing = OnRep_Guise, BlueprintReadOnly, Category = "Aelyra") FAelyraGuise Guise;
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraLookSignature OnLook;
	virtual FName Shape() const override { return Guise.Hero; }
	// Serveur : le nom d'une personne partie en plein combat, dont le corps reste là sans elle. Vide : elle est aux commandes.
	void SetAbsent(const FString& Name);
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsAbsent() const { return !Absent.IsEmpty(); }
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra") TObjectPtr<UAelyraCameraArm> Arm;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra") TObjectPtr<UCameraComponent> Camera;

	virtual void BeginPlay() override;

private:
	UPROPERTY(Replicated) FString Absent;
	UFUNCTION() void OnRep_Guise();
	UFUNCTION() void Recognize();         // serveur : relit la fiche de la zone après une entrée ou un changement d'école
	void Quit();
	bool bEyes = false, bVeiled = false;
};
