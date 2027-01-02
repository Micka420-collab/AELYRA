// Un serveur et de vrais clients dans le même processus, avancés à la main, avec des paquets perdus et retardés.
#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR
#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraData.h"
#include "AelyraGameMode.h"
#include "AelyraGameState.h"
#include "AelyraInteractableComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraPlayerController.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "AelyraSettings.h"
#include "Engine/NetConnection.h"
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

	// Ce qu'enverrait un client modifié : ses pas annoncent toujours le même âge pour son esquive.
	struct FLyingMove : public FAelyraMoveData
	{
		uint16 Lie = 0;
		virtual void ClientFillNetworkMoveData(const FSavedMove_Character& ClientMove, ENetworkMoveType MoveType) override
		{
			FAelyraMoveData::ClientFillNetworkMoveData(ClientMove, MoveType);
			DodgeAge = Lie;
		}
	};
	struct FLyingMoves : public FAelyraMoveDataContainer
	{
		FLyingMove Lies[3];
		explicit FLyingMoves(uint16 Lie)
		{
			for (FLyingMove& One : Lies) One.Lie = Lie;
			NewMoveData = &Lies[0];
			PendingMoveData = &Lies[1];
			OldMoveData = &Lies[2];
		}
	};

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
	TestTrue(TEXT("rien gagné par le tricheur : ni conversation, ni étape, ni or"), Two.Player->GetProfile()->With.IsNone() && Two.Player->GetProfile()->Active.IsEmpty()
		&& Two.Player->GetProfile()->Gold == FAelyraData::Get()->starting_gold && Two.Player->GetProfile()->Account == 0);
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
	Rules->ChangeName(Worlds.GetServerPlayerControllerOfClient(1), TEXT("Ilan"), false);
	Rules->ChangeName(Remote, TEXT("LLAN"), false);
	const FString Theirs = Worlds.GetServerPlayerControllerOfClient(1)->PlayerState->GetPlayerName(), Ours = Remote->PlayerState->GetPlayerName();
	TestTrue(*FString::Printf(TEXT("deux joueurs n'ont jamais des noms qui se confondent (%s, %s)"), *Theirs, *Ours), Theirs.Equals(TEXT("Ilan")) && Ours.StartsWith(TEXT("LLAN")) && !AAelyraGameMode::LooksLike(Ours, Theirs));

	// Un spectateur choisirait d'où le serveur le croit regarder, et verrait toute la carte : il n'entre pas, même s'il reste des
	// places de spectateur.
	FString Watching;
	const int32 Stands = Rules->GameSession->MaxSpectators;
	Rules->GameSession->MaxSpectators = 100;
	Rules->PreLogin(TEXT("?SpectatorOnly=1"), FString(), FUniqueNetIdRepl(), Watching);
	TestFalse(TEXT("pas de spectateur"), Watching.IsEmpty());

	// La même personne revient après une coupure : l'ancienne connexion s'efface devant la nouvelle.
	const FUniqueNetIdRepl Person = Remote->PlayerState->GetUniqueId();
	if (TestTrue(TEXT("ce montage donne une identité aux joueurs"), Person.IsValid()))
	{
		// La partie est pleine, mais il en fait déjà partie : sa place lui revient. Un inconnu, lui, reste dehors.
		const FString Known = Remote->PlayerState->GetPlayerName();
		const int32 Seats = Rules->GameSession->MaxPlayers, Here = Rules->GetNumPlayers();
		Rules->GameSession->MaxPlayers = Here;
		FString Shut, Open;
		Rules->PreLogin(FString(), FString(), FUniqueNetIdRepl(), Shut);
		Rules->PreLogin(FString(), FString(), Person, Open);
		TestTrue(*FString::Printf(TEXT("partie pleine : fermée à un inconnu (%s), ouverte à qui revient (%s)"), *Shut, *Open), !Shut.IsEmpty() && Open.IsEmpty());
		auto Enter = [&](const FUniqueNetIdRepl& Who, const TCHAR* Options, FString& Why) { return Cast<AAelyraPlayerController>(Rules->Login(nullptr, ROLE_AutonomousProxy, FString(), Options, Who, Why)); };
		TestTrue(TEXT("un inconnu n'entre pas non plus sans s'annoncer"), !Enter(FUniqueNetIdRepl(), TEXT("?Name=Inconnu"), Shut) && !Shut.IsEmpty());
		TestTrue(TEXT("un spectateur refusé ne coupe pas la connexion qu'il prétend remplacer"), !Enter(Person, TEXT("?SpectatorOnly=1"), Shut) && !Shut.IsEmpty() && IsValid(One.Server));
		Rules->GameSession->MaxSpectators = Stands;
		AAelyraPlayerController* Again = Enter(Person, *(TEXT("?Name=") + Known), Open);
		Rules->GameSession->MaxPlayers = Seats;
		if (!TestTrue(*FString::Printf(TEXT("de retour dans la partie pleine (%s)"), *Open), Again && Open.IsEmpty())) return false;
		const TWeakObjectPtr<AAelyraCharacter> Body = One.Server;
		TestTrue(TEXT("son ancien corps l'attend, sans personne"), Body.IsValid() && !Body->GetController() && Zone->Awaiting(Again->GetProfile()->Sheet.Key) == Body);
		// L'ancienne connexion met encore un moment à se fermer : elle ne tient plus ni le nom, ni une place, ni le droit à un corps.
		TestTrue(*FString::Printf(TEXT("même nom qu'avant (%s, puis %s)"), *Known, *Again->PlayerState->GetPlayerName()), Again->PlayerState->GetPlayerName().Equals(Known));
		TestTrue(TEXT("une seule place prise"), Rules->GetNumPlayers() <= Here);
		TestFalse(TEXT("l'ancien joueur ne redemande pas de corps"), IsValid(Remote) && Rules->PlayerCanRestart(Remote));
		TestTrue(TEXT("l'autre joueur reste"), IsValid(Two.Server) && Two.Server->GetCombat()->Id != 0);
		Worlds.TickAll(10);
		TestTrue(TEXT("hors combat, l'ancien corps n'attend pas davantage"), !Body.IsValid());
		Again->Destroy();
	}
	return !HasAnyErrors();
}

