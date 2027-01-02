#include "AelyraRealmSubsystem.h"

#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraData.h"
#include "AelyraFixture.h"
#include "AelyraGameState.h"
#include "AelyraInteractableComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraPresentation.h"
#include "AelyraProfileComponent.h"
#include "AelyraSettings.h"
#include "AelyraTestGround.h"
#include "Components/CapsuleComponent.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/GameNetworkManager.h"
#include "GameFramework/GameStateBase.h"
#include "NavigationSystem.h"
#include "ProfilingDebugging/CpuProfilerTrace.h"
#include "ProfilingDebugging/CsvProfiler.h"

THIRD_PARTY_INCLUDES_START
#include <random>
THIRD_PARTY_INCLUDES_END

CSV_DEFINE_CATEGORY(Aelyra, true);
DECLARE_CYCLE_STAT(TEXT("Zone AELYRA"), STAT_AelyraRealm, STATGROUP_Game);

using namespace AelyraNative;

namespace
{
	// Les rayons partent de la poitrine : une marche ou un trottoir ne cache personne.
	constexpr double ChestHeight = 110;
	// Au-delà, la zone ralentit plutôt que d'enchaîner des pas de rattrapage qui l'enfonceraient davantage.
	constexpr int32 MaxCatchUp = 5;
}

UAelyraRealmSubsystem* UAelyraRealmSubsystem::Get(const UObject* Context)
{
	const UWorld* World = Context ? Context->GetWorld() : nullptr;
	return World ? World->GetSubsystem<UAelyraRealmSubsystem>() : nullptr;
}

bool UAelyraRealmSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const { return WorldType == EWorldType::Game || WorldType == EWorldType::PIE; }
TStatId UAelyraRealmSubsystem::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UAelyraRealmSubsystem, STATGROUP_Tickables); }

void UAelyraRealmSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	const TArray<TWeakObjectPtr<AAelyraCharacter>> Waiting = MoveTemp(Early);
	if (InWorld.GetNetMode() != NM_DedicatedServer) Looks = GetDefault<UAelyraSettings>()->Presentation.LoadSynchronous();
	if (InWorld.GetNetMode() == NM_Client) return;
	Library = FAelyraData::Share();
	if (Library) Open(InWorld);
	for (const TWeakObjectPtr<AAelyraCharacter>& Body : Waiting) if (Body.IsValid()) Body->Enter();
}

bool UAelyraRealmSubsystem::Expect(AAelyraCharacter* Body)
{
	if (Realm || GetWorldRef().HasBegunPlay()) return false;
	Early.AddUnique(Body);
	return true;
}

