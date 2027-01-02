#include "AelyraProfileComponent.h"

#include "AelyraBody.h"
#include "AelyraBundleProp.h"
#include "AelyraCombatComponent.h"
#include "AelyraData.h"
#include "AelyraGameMode.h"
#include "AelyraInteractableComponent.h"
#include "AelyraNative.h"
#include "AelyraRealmSubsystem.h"
#include "AelyraSettings.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Net/Core/PushModel/PushModel.h"
#include "Net/UnrealNetwork.h"

THIRD_PARTY_INCLUDES_START
#include "aim/aim.h"
#include "combat/talents.h"
THIRD_PARTY_INCLUDES_END

using namespace AelyraNative;

UAelyraProfileComponent::UAelyraProfileComponent()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetIsReplicatedByDefault(true);
}

void UAelyraProfileComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	FDoRepLifetimeParams Mine;
	Mine.bIsPushBased = true;
	Mine.Condition = COND_OwnerOnly;
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Gold, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Account, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Bag, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Vault, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Worn, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Ranks, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Trees, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Class, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Voie, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Lean, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Level, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Points, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, PointsNext, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Flags, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Done, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Active, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Taken, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Remains, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Bundles, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, KnotUntil, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Risk, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Week, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Outcomes, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Trades, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Work, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, WorksLeft, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, With, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Subjects, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, Revision, Mine);
	DOREPLIFETIME_WITH_PARAMS_FAST(UAelyraProfileComponent, bChoosing, Mine);
}

#define AELYRA_SET(Name, Value) \
	do { auto NewValue = (Value); if (!(Name == NewValue)) { Name = MoveTemp(NewValue); MARK_PROPERTY_DIRTY_FROM_NAME(UAelyraProfileComponent, Name, this); } } while (0)

namespace
{
	TArray<FAelyraStack> Stacks(const std::map<std::string, int64_t>& Content)
	{
		TArray<FAelyraStack> Out;
		for (const auto& Row : Content) if (Row.second > 0) Out.Add({ToName(Row.first), int64(Row.second)});
		return Out;
	}

	template <class T> TArray<FName> Names(const T& Words)
	{
		TArray<FName> Out;
		for (const std::string& Word : Words) Out.Add(ToName(Word));
		return Out;
	}

	FText ToText(const std::string& S) { return FText::FromString(ToString(S)); }
}

AAelyraBody* UAelyraProfileComponent::GetBody() const
{
	const APlayerController* Controller = Cast<APlayerController>(GetOwner());
	return Controller ? Cast<AAelyraBody>(Controller->GetPawn()) : nullptr;
}

bool UAelyraProfileComponent::IsLocal() const
{
	const APlayerController* Controller = Cast<APlayerController>(GetOwner());
	return Controller && Controller->IsLocalController();
}

void UAelyraProfileComponent::Attach(AAelyraBody*) { Seen = 0, Glance = 0; }

// Un baluchon est à tout le monde ou à une seule personne, et le danger dépend de l'endroit : une fois par seconde suffit.
void UAelyraProfileComponent::Survey(const UAelyraRealmSubsystem& Zone, const aelyra::Hero& Hero)
{
	constexpr double Sight = 80;                              // mètres : au-delà, celui d'un autre ne se voit pas
	const aelyra::Realm& Realm = *Zone.GetRealm();
	const aelyra::Spot& Here = Realm.body(Hero.id)->at;
	TArray<FAelyraBundle> Found;
	for (const auto& Row : Realm.bundles())
	{
		const aelyra::Bundle& Left = Row.second;
		const bool bMine = Left.owner == Hero.record->key;
		if (!Realm.unties(Hero.id, Left) || (!bMine && FVector2D(Left.at.x - Here.x, Left.at.y - Here.y).Size() > Sight)) continue;
		FAelyraBundle& One = Found.AddDefaulted_GetRef();
		One.Id = Row.first;
		One.At = ToVector(Left.at);
		One.Until = Zone.WorldTime(Left.until);
		One.bMine = bMine;
		One.bOthers = Left.others;
	}
	if (!(Bundles == Found))
	{
		AELYRA_SET(Bundles, MoveTemp(Found));
		if (IsLocal()) OnRep_Bundles();
	}
	const aelyra::Risk Stake = Realm.risk(Hero.id);
	FAelyraRisk Shown;
	Shown.bLoses = Stake.loses;
	Shown.bOthers = Stake.others;
	Shown.bYoung = Stake.young;
	Shown.bSeal = Stake.loses && Stake.seals > 0;
	Shown.Keep = float(Stake.keep);
	AELYRA_SET(Risk, Shown);
}

