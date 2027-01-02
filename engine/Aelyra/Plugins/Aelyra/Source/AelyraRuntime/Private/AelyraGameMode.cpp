#include "AelyraGameMode.h"

#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraData.h"
#include "AelyraGameState.h"
#include "AelyraHUD.h"
#include "AelyraNative.h"
#include "AelyraPlayerController.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "Engine/NetConnection.h"
#include "Engine/World.h"
#include "GameFramework/GameSession.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/Guid.h"
#include "Misc/SecureHash.h"

#define LOCTEXT_NAMESPACE "Aelyra"

namespace
{
	// Un spectateur d'Unreal dit lui-même d'où il regarde, et le serveur lui envoie tout ce qui s'y passe : personne n'entre ainsi.
	FString RefusedOption(const FString& Options) { return UGameplayStatics::HasOption(Options, TEXT("SpectatorOnly")) ? LOCTEXT("NoWatching", "Cette partie n'accepte pas de spectateur").ToString() : FString(); }

	// Une liste de ce qui passe, jamais de ce qui est interdit : Unicode a trop de caractères invisibles, d'accents qui s'empilent et
	// de lettres jumelles, de quoi porter le même nom qu'un autre à l'écran. Restent les lettres latines, accentuées ou non, les
	// chiffres, l'espace, l'apostrophe et le trait d'union.
	bool IsLetter(uint32 Code)
	{
		return (Code >= 'A' && Code <= 'Z') || (Code >= 'a' && Code <= 'z') || (Code >= 0xC0 && Code < 0x180 && Code != 0xD7 && Code != 0xF7 && Code != 0x149);  // sauf les signes × et ÷, et le n qui porte déjà son apostrophe
	}
	bool IsSpace(uint32 Code) { return Code == 0x20 || Code == 0xA0; }
	bool IsShown(uint32 Code) { return IsLetter(Code) || (Code >= '0' && Code <= '9') || Code == '\'' || Code == '-' || Code == 0x2019; }
	// Un seul dessin pour l'apostrophe et pour le D barré, qui en ont chacun deux.
	TCHAR Drawn(TCHAR Letter) { return Letter == 0x2019 ? TEXT('\'') : Letter == 0xD0 ? TCHAR(0x110) : Letter; }

	TCHAR Capital(TCHAR Letter)
	{
		const uint32 Code = uint32(Letter);
		if ((Code >= 'a' && Code <= 'z') || (Code >= 0xE0 && Code <= 0xFE && Code != 0xF7)) return TCHAR(Code - 0x20);
		if (Code == 0xFF) return TCHAR(0x178);
		if (Code == 0x131) return TEXT('I');
		if (Code == 0x17F) return TEXT('S');
		if ((Code >= 0x100 && Code <= 0x137) || (Code >= 0x14A && Code <= 0x177)) return TCHAR(Code & ~1u);
		if ((Code >= 0x139 && Code <= 0x148) || (Code >= 0x179 && Code <= 0x17E)) return TCHAR(Code - (Code & 1 ? 0 : 1));
		return Letter;
	}

	// Ce qu'un nom donne à voir : deux noms de même allure se confondent. Trop rapprocher ne coûte qu'un numéro après le nom.
	FString Seen(const FString& Name)
	{
		FString Out;
		for (const TCHAR Letter : Name)
		{
			uint32 Code = uint32(Letter);
			if (Code >= 'A' && Code <= 'Z') Code += 0x20;
			else if (Code >= 0xC0 && Code <= 0xDE) Code += 0x20;
			else if ((Code >= 0x100 && Code <= 0x137) || (Code >= 0x14A && Code <= 0x177)) Code |= 1;
			else if ((Code >= 0x139 && Code <= 0x148) || (Code >= 0x179 && Code <= 0x17E)) Code += Code & 1;
			else if (Code == 0x178) Code = 0xFF;
			if (Code == 0x13A) Code = 0xED;  // un l accentué se lit comme un i accentué
			if (Code == 'i' || Code == '1' || Code == 0x131) Code = 'l';
			else if (Code == '0') Code = 'o';
			else if (Code == 0x17F) Code = 'f';
			if (Code == 0x133) Out += TEXT("lj");
			else Out.AppendChar(TCHAR(Code));
		}
		return Out.Replace(TEXT("rn"), TEXT("m"), ESearchCase::CaseSensitive).Replace(TEXT("vv"), TEXT("w"), ESearchCase::CaseSensitive);
	}
}

AAelyraGameMode::AAelyraGameMode()
{
	DefaultPawnClass = AAelyraCharacter::StaticClass();
	PlayerControllerClass = AAelyraPlayerController::StaticClass();
	HUDClass = AAelyraHUD::StaticClass();
	GameStateClass = AAelyraGameState::StaticClass();
	bPauseable = false;  // sinon n'importe quel joueur arrêterait le monde de tous
}