void UAelyraRealmSubsystem::Open(UWorld& InWorld)
{
	aelyra::Host Host;
	Host.drives = true;
	Host.clear = [this](const aelyra::Spot& From, const aelyra::Spot& To) { return Sees(From, ToVector(To), nullptr); };
	Host.sees = [this](const aelyra::Spot& From, const aelyra::Fixture& To)
	{
		// L'objet visé ne se cache pas lui-même.
		const UAelyraInteractableComponent* Thing = FindThing(ToName(To.key));
		return Sees(From, ToVector({To.x, To.y, To.z}), Thing ? Thing->GetOwner() : nullptr);
	};
	Host.ground = [this](const aelyra::Spot& Near) { return Ground(Near); };
	Host.floor = [this](const aelyra::Spot& Under) { return Floor(Under); };
	// Une carte déclarée dans les réglages dit sa zone ; sinon celle du lieu ou du camp le plus proche.
	Host.zone = [this](const aelyra::Spot& At)
	{
		const AAelyraGameState* State = AAelyraGameState::Get(this);
		const FName Here = State ? State->ZoneAt(ToVector(At)) : NAME_None;
		return Here.IsNone() ? std::string() : ToStd(Here);
	};
	// Hasard du système : personne ne devine un coup critique ni un butin d'après ceux qu'il a déjà vus.
	const TSharedRef<std::random_device> Dice = MakeShared<std::random_device>();
	Host.dice = [Dice] { return uint32((*Dice)()); };
	Realm = MakePimpl<aelyra::Realm>(*Library, uint32((*Dice)()), MoveTemp(Host));
	Realm->epoch = double(FDateTime::UtcNow().ToUnixTimestamp());  // le jour des bourses de chasse
	Offset = InWorld.GetTimeSeconds();

	// Sans ce contrôle, un client modifié qui accélère son horloge marche plus vite que permis. Il est éteint par défaut dans Unreal,
	// et se règle dans le DefaultGame.ini du projet, que ce plugin ne remplace pas.
	// Détecter ne suffit pas : sans le second réglage, Unreal se contente de l'écrire dans son journal.
	const AGameNetworkManager* Clocks = GetDefault<AGameNetworkManager>();
	if (InWorld.GetNetMode() != NM_Standalone && !(Clocks->bMovementTimeDiscrepancyDetection && Clocks->bMovementTimeDiscrepancyResolution))
		UE_LOG(LogAelyra, Warning, TEXT("bMovementTimeDiscrepancyDetection et bMovementTimeDiscrepancyResolution doivent être allumés tous les deux : un client peut accélérer son horloge (voir docs/production/JEU_UNREAL.md)"));

	const UAelyraSettings* Settings = GetDefault<UAelyraSettings>();
	if (!Settings->Place.IsNone())
	{
		if (Settings->bTestGround) InWorld.SpawnActor<AAelyraTestGround>();
		FString Why;
		if (!Settle(Settings->Place, Why)) UE_LOG(LogAelyra, Error, TEXT("Lieu « %s » refusé : %s"), *Settings->Place.ToString(), *Why);
	}
	// Objets posés par la carte avant le démarrage de la zone.
	TArray<TWeakObjectPtr<UAelyraInteractableComponent>> Placed;
	Things.GenerateValueArray(Placed);
	for (const TWeakObjectPtr<UAelyraInteractableComponent>& Thing : Placed) if (Thing.IsValid()) Register(Thing.Get());
}

void UAelyraRealmSubsystem::Deinitialize()
{
	Realm.Reset();
	Library.Reset();
	Super::Deinitialize();
}

// ---------------------------------------------------------------- lieux et objets

void UAelyraRealmSubsystem::Register(UAelyraInteractableComponent* Thing)
{
	const FName Key = Thing->Key;
	if (Key.IsNone()) { UE_LOG(LogAelyra, Error, TEXT("%s : objet sans clé, ignoré"), *GetNameSafe(Thing->GetOwner())); return; }
	if (const TWeakObjectPtr<UAelyraInteractableComponent>* Other = Things.Find(Key); Other && Other->IsValid() && Other->Get() != Thing)
	{
		UE_LOG(LogAelyra, Error, TEXT("Clé « %s » portée par deux objets : %s est ignoré"), *Key.ToString(), *GetNameSafe(Thing->GetOwner()));
		return;
	}
	Things.Add(Key, Thing);
	if (!Realm || Realm->fixtures().count(ToStd(Key))) return;
	std::string Why;
	if (!Realm->add(Thing->Describe(), Why)) UE_LOG(LogAelyra, Error, TEXT("Objet « %s » refusé : %s"), *Key.ToString(), *ToString(Why));
}

UAelyraInteractableComponent* UAelyraRealmSubsystem::FindThing(FName Key) const
{
	const TWeakObjectPtr<UAelyraInteractableComponent>* Row = Things.Find(Key);
	return Row ? Row->Get() : nullptr;
}

void UAelyraRealmSubsystem::Unregister(UAelyraInteractableComponent* Thing)
{
	const TWeakObjectPtr<UAelyraInteractableComponent>* Row = Things.Find(Thing->Key);
	if (!Row || Row->Get() != Thing) return;
	Things.Remove(Thing->Key);
	if (Realm) Realm->remove(ToStd(Thing->Key));
}

