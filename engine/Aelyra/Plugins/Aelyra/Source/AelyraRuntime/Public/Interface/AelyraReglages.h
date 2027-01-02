// Réglages de cet appareil : lit la table, applique à Unreal, garde dans GameUserSettings.ini et pose les touches choisies.
//
// Des préférences : rien ne passe par le serveur, aucune progression n'est écrite. Les règles sont dans native/interface/host/
// preferences, essayées sans Unreal. UAelyraEcrans lui confie les demandes de l'écran Reglages. Le sous-système du joueur local
// survit aux changements de carte et n'existe pas sur un serveur dédié.
#pragma once
#include "Containers/Ticker.h"
#include "InputCoreTypes.h"
#include "Subsystems/LocalPlayerSubsystem.h"
#include "Templates/PimplPtr.h"
#include <string>
#include "AelyraReglages.generated.h"

class APlayerController;
class UAelyraTouches;
class UInputMappingContext;
struct FAelyraReglagesBody;
namespace aelyra::ui { class Settings; }

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FAelyraReglagesSignature);

UCLASS()
class AELYRARUNTIME_API UAelyraReglages : public ULocalPlayerSubsystem
{
	GENERATED_BODY()
public:
	// Valeur en vigueur d'une clé de la table : « contraste », « touche.sauter ». Vide si elle n'existe pas.
	UFUNCTION(BlueprintPure, Category = "Aelyra") FString GetValue(const FString& Key) const;
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsOn(const FString& Key) const;
	// Ce que la personne lit sur la touche d'une action de la table : « E », « Maj », ou son bouton si elle n'a pas de touche.
	// `bPad` : la manette est en main, son bouton passe d'abord.
	UFUNCTION(BlueprintPure, Category = "Aelyra") FString GetKeyLabel(const FString& Action, bool bPad = false) const;
	// Un réglage vient d'être appliqué.
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraReglagesSignature OnApplied;

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	// -- pour UAelyraEcrans
	bool IsReady() const { return bReady; }                      // la table est lue
	float GetTextScale() const { return TextScale; }
	bool Prepare(aelyra::ui::Settings& Page) const;              // la table, une fois par écran
	void Enter();                                                // écran ouvert : relit ce que l'appareil permet et ce qui est écrit
	bool PadChanged();                                           // une manette vient d'être branchée ou débranchée
	void Show(aelyra::ui::Settings& Page) const;                 // la machine et les valeurs en vigueur
	std::string Request(const std::string& Verb, const std::string& Key, const std::string& Value);   // raison d'un refus, vide sinon
	void Leave();                                                // écran fermé : un essai sans réponse revient, le reste s'écrit
	void SoundAgain();                                           // le volume revient à 1 à chaque carte

	// Touches. Un geste est reconnu à la touche que le jeu lui donne au départ : celle de la table des réglages.
	void Adopt(APlayerController& Owner, UInputMappingContext& Context);
	void Forget(const UInputMappingContext& Context);
	std::string Spell(const FKey& Key) const;                    // nom exact dans la table, vide si elle ne la connaît pas
	std::string Heard(const FKey& Held, const FKey& Key, uint32 Code) const;    // touche captée, pour ui::Settings::caught
	bool Leads(const FKey& Key) const;                           // LT, RT : attendre la suite

private:
	TPimplPtr<FAelyraReglagesBody> Body;
	TWeakObjectPtr<UAelyraTouches> Touches;
	FTSTicker::FDelegateHandle Applying;
	FDelegateHandle Loaded;
	float TextScale = 1;
	bool bReady = false;

	int32 Level(const char* Key) const;
	void Survey();                                               // ce que l'appareil permet
	bool Read();
	void Limit();                                                // dit ce que le jeu ne sait pas encore appliquer
	void Soon(uint8 Parts);                                      // à l'image suivante : un profil règle sept valeurs d'un coup
	void Settle();
	void Apply(uint8 Parts, bool bFirst = false);
	void ApplyImage();
	void ApplyDisplay(bool bFirst);
	void ApplyColors();
	void ApplyKeys();
	void Write();
};