FString AAelyraGameMode::CleanName(const FString& Wanted)
{
	FString Out;
	for (const TCHAR Letter : Wanted)
	{
		const bool bSpace = IsSpace(uint32(Letter));
		if (bSpace ? Out.IsEmpty() || Out.EndsWith(TEXT(" ")) : !IsShown(uint32(Letter))) continue;
		Out.AppendChar(bSpace ? TEXT(' ') : Drawn(Letter));
	}
	return Out.Left(20).TrimEnd();
}

// La règle du serveur de comptes (personnages.md) : même mise au propre, mêmes refus. Ici rien n'est retiré en silence.
FName AAelyraGameMode::CheckName(const FString& Wanted, FString& Clean)
{
	Clean.Reset();
	bool bStrange = false;
	for (const TCHAR Letter : Wanted)
	{
		if (!IsSpace(uint32(Letter))) Clean.AppendChar(Drawn(Letter));
		else if (!Clean.IsEmpty() && !Clean.EndsWith(TEXT(" "))) Clean.AppendChar(TEXT(' '));
		bStrange |= !IsSpace(uint32(Letter)) && !IsShown(uint32(Letter));
	}
	Clean.TrimEndInline();
	if (Clean.Len() < 3) return TEXT("short");
	if (Clean.Len() > 20) return TEXT("long");
	Clean[0] = Drawn(Capital(Clean[0]));
	auto Joins = [](TCHAR Letter) { return Letter == TEXT(' ') || Letter == TEXT('\'') || Letter == TEXT('-'); };
	int32 Letters = 0;
	for (int32 I = 0; I < Clean.Len(); ++I)
	{
		Letters += IsLetter(uint32(Clean[I]));
		bStrange |= Joins(Clean[I]) && (I + 1 == Clean.Len() || Joins(Clean[I + 1]));
	}
	return bStrange || Letters < 3 || !IsLetter(uint32(Clean[0])) ? FName(TEXT("letters")) : NAME_None;
}

bool AAelyraGameMode::LooksLike(const FString& One, const FString& Other) { return Seen(One).Equals(Seen(Other)); }

// Le nom se choisit en entrant. En changer en pleine partie permettrait de se faire passer pour un autre au milieu d'un échange.
void AAelyraGameMode::ChangeName(AController* Who, const FString& Wanted, bool bNameChange)
{
	if (bNameChange || !Who || !Who->PlayerState) return;
	const FString Clean = CleanName(Wanted), Base = Clean.IsEmpty() ? FString(TEXT("Voyageur")) : Clean;
	auto Taken = [&](const FString& Name)
	{
		return GameState && GameState->PlayerArray.ContainsByPredicate([&](const TObjectPtr<APlayerState>& Other) { return Other && Other != Who->PlayerState && LooksLike(Other->GetPlayerName(), Name); });
	};
	FString Name = Base;
	for (int32 Row = 2; Taken(Name); ++Row) Name = FString::Printf(TEXT("%s %d"), *Base.Left(16), Row);
	Super::ChangeName(Who, Name, false);
}

// ---------------------------------------------------------------- arrivées

// La clé du personnage vient de l'identité donnée par le service en ligne, jamais du nom choisi. L'identité elle-même n'entre ni
// dans le journal ni dans les règles : seulement son empreinte. Sans service qui la vérifie, un client peut mentir dessus.
FString AAelyraGameMode::KeyOf(const FUniqueNetIdRepl& Person) { return Person.IsValid() ? TEXT("p_") + FMD5::HashAnsiString(*Person.ToString()) : FString(); }

// Une partie pleine doit laisser revenir quelqu'un qui en fait déjà partie : sa place lui est comptée pendant qu'on l'examine.
void AAelyraGameMode::PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage)
{
	Returning = KeyOf(UniqueId);
	Super::PreLogin(Options, Address, UniqueId, ErrorMessage);
	Returning.Reset();
	if (ErrorMessage.IsEmpty()) ErrorMessage = RefusedOption(Options);
}

APlayerController* AAelyraGameMode::Login(UPlayer* NewPlayer, ENetRole InRemoteRole, const FString& Portal, const FString& Options, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage)
{
	Returning = KeyOf(UniqueId);
	APlayerController* Player = Super::Login(NewPlayer, InRemoteRole, Portal, Options, UniqueId, ErrorMessage);
	Returning.Reset();
	return Player;
}

