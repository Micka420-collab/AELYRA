#include "AelyraCombatComponent.h"

#include "AelyraBody.h"
#include "AelyraData.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Net/Core/PushModel/PushModel.h"
#include "Net/UnrealNetwork.h"

THIRD_PARTY_INCLUDES_START
#include "zone/beats.h"
THIRD_PARTY_INCLUDES_END

DEFINE_LOG_CATEGORY(LogAelyra);

static_assert(uint8(EAelyraStatus::Slow) == uint8(aelyra::St::Slow) && uint8(EAelyraStatus::Guard) == uint8(aelyra::St::Guard) && uint8(EAelyraStatus::Taunt) == uint8(aelyra::St::Taunt)
	&& uint8(EAelyraStatus::Empower) == uint8(aelyra::St::Empower) && uint8(EAelyraStatus::None) == uint8(aelyra::St::None), "EAelyraStatus doit suivre l'ordre de aelyra::St");
static_assert(uint8(EAelyraBeat::Ready) == uint8(aelyra::Beat::Ready) && uint8(EAelyraBeat::Strike) == uint8(aelyra::Beat::Strike) && uint8(EAelyraBeat::Done) == uint8(aelyra::Beat::Done)
	&& uint8(EAelyraBeat::Broken) == uint8(aelyra::Beat::Broken), "EAelyraBeat doit suivre l'ordre de aelyra::Beat");
static_assert(uint8(EAelyraShape::Self) == uint8(aelyra::Shape::Self) && uint8(EAelyraShape::Everyone) == uint8(aelyra::Shape::Everyone) && uint8(EAelyraShape::Line) == uint8(aelyra::Shape::Line)
	&& uint8(EAelyraShape::Around) == uint8(aelyra::Shape::Around) && uint8(EAelyraShape::CircleEach) == uint8(aelyra::Shape::CircleEach), "EAelyraShape doit suivre l'ordre de aelyra::Shape");

namespace
{
	// Ce que couvre un geste. Une technique et un geste de la zone le décrivent avec les mêmes noms.
	template <class T> void Cover(FAelyraGesture& Out, const T& Of, double Radius)
	{
		Out.Shape = EAelyraShape(uint8(Of.shape));
		Out.Range = float(Of.range * AelyraNative::Meter);
		Out.Radius = float(Radius * AelyraNative::Meter);
		Out.Width = float(Of.width * AelyraNative::Meter);
		Out.HalfAngle = Out.Shape == EAelyraShape::Cone ? float(FMath::RadiansToDegrees(FMath::Acos(Of.cos_half))) : 0.f;
	}

	// Un écran ou un effet peut agir en retour : on lui montre des copies, et la suite déjà décidée va au bout.
	void Say(const FAelyraGestureSignature& To, const aelyra::Beats::List& List, const FAelyraGesture& Before, const FAelyraGesture Now)
	{
		for (const aelyra::Beats::Show& Show : List) To.Broadcast(Show.before ? Before : Now, EAelyraBeat(uint8(Show.beat)));
	}
}

UAelyraCombatComponent::UAelyraCombatComponent() : Beats(MakePimpl<aelyra::Beats>())
{
	// Seulement tant qu'un geste deviné attend sa réponse.
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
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
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, bReturning, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Statuses, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Casting, All);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Told, All);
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
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraCombatComponent, Riposte, Mine);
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
	Act(Zone);
	const aelyra::Beast* Beast = Unit ? nullptr : Realm->beast(Id);
	AELYRA_SET(bReturning, Beast && Beast->life == aelyra::Life::Returning);
	if (!Unit)
	{
		// Hors du combat : une créature qui rentre est entière, un cadavre est à terre.
		AELYRA_SET(bAlive, Beast && Beast->life != aelyra::Life::Down);
		AELYRA_SET(Health, bAlive ? HealthMax : 0.f);
		AELYRA_SET(Shield, 0.f);
		Wear({});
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
		const FName Was = Kind;
		AELYRA_SET(Kind, AelyraNative::ToName(Unit->stats.key));
		if (Kind != Was) OnRep_Kind();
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
	Wear(MoveTemp(States));
	FAelyraCast Now;
	if (Unit->acting && Unit->action.ability) Now = {AelyraNative::ToName(Unit->action.ability->id), Zone.WorldTime(Unit->action.start), Zone.WorldTime(Unit->action.end)};
	if (!Now.Ability.IsNone())
	{
		for (const aelyra::Spot& Mark : Realm->marks(Id)) Now.Marks.Add(AelyraNative::ToVector(Mark));
		if (!Now.Marks.IsEmpty()) Now.Radius = float(aelyra::spread(*Unit->action.ability) * AelyraNative::Meter);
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
		AELYRA_SET(Riposte, Until(Unit->guarded_at + Realm->library.reference.rules.guard_recent));
	}
	if (Before != Health + HealthMax + Shield + (bAlive ? 1.f : 0.f)) OnRep_Vitals();
}

