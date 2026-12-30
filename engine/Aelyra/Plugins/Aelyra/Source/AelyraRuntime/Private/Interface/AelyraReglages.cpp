#include "Interface/AelyraReglages.h"

#include "AelyraNative.h"
#include "AelyraTouches.h"
#include "AelyraTypes.h"
#include "AudioDevice.h"
#include "Blueprint/WidgetBlueprintLibrary.h"
#include "DynamicRHI.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputSubsystems.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "GenericPlatform/GenericApplication.h"
#include "HAL/PlatformMisc.h"
#include "Interface/AelyraEcrans.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/ConfigCacheIni.h"
#include "RHIStats.h"
#include "Rendering/RenderingCommon.h"
#include "Scalability.h"
#include "UObject/UObjectGlobals.h"
#include <cstdlib>
#include <map>
#include <set>

THIRD_PARTY_INCLUDES_START
#include "interface/host/preferences.h"
THIRD_PARTY_INCLUDES_END

namespace ui = aelyra::ui;
using AelyraNative::ToStd;
using AelyraNative::ToString;

namespace
{
	const TCHAR* const Section = TEXT("Aelyra.Reglages");        // dans GameUserSettings.ini, sur la machine de la personne

	enum EPart : uint8 { Image = 1, Display = 2, Sound = 4, Captions = 8, Colors = 16, Screens = 32, Keys = 64, Everything = 127 };

	// Chaque réglage que le jeu applique, et ce qui l'applique. Un réglage de la table absent d'ici est fermé, et le dit.
	const std::map<std::string, uint8> Applied = {
		{"profil", Image}, {"ombres", Image}, {"vegetation", Image}, {"effets", Image}, {"textures", Image}, {"eclairage", Image}, {"distance", Image},
		{"echelle", Image}, {"synchro", Image}, {"images_max", Image}, {"fenetre", Display}, {"resolution", Display},
		{"son_general", Sound}, {"sous_titres", Captions}, {"couleurs", Colors},
		{"taille_texte", Screens}, {"contraste", Screens}, {"mouvements", Screens}, {"aide_touches", Screens},
		{"langue", 0}};                                          // une seule langue : rien à appliquer
	// Pourquoi les autres attendent.
	const std::map<std::string, const char*> Later = {
		{"son_musique", "les sons ne sont pas encore rangés par genre."}, {"son_effets", "les sons ne sont pas encore rangés par genre."},
		{"son_personnages", "les dialogues ne sont pas encore joués."}, {"son_joueurs", "la voix de proximité n’existe pas encore."},
		{"sous_titres_grands", "les sous-titres du jeu n’ont qu’une taille."}, {"effets_flashs", "les sorts n’ont qu’une version."},
		{"effets_secousse", "la caméra ne tremble pas encore."}, {"courir", "on court en maintenant la touche."},
		{"effets_danger", "les zones n’ont qu’un dessin."}, {"effets_allies", "les effets des alliés ne sont pas encore séparés."}};

	std::string Because(const std::string& Why) { return Why.empty() ? std::string(ui::kLater) + "." : std::string(ui::kLater) + " : " + Why; }
	uint8 PartOf(const std::string& Key)
	{
		if (Key.find('.') != std::string::npos) return Keys;
		const auto Found = Applied.find(Key);
		return Found == Applied.end() ? 0 : Found->second;
	}
	FIntPoint Pixels(const std::string& Text)                    // « 1920x1080 »
	{
		const size_t Cross = Text.find('x');
		return Cross == std::string::npos ? FIntPoint(0, 0) : FIntPoint(std::atoi(Text.c_str()), std::atoi(Text.c_str() + Cross + 1));
	}
	std::string Pixels(const FIntPoint& Size) { return std::to_string(Size.X) + "x" + std::to_string(Size.Y); }
	bool IsPadPlugged()
	{
		if (!FSlateApplication::IsInitialized()) return false;
		const TSharedPtr<GenericApplication> Platform = FSlateApplication::Get().GetPlatformApplication();
		return Platform.IsValid() && Platform->IsGamepadAttached();
	}
}

struct FAelyraReglagesBody
{
	aelyra::Json Table;
	ui::Preferences Prefs;
	ui::Machine Machine;                                         // sans ce que le jeu ne sait pas faire : voir Limit
	TMap<FKey, FString> Names;                                   // un FName oublie la casse dans un jeu livré : l'écriture de la table
	uint8 Waiting = 0;
	bool bTinted = false;
	Scalability::FQualityLevels Before;                          // qualité de l'éditeur, rendue à la fin de l'essai
};

// ---------------------------------------------------------------- Vie du sous-système