int32 AAelyraGameMode::GetNumPlayers()
{
	int32 Count = Super::GetNumPlayers();
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* Player = It->Get();
		if (!Player || !Player->PlayerState || MustSpectate(Player)) continue;
		const UAelyraProfileComponent* Profile = Player->FindComponentByClass<UAelyraProfileComponent>();
		// Une clé vide : remplacé par une connexion plus récente, la sienne finit de se fermer.
		if (Profile && (Profile->Sheet.Key.IsEmpty() || (Profile->Sheet.Key == Returning && Cast<UNetConnection>(Player->Player)))) --Count;
	}
	return Count;
}

// Remplacé par une connexion plus récente, un joueur ne redemande pas un corps pendant que la sienne se ferme.
bool AAelyraGameMode::PlayerCanRestart_Implementation(APlayerController* Player)
{
	const UAelyraProfileComponent* Profile = Player ? Player->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
	return (!Profile || (!Profile->Sheet.Key.IsEmpty() && !Profile->bChoosing)) && Super::PlayerCanRestart_Implementation(Player);
}

// Resté là après une coupure, son corps lui revient, où il est et comme il est : revenir vite n'ouvre pas non plus une sortie.
APawn* AAelyraGameMode::SpawnDefaultPawnFor_Implementation(AController* Who, AActor* Start)
{
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	const UAelyraProfileComponent* Profile = Who ? Who->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
	AAelyraCharacter* Left = Zone && Profile ? Zone->Awaiting(Profile->Sheet.Key) : nullptr;
	return Left ? Left : Super::SpawnDefaultPawnFor_Implementation(Who, Start);
}

FString AAelyraGameMode::InitNewPlayer(APlayerController* Player, const FUniqueNetIdRepl& UniqueId, const FString& Options, const FString& Portal)
{
	if (const FString Refused = RefusedOption(Options); !Refused.IsEmpty()) return Refused;  // avant de couper l'ancienne connexion
	FString Key = KeyOf(UniqueId);
	if (Key.IsEmpty()) Key = TEXT("g_") + FGuid::NewGuid().ToString(EGuidFormats::Digits).ToLower();
	// Après une coupure, l'ancienne connexion met jusqu'à une minute à s'éteindre : la nouvelle la remplace, sinon le joueur
	// resterait dehors tout ce temps. Celui qui tient la partie, lui, n'a pas de connexion à couper : il garde son personnage.
	TArray<APlayerController*> Stale;
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* Other = It->Get();
		const UAelyraProfileComponent* Theirs = Other && Other != Player ? Other->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
		if (!Theirs || Theirs->Sheet.Key != Key) continue;
		if (Other->IsLocalController()) return LOCTEXT("Playing", "Ce personnage est déjà en jeu").ToString();
		if (Cast<UNetConnection>(Other->Player)) Stale.Add(Other);
	}
	for (APlayerController* Old : Stale)
	{
		// Unreal le garde dans la liste des joueurs jusqu'à la fin de sa connexion : son nom et son personnage sont libres dès maintenant.
		if (Old->PlayerState) Old->PlayerState->SetPlayerName(FString());
		// Son corps l'attend, si la nouvelle connexion entre tout de suite ou s'il se battait : Unreal détruirait ce qu'elle tient encore.
		if (UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this); Zone && Zone->Abandon(Cast<AAelyraCharacter>(Old->GetPawn()), true)) Old->UnPossess();
		if (GameSession) GameSession->KickPlayer(Old, LOCTEXT("Elsewhere", "Tu t'es connecté ailleurs"));
		if (UAelyraProfileComponent* Theirs = Old->FindComponentByClass<UAelyraProfileComponent>()) Theirs->Sheet.Key.Reset();
	}

	const FString Error = Super::InitNewPlayer(Player, UniqueId, Options, Portal);
	UAelyraProfileComponent* Profile = Player ? Player->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
	if (!Error.IsEmpty() || !Profile) return Error;
	FAelyraSheet& Sheet = Profile->Sheet;
	Sheet.Key = Key;
	Sheet.Name = Player->PlayerState ? Player->PlayerState->GetPlayerName() : FString();
	bool bAsked = bChoose || UGameplayStatics::HasOption(Options, TEXT("Choose"));  // l'écran d'accueil ouvre le monde avec ?Choose
#if !UE_BUILD_SHIPPING
	// Essais : ?Class=blade?Voie=Yin?Level=12
	if (const FString Class = UGameplayStatics::ParseOption(Options, TEXT("Class")); !Class.IsEmpty())
	{
		Sheet.Class = FName(*Class.Left(32));
		bAsked = false;
	}
	if (const FString Voie = UGameplayStatics::ParseOption(Options, TEXT("Voie")); !Voie.IsEmpty()) Sheet.Voie = FName(*Voie.Left(32));
	Sheet.Level = FMath::Max(1, UGameplayStatics::GetIntOption(Options, TEXT("Level"), Sheet.Level));