// Le geste part au réseau dès qu'il change de temps : un coup annoncé un dixième de seconde plus tard ne se pare plus.
void UAelyraCombatComponent::Act(const UAelyraRealmSubsystem& Zone)
{
	const aelyra::Realm* Realm = Zone.GetRealm();
	const aelyra::Body* Body = Realm ? Realm->body(Id) : nullptr;
	if (!Body || !Body->gesture.serial) return;
	const aelyra::Gesture& Real = Body->gesture;
	FAelyraGesture Now = Told;
	const bool bFresh = Now.Serial != int32(Real.serial);
	const bool bNews = bFresh || Now.Beat != EAelyraBeat(uint8(Real.beat));
	Now.Serial = int32(Real.serial);
	Now.Beat = EAelyraBeat(uint8(Real.beat));
	Now.Strike = Zone.WorldTime(Real.strike);
	Now.End = Zone.WorldTime(Real.end);
	Now.Touched = uint8(FMath::Min(Real.touched, 255));
	if (bFresh)
	{
		Now.Ability = AelyraNative::ToName(Real.ability);
		Now.Mutation = AelyraNative::ToName(Real.mutation);
		Now.Rank = uint8(Real.rank);
		Now.Start = Zone.WorldTime(Real.start);
		Now.Way = FVector(Real.dx, Real.dy, 0);
		Now.Goal = Real.target ? Zone.Find(Real.target) : nullptr;
		Now.bPlaced = Real.placed;
		Now.At = Real.placed ? AelyraNative::ToVector(Real.at) : FVector::ZeroVector;
		Now.bTurned = Real.turned;
		Now.bChained = Real.chained;
		Now.bAfter = Real.after;
		Cover(Now, Real, Real.radius);
	}
	if (Told == Now) return;
	AELYRA_SET(Told, Now);
	if (bNews) GetOwner()->ForceNetUpdate();
	OnRep_Told();
}

void UAelyraCombatComponent::Wear(TArray<FAelyraStatusRow>&& Now)
{
	if (Statuses == Now) return;
	Swap(Statuses, Now);
	MARK_PROPERTY_DIRTY_FROM_NAME(UAelyraCombatComponent, Statuses, this);
	OnRep_Statuses(Now);
}

void UAelyraCombatComponent::Lay(TArray<FAelyraGround>&& Now)
{
	if (Grounds == Now) return;
	Swap(Grounds, Now);
	MARK_PROPERTY_DIRTY_FROM_NAME(UAelyraCombatComponent, Grounds, this);
	OnRep_Grounds(Now);
}

bool UAelyraCombatComponent::Depart()
{
	if (Cues.IsEmpty()) return false;
	AELYRA_SET(Health, 0.f);
	AELYRA_SET(Shield, 0.f);
	AELYRA_SET(bAlive, false);
	Wear({});
	AELYRA_SET(Casting, FAelyraCast());
	if (FAelyraGesture Last = Told; Last.Beat == EAelyraBeat::Ready || Last.Beat == EAelyraBeat::Strike)
	{
		Last.Beat = Last.Beat == EAelyraBeat::Ready ? EAelyraBeat::Broken : EAelyraBeat::Done;
		AELYRA_SET(Told, Last);
		OnRep_Told();
	}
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

float UAelyraCombatComponent::Ping() const
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	const APlayerState* State = Pawn && GetOwnerRole() == ROLE_AutonomousProxy ? Pawn->GetPlayerState() : nullptr;
	return State ? FMath::Clamp(State->GetPingInMilliseconds() / 1000, 0.f, .4f) : 0.f;
}

const UAelyraProfileComponent* UAelyraCombatComponent::Profile() const
{
	const APawn* Pawn = Cast<APawn>(GetOwner());
	const AController* Mind = Pawn ? Pawn->GetController() : nullptr;
	return Mind ? Mind->FindComponentByClass<UAelyraProfileComponent>() : nullptr;
}

float UAelyraCombatComponent::BusyLeft() const
{
	float Free = IsCasting() ? Casting.End : 0.f;
	if (Gesture.Beat == EAelyraBeat::Ready || Gesture.Beat == EAelyraBeat::Strike) Free = FMath::Max(Free, Gesture.End);
	const AAelyraBody* Body = Cast<AAelyraBody>(GetOwner());
	return FMath::Max3(0.f, Free > 0 ? Free - ServerTime() : 0.f, Body ? Body->GetMovement()->GetLungeLeft() : 0.f);
}

