#include "Interface/AelyraEcrans.h"

#include "AelyraBody.h"
#include "AelyraData.h"
#include "AelyraNative.h"
#include "AelyraProfileComponent.h"
#include "AelyraSettings.h"
#include "AelyraTouches.h"
#include "AelyraTypes.h"
#include "Engine/AssetManager.h"
#include "Engine/LocalPlayer.h"
#include "Engine/StreamableManager.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Fonts/CompositeFont.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerInput.h"
#include "GameFramework/PlayerState.h"
#include "HAL/FileManager.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "Interface/AelyraEcran.h"
#include "Interface/AelyraReglages.h"
#include "Interfaces/IPluginManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "Sound/SoundBase.h"
#include "Styling/CoreStyle.h"

THIRD_PARTY_INCLUDES_START
#include "interface/host/host.h"
#include "interface/layout.h"
#include "interface/screens.h"
#include "interface/settings.h"
THIRD_PARTY_INCLUDES_END

namespace ui = aelyra::ui;
using AelyraNative::ToStd;
using AelyraNative::ToString;

namespace
{
	const FName JournalId(TEXT("Journal")), InventoryId(TEXT("Inventaire")), SettingsId(TEXT("Reglages"));

	// Dans l'éditeur, le dossier du dépôt ; ailleurs, la copie faite à la construction.
	FString Folder()
	{
#if defined(AELYRA_LIVE_DATA)
		const FString Live = FPaths::ConvertRelativePathToFull(FString(UTF8_TO_TCHAR(AELYRA_LIVE_DATA)) / TEXT("../interface"));
		if (IFileManager::Get().DirectoryExists(*Live)) return Live;
#endif
		const TSharedPtr<IPlugin> Plugin = IPluginManager::Get().FindPlugin(TEXT("Aelyra"));
		return Plugin.IsValid() ? Plugin->GetBaseDir() / TEXT("Interface") : FString();
	}
}

bool UAelyraEcrans::ReadJson(const FString& File, aelyra::Json& Out, std::string& Why)
{
	TArray<uint8> Bytes;
	const FString Path = Folder() / File;
	if (!FFileHelper::LoadFileToArray(Bytes, *Path, FILEREAD_Silent)) { Why = "fichier illisible : " + ToStd(Path); return false; }
	aelyra::Json Fresh;
	if (!aelyra::JsonReader::parse(std::string(reinterpret_cast<const char*>(Bytes.GetData()), size_t(Bytes.Num())), Fresh)) { Why = "JSON incorrect : " + ToStd(File); return false; }
	Out = MoveTemp(Fresh);
	return true;
}

struct FAelyraEcransBody
{
	ui::Catalog Catalog;
	std::map<std::string, ui::Picture> Pictures;
	std::map<std::string, FString> Assets;                       // clé d'image -> nom de la texture
	TSharedPtr<const FCompositeFont> Faces[4];                   // demi-gras, gras, italique, gras italique
	std::map<std::string, std::pair<double, double>> Goals;      // but de chaque quête, en mètres
	std::string Walked;                                          // quête dont le chemin est affiché, et vers où
	std::pair<double, double> WalkedTo;
	bool bWalked = false;
};

UAelyraEcranSettings::UAelyraEcranSettings()
{
	// Touches de départ de la table des réglages ; « Vue » y ouvre la carte, qui n'a pas encore d'écran branché ici.
	// Échap arrête l'essai dans l'éditeur : P y ouvre les réglages, comme dans la page d'essai.
	Keys = {{EKeys::J, JournalId}, {EKeys::Gamepad_DPad_Left, JournalId}, {EKeys::I, InventoryId}, {EKeys::Gamepad_DPad_Right, InventoryId},
		{EKeys::Escape, SettingsId}, {EKeys::P, SettingsId}, {EKeys::Gamepad_Special_Right, SettingsId}};
}

// ---------------------------------------------------------------- Vie du sous-système

