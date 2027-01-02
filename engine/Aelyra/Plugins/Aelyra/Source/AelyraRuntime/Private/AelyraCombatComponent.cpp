#include "AelyraCombatComponent.h"

#include "AelyraBody.h"
#include "AelyraData.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraRealmSubsystem.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Net/Core/PushModel/PushModel.h"
#include "Net/UnrealNetwork.h"

DEFINE_LOG_CATEGORY(LogAelyra);

static_assert(uint8(EAelyraStatus::Slow) == uint8(aelyra::St::Slow) && uint8(EAelyraStatus::Guard) == uint8(aelyra::St::Guard) && uint8(EAelyraStatus::Taunt) == uint8(aelyra::St::Taunt)
	&& uint8(EAelyraStatus::Empower) == uint8(aelyra::St::Empower) && uint8(EAelyraStatus::None) == uint8(aelyra::St::None), "EAelyraStatus doit suivre l'ordre de aelyra::St");

UAelyraCombatComponent::UAelyraCombatComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetIsReplicatedByDefault(true);
}

void UAelyraCombatComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	FDoRepLifetimeParams All;
	All.bIsPushBased = true;
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Health, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, HealthMax, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Shield, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, bAlive, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, bFighting, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Kind, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Variant, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Level, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Statuses, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Casting, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Poise, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, OpenUntil, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Grounds, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Id, All);
	FDoRepLifetimeParams Others = All;
	Others.Condition = COND_SimulatedOnly;
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, bRuns, Others);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, bLunges, Others);
	FDoRepLifetimeParams Mine = All;
	Mine.Condition = COND_OwnerOnly;
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Endurance, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, EnduranceMax, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Gauge, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, GaugeMax, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Belt, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Abilities, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Cooldowns, Mine);
}

// Écrit la valeur et la signale au réseau, seulement si elle a changé.
#define AELYRA_SET(Name, Value) \
	do { auto NewValue = (Value); if (!(Name == NewValue)) { Name = MoveTemp(NewValue); MARK_PROPERTY_DIRTY_FROM_NAME(UAelyraCombatComponent, Name, this); } } while (0)

void UAelyraCombatComponent::SetId(uint32 Fresh)
{
	AELYRA_SET(Id, uint32(Fresh));
	bRefit = true;
}

