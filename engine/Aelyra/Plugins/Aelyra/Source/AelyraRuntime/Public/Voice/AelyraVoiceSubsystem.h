// La voix du joueur dans Unreal : sa place chez le relais vocal, ses touches, son micro et ce qu'il entend.
//
// Rien ne se décide ici. Le serveur dit qui s'entend et à quel volume ; le jeu ouvre le micro pendant l'appui, et choisit de quel
// côté vient chaque voix. Le reste est dans native/voice, qui ne connaît pas Unreal. Voir docs/production/VOIX.md.
#pragma once
#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include <array>
#include <map>
#include <string>
#include "AelyraVoiceSubsystem.generated.h"

class AActor;
class FAelyraVoiceLine;
class UAelyraVoiceSound;
namespace aelyra::voice { class Headset; }

// Mêmes ordres que dans native/net/contract.h et native/voice, vérifiés à la compilation.
UENUM(BlueprintType)
enum class EAelyraVoiceChannel : uint8 { Near, Party, Guild };

UENUM(BlueprintType)
enum class EAelyraVoiceMode : uint8 { Whisper, Speech, Shout };

UENUM(BlueprintType)
enum class EAelyraVoiceLink : uint8
{
	Closed,   // pas de place : voix coupée, permis refusé ou relais absent
	Calling,  // une place, mais le relais ne répond pas encore, ou plus
	Ready
};

// Pourquoi le serveur n'a pas donné de place.
UENUM(BlueprintType)
enum class EAelyraVoiceOff : uint8 { Closed, Off, Away };

// Ce qui a retenu ma dernière phrase.
UENUM(BlueprintType)
enum class EAelyraVoiceHeld : uint8 { Free, Silenced, Breath, Place, Nowhere, Alone, Closed };

UENUM(BlueprintType)
enum class EAelyraMicrophone : uint8 { Fine, Refused, Missing };

USTRUCT(BlueprintType)
struct FAelyraMicrophoneName
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FString Id;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FString Name;

	bool operator==(const FAelyraMicrophoneName& O) const { return Id.Equals(O.Id) && Name.Equals(O.Name); }
};

// Quelqu'un que l'on entend, ou que l'on vient d'entendre.
USTRUCT(BlueprintType)
struct FAelyraVoice
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FString Who;      // « c:… »
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraVoiceChannel Channel = EAelyraVoiceChannel::Near;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraVoiceMode Mode = EAelyraVoiceMode::Speech;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bTalking = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Force = 0;  // volume dû à la distance et aux murs, de 0 à 1
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Level = 0;  // niveau de sa voix en ce moment, de 0 à 1
};

USTRUCT(BlueprintType)
struct FAelyraVoiceState
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraVoiceLink Link = EAelyraVoiceLink::Closed;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraVoiceOff Off = EAelyraVoiceOff::Away;  // ne compte que si `Link` est fermé
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraVoiceHeld Held = EAelyraVoiceHeld::Free;
	// Le micro prend ce que je dis. Le signe à l'écran suit ceci, jamais la touche.
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bOpen = false;
	// Il s'ouvre : parler maintenant ne servirait à rien. Un casque sans fil met parfois une seconde.
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bOpening = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraVoiceChannel Channel = EAelyraVoiceChannel::Near;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraVoiceMode Mode = EAelyraVoiceMode::Speech;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraMicrophone Microphone = EAelyraMicrophone::Fine;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Level = 0;   // mon micro, de 0 à 1
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Trip = 0;    // aller-retour jusqu'au relais, en millisecondes
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraVoice> Around;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraMicrophoneName> Microphones;  // après FindMicrophones
};

// De quoi signaler quelqu'un que l'on vient d'entendre : les arguments de `voice.report`, après la personne.
struct FAelyraVoiceReceipt
{
	uint64 At = 0;      // heure du Royaume, en millisecondes
	FString Channel;    // « near », « party », « guild »
	FString Proof;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FAelyraVoiceSignature);

UCLASS()
class AELYRARUNTIME_API UAelyraVoiceSubsystem : public UGameInstanceSubsystem, public FTickableGameObject
{
	GENERATED_BODY()
public:
	static UAelyraVoiceSubsystem* Get(const UObject* Context);