// Couper sa connexion en plein combat n'ouvre pas de sortie : le corps reste, visible de tous, et la personne qui revient le retrouve.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraCutTest, "Aelyra.Reseau.Coupure", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraCutTest::RunTest(const FString&)
{
	UE::Net::FScopedTestSettings Settings;
	UE::Net::FTestWorlds Worlds(Map, Mode);
	Worlds.SetTickInSeconds(1.f / 60);
	FPair One, Two;
	if (!Join(*this, Worlds, One) || !Join(*this, Worlds, Two)) return false;
	AAelyraGameMode* Rules = Worlds.Server.GetWorld()->GetAuthGameMode<AAelyraGameMode>();
	UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld());
	TestTrue(TEXT("camp de la Ravine"), Zone->AddCamp(TEXT("coupure"), TEXT("keel_crab"), TEXT("ash_ravine"), FVector(1500, 2600, 0), 200, 1));
	const auto Fight = [&](double Ago) { const_cast<aelyra::Hero*>(Zone->GetRealm()->hero(One.Server->GetCombat()->Id))->fought = Zone->GetRealm()->now() - Ago; };
	const FVector There(1500, 1900, 300);
	One.Server->TeleportTo(There, FRotator::ZeroRotator);
	Worlds.TickAll(5);

	APlayerController* Remote = Worlds.GetServerPlayerControllerOfClient(0);
	const FUniqueNetIdRepl Person = Remote->PlayerState->GetUniqueId();
	const FString Name = Remote->PlayerState->GetPlayerName();
	if (!TestTrue(TEXT("ce montage donne une identité aux joueurs"), Person.IsValid() && Remote->GetNetConnection())) return false;
	const TWeakObjectPtr<AAelyraCharacter> Body = One.Server;
	const uint32 Id = Body->GetCombat()->Id;
	const_cast<aelyra::Unit*>(Zone->GetRealm()->unit(Id))->hp *= .5;
	Fight(0);
	Remote->GetNetConnection()->Close();
	Worlds.TickAll(60);
	if (!TestTrue(TEXT("la connexion est coupée, le corps reste"), Body.IsValid() && !Body->GetController() && Body->GetCombat()->Id == Id)) return false;
	TestTrue(TEXT("sans personne, il finit quand même sa chute"), Body->GetMovement()->IsMovingOnGround());
	const AAelyraCharacter* Shown = SeenBy(Two, Id);
	TestTrue(*FString::Printf(TEXT("l'autre joueur le voit, et sait qu'il est absent (%s)"), Shown ? *Shown->Title().ToString() : TEXT("rien")), Shown && Shown->IsAbsent() && Shown->Title().ToString().Contains(Name));

	// La personne revient : même corps, même endroit, mêmes blessures.
	const FVector Stood = Body->GetActorLocation();
	FString Why;
	AAelyraPlayerController* Again = Cast<AAelyraPlayerController>(Rules->Login(nullptr, ROLE_AutonomousProxy, FString(), TEXT("?Name=") + Name, Person, Why));
	if (!TestTrue(*FString::Printf(TEXT("elle revient (%s)"), *Why), Again != nullptr)) return false;
	Rules->RestartPlayer(Again);
	Worlds.TickAll(40);
	if (!TestTrue(TEXT("elle reprend son corps"), Body.IsValid() && Again->GetPawn() == Body.Get() && Body->GetCombat()->Id == Id && !Body->IsAbsent())) return false;
	TestTrue(TEXT("là où elle l'a laissé, aussi blessé"), FVector::Dist(Body->GetActorLocation(), Stood) < 10 && Body->GetCombat()->Health < Body->GetCombat()->HealthMax * .7f);
	TestTrue(TEXT("et peut de nouveau marcher"), Body->GetMovement()->GetWalk() > 0 && Again->GetProfile()->Revision > 0);
	Shown = SeenBy(Two, Id);
	TestTrue(TEXT("l'autre joueur la voit revenue"), Shown && !Shown->IsAbsent());

	// Elle repart au calme : cette fois, son corps s'en va avec elle.
	Fight(1000);
	Again->Destroy();
	Worlds.TickAll(10);
	TestTrue(TEXT("hors combat, rien ne reste"), !Body.IsValid() && !Zone->GetRealm()->body(Id) && !SeenBy(Two, Id));
	return !HasAnyErrors();
}

