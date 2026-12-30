// Corps d'un joueur. Entre dans la zone quand un contrôleur le prend, en sort quand il le lâche.
#pragma once
#include "AelyraBody.h"
#include "AelyraCharacter.generated.h"

class UCameraComponent;
class USpringArmComponent;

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

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra") TObjectPtr<USpringArmComponent> Arm;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Aelyra") TObjectPtr<UCameraComponent> Camera;

private:
	void Quit();
	bool bEyes = false;
};