bool UAelyraRealmSubsystem::Settle(FName Place, FString& Why)
{
	const aelyra::Place* Row = Library ? Library->place(ToStd(Place)) : nullptr;
	if (!Realm || !Row) { Why = TEXT("lieu inconnu"); return false; }
	std::string Reason;
	for (const aelyra::Fixture& Fixture : Row->fixtures)
	{
		const FTransform At(FRotator(0, Fixture.yaw, 0), ToVector({Fixture.x, Fixture.y, Fixture.z}));
		AAelyraFixture* Actor = GetWorldRef().SpawnActorDeferred<AAelyraFixture>(AAelyraFixture::StaticClass(), At);
		Actor->Thing->Configure(Fixture);
		Actor->FinishSpawning(At);
		if (!Realm->fixtures().count(Fixture.key) && !Realm->add(Fixture, Reason)) { Why = ToString(Reason); return false; }
	}
	for (const aelyra::Camp& Camp : Row->camps) if (!Realm->add(Camp, Reason)) { Why = ToString(Reason); return false; }
	Shrine = ToVector({Row->x, Row->y, Row->z});
	return true;
}

bool UAelyraRealmSubsystem::AddCamp(FName Key, FName Creature, FName Zone, FVector Center, float Radius, int32 Count, float Respawn)
{
	if (!Realm) return false;
	const aelyra::Spot At = ToSpot(Center);
	aelyra::Camp Camp;
	Camp.key = ToStd(Key);
	Camp.creature = ToStd(Creature);
	Camp.zone = ToStd(Zone);
	Camp.x = At.x; Camp.y = At.y; Camp.z = At.z;
	Camp.radius = Radius / Meter;
	Camp.count = Count;
	Camp.respawn = Respawn;
	std::string Why;
	if (Realm->add(Camp, Why)) return true;
	UE_LOG(LogAelyra, Error, TEXT("Camp « %s » refusé : %s"), *Key.ToString(), *ToString(Why));
	return false;
}

// ---------------------------------------------------------------- joueurs

AAelyraBody* UAelyraRealmSubsystem::Find(uint32 Id) const
{
	const TWeakObjectPtr<AAelyraBody>* Row = Bodies.Find(Id);
	return Row ? Row->Get() : nullptr;
}

void UAelyraRealmSubsystem::Teleport(AAelyraBody* Body, const FVector& Feet)
{
	Body->TeleportTo(Feet + FVector(0, 0, Body->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2), Body->GetActorRotation(), false, true);
	Body->GetCharacterMovement()->StopMovementImmediately();
}

bool UAelyraRealmSubsystem::Join(AAelyraBody* Body, const FAelyraSheet& Sheet, UAelyraProfileComponent* Profile, FString& Why)
{
	if (!Realm) { Why = TEXT("Zone fermée : ") + FAelyraData::Error(); return false; }
	TArray<AAelyraBody*> Stale;
	if (AAelyraCharacter* Left = Awaiting(Sheet.Key)) Stale.Add(Left);
	for (const auto& Row : Profiles) if (Row.Value.IsValid() && Row.Value.Get() != Profile && Row.Value->Sheet.Key == Sheet.Key) Stale.Add(Find(Row.Key));
	for (AAelyraBody* Old : Stale)
	{
		if (!Old) continue;
		Leave(Old);
		// Il n'est plus à personne : son joueur ne doit ni le voir rester planté là, ni en redemander un autre.
		if (UAelyraProfileComponent* Theirs = Old->GetController() ? Old->GetController()->FindComponentByClass<UAelyraProfileComponent>() : nullptr) Theirs->Sheet.Key.Reset();
		Old->Destroy();
	}
	if (!GetDefault<UAelyraSettings>()->Place.IsNone()) Teleport(Body, Shrine);
	std::string Reason;
	Realm->shrine = ToSpot(Shrine);
	const aelyra::Id Id = Realm->join({ToStd(Sheet.Key), ToStd(Sheet.Name), ToStd(Sheet.Class), ToStd(Sheet.Voie), Sheet.Level, ToStd(Sheet.Hero),
		std::string(reinterpret_cast<const char*>(Sheet.Look.GetData()), size_t(Sheet.Look.Num()))}, ToSpot(Body->Feet()), true, Reason);
	if (!Id) { Why = ToString(Reason); return false; }
	Body->GetCombat()->SetId(Id);
	Bodies.Add(Id, Body);
	// Parti à terre, un personnage revient là où l'on se relève, pas là où son corps vient d'apparaître.
	if (const FVector Feet = ToVector(Realm->body(Id)->at); FVector::DistSquared(Feet, Body->Feet()) > 100) Teleport(Body, Feet);
	if (Profile)
	{
		Profiles.Add(Id, Profile);
		Profile->Attach(Body);
	}
	return true;
}

