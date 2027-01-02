// Une ligne vers le relais vocal : le fil de la voix, sa prise et le vrai micro, au service d'un `Headset`.
//
// Pas un objet Unreal : le fil du son la garde en vie le temps de finir son dernier morceau. D'où `Stop`, à appeler depuis le jeu
// avant de la lâcher, pour qu'aucun autre fil n'ait à attendre les siens.
#pragma once
#include "CoreMinimal.h"
#include "HAL/Thread.h"
#include "Voice/AelyraMicrophone.h"
#include "Voice/AelyraVoiceSocket.h"
#include <atomic>
#include <optional>

THIRD_PARTY_INCLUDES_START
#include "voice/echo.h"
#include "voice/headset.h"
THIRD_PARTY_INCLUDES_END

class FAelyraVoiceLine final : private aelyra::voice::Host
{
public:
	static constexpr uint64 Frozen = 1500;

	// `bInAlone` : s'écouter, sans réseau. `Fake` : pour les essais, appelé à la place du vrai micro. Nul si le codec ne convient pas.
	static TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe> Make(bool bInAlone, TFunction<void(aelyra::voice::Headset&, bool)> Fake = nullptr);
	virtual ~FAelyraVoiceLine() override;

	aelyra::voice::Headset Headset;
	TUniquePtr<FAelyraMicrophone> Microphone;    // nul pendant un essai, et après `Stop`

	// À chaque image. Sans nouvelles du jeu depuis une seconde et demie, chargement ou blocage, plus rien à l'écran ne dit que le
	// micro est ouvert : il se ferme.
	void Alive() { SeenAt = AelyraVoiceNow(); }
	void Stop();                                 // attend les fils ; au pire, la fin d'une recherche d'adresse

private:
	FAelyraVoiceLine(std::unique_ptr<aelyra::voice::Encoder> Encoder, bool bInAlone, TFunction<void(aelyra::voice::Headset&, bool)> InFake);

	const bool bAlone;
	TFunction<void(aelyra::voice::Headset&, bool)> Fake;
	FAelyraVoiceSocket Socket;
	std::optional<aelyra::voice::Echo> Mirror;
	std::atomic<uint64> SeenAt;
	std::atomic<bool> bStopping{false};
	FThread Thread;                              // en dernier : il se sert de tout ce qui précède

	void Run();
	virtual bool dial(const std::string& Address, uint16_t Port) override;
	virtual void hang_up() override;
	virtual void send(std::string_view Packet) override;
	virtual bool receive(std::string& Packet) override;
	virtual void microphone(bool bOpen) override;
};
