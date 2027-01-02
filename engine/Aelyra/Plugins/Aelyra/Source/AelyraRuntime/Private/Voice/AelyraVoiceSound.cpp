#include "Voice/AelyraVoiceSound.h"

#include "Sound/SoundGenerator.h"

namespace
{
	class FHeadphones final : public ISoundGenerator
	{
	public:
		FHeadphones(const TSharedRef<FAelyraVoiceLine, ESPMode::ThreadSafe>& InLine, int32 InChannels) : Line(InLine), Channels(FMath::Max(1, InChannels)) {}

		virtual int32 OnGenerateAudio(float* Out, int32 Samples) override
		{
			Line->Headset.play(Out, size_t(Samples / Channels), size_t(Channels));
			return Samples;
		}

	private:
		TSharedRef<FAelyraVoiceLine, ESPMode::ThreadSafe> Line;
		int32 Channels;
	};
}

UAelyraVoiceSound::UAelyraVoiceSound(const FObjectInitializer& Initializer) : Super(Initializer)
{
	NumChannels = 2;      // une voix vient d'un côté
	bAllowSpatialization = false;
	bIsUISound = true;    // un écran ouvert ou une pause ne coupe pas les voix
	bAlwaysPlay = true;   // ni une foule de bruits
}

bool UAelyraVoiceSound::Init(int32& SampleRate)
{
	SampleRate = aelyra::voice::kRate;
	return true;
}

ISoundGeneratorPtr UAelyraVoiceSound::CreateSoundGenerator(const FSoundGeneratorInitParams& Params)
{
	if (!Line) return nullptr;
	return MakeShared<FHeadphones, ESPMode::ThreadSafe>(Line.ToSharedRef(), Params.NumChannels);
}