void UAelyraReglages::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Body = MakePimpl<FAelyraReglagesBody>();
	std::string Why;
	if (!UAelyraEcrans::ReadJson(TEXT("tables/reglages.json"), Body->Table, Why) || !Body->Prefs.load(Body->Table))
	{
		UE_LOG(LogAelyra, Error, TEXT("Réglages sans table : %s"), *ToString(Why));
		return;
	}
	bReady = true;
	for (const std::string& Name : Body->Prefs.names()) Body->Names.Add(FKey(AelyraNative::ToName(Name)), ToString(Name));
	if (GIsEditor) Body->Before = Scalability::GetQualityLevels();
	Survey();

	ui::Preferences::Values Saved;                               // une ligne abîmée laisse la valeur de départ
	if (GConfig)
		for (const auto& [Key, Start] : Body->Prefs.defaults())
			if (FString Value; GConfig->GetString(Section, *ToString(Key), Value, GGameUserSettingsIni)) Saved[Key] = ToStd(Value);
	Body->Prefs.restore(Saved);
	Apply(Everything & ~Keys, true);
	Loaded = FCoreUObjectDelegates::PostLoadMapWithWorld.AddWeakLambda(this, [this](UWorld*) { SoundAgain(); });
}

void UAelyraReglages::Deinitialize()
{
	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(Loaded);
	if (bReady)
	{
		Leave();
		if (GIsEditor)                                           // l'éditeur retrouve son image, ses couleurs et son volume
		{
			if (UGameUserSettings* Engine = UGameUserSettings::GetGameUserSettings()) { Engine->ScalabilityQuality = Body->Before; Engine->ApplyNonResolutionSettings(); }
			if (Body->bTinted) UWidgetBlueprintLibrary::SetColorVisionDeficiencyType(EColorVisionDeficiency::NormalVision, 0, false, false);
			if (const UWorld* World = GetWorld())
				if (FAudioDeviceHandle Device = World->GetAudioDevice()) Device->SetTransientPrimaryVolume(1);
		}
	}
	FTSTicker::RemoveTicker(Applying);
	bReady = false;
	Super::Deinitialize();
}

// ---------------------------------------------------------------- Valeurs

FString UAelyraReglages::GetValue(const FString& Key) const { return bReady ? ToString(Body->Prefs.value(ToStd(Key))) : FString(); }
bool UAelyraReglages::IsOn(const FString& Key) const { return bReady && Body->Prefs.value(ToStd(Key)) == "oui"; }
int32 UAelyraReglages::Level(const char* Key) const { return std::atoi(Body->Prefs.value(Key).c_str()); }

std::string UAelyraReglages::Request(const std::string& Verb, const std::string& Key, const std::string& Value)
{
	if (!bReady) return Because("");
	const std::string Why = Body->Prefs.request(Verb, Key, Value);
	if (!Why.empty()) return Why;
	bDirty = bDirty || Verb == "regler";
	Soon(PartOf(Key));
	return Why;
}

void UAelyraReglages::Leave()
{
	if (!bReady) return;
	if (Body->Prefs.abandon()) Body->Waiting |= Everything;
	Settle();
	Write();
}

// Une seule écriture, à la fermeture de l'écran ou du jeu : jamais pendant qu'une réglette glisse.
void UAelyraReglages::Write()
{
	if (!bDirty || !GConfig) return;
	bDirty = false;
	const ui::Preferences::Values Start = Body->Prefs.defaults();
	for (const auto& [Key, Value] : Body->Prefs.kept())
	{
		if (Body->Prefs.closed(Key)) continue;                   // fermé aujourd'hui : ce que la personne avait choisi reste écrit
		const FString Name = ToString(Key);
		if (Value == Start.at(Key)) GConfig->ResetKeyInSection(Section, FName(*Name), GGameUserSettingsIni);
		else GConfig->SetString(Section, *Name, *ToString(Value), GGameUserSettingsIni);
	}
	// Unreal ouvre la fenêtre avant nous : il lui faut ses propres lignes pour paraître tout de suite à la bonne taille.
	if (UGameUserSettings* Engine = GIsEditor ? nullptr : UGameUserSettings::GetGameUserSettings())
	{
		Engine->ConfirmVideoMode();
		Engine->SaveSettings();
	}
	GConfig->Flush(false, GGameUserSettingsIni);
}

// ---------------------------------------------------------------- L'appareil

bool UAelyraReglages::Prepare(ui::Settings& Page) const { return bReady && Page.table(Body->Table); }

