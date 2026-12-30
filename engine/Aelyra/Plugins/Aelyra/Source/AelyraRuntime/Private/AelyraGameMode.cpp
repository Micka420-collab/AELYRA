#include "AelyraGameMode.h"

#include "AelyraCharacter.h"
#include "AelyraHUD.h"
#include "AelyraPlayerController.h"
#include "AelyraProfileComponent.h"
#include "GameFramework/PlayerState.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/Guid.h"
#include "Misc/SecureHash.h"

AAelyraGameMode::AAelyraGameMode()
{
	DefaultPawnClass = AAelyraCharacter::StaticClass();
	PlayerControllerClass = AAelyraPlayerController::StaticClass();
	HUDClass = AAelyraHUD::StaticClass();
}

FString AAelyraGameMode::InitNewPlayer(APlayerController* Player, const FUniqueNetIdRepl& UniqueId, const FString& Options, const FString& Portal)
{
	const FString Error = Super::InitNewPlayer(Player, UniqueId, Options, Portal);
	UAelyraProfileComponent* Profile = Player ? Player->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
	if (!Error.IsEmpty() || !Profile) return Error;
	FAelyraSheet& Sheet = Profile->Sheet;
	// Le nom de personnage vient de l'identité vérifiée par le réseau, jamais d'un texte envoyé par le client. L'identité elle-même
	// n'entre ni dans le journal ni dans les règles : seulement son empreinte.
	Sheet.Key = UniqueId.IsValid() ? TEXT("p_") + FMD5::HashAnsiString(*UniqueId.ToString()) : TEXT("g_") + FGuid::NewGuid().ToString(EGuidFormats::Digits).ToLower();
	Sheet.Name = Player->PlayerState ? Player->PlayerState->GetPlayerName() : FString();
#if !UE_BUILD_SHIPPING
	// Essais : ?Class=blade?Voie=Yin?Level=12
	if (const FString Class = UGameplayStatics::ParseOption(Options, TEXT("Class")); !Class.IsEmpty()) Sheet.Class = FName(*Class.Left(32));
	if (const FString Voie = UGameplayStatics::ParseOption(Options, TEXT("Voie")); !Voie.IsEmpty()) Sheet.Voie = FName(*Voie.Left(32));
	Sheet.Level = FMath::Max(1, UGameplayStatics::GetIntOption(Options, TEXT("Level"), Sheet.Level));
#endif
	return Error;
}