void UAelyraCombatComponent::Mirror(const UAelyraRealmSubsystem& Zone)
{
	const aelyra::Realm* Realm = Zone.GetRealm();
	const aelyra::Body* Body = Realm ? Realm->body(Id) : nullptr;
	if (!Body) return;
	const aelyra::Unit* Unit = Realm->unit(Id);
	const float Before = Health + HealthMax + Shield + (bAlive ? 1.f : 0.f);
	const double Walk = Realm->pace(Id);
	UAelyraMovementComponent* Move = CastChecked<AAelyraBody>(GetOwner())->GetMovement();
	Move->Allow(float(Walk * AelyraNative::Meter), Walk > 0 ? float(Realm->pace(Id, true) / Walk) : 1.f);
	AELYRA_SET(bRuns, Move->IsSprinting());
	AELYRA_SET(bLunges, Move->IsLunging());
	if (!Unit)
	{
		// Hors du combat : une créature qui rentre est entière, un cadavre est à terre.
		const aelyra::Beast* Beast = Realm->beast(Id);
		AELYRA_SET(bAlive, Beast && Beast->life != aelyra::Life::Down);
		AELYRA_SET(Health, bAlive ? HealthMax : 0.f);
		AELYRA_SET(Shield, 0.f);
		AELYRA_SET(Statuses, TArray<FAelyraStatusRow>());
		AELYRA_SET(Casting, FAelyraCast());
		AELYRA_SET(Poise, uint8(0));
		AELYRA_SET(OpenUntil, 0.f);
		AELYRA_SET(bFighting, false);
		if (Before != Health + HealthMax + Shield + (bAlive ? 1.f : 0.f)) OnRep_Vitals();
		return;
	}
	AELYRA_SET(Health, FMath::CeilToFloat(float(Unit->hp)));
	AELYRA_SET(HealthMax, FMath::CeilToFloat(float(Unit->hp_max)));
	AELYRA_SET(Shield, Unit->shield_until > Realm->now() ? FMath::CeilToFloat(float(Unit->shield)) : 0.f);
	AELYRA_SET(bAlive, Unit->alive);
	const double Firm = Unit->stats.poise_max;
	AELYRA_SET(Poise, uint8(Firm > 0 ? FMath::Clamp(FMath::CeilToInt(Unit->poise / Firm * 100), 0, 100) : 0));
	AELYRA_SET(OpenUntil, Firm > 0 && Unit->staggered_until > Realm->now() ? Zone.WorldTime(Unit->staggered_until) : 0.f);
	if (bRefit)
	{
		bRefit = false;
		AELYRA_SET(Kind, AelyraNative::ToName(Unit->stats.key));
		AELYRA_SET(Variant, AelyraNative::ToName(Unit->stats.variant));
		AELYRA_SET(Level, int32(Unit->stats.level));
		TArray<FName> Known;
		// Celles de la voie d'abord : un niveau gagné n'ajoute alors qu'à la fin, et une place envoyée par un client au même instant
		// désigne toujours la même technique.
		for (const bool bInnate : {true, false})
			for (const aelyra::Ability& Ability : Unit->stats.abilities)
				if ((Realm->library.innate.count(Ability.id) != 0) == bInnate) Known.Add(AelyraNative::ToName(Ability.id));
		AELYRA_SET(Abilities, MoveTemp(Known));
	}
	TArray<FAelyraStatusRow> States;
	for (const aelyra::StatusRow& Row : Unit->statuses) if (Row.until > Realm->now()) States.Add({EAelyraStatus(uint8(Row.kind)), Zone.WorldTime(Row.until)});
	AELYRA_SET(Statuses, MoveTemp(States));
	FAelyraCast Now;
	if (Unit->acting && Unit->action.ability) Now = {AelyraNative::ToName(Unit->action.ability->id), Zone.WorldTime(Unit->action.start), Zone.WorldTime(Unit->action.end)};
	if (!Now.Ability.IsNone())
	{
		for (const aelyra::Spot& Mark : Realm->marks(Id)) Now.Marks.Add(AelyraNative::ToVector(Mark));
		if (!Now.Marks.IsEmpty()) Now.Radius = float(Unit->action.ability->radius * AelyraNative::Meter);
		Now.Way = FVector(Unit->action.dx, Unit->action.dy, 0);
	}
	AELYRA_SET(Casting, Now);
	AELYRA_SET(bFighting, Body->kin == aelyra::Kin::Hero ? Realm->fighting(Id) : !Unit->threat.empty());
	if (Body->kin == aelyra::Kin::Hero)
	{
		// L'endurance remonte à chaque pas : un point près suffit à la jauge et évite un envoi vingt fois par seconde.
		AELYRA_SET(Endurance, FMath::FloorToFloat(float(Unit->endurance)));
		AELYRA_SET(EnduranceMax, float(Realm->library.reference.rules.endurance_max));
		AELYRA_SET(Gauge, int32(Unit->gauge));
		AELYRA_SET(GaugeMax, int32(Unit->stats.gauge_max));
		const aelyra::Belt Worn = Realm->belt(Id);
		auto Until = [&](double Time) { return Time > Realm->now() ? Zone.WorldTime(Time) : 0.f; };
		FAelyraBelt Shown;
		Shown.Flask = AelyraNative::ToName(Worn.flask);
		Shown.Remedy = AelyraNative::ToName(Worn.remedy);
		Shown.Flasks = int32(FMath::Min<int64>(Worn.flasks, MAX_int32));
		Shown.Remedies = int32(FMath::Min<int64>(Worn.remedies, MAX_int32));
		Shown.bFlask = Worn.flask_left;
		Shown.bRemedy = Worn.remedy_left;
		Shown.FlaskReady = Until(Worn.flask_ready);
		Shown.RemedyReady = Until(Worn.remedy_ready);
		Shown.Ward = AelyraNative::ToName(Worn.ward);
		Shown.WardUntil = Until(Worn.ward_until);
		AELYRA_SET(Belt, Shown);
		TArray<FAelyraCooldown> Waits;
		for (const auto& Row : Unit->cooldowns) if (Row.second > Realm->now()) Waits.Add({AelyraNative::ToName(Row.first), Zone.WorldTime(Row.second)});
		AELYRA_SET(Cooldowns, MoveTemp(Waits));
	}
	if (Before != Health + HealthMax + Shield + (bAlive ? 1.f : 0.f)) OnRep_Vitals();
}