void UAelyraReglages::Show(ui::Settings& Page) const
{
	if (!bReady) return;
	Page.machine(Body->Prefs.machine());
	if (!Page.values(Body->Prefs.live())) UE_LOG(LogAelyra, Error, TEXT("Réglages : l'écran refuse les valeurs en vigueur"));
}

void UAelyraReglages::Survey()
{
	if (!bReady) return;
	ui::Machine& To = Body->Machine;
	To.card = ToStd(FPlatformMisc::GetPrimaryGPUBrand());
	FTextureMemoryStats Memory;
	RHIGetTextureMemoryStats(Memory);
	To.memory_gb = Memory.DedicatedVideoMemory > 0 ? int32((Memory.DedicatedVideoMemory + (int64(1) << 29)) >> 30) : 0;

	const UGameUserSettings* Engine = UGameUserSettings::GetGameUserSettings();
	FIntPoint Desktop = Engine ? Engine->GetDesktopResolution() : FIntPoint(0, 0);
	if (Desktop.X < 640 || Desktop.Y < 360) Desktop = FIntPoint(1920, 1080);    // aucun écran : essai automatique
	TArray<FIntPoint> Sizes, More;
	UKismetSystemLibrary::GetSupportedFullscreenResolutions(Sizes);
	UKismetSystemLibrary::GetConvenientWindowedResolutions(More);
	Sizes.Append(More);
	std::set<std::pair<int32, int32>> Kept = {{Desktop.X, Desktop.Y}};          // de la plus petite à la plus grande, sans doublon
	for (const FIntPoint& Size : Sizes)
		if (Size.X >= 1280 && Size.Y >= 720 && Size.X <= Desktop.X && Size.Y <= Desktop.Y) Kept.insert({Size.X, Size.Y});
	To.native = Pixels(Desktop);
	To.screens.clear();
	for (const auto& [Wide, High] : Kept) To.screens.push_back(Pixels(FIntPoint(Wide, High)));
	Limit();
}

void UAelyraReglages::Limit()
{
	ui::Machine Now = Body->Machine;
	Now.pad = IsPadPlugged();
	for (const std::string& Key : Body->Prefs.settings())
	{
		if (Applied.count(Key)) continue;
		const auto Why = Later.find(Key);
		Now.impossible[Key][""] = Because(Why == Later.end() ? "" : Why->second);
	}
	if (GIsEditor)
		for (const char* Key : {"fenetre", "resolution", "synchro", "images_max"}) Now.impossible[Key][""] = "Dans l’éditeur, la fenêtre appartient à Unreal : ce réglage s’essaie dans le jeu lancé seul.";

	std::set<std::string> Known;                                 // actions que le jeu écoute vraiment
	bool bStick = false;
	const UAelyraTouches* Mine = Touches.Get();
	if (Mine)
		for (const FAelyraTouche& Row : Mine->Rows)
		{
			Known.insert(Body->Prefs.owner(Spell(Row.Row.Key)));
			bStick = bStick || Row.Row.Key == EKeys::Gamepad_Left2D || Row.Row.Key == EKeys::Gamepad_LeftX || Row.Row.Key == EKeys::Gamepad_LeftY;
		}
	for (const std::string& Id : Body->Prefs.actions())
	{
		const std::string Board = "touche." + Id, Pad = "bouton." + Id;
		if (!Known.count(Id)) Now.impossible[Board][""] = Now.impossible[Pad][""] = Mine ? Because("") : "Les touches se choisissent une fois en jeu.";
		else if (!bStick && !Body->Prefs.possible(Pad, "")) Now.impossible[Pad][""] = Because("le stick ne déplace pas encore le personnage.");
	}
	Body->Prefs.machine(Now);
}

bool UAelyraReglages::PadChanged()
{
	if (!bReady || IsPadPlugged() == Body->Prefs.machine().pad) return false;
	Limit();
	return true;
}

// ---------------------------------------------------------------- Appliquer

void UAelyraReglages::Soon(uint8 Parts)
{
	if (!Parts) return;
	const bool bAsked = Body->Waiting != 0;
	Body->Waiting |= Parts;
	if (!bAsked) Applying = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this](float) { Settle(); return false; }));
}

void UAelyraReglages::Settle()
{
	FTSTicker::RemoveTicker(Applying);
	const uint8 Parts = Body->Waiting;
	Body->Waiting = 0;
	if (Parts) Apply(Parts);
}

void UAelyraReglages::Apply(uint8 Parts, bool bFirst)
{
	if (Parts & Image) ApplyImage();
	if (Parts & Display) ApplyDisplay(bFirst);
	if (Parts & Sound) SoundAgain();
	if (Parts & Captions) UGameplayStatics::SetSubtitlesEnabled(Body->Prefs.value("sous_titres") == "oui");
	if (Parts & Colors) ApplyColors();
	if (Parts & Screens) TextScale = Level("taille_texte") / 100.0f;
	if (Parts & Keys) ApplyKeys();
	OnApplied.Broadcast();
}

