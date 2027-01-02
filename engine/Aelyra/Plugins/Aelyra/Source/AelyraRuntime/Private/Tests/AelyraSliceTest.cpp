// La tranche complète dans un vrai monde Unreal, sans écran : marcher, courir, esquiver, parler, ouvrir, combattre, tomber.
#if WITH_DEV_AUTOMATION_TESTS
#include "AelyraStage.h"
#include "AelyraTrial.h"
#include "AelyraBundleProp.h"
#include "AelyraFocusComponent.h"
#include "AelyraHUD.h"
#include "AelyraGameMode.h"
#include "AelyraMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/DamageType.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Interface/AelyraEcrans.h"
#include "Interface/AelyraReglages.h"
#include "Tickable.h"

using namespace AelyraTests;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraDataTest, "Aelyra.Donnees", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraDataTest::RunTest(const FString&)
{
	const aelyra::Library* Data = FAelyraData::Get();
	if (!TestNotNull(TEXT("les données se chargent"), Data)) { AddError(FAelyraData::Error()); return false; }
	TestTrue(TEXT("des classes"), Data->starters.size() >= 5);
	TestTrue(TEXT("des quêtes"), Data->story.quests().size() > 20);
	TestEqual(TEXT("vingt pas par seconde"), Data->reference.rules.tick_hz, 20);
	// Un jeu livré peut rendre « WEAPON » pour « weapon » : la casse perdue doit se retrouver.
	TestTrue(TEXT("identifiant toujours en minuscules"), AelyraNative::ToStd(FName(TEXT("WEAPON"))) == "weapon" && AelyraNative::ToStd(FName(TEXT("Q_First"))) == "q_first");
	for (const auto& Voie : Data->voies) TestTrue(TEXT("voie écrite comme dans l'histoire"), AelyraNative::ToStd(FName(*AelyraNative::ToString(Voie.first).ToUpper())) == Voie.first);
	TestTrue(TEXT("aucun nom"), AelyraNative::ToStd(FName(TEXT("none"))).empty());
	TestTrue(TEXT("nom lisible"), FAelyraData::NpcName(TEXT("maelys")).ToString().Equals(TEXT("Relisène")));
	// Noms de joueurs : ni caractère invisible, ni sens de lecture renversé, ni longueur sans fin.
	TestTrue(TEXT("nom gardé tel quel"), AAelyraGameMode::CleanName(TEXT("Maëlys d'Oréa")).Equals(TEXT("Maëlys d'Oréa")));
	TestTrue(TEXT("caractères cachés retirés"), AAelyraGameMode::CleanName(FString(TEXT(" To")) + TCHAR(0x200B) + TCHAR(0x202E) + TCHAR(0x0A) + TCHAR(0x0301) + TEXT("van  Lu ")).Equals(TEXT("Tovan Lu")));
	TestTrue(TEXT("remplissage invisible retiré : deux joueurs n'affichent pas le même nom"), AAelyraGameMode::CleanName(FString(TEXT("Micka")) + TCHAR(0x3164)).Equals(TEXT("Micka")) && AAelyraGameMode::CleanName(FString::ChrN(5, TCHAR(0x3164))).IsEmpty());
	TestTrue(TEXT("lettres jumelles d'un autre alphabet retirées"), AAelyraGameMode::CleanName(FString::ChrN(1, TCHAR(0x041C)) + TEXT("icka")).Equals(TEXT("icka")));
	// Deux noms qui se confondent à l'écran comptent pour un seul : le second arrivé reçoit un numéro.
	TestTrue(TEXT("n à apostrophe retiré : il s'écrirait comme deux lettres"), AAelyraGameMode::CleanName(TEXT("O\u0149eil")).Equals(TEXT("Oeil")));
	TestTrue(TEXT("une seule apostrophe, un seul D barré"), AAelyraGameMode::CleanName(TEXT("Maëlys d\u2019Oréa")).Equals(TEXT("Maëlys d'Oréa")) && AAelyraGameMode::CleanName(TEXT("\u00D0arion")).Equals(TEXT("\u0110arion")));
	struct FNames { const TCHAR *One, *Other; };
	const FNames Twins[] = {{TEXT("Ilan"), TEXT("llan")}, {TEXT("TOVAN"), TEXT("tovan")}, {TEXT("Zo0"), TEXT("zOO")}, {TEXT("Arno"), TEXT("Amo")}, {TEXT("Tovan1"), TEXT("Tovanl")},
		{TEXT("\u00C9lian"), TEXT("\u00E9lian")}, {TEXT("\u0160ara"), TEXT("\u0161ara")}, {TEXT("\u017Dora"), TEXT("\u017Eora")}, {TEXT("\u0178ann"), TEXT("\u00FFann")}, {TEXT("Li\u0131a"), TEXT("Liia")}, {TEXT("\u0132sa"), TEXT("ijsa")}, {TEXT("Vvan"), TEXT("Wan")}, {TEXT("\u00CDlan"), TEXT("\u013Alan")}};
	const FNames Apart[] = {{TEXT("Tovan"), TEXT("Tovar")}, {TEXT("Elian"), TEXT("\u00C9lian")}, {TEXT("Tovan"), TEXT("Tovan 2")}, {TEXT("Ana"), TEXT("Anna")}};
	for (const FNames& Pair : Twins) TestTrue(*FString::Printf(TEXT("%s et %s se confondent"), Pair.One, Pair.Other), AAelyraGameMode::LooksLike(Pair.One, Pair.Other));
	for (const FNames& Pair : Apart) TestFalse(*FString::Printf(TEXT("%s et %s se distinguent"), Pair.One, Pair.Other), AAelyraGameMode::LooksLike(Pair.One, Pair.Other));
	TestEqual(TEXT("vingt lettres au plus"), AAelyraGameMode::CleanName(FString::ChrN(300, TEXT('a'))).Len(), 20);
	TestTrue(TEXT("rien de montrable"), AAelyraGameMode::CleanName(TEXT("\t   ")).IsEmpty());
	// Le nom choisi à l'accueil : mis au propre ou refusé, jamais changé en silence.
	struct FWanted { const TCHAR *Name, *Code, *Clean; };
	const FWanted Choices[] = {{TEXT("  maëlys  d\u2019oréa "), TEXT(""), TEXT("Maëlys d'oréa")}, {TEXT("\u00E9lian"), TEXT(""), TEXT("\u00C9lian")}, {TEXT("\u017Eora"), TEXT(""), TEXT("\u017Dora")}, {TEXT("\u00FFann"), TEXT(""), TEXT("\u0178ann")},
		{TEXT("\u00F0arion"), TEXT(""), TEXT("\u0110arion")}, {TEXT("Ab3c"), TEXT(""), TEXT("Ab3c")}, {TEXT("ab"), TEXT("short"), nullptr}, {TEXT("    a   "), TEXT("short"), nullptr}, {TEXT("abcdefghijklmnopqrstu"), TEXT("long"), nullptr},
		{TEXT("3abc"), TEXT("letters"), nullptr}, {TEXT("ab12"), TEXT("letters"), nullptr}, {TEXT("abc-"), TEXT("letters"), nullptr}, {TEXT("ab -cd"), TEXT("letters"), nullptr}, {TEXT("'abc"), TEXT("letters"), nullptr}, {TEXT("a\u200Bbcd"), TEXT("letters"), nullptr},
		{TEXT("e\u0301lian"), TEXT("letters"), nullptr}, {TEXT("\u041Cicka"), TEXT("letters"), nullptr}, {TEXT("ab\tcd"), TEXT("letters"), nullptr}};
	for (const FWanted& Row : Choices)
	{
		FString Clean;
		const FName Code = AAelyraGameMode::CheckName(Row.Name, Clean);
		TestTrue(*FString::Printf(TEXT("nom choisi « %s » : code %s, devenu « %s »"), Row.Name, *Code.ToString(), *Clean), Code == FName(Row.Code) && (!Row.Clean || Clean.Equals(Row.Clean)));
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraMoveTest, "Aelyra.Deplacement", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraMoveTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this)) return false;
	AAelyraCharacter* Hero = Scene.Hero;
	const aelyra::Library* Data = FAelyraData::Get();
	const double Pace = Scene.Zone->GetRealm()->pace(Hero->GetCombat()->Id) * AelyraNative::Meter;
	TestTrue(TEXT("debout sur le sol"), Hero->GetMovement()->IsMovingOnGround());
	TestNearlyEqual(TEXT("pieds au sol"), Hero->Feet().Z, 0.0, 5.0);

	auto Run = [&](float Seconds)
	{
		const FVector From = Hero->GetActorLocation();
		for (float Left = Seconds; Left > 0; Left -= Frame) { Hero->AddMovementInput(FVector(-1, 0, 0)); Scene.Wrapper.TickTestWorld(Frame); }
		return FVector::Dist2D(From, Hero->GetActorLocation());
	};
	Run(.5f);
	const double Walked = Run(1);
	TestNearlyEqual(TEXT("vitesse de marche venue des règles"), Walked, Pace, Pace * .05);
	Hero->GetMovement()->Sprint(true);
	Run(.5f);
	const double Ran = Run(1), Rate = Data->rules.sprint_of("axe");
	TestNearlyEqual(TEXT("vitesse de course de la hache"), Ran, Pace * Rate, Pace * .06);
	Hero->GetMovement()->Sprint(false);
	Scene.Pass(1);
	TestTrue(TEXT("s'arrête"), Hero->GetVelocity().Size2D() < 1);

	// Esquive : distance exacte, endurance payée, invulnérable un instant, recharge respectée.
	const aelyra::Rules& Rules = Data->reference.rules;
	const FVector From = Hero->GetActorLocation();
	const double Before = Scene.Unit()->endurance;
	TestTrue(TEXT("debout, on peut sauter"), Hero->CanJump());
	TestTrue(TEXT("esquive acceptée"), Hero->GetCombat()->Dodge(FVector(0, 1, 0)));
	Scene.Wrapper.TickTestWorld(Frame);
	TestFalse(TEXT("pas de saut pendant l'esquive"), Hero->CanJump());
	Scene.Pass(.05f);
	TestTrue(TEXT("invulnérable au départ"), Scene.Unit()->has(aelyra::St::Invulnerable));
	TestTrue(TEXT("l'esquive coûte de l'endurance"), Scene.Unit()->endurance < Before - Rules.dodge_cost + 1);
	TestFalse(TEXT("pas deux esquives à la fois"), Hero->GetCombat()->Dodge(FVector(0, 1, 0)));
	Scene.Pass(float(Rules.dodge_duration) + .3f);
	TestNearlyEqual(TEXT("distance d'esquive"), FVector::Dist2D(From, Hero->GetActorLocation()), Rules.dodge_distance * AelyraNative::Meter, 25.0);
	TestTrue(TEXT("dans la bonne direction"), Hero->GetActorLocation().Y > From.Y + 100);

	// Refusée par les règles alors que l'écran la croyait permise : elle ne coûte rien, et la touche répond dès la fin de l'entrave.
	Scene.Pass(1.5f);
	const FVector Bound = Hero->GetActorLocation();
	const double Kept = Scene.Unit()->endurance, Now = Scene.Zone->GetRealm()->now();
	Scene.Edit(Hero)->statuses.push_back({aelyra::St::Root, 1, Now + .2, 0, Now, 0});
	TestTrue(TEXT("esquive demandée sans savoir"), Hero->GetCombat()->Dodge(FVector(0, -1, 0)));
	Scene.Pass(.1f);
	TestFalse(TEXT("entravé : pas de saut"), Hero->CanJump());
	TestTrue(TEXT("entravé : ni pas ni endurance perdue"), FVector::Dist2D(Bound, Hero->GetActorLocation()) < 1 && Scene.Unit()->endurance >= Kept);
	Scene.Pass(.3f);
	TestTrue(TEXT("libre : la touche répond tout de suite"), Hero->GetCombat()->Dodge(FVector(0, -1, 0)));
	Scene.Pass(float(Rules.dodge_duration) + .3f);
	TestNearlyEqual(TEXT("et l'esquive est entière"), FVector::Dist2D(Bound, Hero->GetActorLocation()), Rules.dodge_distance * AelyraNative::Meter, 25.0);
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraSliceTest, "Aelyra.Tranche", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraSliceTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this)) return false;
	AAelyraCharacter* Hero = Scene.Hero;
	UAelyraProfileComponent* Profile = Scene.Player->GetProfile();
	UAelyraFocusComponent* Focus = Scene.Player->GetFocusFinder();
	const aelyra::Library* Data = FAelyraData::Get();
	TestTrue(TEXT("profil recopié"), Profile->Revision > 0 && Profile->Gold == Data->starting_gold && Profile->Class == TEXT("axe"));
	TestTrue(TEXT("sans conviction, comme dans l'histoire"), Profile->State().lean == "none" && Profile->State().voie == "Kwang");
	TestTrue(TEXT("techniques du niveau 1"), Profile->AbilityViews().Num() > 0 && Profile->AbilityViews().Num() == int32(Scene.Unit()->stats.abilities.size()));

	// Parler.
	const AAelyraFixture* Tovan = Scene.Find(TEXT("npc_tovan"));
	const AAelyraFixture* Chest = Scene.Find(TEXT("chest_refuge"));
	const AAelyraFixture* Door = Scene.Find(TEXT("door_refuge"));
	if (!TestTrue(TEXT("PNJ, coffre et porte posés"), Tovan && Chest && Door)) return false;
	Profile->Request(TEXT("use"), {TEXT("npc_tovan")});
	Scene.Pass(.1f);
	TestTrue(TEXT("trop loin pour parler"), Profile->With.IsNone());
	TestTrue(TEXT("marcher jusqu'à Tovan"), Scene.Walk(Tovan->GetActorLocation(), 180));
	Scene.Pass(.2f);
	TestEqual(TEXT("invite devant Tovan"), Focus->Current.Target, FString(TEXT("npc_tovan")));
	Scene.Player->Interact();
	Scene.Pass(.1f);
	TestEqual(TEXT("conversation ouverte"), Profile->With, FName(TEXT("npc_tovan")));
	TestTrue(TEXT("Tovan propose sa quête"), Profile->Talk().ContainsByPredicate([](const FAelyraTopic& T) { return T.Quest == TEXT("q_first") && T.Step.IsNone(); }));
	Profile->Request(TEXT("accept"), {TEXT("q_first")});
	Scene.Pass(.1f);
	TestTrue(TEXT("quête acceptée"), Profile->Active.ContainsByPredicate([](const FAelyraActiveQuest& Q) { return Q.Quest == TEXT("q_first") && Q.Step == TEXT("chest"); }));
	TestTrue(TEXT("journal rempli"), Profile->Journal().ContainsByPredicate([](const FAelyraQuestView& V) { return V.Quest == TEXT("q_first") && V.Status == EAelyraQuestStatus::Active && !V.Objective.IsEmpty(); }));

	// Ouvrir le coffre.
	TestTrue(TEXT("marcher jusqu'au coffre"), Scene.Walk(Chest->GetActorLocation(), 150));
	Scene.Pass(.2f);
	TestEqual(TEXT("invite devant le coffre"), Focus->Current.Target, FString(TEXT("chest_refuge")));
	Scene.Player->Interact();
	Scene.Pass(.1f);
	TestEqual(TEXT("coffre ouvert"), Profile->With, FName(TEXT("chest_refuge")));
	Scene.Pass(float(Data->rules.chest_open) + .1f);
	TestNearlyEqual(TEXT("couvercle levé"), Chest->Opening(), 1.f, .001f);
	TestTrue(TEXT("le coffre fait avancer la quête"), Profile->Active.ContainsByPredicate([](const FAelyraActiveQuest& Q) { return Q.Quest == TEXT("q_first") && Q.Step == TEXT("origin"); }));
	Profile->Request(TEXT("deposit"), {TEXT("or"), TEXT("5")});
	Scene.Pass(.1f);
	TestTrue(TEXT("or déposé, rien de créé ni perdu"), Profile->Account == 5 && Profile->Gold == Data->starting_gold - 5);

	// Répondre.
	TestTrue(TEXT("revenir vers Tovan"), Scene.Walk(Tovan->GetActorLocation(), 180));
	Scene.Pass(.2f);
	Scene.Player->Interact();
	Scene.Pass(.1f);
	const TArray<FAelyraEntry> Entries = Scene.Player->Entries();
	TestTrue(TEXT("trois réponses possibles"), Entries.Num() >= 3);
	Profile->Request(TEXT("answer"), {TEXT("q_first"), TEXT("origin"), TEXT("guard")});
	Scene.Pass(.1f);
	TestTrue(TEXT("quête terminée"), Profile->Done.Contains(TEXT("q_first")));
	const int64 Paid = Profile->Gold;
	Profile->Request(TEXT("answer"), {TEXT("q_first"), TEXT("origin"), TEXT("guard")});
	Scene.Pass(.1f);
	TestEqual(TEXT("la récompense ne tombe qu'une fois"), Profile->Gold, Paid);

	// Ouvrir la porte : fermée elle bloque, ouverte elle laisse passer.
	const FVector Way = Door->GetActorLocation();
	TestTrue(TEXT("marcher jusqu'à la porte"), Scene.Walk(Way - FVector(150, 0, 0), 30));
	Scene.Pass(1.1f);
	TestTrue(TEXT("s'éloigner ferme la conversation"), Profile->With.IsNone());
	TestFalse(TEXT("la porte fermée arrête le corps"), Scene.Walk(Way + FVector(200, 0, 0), 60, 2));
	Profile->Request(TEXT("use"), {TEXT("door_refuge")});
	Scene.Pass(.1f);
	TestTrue(TEXT("porte ouverte pour tous"), Door->Thing->bOpen);
	Scene.Walk(Way - FVector(150, 0, 0), 30);
	Scene.Pass(float(Data->rules.door_swing) + .1f);
	TestNearlyEqual(TEXT("battant au bout de sa course"), Door->Opening(), 1.f, .001f);
	TestTrue(TEXT("la porte ouverte laisse passer"), Scene.Walk(Way + FVector(200, 0, 0), 60, 4));

	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraFightTest, "Aelyra.Combat", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraFightTest::RunTest(const FString&)
{
	// Avec chaque classe et chaque voie : approcher, vaincre, fouiller.
	const TPair<FName, FName> Kits[] = {{TEXT("axe"), TEXT("Kwang")}, {TEXT("blade"), TEXT("Yin")}, {TEXT("bow"), TEXT("Voyageur")}, {TEXT("storm"), TEXT("Kwang")}, {TEXT("necro"), TEXT("Yin")}};
	const aelyra::Library* Data = FAelyraData::Get();
	if (!TestNotNull(TEXT("données"), Data)) return false;
	int32 Row = 0, Looted = 0, Shaken = 0;
	for (const auto& Starter : Data->starters)
	{
		const FName Class = AelyraNative::ToName(Starter.first);
		FStage Scene;
		if (!Scene.Open(*this, Class, Kits[Row++ % UE_ARRAY_COUNT(Kits)].Value)) return false;
		AAelyraCharacter* Hero = Scene.Hero;
		UAelyraCombatComponent* Combat = Hero->GetCombat();
		UAelyraProfileComponent* Profile = Scene.Player->GetProfile();
		// Partir de l'autre côté du mur, face au camp.
		Hero->TeleportTo(FVector(1500, 0, 100), FRotator::ZeroRotator);
		Scene.Pass(1.5f);
		AAelyraCreature* Foe = Scene.Nearest();
		if (!TestNotNull(*FString::Printf(TEXT("%s : un camp s'est réveillé"), *Class.ToString()), Foe)) return false;
		TestTrue(TEXT("créature debout sur le sol"), FMath::Abs(Foe->Feet().Z) < 8);
		if (Row == 1)
		{
			// La posture que les règles tiennent est celle que l'écran montre : à demi entamée, puis ouverte, puis refermée.
			aelyra::Unit* Rival = Scene.Edit(Foe);
			const UAelyraCombatComponent* Theirs = Foe->GetCombat();
			if (!TestTrue(TEXT("cette créature a une posture"), Rival && Rival->stats.poise_max > 0)) return false;
			TestTrue(TEXT("intacte avant le combat"), Theirs->Poise == 0 && !Theirs->IsOpen());
			Rival->poise = Rival->stats.poise_max * .415;
			Rival->poise_hit = Scene.Zone->GetRealm()->now();
			Scene.Pass(.1f);
			TestEqual(TEXT("posture entamée, arrondie au-dessus"), int32(Theirs->Poise), 42);
			Rival->poise = 0;
			Rival->staggered_until = Scene.Zone->GetRealm()->now() + .5;
			Scene.Pass(.1f);
			TestTrue(TEXT("ouverte : tout le monde peut le voir"), Theirs->IsOpen());
			Scene.Pass(.6f);
			TestTrue(TEXT("refermée à l'heure dite"), !Theirs->IsOpen() && Theirs->Poise == 0);
		}
		const FVector Den = Foe->GetActorLocation();
		Scene.Player->SetTarget(Foe);
		bool bHurt = false, bChased = false, bShaken = false;
		float Spent = 0;
		for (; Spent < 60 && Foe->GetCombat()->bAlive && Combat->bAlive; Spent += Frame)
		{
			const FVector Gap = Foe->GetActorLocation() - Hero->GetActorLocation();
			if (Gap.Size2D() > 230 && !Combat->IsCasting()) Hero->AddMovementInput(Gap.GetSafeNormal2D());
			for (int32 Slot = 0; Slot < 10; ++Slot) Scene.Player->UseSlot(Slot);
			Scene.Wrapper.TickTestWorld(Frame);
			bHurt |= Foe->GetCombat()->Health < Foe->GetCombat()->HealthMax;
			bShaken |= Foe->GetCombat()->Poise > 0 || Foe->GetCombat()->IsOpen();
			bChased |= FVector::Dist2D(Den, Foe->GetActorLocation()) > 60;
		}
		TestTrue(*FString::Printf(TEXT("%s : la créature est blessée"), *Class.ToString()), bHurt);
		// Au corps à corps, elle n'a pas toujours à bouger : la lame lui saute dessus.
		if (Class == TEXT("bow")) TestTrue(TEXT("la créature poursuit l'archer"), bChased);
		TestTrue(*FString::Printf(TEXT("%s : créature vaincue en %.1f s, il reste %.0f points de vie"), *Class.ToString(), Spent, Combat->Health), !Foe->GetCombat()->bAlive && Combat->bAlive);
		AddInfo(FString::Printf(TEXT("%s : %.1f s, vie %.0f / %.0f"), *Class.ToString(), Spent, Combat->Health, Combat->HealthMax));
		Shaken += bShaken;
		Scene.Pass(.2f);
		if (Profile->Remains.Num())
		{
			const int64 Gold = Profile->Gold;
			const int32 Bag = Profile->Bag.Num();
			const FAelyraRemains Left = Profile->Remains[0];
			for (float Wait = 0; Wait < 5 && FVector::Dist2D(Hero->Feet(), Left.At) > 200; Wait += Frame) { Hero->AddMovementInput((Left.At - Hero->Feet()).GetSafeNormal2D()); Scene.Wrapper.TickTestWorld(Frame); }
			Profile->Request(TEXT("use"), {FString::Printf(TEXT("r:%u"), Left.Id)});
			Scene.Pass(.2f);
			TestTrue(TEXT("butin dans le sac"), Profile->Gold > Gold || Profile->Bag.Num() > Bag);
			TestFalse(TEXT("le butin ne se reprend pas"), Profile->Remains.Contains(Left));
			++Looted;
		}
		Scene.Wrapper.ForwardErrorMessages(this);
	}
	TestTrue(*FString::Printf(TEXT("des coups ont entamé la posture (%d classes sur %d)"), Shaken, Row), Shaken > 0);
	// Un crabe sur douze ne laisse rien ; les cinq de suite, jamais.
	TestTrue(*FString::Printf(TEXT("du butin a été ramassé (%d fois)"), Looted), Looted > 0);
	return !HasAnyErrors();
}