void UAelyraEcrans::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	Reglages = Collection.InitializeDependency<UAelyraReglages>();
	if (Reglages) Reglages->OnApplied.AddUniqueDynamic(this, &UAelyraEcrans::Restyle);
	Body = MakePimpl<FAelyraEcransBody>();
	std::string Why;
	aelyra::Json Data;
	if (!ReadJson(TEXT("catalogue.json"), Data, Why) || !Body->Catalog.load(Data, Why)) UE_LOG(LogAelyra, Error, TEXT("Écrans sans catalogue : %s"), *ToString(Why));
	aelyra::Json Images;
	if (!ReadJson(TEXT("images.json"), Images, Why) || !ui::load_pictures(Images, Body->Pictures, Why)) UE_LOG(LogAelyra, Error, TEXT("Écrans sans images : %s"), *ToString(Why));
	for (const auto& [Key, Row] : Images["images"].fields) Body->Assets[Key] = ToString(Row["asset"].str());

	const TCHAR* Files[] = {TEXT("Alegreya-Medium.ttf"), TEXT("Alegreya-Bold.ttf"), TEXT("Alegreya-Italic.ttf"), TEXT("Alegreya-BoldItalic.ttf")};
	for (int32 Face = 0; Face < 4; ++Face)
	{
		const FString Path = Folder() / TEXT("polices") / Files[Face];
		if (IFileManager::Get().FileExists(*Path)) Body->Faces[Face] = MakeShared<FStandaloneCompositeFont>(NAME_None, Path, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
		else UE_LOG(LogAelyra, Error, TEXT("Police absente : %s"), *Path);
	}
}

void UAelyraEcrans::Deinitialize()
{
	Unbind();
	Made.Empty();
	Textures.Empty();
	Super::Deinitialize();
}

void UAelyraEcrans::PlayerControllerChanged(APlayerController* Fresh)
{
	Super::PlayerControllerChanged(Fresh);
	bOwed = bOwed || !Current.IsNone();
	Unbind();
	Made.Empty();                                                // un widget appartient à son contrôleur
	Player = Fresh;
	if (bOwed && Fresh)
	{
		bOwed = false;
		// L'ancien contrôleur n'existe plus pour rendre la main au jeu, et la fenêtre garde le réglage d'une carte à l'autre.
		Fresh->SetInputMode(FInputModeGameOnly());
		Fresh->SetShowMouseCursor(false);
	}
	if (!Fresh || Bind()) return;
	// Le contrôleur arrive avant ses touches et, chez un client, avant son profil.
	Binding = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this](float) { return Player.IsValid() && !Bind(); }), 0.2f);
}

bool UAelyraEcrans::Bind()
{
	APlayerController* Now = Player.Get();
	const ULocalPlayer* Local = GetLocalPlayer();
	UEnhancedInputLocalPlayerSubsystem* Mapper = Local ? Local->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>() : nullptr;
	if (!Now || !Mapper || !Now->PlayerInput || !Now->InputComponent) return false;
	UAelyraProfileComponent* Found = Now->FindComponentByClass<UAelyraProfileComponent>();
	if (Found && !Profile.IsValid())
	{
		Profile = Found;
		Found->OnChanged.AddUniqueDynamic(this, &UAelyraEcrans::Changed);
		Found->OnReply.AddUniqueDynamic(this, &UAelyraEcrans::Replied);
	}
	if (Input) return Found != nullptr;                          // les réglages s'ouvrent sans attendre le profil

	Input = NewObject<UEnhancedInputComponent>(Now, TEXT("AelyraEcransInput"));
	Input->bBlockInput = false;
	Input->RegisterComponent();
	Keys = NewObject<UInputMappingContext>(this);
	TMap<FName, UInputAction*> Actions;
	for (const auto& [Key, Screen] : GetDefault<UAelyraEcranSettings>()->Keys)
	{
		if (!Key.IsValid() || Screen.IsNone()) continue;
		UInputAction* Action = Actions.FindRef(Screen);
		if (!Action)
		{
			Action = NewObject<UInputAction>(Keys, Screen);
			Action->ValueType = EInputActionValueType::Boolean;
			Action->bConsumeInput = false;                       // lu avant le jeu : sans cela, « croix gauche » lui cacherait « LT + croix gauche »
			Input->BindActionValueLambda(Action, ETriggerEvent::Started, [this, Wanted = Screen](const FInputActionValue&) { Toggle(Wanted); });
			Actions.Add(Screen, Action);
		}
		Keys->MapKey(Action, Key);
	}
	Now->PushInputComponent(Input);
	Mapper->AddMappingContext(Keys, 1);
	if (Reglages) Reglages->Adopt(*Now, *Keys);                  // le contrôleur leur a déjà confié les siennes
	return Found != nullptr;
}

