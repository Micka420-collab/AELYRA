// Un serveur et de vrais clients dans le même processus, avancés à la main, avec des paquets perdus et retardés.
#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraData.h"
#include "AelyraInteractableComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraPlayerController.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/AutomationTest.h"
#include "Tests/NetTestHelpers.h"

namespace
{
	const TCHAR* Map = TEXT("/Engine/Maps/Entry");
	const TCHAR* Mode = TEXT("/Script/AelyraRuntime.AelyraGameMode");

	struct FPair
	{
		AAelyraCharacter* Server = nullptr;
		AAelyraCharacter* Client = nullptr;
		AAelyraPlayerController* Player = nullptr;  // chez le client
	};

	template <class T> T* First(UWorld* World)
	{
		for (TActorIterator<T> It(World); It; ++It) return *It;
		return nullptr;
	}

	// FTestWorlds n'avance le compteur d'images que dans TickAll ; sans lui, un monde ne bouge plus ses acteurs.
	void TickApart(UE::Net::FTestWorlds& Worlds, bool bServerLost, bool bClientLost)
	{
		if (bServerLost) Worlds.TickServerAndDrop(); else Worlds.TickServer();
		if (bClientLost) Worlds.TickClientsAndDrop(); else Worlds.TickClients();
		++GFrameCounter;
	}

