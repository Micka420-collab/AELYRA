// Les gestes d'un contrôleur tels que le jeu les a déclarés, pour y remettre les touches choisies, et le bouton « tenu avec ».
#pragma once
#include "Components/ActorComponent.h"
#include "EnhancedActionKeyMapping.h"
#include "EnhancedPlayerInput.h"
#include "InputMappingContext.h"
#include "InputTriggers.h"
#include "AelyraTouches.generated.h"

USTRUCT()
struct FAelyraTouche
{
	GENERATED_BODY()
	UPROPERTY(Transient) TObjectPtr<UInputMappingContext> Context;
	UPROPERTY(Transient) FEnhancedActionKeyMapping Row;
};

// Vit et meurt avec le contrôleur : un sous-système du joueur traverse les cartes, et ne doit pas en retenir une.
UCLASS(NotBlueprintable)
class UAelyraTouches : public UActorComponent
{
	GENERATED_BODY()
public:
	UPROPERTY(Transient) TArray<FAelyraTouche> Rows;
};

// Un bouton de manette seul, ou tenu avec LT ou RT. Un appui commencé dans un cas ne finit jamais dans l'autre : relâcher LT
// avant X ne lance pas ce que X fait seul. La « Chorded Action » d'Unreal a un état « en cours » dès que LT est tenu ; un geste
// branché sur Started, comme les techniques, partirait alors sans que X soit touché.
UCLASS(NotBlueprintable)
class UAelyraTenue : public UInputTrigger
{
	GENERATED_BODY()
public:
	UPROPERTY() FKey With;                                       // à tenir ; vide : aucun
	UPROPERTY() TArray<FKey> Against;                            // à ne pas tenir : une autre action s'en sert

protected:
	virtual ETriggerState UpdateState_Implementation(const UEnhancedPlayerInput* PlayerInput, FInputActionValue ModifiedValue, float) override
	{
		if (!IsActuated(ModifiedValue)) { bSpent = false; return ETriggerState::None; }
		bSpent = bSpent || (With.IsValid() && !PlayerInput->IsPressed(With)) || Against.ContainsByPredicate([PlayerInput](const FKey& Key) { return PlayerInput->IsPressed(Key); });
		return bSpent ? ETriggerState::None : ETriggerState::Triggered;
	}

private:
	bool bSpent = false;
};
