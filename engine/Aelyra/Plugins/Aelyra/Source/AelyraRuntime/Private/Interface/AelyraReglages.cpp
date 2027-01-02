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
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Optional.h"
#include "RHIStats.h"
#include "Rendering/RenderingCommon.h"
#include "Scalability.h"
#include "UObject/UObjectGlobals.h"
#include "Voice/AelyraVoiceSubsystem.h"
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

	enum EPart : uint8 { Image = 1, Display = 2, Sound = 4, Colors = 8, Screens = 16, Keys = 32, Everything = 63 };

	// Chaque réglage que le jeu applique, et ce qui l'applique. Un réglage de la table absent d'ici est fermé, et le dit.
	const std::map<std::string, uint8> Applied = {
		{"profil", Image}, {"ombres", Image}, {"vegetation", Image}, {"effets", Image}, {"textures", Image}, {"eclairage", Image}, {"distance", Image},
		{"echelle", Image}, {"synchro", Image}, {"images_max", Image}, {"fenetre", Display}, {"resolution", Display},
		{"son_general", Sound}, {"son_joueurs", Sound}, {"couleurs", Colors},
		{"taille_texte", Screens}, {"contraste", Screens}, {"mouvements", Screens}, {"aide_touches", Screens},
		{"courir", 0},                                           // le contrôleur le lit à chaque pression
		{"langue", 0}};                                          // une seule langue : rien à appliquer
	// Pourquoi les autres attendent.
	const std::map<std::string, const char*> Later = {
		{"son_musique", "les sons ne sont pas encore rangés par genre."}, {"son_effets", "les sons ne sont pas encore rangés par genre."},
		{"son_personnages", "les dialogues ne sont pas encore joués."},
		{"sous_titres", "les dialogues ne sont pas encore joués, leur texte s’affiche toujours."},
		{"sous_titres_grands", "les sous-titres du jeu n’ont qu’une taille."}, {"effets_flashs", "les sorts n’ont qu’une version."},
		{"effets_secousse", "la caméra ne tremble pas encore."},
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

	// L'éditeur n'a qu'une qualité et qu'un filtre de couleurs, même pour deux joueurs : le premier note, le dernier rend.
	int32 Trying = 0;
	TOptional<Scalability::FQualityLevels> Before;
	bool bTinted = false;
	void Tint(EColorVisionDeficiency Type)
	{
		const bool bTint = Type != EColorVisionDeficiency::NormalVision;
		if (bTint || bTinted) UWidgetBlueprintLibrary::SetColorVisionDeficiencyType(Type, bTint ? 1.0f : 0.0f, bTint, false);      // corrige, sans montrer la vue corrigée
		bTinted = bTint;
	}
}

struct FAelyraReglagesBody
{
	aelyra::Json Table;
	ui::Preferences Prefs;
	ui::Machine Machine;                                         // sans ce que le jeu ne sait pas faire : voir Limit
	TMap<FKey, FString> Names;                                   // un FName oublie la casse dans un jeu livré : l'écriture de la table
	std::set<std::string> Changed;                               // réglés depuis la dernière écriture
	uint8 Waiting = 0;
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
	if (GIsEditor && Trying++ == 0) Before = Scalability::GetQualityLevels();
	Survey();
	Read();
	Apply(Everything & ~Keys, true);
	Loaded = FCoreUObjectDelegates::PostLoadMapWithWorld.AddWeakLambda(this, [this](UWorld*) { SoundAgain(); });
}

void UAelyraReglages::Deinitialize()
{
	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(Loaded);
	if (bReady)
	{
		Leave();
		if (GIsEditor)                                           // l'éditeur retrouve son volume, son image et ses couleurs
		{
			if (const UWorld* World = GetWorld())
				if (FAudioDeviceHandle Device = World->GetAudioDevice()) Device->SetTransientPrimaryVolume(1);
			if (--Trying == 0)
			{
				if (UGameUserSettings* Engine = UGameUserSettings::GetGameUserSettings()) { Engine->ScalabilityQuality = Before.GetValue(); Engine->ApplyNonResolutionSettings(); }
				Tint(EColorVisionDeficiency::NormalVision);
			}
		}
	}
	FTSTicker::RemoveTicker(Applying);
	bReady = false;
	Super::Deinitialize();
}