void UAelyraProfileComponent::Mirror(const UAelyraRealmSubsystem& Zone)
{
	const aelyra::Realm& Realm = *Zone.GetRealm();
	const AAelyraBody* Body = GetBody();
	const aelyra::Hero* Hero = Body ? Realm.hero(Body->GetCombat()->Id) : nullptr;
	if (!Hero) return;
	const aelyra::Record& Record = *Hero->record;
	const int32 Rested = Realm.library.crafts.left(Record.craft, Realm.today());
	const bool bFresh = Seen != Record.revision || WorksLeft != Rested;
	if (bFresh)
	{
		Seen = Record.revision;
		AELYRA_SET(Gold, int64(Realm.ledger.gold(Record.bag())));
		AELYRA_SET(Account, int64(Realm.ledger.gold(Record.account())));
		AELYRA_SET(Bag, Stacks(Realm.ledger.content(Record.bag())));
		AELYRA_SET(Vault, Stacks(Realm.ledger.content(Record.vault())));
		TArray<FAelyraWorn> Pieces;
		for (const auto& Row : Realm.ledger.content(Record.worn())) Pieces.Add({ToName(Realm.library.slots.at(Row.first)), ToName(Row.first)});
		AELYRA_SET(Worn, MoveTemp(Pieces));
		TArray<FAelyraRank> Known;
		if (const auto Row = Record.ranks.find(Record.class_id); Row != Record.ranks.end())
			for (const auto& Rank : Row->second) Known.Add({ToName(Rank.first), Rank.second, NAME_None});
		if (const auto Row = Record.mutations.find(Record.class_id); Row != Record.mutations.end())
			for (const auto& Mutation : Row->second)
			{
				const FName Ability = ToName(Mutation.first);
				FAelyraRank* Rank = Known.FindByPredicate([Ability](const FAelyraRank& R) { return R.Ability == Ability; });
				if (Rank) Rank->Mutation = ToName(Mutation.second);
			}
		AELYRA_SET(Ranks, MoveTemp(Known));
		TArray<FAelyraTree> Sewn;
		for (const auto& Row : Record.talents)
			if (!Row.second.empty()) Sewn.Add({ToName(Row.first), ToString(Row.second)});
		AELYRA_SET(Trees, MoveTemp(Sewn));
		AELYRA_SET(Class, ToName(Record.class_id));
		AELYRA_SET(Voie, ToName(Record.story.voie));
		AELYRA_SET(Lean, ToName(Record.story.lean));
		AELYRA_SET(Level, int32(Record.level));
		const aelyra::GrowthBook& Growth = Realm.library.growth;
		const bool bLast = Record.level >= Growth.cap();
		const int64 From = Growth.needed(Record.level);
		AELYRA_SET(Points, bLast ? 0 : int32(Growth.held(Record.growth, Record.level) - From));
		AELYRA_SET(PointsNext, bLast ? 0 : int32(Growth.needed(Record.level + 1) - From));
		AELYRA_SET(Flags, Names(Record.story.flags));
		AELYRA_SET(Done, Names(Record.story.done));
		AELYRA_SET(Taken, Names(Record.taken));
		TArray<FAelyraActiveQuest> Quests;
		for (const auto& Row : Record.story.active) Quests.Add({ToName(Row.first), ToName(Row.second.step), int32(Row.second.count)});
		AELYRA_SET(Active, MoveTemp(Quests));
		TArray<FAelyraRemains> Left;
		for (const auto& Row : Realm.remains())
		{
			if (!Row.second.shares.count(Record.key)) continue;
			const aelyra::Beast* Beast = Realm.beast(Row.first);
			FAelyraRemains& One = Left.AddDefaulted_GetRef();
			One.Id = Row.first;
			One.At = ToVector(Row.second.at);
			One.Creature = Beast ? ToName(Beast->creature) : NAME_None;
		}
		AELYRA_SET(Remains, MoveTemp(Left));
		AELYRA_SET(Week, int32(Realm.world.week));
		TArray<FAelyraOutcome> Decided;
		for (const auto& Row : Realm.world.outcomes) Decided.Add({ToName(Row.first), ToName(Row.second)});
		AELYRA_SET(Outcomes, MoveTemp(Decided));
		TArray<FAelyraTrade> Hands;
		for (const auto& Row : Realm.library.crafts.trades())
		{
			const auto Made = Record.craft.made.find(Row.first), Fame = Record.craft.fame.find(Row.first);
			FAelyraTrade& One = Hands.AddDefaulted_GetRef();
			One.Trade = ToName(Row.first);
			One.Level = aelyra::CraftBook::skill(Record.craft, Row.first);
			if (Made != Record.craft.made.end()) One.Made = int64(Made->second);
			if (Fame != Record.craft.fame.end()) One.Masters = int64(Fame->second);
		}
		AELYRA_SET(Trades, MoveTemp(Hands));
		const aelyra::Work& Open = Record.craft.work;
		FAelyraWork Table;
		Table.Recipe = ToName(Open.recipe);
		Table.Count = int64(Open.count);
		Table.Need = Open.need;
		Table.Hold = Open.hold;
		Table.Form = Open.form;
		Table.Care = Open.care;
		Table.Mood = ToName(Open.mood);
		Table.Next = ToName(Open.next);
		Table.Last = ToName(Open.last);
		Table.bSigned = Open.sign;
		AELYRA_SET(Work, MoveTemp(Table));
		AELYRA_SET(WorksLeft, Rested);
		AELYRA_SET(Revision, int32(Record.revision));
		if (IsLocal()) OnRep_Revision();
	}
	if (bFresh || Realm.now() >= Glance)
	{
		Glance = Realm.now() + 1;
		Survey(Zone, *Hero);
	}
	AELYRA_SET(KnotUntil, Hero->knot ? Zone.WorldTime(Hero->knot_until) : 0.f);
	const FName Now = ToName(Hero->with);
	if (Now != With || bFresh)
	{
		const FName Before = With;
		TArray<FAelyraSubject> About;
		if (!Hero->with.empty())
			for (const aelyra::Subject& Subject : Realm.subjects(Hero->id, Hero->with)) About.Add({ToName(Subject.quest), ToName(Subject.step), Subject.completes});
		AELYRA_SET(Subjects, MoveTemp(About));
		AELYRA_SET(With, Now);
		if (IsLocal() && Before != With) OnRep_With(Before);
		else if (IsLocal()) OnRep_Talk();
	}
	if (!Cues.IsEmpty())
	{
		ClientCues(Cues);
		Cues.Reset();
	}
}