// Seul ou hôte : le corps est donné avant que la zone n'existe, et elle l'appelle en s'ouvrant.
// La partie qui se joue seule : elle servira à prendre images et mesures sur une vraie carte, il faut donc qu'elle sache jouer.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraTrialTest, "Aelyra.Essai", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraTrialTest::RunTest(const FString&)
{
	for (const FName Class : {FName(TEXT("blade")), FName(TEXT("bow"))})
	{
		FStage Scene;
		if (!Scene.Open(*this, Class, TEXT("Yin"))) return false;
		UAelyraTrial* Trial = Scene.World->GetSubsystem<UAelyraTrial>();
		if (!TestNotNull(TEXT("l'essai existe dans ce monde"), Trial)) return false;
		TestFalse(TEXT("il ne joue pas tant qu'on ne le demande pas"), Trial->IsOn());
		Scene.Hero->TeleportTo(FVector(1500, 0, 100), FRotator::ZeroRotator);  // de l'autre côté du mur : ce sol d'essai n'a pas de navigation
		Trial->Begin(false, 1, false);
		float Spent = 0;
		for (; Spent < 200 && Trial->IsOn(); Spent += Frame) Scene.Wrapper.TickTestWorld(Frame);
		TestTrue(*FString::Printf(TEXT("%s : l'essai finit de lui-même"), *Class.ToString()), Trial->IsOver());
		TestEqual(*FString::Printf(TEXT("%s : et gagne son duel"), *Class.ToString()), Trial->GetWins(), 1);
		TestTrue(TEXT("son compte rendu nomme le duel et les techniques"), Trial->GetReport().Contains(TEXT("\"gagne\": true")) && Trial->GetReport().Contains(TEXT("\"technique\": \"ab_")));
		if (Trial->GetWins() != 1) AddInfo(Trial->GetReport());
		AddInfo(FString::Printf(TEXT("%s : %.1f s du départ à la victoire"), *Class.ToString(), Spent));
		Scene.Wrapper.ForwardErrorMessages(this);
	}
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraHostTest, "Aelyra.Hote", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraHostTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this, TEXT("blade"), TEXT("Yin"), true)) return false;
	const UAelyraProfileComponent* Profile = Scene.Player->GetProfile();
	TestTrue(TEXT("profil et techniques recopiés"), Profile->Revision > 0 && Profile->Class == TEXT("blade") && Scene.Hero->GetCombat()->Abilities.Num() > 0);
	TestTrue(TEXT("au refuge, debout sur le sol"), FVector::Dist2D(Scene.Hero->GetActorLocation(), Scene.Zone->Shrine) < 100 && FMath::Abs(Scene.Hero->Feet().Z - Scene.Zone->Shrine.Z) < 8);
	const FVector From = Scene.Hero->GetActorLocation();
	TestTrue(TEXT("il marche tout de suite"), Scene.Walk(From + FVector(0, 300, 0), 30, 3));
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