void UAelyraEcrans::Unbind()
{
	Close();
	FTSTicker::RemoveTicker(Binding);
	if (UAelyraProfileComponent* Old = Profile.Get())
	{
		Old->OnChanged.RemoveDynamic(this, &UAelyraEcrans::Changed);
		Old->OnReply.RemoveDynamic(this, &UAelyraEcrans::Replied);
	}
	Profile.Reset();
	if (Input)
	{
		if (APlayerController* Old = Player.Get()) Old->PopInputComponent(Input);
		Input->DestroyComponent();
		Input = nullptr;
	}
	if (const ULocalPlayer* Local = GetLocalPlayer(); Local && Keys)
		if (UEnhancedInputLocalPlayerSubsystem* Mapper = Local->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>()) Mapper->RemoveMappingContext(Keys);
	if (Reglages && Keys) Reglages->Forget(*Keys);
	Keys = nullptr;
	Waiting.Empty();
}

// ---------------------------------------------------------------- Ouvrir et fermer

bool UAelyraEcrans::Open(FName Screen)
{
	APlayerController* Now = Player.Get();
	if (!Now) return false;
	if (Screen == Current) return true;
	const bool bStaged = !Stage.IsEmpty();                       // une vitrine : ni profil, ni serveur, ni réglages touchés
	const bool bOwn = Screen == SettingsId;                      // des préférences de l'appareil : le serveur n'y est pour rien
	if (!bStaged && !bOwn && Screen != JournalId && Screen != InventoryId)
	{
		UE_LOG(LogAelyra, Warning, TEXT("Écran %s : le jeu ne lui fournit pas encore de données"), *Screen.ToString());
		return false;
	}
	if (!bStaged && (bOwn ? !Reglages || !Reglages->IsReady() : !Profile.IsValid() || Profile->Revision == 0 || !FAelyraData::Get())) return false;   // rien à montrer : l'écran en cours reste ouvert
	UAelyraEcran* Widget = Made.FindRef(Screen);
	if (!Widget)
	{
		Widget = CreateWidget<UAelyraEcran>(Now);
		if (!Widget || !Widget->Setup(Screen, *this)) return false;
		if (bOwn && !bStaged && !Reglages->Prepare(static_cast<ui::Settings&>(Widget->GetScreen()))) return false;
		std::vector<std::string> Known = {"suivre_quete", "ouvrir_ecran", "regler", "essayer", "capturer"};    // traitées ici même, dans Ask
		for (const aelyra::Realm::Verb& Verb : aelyra::Realm::verbs()) Known.push_back(Verb.name);
		Widget->GetScreen().verbs(Known);
		Made.Add(Screen, Widget);
	}
	Close();
	if (!Current.IsNone()) return false;                         // quelqu'un a ouvert un autre écran en apprenant cette fermeture
	Current = Screen;
	Body->bWalked = false;
	if (bOwn && !bStaged) Reglages->Enter();
	if (!Fill())
	{
		Current = NAME_None;
		Textures.Empty();
		++Era;
		Coming = 0;
		return false;
	}
	Widget->AddToPlayerScreen(GetDefault<UAelyraEcranSettings>()->ZOrder);
	Widget->Reveal();
	Beat();
	Clock = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this](float) { Beat(); return !Current.IsNone(); }), 1.0f);

	FInputModeUIOnly Mode;
	Mode.SetWidgetToFocus(Widget->TakeWidget());
	Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
	Now->SetInputMode(Mode);
	Now->SetShowMouseCursor(true);
	Now->FlushPressedKeys();                                     // une touche tenue ne fait pas courir le personnage sous l'écran
	OnOpened.Broadcast(Current);
	return true;
}