// Niveaux de 0 à 4, que Unreal traduit par ses profils Scalability. Une variable fixée dans DefaultEngine.ini l'emporte sur eux.
void UAelyraReglages::ApplyImage()
{
	UGameUserSettings* Engine = UGameUserSettings::GetGameUserSettings();
	if (!Engine) return;
	const int32 Whole = Level("profil"), Light = Level("eclairage");
	Engine->SetAntiAliasingQuality(Whole);
	Engine->SetPostProcessingQuality(Whole);
	Engine->SetShadingQuality(Whole);
	Engine->SetLandscapeQuality(Whole);
	Engine->SetShadowQuality(Level("ombres"));
	Engine->SetFoliageQuality(Level("vegetation"));
	Engine->SetVisualEffectQuality(Level("effets"));
	Engine->SetTextureQuality(Level("textures"));
	Engine->SetGlobalIlluminationQuality(Light);
	Engine->SetReflectionQuality(Light);
	Engine->SetViewDistanceQuality(Level("distance"));
	Engine->SetResolutionScaleValueEx(float(Level("echelle")));
	if (!GIsEditor)
	{
		Engine->SetVSyncEnabled(Body->Prefs.value("synchro") == "oui");
		Engine->SetFrameRateLimit(float(Level("images_max")));   // 0 : aucune limite
	}
	Engine->ApplyNonResolutionSettings();
}

// Au démarrage, la fenêtre est souvent déjà bonne : on n'y touche pas, et une option de la ligne de commande garde le dernier mot.
void UAelyraReglages::ApplyDisplay(bool bFirst)
{
	UGameUserSettings* Engine = GIsEditor ? nullptr : UGameUserSettings::GetGameUserSettings();
	if (!Engine) return;
	const std::string& Window = Body->Prefs.value("fenetre");
	const EWindowMode::Type Mode = Window == "plein" ? EWindowMode::Fullscreen : Window == "fenetre" ? EWindowMode::Windowed : EWindowMode::WindowedFullscreen;
	const FIntPoint Size = Pixels(Mode == EWindowMode::WindowedFullscreen ? Body->Machine.native : Body->Prefs.value("resolution"));
	if (Size.X <= 0 || (Engine->GetFullscreenMode() == Mode && Engine->GetScreenResolution() == Size)) return;
	Engine->SetFullscreenMode(Mode);
	Engine->SetScreenResolution(Size);
	Engine->ApplyResolutionSettings(bFirst);
}

void UAelyraReglages::SoundAgain()
{
	const UWorld* World = bReady ? GetWorld() : nullptr;
	if (!World) return;
	if (FAudioDeviceHandle Device = World->GetAudioDevice()) Device->SetTransientPrimaryVolume(Level("son_general") / 100.0f);
}

void UAelyraReglages::ApplyColors()
{
	const std::string& Eye = Body->Prefs.value("couleurs");
	const EColorVisionDeficiency Type = Eye == "protanopie" ? EColorVisionDeficiency::Protanope : Eye == "deuteranopie" ? EColorVisionDeficiency::Deuteranope
		: Eye == "tritanopie" ? EColorVisionDeficiency::Tritanope : EColorVisionDeficiency::NormalVision;
	const bool bTint = Type != EColorVisionDeficiency::NormalVision;
	if (!bTint && !Body->bTinted) return;
	Body->bTinted = bTint;
	UWidgetBlueprintLibrary::SetColorVisionDeficiencyType(Type, bTint ? 1.0f : 0.0f, bTint, false);      // corrige, sans montrer la vue corrigée
}

// ---------------------------------------------------------------- Touches

std::string UAelyraReglages::Spell(const FKey& Key) const
{
	const FString* Name = bReady ? Body->Names.Find(Key) : nullptr;
	return Name ? ToStd(*Name) : std::string();
}

bool UAelyraReglages::Leads(const FKey& Key) const { return bReady && Body->Prefs.leads(Spell(Key)); }

std::string UAelyraReglages::Heard(const FKey& Held, const FKey& Key, uint32 Code) const
{
	const std::string Name = Spell(Key), Digit = bReady ? Body->Prefs.read(Name) : Name;
	const std::string Unknown = Key.IsGamepadKey() ? "Gamepad_Inconnu" : "Inconnue";
	if (Name.empty()) return Unknown;
	// Le 6 d'un AZERTY et le « - » d'un QWERTY portent le même nom, Hyphen. Sous Windows, le code de la touche dit si c'est un chiffre.
	if (PLATFORM_WINDOWS && Digit != Name && Code && (Code < '0' || Code > '9')) return Unknown;
	return Held.IsValid() && Held != Key ? Spell(Held) + "+" + Digit : Digit;
}