// L'heure du monde et la place de la carte : la même chez le serveur, dans sa zone et chez chaque joueur.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraClockTest, "Aelyra.Reseau.Heure", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraClockTest::RunTest(const FString&)
{
	UAelyraSettings* Settings = GetMutableDefault<UAelyraSettings>();
	TGuardValue<TMap<FName, FAelyraMap>> Before(Settings->Maps, {});
	FAelyraMap& Chart = Settings->Maps.Add(TEXT("Entry"));
	Chart.Origin = FVector(1280, -1290, 107);
	Chart.Yaw = 90;
	Chart.Zone = TEXT("orea_quay");

	UE::Net::FScopedTestSettings Scoped;
	UE::Net::FTestWorlds Worlds(Map, Mode);
	Worlds.SetTickInSeconds(1.f / 60);
	FPair One;
	if (!Join(*this, Worlds, One)) return false;
	const AAelyraGameState* Theirs = AAelyraGameState::Get(Worlds.Server.GetWorld());
	const AAelyraGameState* Ours = AAelyraGameState::Get(Worlds.Clients[0].GetWorld());
	if (!TestTrue(TEXT("chacun a son état du monde"), Theirs && Ours && Theirs != Ours)) return false;
	auto Real = [] { return double((FDateTime::UtcNow() - FDateTime(1970, 1, 1)).GetTotalSeconds()); };
	Worlds.TickAll(60);

	// Un essai fait passer les images plus vite que l'horloge du PC : le monde prend de l'avance, et personne ne doit l'en ramener.
	const double Ahead = Theirs->ServerUtc() - Real();
	TestTrue(TEXT("heure du serveur, au plus en avance du temps joué"), Ahead > -.3 && Ahead < Worlds.Server.GetWorld()->GetTimeSeconds() + .3);
	TestTrue(FString::Printf(TEXT("même heure chez le joueur, à %.3f s près"), Ours->ServerUtc() - Theirs->ServerUtc()), FMath::Abs(Ours->ServerUtc() - Theirs->ServerUtc()) < .1);
	const aelyra::Realm* Zone = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld())->GetRealm();
	TestTrue(TEXT("même heure dans la zone, à un pas près"), FMath::Abs(Zone->epoch + Zone->now() - Theirs->ServerUtc()) < .11);

	// Le PC a mis du temps à rendre la main : le monde a pris du retard, l'heure non.
	if (Ahead < 8)
	{
		const double Last = Theirs->ServerUtc();
		FPlatformProcess::Sleep(float(FMath::Max(0., Ahead) + 1.5));
		Worlds.TickAll(30);
		TestTrue(TEXT("l'heure a rattrapé le retard"), Theirs->ServerUtc() > Last + 1 && FMath::Abs(Theirs->ServerUtc() - Real()) < 1);
		TestTrue(TEXT("et le joueur l'a reçue"), FMath::Abs(Ours->ServerUtc() - Theirs->ServerUtc()) < .1);
		TestTrue(TEXT("la zone aussi"), FMath::Abs(Zone->epoch + Zone->now() - Theirs->ServerUtc()) < .11);
	}
	else AddError(TEXT("l'arrivée du joueur a pris trop d'images pour essayer le rattrapage"));

	// Dix mètres devant, sur une carte tournée d'un quart de tour : dix mètres vers le sud.
	const FVector Point(1000, 200, 50);
	TestTrue(TEXT("place dans le monde"), Ours->ToWorld(Point).Equals(FVector(1278, -1280, 107.5), .001));
	TestTrue(TEXT("et retour"), Ours->FromWorld(Ours->ToWorld(Point)).Equals(Point, .01));
	TestEqual(TEXT("zone de la carte"), Ours->ZoneAt(Point), FName(TEXT("orea_quay")));
	Settings->Maps.Reset();
	TestEqual(TEXT("carte non déclarée : aucune zone"), Ours->ZoneAt(Point), FName());
	TestTrue(TEXT("et des mètres tout simples"), Ours->ToWorld(Point).Equals(Point / 100, .001));
	return true;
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
	TestTrue(TEXT("le nouveau venu voit le sol déjà posé, au même endroit"), Seen(Late)->Grounds.Num() == 1 && FVector::Dist(Seen(Late)->Grounds[0].At, Spot) < 10);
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

	// Une image très longue tombe entre deux ordres. Unreal la recale lui-même, une fois : il n'en compte que 125 ms chez le joueur et
	// jusqu'à 219 chez le serveur (p.NetServerMaxMoveDeltaTimeScalar). Nos ordres, eux, n'ajoutent aucun recul.
	const int32 Even = Move->GetCorrections();
	int32 Jolted = Even;
	Unit->statuses.push_back({aelyra::St::Slow, .5, Realm->now() + .6, 0, Realm->now(), 0});
	for (int32 Tick = 0; Tick < 90; ++Tick)
	{
		One.Client->AddMovementInput(FVector(-1, 0, 0));
		Worlds.SetTickInSeconds(Tick == 12 ? .3f : 1.f / 60);
		Worlds.TickAll();
		if (Tick == 15) Jolted = Move->GetCorrections();
	}
	Worlds.TickAll(60);
	TestTrue(*FString::Printf(TEXT("image de 300 ms : %d recalage d'Unreal, puis aucun recul (%d corrections, écart %.1f cm)"), Jolted - Even, Move->GetCorrections() - Jolted, Gap()), Jolted <= Even + 1 && Move->GetCorrections() == Jolted && Gap() < 3);

	// Un client qui triche pour de bon : il retient le ralentissement jusqu'à en connaître la fin, puis annonce les deux ensemble. Le
	// serveur laisse quand même au premier le temps qui lui revient.
	Unit->statuses.push_back({aelyra::St::Slow, .5, Realm->now() + .25, 0, Realm->now(), 0});
	int32 Held = 0;
	for (int32 Tick = 0; Tick < 60; ++Tick)
	{
		if (Tick == 18)
			for (const double Walk : {Pace * .5, Pace})
			{
				FAelyraOrder Order;
				Order.Number = uint8(Move->GetOrder() + (Walk < Pace ? 1 : 2));
				Order.Walk = float(Walk);
				Order.Sprint = float(Realm->library.rules.sprint_of("axe"));
				Move->ClientOrder_Implementation(Order);
			}
		One.Client->AddMovementInput(FVector(1, 0, 0));
		TickApart(Worlds, Tick < 24, false);
		Held += One.Server->GetMovement()->GetWalk() < Pace * .6;
	}
	TestTrue(*FString::Printf(TEXT("ralentissement écourté par le client, tenu par le serveur (%d images)"), Held), Held >= 4);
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

	// Un client modifié se tait pendant la projection, puis esquive en mentant sur l'âge de son esquive. Quels que soient le moment et
	// le mensonge, la projection reste entière ; et plusieurs de ces esquives sont acceptées, sinon l'essai ne prouverait rien.
	FCharacterNetworkMoveDataContainer& Honest = Move->GetNetworkMoveDataContainer();
	for (const int32 Lie : {0, int32(MAX_uint16)})
	{
		FLyingMoves Lies{uint16(Lie)};
		int32 Dodged = 0;
		double Shortest = 1.e9;
		for (int32 Wait = 5; Wait < 13; ++Wait)
		{
			Worlds.TickAll(75);
			const FVector Struck = One.Server->GetActorLocation();
			One.Server->GetMovement()->Lunge(FVector(0, Wait % 2 ? -1200 : 1200, 0), .25f);
			for (int32 Tick = 0; Tick < 20 && !Move->IsLunging(); ++Tick) Worlds.TickAll();
			Worlds.TickAll(Wait);
			for (int32 Tick = 0; Tick < 7; ++Tick) TickApart(Worlds, false, true);
			Move->SetNetworkMoveDataContainer(Lies);
			Move->WantDodge(FVector(1, 0, 0));
			Worlds.TickAll(45);
			Move->SetNetworkMoveDataContainer(Honest);
			const FVector Moved = One.Server->GetActorLocation() - Struck;
			Shortest = FMath::Min(Shortest, FMath::Abs(Moved.Y));
			Dodged += Moved.X > Full * .8;
		}
		TestTrue(*FString::Printf(TEXT("âge d'esquive menti (%d) : %d esquives, projection jamais écourtée (%.0f cm)"), Lie, Dodged, Shortest), Dodged >= 3 && Shortest > 275);
	}
	Worlds.TickAll(75);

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

	// Esquive demandée alors qu'une entrave est déjà en route : le serveur la refuse, sans rien prendre. Le joueur revient à sa place
	// une fois, pas à chaque correction, et sa touche répond de nouveau dès la fin de l'entrave.
	Worlds.TickAll(75);
	const FVector Bound = One.Server->GetActorLocation();
	const double Kept = Unit->endurance;
	const int32 Quiet = Move->GetCorrections();
	Unit->statuses.push_back({aelyra::St::Root, 1, Realm->now() + .5, 0, Realm->now(), 0});
	TestTrue(TEXT("esquive demandée sans savoir"), One.Client->GetCombat()->Dodge(FVector(1, 0, 0)));
	double Strayed = 0;
	for (int32 Tick = 0; Tick < 50; ++Tick)
	{
		TickLate(Worlds, 3);
		if (Tick > 12) Strayed = FMath::Max(Strayed, FVector::Dist2D(Bound, One.Client->GetActorLocation()));
	}
	CatchUp(Worlds, 3);
	TestTrue(TEXT("refusée : ni pas ni endurance perdue chez le serveur"), FVector::Dist2D(Bound, One.Server->GetActorLocation()) < 1 && Unit->endurance >= Kept);
	TestTrue(*FString::Printf(TEXT("le joueur est revenu à sa place (%.1f cm) sans rejouer son esquive (%d corrections)"), Strayed, Move->GetCorrections() - Quiet), Strayed < 3 && Move->GetCorrections() - Quiet <= 3);
	TestTrue(TEXT("la touche répond"), One.Client->GetCombat()->Dodge(FVector(1, 0, 0)));
	Worlds.TickAll(45);
	TestNearlyEqual(TEXT("et l'esquive suivante est entière"), FVector::Dist2D(Bound, One.Server->GetActorLocation()), Full, 25.0);

	// Touche pressée au moment où une projection arrive : les deux côtés tombent toujours d'accord, et la touche n'est jamais perdue.
	for (int32 Row = 0; Row < 16; ++Row)
	{
		const int32 Offset = Row % 8;
		Worlds.TickAll(75);
		const int32 Count = Move->GetCorrections();
		One.Server->GetMovement()->Lunge(FVector(0, Row % 2 ? 800 : -800, 0), .2f);
		for (int32 Tick = 0; Tick < 45; ++Tick)
		{
			if (Tick == Offset) One.Client->GetCombat()->Dodge(FVector(1, 0, 0));
			TickLate(Worlds, 3);
		}
		CatchUp(Worlds, 3);
		Worlds.TickAll(30);
		TestTrue(*FString::Printf(TEXT("esquive demandée %d images après une projection : %d corrections, écart %.1f cm"), Offset, Move->GetCorrections() - Count, Gap()), Move->GetCorrections() == Count && Gap() < 3);
		TestTrue(TEXT("la touche répond ensuite"), One.Client->GetCombat()->CanDodge());
	}

	// Le corps sort de la zone alors que deux ordres sont en route : il s'arrête des deux côtés, puis repart à l'allure des règles.
	Worlds.TickAll(75);
	Unit->statuses.push_back({aelyra::St::Slow, .5, Realm->now() + .1, 0, Realm->now(), 0});
	for (int32 Tick = 0; Tick < 6; ++Tick) { One.Client->AddMovementInput(FVector(1, 0, 0)); TickLate(Worlds, 6); }
	One.Server->GetMovement()->Lunge(FVector(-900, 0, 0), .3f);
	One.Server->GetMovement()->Forget();
	TestTrue(TEXT("arrêt immédiat chez le serveur"), One.Server->GetMovement()->GetWalk() <= 0 && !One.Server->GetMovement()->IsLunging());
	for (int32 Tick = 0; Tick < 45; ++Tick) TickLate(Worlds, 6);
	CatchUp(Worlds, 6);
	Worlds.TickAll(30);
	TestTrue(*FString::Printf(TEXT("puis même allure des deux côtés (%.0f et %.0f cm/s, écart %.1f cm)"), Move->GetWalk(), One.Server->GetMovement()->GetWalk(), Gap()),
		FMath::IsNearlyEqual(double(Move->GetWalk()), Pace, 1.) && FMath::IsNearlyEqual(double(One.Server->GetMovement()->GetWalk()), Pace, 1.) && !Move->IsLunging() && Gap() < 3);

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
		TestTrue(TEXT("la course demandée après le décalage tient toujours"), Move->GetMaxSpeed() > Move->GetWalk() * 1.1);
		Move->Sprint(false);
		TestTrue(*FString::Printf(TEXT("la correction a bien eu lieu, et n'en entraîne pas d'autres (%d)"), Move->GetCorrections() - Count), Move->GetCorrections() > Count && Move->GetCorrections() - Count <= 3);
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