// ---------------------------------------------------------------- demandes

void UAelyraProfileComponent::Request(const FString& Verb, const TArray<FString>& Args) { ServerRequest(Verb, Args); }

// Refuse seulement ce qu'aucun client honnête n'envoie ; le reste reçoit une réponse polie du moteur de zone.
bool UAelyraProfileComponent::ServerRequest_Validate(const FString& Verb, const TArray<FString>& Args)
{
	if (Verb.Len() > 32 || Args.Num() > 8) return false;
	for (const FString& Arg : Args) if (Arg.Len() > 128) return false;
	return true;
}

void UAelyraProfileComponent::ServerRequest_Implementation(const FString& Verb, const TArray<FString>& Args)
{
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	if (!Zone) return;
	const FAelyraReply Reply = Zone->Request(GetBody(), Verb, Args);
	ClientReply(Verb, Reply.bOk, Reply.Why, Reply.What);
}

void UAelyraProfileComponent::Enter(FName Founder, FName ChosenVoie, const FString& Name, const TArray<uint8>& Look) { ServerEnter(Founder.ToString(), ChosenVoie.ToString(), Name, Look); }

bool UAelyraProfileComponent::ServerEnter_Validate(const FString& Founder, const FString& ChosenVoie, const FString& Name, const TArray<uint8>& Look)
{
	return Founder.Len() <= 32 && ChosenVoie.Len() <= 32 && Name.Len() <= 128 && Look.Num() <= int32(aelyra::kLookBytes);
}

