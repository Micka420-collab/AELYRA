// La voix dans un vrai moteur : son codec, ses fils, ses prises et ses murs. Le micro est imité : un essai n'ouvre jamais celui de la
// machine. Les règles et la qualité du son s'essaient sans Unreal, dans native/voice et tests/voice.
#if WITH_DEV_AUTOMATION_TESTS
#include "AddressInfoTypes.h"
#include "AelyraCharacter.h"
#include "Components/BoxComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "HAL/PlatformProcess.h"
#include "IPAddress.h"
#include "Misc/AutomationTest.h"
#include "SocketSubsystem.h"
#include "Sockets.h"
#include "Tests/AutomationCommon.h"
#include "Voice/AelyraVoicePost.h"
#include "Voice/AelyraVoiceSocket.h"
#include "Voice/AelyraVoiceSubsystem.h"
#include <atomic>

THIRD_PARTY_INCLUDES_START
#include "voice/echo.h"
#include "voice/headset.h"
#include "voice/seal.h"
THIRD_PARTY_INCLUDES_END

namespace
{
	namespace net = aelyra::net;
	using aelyra::voice::Seal;

	constexpr uint32 Seat = 7;
	constexpr int32 Rate = 48000;
	const char* const Here = "127.0.0.1";

	aelyra::voice::Key Secret()
	{
		aelyra::voice::Key Out;
		for (size_t At = 0; At < Out.size(); ++At) Out[At] = uint8(At * 7 + 3);
		return Out;
	}

	// Un relais d'essai : une vraie prise, sur cette machine.
	struct FRelay
	{
		ISocketSubsystem* Sockets = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
		FSocket* Socket = nullptr;
		TSharedPtr<FInternetAddr> From;
		uint16 Port = 0;
		uint8 Room[2048];

		~FRelay()
		{
			if (!Socket) return;
			Socket->Close();
			Sockets->DestroySocket(Socket);
		}

		bool Open()
		{
			const FAddressInfoResult Found = Sockets->GetAddressInfo(ANSI_TO_TCHAR(Here), nullptr, EAddressInfoFlags::OnlyUsableAddresses, NAME_None, ESocketType::SOCKTYPE_Datagram);
			if (Found.Results.IsEmpty()) return false;
			const TSharedRef<FInternetAddr> At = Found.Results[0].Address;
			At->SetPort(0);   // n'importe laquelle
			From = Sockets->CreateInternetAddr(At->GetProtocolType());
			Socket = Sockets->CreateSocket(NAME_DGram, TEXT("AelyraRelais"), At->GetProtocolType());
			if (!Socket || !Socket->SetNonBlocking(true) || !Socket->Bind(*At)) return false;
			Port = uint16(Socket->GetPortNo());
			return Port != 0;
		}

		bool Receive(std::string& Packet)
		{
			int32 Size = 0;
			if (!Socket->RecvFrom(Room, int32(sizeof Room), Size, *From, ESocketReceiveFlags::None) || Size <= 0) return false;
			Packet.assign(reinterpret_cast<const char*>(Room), size_t(Size));
			return true;
		}

		void Send(const std::string& Packet)
		{
			int32 Sent = 0;
			Socket->SendTo(reinterpret_cast<const uint8*>(Packet.data()), int32(Packet.size()), Sent, *From);
		}
	};

	// Une personne, son casque et un micro imité. L'heure est la vraie : les fils de la voix ne s'avancent pas à la main.
	struct FBooth
	{
		UGameInstance* Game = NewObject<UGameInstance>(GEngine);
		UAelyraVoiceSubsystem* Voice = NewObject<UAelyraVoiceSubsystem>(Game);
		std::atomic<aelyra::voice::Headset*> Mic{nullptr};    // celui qui écoute la personne en ce moment
		std::atomic<aelyra::voice::Headset*> Ears{nullptr};   // le casque, connu dès que le micro s'est ouvert une fois
		FRelay Relay;
		aelyra::voice::Echo Mirror{Seat, Secret()};
		double Last = FPlatformTime::Seconds(), Phase = 0;
		double Heard = 0;                                     // énergie sortie du casque depuis la dernière lecture

