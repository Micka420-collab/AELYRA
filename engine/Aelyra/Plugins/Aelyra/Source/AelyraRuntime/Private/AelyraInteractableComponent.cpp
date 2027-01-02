#include "AelyraInteractableComponent.h"

#include "AelyraBody.h"
#include "AelyraData.h"
#include "AelyraNative.h"
#include "AelyraRealmSubsystem.h"
#include "Net/Core/PushModel/PushModel.h"
#include "Net/UnrealNetwork.h"

using namespace AelyraNative;

namespace
{
	// Même ordre que EAelyraKind.
	constexpr const char* Kinds[] = {"npc", "chest", "door", "loot", "clue", "area", "bench"};
}

UAelyraInteractableComponent::UAelyraInteractableComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetIsReplicatedByDefault(true);
}

void UAelyraInteractableComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	FDoRepLifetimeParams Once;
	Once.bIsPushBased = true;
	Once.Condition = COND_InitialOnly;
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraInteractableComponent, Key, Once);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraInteractableComponent, Kind, Once);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraInteractableComponent, Npc, Once);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraInteractableComponent, Zone, Once);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraInteractableComponent, Radius, Once);
	FDoRepLifetimeParams Live;
	Live.bIsPushBased = true;
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraInteractableComponent, bOpen, Live);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraInteractableComponent, User, Live);
}

void UAelyraInteractableComponent::BeginPlay()
{
	Super::BeginPlay();
	if (GetNetMode() != NM_Client && !GetOwner()->GetIsReplicated())
	{
		UE_LOG(LogAelyra, Warning, TEXT("%s porte un objet utilisable mais ne se réplique pas : corrigé pour cette partie, à cocher dans son Blueprint (Replicates)"), *GetNameSafe(GetOwner()));
		GetOwner()->SetReplicates(true);
	}
	OnRep_Key();
	if (bOpen) OnState.Broadcast();
}

void UAelyraInteractableComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UAelyraRealmSubsystem* Realm = UAelyraRealmSubsystem::Get(this)) Realm->Unregister(this);
	Super::EndPlay(Reason);
}

void UAelyraInteractableComponent::OnRep_Key()
{
	if (Key.IsNone() || !HasBegunPlay()) return;
	if (UAelyraRealmSubsystem* Realm = UAelyraRealmSubsystem::Get(this)) Realm->Register(this);
}

void UAelyraInteractableComponent::OnRep_State() { OnState.Broadcast(); }

void UAelyraInteractableComponent::Hold(bool bNow)
{
	if (bHeld == bNow) return;
	bHeld = bNow;
	OnState.Broadcast();
}

void UAelyraInteractableComponent::Used(AAelyraBody* By, bool bNowOpen)
{
	GetOwner()->FlushNetDormancy();
	User = By;
	MARK_PROPERTY_DIRTY_FROM_NAME(UAelyraInteractableComponent, User, this);
	if (Kind == EAelyraKind::Door && bOpen != bNowOpen)
	{
		bOpen = bNowOpen;
		MARK_PROPERTY_DIRTY_FROM_NAME(UAelyraInteractableComponent, bOpen, this);
	}
	OnState.Broadcast();
}

FVector UAelyraInteractableComponent::Place() const { return GetOwner()->GetActorLocation(); }

float UAelyraInteractableComponent::Reach() const
{
	if (Radius > 0) return Radius;
	const aelyra::Library* Data = FAelyraData::Get();
	if (!Data) return 0;
	const auto Found = Data->rules.kinds.find(Genre());
	return Found == Data->rules.kinds.end() ? 0.f : float(Found->second.radius * Meter);
}

const char* UAelyraInteractableComponent::Genre() const { return size_t(Kind) < UE_ARRAY_COUNT(Kinds) ? Kinds[size_t(Kind)] : ""; }

FText UAelyraInteractableComponent::Title() const { return Kind == EAelyraKind::Npc ? FAelyraData::NpcName(Npc) : FText::GetEmpty(); }

void UAelyraInteractableComponent::Configure(const aelyra::Fixture& From)
{
	Key = ToName(From.key);
	for (size_t Row = 0; Row < UE_ARRAY_COUNT(Kinds); ++Row) if (From.kind == Kinds[Row]) Kind = EAelyraKind(uint8(Row));
	Npc = ToName(From.npc);
	Zone = ToName(From.zone);
	for (const std::string& Step : From.steps) Steps.Add(ToString(Step));
	for (const auto& Item : From.items) Items.Add({ToName(Item.first), int64(Item.second)});
	Gold = From.gold;
	Radius = float(From.radius * Meter);
}

aelyra::Fixture UAelyraInteractableComponent::Describe() const
{
	aelyra::Fixture Out;
	const aelyra::Spot At = ToSpot(Place());
	Out.key = ToStd(Key);
	Out.kind = Genre();
	Out.npc = ToStd(Npc);
	Out.zone = ToStd(Zone);
	for (const FString& Step : Steps) Out.steps.push_back(ToStd(Step));
	for (const FAelyraStack& Item : Items) Out.items.emplace_back(ToStd(Item.Item), Item.Count);
	Out.gold = Gold;
	Out.x = At.x;
	Out.y = At.y;
	Out.z = At.z;
	Out.yaw = GetOwner()->GetActorRotation().Yaw;
	Out.radius = Radius / Meter;
	return Out;
}