// Tomber loin des villes : ce que l'on portait reste là-bas, et l'on va le dénouer. Partir en plein combat ne sauve rien non plus.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraBundleTest, "Aelyra.Baluchon", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraBundleTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this, TEXT("axe"), TEXT("Kwang"), false, 10)) return false;
	const aelyra::FallRules& Rules = FAelyraData::Get()->falls;
	const aelyra::Realm& Realm = *Scene.Zone->GetRealm();
	const UAelyraProfileComponent* Profile = Scene.Player->GetProfile();
	const auto Ore = [&](const char* Key) { return int32(Realm.ledger.count(Realm.record(Key)->bag(), "ore_fragment")); };
	const auto Props = [&] { int32 Count = 0; for (TActorIterator<AAelyraBundleProp> It(Scene.World); It; ++It) ++Count; return Count; };
	// Les règles ne connaissent une zone que par ce qui s'y trouve : ce camp est dans la Ravine, et tout ce qui l'entoure avec lui.
	TestTrue(TEXT("camp de la Ravine"), Scene.Zone->AddCamp(TEXT("chute"), TEXT("keel_crab"), TEXT("ash_ravine"), FVector(1500, 2600, 0), 200, 1));
	Scene.Give(Scene.Hero, "ore_fragment", 5);
	Scene.Pass(1.2f);
	TestFalse(TEXT("au refuge, on ne risque rien"), Profile->Risk.bLoses);
	const FVector There(1500, 1900, 100);
	Scene.Hero->TeleportTo(There, FRotator::ZeroRotator);
	Scene.Pass(1.2f);
	TestTrue(TEXT("dans la Ravine, l'écran prévient"), Profile->Risk.bLoses && !Profile->Risk.bOthers && !Profile->Risk.bSeal && Profile->Risk.Keep > 3600);

	Scene.Edit(Scene.Hero)->hp = 0;
	Scene.Edit(Scene.Hero)->alive = false;
	Scene.Pass(float(FAelyraData::Get()->rules.rise_wait) + .3f);
	TestTrue(TEXT("tant qu'on peut être relevé, rien n'est tombé"), Profile->Bundles.IsEmpty() && Ore("essai") == 5);
	Scene.Player->Interact();
	Scene.Pass(.3f);
	TestTrue(TEXT("relevé au refuge"), Scene.Hero->GetCombat()->bAlive && FVector::Dist2D(Scene.Hero->GetActorLocation(), Scene.Zone->Shrine) < 100);
	if (!TestEqual(TEXT("un baluchon attend"), Profile->Bundles.Num(), 1)) return false;
	const FAelyraBundle Left = Profile->Bundles[0];
	TestTrue(*FString::Printf(TEXT("là où il est tombé, au sol (%s)"), *Left.At.ToCompactString()), FVector::Dist2D(Left.At, There) < 60 && FMath::Abs(Left.At.Z) < 5);
	TestTrue(TEXT("à lui, et à personne d'autre"), Left.bMine && !Left.bOthers && Ore("essai") == 0);
	TestTrue(TEXT("et il ne se réveille pas les mains vides"), Profile->Worn.Num() > 0);
	TestEqual(TEXT("un baluchon visible"), Props(), 1);

	Scene.Hero->TeleportTo(There + FVector(150, 0, 0), FRotator::ZeroRotator);
	Scene.Pass(.5f);
	const FAelyraFocus& Aimed = Scene.Player->GetFocusFinder()->Current;
	TestTrue(*FString::Printf(TEXT("l'invite le propose (%s, %s)"), *Aimed.Target, *Aimed.Prompt.ToString()), Aimed.Target == FString::Printf(TEXT("k:%u"), Left.Id) && !Aimed.Prompt.IsEmpty());
	Scene.Player->Interact();
	Scene.Pass(1);
	TestTrue(TEXT("les mains sur le nœud, plus rien d'autre à prendre"), Profile->KnotUntil > 0 && Aimed.Target.IsEmpty() && Ore("essai") == 0);
	Scene.Walk(Scene.Hero->GetActorLocation() + FVector(100, 0, 0), 10, 2);
	Scene.Pass(.2f);
	TestTrue(*FString::Printf(TEXT("bouger lâche le nœud, et on sait pourquoi (%s)"), *Scene.Player->LastNotice()), Profile->KnotUntil == 0 && Scene.Player->LastNotice().Contains(TEXT("bougé")));
	Scene.Player->Interact();
	Scene.Pass(float(Rules.untie) + .5f);
	TestTrue(TEXT("dénoué : tout est revenu, et il n'y a plus rien au sol"), Ore("essai") == 5 && Profile->Bundles.IsEmpty() && Props() == 0 && Profile->KnotUntil == 0);

	// Une autre personne perd sa connexion en plein combat. Personne n'est plus aux commandes, mais son corps reste.
	const auto Fight = [&](const AAelyraBody* Who) { const_cast<aelyra::Hero*>(Realm.hero(Who->GetCombat()->Id))->fought = Realm.now(); };
	const TWeakObjectPtr<AAelyraCharacter> Calm = Scene.Add(TEXT("calme"), There + FVector(0, -300, 0));
	Calm->GetController()->Destroy();
	TestTrue(TEXT("hors combat, on part tout de suite"), !Calm.IsValid() && !Realm.record("calme")->online);
	const TWeakObjectPtr<AAelyraCharacter> Lost = Scene.Add(TEXT("coupure"), There + FVector(0, -300, 200));
	const uint32 Id = Lost->GetCombat()->Id;
	Fight(Lost.Get());
	Lost->GetController()->Destroy();
	if (!TestTrue(TEXT("en plein combat, son corps reste"), Lost.IsValid() && !Lost->GetController() && Lost->IsAbsent() && Lost->GetCombat()->Id == Id)) return false;
	TestTrue(*FString::Printf(TEXT("et l'on sait qui c'est (%s)"), *Lost->Title().ToString()), Lost->Title().ToString().Contains(TEXT("coupure")));
	Scene.Pass(float(Rules.linger) - 2);
	TestTrue(TEXT("il y est encore, retombé sur ses pieds"), Lost.IsValid() && Lost->GetMovement()->IsMovingOnGround());
	Scene.Pass(3);
	TestTrue(TEXT("au calme, il s'en va entier"), !Lost.IsValid() && !Realm.body(Id) && Realm.bundles().empty());

	const TWeakObjectPtr<AAelyraCharacter> Slain = Scene.Add(TEXT("fuite"), There + FVector(0, -300, 0));
	TestTrue(TEXT("assez grand pour y perdre quelque chose"), Scene.Zone->Raise(Slain.Get(), 10));
	Scene.Give(Slain.Get(), "ore_fragment", 3);
	Fight(Slain.Get());
	Slain->GetController()->Destroy();
	Scene.Pass(.5f);
	if (!TestTrue(TEXT("toujours là"), Slain.IsValid())) return false;
	Scene.Edit(Slain.Get())->hp = 0;
	Scene.Edit(Slain.Get())->alive = false;
	Scene.Pass(.3f);
	TestTrue(TEXT("tombé sans personne aux commandes : ce qu'il portait reste là"), !Slain.IsValid() && Realm.bundles().size() == 1 && Ore("fuite") == 0);
	Scene.Pass(1.2f);
	TestTrue(TEXT("et ne regarde pas les autres"), Profile->Bundles.IsEmpty() && Props() == 0);
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraFallTest, "Aelyra.Defaite", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraFallTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this)) return false;
	UAelyraCombatComponent* Combat = Scene.Hero->GetCombat();
	Scene.Hero->TeleportTo(FVector(2500, 0, 100), FRotator::ZeroRotator);
	Scene.Pass(1.5f);
	const AAelyraCreature* Foe = Scene.Nearest();
	if (!TestNotNull(TEXT("un camp réveillé"), Foe)) return false;
	Scene.Hero->TeleportTo(Foe->GetActorLocation() + FVector(-150, 0, 40), FRotator::ZeroRotator);
	bool bHurt = false;
	for (float Spent = 0; Spent < 120 && Combat->bAlive; Spent += Frame)
	{
		// Une créature de quai n'attaque pas la première : la provoquer d'un seul coup, puis se laisser faire.
		if (!bHurt) { Scene.Player->SetTarget(Scene.Nearest()); Scene.Player->UseSlot(0); }
		Scene.Wrapper.TickTestWorld(Frame);
		for (TActorIterator<AAelyraCreature> It(Scene.World); It && !bHurt; ++It) bHurt = It->GetCombat()->Health < It->GetCombat()->HealthMax;
	}
	TestTrue(TEXT("créature provoquée"), bHurt);
	if (!TestFalse(TEXT("rester sans se défendre finit par tuer"), Combat->bAlive)) return false;
	// À terre, rien ne part, même si un client modifié insiste.
	FString Why;
	TestFalse(TEXT("à terre, on ne frappe pas"), Scene.Zone->UseAbility(Scene.Hero, Combat->Abilities[0], Scene.Nearest(), nullptr, Why));
	TestEqual(TEXT("et on sait pourquoi"), Why, FString(TEXT("Tu es à terre")));
	TestFalse(TEXT("à terre, on n'esquive pas"), Scene.Zone->Dodge(Scene.Hero, FVector(1, 0, 0)) || Combat->Dodge(FVector(1, 0, 0)));
	TestFalse(TEXT("à terre, on ne boit pas"), Scene.Zone->Drink(Scene.Hero, false, Why));
	TestFalse(TEXT("à terre, on n'ouvre rien"), Scene.Zone->Request(Scene.Hero, TEXT("use"), {TEXT("chest_refuge")}).bOk);
	const FVector Fell = Scene.Hero->GetActorLocation();
	const FRotator Lying = Scene.Hero->GetActorRotation();
	for (float Spent = 0; Spent < 1; Spent += Frame) { Scene.Hero->AddMovementInput(-Lying.Vector()); Scene.Wrapper.TickTestWorld(Frame); }
	TestTrue(TEXT("à terre, on ne marche pas"), FVector::Dist2D(Fell, Scene.Hero->GetActorLocation()) < 60);
	TestTrue(TEXT("à terre, on ne se tourne pas"), FMath::Abs(FMath::FindDeltaAngleDegrees(Lying.Yaw, Scene.Hero->GetActorRotation().Yaw)) < 1);
	Scene.Pass(float(FAelyraData::Get()->rules.rise_wait));
	Scene.Player->Interact();
	Scene.Pass(.3f);
	TestTrue(TEXT("relevé"), Combat->bAlive);
	TestTrue(*FString::Printf(TEXT("au refuge, pas là où l'on est tombé (%s)"), *Scene.Hero->GetActorLocation().ToCompactString()), FVector::Dist2D(Scene.Hero->GetActorLocation(), Scene.Zone->Shrine) < 100);

	// Quitter puis revenir n'efface ni l'or ni les délais, et ne se fait pas sans corps de rechange.
	const int64 Gold = Scene.Player->GetProfile()->Gold;
	const uint32 Before = Combat->Id;
	Scene.Player->UnPossess();
	TestTrue(TEXT("sorti de la zone"), Combat->Id == 0 && !Scene.Zone->GetRealm()->body(Before));
	Scene.Player->Possess(Scene.Hero);
	Scene.Pass(.2f);
	TestTrue(TEXT("revenu, avec un nouveau corps et le même or"), Combat->Id != 0 && Combat->Id != Before && Scene.Player->GetProfile()->Gold == Gold);
	AddExpectedMessagePlain(TEXT("ne passe pas au niveau"), ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains, 1);
	TestTrue(TEXT("niveau donné par le serveur"), Scene.Zone->Raise(Scene.Hero, 3) && !Scene.Zone->Raise(Scene.Hero, 2));
	Scene.Pass(.2f);
	TestTrue(TEXT("niveau et techniques recopiés"), Combat->Level == 3 && Scene.Player->GetProfile()->Level == 3 && Combat->Abilities.Num() > 3);

	// Tomber sous la carte ne coûte ni le corps ni la place dans la zone.
	const uint32 Now = Combat->Id;
	Scene.Hero->TeleportTo(FVector(2500, 0, 100), FRotator::ZeroRotator);
	Scene.Pass(.1f);
	AddExpectedMessagePlain(TEXT("tombé hors du monde"), ELogVerbosity::Warning, EAutomationExpectedMessageFlags::Contains, 1);
	Scene.Hero->FellOutOfWorld(*GetDefault<UDamageType>());
	Scene.Pass(.2f);
	TestTrue(TEXT("ramené au refuge, même corps, même place"), IsValid(Scene.Hero) && Combat->Id == Now && FVector::Dist2D(Scene.Hero->GetActorLocation(), Scene.Zone->Shrine) < 100);

	// Le même personnage revient par une autre connexion alors que l'ancienne n'est pas encore tombée.
	const AAelyraCharacter* Again = Scene.Add(TEXT("essai"), FVector(200, 0, 100));
	TestTrue(TEXT("un personnage n'a qu'un corps : le dernier arrivé"), Again->GetCombat()->Id != 0 && !IsValid(Scene.Hero) && !Scene.Zone->GetRealm()->body(Now));
	TestTrue(TEXT("l'ancien joueur n'a plus de personnage"), Scene.Player->GetProfile()->Sheet.Key.IsEmpty());
	const AAelyraPlayerController* Holder = Cast<AAelyraPlayerController>(Again->GetController());
	TestTrue(TEXT("il garde son or et son niveau"), Holder && Holder->GetProfile()->Gold == Gold && Again->GetCombat()->Level == 3);
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