// ---------------------------------------------------------------- Valeurs

FString UAelyraReglages::GetValue(const FString& Key) const { return bReady ? ToString(Body->Prefs.value(ToStd(Key))) : FString(); }
bool UAelyraReglages::IsOn(const FString& Key) const { return bReady && Body->Prefs.value(ToStd(Key)) == "oui"; }
FString UAelyraReglages::GetKeyLabel(const FString& Action, bool bPad) const
{
	if (!bReady) return FString();
	for (const char* Column : {bPad ? "bouton." : "touche.", bPad ? "touche." : "bouton."})
		if (const std::string Name = Body->Prefs.label(Body->Prefs.value(Column + ToStd(Action))); !Name.empty()) return ToString(Name);
	return TEXT("sans touche");
}
int32 UAelyraReglages::Level(const char* Key) const { return std::atoi(Body->Prefs.value(Key).c_str()); }

std::string UAelyraReglages::Request(const std::string& Verb, const std::string& Key, const std::string& Value)
{
	if (!bReady) return Because("");
	const std::string Why = Body->Prefs.request(Verb, Key, Value);
	if (!Why.empty()) return Why;
	if (Verb == "regler") Body->Changed.insert(Key);
	Soon(PartOf(Key));
	return Why;
}

// Deux joueurs sur la même machine partagent ces lignes : chacun relit ce que l'autre a pu écrire. Une ligne abîmée laisse la
// valeur de départ. Vrai si une valeur a changé.
bool UAelyraReglages::Read()
{
	ui::Preferences::Values Saved, Was = Body->Prefs.live();
	if (GConfig)
		for (const auto& [Key, Start] : Body->Prefs.defaults())
			if (FString Value; GConfig->GetString(Section, *ToString(Key), Value, GGameUserSettingsIni)) Saved[Key] = ToStd(Value);
	Body->Prefs.restore(Saved);
	return Body->Prefs.live() != Was;
}

void UAelyraReglages::Enter()
{
	if (!bReady) return;
	Survey();
	if (Read()) Apply(Everything);
}

void UAelyraReglages::Leave()
{
	if (UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(this))    // la jauge et l'écoute de soi finissent avec l'écran qui les montre
	{
		Voice->Measure(false);
		Voice->Listen(false);
	}
	if (!bReady) return;
	if (Body->Prefs.abandon()) Body->Waiting |= Everything;
	Settle();
	Write();
}

// Une seule écriture, à la fermeture de l'écran ou du jeu : jamais pendant qu'une réglette glisse. Seulement ce qui vient d'être
// réglé ici : le reste peut venir de l'autre joueur, ou être fermé aujourd'hui.
void UAelyraReglages::Write()
{
	if (Body->Changed.empty() || !GConfig) return;
	const ui::Preferences::Values Start = Body->Prefs.defaults();
	for (const std::string& Key : Body->Changed)
	{
		if (Body->Prefs.closed(Key)) continue;
		const FString Name = ToString(Key);
		const std::string& Value = Body->Prefs.kept().at(Key);
		if (Value == Start.at(Key)) GConfig->ResetKeyInSection(Section, FName(*Name), GGameUserSettingsIni);
		else GConfig->SetString(Section, *Name, *ToString(Value), GGameUserSettingsIni);
	}
	Body->Changed.clear();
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
	ui::Machine& To = Body->Machine;
	To.card = ToStd(FPlatformMisc::GetPrimaryGPUBrand());
	FTextureMemoryStats Memory;
	RHIGetTextureMemoryStats(Memory);
	To.memory_gb = Memory.DedicatedVideoMemory > 0 ? int32((Memory.DedicatedVideoMemory + (int64(1) << 29)) >> 30) : 0;

	UGameUserSettings* Engine = UGameUserSettings::GetGameUserSettings();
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
	if (UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(World)) Voice->SetVolume(Level("son_joueurs") / 100.0f);
}

