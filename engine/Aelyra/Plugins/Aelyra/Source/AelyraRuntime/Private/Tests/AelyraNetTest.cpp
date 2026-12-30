// Un serveur et de vrais clients dans le même processus, avancés à la main, avec des paquets perdus et retardés.
#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraData.h"
#include "AelyraGameMode.h"
#include "AelyraInteractableComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraPlayerController.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "Engine/NetDriver.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameSession.h"
#include "GameFramework/PlayerState.h"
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

	// Une image où chaque paquet met plusieurs images à arriver, dans les deux sens. Appeler Loosen une fois avant.
	void TickLate(UE::Net::FTestWorlds& Worlds, uint32 Frames)
	{
		Worlds.TickServerAndDelay(Frames);
		Worlds.TickClientsAndDelay(Frames);
		++GFrameCounter;
	}

	// Unreal ne décompte que le premier paquet de la file : il n'en passerait qu'un toutes les N images, et le retard grandirait sans
	// fin. Un passage par la gigue, même d'une milliseconde, lève ce blocage pour toute la connexion : chacun décompte le sien.
	void Loosen(UE::Net::FTestWorlds& Worlds)
	{
		TArray<UNetDriver*> Drivers{Worlds.Server.GetNetDriver()};
		for (const UE::Net::FTestWorldInstance& Client : Worlds.Clients) Drivers.Add(Client.GetNetDriver());
		for (const int32 Jitter : {1, 0})
		{
			for (UNetDriver* Driver : Drivers)
			{
				Driver->PacketSimulationSettings.PktJitter = Jitter;
				Driver->OnPacketSimulationSettingsChanged();
			}
			Worlds.TickAll(10);
		}
	}

	// Fin du retard : chaque image attend une image de moins que la précédente, et tout arrive ensemble, dans l'ordre. Sans cela, les
	// paquets neufs doubleraient les anciens, qu'Unreal jetterait.
	void CatchUp(UE::Net::FTestWorlds& Worlds, uint32 Frames)
	{
		while (--Frames > 0) TickLate(Worlds, Frames);
	}

	// Le corps d'un joueur tel que le voit un autre.
	AAelyraCharacter* SeenBy(const FPair& Witness, uint32 Id)
	{
		for (TActorIterator<AAelyraCharacter> It(Witness.Client->GetWorld()); It; ++It) if (It->GetCombat()->Id == Id) return *It;
		return nullptr;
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
			return Out.Server && Out.Client && Out.Client->GetCombat()->Id != 0 && Out.Client->GetMovement()->GetWalk() > 0 && Out.Player->GetProfile()->Revision > 0;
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

	// Un client ne choisit ni d'où le serveur le croit regarder, ni un nouveau nom en pleine partie, ni l'arrêt du monde.
	APlayerController* Remote = Worlds.GetServerPlayerControllerOfClient(0);
	AAelyraGameMode* Rules = Worlds.Server.GetWorld()->GetAuthGameMode<AAelyraGameMode>();
	if (!TestNotNull(TEXT("partie d'essai"), Rules)) return false;
	Remote->ServerUpdateCamera(FVector(90000, 0, 0), 0);
	Worlds.TickAll(3);
	FVector Eyes;
	FRotator Turn;
	Remote->GetPlayerViewPoint(Eyes, Turn);
	TestTrue(*FString::Printf(TEXT("le serveur place lui-même la caméra (%s)"), *Eyes.ToCompactString()), FVector::Dist(Eyes, One.Server->GetActorLocation()) < 1000);
	// Une caméra fixe resterait à regarder l'endroit que le personnage vient de quitter.
	const FVector Home = One.Server->GetActorLocation();
	One.Player->ServerCamera(TEXT("Fixed"));
	Worlds.TickAll(3);
	One.Server->TeleportTo(Home + FVector(-1500, 0, 0), FRotator::ZeroRotator);
	Worlds.TickAll(10);
	Remote->GetPlayerViewPoint(Eyes, Turn);
	TestTrue(*FString::Printf(TEXT("et elle suit toujours le personnage (%s)"), *Eyes.ToCompactString()), FVector::Dist(Eyes, One.Server->GetActorLocation()) < 1000);
	One.Server->TeleportTo(Home, FRotator::ZeroRotator);
	Worlds.TickAll(10);
	const FString Name = Remote->PlayerState->GetPlayerName();
	Rules->ChangeName(Remote, TEXT("Tovan"), true);
	TestEqual(TEXT("nom gardé"), Remote->PlayerState->GetPlayerName(), Name);
	TestFalse(TEXT("un joueur n'arrête pas le monde"), Rules->SetPause(Remote));
	Rules->ChangeName(Remote, Worlds.GetServerPlayerControllerOfClient(1)->PlayerState->GetPlayerName().ToUpper(), false);
	TestFalse(TEXT("deux joueurs n'ont jamais le même nom, majuscules ou non"), Remote->PlayerState->GetPlayerName() == Worlds.GetServerPlayerControllerOfClient(1)->PlayerState->GetPlayerName());

	// La même personne revient après une coupure : l'ancienne connexion s'efface devant la nouvelle.
	if (const FUniqueNetIdRepl Person = Remote->PlayerState->GetUniqueId(); Person.IsValid())
	{
		// La partie est pleine, mais il en fait déjà partie : sa place lui revient. Un inconnu, lui, reste dehors.
		const FString Known = Remote->PlayerState->GetPlayerName();
		const int32 Seats = Rules->GameSession->MaxPlayers;
		Rules->GameSession->MaxPlayers = Rules->GetNumPlayers();
		FString Shut, Open;
		Rules->PreLogin(FString(), FString(), FUniqueNetIdRepl(), Shut);
		Rules->PreLogin(FString(), FString(), Person, Open);
		TestTrue(*FString::Printf(TEXT("partie pleine : fermée à un inconnu (%s), ouverte à qui revient (%s)"), *Shut, *Open), !Shut.IsEmpty() && Open.IsEmpty());
		Rules->GameSession->MaxPlayers = Seats;

		const int32 Here = Rules->GetNumPlayers();
		AAelyraPlayerController* Again = Worlds.Server.GetWorld()->SpawnActor<AAelyraPlayerController>();
		TestTrue(TEXT("de retour"), Rules->InitNewPlayer(Again, Person, TEXT("?Name=") + Known, FString()).IsEmpty());
		TestTrue(TEXT("ancien corps retiré"), !IsValid(One.Server));
		// L'ancienne connexion met encore un moment à se fermer : elle ne tient plus ni le nom, ni une place, ni le droit à un corps.
		TestTrue(*FString::Printf(TEXT("même nom qu'avant (%s, puis %s)"), *Known, *Again->PlayerState->GetPlayerName()), Again->PlayerState->GetPlayerName().Equals(Known));
		TestTrue(TEXT("une seule place prise"), Rules->GetNumPlayers() <= Here);
		TestFalse(TEXT("l'ancien joueur ne redemande pas de corps"), IsValid(Remote) && Rules->PlayerCanRestart(Remote));
		TestTrue(TEXT("l'autre joueur reste"), IsValid(Two.Server) && Two.Server->GetCombat()->Id != 0);
		Again->Destroy();
	}
	else AddInfo(TEXT("retour après une coupure non essayé ici : ce montage ne donne pas d'identité aux joueurs"));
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
		const AAelyraCharacter* Body = SeenBy(By, Archer);
		return Body ? Body->GetCombat() : nullptr;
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
	auto Cheat = [&]
	{
		FAelyraOrder Order;
		Order.Walk = float(Pace * 4);
		One.Client->GetMovement()->ClientOrder_Implementation(Order);
	};
	for (int32 Tick = 0; Tick < 120; ++Tick)
	{
		Cheat();
		One.Client->AddMovementInput(FVector(0, 1, 0));
		Worlds.TickAll();
	}
	const double Reached = FVector::Dist2D(Start, One.Server->GetActorLocation());
	TestTrue(TEXT("le serveur l'a laissé marcher"), Reached > Pace);
	TestTrue(*FString::Printf(TEXT("vitesse truquée refusée par le serveur : %.0f cm en 2 s pour %.0f permis"), Reached, Pace * 2), Reached < Pace * 2 * 1.1);
	// Le même, déséquilibré par un coup, fait la sourde oreille : aucun ordre ne lui parvient, il n'en reconnaît donc aucun. Le
	// serveur l'arrête quand même.
	const aelyra::Realm* Realm = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld())->GetRealm();
	const_cast<aelyra::Unit*>(Realm->unit(One.Server->GetCombat()->Id))->staggered_until = Realm->now() + 2;
	FVector Stopped = One.Server->GetActorLocation();
	for (int32 Tick = 0; Tick < 90; ++Tick)
	{
		Cheat();
		One.Client->AddMovementInput(FVector(0, 1, 0));
		TickApart(Worlds, true, false);
		if (Tick == 35) Stopped = One.Server->GetActorLocation();
	}
	TestTrue(*FString::Printf(TEXT("ordre d'arrêt ignoré par le client, imposé par le serveur (%.0f cm de trop)"), FVector::Dist2D(Stopped, One.Server->GetActorLocation())), FVector::Dist2D(Stopped, One.Server->GetActorLocation()) < 5);

	// Le même se tait tout à fait : au bout d'une seconde, Unreal ne le déplace plus. Une projection l'emporte quand même.
	Worlds.TickAll(120);
	for (int32 Tick = 0; Tick < 120; ++Tick) TickApart(Worlds, false, true);
	const FVector Rooted = One.Server->GetActorLocation();
	One.Server->GetMovement()->Lunge(FVector(0, -800, 0), .25f);
	for (int32 Tick = 0; Tick < 60; ++Tick) TickApart(Worlds, false, true);
	TestNearlyEqual(TEXT("joueur muet projeté comme les autres"), FVector::Dist2D(Rooted, One.Server->GetActorLocation()), 200.0, 25.0);
	Worlds.TickAll(120);
	TestTrue(*FString::Printf(TEXT("et l'écart se referme dès qu'il reparle (%.1f cm)"), Gap()), Gap() < 6);
	return !HasAnyErrors();
}