void UAelyraEcrans::Close()
{
	if (Current.IsNone()) return;
	FTSTicker::RemoveTicker(Clock);
	const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current);
	const bool bOwn = Current == SettingsId && Stage.IsEmpty();
	Current = NAME_None;
	++Era;
	Coming = 0;
	if (Widget) { Widget->Conceal(); Widget->RemoveFromParent(); }
	if (bOwn && Widget)
	{
		// Fermé de force au milieu d'un essai ou d'une capture : l'écran repartira de neuf, et l'ancien affichage revient.
		const ui::Settings& Page = static_cast<const ui::Settings&>(Widget->GetScreen());
		if (Page.trying() || Page.capturing()) Made.Remove(SettingsId);
		if (Reglages) Reglages->Leave();
	}
	Textures.Empty();
	if (APlayerController* Now = Player.Get())
	{
		Now->SetInputMode(FInputModeGameOnly());
		Now->SetShowMouseCursor(false);
	}
	else bOwed = true;
	OnOpened.Broadcast(NAME_None);
}

void UAelyraEcrans::Toggle(FName Screen)
{
	if (Current == Screen) Close();
	else Open(Screen);
}

FName UAelyraEcrans::ScreenOf(const FKey& Key) const
{
	auto Held = [](const UInputTrigger* Trigger) { const UAelyraTenue* With = Cast<UAelyraTenue>(Trigger); return With && With->With.IsValid(); };
	if (Keys)
		for (const FEnhancedActionKeyMapping& Row : Keys->GetMappings())
			if (Row.Key == Key && Row.Action && !Row.Triggers.ContainsByPredicate(Held)) return Row.Action->GetFName();   // « LT + X » : X seul n'ouvre rien
	return NAME_None;
}

void UAelyraEcrans::Track(FName Quest)
{
	if (Quest == Tracked) return;
	Tracked = Quest;
	OnTracked.Broadcast(Tracked);
	if (Current == JournalId) Changed();
}

// ---------------------------------------------------------------- Données

bool UAelyraEcrans::Fill()
{
#if !UE_BUILD_SHIPPING
	if (const TObjectPtr<UAelyraEcran> Shown = Made.FindRef(Current); Shown && !Stage.IsEmpty()) return FillStage(Shown->GetScreen());
#endif
	if (Current == SettingsId)
	{
		const TObjectPtr<UAelyraEcran> Own = Made.FindRef(Current);
		if (!Own || !Reglages) return false;
		Reglages->Show(static_cast<ui::Settings&>(Own->GetScreen()));
		return true;
	}
	const aelyra::Library* Rules = FAelyraData::Get();
	const UAelyraProfileComponent* Mine = Profile.Get();
	const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current);
	if (!Rules || !Mine || !Widget || Mine->Revision == 0) return false;      // rien reçu du serveur
	if (Current == JournalId)
	{
		ui::Journal& Page = static_cast<ui::Journal&>(Widget->GetScreen());
		std::vector<ui::QuestRow> Rows = ui::quest_rows(*Rules, Mine->State(), Mine->World());
		Body->Goals.clear();
		for (const ui::QuestRow& Row : Rows) if (Row.located) Body->Goals[Row.id] = {Row.x, Row.y};
		Page.quests(std::move(Rows));
		Page.track(ToStd(Tracked));
		if (Page.tracked().empty() && !Tracked.IsNone()) { Tracked = NAME_None; OnTracked.Broadcast(Tracked); }
		Locate();
		Trail();
		return true;
	}
	ui::Inventory& Bag = static_cast<ui::Inventory&>(Widget->GetScreen());
	aelyra::Build Build;
	Build.class_id = ToStd(Mine->Class);
	Build.level = Mine->Level;
	const std::string Path = ToStd(Mine->Voie);
	if (const auto Found = Rules->voies.find(Path); Found != Rules->voies.end()) Build.voie = Found->second;
	std::map<std::string, long long> Items;
	for (const FAelyraStack& Row : Mine->Bag) Items[ToStd(Row.Item)] += Row.Count;
	for (const FAelyraWorn& Row : Mine->Worn) Build.gear[ToStd(Row.Slot)] = ToStd(Row.Item);
	ui::Figures Figures;
	std::map<std::string, ui::Boost> Boosts;
	std::string Why;
	if (!ui::gear_figures(*Rules, Build, Figures, Boosts, Why))
	{
		UE_LOG(LogAelyra, Error, TEXT("Inventaire sans chiffres : %s"), *ToString(Why));
		return false;
	}
	const APlayerState* State = Player.IsValid() ? Player->GetPlayerState<APlayerState>() : nullptr;
	Bag.hero(State ? ToStd(State->GetPlayerName()) : std::string(), Path, Build.class_id, Mine->Level);
	Bag.worn(Build.gear);
	Bag.bag(Items);
	Bag.gold(Mine->Gold);
	Bag.figures(Figures, Boosts);
	return true;
}