		FBooth()
		{
			Game->AddToRoot();
			Voice->AddToRoot();
			Voice->FakeMicrophone = [this](aelyra::voice::Headset& To, bool bOpen)
			{
				Ears = &To;
				Mic = bOpen ? &To : nullptr;
			};
		}

		~FBooth()
		{
			Voice->Deinitialize();
			Voice->RemoveFromRoot();
			Game->RemoveFromRoot();
		}

		const FAelyraVoiceState& State() const { return Voice->GetState(); }
		double Loud() { return std::exchange(Heard, 0.); }

		// `Held` : le canal de la touche tenue, moins un pour aucune. `bGame` faux : le jeu est figé, et rien d'autre.
		void Pass(double Seconds, int32 Held = -1, bool bGame = true)
		{
			TArray<float> Said, Out;
			std::string Packet;
			for (const double Until = Last + Seconds; Last < Until;)
			{
				FPlatformProcess::Sleep(.01f);
				const double Now = FPlatformTime::Seconds();
				const int32 Frames = FMath::Clamp(int32((Now - Last) * Rate), 1, Rate / 5);
				Last = Now;
				Said.SetNumUninitialized(Frames);
				for (float& One : Said)
				{
					// Une voyelle : une note grave et ses harmoniques. Un codec de voix déforme une note seule.
					Phase = FMath::Fmod(Phase + 130. / Rate, 1.);
					One = 0;
					for (int32 Part = 1; Part <= 8; ++Part) One += float(.08 * FMath::Sin(UE_DOUBLE_TWO_PI * Phase * Part));
				}
				if (aelyra::voice::Headset* To = Mic) To->sound(Said.GetData(), size_t(Frames), 1, Rate);
				if (bGame)
				{
					if (Held >= 0) Voice->Talk(EAelyraVoiceChannel(Held), true);
					Voice->Tick(.01f);
				}
				if (aelyra::voice::Headset* To = Ears)
				{
					Out.SetNumUninitialized(Frames * 2);
					To->play(Out.GetData(), size_t(Frames), 2);
					for (const float One : Out) Heard += double(One) * One / (2. * Rate);
				}
				if (!Relay.Socket) continue;
				while (Relay.Receive(Packet)) Mirror.take(AelyraVoiceNow(), Packet);
				while (Mirror.give(AelyraVoiceNow(), Packet)) Relay.Send(Packet);
			}
		}
	};

