#include "Voice/AelyraVoiceSubsystem.h"

#include "AelyraNative.h"
#include "AelyraTypes.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformTime.h"
#include "Misc/Crc.h"
#include "Voice/AelyraVoiceLine.h"
#include "Voice/AelyraVoiceSound.h"

#define LOCTEXT_NAMESPACE "Aelyra"

namespace net = aelyra::net;
using aelyra::voice::Headset;
using aelyra::voice::Mic;
using aelyra::voice::Speaker;

// Les mêmes valeurs des deux côtés : on passe de l'une à l'autre par une simple conversion.
static_assert(uint8(EAelyraVoiceChannel::Near) == uint8(net::VoiceChannel::Near) && uint8(EAelyraVoiceChannel::Party) == uint8(net::VoiceChannel::Party) && uint8(EAelyraVoiceChannel::Guild) == uint8(net::VoiceChannel::Guild));
static_assert(uint8(EAelyraVoiceMode::Whisper) == uint8(net::VoiceMode::Whisper) && uint8(EAelyraVoiceMode::Speech) == uint8(net::VoiceMode::Speech) && uint8(EAelyraVoiceMode::Shout) == uint8(net::VoiceMode::Shout));
static_assert(uint8(EAelyraVoiceOff::Closed) == uint8(net::VoiceOff::Closed) && uint8(EAelyraVoiceOff::Off) == uint8(net::VoiceOff::Off) && uint8(EAelyraVoiceOff::Away) == uint8(net::VoiceOff::Away));
static_assert(uint8(EAelyraVoiceHeld::Free) == uint8(net::VoiceHeld::Free) && uint8(EAelyraVoiceHeld::Silenced) == uint8(net::VoiceHeld::Silenced) && uint8(EAelyraVoiceHeld::Breath) == uint8(net::VoiceHeld::Breath) && uint8(EAelyraVoiceHeld::Place) == uint8(net::VoiceHeld::Place) && uint8(EAelyraVoiceHeld::Nowhere) == uint8(net::VoiceHeld::Nowhere) && uint8(EAelyraVoiceHeld::Alone) == uint8(net::VoiceHeld::Alone) && uint8(EAelyraVoiceHeld::Closed) == uint8(net::VoiceHeld::Closed));
static_assert(uint8(EAelyraVoiceLink::Closed) == aelyra::voice::Voice::Closed && uint8(EAelyraVoiceLink::Calling) == aelyra::voice::Voice::Calling && uint8(EAelyraVoiceLink::Ready) == aelyra::voice::Voice::Ready);
static_assert(uint8(EAelyraMicrophone::Fine) == uint8(Mic::Fine) && uint8(EAelyraMicrophone::Refused) == uint8(Mic::Refused) && uint8(EAelyraMicrophone::Missing) == uint8(Mic::Missing));

namespace
{
	constexpr double Lost = .3;    // une touche dont on n'entend plus parler depuis ce temps est levée
	constexpr float Side = .7f;    // une voix de côté s'entend encore de l'autre oreille, comme en vrai
}

UAelyraVoiceSubsystem* UAelyraVoiceSubsystem::Get(const UObject* Context)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	const UGameInstance* Game = World ? World->GetGameInstance() : nullptr;
	return Game ? Game->GetSubsystem<UAelyraVoiceSubsystem>() : nullptr;
}

bool UAelyraVoiceSubsystem::ShouldCreateSubsystem(UObject* Outer) const { return Super::ShouldCreateSubsystem(Outer) && !IsRunningDedicatedServer(); }

void UAelyraVoiceSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	if (FSlateApplication::IsInitialized()) Focus = FSlateApplication::Get().OnApplicationActivationStateChanged().AddUObject(this, &UAelyraVoiceSubsystem::Focused);
}

void UAelyraVoiceSubsystem::Deinitialize()
{
	SetTickableTickType(ETickableTickType::Never);   // l'objet reste en mémoire jusqu'au prochain ramasse-miettes, sans monde où vivre
	if (Focus.IsValid() && FSlateApplication::IsInitialized()) FSlateApplication::Get().OnApplicationActivationStateChanged().Remove(Focus);
	for (const TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe>& One : {Line, Alone}) if (One) One->Stop();
	Line.Reset();
	Alone.Reset();
	Play(Line, LineSound);
	Play(Alone, AloneSound);
	Super::Deinitialize();
}

ETickableTickType UAelyraVoiceSubsystem::GetTickableTickType() const { return IsTemplate() ? ETickableTickType::Never : ETickableTickType::Always; }
TStatId UAelyraVoiceSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UAelyraVoiceSubsystem, STATGROUP_Tickables); }