void UAelyraEcrans::Beat()
{
	const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current);
	const UWorld* World = Player.IsValid() ? Player->GetWorld() : nullptr;
	// Contrôleur disparu, écran retiré par quelqu'un d'autre, ou touche jamais relâchée : le jeu reprend la main, un essai revient.
	if (!Widget || !World || !Widget->IsInViewport() || Widget->IsStuck()) { Close(); return; }
	if (!Stage.IsEmpty()) Widget->GetScreen().clock(StageHour + static_cast<long long>(FPlatformTime::Seconds()));
	else if (Current == SettingsId)                              // l'heure de l'appareil : un essai d'affichage finit même sans serveur
	{
		if (Reglages && Reglages->PadChanged() && Fill()) Widget->GetScreen().refresh();
		Widget->GetScreen().clock(static_cast<long long>(FPlatformTime::Seconds()));
	}
	else if (const AGameStateBase* Game = World->GetGameState()) Widget->GetScreen().clock(static_cast<long long>(Game->GetServerWorldTimeSeconds()));
	if (Current == JournalId && Stage.IsEmpty()) Locate();
	Widget->Flush();
}

void UAelyraEcrans::Locate()
{
	const aelyra::Library* Rules = FAelyraData::Get();
	const AAelyraBody* Hero = Profile.IsValid() ? Profile->GetBody() : nullptr;
	const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current);
	if (!Rules || !Hero || !Widget) return;
	ui::Journal& Page = static_cast<ui::Journal&>(Widget->GetScreen());
	const FVector At = Hero->GetActorLocation() / AelyraNative::Meter;
	const aelyra::Place* Place = Rules->places.empty() ? nullptr : Rules->place(ToStd(GetDefault<UAelyraSettings>()->Place));
	const std::string Zone = ui::zone_at(Place, At.X, At.Y);
	Page.hero(Zone, At.X, At.Y, FMath::DegreesToRadians(Hero->GetActorRotation().Yaw));
	Page.shelter(ui::safe_zone(*Rules, Zone));
}

// La carte ne trace que la quête suivie. Un chemin par quête et par but : le héros ne marche pas pendant qu'il lit.
void UAelyraEcrans::Trail()
{
	const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current);
	if (!Widget || Current != JournalId) return;
	ui::Journal& Page = static_cast<ui::Journal&>(Widget->GetScreen());
	const std::string Quest = ToStd(Tracked);
	const auto Goal = Body->Goals.find(Quest);
	const std::pair<double, double> Aim = Goal == Body->Goals.end() ? std::pair<double, double>() : Goal->second;
	if (Body->bWalked && Quest == Body->Walked && Aim == Body->WalkedTo) return;
	Body->bWalked = true;
	Body->Walked = Quest;
	Body->WalkedTo = Aim;
	std::vector<std::pair<double, double>> Points;
	const AAelyraBody* Hero = Profile.IsValid() ? Profile->GetBody() : nullptr;
	// Sans maillage de navigation chez ce joueur, la carte montre le but sans le chemin.
	if (Goal != Body->Goals.end() && Hero && FNavigationSystem::GetCurrent<UNavigationSystemV1>(Hero->GetWorld()))
	{
		const FVector From = Hero->GetActorLocation(), To(Goal->second.first * AelyraNative::Meter, Goal->second.second * AelyraNative::Meter, From.Z);
		if (const UNavigationPath* Way = UNavigationSystemV1::FindPathToLocationSynchronously(Hero->GetWorld(), From, To); Way && Way->IsValid())
			for (const FVector& Point : Way->PathPoints) Points.emplace_back(Point.X / AelyraNative::Meter, Point.Y / AelyraNative::Meter);
	}
	Page.trail(std::move(Points));
}