	// Rejoint, puis attend que le corps du client existe et soit entré dans la zone.
	bool Join(FAutomationTestBase& Test, UE::Net::FTestWorlds& Worlds, FPair& Out)
	{
		if (!Test.TestTrue(TEXT("le client se connecte"), Worlds.CreateAndConnectClient())) return false;
		const int32 Row = Worlds.Clients.Num() - 1;
		UWorld* Mine = Worlds.Clients[Row].GetWorld();
		const bool bReady = Worlds.TickAllUntil([&]
		{
			APlayerController* Remote = Worlds.GetServerPlayerControllerOfClient(uint32(Row));
			Out.Server = Remote ? Cast<AAelyraCharacter>(Remote->GetPawn()) : nullptr;
			Out.Player = Mine ? Cast<AAelyraPlayerController>(Mine->GetFirstPlayerController()) : nullptr;
			Out.Client = Out.Player ? Cast<AAelyraCharacter>(Out.Player->GetPawn()) : nullptr;
			return Out.Server && Out.Client && Out.Client->GetCombat()->Id != 0 && Out.Client->GetCombat()->WalkSpeed > 0 && Out.Player->GetProfile()->Revision > 0;
		}, 1.f / 60, 600);
		return Test.TestTrue(TEXT("le personnage du client est prêt"), bReady);
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraNetTest, "Aelyra.Reseau.Tranche", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraNetTest::RunTest(const FString&)
{
	UE::Net::FScopedTestSettings Settings;
	UE::Net::FTestWorlds Worlds(Map, Mode);
	Worlds.SetTickInSeconds(1.f / 60);
	FPair One, Two;
	if (!Join(*this, Worlds, One) || !Join(*this, Worlds, Two)) return false;
	UWorld* Mine = Worlds.Clients[0].GetWorld();
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld());
	const UAelyraRealmSubsystem* Seen = UAelyraRealmSubsystem::Get(Mine);
	Worlds.TickAll(60);
	TestNull(TEXT("aucune zone chez le client"), Seen->GetRealm());
	TestTrue(TEXT("PNJ, coffre et porte vus par le client"), Seen->FindThing(TEXT("npc_tovan")) && Seen->FindThing(TEXT("chest_refuge")) && Seen->FindThing(TEXT("door_refuge")));
	TestTrue(TEXT("créatures vues par le client"), First<AAelyraCreature>(Mine) != nullptr);

	// Le profil reste privé : le second client ne reçoit pas celui du premier, ni son endurance.
	int32 Profiles = 0;
	for (TActorIterator<AAelyraPlayerController> It(Worlds.Clients[1].GetWorld()); It; ++It) ++Profiles;
	TestEqual(TEXT("un seul contrôleur chez chaque client"), Profiles, 1);
	for (TActorIterator<AAelyraCharacter> It(Worlds.Clients[1].GetWorld()); It; ++It)
		if (*It != Two.Client) TestTrue(TEXT("endurance et recharges des autres invisibles"), It->GetCombat()->EnduranceMax == 0 && It->GetCombat()->Abilities.IsEmpty() && It->GetCombat()->Health > 1);

	// Marcher vers Tovan et lui parler, tout depuis le client.
	const FVector Tovan = Seen->FindThing(TEXT("npc_tovan"))->Place();
	for (int32 Tick = 0; Tick < 600 && FVector::Dist2D(One.Client->GetActorLocation(), Tovan) > 170; ++Tick)
	{
		One.Client->AddMovementInput((Tovan - One.Client->GetActorLocation()).GetSafeNormal2D());
		Worlds.TickAll();
	}
	Worlds.TickAll(20);
	TestTrue(TEXT("client et serveur au même endroit"), FVector::Dist2D(One.Client->GetActorLocation(), One.Server->GetActorLocation()) < 6);
	UAelyraProfileComponent* Profile = One.Player->GetProfile();
	Profile->Request(TEXT("use"), {TEXT("npc_tovan")});
	Worlds.TickAll(20);
	TestEqual(TEXT("conversation ouverte chez le client"), Profile->With, FName(TEXT("npc_tovan")));
	TestTrue(TEXT("quête proposée chez le client"), Profile->Talk().ContainsByPredicate([](const FAelyraTopic& T) { return T.Quest == TEXT("q_first"); }));
	Profile->Request(TEXT("accept"), {TEXT("q_first")});
	Worlds.TickAll(20);
	TestTrue(TEXT("quête suivie chez le client"), Profile->Active.Num() == 1);
	TestTrue(TEXT("rien chez l'autre joueur"), Two.Player->GetProfile()->Active.IsEmpty());

	// Tricher : demandes hors de portée, inconnues ou répétées sans effet.
	const int64 Gold = Zone->GetRealm()->ledger.gold("c:" + Zone->GetRealm()->hero(One.Server->GetCombat()->Id)->record->key);
	Two.Player->GetProfile()->Request(TEXT("use"), {TEXT("npc_tovan")});
	Two.Player->GetProfile()->Request(TEXT("deposit"), {TEXT("or"), TEXT("-50")});
	Two.Player->GetProfile()->Request(TEXT("witness"), {TEXT("q_first"), TEXT("chest")});
	for (int32 Again = 0; Again < 30; ++Again) Profile->Request(TEXT("answer"), {TEXT("q_first"), TEXT("origin"), TEXT("guard")});
	Worlds.TickAll(30);
	TestTrue(TEXT("étape sautée refusée"), Profile->Active.ContainsByPredicate([](const FAelyraActiveQuest& Q) { return Q.Step == TEXT("chest"); }));
	TestEqual(TEXT("or inchangé"), int64(Zone->GetRealm()->ledger.gold("c:" + Zone->GetRealm()->hero(One.Server->GetCombat()->Id)->record->key)), Gold);
	TestTrue(TEXT("grand livre juste"), Zone->GetRealm()->ledger.audit().empty());
	return !HasAnyErrors();
}

// Un sort posé au sol : annoncé pendant l'incantation, visible de tous, et de qui arrive après coup.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraGroundTest, "Aelyra.Reseau.Sols", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraGroundTest::RunTest(const FString&)
{
	UE::Net::FScopedTestSettings Settings;
	UE::Net::FTestWorlds Worlds(Map, Mode);
	Worlds.SetTickInSeconds(1.f / 60);
	FPair One, Two, Late;
	if (!Join(*this, Worlds, One) || !Join(*this, Worlds, Two)) return false;
	Worlds.TickAll(30);
	const uint32 Archer = One.Client->GetCombat()->Id;
	auto Seen = [Archer](const FPair& By) -> const UAelyraCombatComponent*
	{
		for (TActorIterator<AAelyraCharacter> It(By.Client->GetWorld()); It; ++It) if (It->GetCombat()->Id == Archer) return It->GetCombat();
		return nullptr;
	};
	if (!TestTrue(TEXT("l'archer est vu par l'autre joueur"), Seen(Two) != nullptr)) return false;
	// L'essai tient le rôle du serveur : un arc dans le sac, le niveau 10, puis de quoi lancer.
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld());
	aelyra::Realm* Realm = const_cast<aelyra::Realm*>(Zone->GetRealm());
	const std::string Weapon = Realm->library.starters.at("bow").at("weapon");
	std::string Why;
	TestTrue(TEXT("un arc dans le sac"), Realm->ledger.apply({{"", Realm->hero(Archer)->record->bag(), Weapon, 1, "essai"}}, Why));
	TestTrue(TEXT("niveau 10"), Zone->Raise(One.Server, 10));
	One.Player->GetProfile()->Request(TEXT("equip"), {AelyraNative::ToString(Weapon)});
	Worlds.TickAll(30);
	const aelyra::Unit* Unit = Realm->unit(Archer);
	const aelyra::Ability* Seeds = Unit ? Unit->stats.ability("ab_bow_7") : nullptr;
	if (!TestNotNull(TEXT("Nuée de graines connue au niveau 10"), Seeds)) return false;
	TestTrue(TEXT("l'autre joueur voit l'arc et le niveau"), Seen(Two)->Kind == TEXT("bow") && Seen(Two)->Level == 10);
	const_cast<aelyra::Unit*>(Unit)->gauge = Unit->stats.gauge_max;
	// Visé trois mètres au-dessus du sol : le serveur le ramène par terre.
	const FVector Spot = One.Client->Feet() + FVector(-500, 0, 0);
	TestTrue(TEXT("demande partie"), One.Client->GetCombat()->UseAbilityAt(TEXT("ab_bow_7"), Spot + FVector(0, 0, 300)));
	bool bWarned = false;
	for (int32 Tick = 0; Tick < 60 && Seen(Two)->Grounds.IsEmpty(); ++Tick)
	{
		Worlds.TickAll();
		const FAelyraCast& Cast = Seen(Two)->Casting;
		if (Cast.Marks.Num() != 1) continue;
		const FVector Toward = (Spot - Seen(Two)->GetOwner()->GetActorLocation()).GetSafeNormal2D();
		bWarned |= FVector::Dist(Cast.Marks[0], Spot) < 10 && FMath::IsNearlyEqual(Cast.Radius, float(Seeds->radius * AelyraNative::Meter), .5f) && (Cast.Way | Toward) > .99;
	}
	TestTrue(TEXT("cercle et direction annoncés à l'autre joueur, au sol, avant de partir"), bWarned);
	if (!TestEqual(TEXT("sol vu par l'autre joueur"), Seen(Two)->Grounds.Num(), 1)) return false;
	TestTrue(TEXT("au bon endroit"), FVector::Dist(Seen(Two)->Grounds[0].At, Spot) < 10);
	if (!Join(*this, Worlds, Late)) return false;
	for (int32 Tick = 0; Tick < 30 && !Seen(Late); ++Tick) Worlds.TickAll();
	if (!TestTrue(TEXT("l'archer est vu par le nouveau venu"), Seen(Late) != nullptr)) return false;
	TestEqual(TEXT("le nouveau venu voit les mêmes sols que le premier témoin"), Seen(Late)->Grounds.Num(), Seen(Two)->Grounds.Num());
	AddInfo(FString::Printf(TEXT("sol encore là à l'arrivée du troisième joueur : %s"), Seen(Late)->Grounds.IsEmpty() ? TEXT("non") : TEXT("oui")));
	Worlds.TickAll(60 * 12);
	TestTrue(TEXT("le sol s'efface partout"), Seen(Two)->Grounds.IsEmpty() && Seen(Late)->Grounds.IsEmpty());
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraPredictionTest, "Aelyra.Reseau.Prediction", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraPredictionTest::RunTest(const FString&)
{
	UE::Net::FScopedTestSettings Settings;
	UE::Net::FTestWorlds Worlds(Map, Mode);
	Worlds.SetTickInSeconds(1.f / 60);
	FPair One;
	if (!Join(*this, Worlds, One)) return false;
	Worlds.TickAll(30);
	const aelyra::Rules& Rules = FAelyraData::Get()->reference.rules;
	auto Gap = [&] { return FVector::Dist2D(One.Client->GetActorLocation(), One.Server->GetActorLocation()); };

	// Esquive : partie sans attendre, à la même distance des deux côtés.
	const FVector From = One.Client->GetActorLocation();
	TestTrue(TEXT("esquive demandée"), One.Client->GetCombat()->Dodge(FVector(-1, 0, 0)));
	for (int32 Early = 0; Early < 2; ++Early) { Worlds.TickClients(); ++GFrameCounter; }
	TestTrue(TEXT("le client part avant la réponse du serveur"), FVector::Dist2D(From, One.Client->GetActorLocation()) > 5 && FVector::Dist2D(From, One.Server->GetActorLocation()) < 1);
	Worlds.TickAll(int32((Rules.dodge_duration + .4) * 60));
	TestNearlyEqual(TEXT("distance d'esquive chez le client"), FVector::Dist2D(From, One.Client->GetActorLocation()), Rules.dodge_distance * AelyraNative::Meter, 25.0);
	TestTrue(*FString::Printf(TEXT("même arrivée des deux côtés (écart %.1f cm)"), Gap()), Gap() < 6);

	// Paquets perdus et retardés pendant course et esquives : l'écart se referme toujours.
	double Worst = 0, Travelled = 0;
	FVector Last = One.Client->GetActorLocation();
	const int32 Corrected = One.Client->GetMovement()->GetCorrections();
	for (int32 Tick = 0; Tick < 900; ++Tick)
	{
		const double Turn = Tick * .01;
		One.Client->AddMovementInput(FVector(FMath::Cos(Turn), FMath::Sin(Turn), 0));
		One.Client->GetMovement()->Sprint((Tick / 120) % 2 == 1);
		if (Tick % 97 == 0) One.Client->GetCombat()->Dodge(FVector(FMath::Cos(Turn + 1), FMath::Sin(Turn + 1), 0));
		TickApart(Worlds, Tick % 11 == 3, Tick % 13 == 5);
		Worst = FMath::Max(Worst, Gap());
		Travelled += FVector::Dist2D(Last, One.Client->GetActorLocation());
		Last = One.Client->GetActorLocation();
	}
	One.Client->GetMovement()->Sprint(false);
	Worlds.TickAll(90);
	AddInfo(FString::Printf(TEXT("%.0f m parcourus, écart le plus grand avec pertes : %.0f cm ; à l'arrêt : %.1f cm ; corrections : %d"), Travelled / 100, Worst, Gap(), One.Client->GetMovement()->GetCorrections() - Corrected));
	TestTrue(TEXT("le client a vraiment couru"), Travelled > 5000);
	TestTrue(*FString::Printf(TEXT("écart refermé à l'arrêt (%.1f cm)"), Gap()), Gap() < 6);
	TestTrue(*FString::Printf(TEXT("jamais plus de 3 m d'écart (%.0f cm)"), Worst), Worst < 300);

	// Un client modifié qui se croit plus rapide ou jamais essoufflé est ramené à la vitesse des règles.
	const double Pace = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld())->GetRealm()->pace(One.Server->GetCombat()->Id) * AelyraNative::Meter;
	const FVector Start = One.Server->GetActorLocation();
	for (int32 Tick = 0; Tick < 120; ++Tick)
	{
		One.Client->GetCombat()->WalkSpeed = float(Pace * 4);
		One.Client->AddMovementInput(FVector(0, 1, 0));
		Worlds.TickAll();
	}
	const double Reached = FVector::Dist2D(Start, One.Server->GetActorLocation());
	TestTrue(TEXT("le serveur l'a laissé marcher"), Reached > Pace);
	TestTrue(*FString::Printf(TEXT("vitesse truquée refusée par le serveur : %.0f cm en 2 s pour %.0f permis"), Reached, Pace * 2), Reached < Pace * 2 * 1.1);
	return !HasAnyErrors();
}
#endif