// Un écran rapide réunit plusieurs images dans un pas, des images irrégulières tombent entre deux envois : les mêmes exigences qu'à 60.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraRateTest, "Aelyra.Reseau.Cadences", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraRateTest::RunTest(const FString&)
{
	struct FRate { int32 Fps; double Unsteady; };
	const FRate Rates[] = {{144, 0}, {90, .1}, {60, .05}, {30, 0}};
	const aelyra::Rules& Rules = FAelyraData::Get()->reference.rules;
	const double Full = Rules.dodge_distance * AelyraNative::Meter;
	for (const FRate& Rate : Rates)
	{
		UE::Net::FScopedTestSettings Settings;
		UE::Net::FTestWorlds Worlds(Map, Mode);
		Worlds.SetTickInSeconds(1.f / 60);
		FPair One;
		if (!Join(*this, Worlds, One)) return false;
		const aelyra::Realm* Realm = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld())->GetRealm();
		aelyra::Unit* Unit = const_cast<aelyra::Unit*>(Realm->unit(One.Client->GetCombat()->Id));
		UAelyraMovementComponent* Move = One.Client->GetMovement();
		auto Gap = [&] { return FVector::Dist2D(One.Client->GetActorLocation(), One.Server->GetActorLocation()); };
		int32 Beat = 0;
		auto Next = [&] { Worlds.SetTickInSeconds(float((1 + Rate.Unsteady * FMath::Sin(++Beat * 2.4)) / Rate.Fps)); };
		auto Frames = [&](double Seconds) { return FMath::RoundToInt(float(Seconds * Rate.Fps)); };
		auto Calm = [&](double Seconds) { for (int32 Left = Frames(Seconds); Left > 0; --Left) { Next(); Worlds.TickAll(); } };
		One.Server->TeleportTo(FVector(-550, -2000, 100), FRotator::ZeroRotator);  // au large : l'essai parcourt 20 m vers l'ouest
		Loosen(Worlds);
		Calm(1);

		// Courir en rond, ralenti, figé, projeté, en esquivant entre-temps, avec 50 ms de retard dans chaque sens.
		const uint32 Lag = uint32(FMath::Max(2, Frames(.05)));
		const int32 Turn = Frames(2);
		const int32 Before = Move->GetCorrections();
		int32 Dodged = 0;
		for (int32 Tick = 0; Tick < Turn * 4; ++Tick)
		{
			const double Angle = Tick * 1.2 / Rate.Fps;
			const int32 At = Tick % Turn;
			One.Client->AddMovementInput(FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0));
			Move->Sprint(At > Turn / 2);
			if (At == 0) Unit->statuses.push_back({aelyra::St::Slow, .5, Realm->now() + .2, 0, Realm->now(), 0});
			if (At == Frames(.5)) Unit->staggered_until = Realm->now() + .15;
			if (At == Frames(.9)) One.Server->GetMovement()->Lunge(FVector(-700, 300, 0), .2f);
			if (At == Frames(1.4)) Dodged += One.Client->GetCombat()->Dodge(FVector(0, 1, 0));
			Next();
			TickLate(Worlds, Lag);
		}
		Move->Sprint(false);
		CatchUp(Worlds, Lag);
		Calm(1);
		TestTrue(*FString::Printf(TEXT("%d images par seconde : %d esquives, %d corrections, écart %.1f cm"), Rate.Fps, Dodged, Move->GetCorrections() - Before, Gap()), Dodged == 4 && Move->GetCorrections() == Before && Gap() < 3);

		// Une esquive part dans l'image même : le serveur la voit toujours après la même attente, à toutes les phases d'envoi.
		int32 Soonest = MAX_int32, Latest = 0;
		for (int32 Idle = 0; Idle < 5; ++Idle)
		{
			Calm(1.2);
			for (int32 Left = Idle; Left > 0; --Left) { Next(); Worlds.TickAll(); }
			TestTrue(TEXT("esquive demandée"), One.Client->GetCombat()->Dodge(FVector(Idle % 2 ? 1 : -1, 0, 0)));
			int32 Waited = 0;
			for (; Waited < 30 && !One.Server->GetMovement()->IsLunging(); ++Waited) { Next(); Worlds.TickAll(); }
			Soonest = FMath::Min(Soonest, Waited);
			Latest = FMath::Max(Latest, Waited);
		}
		TestTrue(*FString::Printf(TEXT("%d images par seconde : esquive vue par le serveur après %d à %d images"), Rate.Fps, Soonest, Latest), Soonest == Latest && Latest < 5);

		// Esquive dont se perdent le dernier pas d'avant, le premier paquet ou les trois premiers, à l'arrêt puis en marche.
		for (int32 Case = 0; Case < 18; ++Case)
		{
			const bool bWalks = Case >= 9;
			auto Step = [&](bool bLost) { if (bWalks) One.Client->AddMovementInput(FVector(1, 0, 0)); Next(); TickApart(Worlds, false, bLost); };
			Calm(.8);
			for (int32 Left = Frames(.4) + Case % 9 / 3; Left > 0; --Left) Step(false);
			const FVector From = One.Server->GetActorLocation();
			const int32 Count = Move->GetCorrections(), Lost = Case % 3;
			if (Lost == 0) Step(true);
			TestTrue(TEXT("esquive demandée"), One.Client->GetCombat()->Dodge(bWalks ? FVector(0, Case % 2 ? 1 : -1, 0) : FVector(Case % 2 ? 1 : -1, 0, 0)));
			for (int32 Tick = 0; Tick < Lost * 2 - 1; ++Tick) Step(true);
			for (int32 Left = Frames(.6); Left > 0; --Left) Step(false);
			Calm(.3);
			if (!bWalks) TestNearlyEqual(*FString::Printf(TEXT("%d images par seconde, cas %d : esquive entière"), Rate.Fps, Case), FVector::Dist2D(From, One.Server->GetActorLocation()), Full, 4.0);
			TestTrue(*FString::Printf(TEXT("%d images par seconde, cas %d : %d corrections, écart %.1f cm"), Rate.Fps, Case, Move->GetCorrections() - Count, Gap()), Move->GetCorrections() == Count && Gap() < 3);
		}
	}
	return !HasAnyErrors();
}

