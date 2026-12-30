#include "AelyraGameMode.h"

#include "AelyraCharacter.h"
#include "AelyraGameState.h"
#include "AelyraPlayerState.h"

AAelyraGameMode::AAelyraGameMode()
{
    DefaultPawnClass = AAelyraCharacter::StaticClass();
    GameStateClass = AAelyraGameState::StaticClass();
    PlayerStateClass = AAelyraPlayerState::StaticClass();
}

void AAelyraGameMode::StartPlay()
{
    Super::StartPlay();

    if (AAelyraGameState* AelyraState = GetGameState<AAelyraGameState>())
    {
        AelyraState->SetStoryBeat(TEXT("village_arrival"));
        AelyraState->SetWorldThreat(0.05f);
    }
}