// Se soigner, soigner un autre, et les deux techniques de la voie dès le premier niveau.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraHelpTest, "Aelyra.Soins", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraHelpTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this, TEXT("staff"))) return false;
	UAelyraCombatComponent* Combat = Scene.Hero->GetCombat();
	const TArray<FName> First = Combat->Abilities;
	TestTrue(TEXT("au niveau 1 : une technique de classe, et X et L pour la voie"), First.Num() == 3 && !Combat->AbilityAt(0).IsNone() && Combat->AbilityAt(1).IsNone()
		&& Combat->AbilityAt(8) == TEXT("ab_voie_kwang_x") && Combat->AbilityAt(9) == TEXT("ab_voie_kwang_l") && Combat->AbilityAt(10).IsNone() && Combat->AbilityAt(-1).IsNone());
	auto Hurt = [&](const AAelyraBody* Body) { aelyra::Unit* Unit = Scene.Edit(Body); Unit->hp = Unit->hp_max * .4; Unit->endurance = FAelyraData::Get()->reference.rules.endurance_max; Unit->cooldowns.clear(); };
	auto Share = [&](const AAelyraBody* Body) { const aelyra::Unit* Unit = Scene.Edit(Body); return Unit->hp / Unit->hp_max; };
	Hurt(Scene.Hero);
	Scene.Player->UseSlot(8);
	Scene.Pass(.3f);
	TestTrue(*FString::Printf(TEXT("X soigne dès le niveau 1 (%.0f %%)"), Share(Scene.Hero) * 100), Share(Scene.Hero) > .45 && Combat->CooldownLeft(TEXT("ab_voie_kwang_x")) > 1);

	TestTrue(TEXT("niveau 3"), Scene.Zone->Raise(Scene.Hero, 3));
	Scene.Pass(.2f);
	bool bSame = Combat->Abilities.Num() == 5;
	for (int32 Row = 0; bSame && Row < First.Num(); ++Row) bSame = Combat->Abilities[Row] == First[Row];
	TestTrue(TEXT("les techniques gagnées s'ajoutent à la fin"), bSame);

	// Une aide ne part jamais sur une créature, même visée.
	const FName Suture(TEXT("ab_staff_2"));
	int32 Mend = INDEX_NONE;
	float Cast = 0;
	for (const FAelyraAbilityView& View : Scene.Player->GetProfile()->AbilityViews())
		for (int32 Slot = 0; Slot < 8; ++Slot) if (View.bAlly && !View.bRevives && View.Id == Suture && Combat->AbilityAt(Slot) == Suture) { Mend = Slot; Cast = View.Cast; }
	if (!TestTrue(TEXT("le bâton a un soin, qui ne relève pas"), Mend != INDEX_NONE)) return false;
	Scene.Hero->TeleportTo(FVector(1500, 0, 100), FRotator::ZeroRotator);
	Scene.Pass(1.5f);
	AAelyraCreature* Foe = Scene.Nearest();
	if (!TestNotNull(TEXT("une créature en face"), Foe)) return false;
	TestFalse(TEXT("sauvage, donc pas une alliée"), Foe->IsAlly());
	Scene.Player->SetTarget(Foe);
	// Lance le soin une fois l'écran à jour, et rend ce que chacun y a gagné. Au repos, tout le monde regagne aussi 4 % par seconde.
	TArray<const AAelyraBody*> All = {Scene.Hero};
	auto Heal = [&]
	{
		for (const AAelyraBody* Body : All) Hurt(Body);
		Scene.Pass(.1f);
		TArray<double> Before;
		for (const AAelyraBody* Body : All) Before.Add(Share(Body));
		Scene.Player->UseSlot(Mend);
		Scene.Pass(Cast + .3f);
		for (int32 Row = 0; Row < All.Num(); ++Row) Before[Row] = Share(All[Row]) - Before[Row];
		return Before;
	};
	TArray<double> Won = Heal();
	TestTrue(*FString::Printf(TEXT("soigné soi-même malgré la créature visée (+%.0f %%)"), Won[0] * 100), Won[0] > .15 && Combat->CooldownLeft(Suture) > 0);

	// Un autre joueur sous le regard : l'aide va vers lui.
	Scene.Hero->TeleportTo(FVector(0, 400, 100), FRotator::ZeroRotator);
	AAelyraCharacter* Mate = Scene.Add(TEXT("autre"), FVector(400, 400, 100));
	if (!TestTrue(TEXT("un second joueur dans la zone"), Mate->GetCombat()->Id != 0)) return false;
	Scene.Player->SetTarget(nullptr);
	Scene.Player->SetControlRotation(FRotator::ZeroRotator);
	Scene.Pass(1);
	All.Add(Mate);
	Won = Heal();
	TestTrue(*FString::Printf(TEXT("l'autre joueur est soigné (+%.0f %%), pas soi (+%.0f %%)"), Won[1] * 100, Won[0] * 100), Won[1] > .15 && Won[0] < .08);

	// Un joueur à terre ne reçoit pas de soin : il ne le prend pas au blessé debout à côté de lui, même choisi comme cible.
	AAelyraCharacter* Down = Scene.Add(TEXT("a_terre"), FVector(250, 400, 100));
	if (!TestTrue(TEXT("un troisième joueur dans la zone"), Down->GetCombat()->Id != 0)) return false;
	for (const bool bChosen : {false, true})
	{
		Scene.Edit(Down)->alive = false;
		Scene.Edit(Down)->hp = 0;
		Scene.Player->SetTarget(bChosen ? Down : nullptr);
		Scene.Pass(.1f);
		if (!TestFalse(TEXT("il est à terre pour tout le monde"), Down->GetCombat()->bAlive)) return false;
		Won = Heal();
		TestTrue(*FString::Printf(TEXT("le blessé debout est soigné malgré le joueur à terre (+%.0f %%)"), Won[1] * 100), Won[1] > .15 && Won[0] < .08);
	}
	Scene.Player->SetTarget(nullptr);

	// Derrière un mur, le serveur refuserait : le soin revient à son lanceur au lieu de ne pas partir.
	Scene.Hero->TeleportTo(FVector(700, 400, 100), FRotator::ZeroRotator);
	Mate->TeleportTo(FVector(1100, 400, 100), FRotator::ZeroRotator);
	Scene.Pass(.2f);
	Won = Heal();
	TestTrue(*FString::Printf(TEXT("ami caché par un mur : soigné soi-même (+%.0f %%, l'autre +%.0f %%)"), Won[0] * 100, Won[1] * 100), Won[0] > .15 && Won[1] < .08);

	// Un joueur choisi pour l'aider n'empêche pas de frapper la créature devant soi, et reste choisi.
	Foe = Scene.Nearest();
	if (!TestNotNull(TEXT("une créature à frapper"), Foe)) return false;
	Scene.Hero->TeleportTo(Foe->GetActorLocation() + FVector(-300, 0, 40), FRotator::ZeroRotator);
	Scene.Player->SetTarget(Mate);
	bool bStruck = false;
	for (float Spent = 0; Spent < 4 && !bStruck; Spent += Frame)
	{
		Scene.Player->UseSlot(0);
		Scene.Wrapper.TickTestWorld(Frame);
		for (TActorIterator<AAelyraCreature> It(Scene.World); It && !bStruck; ++It) bStruck = It->GetCombat()->Health < It->GetCombat()->HealthMax;
	}
	TestTrue(TEXT("créature frappée malgré le joueur choisi"), bStruck);
	TestTrue(TEXT("le joueur reste choisi"), Scene.Player->GetTarget() == Mate);
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