// ---------------------------------------------------------------- le lien avec le Royaume

TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe> UAelyraVoiceSubsystem::Make(bool bAlone) const
{
	TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe> Made = FAelyraVoiceLine::Make(bAlone, FakeMicrophone);
	if (!Made) return nullptr;
	Made->Headset.gain(Prefs.Gain);
	Made->Headset.volume(Prefs.Volume);
	if (!bAlone) Made->Headset.listen(Prefs.Ears);
	for (const auto& [Who, Volume] : Prefs.People) Made->Headset.adjust(Who, Volume);
	if (Made->Microphone) Made->Microphone->Choose(Prefs.Device);
	return Made;
}

FAelyraVoiceLine* UAelyraVoiceSubsystem::Need()
{
	if (!Line) Line = Make(false);
	return Line.Get();
}

void UAelyraVoiceSubsystem::Open(uint32 Seat, const std::array<uint8, 32>& Secret, const std::string& Address, uint16 Port)
{
	State.Off = EAelyraVoiceOff::Away;   // place donnée : si rien ne répond, ce n'est plus un réglage
	Drawn.reset();
	if (FAelyraVoiceLine* To = Need()) To->Headset.open(Seat, Secret, Address, Port);
}

void UAelyraVoiceSubsystem::Close(EAelyraVoiceOff Reason)
{
	State.Off = Reason;
	Drawn.reset();
	if (Line) Line->Headset.close();
	Show();
}

bool UAelyraVoiceSubsystem::Receipt(const FString& Who, FAelyraVoiceReceipt& Out) const
{
	static const TCHAR* const Names[] = {TEXT("near"), TEXT("party"), TEXT("guild")};
	Speaker Found;
	if (!Line || !Line->Headset.receipt(AelyraVoiceNow(), AelyraNative::ToStd(Who), Found)) return false;
	Out = {Found.at_ms, Names[uint8(Found.channel)], BytesToHex(Found.proof.data(), int32(Found.proof.size())).ToLower()};
	return true;
}

// ---------------------------------------------------------------- la touche

void UAelyraVoiceSubsystem::Talk(EAelyraVoiceChannel Channel, bool bDown)
{
	double& Seen = Down[uint8(Channel)];
	const bool bWas = Seen > 0;
	Seen = bDown ? FPlatformTime::Seconds() : 0;
	if (bDown == bWas) return;
	if (bDown) AskedAt = Seen;
	FAelyraVoiceLine* To = Mine();
	if (!To) return;
	const EAelyraVoiceMode Mode = Channel == EAelyraVoiceChannel::Near ? Prefs.Mode : EAelyraVoiceMode::Speech;
	if (bDown) To->Headset.press(net::VoiceChannel(Channel), net::VoiceMode(Mode), Prefs.bHold);
	else To->Headset.release(net::VoiceChannel(Channel));
}

void UAelyraVoiceSubsystem::Cut()
{
	for (const TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe>& One : {Line, Alone}) if (One) One->Headset.cut();
}

// ---------------------------------------------------------------- réglages

void UAelyraVoiceSubsystem::SetMode(EAelyraVoiceMode Mode) { Prefs.Mode = Mode; }
void UAelyraVoiceSubsystem::SetHold(bool bHold) { Prefs.bHold = bHold; }

void UAelyraVoiceSubsystem::SetListening(bool bNear, bool bParty, bool bGuild)
{
	Prefs.Ears = uint8((bNear ? 1 : 0) | (bParty ? 2 : 0) | (bGuild ? 4 : 0));
	if (Line) Line->Headset.listen(Prefs.Ears);
}

void UAelyraVoiceSubsystem::SetVolume(float Volume)
{
	Prefs.Volume = Volume;
	for (const TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe>& One : {Line, Alone}) if (One) One->Headset.volume(Volume);
}

void UAelyraVoiceSubsystem::SetVolumeOf(const FString& Who, float Volume)
{
	const std::string Key = AelyraNative::ToStd(Who);
	Prefs.People[Key] = Volume;
	if (Line) Line->Headset.adjust(Key, Volume);
}

void UAelyraVoiceSubsystem::SetMicrophone(const FString& Id, float Gain)
{
	Prefs.Device = Id;
	Prefs.Gain = Gain;
	for (const TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe>& One : {Line, Alone})
	{
		if (!One) continue;
		One->Headset.gain(Gain);
		if (One->Microphone) One->Microphone->Choose(Id);
	}
}

