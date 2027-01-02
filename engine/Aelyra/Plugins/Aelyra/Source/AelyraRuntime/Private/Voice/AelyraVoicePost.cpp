#include "Voice/AelyraVoicePost.h"

#include "AelyraNative.h"
#include "AelyraTypes.h"
#include "Async/Async.h"
#include "CollisionQueryParams.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Net/UnrealNetwork.h"
#include "Voice/AelyraVoiceSocket.h"
#include "Voice/AelyraVoiceSubsystem.h"
#include <algorithm>
#include <atomic>

THIRD_PARTY_INCLUDES_START
#include "voice/post.h"
THIRD_PARTY_INCLUDES_END

namespace net = aelyra::net;

namespace
{
	constexpr int32 Most = 4;              // au-delà, plus rien ne passe : voice.json, wall_mult et faintest
	constexpr int32 Rays = 200;            // par image : une place bondée attend une image de plus, le serveur jamais
	constexpr double Step = 40;            // un pas de côté, en centimètres
	constexpr uint64 Retry = 2000, Silent = 10000;

	FVector Head(const AActor& Body)
	{
		FVector At;
		FRotator Turn;
		Body.GetActorEyesViewPoint(At, Turn);
		return At;
	}

	// Une prise, et le fil qui cherche son adresse : il la garde en vie jusqu'à avoir fini.
	struct FCall
	{
		enum EState : uint8 { Searching, Open, Failed };
		FAelyraVoiceSocket Socket;
		std::atomic<uint8> State{Searching};
	};
}

struct FAelyraVoicePostLine
{
	aelyra::voice::Post Post;
	std::string Address, Packet;
	uint16 Port = 0;
	uint64 CalledAt = 0;
	bool bHeard = false;                   // il a répondu depuis
	TSharedPtr<FCall, ESPMode::ThreadSafe> Call;
	std::vector<net::VoiceSpot> Spots;
	std::vector<net::VoiceWall> Counted;

	// Chercher une adresse peut prendre des secondes : jamais sur le fil du jeu.
	void Dial(uint64 Now)
	{
		CalledAt = Now;
		bHeard = false;
		Call->State = FCall::Searching;
		Async(EAsyncExecution::Thread, [Mine = Call, Where = Address, Door = Port] { Mine->State = Mine->Socket.Open(Where, Door) ? FCall::Open : FCall::Failed; });
	}
};

// ---------------------------------------------------------------- le nom, sur chaque corps

UAelyraVoiceName::UAelyraVoiceName()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetIsReplicatedByDefault(true);
}

void UAelyraVoiceName::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UAelyraVoiceName, Who);
}

void UAelyraVoiceName::Set(const FString& Name)
{
	if (Who.Equals(Name)) return;
	Who = Name;
	OnRep_Who();                           // le joueur qui héberge la partie entend aussi
}

void UAelyraVoiceName::OnRep_Who()
{
	if (UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(this)) Voice->Place(Who, GetOwner());
}

// ---------------------------------------------------------------- le lien avec le Royaume

UAelyraVoicePost* UAelyraVoicePost::Get(const UObject* Context)
{
	const UWorld* World = Context ? Context->GetWorld() : nullptr;
	return World ? World->GetSubsystem<UAelyraVoicePost>() : nullptr;
}

bool UAelyraVoicePost::DoesSupportWorldType(const EWorldType::Type WorldType) const { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }
TStatId UAelyraVoicePost::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UAelyraVoicePost, STATGROUP_Tickables); }

void UAelyraVoicePost::Deinitialize()
{
	Close();
	Super::Deinitialize();
}

void UAelyraVoicePost::Open(uint32 Seat, const std::array<uint8, 32>& Secret, const std::string& Address, uint16 Port)
{
	const uint64 Now = AelyraVoiceNow();
	if (!Line) Line = MakePimpl<FAelyraVoicePostLine>();
	if (!Line->Post.open(Now, Seat, Secret)) return;
	// Un relais reparti à neuf est peut-être ailleurs sous le même nom : sans réponse de lui, `Tick` cherchera à nouveau.
	Line->CalledAt = Now;
	Line->bHeard = false;
	if (Line->Call && Line->Address == Address && Line->Port == Port) return;
	Line->Address = Address;
	Line->Port = Port;
	Line->Call = MakeShared<FCall, ESPMode::ThreadSafe>();
	Line->Dial(Now);
}