	// Un point du monde où se tenir, ou un pavé qui arrête la vue, comme les murs du jeu.
	AActor* Put(UWorld* World, const FVector& At, const FVector& Half = FVector::ZeroVector)
	{
		AActor* Made = World->SpawnActor<AActor>();
		UBoxComponent* Box = NewObject<UBoxComponent>(Made);
		Box->InitBoxExtent(Half);
		Box->SetCollisionProfileName(Half.IsZero() ? TEXT("NoCollision") : TEXT("BlockAll"));
		Made->SetRootComponent(Box);
		Box->RegisterComponent();
		Made->SetActorLocation(At);
		return Made;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraVoiceEchoTest, "Aelyra.Voix.Echo", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraVoiceEchoTest::RunTest(const FString&)
{
	FBooth Booth;
	UAelyraVoiceSubsystem* Voice = Booth.Voice;
	const int32 Near = int32(EAelyraVoiceChannel::Near);
	Booth.Pass(.1, Near);
	TestTrue(TEXT("sans place, une touche n'ouvre rien et dit pourquoi"), !Booth.Ears && !Voice->Why().IsEmpty() && Voice->AskedAge() < 1);
	Voice->Talk(EAelyraVoiceChannel::Near, false);
	Voice->Listen(true);
	Booth.Pass(.5);
	if (!TestTrue(TEXT("le codec du moteur est accepté, et la ligne répond"), Booth.State().Link == EAelyraVoiceLink::Ready)) return false;
	TestTrue(TEXT("micro jamais ouvert tant que personne n'appuie"), !Booth.Ears && !Booth.State().bOpen && Voice->Why().IsEmpty());

	Booth.Pass(1, Near);
	TestTrue(TEXT("touche tenue : micro ouvert, et l'écran le sait"), Booth.Mic && Booth.State().bOpen && Booth.State().Level > .05f);
	Voice->Talk(EAelyraVoiceChannel::Near, false);
	Booth.Pass(.3);
	TestTrue(TEXT("touche levée : micro fermé"), !Booth.Mic && !Booth.State().bOpen);
	Booth.Pass(.7);
	TestTrue(TEXT("ma voix m'est revenue"), Booth.Loud() > .002);
	Booth.Pass(.5);
	TestTrue(TEXT("puis le silence"), Booth.Loud() < .00001);

	Booth.Pass(.5, Near);
	TestTrue(TEXT("seconde phrase"), Booth.State().bOpen);
	Booth.Pass(.7);
	TestTrue(TEXT("une touche dont le jeu ne dit plus rien compte pour levée"), !Booth.Mic && !Booth.State().bOpen);
	Booth.Pass(.5, Near);
	TestTrue(TEXT("troisième phrase"), Booth.Mic != nullptr);
	Booth.Pass(2.2, -1, false);
	TestTrue(TEXT("jeu figé : le micro s'est fermé sans lui"), !Booth.Mic);

	Booth.Ears = nullptr;
	Voice->Listen(false);
	Booth.Pass(.1);
	TestTrue(TEXT("fin de l'écoute : plus de ligne"), Booth.State().Link == EAelyraVoiceLink::Closed && Booth.State().Around.IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraVoiceRelayTest, "Aelyra.Voix.Relais", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraVoiceRelayTest::RunTest(const FString&)
{
	FBooth Booth;
	UAelyraVoiceSubsystem* Voice = Booth.Voice;
	if (!TestTrue(TEXT("une prise sur cette machine"), Booth.Relay.Open())) return false;
	Voice->Open(Seat, Secret(), Here, Booth.Relay.Port);
	Booth.Pass(1);
	if (!TestTrue(TEXT("le relais répond, par le réseau"), Booth.State().Link == EAelyraVoiceLink::Ready)) return false;
	TestTrue(TEXT("micro fermé"), !Booth.Ears);

	const int32 Party = int32(EAelyraVoiceChannel::Party);
	Booth.Pass(1.5, Party);
	TestTrue(TEXT("touche du groupe : micro ouvert pour le groupe"), Booth.State().bOpen && Booth.State().Channel == EAelyraVoiceChannel::Party);
	const FAelyraVoice* Said = Booth.State().Around.FindByPredicate([](const FAelyraVoice& One) { return One.Who.Equals(TEXT("c:echo")); });
	TestTrue(TEXT("la voix entendue a un nom, un canal et un niveau"), Said && Said->bTalking && Said->Channel == EAelyraVoiceChannel::Party && Said->Level > 0);
	TestTrue(TEXT("et sort du casque"), Booth.Loud() > .002);
	FAelyraVoiceReceipt Receipt;
	TestTrue(TEXT("de quoi la signaler"), Voice->Receipt(TEXT("c:echo"), Receipt) && Receipt.Channel.Equals(TEXT("party")) && Receipt.Proof.Len() == 32 && Receipt.At > 0);
	TestFalse(TEXT("personne d'autre"), Voice->Receipt(TEXT("c:Echo"), Receipt));

	Voice->Open(Seat, Secret(), Here, Booth.Relay.Port);
	Booth.Pass(.2, Party);
	TestTrue(TEXT("la même place, redite, ne coupe pas la phrase"), Booth.Mic && Booth.State().Link == EAelyraVoiceLink::Ready);
	Voice->Close(EAelyraVoiceOff::Off);
	Booth.Pass(.3, Party);
	TestTrue(TEXT("place retirée en pleine phrase : micro fermé, et une raison à lire"), !Booth.Mic && !Booth.State().bOpen && Booth.State().Link == EAelyraVoiceLink::Closed && !Voice->Why().IsEmpty());
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraVoiceSideTest, "Aelyra.Voix.Cote", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraVoiceSideTest::RunTest(const FString&)
{
	const auto Pan = [](double X, double Y, double Z, double Yaw) { return UAelyraVoiceSubsystem::PanOf(FVector(X, Y, Z), Yaw); };
	TestTrue(TEXT("à droite"), Pan(0, 500, 0, 0) > .6f);
	TestTrue(TEXT("à gauche"), Pan(0, -500, 0, 0) < -.6f);
	TestTrue(TEXT("jamais dans une seule oreille"), FMath::Abs(Pan(0, 5000, 0, 0)) < .8f);
	TestTrue(TEXT("devant, derrière ou au-dessus : au milieu"), FMath::IsNearlyZero(Pan(500, 0, 0, 0)) && FMath::IsNearlyZero(Pan(-500, 0, 0, 0)) && FMath::IsNearlyZero(Pan(0, 0, 900, 0)));
	TestTrue(TEXT("je me tourne vers elle : au milieu"), FMath::Abs(Pan(0, 500, 0, 90)) < .001f);
	TestTrue(TEXT("et je lui tourne le dos en tournant encore"), Pan(0, 500, 0, 180) < -.6f);
	TestTrue(TEXT("tout contre moi, elle ne saute pas d'une oreille à l'autre"), FMath::Abs(Pan(0, 10, 0, 0)) < .1f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraVoiceWallsTest, "Aelyra.Voix.Murs", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraVoiceWallsTest::RunTest(const FString&)
{
	FTestWorldWrapper Wrapper;
	Wrapper.CreateTestWorld(EWorldType::Game);
	UWorld* World = Wrapper.GetTestWorld();
	if (!World || !Wrapper.BeginPlayInTestWorld()) { AddError(TEXT("monde d'essai non créé")); return false; }
	const UAelyraVoicePost* Post = UAelyraVoicePost::Get(World);
	if (!TestNotNull(TEXT("la zone a sa place pour la voix"), Post)) return false;

	const AActor* One = World->SpawnActor<AAelyraCharacter>(FVector(0, 0, 200), FRotator::ZeroRotator);
	const AActor* Other = World->SpawnActor<AAelyraCharacter>(FVector(1000, 0, 200), FRotator::ZeroRotator);
	if (!TestTrue(TEXT("deux personnes"), One && Other)) return false;
	int32 Budget = 100;
	const auto Count = [&]
	{
		Wrapper.TickTestWorld(1.f / 60);
		return Post->Walls(*One, *Other, Budget);
	};
	TestTrue(TEXT("rien entre elles : un seul rayon"), Count() == 0 && Budget == 99);
	World->SpawnActor<AAelyraCharacter>(FVector(500, 0, 200), FRotator::ZeroRotator);
	TestEqual(TEXT("un passant n'est pas un mur"), Count(), 0);
	Put(World, FVector(400, 0, 200), FVector(12, 12, 300));
	TestEqual(TEXT("un poteau non plus : le son en fait le tour"), Count(), 0);
	Put(World, FVector(600, 0, 200), FVector(10, 400, 300));
	TestEqual(TEXT("un mur"), Count(), 1);
	TestEqual(TEXT("le même, vu de l'autre côté"), Post->Walls(*Other, *One, Budget), 1);
	Put(World, FVector(700, 0, 200), FVector(10, 400, 300));
	TestEqual(TEXT("deux murs"), Count(), 2);
	for (int32 More = 0; More < 6; ++More) Put(World, FVector(720 + 30 * More, 0, 200), FVector(5, 400, 300));
	TestEqual(TEXT("quatre au plus : au-delà, rien ne passe"), Count(), 4);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraVoiceZoneTest, "Aelyra.Voix.Zone", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraVoiceZoneTest::RunTest(const FString&)
{
	FTestWorldWrapper Wrapper;
	Wrapper.CreateTestWorld(EWorldType::Game);
	UWorld* World = Wrapper.GetTestWorld();
	if (!World || !Wrapper.BeginPlayInTestWorld()) { AddError(TEXT("monde d'essai non créé")); return false; }
	UAelyraVoicePost* Post = UAelyraVoicePost::Get(World);
	FRelay Relay;
	if (!TestTrue(TEXT("une zone, et une prise sur cette machine"), Post && Relay.Open())) return false;

	struct FKept
	{
		std::vector<net::VoiceSpot> Spots;
		std::vector<net::VoiceWall> Walls;
		int32 Pulses = 0;
		void operator()(const net::post_up::Pulse&) { ++Pulses; }
		void operator()(const net::post_up::Spots& M) { Spots = M.rows; }
		void operator()(const net::post_up::Walls& M) { Walls = M.rows; }
	} Kept;
	Seal Theirs(Secret(), Seat, Seal::RelayOfPost);
	const auto Pass = [&](double Seconds)
	{
		std::string Packet, Message;
		for (const double Until = FPlatformTime::Seconds() + Seconds; FPlatformTime::Seconds() < Until; FPlatformProcess::Sleep(.01f))
		{
			Wrapper.TickTestWorld(1.f / 60);
			while (Relay.Receive(Packet)) if (Theirs.open(Packet, Message)) net::post_up::decode(Message, Kept);
		}
	};
	const auto Find = [&](uint64 Epoch) -> const net::VoiceSpot*
	{
		for (const net::VoiceSpot& Row : Kept.Spots) if (Row.epoch == Epoch) return &Row;
		return nullptr;
	};

	AActor* One = Put(World, FVector(-250, 100, 300));
	AActor* Other = Put(World, FVector(1250, 100, 300));
	AActor* Quiet = Put(World, FVector(0, 100, 300));
	Put(World, FVector(500, 100, 300), FVector(10, 400, 300));
	Post->Open(Seat, Secret(), Here, Relay.Port);
	Post->Follow(One, TEXT("c:un"), 11, true);
	Post->Follow(Other, TEXT("c:deux"), 12, true);
	Post->Follow(Quiet, TEXT("c:trois"), 13, false);
	Pass(1);
	const net::VoiceSpot* Seen = Find(11);
	TestTrue(TEXT("positions en mètres"), Kept.Pulses > 0 && Seen && FMath::IsNearlyEqual(Seen->x, -2.5f) && FMath::IsNearlyEqual(Seen->y, 1.f) && FMath::IsNearlyEqual(Seen->z, 3.f));
	TestTrue(TEXT("seulement de ceux qui ont ouvert leur voix"), Kept.Spots.size() == 2 && !Find(13));
	const UAelyraVoiceName* Name = One->FindComponentByClass<UAelyraVoiceName>();
	TestTrue(TEXT("chacun porte son nom public, que les jeux reçoivent"), Name && Name->Get().Equals(TEXT("c:un")) && Name->GetIsReplicated() && !Quiet->FindComponentByClass<UAelyraVoiceName>());

	net::post_down::Look Ask;
	Ask.pairs.resize(2);
	Ask.pairs[0].a = 11;
	Ask.pairs[0].b = 12;
	Ask.pairs[1].a = 11;
	Ask.pairs[1].b = 99;
	Relay.Send(Theirs.shut(net::encode(Ask)));
	Pass(.5);
	TestTrue(TEXT("un mur entre eux, et rien sur un inconnu"), Kept.Walls.size() == 1 && Kept.Walls[0].a == 11 && Kept.Walls[0].b == 12 && Kept.Walls[0].walls == 1);

	Post->Follow(Other, TEXT("c:deux"), 12, false);
	Post->Follow(One, TEXT("c:un"), 14, true);
	One->SetActorLocation(FVector(0, 0, 100));
	Pass(.5);
	Seen = Find(14);
	TestTrue(TEXT("voix fermée, époque changée, corps déplacé"), Kept.Spots.size() == 1 && Seen && FMath::IsNearlyEqual(Seen->z, 1.f));
	One->Destroy();
	Kept.Spots.clear();
	Pass(.5);
	TestTrue(TEXT("corps parti : plus rien"), Kept.Spots.empty());
	Post->Close();
	Kept.Pulses = 0;
	Pass(.3);
	TestEqual(TEXT("place retirée : silence"), Kept.Pulses, 0);
	return true;
}
#endif
