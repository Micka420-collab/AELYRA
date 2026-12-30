#include "AelyraGameMode.h"

#include "AelyraCharacter.h"
#include "AelyraHUD.h"
#include "AelyraPlayerController.h"
#include "AelyraProfileComponent.h"
#include "Engine/NetConnection.h"
#include "Engine/World.h"
#include "GameFramework/GameSession.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/Guid.h"
#include "Misc/SecureHash.h"

#define LOCTEXT_NAMESPACE "Aelyra"

AAelyraGameMode::AAelyraGameMode()
{
	DefaultPawnClass = AAelyraCharacter::StaticClass();
	PlayerControllerClass = AAelyraPlayerController::StaticClass();
	HUDClass = AAelyraHUD::StaticClass();
	bPauseable = false;  // sinon n'importe quel joueur arrêterait le monde de tous
}

FString AAelyraGameMode::CleanName(const FString& Wanted)
{
	FString Out;
	for (const TCHAR Letter : Wanted)
	{
		const uint32 Code = uint32(Letter);
		// Commandes, accents empilés, espaces invisibles et inversions du sens de lecture : de quoi imiter le nom d'un autre ou
		// casser un écran.
		// Les demi-codes (émojis) partent aussi, faute de pouvoir couper le nom entre deux.
		const bool bHidden = Code < 0x20 || (Code >= 0x7F && Code < 0xA0) || Code == 0xAD || (Code >= 0x300 && Code < 0x370) || (Code >= 0x2000 && Code <= 0x206F) || (Code >= 0xD800 && Code <= 0xF8FF) || Code >= 0xFE00;
		const bool bSpace = Code == 0x20 || Code == 0xA0 || Code == 0x3000;
		if (bHidden || (bSpace && (Out.IsEmpty() || Out.EndsWith(TEXT(" "))))) continue;
		Out.AppendChar(bSpace ? TEXT(' ') : Letter);
	}
	return Out.Left(20).TrimEnd();
}

// Le nom se choisit en entrant. En changer en pleine partie permettrait de se faire passer pour un autre au milieu d'un échange.
void AAelyraGameMode::ChangeName(AController* Who, const FString& Wanted, bool bNameChange)
{
	if (bNameChange || !Who || !Who->PlayerState) return;
	const FString Clean = CleanName(Wanted), Base = Clean.IsEmpty() ? FString(TEXT("Voyageur")) : Clean;
	auto Taken = [&](const FString& Name)
	{
		return GameState && GameState->PlayerArray.ContainsByPredicate([&](const TObjectPtr<APlayerState>& Other) { return Other && Other != Who->PlayerState && Other->GetPlayerName() == Name; });
	};
	FString Name = Base;
	for (int32 Row = 2; Taken(Name); ++Row) Name = FString::Printf(TEXT("%s %d"), *Base.Left(16), Row);
	Super::ChangeName(Who, Name, false);
}

FString AAelyraGameMode::InitNewPlayer(APlayerController* Player, const FUniqueNetIdRepl& UniqueId, const FString& Options, const FString& Portal)
{
	// La clé du personnage vient de l'identité donnée par le service en ligne, jamais du nom choisi. L'identité elle-même n'entre ni
	// dans le journal ni dans les règles : seulement son empreinte. Sans service qui la vérifie, un client peut mentir dessus.
	const FString Key = UniqueId.IsValid() ? TEXT("p_") + FMD5::HashAnsiString(*UniqueId.ToString()) : TEXT("g_") + FGuid::NewGuid().ToString(EGuidFormats::Digits).ToLower();
	// Après une coupure, l'ancienne connexion met jusqu'à une minute à s'éteindre : la nouvelle la remplace, sinon le joueur
	// resterait dehors tout ce temps.
	TArray<APlayerController*> Stale;
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* Other = It->Get();
		const UAelyraProfileComponent* Theirs = Other && Other != Player && Cast<UNetConnection>(Other->Player) ? Other->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
		if (Theirs && Theirs->Sheet.Key == Key) Stale.Add(Other);
	}
	for (APlayerController* Old : Stale) if (GameSession) GameSession->KickPlayer(Old, LOCTEXT("Elsewhere", "Tu t'es connecté ailleurs"));

	const FString Error = Super::InitNewPlayer(Player, UniqueId, Options, Portal);
	UAelyraProfileComponent* Profile = Player ? Player->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
	if (!Error.IsEmpty() || !Profile) return Error;
	FAelyraSheet& Sheet = Profile->Sheet;
	Sheet.Key = Key;
	Sheet.Name = Player->PlayerState ? Player->PlayerState->GetPlayerName() : FString();
#if !UE_BUILD_SHIPPING
	// Essais : ?Class=blade?Voie=Yin?Level=12
	if (const FString Class = UGameplayStatics::ParseOption(Options, TEXT("Class")); !Class.IsEmpty()) Sheet.Class = FName(*Class.Left(32));
	if (const FString Voie = UGameplayStatics::ParseOption(Options, TEXT("Voie")); !Voie.IsEmpty()) Sheet.Voie = FName(*Voie.Left(32));
	Sheet.Level = FMath::Max(1, UGameplayStatics::GetIntOption(Options, TEXT("Level"), Sheet.Level));
#endif
	return Error;
}

#undef LOCTEXT_NAMESPACE