void UAelyraVoicePost::Close() { Line.Reset(); }

void UAelyraVoicePost::Follow(AActor* Body, const FString& Who, uint64 Epoch, bool bVoice)
{
	for (auto Row = People.CreateIterator(); Row; ++Row) if (Row->Key == Epoch || Row->Value == Body) Row.RemoveCurrent();
	if (!Body || !bVoice) return;
	People.Add(Epoch, Body);
	UAelyraVoiceName* Name = Body->FindComponentByClass<UAelyraVoiceName>();
	if (!Name)
	{
		Name = NewObject<UAelyraVoiceName>(Body);
		Name->RegisterComponent();
	}
	Name->Set(Who);
}

// ---------------------------------------------------------------- une image

void UAelyraVoicePost::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!Line) return;
	const uint64 Now = AelyraVoiceNow();
	const uint8 State = Line->Call->State;
	if (State == FCall::Searching) return;
	// Aucune réponse : l'adresse suivante, si ce nom en a plusieurs.
	if (!Line->bHeard && Now > Line->CalledAt + (State == FCall::Failed ? Retry : Silent)) return Line->Dial(Now);
	if (State == FCall::Failed) return;

	FAelyraVoiceSocket& Socket = Line->Call->Socket;
	for (int32 Left = 256; Left > 0 && Socket.Receive(Line->Packet); --Left)
	{
		if (Line->Packet.empty()) continue;
		Line->bHeard = true;
		Line->Post.receive(Now, Line->Packet);
	}
	Line->Post.tick(Now);
	if (Line->Post.due(Now)) Tell(Now);
	Count();
	for (const std::string& Packet : Line->Post.out) Socket.Send(Packet);
	Line->Post.out.clear();
}

void UAelyraVoicePost::Tell(uint64 Now)
{
	Line->Spots.clear();
	for (auto Row = People.CreateIterator(); Row; ++Row)
	{
		const AActor* Body = Row->Value.Get();
		if (!Body)
		{
			Row.RemoveCurrent();
			continue;
		}
		const FVector At = Head(*Body) / AelyraNative::Meter;
		Line->Spots.push_back({Row->Key, float(At.X), float(At.Y), float(At.Z)});
	}
	Line->Post.tell(Now, Line->Spots, true);
}

void UAelyraVoicePost::Count()
{
	std::vector<net::VoicePair>& Asked = Line->Post.asked;
	Line->Counted.clear();
	size_t Done = 0;
	for (int32 Budget = Rays; Done < Asked.size() && Budget > 0; ++Done)
	{
		const net::VoicePair Pair = Asked[Done];
		const AActor* One = People.FindRef(Pair.a).Get();
		const AActor* Other = People.FindRef(Pair.b).Get();
		if (One && Other) Line->Counted.push_back({Pair.a, Pair.b, uint8(Walls(*One, *Other, Budget))});
	}
	Asked.erase(Asked.begin(), Asked.begin() + std::ptrdiff_t(Done));
	Line->Post.walls(Line->Counted);
}

// Un rayon de tête à tête, puis un de chaque côté s'il est arrêté : le plus libre des trois compte.
int32 UAelyraVoicePost::Walls(const AActor& One, const AActor& Other, int32& Budget) const
{
	const FVector From = Head(One), To = Head(Other);
	const FVector Aside = FVector::CrossProduct(To - From, FVector::UpVector).GetSafeNormal() * Step;
	int32 Fewest = Most;
	for (const double Way : {0., 1., -1.})
	{
		// Les corps laissent passer ce canal, comme pour un regard : seuls le décor et les portes fermées l'arrêtent.
		FCollisionQueryParams Query(SCENE_QUERY_STAT(AelyraVoix), false);
		FHitResult Hit;
		int32 Found = 0;
		for (; Found < Fewest; ++Found)
		{
			--Budget;
			if (!GetWorldRef().LineTraceSingleByChannel(Hit, From + Aside * Way, To + Aside * Way, ECC_Visibility, Query)) break;
			Query.AddIgnoredComponent(Hit.GetComponent());
		}
		Fewest = Found;
		if (!Fewest) break;
	}
	return Fewest;
}