void UAelyraRealmSubsystem::Leave(AAelyraBody* Body)
{
	const uint32 Id = Body ? Body->GetCombat()->Id : 0;
	if (!Id || Find(Id) != Body) return;
	if (Realm) Realm->leave(Id);
	Bodies.Remove(Id);
	Profiles.Remove(Id);
	Abandoned.Remove(Id);
	Body->GetCombat()->SetId(0);
	Body->GetMovement()->Forget();
}

bool UAelyraRealmSubsystem::IsAbandoned(const AAelyraBody* Body) const { return Body && Abandoned.Contains(Body->GetCombat()->Id); }

bool UAelyraRealmSubsystem::Abandon(AAelyraCharacter* Body, bool bBack)
{
	const uint32 Id = Body ? Body->GetCombat()->Id : 0;
	const aelyra::Hero* Hero = Realm && Id && Find(Id) == Body ? Realm->hero(Id) : nullptr;
	if (!Hero || !(bBack || Realm->lingers(Id) > 0)) return false;
	Abandoned.Add(Id);
	Profiles.Remove(Id);
	Body->SetAbsent(ToString(Hero->record->name));
	return true;
}

AAelyraCharacter* UAelyraRealmSubsystem::Awaiting(const FString& Key) const
{
	const aelyra::Record* Known = Realm && !Key.IsEmpty() ? Realm->record(ToStd(Key)) : nullptr;
	return Known && Abandoned.Contains(Known->online) ? Cast<AAelyraCharacter>(Find(Known->online)) : nullptr;
}

bool UAelyraRealmSubsystem::Reclaim(AAelyraCharacter* Body, UAelyraProfileComponent* Profile)
{
	const uint32 Id = Body->GetCombat()->Id;
	if (!Profile || !Abandoned.Remove(Id)) return false;
	Body->SetAbsent(FString());
	Body->GetMovement()->Renew();
	Profiles.Add(Id, Profile);
	Profile->Attach(Body);
	return true;
}

// Ceux dont personne n'est revenu prendre les commandes s'en vont au calme, ou dès qu'ils tombent : ce qu'ils portaient reste alors là.
void UAelyraRealmSubsystem::Retire()
{
	for (const uint32 Id : Abandoned.Array())
	{
		if (Realm->lingers(Id) > 0) continue;
		AAelyraBody* Body = Find(Id);
		Abandoned.Remove(Id);
		if (!Body) continue;
		Leave(Body);
		Body->Destroy();
	}
}

bool UAelyraRealmSubsystem::Rescue(AAelyraBody* Body)
{
	if (!Body || !Body->GetCombat()->Id || Find(Body->GetCombat()->Id) != Body) return false;
	UE_LOG(LogAelyra, Warning, TEXT("%s est tombé hors du monde en %s : ramené au refuge"), *GetNameSafe(Body), *Body->GetActorLocation().ToCompactString());
	Teleport(Body, Shrine);
	return true;
}

bool UAelyraRealmSubsystem::UseAbility(AAelyraBody* Body, FName Ability, AAelyraBody* Target, const FVector* Point, FString& Why)
{
	if (!Realm || !Body) return false;
	aelyra::Spot At;
	if (Point) At = ToSpot(*Point);
	const aelyra::Reply Reply = Realm->ask(Body->GetCombat()->Id, ToStd(Ability), Target ? Target->GetCombat()->Id : 0, Point ? &At : nullptr);
	Why = ToString(Reply.why);
	return Reply.ok;
}

bool UAelyraRealmSubsystem::Dodge(AAelyraBody* Body, const FVector& Direction)
{
	return Realm && Realm->dodge(Body->GetCombat()->Id, Direction.X, Direction.Y).ok;
}

bool UAelyraRealmSubsystem::Drink(AAelyraBody* Body, bool bRemedy, FString& Why)
{
	const aelyra::Hero* Hero = Realm && Body ? Realm->hero(Body->GetCombat()->Id) : nullptr;
	if (!Hero) return false;
	const std::string Item = bRemedy ? Hero->record->remedy : std::string();
	if (bRemedy && Item.empty())
	{
		Why = TEXT("Aucun remède à ta ceinture");
		return false;
	}
	const aelyra::Reply Reply = Realm->potion(Hero->id, Item);
	Why = ToString(Reply.why);
	return Reply.ok;
}