	// -- le lien avec le Royaume : ses messages `voice` et `voiceless`. La même place, redite, ne change rien
	void Open(uint32 Seat, const std::array<uint8, 32>& Secret, const std::string& Address, uint16 Port);
	void Close(EAelyraVoiceOff Reason);
	bool Receipt(const FString& Who, FAelyraVoiceReceipt& Out) const;

	// -- la touche. À redire à chaque image tant qu'elle est tenue : si le jeu la perd sans le dire, le micro se ferme quand même
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void Talk(EAelyraVoiceChannel Channel, bool bDown);
	// Plus de micro, tout de suite, jauge comprise. À appeler dès que le signe à l'écran ne se voit plus : un écran s'ouvre.
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void Cut();

	// -- réglages. Les écrans les gardent, et les redonnent au démarrage
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void SetMode(EAelyraVoiceMode Mode);               // autour de soi seulement
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void SetHold(bool bHold);                          // faux : une pression ouvre, une autre ferme
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void SetListening(bool bNear, bool bParty, bool bGuild);
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void SetVolume(float Volume);                      // de 0 à 2
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void SetVolumeOf(const FString& Who, float Volume);
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void SetMicrophone(const FString& Id, float Gain); // vide : celui du système ; gain de 0 à 4
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void FindMicrophones();
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void Measure(bool bOn);                            // jauge : rien n'est envoyé
	UFUNCTION(BlueprintCallable, Category = "Aelyra|Voix") void Listen(bool bOn);                             // s'écouter, sans réseau

	// -- à montrer
	UFUNCTION(BlueprintPure, Category = "Aelyra|Voix") const FAelyraVoiceState& GetState() const { return State; }
	UFUNCTION(BlueprintPure, Category = "Aelyra|Voix") FText Why() const;   // pourquoi ma voix ne part pas. Vide : rien ne la retient
	double AskedAge() const;                                                  // secondes depuis le dernier appui
	// Tout a changé, sauf les niveaux et le temps de trajet, qui se lisent à chaque image.
	UPROPERTY(BlueprintAssignable, Category = "Aelyra|Voix") FAelyraVoiceSignature OnChanged;

	// Où est le corps de cette personne, pour que sa voix vienne de son côté. Voir UAelyraVoiceName.
	void Place(const FString& Who, AActor* Body);
	AActor* BodyOf(const FString& Who) const;
	static float PanOf(const FVector& Way, double Yaw);   // `Way`, de mes yeux à la personne. Négatif : à gauche ; positif : à droite

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual ETickableTickType GetTickableTickType() const override;
	virtual bool IsTickableWhenPaused() const override { return true; }
	virtual UWorld* GetTickableGameObjectWorld() const override { return GetWorld(); }
	virtual TStatId GetStatId() const override;

	TFunction<void(aelyra::voice::Headset&, bool)> FakeMicrophone;   // essais seulement : jamais le vrai micro de la machine

private:
	struct FPrefs
	{
		EAelyraVoiceMode Mode = EAelyraVoiceMode::Speech;
		bool bHold = true;
		uint8 Ears = 7;
		float Volume = 1, Gain = 1;
		FString Device;
		std::map<std::string, float> People;     // un TMap confondrait « c:Ab » et « c:aB »
	};

	TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe> Line, Alone;  // le relais, et soi-même
	UPROPERTY(Transient) TObjectPtr<UAelyraVoiceSound> LineSound;
	UPROPERTY(Transient) TObjectPtr<UAelyraVoiceSound> AloneSound;
	std::map<std::string, TWeakObjectPtr<AActor>> Bodies;
	FAelyraVoiceState State;
	FPrefs Prefs;
	double Down[3] = {};       // dernière image où chaque touche était tenue ; zéro, levée
	double AskedAt = -1000;
	uint32 Shown = 0, Listed = 0;
	std::shared_ptr<const void> Drawn;         // la vue déjà recopiée dans `State`
	TWeakObjectPtr<const APlayerController> Holder;
	FDelegateHandle Focus;

	FAelyraVoiceLine* Mine() const { return Alone ? Alone.Get() : Line.Get(); }   // celle qui reçoit mes touches
	TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe> Make(bool bAlone) const;
	FAelyraVoiceLine* Need();  // la ligne du relais, même sans place : la jauge et la liste des micros s'en servent
	void Play(const TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe>& From, TObjectPtr<UAelyraVoiceSound>& Sound);
	void Aim();
	void Show();
	void Focused(const bool bActive) { if (!bActive) Cut(); }
};