void UAelyraProfileComponent::ServerEnter_Implementation(const FString& Founder, const FString& ChosenVoie, const FString& Name, const TArray<uint8>& Look)
{
	AAelyraGameMode* Game = GetWorld()->GetAuthGameMode<AAelyraGameMode>();
	FString Why;
	FName What;
	// Un mot inconnu reste un texte : en faire un FName remplirait pour toujours la mémoire du serveur.
	const FName Body(*Founder, FNAME_Find), Path(*ChosenVoie, FNAME_Find);
	const bool bOk = Game && Game->Admit(Cast<APlayerController>(GetOwner()), Body, Path, Name, Look, Why, What);
	Answer(TEXT("enter"), bOk, Why, What);
}

void UAelyraProfileComponent::SetChoosing(bool bNow)
{
	if (bChoosing == bNow) return;
	AELYRA_SET(bChoosing, bool(bNow));
	if (IsLocal()) OnRep_Revision();
}

#undef AELYRA_SET

// Un baluchon se voit chez qui peut le dénouer, et chez personne d'autre : pas un objet de plus à faire voyager.
void UAelyraProfileComponent::OnRep_Bundles()
{
	if (!IsLocal()) return;
	for (auto It = Tied.CreateIterator(); It; ++It)
	{
		const uint32 Id = It->Key;
		if (Bundles.ContainsByPredicate([Id](const FAelyraBundle& Row) { return Row.Id == Id; })) continue;
		if (AActor* Gone = It->Value.Get()) Gone->Destroy();
		It.RemoveCurrent();
	}
	for (const FAelyraBundle& Row : Bundles)
	{
		if (Tied.Contains(Row.Id)) continue;
		UClass* Chosen = GetDefault<UAelyraSettings>()->Bundle.LoadSynchronous();
		const FTransform At(FRotator(0, (Row.Id * 137) % 360, 0), Row.At);  // jamais deux rangés pareil
		AAelyraBundleProp* Prop = GetWorld()->SpawnActorDeferred<AAelyraBundleProp>(Chosen ? Chosen : AAelyraBundleProp::StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		if (!Prop) continue;
		Prop->Bundle = Row;
		Prop->FinishSpawning(At);
		Tied.Add(Row.Id, Prop);
	}
	OnChanged.Broadcast();
}

void UAelyraProfileComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	for (const auto& Row : Tied) if (AActor* Left = Row.Value.Get()) Left->Destroy();
	Tied.Reset();
	Super::EndPlay(Reason);
}

void UAelyraProfileComponent::ClientReply_Implementation(const FString& Verb, bool bOk, const FString& Why, FName What) { OnReply.Broadcast(Verb, bOk, Why, What); }

void UAelyraProfileComponent::ClientCues_Implementation(const TArray<FAelyraCue>& Batch)
{
	AAelyraBody* Body = GetBody();
	if (!Body) return;
	for (const FAelyraCue& Cue : Batch)
	{
		Body->Show(Cue);
		Body->GetCombat()->OnCue.Broadcast(Cue);
	}
}

void UAelyraProfileComponent::OnRep_Revision() { OnChanged.Broadcast(); }
void UAelyraProfileComponent::OnRep_Talk() { OnTalk.Broadcast(); }

void UAelyraProfileComponent::OnRep_With(FName Before)
{
	// Le couvercle d'un coffre ne se lève que chez celui qui l'ouvre.
	if (const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this))
	{
		if (UAelyraInteractableComponent* Thing = Zone->FindThing(Before)) Thing->Hold(false);
		if (UAelyraInteractableComponent* Thing = Zone->FindThing(With)) Thing->Hold(true);
	}
	OnTalk.Broadcast();
}