FAelyraReply UAelyraRealmSubsystem::Request(AAelyraBody* Body, const FString& Verb, const TArray<FString>& Args)
{
	if (!Realm || !Body) return {false, TEXT("Personnage absent"), NAME_None};
	std::vector<std::string> Words;
	for (const FString& Arg : Args) Words.push_back(ToStd(Arg));
	const aelyra::Reply Reply = Realm->request(Body->GetCombat()->Id, ToStd(Verb), Words);
	// Tout de suite : se relever déplace le corps, et le prochain pas doit partir de là.
	if (Reply.ok) Play();
	return {Reply.ok, ToString(Reply.why), ToName(Reply.what)};
}

bool UAelyraRealmSubsystem::Witness(AAelyraBody* Body, FName Quest, FName Step)
{
	return Realm && Body && Realm->witness(Body->GetCombat()->Id, ToStd(Quest), ToStd(Step)).ok;
}

bool UAelyraRealmSubsystem::Raise(AAelyraBody* Body, int32 Level)
{
	const aelyra::Hero* Hero = Realm && Body ? Realm->hero(Body->GetCombat()->Id) : nullptr;
	std::string Why;
	if (Hero && Realm->raise(Hero->record->key, Level, Why)) return true;
	UE_LOG(LogAelyra, Warning, TEXT("%s ne passe pas au niveau %d : %s"), *GetNameSafe(Body), Level, *ToString(Why));
	return false;
}

// ---------------------------------------------------------------- ce que la zone demande au monde

bool UAelyraRealmSubsystem::Sees(const aelyra::Spot& From, const FVector& To, const AActor* Ignored) const
{
	// Les pions laissent passer ce canal : seuls le décor et les portes arrêtent un regard ou un coup.
	FCollisionQueryParams Query(SCENE_QUERY_STAT(AelyraSees), false, Ignored);
	const FVector Up(0, 0, ChestHeight);
	return !GetWorldRef().LineTraceTestByChannel(ToVector(From) + Up, To + Up, ECC_Visibility, Query);
}

bool UAelyraRealmSubsystem::Reaches(const FVector& From, const FVector& To, double Shot) const
{
	const aelyra::Library* Data = FAelyraData::Get();
	return Data && (FVector::Dist(From, To) <= Shot || Data->rules.level((From.Z - To.Z) / Meter, FVector::Dist2D(From, To) / Meter)) && Sees(ToSpot(From), To, nullptr);
}

aelyra::Spot UAelyraRealmSubsystem::Ground(const aelyra::Spot& Near) const
{
	const FVector At = ToVector(Near);
	UWorld* World = GetWorld();
	if (const UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(World))
	{
		FNavLocation Found;
		if (Nav->ProjectPointToNavigation(At, Found, FVector(300, 300, 400))) return ToSpot(Found.Location);
	}
	FHitResult Hit;
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(AelyraGround), false);
	if (World->LineTraceSingleByChannel(Hit, At + FVector(0, 0, 300), At - FVector(0, 0, 2000), ECC_Visibility, Query)) return ToSpot(Hit.ImpactPoint);
	return Near;
}

// Le sol juste sous un point visé. Rien dessous : le point garde sa hauteur, et le rayon de vue dira s'il est permis.
double UAelyraRealmSubsystem::Floor(const aelyra::Spot& Under) const
{
	const FVector At = ToVector(Under);
	FHitResult Hit;
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(AelyraFloor), false);
	return GetWorldRef().LineTraceSingleByChannel(Hit, At + FVector(0, 0, 50), At - FVector(0, 0, 5000), ECC_Visibility, Query) ? Hit.ImpactPoint.Z / Meter : Under.z;
}

// ---------------------------------------------------------------- une image

void UAelyraRealmSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!Realm) return;
	SCOPE_CYCLE_COUNTER(STAT_AelyraRealm);
	TRACE_CPUPROFILER_EVENT_SCOPE(Aelyra_Zone);
	CSV_SCOPED_TIMING_STAT(Aelyra, Zone);
	const double Start = FPlatformTime::Seconds();
	const double Step = 1.0 / Library->reference.rules.tick_hz;
	Accumulator = FMath::Min(Accumulator + DeltaTime, Step * MaxCatchUp);
	if (Accumulator < Step) return;
	Push();
	for (; Accumulator >= Step; Accumulator -= Step) Realm->step();
	Offset = GetWorldRef().GetTimeSeconds() - Accumulator - Realm->now();
	// La nuit du serveur et le ciel des joueurs lisent la même heure, même après un long chargement qui a fait perdre des pas à la zone.
	if (const AAelyraGameState* State = AAelyraGameState::Get(this)) if (const double Utc = State->ServerUtc(); Utc > 0) Realm->epoch = Utc - Accumulator - Realm->now();
	Play();
	if (!Abandoned.IsEmpty()) Retire();
	Mirror();
	LastStepMs = (FPlatformTime::Seconds() - Start) * 1000;
	CSV_CUSTOM_STAT(Aelyra, Corps, int32(Bodies.Num()), ECsvCustomStatOp::Set);
}

void UAelyraRealmSubsystem::Push()
{
	Realm->shrine = ToSpot(Shrine);
	for (auto It = Bodies.CreateIterator(); It; ++It)
	{
		const AAelyraBody* Body = It->Value.Get();
		if (!Body)  // détruit par la carte ou par le moteur : la zone l'oublie aussi
		{
			Realm->leave(It->Key);
			Profiles.Remove(It->Key);
			Abandoned.Remove(It->Key);
			It.RemoveCurrent();
			continue;
		}
		const FVector Way = Body->GetActorForwardVector(), Speed = Body->GetVelocity() / Meter;
		Realm->steer(It->Key, ToSpot(Body->Feet()), Way.X, Way.Y, Speed.X, Speed.Y);
	}
}

AAelyraBody* UAelyraRealmSubsystem::Embody(uint32 Id)
{
	const aelyra::Body* Row = Realm->body(Id);
	const aelyra::Unit* Unit = Realm->unit(Id);
	if (!Row || !Unit) return nullptr;
	const UAelyraSettings* Settings = GetDefault<UAelyraSettings>();
	const TSoftClassPtr<AAelyraCreature>* Chosen = Settings->Creatures.Find(ToName(Unit->stats.key));
	UClass* Class = Chosen ? Chosen->LoadSynchronous() : Settings->DefaultCreature.LoadSynchronous();
	if (!Class) Class = AAelyraCreature::StaticClass();
	const FTransform At(FVector(Row->fx, Row->fy, 0).Rotation(), ToVector(Row->at));
	AAelyraCreature* Actor = GetWorldRef().SpawnActorDeferred<AAelyraCreature>(Class, At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn);
	if (!Actor) return nullptr;
	Actor->SetBuild(float(Unit->stats.radius * Meter), Row->kin == aelyra::Kin::Summon);
	Actor->GetCombat()->SetId(Id);
	Bodies.Add(Id, Actor);
	Actor->GetCombat()->Mirror(*this);
	FTransform Standing = At;
	Standing.AddToTranslation(FVector(0, 0, Actor->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() + 2));
	Actor->FinishSpawning(Standing);
	return Actor;
}

void UAelyraRealmSubsystem::Play()
{
	std::vector<aelyra::Note> Notes;
	Notes.swap(Realm->notes);
	for (const aelyra::Note& Note : Notes) Show(Note);
}

