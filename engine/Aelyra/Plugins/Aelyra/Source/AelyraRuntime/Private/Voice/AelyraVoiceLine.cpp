#include "Voice/AelyraVoiceLine.h"

#include "AelyraTypes.h"
#include "HAL/PlatformProcess.h"

THIRD_PARTY_INCLUDES_START
#include "voice/opus_codec.h"
THIRD_PARTY_INCLUDES_END

TSharedPtr<FAelyraVoiceLine, ESPMode::ThreadSafe> FAelyraVoiceLine::Make(bool bInAlone, TFunction<void(aelyra::voice::Headset&, bool)> Fake)
{
	std::unique_ptr<aelyra::voice::Encoder> Made = aelyra::voice::opus_encoder();
	if (Made) return MakeShareable(new FAelyraVoiceLine(std::move(Made), bInAlone, MoveTemp(Fake)));
	UE_LOG(LogAelyra, Error, TEXT("Voix fermée : la libOpus de ce système est plus ancienne que la 1.1.4, ou ne dit pas son numéro"));
	return nullptr;
}

FAelyraVoiceLine::FAelyraVoiceLine(std::unique_ptr<aelyra::voice::Encoder> Encoder, bool bInAlone, TFunction<void(aelyra::voice::Headset&, bool)> InFake)
	: Headset(*this, std::move(Encoder), aelyra::voice::opus_decoder), Microphone(InFake ? nullptr : MakeUnique<FAelyraMicrophone>(Headset)),
	  bAlone(bInAlone), Fake(MoveTemp(InFake)), SeenAt(AelyraVoiceNow()), Thread(TEXT("AelyraVoix"), [this] { Run(); }, 0, TPri_AboveNormal)
{
}

FAelyraVoiceLine::~FAelyraVoiceLine() { Stop(); }

void FAelyraVoiceLine::Stop()
{
	if (!Thread.IsJoinable()) return;
	bStopping = true;
	Thread.Join();
	Microphone.Reset();
	hang_up();
}

void FAelyraVoiceLine::Run()
{
	bool bWasFrozen = false;
	while (!bStopping)
	{
		const uint64 Now = AelyraVoiceNow();
		const bool bFrozen = Now > SeenAt + Frozen;
		if (bFrozen && !bWasFrozen) Headset.cut();
		bWasFrozen = bFrozen;
		const uint32 Ms = Headset.turn(Now);
		if (!Ms) continue;
		if (Socket.IsOpen()) Socket.Wait(Ms);
		else FPlatformProcess::SleepNoStats(float(Ms) / 1000);
	}
}

// ---------------------------------------------------------------- ce que `Headset` demande, depuis le fil de la voix

bool FAelyraVoiceLine::dial(const std::string& Address, uint16_t Port)
{
	if (!bAlone) return Socket.Open(Address, Port);
	Mirror.emplace(1u, aelyra::voice::Key{});   // rien ne sort d'ici : la clé n'a rien à protéger
	return true;
}

void FAelyraVoiceLine::hang_up()
{
	Mirror.reset();
	Socket.Close();
}

void FAelyraVoiceLine::send(std::string_view Packet)
{
	if (Mirror) Mirror->take(AelyraVoiceNow(), Packet);
	else Socket.Send(Packet);
}

bool FAelyraVoiceLine::receive(std::string& Packet) { return Mirror ? Mirror->give(AelyraVoiceNow(), Packet) : Socket.Receive(Packet); }

void FAelyraVoiceLine::microphone(bool bOpen)
{
	if (Fake) Fake(Headset, bOpen);
	else Microphone->Open(bOpen);
}