// Des boutons jusqu'aux gestes : les touches passent par Unreal, comme avec un vrai clavier et une vraie manette. Aucune n'est
// écrite ici : ce sont celles des réglages, donc de leur table tant que personne n'en a choisi d'autres sur cette machine.
namespace
{
	struct FPress
	{
		FKey With, Key;  // With : à tenir en même temps ; vide, aucun
		FString Name() const { return With.IsValid() ? With.ToString() + TEXT(" + ") + Key.ToString() : Key.ToString(); }
	};

	struct FHands
	{
		FStage& Scene;
		ULocalPlayer* Local = nullptr;
		UAelyraReglages* Choices = nullptr;
		TMap<FKey, float> Sticks;

		explicit FHands(FStage& InScene) : Scene(InScene)
		{
			Local = NewObject<ULocalPlayer>(GEngine, GEngine->LocalPlayerClass);
			Scene.World->GetGameInstance()->AddLocalPlayer(Local, FPlatformUserId::CreateFromInternalId(0));
			Scene.Player->SetPlayer(Local);
			Scene.Player->ClientRestart(Scene.Hero);  // en jeu, la personne est là avant son personnage : le moteur le fait alors lui-même
			Choices = ULocalPlayer::GetSubsystem<UAelyraReglages>(Local);
			Pass(.1f);
		}
		~FHands() { Scene.World->GetGameInstance()->RemoveLocalPlayer(Local); }