bool UAelyraCombatComponent::CanUse(const aelyra::Ability& Ability, float Early) const
{
	if (!bAlive || BusyLeft() > Early || CooldownLeft(AelyraNative::ToName(Ability.id)) > Early || Endurance < Ability.cost || Gauge < Ability.gauge_cost) return false;
	if (HasStatus(EAelyraStatus::Stun) || (Ability.needs_guard && Riposte <= ServerTime())) return false;
	if (!HasStatus(EAelyraStatus::Root)) return true;
	for (const aelyra::Effect& Effect : Ability.effects) if (Effect.type == aelyra::Fx::Dash || Effect.type == aelyra::Fx::Leap) return false;
	return true;
}

bool UAelyraCombatComponent::UseAbility(FName Ability, AActor* Target) { return Ask(Ability, Target, false, FVector::ZeroVector); }
bool UAelyraCombatComponent::UseAbilityAt(FName Ability, FVector Point) { return Ask(Ability, nullptr, true, Point); }

bool UAelyraCombatComponent::Ask(FName Ability, AActor* Target, bool bPoint, const FVector& Point)
{
	// Rien ne part si la réponse est déjà connue. Le serveur vérifie tout de nouveau, et garde un instant une touche pressée un peu tôt.
	const aelyra::Library* Data = FAelyraData::Get();
	const int32 Slot = Abilities.Find(Ability);
	if (!Data || !bAlive || Slot == INDEX_NONE || Slot > MAX_uint8 || FMath::Max(BusyLeft(), CooldownLeft(Ability)) > Data->rules.buffer) return false;
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < AskReady) return false;
	AskReady = Now + .1;
	if (GetOwnerRole() == ROLE_AutonomousProxy)
		if (const UAelyraProfileComponent* Mine = Profile())
			if (const aelyra::Ability* Known = Mine->Known(Ability)) Guess(*Known, Target, bPoint, Point);
	ServerCast(uint8(Slot), Target, bPoint, Point);
	return true;
}

// Chez un joueur distant, le corps se prépare dès l'appui ; le coup, lui, attend toujours que le serveur le dise. On ne devine que ce
// qui a toutes les chances de partir : annoncer puis reprendre se voit plus qu'un petit retard.
void UAelyraCombatComponent::Guess(const aelyra::Ability& Ability, AActor* Target, bool bPoint, const FVector& Point)
{
	const float Trip = Ping(), Now = ServerTime();
	AActor* Me = GetOwner();
	AActor* Goal = Target == Me ? nullptr : Target;
	if (!CanUse(Ability, Trip) || Ability.needs_echo) return;  // le serveur seul sait quels échos répondent à qui
	const FVector Here = Me->GetActorLocation(), To = bPoint ? Point : Goal ? Goal->GetActorLocation() : Here;
	const AAelyraBody* Foe = Cast<AAelyraBody>(Goal);
	if (Ability.shape == aelyra::Shape::Target && !Foe) return;
	if (Foe && (Ability.shape == aelyra::Shape::Target || Ability.shape == aelyra::Shape::Ally || (Ability.shape == aelyra::Shape::Circle && !bPoint)))
		if (FVector::Dist2D(Here, To) - Foe->GetSimpleCollisionRadius() > Ability.range * AelyraNative::Meter) return;
	const aelyra::Beats::List List = Beats->guess(Now);
	if (!Beats->guessing()) return;
	const FAelyraGesture Before = Gesture;
	FAelyraGesture Soon;
	Soon.bPredicted = true;
	Soon.Beat = EAelyraBeat::Ready;
	Soon.Ability = AelyraNative::ToName(Ability.id);
	if (const UAelyraProfileComponent* Mine = Profile())
		if (const FAelyraRank* Row = Mine->Ranks.FindByPredicate([&Soon](const FAelyraRank& R) { return R.Ability == Soon.Ability; }))
		{
			Soon.Rank = uint8(Row->Rank);
			Soon.Mutation = Row->Mutation;
		}
	// La demande voyage, puis la réponse : le coup se verra ici un aller-retour après sa durée. L'élan du geste couvre ce temps.
	Soon.Start = Now;
	Soon.Strike = Now + Trip + float(aelyra::windup(Ability));
	Soon.End = FMath::Max(Soon.Strike, Now + Trip + float(Ability.cast + Ability.recover));
	Soon.Goal = Goal;
	Soon.bTurned = bPoint || Goal;
	const FVector Way = (To - Here).GetSafeNormal2D();
	Soon.Way = Way.IsZero() ? Me->GetActorForwardVector().GetSafeNormal2D() : Way;
	Soon.bPlaced = Ability.shape == aelyra::Shape::Circle;
	if (Soon.bPlaced) Soon.At = Foe && !bPoint ? Foe->Feet() : To;
	Cover(Soon, Ability, aelyra::spread(Ability));
	Gesture = Soon;
	SetComponentTickEnabled(true);
	Say(OnGesture, List, Before, Soon);
}