void UAelyraCombatComponent::Lay(TArray<FAelyraGround>&& Now)
{
	if (Grounds == Now) return;
	AELYRA_SET(Grounds, MoveTemp(Now));
	OnRep_Grounds();
}

bool UAelyraCombatComponent::Depart()
{
	if (Cues.IsEmpty()) return false;
	AELYRA_SET(Health, 0.f);
	AELYRA_SET(Shield, 0.f);
	AELYRA_SET(bAlive, false);
	AELYRA_SET(Statuses, TArray<FAelyraStatusRow>());
	AELYRA_SET(Casting, FAelyraCast());
	Lay({});
	Flush();
	OnRep_Vitals();
	return true;
}

#undef AELYRA_SET

// ---------------------------------------------------------------- demandes

float UAelyraCombatComponent::ServerTime() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* State = World ? World->GetGameState() : nullptr;
	return State ? float(State->GetServerWorldTimeSeconds()) : World ? float(World->GetTimeSeconds()) : 0.f;
}

float UAelyraCombatComponent::CooldownLeft(FName Ability) const
{
	const FAelyraCooldown* Row = Cooldowns.FindByPredicate([Ability](const FAelyraCooldown& C) { return C.Ability == Ability; });
	return Row ? FMath::Max(0.f, Row->Until - ServerTime()) : 0.f;
}

bool UAelyraCombatComponent::HasStatus(EAelyraStatus Status) const
{
	const float Now = ServerTime();
	return Statuses.ContainsByPredicate([&](const FAelyraStatusRow& S) { return S.Kind == Status && S.Until > Now; });
}

FName UAelyraCombatComponent::AbilityAt(int32 Slot) const
{
	const aelyra::Library* Data = FAelyraData::Get();
	if (!Data || Slot < 0) return NAME_None;
	int32 Innate = 0;
	while (Abilities.IsValidIndex(Innate) && Data->innate.count(AelyraNative::ToStd(Abilities[Innate]))) ++Innate;
	const int32 Row = Slot < 8 ? Innate + Slot : Slot - 8;
	return Abilities.IsValidIndex(Row) && (Slot < 8 || Row < Innate) ? Abilities[Row] : FName();
}

bool UAelyraCombatComponent::UseAbility(FName Ability, AActor* Target) { return Ask(Ability, Target, false, FVector::ZeroVector); }
bool UAelyraCombatComponent::UseAbilityAt(FName Ability, FVector Point) { return Ask(Ability, nullptr, true, Point); }

bool UAelyraCombatComponent::Ask(FName Ability, AActor* Target, bool bPoint, const FVector& Point)
{
	// Rien ne part si la réponse est déjà connue. Le serveur vérifie tout de nouveau.
	const int32 Slot = Abilities.Find(Ability);
	if (!bAlive || IsCasting() || Slot == INDEX_NONE || Slot > MAX_uint8 || CooldownLeft(Ability) > .15f) return false;
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < AskReady) return false;
	AskReady = Now + .1;
	if (AAelyraBody* Body = Cast<AAelyraBody>(GetOwner()))
	{
		if (bPoint) Body->GetMovement()->Face(Point, .4f);
		else if (Target && Target != Body) Body->GetMovement()->Face(Target->GetActorLocation(), .4f);
	}
	ServerCast(uint8(Slot), Target, bPoint, Point);
	return true;
}