void UAelyraVoiceSubsystem::FindMicrophones()
{
	if (FAelyraVoiceLine* From = Need(); From && From->Microphone) From->Microphone->Find();
}

void UAelyraVoiceSubsystem::Measure(bool bOn)
{
	if (FAelyraVoiceLine* From = bOn ? Need() : Line.Get()) From->Headset.meter(bOn);
}

void UAelyraVoiceSubsystem::Listen(bool bOn)
{
	if (bOn == Alone.IsValid()) return;
	Cut();
	if (!bOn)
	{
		Alone->Stop();
		Alone.Reset();
		Show();
	}
	else if ((Alone = Make(true))) Alone->Headset.open(1, {}, {}, 0);
}

// ---------------------------------------------------------------- une image

void UAelyraVoiceSubsystem::Place(const FString& Who, AActor* Body)
{
	if (Bodies.size() > 500) std::erase_if(Bodies, [](const auto& Row) { return !Row.second.IsValid(); });
	Bodies[AelyraNative::ToStd(Who)] = Body;
}

AActor* UAelyraVoiceSubsystem::BodyOf(const FString& Who) const
{
	const auto Found = Bodies.find(AelyraNative::ToStd(Who));
	return Found == Bodies.end() ? nullptr : Found->second.Get();
}

void UAelyraVoiceSubsystem::Tick(float)
{
	// Une autre carte, ou le retour à l'accueil : une phrase ouverte d'une pression ne suit pas, et la jauge non plus.
	if (const APlayerController* Player = GetGameInstance()->GetFirstLocalPlayerController(); Holder.IsStale() || Holder.Get() != Player)
	{
		Holder = Player;
		Cut();
	}
	Play(Line, LineSound);
	Play(Alone, AloneSound);
	// Une touche perdue sans un mot : un écran s'est ouvert, le personnage a changé.
	for (uint8 Channel = 0; Channel < 3; ++Channel)
		if (Down[Channel] > 0 && FPlatformTime::Seconds() > Down[Channel] + Lost) Talk(EAelyraVoiceChannel(Channel), false);
	if (!Mine()) return;
	for (const TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe>& One : {Line, Alone}) if (One) One->Alive();
	Aim();
	Show();
}

// Un changement de carte emporte le contrôleur et son composant : il en faut un autre sur le nouveau.
void UAelyraVoiceSubsystem::Play(const TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe>& From, TObjectPtr<UAelyraVoiceSound>& Sound)
{
	APlayerController* Player = From ? GetGameInstance()->GetFirstLocalPlayerController() : nullptr;
	if (Sound && (!IsValid(Sound) || Sound->GetOwner() != Player || Sound->Line != From))
	{
		if (IsValid(Sound)) Sound->DestroyComponent();
		Sound = nullptr;
	}
	if (Sound || !Player) return;
	Sound = NewObject<UAelyraVoiceSound>(Player);
	Sound->Line = From;
	Sound->RegisterComponent();
	Sound->Start();
}

float UAelyraVoiceSubsystem::PanOf(const FVector& Way, double Yaw)
{
	const FVector Right = FRotator(0, Yaw, 0).RotateVector(FVector::RightVector);
	return Side * float(FVector::DotProduct(Way, Right) / FMath::Max(Way.Size2D(), 100.));   // à moins d'un mètre, elle ne saute pas d'une oreille à l'autre
}

// De quel côté vient chaque voix proche, d'après la caméra. Son volume, lui, vient déjà du serveur.
void UAelyraVoiceSubsystem::Aim()
{
	const APlayerController* Player = GetGameInstance()->GetFirstLocalPlayerController();
	if (!Line || !Player) return;
	FVector Eyes;
	FRotator Turn;
	Player->GetPlayerViewPoint(Eyes, Turn);
	const std::shared_ptr<const Headset::View> View = Line->Headset.view();
	for (const Speaker& One : View->speakers)
	{
		if (!One.talking) continue;
		const auto Found = Bodies.find(One.who);
		const AActor* Body = One.channel != net::VoiceChannel::Near || Found == Bodies.end() ? nullptr : Found->second.Get();
		Line->Headset.aim(One.who, Body ? PanOf(Body->GetActorLocation() - Eyes, Turn.Yaw) : 0);
	}
}

