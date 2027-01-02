// Écrans d'un joueur : ouvre et ferme, porte les demandes au serveur et rend ses réponses, charge images, polices et sons.
//
// Un seul écran à la fois. Fermé, il garde son état et rend ses images. Les données viennent de UAelyraProfileComponent et des
// règles communes ; l'autorité reste au serveur. Les réglages, eux, viennent de l'appareil : UAelyraReglages.
// Depuis un Blueprint : Get Aelyra Ecrans, puis Open, Close ou Toggle.
#pragma once
#include "Engine/DeveloperSettings.h"
#include "Subsystems/LocalPlayerSubsystem.h"
#include "Templates/PimplPtr.h"
#include "Containers/Ticker.h"
#include "Fonts/SlateFontInfo.h"
#include "InputCoreTypes.h"
#include <string>
#include "AelyraEcrans.generated.h"

class APlayerController;
class UAelyraEcran;
class UAelyraProfileComponent;
class UAelyraReglages;
class UEnhancedInputComponent;
class UInputMappingContext;
class USoundBase;
class UTexture2D;
struct FAelyraEcransBody;
namespace aelyra { struct Json; }
namespace aelyra::ui { class Screen; struct Catalog; struct Font; struct Layout; struct Picture; }

UCLASS(Config = Game, DefaultConfig, meta = (DisplayName = "AELYRA : écrans"))
class AELYRARUNTIME_API UAelyraEcranSettings : public UDeveloperSettings
{
	GENERATED_BODY()
public:
	UAelyraEcranSettings();
	// Dossier des textures nommées dans design/interface/images.json.
	UPROPERTY(Config, EditAnywhere, Category = "Images") FString ArtRoot = TEXT("/Game/Aelyra/Interface");
	// Touches qui ouvrent un écran, et le referment. Une touche de départ de la table des réglages suit le choix de la personne ;
	// Échap et Menu n'y sont jamais données à une action : on peut toujours rouvrir les réglages. Dans l'éditeur, Échap arrête
	// l'essai : si P sert à autre chose, il reste Menu, à la manette.
	UPROPERTY(Config, EditAnywhere, Category = "Touches") TMap<FKey, FName> Keys;
	// Sons nommés par les écrans : Page, Plier, Suivre, Lacher, Refuser, Question, Valider, Fermer…
	UPROPERTY(Config, EditAnywhere, Category = "Sons") TMap<FName, TSoftObjectPtr<USoundBase>> Sounds;
	// Ni fondu ni page qui glisse, pour les personnes que le mouvement gêne.
	UPROPERTY(Config, EditAnywhere, Category = "Accessibilité") bool bCalm = false;
	UPROPERTY(Config, EditAnywhere, Category = "Images") int32 ZOrder = 50;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FAelyraEcranSignature, FName, What);

UCLASS()
class AELYRARUNTIME_API UAelyraEcrans : public ULocalPlayerSubsystem
{
	GENERATED_BODY()
public:
	// Faux si l'écran n'existe pas, n'a pas encore de source de données, ou si sa fiche ne se construit pas.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") bool Open(FName Screen);
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Close();
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Toggle(FName Screen);
	UFUNCTION(BlueprintPure, Category = "Aelyra") FName GetCurrent() const { return Current; }
	// Quête suivie, pour le repère du HUD. Une préférence d'affichage : le serveur ne la connaît pas.
	UFUNCTION(BlueprintPure, Category = "Aelyra") FName GetTracked() const { return Tracked; }
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Track(FName Quest);

	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraEcranSignature OnOpened;    // vide : plus aucun écran
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraEcranSignature OnTracked;

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void PlayerControllerChanged(APlayerController* Fresh) override;