// ---------------------------------------------------------------- écrans

aelyra::StoryState UAelyraProfileComponent::State() const
{
	aelyra::StoryState Out;
	Out.voie = ToStd(Voie);
	if (!Lean.IsNone()) Out.lean = ToStd(Lean);  // « none » pour les règles comme pour le moteur
	Out.level = Level;
	for (const FName Flag : Flags) Out.flags.insert(ToStd(Flag));
	for (const FName Quest : Done) Out.done.insert(ToStd(Quest));
	for (const FAelyraActiveQuest& Row : Active) Out.active[ToStd(Row.Quest)] = {ToStd(Row.Step), Row.Count};
	Out.gold = Gold;
	return Out;
}

aelyra::StoryWorld UAelyraProfileComponent::World() const
{
	aelyra::StoryWorld Out;
	Out.week = Week;
	for (const FAelyraOutcome& Row : Outcomes) Out.outcomes[ToStd(Row.Choice)] = ToStd(Row.Outcome);
	return Out;
}

TArray<FAelyraQuestView> UAelyraProfileComponent::Journal() const
{
	TArray<FAelyraQuestView> Out;
	const aelyra::Library* Data = FAelyraData::Get();
	if (!Data || Revision == 0) return Out;
	for (const aelyra::StoryRow& Row : Data->story.journal(State(), World()))
	{
		FAelyraQuestView& View = Out.AddDefaulted_GetRef();
		View.Quest = ToName(Row.quest_id);
		View.Title = ToText(Row.title);
		View.Chapter = ToName(Row.chapter);
		View.Journal = ToName(Row.journal);
		View.Status = EAelyraQuestStatus(uint8(Row.status));
		View.Reason = ToText(Row.reason);
		View.Text = ToText(Row.text);
		for (const std::string& Passed : Row.passed) View.Passed.Add(ToText(Passed));
		View.Objective = ToText(Row.objective);
		View.Count = Row.count;
		View.Total = Row.total;
		View.Zone = ToName(Row.zone);
		View.Npc = ToName(Row.npc);
		View.bRiskNotice = Row.risk_notice;
		View.Rewards = Names(Row.reward_items);
		View.Rewards.Append(Names(Row.bonus_items));
		View.RewardGold = Row.reward_gold;
	}
	return Out;
}

TArray<FAelyraTopic> UAelyraProfileComponent::Talk() const
{
	TArray<FAelyraTopic> Out;
	const aelyra::Library* Data = FAelyraData::Get();
	if (!Data || Subjects.IsEmpty()) return Out;
	const aelyra::StoryState Mine = State();
	const aelyra::StoryWorld Shared = World();
	for (const FAelyraSubject& Subject : Subjects)
	{
		const std::string Id = ToStd(Subject.Quest);
		const aelyra::StoryQuest* Quest = Data->story.quest(Id);
		if (!Quest) continue;
		FAelyraTopic& Topic = Out.AddDefaulted_GetRef();
		Topic.Quest = Subject.Quest;
		Topic.Step = Subject.Step;
		Topic.bCompletes = Subject.bCompletes;
		Topic.Title = ToText(Data->story.fill_tokens(Quest->title));
		if (Subject.Step.IsNone())
		{
			Topic.Objective = ToText(Data->story.summary(Mine, Id, Shared));
			continue;
		}
		if (const aelyra::StoryStep* Step = Data->story.step(Mine, Id)) Topic.Objective = ToText(Data->story.fill_tokens(Step->objective));
		for (const aelyra::StoryLine* Line : Data->story.lines(Mine, Id, Shared))
			Topic.Lines.Add({FAelyraData::NpcName(ToName(Line->speaker)), ToText(Data->story.fill_tokens(Line->text))});
		for (const aelyra::StoryOption* Option : Data->story.options(Mine, Id, Shared))
			Topic.Choices.Add({ToName(Option->id), ToText(Data->story.fill_tokens(Option->label))});
	}
	return Out;
}