void UAelyraReglages::ApplyColors()
{
	const std::string& Eye = Body->Prefs.value("couleurs");
	Tint(Eye == "protanopie" ? EColorVisionDeficiency::Protanope : Eye == "deuteranopie" ? EColorVisionDeficiency::Deuteranope
		: Eye == "tritanopie" ? EColorVisionDeficiency::Tritanope : EColorVisionDeficiency::NormalVision);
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
	Apply(Keys);
}

void UAelyraReglages::Forget(const UInputMappingContext& Context)
{
	if (UAelyraTouches* Mine = Touches.Get()) Mine->Rows.RemoveAll([&Context](const FAelyraTouche& Row) { return Row.Context == &Context; });
}

// Récrit chaque contexte : mêmes gestes, mêmes modificateurs, touches de la personne. Une touche qui n'est pas de départ dans la
// table (la souris qui tourne la caméra, Vue) reste où elle est, sauf si quelqu'un l'a prise pour autre chose.
void UAelyraReglages::ApplyKeys()
{
	const UAelyraTouches* Mine = Touches.Get();
	const ULocalPlayer* Local = GetLocalPlayer();
	UEnhancedInputLocalPlayerSubsystem* Mapper = Local ? Local->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>() : nullptr;
	if (!Mine || !Mapper) return;
	const ui::Preferences& Prefs = Body->Prefs;
	std::vector<std::string> Leading;
	for (const std::string& Name : Prefs.names()) if (Prefs.leads(Name)) Leading.push_back(Name);

	struct FPlan { const FAelyraTouche* From; FKey Key, With; TArray<FKey> Against; };
	TArray<FPlan> Plans;
	TSet<const UInputAction*> Strict;                            // gestes dont une touche au moins regarde LT ou RT
	auto Put = [&](const FAelyraTouche& From, const FKey& Key, const std::string& Name, const std::string& With)
	{
		FPlan& To = Plans.AddDefaulted_GetRef();
		To.From = &From;
		To.Key = Key;
		if (!With.empty()) To.With = FKey(AelyraNative::ToName(With));
		for (const std::string& Lead : Leading)
			if (!Name.empty() && Lead != With && Prefs.taken(Lead + "+" + Name)) To.Against.Add(FKey(AelyraNative::ToName(Lead)));
		if (To.With.IsValid() || !To.Against.IsEmpty()) Strict.Add(From.Row.Action);
	};
	std::set<std::pair<const UInputAction*, std::string>> Done;  // « & » et « 1 » sont deux lignes d'un même geste
	for (const FAelyraTouche& Row : Mine->Rows)
	{
		if (!Row.Context) continue;
		const std::string Name = Spell(Row.Row.Key), Id = Prefs.owner(Name);
		if (Id.empty()) { if (!Prefs.taken(Name)) Put(Row, Row.Row.Key, Name, ""); continue; }
		if (!Done.insert({Row.Row.Action, Id}).second) continue;
		for (const char* Column : {"touche.", "bouton."})
		{
			const ui::Preferences::Keys Wanted = Prefs.keys(Prefs.value(Column + Id));
			for (const std::string& Any : Wanted.any) Put(Row, FKey(AelyraNative::ToName(Any)), Any, Wanted.held);
		}
	}

	TArray<const UInputMappingContext*> Emptied;
	for (const FAelyraTouche& Row : Mine->Rows)
		if (Row.Context && !Emptied.Contains(Row.Context)) { Row.Context->UnmapAll(); Emptied.Add(Row.Context); }
	for (const FPlan& Plan : Plans)
	{
		const FAelyraTouche& From = *Plan.From;
		FEnhancedActionKeyMapping& To = From.Context->MapKey(From.Row.Action, Plan.Key);
		To.Modifiers = From.Row.Modifiers;
		To.Triggers = From.Row.Triggers;
		// Un geste dont une ligne n'a pas de déclencheur pourrait partir malgré le refus d'une autre : elles en portent toutes un.
		if (!Strict.Contains(From.Row.Action)) continue;
		UAelyraTenue* Held = NewObject<UAelyraTenue>(From.Context);
		Held->With = Plan.With;
		Held->Against = Plan.Against;
		To.Triggers.Add(Held);
	}
	FModifyContextOptions Options;
	Mapper->RequestRebuildControlMappings(Options, EInputMappingRebuildType::RebuildWithFlush);
}