void UAelyraEcrans::Forget()
{
	if (Tracked.IsNone() || !Profile.IsValid() || !Profile->State().done.count(ToStd(Tracked))) return;
	Tracked = NAME_None;
	OnTracked.Broadcast(Tracked);
}

void UAelyraEcrans::Changed()
{
	if (!Stage.IsEmpty()) return;
	Forget();
	const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current);
	if (!Widget || Current == SettingsId || !Fill()) return;
	if (Current == InventoryId) Widget->GetScreen().refresh();   // le journal se redessine déjà en recevant ses quêtes
	Widget->Flush();
}

// ---------------------------------------------------------------- Demandes

void UAelyraEcrans::Ask(UAelyraEcran& From, const FString& Verb, const TArray<FString>& Args)
{
	if (!Stage.IsEmpty()) { From.GetScreen().answer(ToStd(Verb), false, "Données d’essai : aucun serveur ne répond"); return; }
	if (From.GetId() == SettingsId)
	{
		if (Verb == TEXT("capturer")) { From.Listen(Args.Num() == 1 ? Args[0] : FString()); return; }
		if (!Reglages || Args.Num() != 2) return;
		const std::string Why = Reglages->Request(ToStd(Verb), ToStd(Args[0]), ToStd(Args[1]));
		Reglages->Show(static_cast<ui::Settings&>(From.GetScreen()));
		if (Why.empty()) From.GetScreen().refresh();             // la nouvelle valeur affichée suffit
		else From.GetScreen().answer(ToStd(Verb), false, Why);
		return;
	}
	if (Verb == TEXT("suivre_quete"))
	{
		Tracked = Args.IsEmpty() ? NAME_None : FName(*Args[0]);
		OnTracked.Broadcast(Tracked);
		Trail();
		return;
	}
	if (Verb == TEXT("ouvrir_ecran"))
	{
		// Après l'affichage en cours : l'écran qui demande se ferme.
		const FName Next = Args.IsEmpty() ? NAME_None : FName(*Args[0]);
		if (Next == JournalId || Next == InventoryId || Next == SettingsId)
			FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this, Next](float) { Open(Next); return false; }));
		else From.GetScreen().answer(ToStd(Verb), false, "Cet écran n’est pas encore relié au jeu");
		return;
	}
	if (!Profile.IsValid()) { From.GetScreen().answer(ToStd(Verb), false, "Le serveur ne répond pas"); return; }
	Waiting.Emplace(Verb, Current);
	Profile->Request(Verb, Args);
}

void UAelyraEcrans::Replied(const FString& Verb, bool bOk, const FString& Why, FName)
{
	const int32 Asked = Waiting.IndexOfByPredicate([&Verb](const TPair<FString, FName>& Row) { return Row.Key == Verb; });
	if (Asked == INDEX_NONE) return;                             // demande faite ailleurs que dans un écran
	const FName Asker = Waiting[Asked].Value;
	Waiting.RemoveAt(Asked);
	const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current);
	if (!Widget || Asker != Current) return;                     // l'avis n'a de sens que sur l'écran qui a demandé
	Widget->GetScreen().answer(ToStd(Verb), bOk, ToStd(Why));
	Widget->Flush();
}

// ---------------------------------------------------------------- Réglages de l'appareil

bool UAelyraEcrans::IsCalm() const { return GetDefault<UAelyraEcranSettings>()->bCalm || (Reglages && Reglages->IsOn(TEXT("mouvements"))); }
bool UAelyraEcrans::IsContrasted() const { return Reglages && Reglages->IsOn(TEXT("contraste")); }
bool UAelyraEcrans::IsHelpful() const { return !Reglages || !Reglages->IsReady() || Reglages->IsOn(TEXT("aide_touches")); }
bool UAelyraEcrans::IsLead(const FKey& Key) const { return Reglages && Reglages->Leads(Key); }

void UAelyraEcrans::Heard(UAelyraEcran& From, const FKey& Held, const FKey& Key, uint32 Code)
{
	if (Reglages && From.GetId() == SettingsId) static_cast<ui::Settings&>(From.GetScreen()).caught(Reglages->Heard(Held, Key, Code));
}

