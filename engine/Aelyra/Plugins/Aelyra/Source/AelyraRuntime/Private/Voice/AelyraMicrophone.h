// Le vrai micro, sur son propre fil : ouvrir une carte son prend des dizaines de millisecondes, bien plus avec un casque sans fil,
// et ni le jeu ni la voix n'attendent. Il ne s'ouvre que sur demande, et dit toujours à `Headset` ce que l'ouverture a donné.
#pragma once
#include "CoreMinimal.h"
#include "HAL/CriticalSection.h"
#include "HAL/Event.h"
#include "HAL/Thread.h"
#include "Voice/AelyraVoiceSubsystem.h"
#include <atomic>

THIRD_PARTY_INCLUDES_START
#include "voice/headset.h"
THIRD_PARTY_INCLUDES_END

namespace Audio { class FAudioCapture; }

class FAelyraMicrophone
{
public:
	explicit FAelyraMicrophone(aelyra::voice::Headset& To);
	~FAelyraMicrophone();                       // ferme le micro et attend son fil

	void Open(bool bOpen);
	void Choose(const FString& Id);             // vide : celui que le système propose
	void Find();                                // la liste arrive un peu plus tard dans `Found`
	// Recopie la liste si elle a changé depuis `Seen`.
	void Found(TArray<FAelyraMicrophoneName>& Out, uint32& Seen) const;

private:
	static constexpr uint64 Mute = 1500;        // un micro ouvert qui n'apporte plus rien depuis ce temps a été débranché. Le double pour son premier son

	aelyra::voice::Headset& Headset;
	FEventRef Bell{EEventMode::AutoReset};
	std::atomic<bool> bStopping{false}, bWanted{false}, bFind{false}, bMoved{false};
	std::atomic<uint64> HeardAt{0};
	mutable FCriticalSection Door;
	FString Device;
	TArray<FAelyraMicrophoneName> Names;
	uint32 Edition = 0;
	FThread Thread;                             // en dernier : il se sert de tout ce qui précède

	void Run();
	void List(Audio::FAudioCapture& Capture);
	aelyra::voice::Mic Start(Audio::FAudioCapture& Capture);
};