bool UAelyraCombatComponent::ServerCast_Validate(uint8, AActor*, bool, FVector_NetQuantize10 Point) { return !Point.ContainsNaN(); }

void UAelyraCombatComponent::ServerCast_Implementation(uint8 Slot, AActor* Target, bool bPoint, FVector_NetQuantize10 Point)
{
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	AAelyraBody* Body = Cast<AAelyraBody>(GetOwner());
	if (!Zone || !Body || !Abilities.IsValidIndex(Slot)) return;
	const FName Ability = Abilities[Slot];
	FString Why;
	if (!Zone->UseAbility(Body, Ability, Cast<AAelyraBody>(Target), bPoint ? &Point : nullptr, Why))
	{
		// Une touche tenue insiste pendant toute la recharge, et l'écran montre déjà pourquoi rien ne part.
		if (Why != TEXT("recharge") && Why != TEXT("occupé")) Refuse(Ability, Why);
		return;
	}
	const bool bFar = Target && Target != Body;
	if (bPoint || bFar) Body->GetMovement()->Face(bPoint ? FVector(Point) : Target->GetActorLocation(), .4f);
}

void UAelyraCombatComponent::DrinkPotion()
{
	if (bAlive) ServerDrink(false);
}

void UAelyraCombatComponent::DrinkRemedy()
{
	if (bAlive) ServerDrink(true);
}

void UAelyraCombatComponent::ServerDrink_Implementation(bool bRemedy)
{
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	FString Why;
	if (Zone && !Zone->Drink(Cast<AAelyraBody>(GetOwner()), bRemedy, Why)) Refuse(bRemedy ? TEXT("remedy") : TEXT("potion"), Why);
}

bool UAelyraCombatComponent::CanDodge() const
{
	const aelyra::Library* Data = FAelyraData::Get();
	const AAelyraBody* Body = Cast<AAelyraBody>(GetOwner());
	if (!Data || !Body || !bAlive || Body->GetMovement()->IsLunging() || GetWorld()->GetTimeSeconds() < DodgeReady) return false;
	return Endurance >= Data->reference.rules.dodge_cost && CooldownLeft(TEXT("dodge")) <= 0 && !HasStatus(EAelyraStatus::Stun) && !HasStatus(EAelyraStatus::Root);
}

bool UAelyraCombatComponent::Dodge(FVector Direction)
{
	AAelyraBody* Body = Cast<AAelyraBody>(GetOwner());
	if (!Body || !Body->IsLocallyControlled() || !CanDodge()) return false;
	// La recharge locale couvre l'aller-retour, le temps que la vraie arrive ; un dixième de seconde absorbe le pas du serveur.
	DodgeReady = GetWorld()->GetTimeSeconds() + FAelyraData::Get()->reference.rules.dodge_cooldown + .1;
	Body->GetMovement()->WantDodge(Direction);
	return true;
}

// ---------------------------------------------------------------- faits à montrer

void UAelyraCombatComponent::Refuse(FName What, const FString& Why) { ClientRefused(What, Why); }
void UAelyraCombatComponent::ClientRefused_Implementation(FName What, const FString& Why) { OnRefused.Broadcast(What, Why); }

// Un seul envoi par corps et par image, quel que soit le nombre de coups reçus.
void UAelyraCombatComponent::Flush()
{
	if (Cues.IsEmpty()) return;
	MulticastCues(Cues);
	Cues.Reset();
}

void UAelyraCombatComponent::MulticastCues_Implementation(const TArray<FAelyraCue>& Batch)
{
	AAelyraBody* Body = Cast<AAelyraBody>(GetOwner());
	for (const FAelyraCue& Cue : Batch)
	{
		if (Body) Body->Show(Cue);
		OnCue.Broadcast(Cue);
	}
}

void UAelyraCombatComponent::OnRep_Vitals() { OnVitals.Broadcast(); }
void UAelyraCombatComponent::OnRep_Grounds() { OnGrounds.Broadcast(); }