// À appeler quand le jeu a déclaré ses gestes. Un contexte déjà connu n'est pas relu : il porte déjà les touches choisies.
void UAelyraReglages::Adopt(APlayerController& Owner, UInputMappingContext& Context)
{
	if (!bReady) return;
	UAelyraTouches* Mine = Touches.Get();
	if (!Mine || Mine->GetOwner() != &Owner)
	{
		Mine = NewObject<UAelyraTouches>(&Owner);
		Mine->RegisterComponent();
		Touches = Mine;
	}
	if (Mine->Rows.ContainsByPredicate([&Context](const FAelyraTouche& Row) { return Row.Context == &Context; })) return;
	for (const FEnhancedActionKeyMapping& Row : Context.GetMappings())
	{
		FAelyraTouche& Kept = Mine->Rows.AddDefaulted_GetRef();
		Kept.Context = &Context;
		Kept.Row = Row;
	}
	Limit();
	ApplyKeys();
}

void UAelyraReglages::Forget(const UInputMappingContext& Context)
{
	if (UAelyraTouches* Mine = Touches.Get()) Mine->Rows.RemoveAll([&Context](const FAelyraTouche& Row) { return Row.Context == &Context; });
}

// Récrit chaque contexte : mêmes gestes, mêmes modificateurs, touches de la personne. Une touche que la table ne connaît pas
// (la souris qui tourne la caméra) reste où elle est, sauf si quelqu'un l'a prise pour autre chose.
void UAelyraReglages::ApplyKeys()
{
	const UAelyraTouches* Mine = Touches.Get();
	const ULocalPlayer* Local = GetLocalPlayer();
	UEnhancedInputLocalPlayerSubsystem* Mapper = Local ? Local->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>() : nullptr;
	if (!Mine || !Mapper) return;
	const ui::Preferences& Prefs = Body->Prefs;
	std::vector<std::string> Leading;
	for (const std::string& Name : Prefs.names()) if (Prefs.leads(Name)) Leading.push_back(Name);

	auto Put = [&](const FAelyraTouche& From, const std::string& Value)
	{
		const ui::Preferences::Keys Wanted = Prefs.keys(Value);
		for (const std::string& Name : Wanted.any)
		{
			const FKey Key(AelyraNative::ToName(Name));
			FEnhancedActionKeyMapping& To = From.Context->MapKey(From.Row.Action, Key);
			To.Modifiers = From.Row.Modifiers;
			To.Triggers = From.Row.Triggers;
			TArray<FKey> Against;
			for (const std::string& Lead : Leading) if (Lead != Wanted.held && Prefs.taken(Lead + "+" + Name)) Against.Add(FKey(AelyraNative::ToName(Lead)));
			if (Wanted.held.empty() && Against.IsEmpty()) continue;
			UAelyraTenue* Held = NewObject<UAelyraTenue>(From.Context);
			if (!Wanted.held.empty()) Held->With = FKey(AelyraNative::ToName(Wanted.held));
			Held->Against = MoveTemp(Against);
			To.Triggers.Add(Held);
		}
	};
	TArray<const UInputMappingContext*> Emptied;
	std::set<std::pair<const UInputAction*, std::string>> Done;  // « & » et « 1 » sont deux lignes d'un même geste
	for (const FAelyraTouche& Row : Mine->Rows)
	{
		if (!Row.Context) continue;
		if (!Emptied.Contains(Row.Context)) { Row.Context->UnmapAll(); Emptied.Add(Row.Context); }
		const std::string Name = Spell(Row.Row.Key), Id = Prefs.owner(Name);
		if (!Id.empty())
		{
			if (!Done.insert({Row.Row.Action, Id}).second) continue;
			Put(Row, Prefs.value("touche." + Id));
			Put(Row, Prefs.value("bouton." + Id));
		}
		else if (!Prefs.taken(Name))
		{
			FEnhancedActionKeyMapping& Same = Row.Context->MapKey(Row.Row.Action, Row.Row.Key);
			Same.Modifiers = Row.Row.Modifiers;
			Same.Triggers = Row.Row.Triggers;
		}
	}
	FModifyContextOptions Options;
	Mapper->RequestRebuildControlMappings(Options, EInputMappingRebuildType::RebuildWithFlush);
}