		bool Ready() const { return Scene.Player->InputComponent && Scene.Player->PlayerInput && Choices && Choices->IsReady(); }
		// La touche (« touche ») ou le bouton (« bouton ») d'une action de la table.
		FPress On(const TCHAR* Column, const TCHAR* Action) const
		{
			const FString Value = Choices->GetValue(FString::Printf(TEXT("%s.%s"), Column, Action));
			FString With, Key;
			if (Value.Split(TEXT("+"), &With, &Key)) return {FKey(*With), FKey(*Key)};
			return {FKey(), Value.IsEmpty() ? FKey() : FKey(*Value)};
		}

		void Send(const FKey& Key, EInputEvent Event, float Amount) { Scene.Player->InputKey(FInputKeyEventArgs::CreateSimulated(Key, Event, Amount, Key.IsAnalog() ? 1 : -1)); }
		void Down(const FKey& Key) { Send(Key, IE_Pressed, 1); }
		void Up(const FKey& Key) { Send(Key, IE_Released, 0); }
		// Un manche se redit à chaque image, même immobile.
		void Pass(float Seconds, float Step = Frame)
		{
			for (float Left = Seconds; Left > Step / 2; Left -= Step)
			{
				for (const auto& [Key, Amount] : Sticks) Send(Key, IE_Axis, Amount);
				// Ce que la boucle du moteur fait à chaque image, et que le monde d'essai ne fait pas : sans cela, Enhanced Input
				// n'applique jamais les touches qu'on lui a données.
				++GFrameCounter;
				FTickableGameObject::TickObjects(nullptr, LEVELTICK_All, false, Step);
				Scene.Wrapper.TickTestWorld(Step);
			}
		}
		void Tilt(const FKey& X, const FKey& Y, float Right, float Ahead) { Sticks.Add(X, Right); Sticks.Add(Y, Ahead); }
		void Walk(float Right, float Ahead) { Tilt(EKeys::Gamepad_LeftX, EKeys::Gamepad_LeftY, Right, Ahead); }
		void Turn(float Right, float Up) { Tilt(EKeys::Gamepad_RightX, EKeys::Gamepad_RightY, Right, Up); }
		void Tap(const FPress& What)
		{
			if (What.With.IsValid()) { Down(What.With); Pass(.05f); }
			Down(What.Key);
			Pass(.05f);
			Up(What.Key);
			if (What.With.IsValid()) Up(What.With);
			Pass(.05f);
		}
		void Tap(const TCHAR* Column, const TCHAR* Action) { Tap(On(Column, Action)); }
	};
	const TCHAR* const Board = TEXT("touche");
	const TCHAR* const Pad = TEXT("bouton");
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraPadTest, "Aelyra.Manette", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraPadTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this)) return false;
	AAelyraCharacter* Hero = Scene.Hero;
	AAelyraPlayerController* Player = Scene.Player;
	UAelyraProfileComponent* Profile = Player->GetProfile();
	FHands Hands(Scene);
	if (!TestTrue(TEXT("touches et réglages en place"), Hands.Ready())) return false;
	auto Speed = [&] { return Hero->GetVelocity().Size2D(); };
	auto Rest = [&] { Hands.Sticks.Empty(); Hands.Walk(0, 0); Hands.Turn(0, 0); Hands.Pass(.6f); };  // un manche garde sa dernière valeur : les deux se remettent au centre

	// Marcher : le manche dose l'allure, et son jeu au repos ne fait pas avancer.
	Hero->TeleportTo(FVector(-1500, -1500, 100), FRotator::ZeroRotator);
	Player->SetControlRotation(FRotator(0, 90, 0));
	Hands.Pass(.5f);
	const double Walk = Hero->GetMovement()->GetMaxSpeed();
	const FVector From = Hero->GetActorLocation();
	Hands.Walk(0, .15f);
	Hands.Pass(.5f);
	TestTrue(TEXT("un manche au repos ne fait pas marcher"), FVector::Dist2D(From, Hero->GetActorLocation()) < 1);
	Hands.Walk(0, 1);
	Hands.Pass(.8f);
	TestNearlyEqual(TEXT("manche à fond, pleine allure"), Speed(), Walk, Walk * .02);
	TestTrue(TEXT("il avance où regarde la caméra"), FMath::Abs(Hero->GetVelocity().X) < 5 && Hero->GetVelocity().Y > 0);
	Hands.Walk(.6f, 0);
	Hands.Pass(.8f);
	TestNearlyEqual(TEXT("manche à moitié, demi-allure"), Speed(), Walk / 2, Walk * .05);
	TestTrue(TEXT("à droite de la caméra"), Hero->GetVelocity().X < 0);

	// Courir à la manette : une pression lance la course, lâcher le manche l'arrête, une seconde pression aussi.
	Hands.Walk(0, 1);
	Hands.Tap(Pad, TEXT("courir"));
	Hands.Pass(.8f);
	TestTrue(TEXT("course lancée d'une pression"), Speed() > Walk * 1.2);
	Rest();
	Hands.Walk(0, 1);
	Hands.Pass(.8f);
	TestNearlyEqual(TEXT("la course s'est arrêtée avec le manche"), Speed(), Walk, Walk * .02);
	Hands.Tap(Pad, TEXT("courir"));
	Hands.Pass(.5f);
	Hands.Tap(Pad, TEXT("courir"));
	Hands.Pass(.8f);
	TestNearlyEqual(TEXT("une seconde pression l'arrête aussi"), Speed(), Walk, Walk * .02);
	Rest();

	// Au clavier : tenir, ou basculer si la personne l'a choisi.
	const FKey Run = Hands.On(Board, TEXT("courir")).Key, Ahead = Hands.On(Board, TEXT("avancer")).Key;
	Hands.Sticks.Empty();
	for (const bool bSwitch : {false, true})
	{
		Hands.Choices->Request("essayer", "courir", bSwitch ? "basculer" : "maintenir");
		Hero->TeleportTo(FVector(-1500, -1500, 100), FRotator::ZeroRotator);
		Hands.Down(Ahead);
		Hands.Down(Run);
		Hands.Pass(.8f);
		TestTrue(TEXT("touche tenue, il court"), Speed() > Walk * 1.2);
		Hands.Up(Run);
		Hands.Pass(.8f);
		TestTrue(bSwitch ? TEXT("en basculant, relâcher ne ralentit pas") : TEXT("en maintenant, relâcher ralentit"), (Speed() > Walk * 1.2) == bSwitch);
		Hands.Tap({FKey(), Run});
		Hands.Pass(.8f);
		TestNearlyEqual(TEXT("la course est finie"), Speed(), Walk, Walk * .02);
		Hands.Up(Ahead);
		Hands.Pass(.5f);
	}
	Hands.Choices->Request("essayer", "courir", "maintenir");

	// Regarder : même vitesse à 30 et à 120 images par seconde, et moins vite près du centre.
	double Turned[3] = {};
	for (int32 Way = 0; Way < 3; ++Way)
	{
		Player->SetControlRotation(FRotator::ZeroRotator);
		Hands.Turn(Way == 2 ? .6f : 1.f, 0);
		Hands.Pass(.5f, Way == 0 ? 1.f / 30 : 1.f / 120);
		Turned[Way] = FRotator::NormalizeAxis(Player->GetControlRotation().Yaw);
		Hands.Turn(0, 0);
		Hands.Pass(.1f);
	}
	TestTrue(*FString::Printf(TEXT("la caméra tourne à droite (%.0f degrés en une demi-seconde)"), Turned[0]), Turned[0] > 60 && Turned[0] < 130);
	TestNearlyEqual(TEXT("à toute cadence, la même vitesse"), Turned[1], Turned[0], 8.);
	TestTrue(TEXT("plus fin près du centre"), Turned[2] > 5 && Turned[2] < Turned[1] * .4);
	Hands.Turn(0, 1);
	Hands.Pass(.2f);
	TestTrue(TEXT("pousser le manche lève les yeux"), FRotator::NormalizeAxis(Player->GetControlRotation().Pitch) > 5);
	Rest();
	const FRotator Gaze = Player->GetControlRotation();
	Hands.Pass(.3f);
	TestTrue(TEXT("manche lâché, la caméra ne tourne plus"), Player->GetControlRotation().Equals(Gaze, .01));

	// Les gestes que clavier et manette partagent.
	auto Dodged = [&] { return Scene.Unit()->cooldowns.count("dodge") && Scene.Unit()->cooldowns.at("dodge") > Scene.Zone->GetRealm()->now(); };
	aelyra::Unit* Me = Scene.Edit(Hero);
	Scene.Give(Hero, FAelyraData::Get()->potion, 2);  // un personnage neuf n'a aucune fiole
	auto Flasks = [&] { return int32(Scene.Zone->GetRealm()->belt(Hero->GetCombat()->Id).flasks); };
	for (const TCHAR* Column : {Board, Pad})
	{
		const FString By = Column == Pad ? TEXT(" (manette)") : TEXT(" (clavier)");
		Hands.Tap(Column, TEXT("sauter"));
		TestTrue(TEXT("saute") + By, Hero->GetVelocity().Z > 100);
		Hands.Pass(1.5f);
		Hands.Tap(Column, TEXT("esquiver"));
		Hands.Pass(.1f);
		TestTrue(TEXT("esquive") + By, Dodged());
		Hands.Pass(2);
		Me->potion_ready = 0;
		Me->hp = Me->hp_max / 2;
		Hands.Pass(.3f);
		const int32 Left = Flasks();
		const double Hurt = Me->hp;
		Hands.Tap(Column, TEXT("potion"));
		Hands.Pass(.1f);
		TestTrue(TEXT("boit une potion") + By, Flasks() == Left - 1 && Me->hp > Hurt);
		Hands.Pass(1);
	}
	// Un bouton qui sert aussi avec une gâchette : lâcher la gâchette la première ne lance pas ce qu'il fait seul.
	const FPress Dodge = Hands.On(Pad, TEXT("esquiver"));
	if (!Dodge.With.IsValid())
		for (const FKey& Lead : {EKeys::Gamepad_LeftTrigger, EKeys::Gamepad_RightTrigger})
		{
			Hands.Pass(2);
			Hands.Down(Lead);
			Hands.Pass(.05f);
			Hands.Down(Dodge.Key);
			Hands.Pass(.1f);
			Hands.Up(Lead);
			Hands.Pass(.2f);
			Hands.Up(Dodge.Key);
			Hands.Pass(.2f);
			TestFalse(TEXT("lâcher la gâchette la première ne fait pas esquiver"), Dodged());
		}

	// La vue et l'interface.
	Player->ClientSetHUD(AAelyraHUD::StaticClass());
	if (TestNotNull(TEXT("un affichage"), Player->GetHUD()))
	{
		Hands.Tap(Board, TEXT("interface"));
		TestFalse(TEXT("l'interface se masque"), bool(Player->GetHUD()->bShowHUD));
		Hands.Tap(Board, TEXT("interface"));
		TestTrue(TEXT("l'interface revient"), bool(Player->GetHUD()->bShowHUD));
	}
	Player->SetControlRotation(FRotator(0, 90, 0));  // à plat : en levant les yeux, la caméra se rapprocherait du sol
	Hands.Pass(.2f);
	auto Lens = [&] { FVector Eyes; FRotator Way; Player->GetPlayerViewPoint(Eyes, Way); return FVector::Dist(Eyes, Hero->GetActorLocation()); };
	const double Behind = Lens();
	Hands.Tap(Board, TEXT("vue"));
	TestTrue(*FString::Printf(TEXT("la vue passe aux yeux du personnage (de %.0f à %.0f cm)"), Behind, Lens()), Hero->SeesFromEyes() && Lens() < 100 && Behind > 150);
	Hands.Tap(Board, TEXT("vue"));
	Hands.Pass(.5f);                                 // elle recule sans sauter
	TestTrue(*FString::Printf(TEXT("et revient à l'épaule (%.0f cm)"), Lens()), !Hero->SeesFromEyes() && Lens() > 150);

	// Parler, suivre, répondre, puis se servir du coffre.
	auto Reach = [&](const TCHAR* Thing)
	{
		const AAelyraFixture* At = Scene.Find(Thing);
		if (!TestNotNull(Thing, At)) return false;
		Hero->TeleportTo(At->GetActorLocation() + FVector(150, 0, 60), FRotator::ZeroRotator);
		Player->SetControlRotation(FRotator(0, 180, 0));
		Hands.Pass(.6f);
		return true;
	};
	if (!Reach(TEXT("npc_tovan"))) return false;
	Hands.Tap(Pad, TEXT("interagir"));
	Hands.Pass(.1f);
	TestEqual(TEXT("le bouton parle"), Profile->With, FName(TEXT("npc_tovan")));
	TestTrue(TEXT("la manette est en main"), Player->UsesPad());
	const TCHAR* const Slots[] = {TEXT("technique_1"), TEXT("technique_2"), TEXT("technique_3"), TEXT("technique_4"), TEXT("technique_5"), TEXT("technique_6"), TEXT("technique_7"), TEXT("technique_8")};
	const int32 Wanted = Player->Entries().IndexOfByPredicate([](const FAelyraEntry& Entry) { return Entry.Verb == TEXT("accept") && Entry.Args == TArray<FString>{TEXT("q_first")}; });
	if (!TestTrue(TEXT("la première quête est proposée"), Wanted >= 0 && Wanted < 8)) return false;
	Hands.Tap(Pad, Slots[Wanted]);
	Hands.Pass(.1f);
	TestTrue(TEXT("le bouton de la technique du même rang répond"), Profile->Active.ContainsByPredicate([](const FAelyraActiveQuest& Q) { return Q.Quest == TEXT("q_first"); }));
	const UAelyraEcrans* Screens = ULocalPlayer::GetSubsystem<UAelyraEcrans>(Hands.Local);
	Hands.Tap(Pad, TEXT("secondaire"));
	TestEqual(TEXT("le second geste suit la quête"), Screens->GetTracked(), FName(TEXT("q_first")));
	Hands.Tap(Board, TEXT("secondaire"));
	TestTrue(TEXT("et la laisse"), Screens->GetTracked().IsNone());
	TestFalse(TEXT("le clavier est en main"), Player->UsesPad());
	Hands.Tap(Board, TEXT("interagir"));
	Hands.Pass(.1f);
	TestTrue(TEXT("la touche referme"), Profile->With.IsNone());

	if (!Reach(TEXT("chest_refuge"))) return false;
	const int64 Purse = Profile->Gold;
	const int32 Carried = Profile->Bag.Num();
	Hands.Tap(Board, TEXT("interagir"));
	Hands.Pass(.1f);
	TestEqual(TEXT("coffre ouvert"), Profile->With, FName(TEXT("chest_refuge")));
	Hands.Tap(Board, Slots[1]);
	Hands.Pass(.1f);
	TestTrue(TEXT("tout l'or est déposé, et lui seul"), Purse > 0 && Profile->Account == Purse && Profile->Gold == 0 && Profile->Bag.Num() == Carried);
	Hands.Tap(Pad, TEXT("secondaire"));
	Hands.Pass(.1f);
	TestTrue(TEXT("le second geste reprend tout"), Profile->Account == 0 && Profile->Gold == Purse && Profile->Vault.IsEmpty());
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