aelyra::Build UAelyraProfileComponent::Built() const
{
	aelyra::Build Mine;
	Mine.class_id = ToStd(Class);
	if (const aelyra::Library* Data = FAelyraData::Get())
		if (const auto Row = Data->voies.find(ToStd(Voie)); Row != Data->voies.end()) Mine.voie = Row->second;
	Mine.level = Level;
	for (const FAelyraWorn& Piece : Worn) Mine.gear[ToStd(Piece.Slot)] = ToStd(Piece.Item);
	for (const FAelyraRank& Rank : Ranks)
	{
		Mine.ranks[ToStd(Rank.Ability)] = Rank.Rank;
		if (!Rank.Mutation.IsNone()) Mine.mutations[ToStd(Rank.Ability)] = ToStd(Rank.Mutation);
	}
	Mine.talents = ToStd(Talents());
	return Mine;
}

FString UAelyraProfileComponent::Talents(FName School) const
{
	const FName Wanted = School.IsNone() ? Class : School;
	const FAelyraTree* Tree = Trees.FindByPredicate([Wanted](const FAelyraTree& Row) { return Row.School == Wanted; });
	return Tree ? Tree->Pattern : FString();
}

int32 UAelyraProfileComponent::FreeTalents() const
{
	const aelyra::Library* Data = FAelyraData::Get();
	if (!Data || Revision == 0) return 0;
	int32 Spent = 0;
	for (const TCHAR Letter : Talents()) Spent += Letter - TEXT('0');
	return Data->reference.trame->points(Level) - Spent;
}

FString UAelyraProfileComponent::RefuseTalents(const FString& Pattern) const
{
	const aelyra::Library* Data = FAelyraData::Get();
	const aelyra::Trame::Tree* Tree = Data ? Data->reference.trame->tree(ToStd(Class)) : nullptr;
	std::vector<int> Taken;
	std::string Why;
	if (!Tree) return TEXT("Aucun arbre pour cette école");
	return Data->reference.trame->decode(*Tree, ToStd(Pattern), Taken, Why) && Data->reference.trame->check(*Tree, Level, Taken, Why) ? FString() : ToString(Why);
}

bool UAelyraProfileComponent::Figure() const
{
	const aelyra::Library* Data = FAelyraData::Get();
	if (!Data || Revision == 0) return false;
	if (SkillsRevision == Revision && Skills) return true;
	TSharedPtr<aelyra::Stats> Fresh = MakeShared<aelyra::Stats>();
	std::string Why;
	if (!Data->reference.character(Built(), *Fresh, Why)) return false;
	Skills = Fresh;
	SkillsRevision = Revision;
	return true;
}

const aelyra::Ability* UAelyraProfileComponent::Known(FName Ability) const { return Figure() ? Skills->ability(ToStd(Ability)) : nullptr; }

TArray<FAelyraAbilityView> UAelyraProfileComponent::AbilityViews() const
{
	TArray<FAelyraAbilityView> Out;
	const AAelyraBody* Body = GetBody();
	if (!Body || !Figure()) return Out;
	const UAelyraCombatComponent* Combat = Body->GetCombat();
	for (const aelyra::Ability& Ability : Skills->abilities)
	{
		FAelyraAbilityView& View = Out.AddDefaulted_GetRef();
		View.Id = ToName(Ability.id);
		View.Name = ToText(Ability.name);
		View.Affinity = ToName(Ability.affinity);
		View.Range = float(aelyra::aim::reach(Ability) * Meter);
		View.Cast = float(Ability.cast);
		View.Cooldown = float(Ability.cooldown);
		View.Remaining = Combat->CooldownLeft(View.Id);
		View.Endurance = float(Ability.cost);
		View.Gauge = Ability.gauge_cost;
		View.bAimed = Ability.shape == aelyra::Shape::Circle;
		View.bAlly = Ability.shape == aelyra::Shape::Ally;
		for (const aelyra::Effect& Effect : Ability.effects) View.bRevives |= Effect.type == aelyra::Fx::Revive;
		View.bReady = Combat->CanUse(Ability);
	}
	return Out;
}
