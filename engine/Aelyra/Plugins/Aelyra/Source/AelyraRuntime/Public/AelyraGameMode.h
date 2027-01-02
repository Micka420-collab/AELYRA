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
	virtual void PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage) override;
	virtual APlayerController* Login(UPlayer* NewPlayer, ENetRole InRemoteRole, const FString& Portal, const FString& Options, const FUniqueNetIdRepl& UniqueId, FString& ErrorMessage) override;
	virtual FString InitNewPlayer(APlayerController* Player, const FUniqueNetIdRepl& UniqueId, const FString& Options, const FString& Portal) override;
	virtual void ChangeName(AController* Who, const FString& Wanted, bool bNameChange) override;
	virtual int32 GetNumPlayers() override;
	virtual bool PlayerCanRestart_Implementation(APlayerController* Player) override;

	// Nom montrable : lettres latines, chiffres, espace, apostrophe et trait d'union, vingt signes au plus.
	static FString CleanName(const FString& Wanted);
	// Vrai si deux noms se confondent à l'écran : majuscules, I et l, 0 et O, rn et m.
	static bool LooksLike(const FString& One, const FString& Other);

private:
	FString Returning;  // personnage dont on examine l'arrivée
	static FString KeyOf(const FUniqueNetIdRepl& Person);
};