// Choisir son héros, sa voie et son nom avant de recevoir un corps, puis garder ce corps quand l'arme change d'école.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraEnterTest, "Aelyra.Reseau.Entrer", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraEnterTest::RunTest(const FString&)
{
	const TGuardValue<bool> Asks(GetMutableDefault<AAelyraGameMode>()->bChoose, true);
	UE::Net::FScopedTestSettings Settings;
	UE::Net::FTestWorlds Worlds(Map, Mode);
	Worlds.SetTickInSeconds(1.f / 60);
	if (!TestTrue(TEXT("deux clients se connectent"), Worlds.CreateAndConnectClient() && Worlds.CreateAndConnectClient())) return false;
	auto Mine = [&](int32 Row) { return Cast<AAelyraPlayerController>(Worlds.Clients[Row].GetWorld()->GetFirstPlayerController()); };
	auto Theirs = [&](int32 Row) { return Cast<AAelyraPlayerController>(Worlds.GetServerPlayerControllerOfClient(uint32(Row))); };
	if (!TestTrue(TEXT("chacun sait qu'il doit choisir"), Worlds.TickAllUntil([&] { return Mine(0) && Mine(1) && Mine(0)->GetProfile()->bChoosing && Mine(1)->GetProfile()->bChoosing; }, 1.f / 60, 600))) return false;
	AAelyraPlayerController* Player = Theirs(0);
	AAelyraGameMode* Rules = Worlds.Server.GetWorld()->GetAuthGameMode<AAelyraGameMode>();
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(Worlds.Server.GetWorld());
	if (!TestTrue(TEXT("le serveur les attend"), Player && Theirs(1) && Rules && Zone && Zone->GetRealm())) return false;

	// Sans corps, pas moyen de forcer l'entrée, ni de regarder ailleurs, ni par les yeux d'un autre.
	Mine(0)->ServerRestartPlayer();
	Mine(0)->ServerSetSpectatorLocation(FVector(90000, 0, 0), FRotator::ZeroRotator);
	Mine(0)->ServerViewNextPlayer();
	Worlds.TickAll(20);
	FVector Eyes;
	FRotator Turn;
	Player->GetPlayerViewPoint(Eyes, Turn);
	TestTrue(TEXT("pas de corps sans choix"), !Player->GetPawn() && !Theirs(1)->GetPawn());
	TestTrue(*FString::Printf(TEXT("le serveur ne regarde pas où il prétend être (%s)"), *Eyes.ToCompactString()), Eyes.Size() < 50000);
	TestFalse(TEXT("ni par les yeux d'un autre"), Rules->CanSpectate(Player, Theirs(1)->PlayerState));

	FString Why;
	FName What;
	auto Try = [&](AAelyraPlayerController* Who, FName Founder, FName Voie, const FString& Name, const TArray<uint8>& Look = {})
	{
		Worlds.TickAll(30);  // une demi-seconde : au-delà du délai entre deux essais
		Why.Reset();
		What = NAME_None;
		return Rules->Admit(Who, Founder, Voie, Name, Look, Why, What);
	};
	struct FRefusal { FName Founder, Voie; FString Name; TArray<uint8> Look; FName Code; };
	const FRefusal Refusals[] = {{TEXT("dragon"), TEXT("Yin"), TEXT("Ilane"), {}, TEXT("class")}, {NAME_None, TEXT("Yin"), TEXT("Ilane"), {}, TEXT("class")}, {TEXT("bow"), TEXT("neige"), TEXT("Ilane"), {}, TEXT("voie")},
		{TEXT("bow"), TEXT("Yin"), TEXT("Ilane"), {1, 2, 3}, TEXT("look")}, {TEXT("bow"), TEXT("Yin"), TEXT(" a "), {}, TEXT("short")}, {TEXT("bow"), TEXT("Yin"), FString::ChrN(21, TEXT('a')), {}, TEXT("long")},
		{TEXT("bow"), TEXT("Yin"), FString(TEXT("Ila")) + TCHAR(0x202E) + TEXT("ne"), {}, TEXT("letters")}, {TEXT("bow"), TEXT("Yin"), TEXT("relisène"), {}, TEXT("reserved")}};
	for (const FRefusal& Row : Refusals)
		TestTrue(*FString::Printf(TEXT("refusé, code %s, reçu %s : %s"), *Row.Code.ToString(), *What.ToString(), *Why), !Try(Player, Row.Founder, Row.Voie, Row.Name, Row.Look) && What == Row.Code && !Why.IsEmpty() && !Player->GetPawn() && Player->GetProfile()->bChoosing);
	TestTrue(TEXT("deux essais coup sur coup : le second attend"), !Rules->Admit(Player, TEXT("bow"), TEXT("Yin"), TEXT("Ilane"), {}, Why, What) && What == TEXT("slow"));

	// Le choix, tel qu'un client l'envoie.
	Worlds.TickAll(30);
	Mine(0)->GetProfile()->Enter(TEXT("bow"), TEXT("Yin"), TEXT("  ilane  d\u2019Oréa "), {});
	const bool bIn = Worlds.TickAllUntil([&]
	{
		const AAelyraCharacter* Body = Cast<AAelyraCharacter>(Mine(0)->GetPawn());
		return Body && Body->GetCombat()->Id && !Body->Guise.School.IsNone() && !Mine(0)->GetProfile()->bChoosing;
	}, 1.f / 60, 600);
	AAelyraCharacter* Body = Cast<AAelyraCharacter>(Player->GetPawn());
	if (!TestTrue(TEXT("il entre"), bIn && Body)) return false;
	const FAelyraGuise& Shown = Cast<AAelyraCharacter>(Mine(0)->GetPawn())->Guise;
	TestTrue(TEXT("avec le héros et l'école choisis"), Shown.Hero == TEXT("bow") && Shown.School == TEXT("bow") && Shown.Look.IsEmpty());
	TestEqual(TEXT("sous un nom mis au propre"), Player->PlayerState->GetPlayerName(), FString(TEXT("Ilane d'Oréa")));
	TestTrue(TEXT("et sur sa voie"), Worlds.TickAllUntil([&] { return Mine(0)->GetProfile()->Voie == TEXT("Yin"); }, 1.f / 60, 120));
	TestTrue(TEXT("on n'entre pas deux fois"), !Try(Player, TEXT("axe"), TEXT("Kwang"), TEXT("Autre")) && What == TEXT("busy"));
	TestTrue(TEXT("un nom trop proche est pris"), !Try(Theirs(1), TEXT("axe"), TEXT("Kwang"), TEXT("llane d'Oréa")) && What == TEXT("taken"));
	TestTrue(*FString::Printf(TEXT("l'autre entre (%s)"), *Why), Try(Theirs(1), TEXT("axe"), TEXT("Kwang"), TEXT("Sorane")));

	// L'arme change d'école, le corps reste. L'autre joueur voit les deux ensemble.
	const aelyra::Library* Data = FAelyraData::Get();
	aelyra::Realm* Realm = const_cast<aelyra::Realm*>(Zone->GetRealm());
	const std::string& Staff = Data->starters.at("staff").at("weapon");
	std::string Error;
	TestTrue(TEXT("un bâton dans le sac"), Realm->ledger.apply({{"", Realm->hero(Body->GetCombat()->Id)->record->bag(), Staff, 1, "essai"}}, Error));
	Mine(0)->GetProfile()->Request(TEXT("equip"), {AelyraNative::ToString(Staff)});
	const uint32 Id = Body->GetCombat()->Id;
	auto Seen = [&]() -> const AAelyraCharacter*
	{
		for (TActorIterator<AAelyraCharacter> It(Worlds.Clients[1].GetWorld()); It; ++It) if (It->GetCombat()->Id == Id) return *It;
		return nullptr;
	};
	TestTrue(TEXT("l'école suit l'arme, chez l'autre aussi"), Worlds.TickAllUntil([&] { return Seen() && Seen()->Guise.School == TEXT("staff"); }, 1.f / 60, 300));
	TestTrue(TEXT("le héros reste le même"), Body->Guise.Hero == TEXT("bow") && Seen() && Seen()->Guise.Hero == TEXT("bow") && Seen()->Shape() == TEXT("bow"));
	return !HasAnyErrors();
}
#endif