#endif
	// Son nom n'est à lui qu'une fois accepté : d'ici là il n'en prend aucun aux autres.
	if (bAsked && Player->PlayerState) Player->PlayerState->SetPlayerName(FString());
	Profile->SetChoosing(bAsked);
	return Error;
}

bool AAelyraGameMode::Admit(APlayerController* Who, FName Founder, FName Voie, const FString& Wanted, const TArray<uint8>& Look, FString& Why, FName& What)
{
	auto No = [&](const TCHAR* Code, const FText& Reason) { What = Code; Why = Reason.ToString(); return false; };
	UAelyraProfileComponent* Profile = Who ? Who->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	const aelyra::Library* Data = FAelyraData::Get();
	if (!Profile || Profile->Sheet.Key.IsEmpty() || !Zone || !Zone->GetRealm() || !Data) return No(TEXT("closed"), LOCTEXT("Closed", "Cette zone n'est pas ouverte"));
	if (!Profile->bChoosing) return No(TEXT("busy"), LOCTEXT("Inside", "Tu es déjà en jeu"));
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < Profile->NextTry) return No(TEXT("slow"), LOCTEXT("Slow", "Attends un instant avant de réessayer"));
	Profile->NextTry = Now + .4;

	FAelyraSheet Sheet = Profile->Sheet;
	if (const aelyra::Record* Known = Zone->GetRealm()->record(AelyraNative::ToStd(Sheet.Key)))
	{
		Sheet.Name = AelyraNative::ToString(Known->name);
		Sheet.Class = AelyraNative::ToName(Known->class_id);
		Sheet.Hero = AelyraNative::ToName(Known->hero);
		Sheet.Voie = AelyraNative::ToName(Known->story.voie);
	}
	else
	{
		if (!Data->starters.count(AelyraNative::ToStd(Founder))) return No(TEXT("class"), LOCTEXT("NoHero", "Ce héros n'existe pas"));
		if (!Data->voies.count(AelyraNative::ToStd(Voie))) return No(TEXT("voie"), LOCTEXT("NoVoie", "Cette voie n'existe pas"));
		// Sans la table des apparences permises, seul le héros d'origine est sûr.
		if (!Look.IsEmpty()) return No(TEXT("look"), LOCTEXT("NoLook", "Cette apparence n'est pas permise"));
		const FName Wrong = CheckName(Wanted, Sheet.Name);
		if (Wrong == TEXT("short")) return No(TEXT("short"), LOCTEXT("Short", "Il faut au moins trois signes"));
		if (Wrong == TEXT("long")) return No(TEXT("long"), LOCTEXT("Long", "Vingt signes au plus"));
		if (!Wrong.IsNone()) return No(TEXT("letters"), LOCTEXT("Letters", "Trois lettres au moins, la première d'abord, sans signe rare ni deux séparateurs de suite"));
		for (const auto& Row : Data->folk) if (LooksLike(AelyraNative::ToString(Row.second.name), Sheet.Name)) return No(TEXT("reserved"), LOCTEXT("Reserved", "Quelqu'un porte ce nom dans l'histoire"));
		bool bTaken = GameState && GameState->PlayerArray.ContainsByPredicate([&](const TObjectPtr<APlayerState>& Other) { return Other && Other != Who->PlayerState && LooksLike(Other->GetPlayerName(), Sheet.Name); });
		for (const auto& Row : Zone->GetRealm()->records()) bTaken |= LooksLike(AelyraNative::ToString(Row.second.name), Sheet.Name);
		if (bTaken) return No(TEXT("taken"), LOCTEXT("Taken", "Ce nom est déjà pris, ou trop proche d'un autre"));
		Sheet.Class = Sheet.Hero = Founder;
		Sheet.Voie = Voie;
		Sheet.Look = Look;
	}
	const FAelyraSheet Before = Profile->Sheet;
	Profile->Sheet = Sheet;
	Profile->SetChoosing(false);
	ChangeName(Who, Sheet.Name, false);
	RestartPlayer(Who);
	const AAelyraBody* Body = Cast<AAelyraBody>(Who->GetPawn());
	if (Body && Body->GetCombat()->Id) return true;
	// Pas de place où naître, ou la zone n'en a pas voulu : il choisit encore.
	if (APawn* Empty = Who->GetPawn())
	{
		Who->UnPossess();
		Empty->Destroy();
	}
	Profile->Sheet = Before;
	Profile->SetChoosing(true);
	return No(TEXT("closed"), LOCTEXT("NoRoom", "Impossible d'entrer pour le moment"));
}

#undef LOCTEXT_NAMESPACE