// Les titres grandissent moins que le texte courant : la même règle que la page d'essai.
float UAelyraEcrans::Grown(float Size) const { return Size + FMath::Min(Size, 16.0f) * ((Reglages ? Reglages->GetTextScale() : 1) - 1); }
int32 UAelyraEcrans::GetStyle() const { return FMath::RoundToInt((Reglages ? Reglages->GetTextScale() : 1) * 100) * 4 + (IsContrasted() ? 2 : 0) + (IsHelpful() ? 1 : 0); }

// Les écrans fermés suivront à leur prochaine ouverture : voir UAelyraEcran::Reveal.
void UAelyraEcrans::Restyle()
{
	if (const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current)) Widget->Restyle();
}

// ---------------------------------------------------------------- Images, polices, sons

const ui::Catalog& UAelyraEcrans::Catalog() const { return Body->Catalog; }

bool UAelyraEcrans::ReadSheet(const std::string& Screen, ui::Layout& Out, std::string& Why) const
{
	aelyra::Json Data;
	return ReadJson(ToString(Screen) + TEXT(".json"), Data, Why) && Out.load(Data, Why);
}

FSlateFontInfo UAelyraEcrans::Font(const ui::Font& Wanted) const
{
	const TSharedPtr<const FCompositeFont>& Face = Body->Faces[(Wanted.bold ? 1 : 0) + (Wanted.italic ? 2 : 0)];
	const float Points = Grown(Wanted.size) * 0.75f;             // 96 points par pouce dans la fiche, 72 pour Slate
	return Face.IsValid() ? FSlateFontInfo(Face, Points) : FCoreStyle::GetDefaultFontStyle(Wanted.bold ? TEXT("Bold") : TEXT("Regular"), Points);
}

const ui::Picture* UAelyraEcrans::Picture(const std::string& Key) const
{
	const auto Found = Body->Pictures.find(Key);
	return Found == Body->Pictures.end() ? nullptr : &Found->second;
}

UTexture2D* UAelyraEcrans::Texture(const std::string& Key)
{
	const FString Name = ToString(Key);
	if (const TObjectPtr<UTexture2D>* Known = Textures.Find(Name)) return *Known;
	Textures.Add(Name, nullptr);                                 // demandée une seule fois, même si elle manque
	const auto Asset = Body->Assets.find(Key);
	if (Asset == Body->Assets.end() || Asset->second.IsEmpty()) return nullptr;
	const FSoftObjectPath Path(GetDefault<UAelyraEcranSettings>()->ArtRoot / Asset->second + TEXT(".") + Asset->second);
	if (UTexture2D* Ready = Cast<UTexture2D>(Path.ResolveObject())) { Textures[Name] = Ready; return Ready; }
	++Coming;
	UAssetManager::GetStreamableManager().RequestAsyncLoad(Path, FStreamableDelegate::CreateWeakLambda(this, [this, Path, Name, Asked = Era]()
	{
		if (Asked != Era) return;                                // l'écran s'est fermé entre-temps
		Coming = FMath::Max(0, Coming - 1);
		UTexture2D* Loaded = Cast<UTexture2D>(Path.ResolveObject());
		if (!Loaded) UE_LOG(LogAelyra, Warning, TEXT("Image d'écran absente : %s"), *Path.ToString());
		Textures.Add(Name, Loaded);
		if (const TObjectPtr<UAelyraEcran> Widget = Made.FindRef(Current)) Widget->ImageReady(Name);
	}));
	return nullptr;
}

void UAelyraEcrans::Play(FName Cue)
{
	const TSoftObjectPtr<USoundBase>* Sound = GetDefault<UAelyraEcranSettings>()->Sounds.Find(Cue);
	if (!Sound || Sound->IsNull()) return;
	auto Now = [this, Soft = *Sound]()
	{
		if (USoundBase* Loaded = Soft.Get(); Loaded && Player.IsValid()) UGameplayStatics::PlaySound2D(Player.Get(), Loaded);
	};
	if (Sound->Get()) Now();
	else UAssetManager::GetStreamableManager().RequestAsyncLoad(Sound->ToSoftObjectPath(), FStreamableDelegate::CreateWeakLambda(this, MoveTemp(Now)));
}