	// -- pour UAelyraEcran
	const aelyra::ui::Catalog& Catalog() const;
	bool ReadSheet(const std::string& Screen, aelyra::ui::Layout& Out, std::string& Why) const;
	FSlateFontInfo Font(const aelyra::ui::Font& Wanted) const;
	const aelyra::ui::Picture* Picture(const std::string& Key) const;
	UTexture2D* Texture(const std::string& Key);                 // nulle tant qu'elle se charge ; l'écran est prévenu ensuite
	bool IsLoading() const { return Coming > 0; }
	bool IsCalm() const;                                         // ni fondu ni page qui glisse
	bool IsContrasted() const;                                   // textes plus clairs, décor plus sombre, choix entouré
	bool IsHelpful() const;                                      // rappel des touches au bas de l'écran
	float Grown(float Size) const;                               // taille d'un texte, selon le réglage de la personne
	int32 GetStyle() const;                                      // change avec le contraste, l'aide ou la taille du texte
	bool IsLead(const FKey& Key) const;                          // LT ou RT : se tient avec le bouton suivant
	void Heard(UAelyraEcran& From, const FKey& Held, const FKey& Key, uint32 Code);     // touche captée pour l'écran des réglages
	static bool ReadJson(const FString& File, aelyra::Json& Out, std::string& Why);      // un fichier de design/interface
	void Play(FName Cue);
	void Ask(UAelyraEcran& From, const FString& Verb, const TArray<FString>& Args);
	bool IsScreenKey(const FKey& Key) const { return !ScreenOf(Key).IsNone(); }
	void KeyPressed(const FKey& Key) { if (IsScreenKey(Key)) Toggle(ScreenOf(Key)); }
#if !UE_BUILD_SHIPPING
	// Pour Aelyra.Vitrine : ouvre un écran avec ce que la page d'essai a enregistré dans Folder, sans serveur ni profil. Sans nom, referme.
	bool Exhibit(const FString& Folder, FName Screen);
	int32 Weigh(int64& Bytes) const;                             // images chargées de l'écran ouvert, et leur mémoire
#endif

private:
	TPimplPtr<FAelyraEcransBody> Body;
	UPROPERTY(Transient) TMap<FName, TObjectPtr<UAelyraEcran>> Made;
	UPROPERTY(Transient) TMap<FString, TObjectPtr<UTexture2D>> Textures;      // images de l'écran ouvert
	UPROPERTY(Transient) TObjectPtr<UEnhancedInputComponent> Input;
	UPROPERTY(Transient) TObjectPtr<UInputMappingContext> Keys;  // une action par écran, qui porte son nom
	UPROPERTY(Transient) TObjectPtr<UAelyraReglages> Reglages;
	TWeakObjectPtr<APlayerController> Player;
	TWeakObjectPtr<UAelyraProfileComponent> Profile;
	TArray<TPair<FString, FName>> Waiting;                       // demandes parties sans réponse, et l'écran qui les a faites
	FName Current, Tracked;
	bool bOwed = false;                                          // un écran s'est fermé sans contrôleur : le prochain rend la main au jeu
	int32 Coming = 0, Era = 0;                                   // images attendues ; Era change à chaque fermeture
	FTSTicker::FDelegateHandle Clock, Binding;
	FString Stage;                                               // enregistrement montré par Exhibit ; vide en jeu
	int64 StageHour = 0;                                         // son heure du monde, moins celle de l'appareil

	bool Bind();                                                 // branche les touches, puis le profil, dès que chacun est prêt
	FName ScreenOf(const FKey& Key) const;
	UFUNCTION() void Restyle();                                  // un réglage a changé l'allure des écrans
	void Unbind();
	bool Fill();                                                 // donne à l'écran ouvert l'état connu du joueur
#if !UE_BUILD_SHIPPING
	bool FillStage(aelyra::ui::Screen& Page);
#endif
	void Locate();                                               // place du héros, zone sûre ou non
	void Trail();                                                // chemin jusqu'au but de la quête suivie
	void Forget();                                               // une quête finie n'est plus suivie
	void Beat();                                                 // une fois par seconde, écran ouvert
	UFUNCTION() void Changed();
	UFUNCTION() void Replied(const FString& Verb, bool bOk, const FString& Why, FName What);
};