// Ce que le serveur impose arrive en retard chez le joueur : ni recul, ni esquive perdue.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraOrderTest, "Aelyra.Reseau.Ordres", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraOrderTest::RunTest(const FString&)
{
	UE::Net::FScopedTestSettings Settings;
	UE::Net::FTestWorlds Worlds(Map, Mode);
	Worlds.SetTickInSeconds(1.f / 60);
	FPair One, Two;
	if (!Join(*this, Worlds, One) || !Join(*this, Worlds, Two)) return false;
	Worlds.TickAll(30);
	const aelyra::Rules& Rules = FAelyraData::Get()->reference.rules;
	const aelyra::Realm* Realm = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld())->GetRealm();
	const uint32 Id = One.Client->GetCombat()->Id;
	aelyra::Unit* Unit = const_cast<aelyra::Unit*>(Realm->unit(Id));
	const AAelyraCharacter* Seen = SeenBy(Two, Id);
	if (!TestTrue(TEXT("personnage connu des règles et vu par l'autre joueur"), Unit && Seen)) return false;
	UAelyraMovementComponent* Move = One.Client->GetMovement();
	const double Full = Rules.dodge_distance * AelyraNative::Meter;
	auto Gap = [&] { return FVector::Dist2D(One.Client->GetActorLocation(), One.Server->GetActorLocation()); };

	// Six images de retard dans chaque sens, 200 ms aller-retour. Le joueur court en rond pendant que les règles le ralentissent,
	// le figent et le projettent.
	One.Server->TeleportTo(FVector(-1500, 0, 100), FRotator::ZeroRotator);  // loin des murs
	Loosen(Worlds);
	Worlds.TickAll(60);
	const int32 Before = Move->GetCorrections();
	const double Pace = Realm->pace(Id) * AelyraNative::Meter;
	double Slowest = 1.e9;
	bool bThrown = false, bSlowed = false;
	for (int32 Tick = 0; Tick < 600; ++Tick)
	{
		const double Turn = Tick * .015;
		One.Client->AddMovementInput(FVector(FMath::Cos(Turn), FMath::Sin(Turn), 0));
		Move->Sprint(Tick % 200 > 100);
		if (Tick % 100 == 40) Unit->statuses.push_back({aelyra::St::Slow, .5, Realm->now() + .5, 0, Realm->now(), 0});
		if (Tick % 200 == 90) Unit->staggered_until = Realm->now() + .4;
		if (Tick % 150 == 120) One.Server->GetMovement()->Lunge(FVector(-700, 300, 0), .25f);
		TickLate(Worlds, 6);
		if (Tick < 60) continue;
		Slowest = FMath::Min(Slowest, One.Client->GetVelocity().Size2D());
		bThrown |= Move->IsLunging();
		bSlowed |= Move->GetWalk() > 0 && Move->GetWalk() < Pace * .6;
	}
	const int32 Pulled = Move->GetCorrections() - Before;
	TestTrue(*FString::Printf(TEXT("ralenti (%d), projeté (%d) et figé pour de bon (%.0f cm/s au plus lent)"), int32(bSlowed), int32(bThrown), Slowest), bSlowed && bThrown && Slowest < 1);
	TestTrue(*FString::Printf(TEXT("aucun recul malgré 200 ms de retard (%d corrections)"), Pulled), Pulled == 0);
	Move->Sprint(false);
	for (int32 Tick = 0; Tick < 60; ++Tick) TickLate(Worlds, 6);
	int32 Late = 0;
	One.Client->Jump();
	for (; Late < 60 && !One.Server->GetMovement()->IsFalling(); ++Late) TickLate(Worlds, 6);
	One.Client->StopJumping();
	TestTrue(*FString::Printf(TEXT("le retard simulé est resté le même (%d images)"), Late), Late >= 5 && Late <= 10);
	CatchUp(Worlds, 6);
	Worlds.TickAll(90);
	TestTrue(*FString::Printf(TEXT("même arrivée (écart %.1f cm)"), Gap()), Gap() < 3);

	// Sauter dans l'image même où un coup fige : les deux côtés décollent, ou aucun. L'image où l'ordre arrive dépend du réseau, donc
	// tous les décalages sont essayés.
	const int32 Leapt = Move->GetCorrections();
	for (int32 Offset = 0; Offset < 12; ++Offset)
	{
		Unit->staggered_until = Realm->now() + .3;
		for (int32 Tick = 0; Tick < 60; ++Tick)
		{
			if (Tick == Offset) One.Client->Jump();
			if (Tick == Offset + 1) One.Client->StopJumping();
			TickLate(Worlds, 3);
		}
	}
	CatchUp(Worlds, 3);
	Worlds.TickAll(60);
	TestTrue(*FString::Printf(TEXT("sauts pressés pendant qu'un ordre arrive, sans recul (%d corrections, écart %.1f cm)"), Move->GetCorrections() - Leapt, Gap()), Move->GetCorrections() == Leapt && Gap() < 3);

	// Deux ordres reçus ensemble, comme les annoncerait un client modifié : le ralentissement garde sa durée des deux côtés.
	const int32 Steady = Move->GetCorrections();
	double Client = 1.e9, Server = 1.e9;
	Unit->statuses.push_back({aelyra::St::Slow, .5, Realm->now() + .15, 0, Realm->now(), 0});
	for (int32 Tick = 0; Tick < 45; ++Tick)
	{
		One.Client->AddMovementInput(FVector(1, 0, 0));
		TickApart(Worlds, Tick < 13, false);
		if (Tick < 13) continue;  // le joueur prend de la vitesse et ne sait encore rien
		Client = FMath::Min(Client, double(Move->GetWalk()));
		Server = FMath::Min(Server, double(One.Server->GetMovement()->GetWalk()));
	}
	TestTrue(*FString::Printf(TEXT("ralenti des deux côtés (%.0f et %.0f cm/s) sans recul (%d corrections)"), Client, Server, Move->GetCorrections() - Steady), Client < Pace * .6 && Server < Pace * .6 && Move->GetCorrections() == Steady);
	Worlds.TickAll(60);

	// Un client modifié esquive en plein vol pour effacer une projection : le serveur la mène au bout.
	const FVector Hit = One.Server->GetActorLocation();
	One.Server->GetMovement()->Lunge(FVector(-1200, 0, 0), .25f);
	for (int32 Tick = 0; Tick < 20 && !Move->IsLunging(); ++Tick) Worlds.TickAll();
	Worlds.TickAll(2);
	Move->WantDodge(FVector(1, 0, 0));
	Worlds.TickAll(60);
	TestNearlyEqual(TEXT("projection subie en entier malgré l'esquive"), Hit.X - One.Server->GetActorLocation().X, 300.0, 25.0);
	TestTrue(*FString::Printf(TEXT("même arrivée (écart %.1f cm)"), Gap()), Gap() < 3);

	// Esquive dont le premier paquet se perd : elle a lieu quand même, entière et sans recul.
	const FVector Left = One.Server->GetActorLocation();
	const int32 Calm = Move->GetCorrections();
	TestTrue(TEXT("esquive demandée"), One.Client->GetCombat()->Dodge(FVector(1, 0, 0)));
	TickApart(Worlds, false, true);
	bool bSeen = false;
	for (int32 Tick = 0; Tick < 45; ++Tick) { Worlds.TickAll(); bSeen |= Seen->GetMovement()->IsLunging(); }
	TestNearlyEqual(TEXT("esquive entière chez le serveur malgré la perte"), FVector::Dist2D(Left, One.Server->GetActorLocation()), Full, 25.0);
	TestTrue(*FString::Printf(TEXT("sans recul (%d corrections, écart %.1f cm)"), Move->GetCorrections() - Calm, Gap()), Move->GetCorrections() == Calm && Gap() < 3);
	TestTrue(TEXT("l'autre joueur la voit"), bSeen);

	// Touche pressée au moment où une correction arrive : l'esquive n'est jamais avalée.
	for (int32 Wait = 0; Wait < 10; ++Wait)
	{
		Worlds.TickAll(75);
		const int32 Count = Move->GetCorrections();
		One.Server->SetActorLocation(One.Server->GetActorLocation() + FVector(0, 30, 0));
		const FVector From = One.Server->GetActorLocation();
		for (int32 Tick = 0; Tick < Wait; ++Tick) TickLate(Worlds, 3);
		Move->Sprint(true);
		TestTrue(TEXT("esquive demandée"), One.Client->GetCombat()->Dodge(FVector(Wait % 2 ? 1 : -1, 0, 0)));
		for (int32 Tick = 0; Tick < 45; ++Tick) TickLate(Worlds, 3);  // sans retard, il n'y aurait aucun pas à rejouer
		CatchUp(Worlds, 3);
		Worlds.TickAll(10);
		Move->Sprint(false);
		TestTrue(TEXT("la correction a bien eu lieu"), Move->GetCorrections() > Count);
		TestNearlyEqual(*FString::Printf(TEXT("esquive demandée %d images après le décalage"), Wait), FVector::Dist2D(From, One.Server->GetActorLocation()), Full, 25.0);
		TestTrue(*FString::Printf(TEXT("même arrivée (écart %.1f cm)"), Gap()), Gap() < 3);
	}

	// La course se voit aussi de l'extérieur.
	bSeen = false;
	Move->Sprint(true);
	for (int32 Tick = 0; Tick < 40; ++Tick) { One.Client->AddMovementInput(FVector(-1, 0, 0)); Worlds.TickAll(); bSeen |= Seen->GetMovement()->IsSprinting(); }
	TestTrue(TEXT("l'autre joueur le voit courir"), bSeen);
	Move->Sprint(false);
	Worlds.TickAll(30);
	TestFalse(TEXT("puis s'arrêter"), Seen->GetMovement()->IsSprinting() || Seen->GetMovement()->IsLunging());
	return !HasAnyErrors();
}
#endif
