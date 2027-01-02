// Touches et intentions du joueur. Aucune règle : chaque geste devient une demande au serveur, sauf l'esquive et la course, prédites.
#pragma once
#include "GameFramework/PlayerController.h"
#include "AelyraTypes.h"
#include "AelyraPlayerController.generated.h"

class AAelyraBody;
class UAelyraFocusComponent;
class UAelyraProfileComponent;
class UInputAction;
class UInputMappingContext;
struct FInputActionValue;

// Une réponse possible à la personne d'en face, prête à être envoyée.
struct FAelyraEntry
{
	FText Label;
	FString Verb;
	TArray<FString> Args;
};

UCLASS(Config = Game)
class AELYRARUNTIME_API AAelyraPlayerController : public APlayerController
{
	GENERATED_BODY()
public:
	AAelyraPlayerController();

	UFUNCTION(BlueprintPure, Category = "Aelyra") UAelyraProfileComponent* GetProfile() const { return Profile; }
	UFUNCTION(BlueprintPure, Category = "Aelyra") UAelyraFocusComponent* GetFocusFinder() const { return FocusFinder; }
	UFUNCTION(BlueprintPure, Category = "Aelyra") AAelyraBody* GetTarget() const;
	// Cible choisie par le joueur : elle le reste tant qu'elle est là. Nul : les coups visent d'eux-mêmes la plus évidente.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void SetTarget(AAelyraBody* Body);
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsTargetLocked() const { return bLocked && GetTarget(); }

	// -- gestes, appelables aussi par un écran ou un essai
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Interact();
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void NextTarget();
	// 0 à 7 : techniques de la classe ; 8 et 9 : celles de la voie.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void UseSlot(int32 Slot);
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Dodge();
	// Second geste d'un lieu : tout reprendre dans un coffre ouvert, suivre la quête d'une personne ou d'un indice.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Second();
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void SwitchView();
	TArray<FAelyraEntry> Entries() const;
	// La manette a servi en dernier : c'est son bouton qu'il faut montrer.
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool UsesPad() const { return bPad; }
	const FString& LastNotice() const { return Notice; }
	double NoticeAge() const;

	virtual void PostInitializeComponents() override;
	virtual void SpawnPlayerCameraManager() override;
	virtual void ServerCamera_Implementation(FName NewMode) override;
	virtual void ServerSetSpectatorLocation_Implementation(FVector NewLoc, FRotator NewRot) override;
	virtual bool InputKey(const FInputKeyEventArgs& Params) override;

protected:
	virtual void SetupInputComponent() override;

private:
	UPROPERTY(VisibleAnywhere, Category = "Aelyra") TObjectPtr<UAelyraProfileComponent> Profile;
	UPROPERTY(VisibleAnywhere, Category = "Aelyra") TObjectPtr<UAelyraFocusComponent> FocusFinder;
	UPROPERTY(Transient) TObjectPtr<UInputMappingContext> Keys;
	// Manette : repos des manches (de 0 à 1), vitesse de la caméra manche à fond (degrés par seconde), finesse près du centre.
	UPROPERTY(Config, EditDefaultsOnly, Category = "Aelyra|Manette") float PadDeadZone = .2f;
	UPROPERTY(Config, EditDefaultsOnly, Category = "Aelyra|Manette") float PadYaw = 190;
	UPROPERTY(Config, EditDefaultsOnly, Category = "Aelyra|Manette") float PadPitch = 110;
	UPROPERTY(Config, EditDefaultsOnly, Category = "Aelyra|Manette") float PadCurve = 1.7f;
	TWeakObjectPtr<AAelyraBody> Target;
	bool bLocked = false;  // choisie par le joueur, pas prise d'office
	FVector2D Way = FVector2D::ZeroVector;
	FString Notice;
	double NoticeAt = -100;
	bool bPad = false;
	bool bLatched = false;  // course lancée d'une pression : elle ne s'arrête pas en relâchant la touche

	AAelyraBody* Hero() const;
	FVector Heading(const FVector2D& Input) const;
	void Fire(int32 Slot, bool bHeld);

	void Move(const FInputActionValue& Value);
	void Stand();
	void Look(const FInputActionValue& Value);
	void Orbit(const FInputActionValue& Value);
	void Leap();
	void Land();
	void Run();
	void Walk();
	void Halt();
	void Curtain();
	void Drink();
	void Press(int32 Digit);
	void Hold(int32 Slot);
	void Speak(int32 Channel);
	void Hush(int32 Channel);
	UFUNCTION() void Replied(const FString& Verb, bool bOk, const FString& Why, FName What);
	UFUNCTION() void Refused(FName What, const FString& Why);
	void Tell(const FString& Text);
	virtual void AcknowledgePossession(APawn* Body) override;
};