void UAelyraVoiceSubsystem::Show()
{
	static const std::shared_ptr<const Headset::View> Nothing = std::make_shared<const Headset::View>();
	const FAelyraVoiceLine* From = Mine();
	const std::shared_ptr<const Headset::View> View = From ? From->Headset.view() : Nothing;
	if (Line && Line->Microphone) Line->Microphone->Found(State.Microphones, Listed);
	if (View == Drawn) return;    // une vue vaut trois images, ou davantage
	Drawn = View;
	State.Link = EAelyraVoiceLink(View->link);
	State.Held = EAelyraVoiceHeld(View->held);
	State.bOpen = View->open;
	State.bOpening = View->opening;
	State.Channel = EAelyraVoiceChannel(View->channel);
	State.Mode = EAelyraVoiceMode(View->mode);
	State.Microphone = EAelyraMicrophone(View->mic);
	State.Level = View->level;
	State.Trip = int32(View->trip);
	State.Around.Reset();
	for (const Speaker& One : View->speakers)
	{
		FAelyraVoice& Heard = State.Around.AddDefaulted_GetRef();
		Heard.Who = AelyraNative::ToString(One.who);
		Heard.Channel = EAelyraVoiceChannel(One.channel);
		Heard.Mode = EAelyraVoiceMode(One.mode);
		Heard.bTalking = One.talking;
		Heard.Force = One.force;
		Heard.Level = One.level;
	}

	const uint8 Facts[] = {uint8(State.Link), uint8(State.Off), uint8(State.Held), uint8(State.bOpen), uint8(State.bOpening), uint8(State.Channel), uint8(State.Mode), uint8(State.Microphone)};
	uint32 Now = FCrc::MemCrc32(Facts, int32(sizeof Facts), Listed);
	for (const FAelyraVoice& One : State.Around) if (One.bTalking) Now = FCrc::StrCrc32(*One.Who, Now + uint32(One.Channel));
	if (Now == Shown) return;
	Shown = Now;
	OnChanged.Broadcast();
}

double UAelyraVoiceSubsystem::AskedAge() const { return FPlatformTime::Seconds() - AskedAt; }

FText UAelyraVoiceSubsystem::Why() const
{
	if (State.Microphone == EAelyraMicrophone::Refused) return LOCTEXT("MicRefused", "Windows n’a pas donné accès au micro. Ouvre Paramètres, Confidentialité et sécurité, Microphone.");
	if (State.Microphone == EAelyraMicrophone::Missing) return LOCTEXT("MicMissing", "Aucun son ne vient du micro. Vérifie qu’il est branché.");
	if (State.Link == EAelyraVoiceLink::Closed && State.Off == EAelyraVoiceOff::Closed) return LOCTEXT("VoiceClosed", "La voix n’est pas disponible sur ce compte.");
	if (State.Link == EAelyraVoiceLink::Closed && State.Off == EAelyraVoiceOff::Off) return LOCTEXT("VoiceOff", "Ta voix est coupée. Tu peux l’activer dans Réglages, Son.");
	if (State.Link != EAelyraVoiceLink::Ready) return LOCTEXT("VoiceAway", "La voix est indisponible pour le moment. Elle reviendra toute seule.");
	switch (State.Held)
	{
	case EAelyraVoiceHeld::Silenced: return LOCTEXT("VoiceSilenced", "Ta voix est coupée pour le moment");
	case EAelyraVoiceHeld::Breath: return LOCTEXT("VoiceBreath", "Reprends ton souffle");
	case EAelyraVoiceHeld::Place: return LOCTEXT("VoicePlace", "On ne crie pas ici");
	case EAelyraVoiceHeld::Nowhere: return LOCTEXT("VoiceNowhere", "Ta voix revient dans un instant");
	case EAelyraVoiceHeld::Alone: return State.Channel == EAelyraVoiceChannel::Guild ? LOCTEXT("VoiceNoGuild", "Tu n’as pas de guilde") : LOCTEXT("VoiceNoParty", "Tu n’as pas de groupe");
	case EAelyraVoiceHeld::Closed: return LOCTEXT("VoiceClosed", "La voix n’est pas disponible sur ce compte.");
	default: return FText();
	}
}

#if !UE_BUILD_SHIPPING
// Sans serveur ni écran de réglages : tenir T, parler, et s'entendre un instant plus tard.
static FAutoConsoleCommandWithWorldAndArgs ListenCommand(TEXT("aelyra.voix.echo"), TEXT("1 : s'écouter soi-même, sans réseau, avec un casque. 0 : arrêter."),
	FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Args, UWorld* World)
	{
		if (UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(World)) Voice->Listen(Args.IsEmpty() || Args[0].ToBool());
	}));
#endif

#undef LOCTEXT_NAMESPACE
