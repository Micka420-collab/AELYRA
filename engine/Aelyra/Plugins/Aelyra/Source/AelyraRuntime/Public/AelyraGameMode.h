// Partie d'essai : un joueur arrive, reçoit sa fiche, prend un corps. Un projet peut garder la sienne et ne reprendre que la fiche.
#pragma once
#include "GameFramework/GameModeBase.h"
#include "AelyraGameMode.generated.h"

UCLASS()
class AELYRARUNTIME_API AAelyraGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	AAelyraGameMode();
	virtual FString InitNewPlayer(APlayerController* Player, const FUniqueNetIdRepl& UniqueId, const FString& Options, const FString& Portal) override;
	virtual void ChangeName(AController* Who, const FString& Wanted, bool bNameChange) override;

	// Nom montrable : sans caractère invisible, vingt lettres au plus.
	static FString CleanName(const FString& Wanted);
};