void UAelyraCombatComponent::DropGuess()
{
	const aelyra::Beats::List List = Beats->drop();
	if (!List.n) return;
	Gesture.Beat = EAelyraBeat::Broken;
	Gesture.End = ServerTime();
	const FAelyraGesture Dropped = Gesture;
	Say(OnGesture, List, Dropped, Dropped);
}

void UAelyraCombatComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	// Ni geste ni refus : la demande ou sa réponse s'est perdue.
	if (Beats->late(ServerTime(), Ping() + .25)) DropGuess();
	if (!Beats->guessing()) SetComponentTickEnabled(false);
}

bool UAelyraCombatComponent::ServerCast_Validate(uint8, AActor*, bool, FVector_NetQuantize10 Point) { return !Point.ContainsNaN(); }

void UAelyraCombatComponent::ServerCast_Implementation(uint8 Slot, AActor* Target, bool bPoint, FVector_NetQuantize10 Point)
{
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	AAelyraBody* Body = Cast<AAelyraBody>(GetOwner());
	if (!Zone || !Body || !Abilities.IsValidIndex(Slot)) return;
	const FName Ability = Abilities[Slot];
	FString Why;
	if (Zone->UseAbility(Body, Ability, Cast<AAelyraBody>(Target), bPoint ? &Point : nullptr, Why)) Act(*Zone);
	else Refuse(Ability, Why);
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

// « recharge » et « occupé » partent sans leur raison : l'écran la montre déjà, et seul le geste deviné a besoin de le savoir.
void UAelyraCombatComponent::Refuse(FName What, const FString& Why) { ClientRefused(What, Why == TEXT("recharge") || Why == TEXT("occupé") ? FString() : Why); }

void UAelyraCombatComponent::ClientRefused_Implementation(FName What, const FString& Why)
{
	if (Beats->guessing() && Gesture.Ability == What) DropGuess();
	if (!Why.IsEmpty()) OnRefused.Broadcast(What, Why);
}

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

void UAelyraCombatComponent::OnRep_Vitals()
{
	if (!bAlive) DropGuess();
	OnVitals.Broadcast();
}

void UAelyraCombatComponent::OnRep_Kind() { OnKind.Broadcast(); }

void UAelyraCombatComponent::OnRep_Told()
{
	const bool bSame = Gesture.bPredicted && Told.Ability == Gesture.Ability;
	const aelyra::Beats::List List = Beats->receive({uint32(Told.Serial), aelyra::Beat(uint8(Told.Beat)), Told.Strike, Told.bAfter}, bSame, ServerTime());
	const FAelyraGesture Before = Gesture;
	if (!Beats->guessing()) Gesture = Told;  // la fin d'un geste précédent n'efface pas celui qu'on a devancé
	Say(OnGesture, List, Before, Gesture);
}

void UAelyraCombatComponent::OnRep_Statuses(const TArray<FAelyraStatusRow>& Before)
{
	if (!OnState.IsBound()) return;
	constexpr int32 Kinds = int32(EAelyraStatus::None);
	float Was[Kinds] = {}, Is[Kinds] = {};
	for (const FAelyraStatusRow& Row : Before) if (int32(Row.Kind) < Kinds) Was[int32(Row.Kind)] = FMath::Max(Was[int32(Row.Kind)], Row.Until);
	for (const FAelyraStatusRow& Row : Statuses) if (int32(Row.Kind) < Kinds) Is[int32(Row.Kind)] = FMath::Max(Is[int32(Row.Kind)], Row.Until);
	for (int32 Kind = 0; Kind < Kinds; ++Kind)
	{
		if (Is[Kind] > 0 ? Is[Kind] > Was[Kind] + .05f : Was[Kind] > 0) OnState.Broadcast(EAelyraStatus(uint8(Kind)), Is[Kind] > 0, Is[Kind]);
	}
}

void UAelyraCombatComponent::OnRep_Grounds(const TArray<FAelyraGround>& Before)
{
	OnGrounds.Broadcast();
	if (!OnGround.IsBound()) return;
	// Copies : un effet peut agir en retour. Deux sols en tout point pareils comptent pour deux.
	TArray<FAelyraGround> Gone = Before, New;
	for (const FAelyraGround& Ground : Grounds) if (!Gone.RemoveSingle(Ground)) New.Add(Ground);
	for (const FAelyraGround& Ground : Gone) OnGround.Broadcast(Ground, false);
	for (const FAelyraGround& Ground : New) OnGround.Broadcast(Ground, true);
}