void UAelyraRealmSubsystem::Show(const aelyra::Note& Note)
{
	// « r:12 » désigne des restes, « k:12 » un baluchon. Un nom pour chacun remplirait la table des noms du serveur, qui ne se vide jamais.
	const bool bRemains = Note.what.compare(0, 2, "r:") == 0, bBundle = Note.what.compare(0, 2, "k:") == 0;
	const FName Kind = ToName(Note.kind), What = bRemains ? FName(TEXT("remains")) : bBundle ? FName(TEXT("bundle")) : ToName(Note.what);
	if (Note.kind == "appear") { Embody(Note.who); return; }
	AAelyraBody* Body = Find(Note.who);
	if (Note.kind == "vanish")
	{
		Bodies.Remove(Note.who);
		AAelyraCreature* Creature = Cast<AAelyraCreature>(Body);
		if (Creature && Creature->GetCombat()->Depart())
		{
			// Une invocation meurt et disparaît dans le même pas : sans ce délai, personne ne verrait le coup qui l'a achevée.
			if (AAelyraCreatureController* Mind = Cast<AAelyraCreatureController>(Creature->GetController())) Mind->Halt();
			Creature->GetMovement()->Forget();
			Creature->SetLifeSpan(.5f);
		}
		else if (Creature) Creature->Destroy();
		return;
	}
	if (!Body) return;
	if (Note.kind == "denied") return Body->GetCombat()->Refuse(What, ToString(Note.why));  // une touche gardée un instant, et finalement sans effet
	if (Note.kind == "loosen")
		if (const TWeakObjectPtr<UAelyraProfileComponent>* Theirs = Profiles.Find(Note.who); Theirs && Theirs->IsValid()) (*Theirs)->Answer(TEXT("untie"), false, ToString(Note.why), What);
	if (Note.kind == "refit" || Note.kind == "join") Body->GetCombat()->Refit();
	if (Note.kind == "rise" || (Note.kind == "home" && Note.flag)) Teleport(Body, ToVector(Note.at));
	// L'esquive est déjà partie dans le flux de déplacement ; les autres élans naissent ici.
	if (Note.kind == "lunge" && Note.what != "dodge") Body->GetMovement()->Lunge(FVector(Note.at.x, Note.at.y, 0) * Meter, float(Note.amount));
	if (Note.kind == "door" || Note.kind == "open")
		if (UAelyraInteractableComponent* Thing = FindThing(What)) Thing->Used(Body, Note.flag);

	FAelyraCue Cue;
	Cue.Kind = Kind;
	Cue.What = What;
	Cue.Source = Find(Note.by);
	Cue.Amount = float(Note.amount);
	Cue.Absorbed = float(Note.absorbed);
	Cue.bFlag = Note.flag;
	if (Note.kind == "aim" || Note.kind == "bundle") Cue.At = ToVector(Note.at);
	Cue.Way = FVector(Note.dx, Note.dy, 0);
	// Coffre, butin et quêtes ne regardent que leur personnage.
	static const TSet<FName> Private = {TEXT("open"), TEXT("close"), TEXT("loot"), TEXT("taken"), TEXT("quest_step"), TEXT("quest_done"), TEXT("refit"), TEXT("bundle")};
	if (!Private.Contains(Kind)) Body->GetCombat()->Queue(Cue);
	else if (const TWeakObjectPtr<UAelyraProfileComponent>* Profile = Profiles.Find(Note.who); Profile && Profile->IsValid()) (*Profile)->Tell(Cue);
}

void UAelyraRealmSubsystem::Mirror()
{
	TMap<uint32, TArray<FAelyraGround>> Laid;
	for (const aelyra::Pool& Pool : Realm->pools())
	{
		FAelyraGround& One = Laid.FindOrAdd(Pool.by).AddDefaulted_GetRef();
		if (!Pool.follows) One.At = ToVector(Pool.at);
		One.Radius = float(Pool.radius * Meter);
		One.Until = WorldTime(Pool.until);
		One.Affinity = ToName(Pool.affinity);
		One.bFollows = Pool.follows;
		One.bHeals = Pool.heals;
	}
	for (const auto& Row : Bodies)
	{
		AAelyraBody* Body = Row.Value.Get();
		if (!Body) continue;
		Body->GetCombat()->Mirror(*this);
		TArray<FAelyraGround>* Mine = Laid.Find(Row.Key);
		Body->GetCombat()->Lay(Mine ? MoveTemp(*Mine) : TArray<FAelyraGround>());
		Body->GetCombat()->Flush();
		if (AAelyraCreature* Creature = Cast<AAelyraCreature>(Body)) Creature->Drive(*this);
	}
	for (const auto& Row : Profiles) if (UAelyraProfileComponent* Profile = Row.Value.Get()) Profile->Mirror(*this);
}