// Les dix techniques et l'attaque, au clavier puis à la manette : chaque touche de la table lance la sienne et aucune autre.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraKeysTest, "Aelyra.Touches", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraKeysTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this, TEXT("axe"), TEXT("Kwang"), false, 10)) return false;
	AAelyraCharacter* Hero = Scene.Hero;
	UAelyraCombatComponent* Combat = Hero->GetCombat();
	FHands Hands(Scene);
	if (!TestTrue(TEXT("touches et réglages en place"), Hands.Ready())) return false;
	Hero->TeleportTo(FVector(1500, 0, 100), FRotator::ZeroRotator);
	Hands.Pass(1.5f);
	AAelyraCreature* Foe = Scene.Nearest();
	if (!TestNotNull(TEXT("un camp s'est réveillé"), Foe)) return false;

	for (const TCHAR* Column : {Board, Pad})
	{
		Scene.Player->SetControlRotation((Foe->GetActorLocation() - Hero->GetActorLocation()).Rotation());
		Scene.Player->SetTarget(nullptr);
		Hands.Tap(Column, TEXT("cible"));
		TestNotNull(TEXT("une touche choisit une cible"), Scene.Player->GetTarget());
	}

	struct FRow { const TCHAR* Action; int32 Slot; };
	const FRow Rows[] = {{TEXT("attaquer"), 0}, {TEXT("technique_1"), 0}, {TEXT("technique_2"), 1}, {TEXT("technique_3"), 2}, {TEXT("technique_4"), 3}, {TEXT("technique_5"), 4},
		{TEXT("technique_6"), 5}, {TEXT("technique_7"), 6}, {TEXT("technique_8"), 7}, {TEXT("voie_x"), 8}, {TEXT("voie_l"), 9}};
	// La rangée des chiffres d'un clavier AZERTY sort des signes : la même place doit donner le même geste.
	const TMap<FKey, FKey> Signs = {{EKeys::One, EKeys::Ampersand}, {EKeys::Two, EKeys::E_AccentAigu}, {EKeys::Three, EKeys::Quote}, {EKeys::Four, EKeys::Apostrophe},
		{EKeys::Five, EKeys::LeftParantheses}, {EKeys::Six, EKeys::Hyphen}, {EKeys::Seven, EKeys::E_AccentGrave}, {EKeys::Eight, EKeys::Underscore}};
	for (const FRow& Row : Rows)
	{
		const FName Id = Combat->AbilityAt(Row.Slot);
		if (!TestFalse(*FString::Printf(TEXT("une technique à la place %d"), Row.Slot + 1), Id.IsNone())) continue;
		TArray<FPress> Ways = {Hands.On(Board, Row.Action), Hands.On(Pad, Row.Action)};
		if (const FKey* Sign = Signs.Find(Ways[0].Key)) Ways.Add({FKey(), *Sign});
		for (const FPress& Way : Ways)
		{
			if (!Way.Key.IsValid()) { AddInfo(FString::Printf(TEXT("%s : aucune touche choisie sur cette machine"), Row.Action)); continue; }
			// Face à une créature inoffensive et increvable, reposé, sans recharge en cours.
			aelyra::Unit* Me = Scene.Edit(Hero);
			aelyra::Unit* It = Scene.Edit(Foe);
			for (TActorIterator<AAelyraCreature> Beast(Scene.World); Beast; ++Beast)
				if (aelyra::Unit* Other = Scene.Edit(*Beast)) { Other->power = .001; Other->poise = 0; }
			It->hp = It->hp_max = 1e6;
			Hero->TeleportTo(Foe->GetActorLocation() + FVector(-170, 0, 40), FRotator::ZeroRotator);
			Scene.Player->SetControlRotation((Foe->GetActorLocation() - Hero->GetActorLocation()).Rotation());
			Scene.Player->SetTarget(Foe);
			Me->hp = Me->hp_max;
			Me->endurance = 100;
			Me->gauge = Me->stats.gauge_max;
			Me->cooldowns.clear();
			Me->history.clear();
			Me->busy_until = 0;
			Hands.Pass(.3f);
			Hands.Tap(Way);
			Hands.Pass(1.6f);
			TArray<FString> Used;
			for (const auto& [Name, At] : Me->history) Used.Add(AelyraNative::ToString(Name));
			TestTrue(*FString::Printf(TEXT("%s, avec %s, lance %s et rien d'autre (%s)"), Row.Action, *Way.Name(), *AelyraNative::Spelled(Id), *FString::Join(Used, TEXT(", "))),
				Used.Num() == 1 && Used[0] == AelyraNative::Spelled(Id));
		}
	}
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraCraftTest, "Aelyra.Atelier", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraCraftTest::RunTest(const FString&)
{
	// Une hache faite à l'établi, une autre à gestes comptés, puis celle que l'on porte trempée par Faufiline, de l'autre côté de la porte.
	FStage Scene;
	if (!Scene.Open(*this)) return false;
	UAelyraProfileComponent* Profile = Scene.Player->GetProfile();
	const aelyra::Library* Data = FAelyraData::Get();
	const AAelyraFixture* Bench = Scene.Find(TEXT("bench_refuge"));
	const AAelyraFixture* Faufiline = Scene.Find(TEXT("npc_faufiline"));
	const AAelyraFixture* Door = Scene.Find(TEXT("door_refuge"));
	if (!TestTrue(TEXT("établi, porte et Faufiline posés"), Bench && Faufiline && Door)) return false;
	const auto Has = [Profile](const TCHAR* Item)
	{
		const FAelyraStack* Row = Profile->Bag.FindByPredicate([Item](const FAelyraStack& S) { return S.Item == FName(Item); });
		return Row ? Row->Count : int64(0);
	};
	TestTrue(TEXT("les métiers du livre, au premier niveau"), Profile->Trades.Num() == int32(Data->crafts.trades().size()) && Profile->Trades.Num() > 0 && Profile->Trades[0].Level == 1 && Profile->Trades[0].Made == 0);
	const int32 Free = Profile->WorksLeft;
	TestTrue(TEXT("les mains reposées, la table vide"), Free > 0 && Profile->Work.Recipe.IsNone());

	aelyra::Tempering Step;
	std::string Why;
	if (!TestTrue(TEXT("la hache du premier jour se trempe"), Data->crafts.step("tide_axe", Step, Why))) return false;
	const std::string Sack = Scene.Zone->GetRealm()->hero(Scene.Hero->GetCombat()->Id)->record->bag();
	std::vector<aelyra::Transfer> Gifts = {{"", Sack, "", Step.fee + 100, "essai"}};
	for (const auto& Row : Data->crafts.recipe("r_tide_axe")->inputs) Gifts.push_back({"", Sack, Row.first, Row.second * 2, "essai"});
	for (const auto& Row : Step.asks) Gifts.push_back({"", Sack, Row.first, Row.second, "essai"});
	if (!TestTrue(TEXT("de quoi travailler"), const_cast<aelyra::Realm*>(Scene.Zone->GetRealm())->ledger.apply(Gifts, Why))) return false;

	// Fabriquer.
	Profile->Request(TEXT("craft.make"), {TEXT("r_tide_axe"), TEXT("1")});
	Scene.Pass(.1f);
	TestEqual(TEXT("sans établi devant soi, rien"), Has(TEXT("tide_axe")), int64(0));
	TestTrue(TEXT("marcher jusqu'à l'établi"), Scene.Walk(Bench->GetActorLocation(), 150));
	Scene.Pass(.2f);
	TestEqual(TEXT("invite devant l'établi"), Scene.Player->GetFocusFinder()->Current.Target, FString(TEXT("bench_refuge")));
	Scene.Player->Interact();
	Scene.Pass(.1f);
	TestEqual(TEXT("à l'établi"), Profile->With, FName(TEXT("bench_refuge")));
	Profile->Request(TEXT("craft.make"), {TEXT("r_tide_axe"), TEXT("1")});
	Scene.Pass(.1f);
	TestEqual(TEXT("une hache"), Has(TEXT("tide_axe")), int64(1));
	TestTrue(TEXT("et une recette de plus à la forge"), Profile->Trades.ContainsByPredicate([](const FAelyraTrade& T) { return T.Trade == TEXT("forge") && T.Made == 1; }));

	// L'ouvrage soigné : on voit l'humeur et la suivante, et la dernière main le termine.
	Profile->Request(TEXT("work.start"), {TEXT("r_tide_axe"), TEXT("1")});
	Scene.Pass(.1f);
	TestTrue(TEXT("un ouvrage sur la table"), Profile->Work.Recipe == TEXT("r_tide_axe") && Profile->Work.Hold > 0 && !Profile->Work.Mood.IsNone() && !Profile->Work.Next.IsNone() && Profile->WorksLeft == Free - 1);
	const int32 Hold = Profile->Work.Hold;
	Profile->Request(TEXT("work.play"), {TEXT("shape")});
	Scene.Pass(.1f);
	TestTrue(TEXT("un geste : moins de tenue, plus de forme"), Profile->Work.Hold == Hold - 1 && Profile->Work.Form > 0 && Profile->Work.Last == TEXT("shape"));
	for (int32 Left = 1; Left < Hold; ++Left)
	{
		Profile->Request(TEXT("work.play"), {TEXT("rest")});
		Scene.Pass(.3f);
	}
	TestTrue(TEXT("à bout de gestes, l'ouvrage se pose tout seul"), Profile->Work.Recipe.IsNone() && Has(TEXT("tide_axe")) == 2);

	// Tremper ce que l'on porte : la pièce reste en main et frappe plus fort.
	const FVector Way = Door->GetActorLocation();
	TestTrue(TEXT("marcher jusqu'à la porte"), Scene.Walk(Way - FVector(150, 0, 0), 30));
	Profile->Request(TEXT("use"), {TEXT("door_refuge")});
	Scene.Pass(float(Data->rules.door_swing) + .2f);
	TestTrue(TEXT("passer sur le quai"), Scene.Walk(Way + FVector(200, 0, 0), 60));
	TestTrue(TEXT("marcher jusqu'à Faufiline"), Scene.Walk(Faufiline->GetActorLocation(), 180));
	Scene.Pass(.2f);
	Scene.Player->Interact();
	Scene.Pass(.1f);
	TestEqual(TEXT("devant Faufiline"), Profile->With, FName(TEXT("npc_faufiline")));
	const double Power = Scene.Unit()->stats.power;
	Profile->Request(TEXT("forge.temper"), {TEXT("tide_axe"), FString::Printf(TEXT("%lld"), int64(Step.fee)), TEXT("worn")});
	Scene.Pass(.1f);
	TestTrue(TEXT("la hache trempée est restée en main"), Profile->Worn.ContainsByPredicate([](const FAelyraWorn& W) { return W.Item == TEXT("tide_axe_t1"); }));
	TestTrue(*FString::Printf(TEXT("elle frappe plus fort (%.2f puis %.2f)"), Power, Scene.Unit()->stats.power), Scene.Unit()->stats.power > Power);
	TestEqual(TEXT("payée une fois"), Profile->Gold, int64(Data->starting_gold + 100 - 2 * Data->crafts.recipe("r_tide_axe")->fee));
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}
#endif
