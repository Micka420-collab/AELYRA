// Le son d'une ligne, dans le casque du joueur. Ni placé dans le monde ni atténué : le serveur a déjà réglé le volume de chaque
// voix, et `Headset` les a mêlées.
#pragma once
#include "Components/SynthComponent.h"
#include "Voice/AelyraVoiceLine.h"
#include "AelyraVoiceSound.generated.h"

UCLASS(NotBlueprintable)
class UAelyraVoiceSound : public USynthComponent
{
	GENERATED_BODY()
public:
	UAelyraVoiceSound(const FObjectInitializer& Initializer);

	TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe> Line;  // à donner avant Start

protected:
	virtual bool Init(int32& SampleRate) override;
	virtual ISoundGeneratorPtr CreateSoundGenerator(const FSoundGeneratorInitParams& Params) override;
};
