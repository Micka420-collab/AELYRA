// Les corps dans un vrai monde : pentes, escaliers, bords, esquives, puis chaque technique sur un vrai squelette d'Unreal.
#if WITH_DEV_AUTOMATION_TESTS
#include "AelyraStage.h"
#include "AelyraAnimInstance.h"
#include "AelyraMovementComponent.h"
#include "AelyraPose.h"
#include "AelyraSettings.h"
#include "CollisionQueryParams.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "HAL/PlatformTime.h"
#include "Templates/UnrealTemplate.h"

using namespace AelyraTests;

namespace
{
	// Le parcours du terrain d'essai (AelyraTestGround.cpp), vu de sa rampe de 20 degrés.
	constexpr double Lane = -2000, Top = 200, StairRun = 30;
	const double Edge = Top / FMath::Tan(FMath::DegreesToRadians(20.)), StairsFrom = Edge + 400, StairsTo = StairsFrom + 11 * StairRun;

	// Ce qu'un corps a vécu d'un bout à l'autre d'un trajet.
	struct FTravel
	{
		int32 Aloft = 0;                          // images passées en l'air
		double Path = 0, Flat = 0, Time = 0;      // entre `From` et `To` seulement : chemin, chemin vu de dessus, durée
		bool bArrived = false;
		double Speed() const { return Path / FMath::Max(Time, 1e-3); }
		double Ground() const { return Flat / FMath::Max(Time, 1e-3); }
	};
	// Marche le long de X jusqu'à `Goal`, et mesure entre `From` et `To`.
	template <class TEach> FTravel Cross(FStage& Scene, double Goal, double From, double To, TEach Each)
	{
		FTravel Done;
		AAelyraCharacter* Hero = Scene.Hero;
		const double Sign = Goal > Hero->GetActorLocation().X ? 1 : -1;
		for (float Left = 15; Left > 0 && !Done.bArrived; Left -= Frame)
		{
			const FVector Was = Hero->GetActorLocation();
			Hero->AddMovementInput(FVector(Sign, 0, 0));
			Scene.Wrapper.TickTestWorld(Frame);
			const FVector Now = Hero->GetActorLocation();
			Done.Aloft += Hero->GetMovement()->IsFalling();
			if (FMath::Min(Was.X, Now.X) > From && FMath::Max(Was.X, Now.X) < To) { Done.Path += FVector::Dist(Was, Now); Done.Flat += FVector::Dist2D(Was, Now); Done.Time += Frame; }
			Done.bArrived = (Now.X - Goal) * Sign >= 0;
			Each();
		}
		return Done;
	}
	FTravel Cross(FStage& Scene, double Goal, double From, double To) { return Cross(Scene, Goal, From, To, [] {}); }

	void Put(FStage& Scene, const FVector& At) { Scene.Hero->TeleportTo(At, FRotator::ZeroRotator); Scene.Hero->GetMovement()->StopMovementImmediately(); Scene.Pass(.6f); }

	// Le mannequin du moteur : le même squelette que nos héros, aux deux vertèbres près.
	USkeletalMesh* Model() { return LoadObject<USkeletalMesh>(nullptr, TEXT("/Engine/Tutorial/SubEditors/TutorialAssets/Character/TutorialTPP.TutorialTPP")); }
	UAelyraAnimInstance* Dress(AAelyraBody* Body, USkeletalMesh* Mesh)
	{
		USkeletalMeshComponent* Skin = Body->GetMesh();
		Skin->SetSkeletalMeshAsset(Mesh);
		// Sans écran, rien n'est « rendu » : on demande la pose à chaque image.
		Skin->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
		Skin->bEnableUpdateRateOptimizations = false;
		Body->Dressed();
		return Cast<UAelyraAnimInstance>(Skin->GetAnimInstance());
	}

	// Le squelette d'Unreal, comparé à ce que la bibliothèque a demandé, et au sol qui est vraiment dessous.
	struct FWatch
	{
		const AAelyraBody* Body;
		const UAelyraAnimInstance* Moves;
		FVector Foot[2], Hand;
		bool bHeld[2] = {false, false}, bBegun = false;
		double Slide = 0, Sink = 0, Apart = 0, Fastest = 0, Reach = 0;
		int32 Steps = 0;
		FString Where;

		FVector Bone(const char* Name) const { return Body->GetMesh()->GetSocketLocation(FName(Name)); }
		void Look(bool bFeet = true)
		{
			const aelyra::gesture::Show& Show = Moves->GetShow();
			const FTransform Stands(FRotator(0, Body->GetActorRotation().Yaw, 0), Body->Feet());
			for (int32 J = 0; J < aelyra::gesture::kJoints; ++J)
			{
				const double Far = FVector::Dist(Bone(aelyra::gesture::name(aelyra::gesture::Joint(J))), Stands.TransformPosition(AelyraPose::ToVector(Show.body.at[J]) * AelyraNative::Meter));
				if (Far > Apart) { Apart = Far; Where = FString::Printf(TEXT("%s, %s à %.2f s"), *FString(aelyra::gesture::name(aelyra::gesture::Joint(J))), *Moves->Showing.ToString(), Show.time); }
			}
			const FVector Now = Bone("hand_r");
			if (bBegun) Fastest = FMath::Max(Fastest, FVector::Dist(Now - Body->GetActorLocation(), Hand) / Frame);
			Hand = Now - Body->GetActorLocation();
			Reach = FMath::Max(Reach, Hand.Size());
			for (int32 Side = 0; Side < 2 && bFeet; ++Side)
			{
				const FVector Ankle = Bone(Side ? "foot_l" : "foot_r"), Ball = Bone(Side ? "ball_l" : "ball_r");
				const bool bDown = Show.down[Side];
				if (bDown && bHeld[Side]) Slide = FMath::Max(Slide, FVector::Dist2D(Ankle, Foot[Side]));
				Steps += bDown && !bHeld[Side];
				bHeld[Side] = bDown;
				Foot[Side] = Ankle;
				FHitResult Hit;
				const FCollisionQueryParams Query(NAME_None, true, Body);
				if (Body->GetWorld()->LineTraceSingleByChannel(Hit, Ball + FVector(0, 0, 45), Ball - FVector(0, 0, 30), ECC_Visibility, Query) && !Hit.bStartPenetrating) Sink = FMath::Max(Sink, Hit.ImpactPoint.Z - Ball.Z);
			}
			bBegun = true;
		}
	};
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraTerrainTest, "Aelyra.Terrain", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraTerrainTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this)) return false;
	AAelyraCharacter* Hero = Scene.Hero;
	UAelyraMovementComponent* Move = Hero->GetMovement();
	const double Pace = Scene.Zone->GetRealm()->pace(Hero->GetCombat()->Id) * AelyraNative::Meter;

	// Monter une rampe, descendre un escalier, puis revenir : jamais un pied en l'air, jamais un à-coup de vitesse.
	Put(Scene, {-250, Lane, 100});
	const FTravel Climb = Cross(Scene, Edge + 200, 60, Edge - 60);
	TestTrue(TEXT("la rampe se monte"), Climb.bArrived && FMath::Abs(Hero->Feet().Z - Top) < 5);
	TestEqual(TEXT("rampe montée sans quitter le sol"), Climb.Aloft, 0);
	TestNearlyEqual(TEXT("même allure le long de la pente qu'à plat"), Climb.Speed(), Pace, Pace * .05);
	const FTravel Down = Cross(Scene, StairsTo + 250, StairsFrom, StairsTo);
	TestTrue(TEXT("l'escalier se descend"), Down.bArrived && FMath::Abs(Hero->Feet().Z) < 5);
	TestEqual(TEXT("escalier descendu sans quitter le sol"), Down.Aloft, 0);
	TestTrue(*FString::Printf(TEXT("l'escalier ne freine pas en descendant (%.0f sur %.0f cm/s)"), Down.Ground(), Pace), Down.Ground() > Pace * .85 && Down.Ground() < Pace * 1.05);
	const FTravel Back = Cross(Scene, StairsFrom - 200, StairsFrom, StairsTo);
	TestTrue(TEXT("l'escalier se monte"), Back.bArrived && FMath::Abs(Hero->Feet().Z - Top) < 5);
	TestEqual(TEXT("escalier monté sans quitter le sol"), Back.Aloft, 0);
	TestTrue(*FString::Printf(TEXT("l'escalier ne freine pas en montant (%.0f sur %.0f cm/s)"), Back.Ground(), Pace), Back.Ground() > Pace * .8 && Back.Ground() < Pace * 1.05);
	const FTravel Fall = Cross(Scene, -150, 60, Edge - 60);
	TestEqual(TEXT("rampe descendue sans quitter le sol"), Fall.Aloft, 0);
	TestNearlyEqual(TEXT("même allure en descendant"), Fall.Speed(), Pace, Pace * .05);

	// La pente raide se gravit, le bloc de soixante-dix centimètres non.
	Put(Scene, {-150, -1500, 100});
	const FTravel Steep = Cross(Scene, 400, 60, 200);
	TestTrue(TEXT("une pente de 38 degrés se gravit"), Steep.bArrived && Steep.Aloft == 0 && FMath::Abs(Hero->Feet().Z - Top) < 5);
	Put(Scene, {900, -1500, 100});
	for (float Left = 1; Left > 0; Left -= Frame) { Hero->AddMovementInput(FVector(1, 0, 0)); Scene.Wrapper.TickTestWorld(Frame); }
	TestTrue(TEXT("un bloc trop haut arrête"), Hero->GetActorLocation().X < 1100 && Hero->Feet().Z < 5);

	// Sauter au bord : juste après l'avoir quitté, oui ; trop tard, non ; juste avant de toucher le sol, dès qu'on le touche.
	struct FLeap { float After; bool bNow, bLanding; const TCHAR* What; };
	for (const FLeap& Leap : {FLeap{.05f, true, false, TEXT("un saut juste après le bord part")}, FLeap{.19f, false, false, TEXT("un saut trop tard ne part pas")}, FLeap{.30f, false, true, TEXT("un saut pressé juste avant le sol part en le touchant")}})
	{
		Put(Scene, {1230, -1500, 165});
		if (!TestTrue(TEXT("debout sur le bloc"), FMath::Abs(Hero->Feet().Z - 70) < 5)) return false;
		for (float Left = 2; Left > 0 && !Move->IsFalling(); Left -= Frame) { Hero->AddMovementInput(FVector(1, 0, 0)); Scene.Wrapper.TickTestWorld(Frame); }
		Scene.Pass(Leap.After);
		const bool bAloft = Move->IsFalling();
		Hero->Jump();
		bool bNow = false, bLanding = false;
		for (int32 Step = 0; Step < 24; ++Step)
		{
			Scene.Wrapper.TickTestWorld(Frame);
			if (Hero->GetVelocity().Z > 100) (Step < 3 ? bNow : bLanding) = true;
			if (Step == 2) Hero->StopJumping();
			if (bNow) break;
		}
		TestTrue(*FString::Printf(TEXT("%s (en l'air %d, tout de suite %d, au sol %d)"), Leap.What, bAloft, bNow, bLanding), bAloft && bNow == Leap.bNow && bLanding == Leap.bLanding);
		Scene.Pass(1.2f);
	}

	// Esquiver dans un escalier ou sur une rampe couvre la même distance qu'à plat.
	const aelyra::Rules& Rules = FAelyraData::Get()->reference.rules;
	const double Far = Rules.dodge_distance * AelyraNative::Meter;
	struct FDash { FVector From; double Way; const TCHAR* What; };
	for (const FDash& Dash : {FDash{{StairsFrom - 40, Lane, Top + 95}, 1, TEXT("en descendant l'escalier")}, FDash{{StairsTo + 60, Lane, 95}, -1, TEXT("en montant l'escalier")}, FDash{{-20, Lane, 95}, 1, TEXT("en montant la rampe")}, FDash{{Edge + 30, Lane, Top + 95}, -1, TEXT("en descendant la rampe")}})
	{
		Put(Scene, Dash.From);
		Scene.Pass(1.5f);
		const FVector From = Hero->GetActorLocation();
		TestTrue(*FString::Printf(TEXT("esquive acceptée %s"), Dash.What), Hero->GetCombat()->Dodge(FVector(Dash.Way, 0, 0)));
		int32 Aloft = 0;
		for (float Left = float(Rules.dodge_duration) + .3f; Left > 0; Left -= Frame) { Scene.Wrapper.TickTestWorld(Frame); Aloft += Move->IsFalling(); }
		const double Went = FVector::Dist2D(From, Hero->GetActorLocation());
		TestTrue(*FString::Printf(TEXT("esquive entière %s : %.0f sur %.0f cm"), Dash.What, Went, Far), FMath::Abs(Went - Far) < Far * .12);
		AddInfo(FString::Printf(TEXT("%s : %.0f cm, %d images en l'air"), Dash.What, Went, Aloft));
	}
	AddInfo(FString::Printf(TEXT("pas %.0f cm/s ; rampe %.0f et %.0f ; escalier %.0f et %.0f"), Pace, Climb.Speed(), Fall.Speed(), Down.Ground(), Back.Ground()));
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraBodyTest, "Aelyra.Corps", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraBodyTest::RunTest(const FString&)
{
	const TSharedPtr<const aelyra::gesture::Book> Book = FAelyraData::Gestures();
	if (!TestTrue(TEXT("les gestes se chargent"), Book.IsValid())) return false;
	USkeletalMesh* Mesh = Model();
	if (!TestNotNull(TEXT("mannequin du moteur"), Mesh)) return false;
	// Le modèle et l'arme de son école viennent des réglages du projet, sans aucun Blueprint.
	UStaticMesh* Rod = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UAelyraSettings* Choices = GetMutableDefault<UAelyraSettings>();
	TMap<FName, TSoftObjectPtr<USkeletalMesh>> Models;
	TMap<FName, TSoftObjectPtr<UStaticMesh>> Weapons;
	Models.Add(TEXT("blade"), Mesh);
	Weapons.Add(TEXT("blade"), Rod);
	const TGuardValue<TMap<FName, TSoftObjectPtr<USkeletalMesh>>> KeepModels(Choices->Models, Models);
	const TGuardValue<TMap<FName, TSoftObjectPtr<UStaticMesh>>> KeepWeapons(Choices->Weapons, Weapons);
	FStage Scene;
	if (!Scene.Open(*this, TEXT("blade"), TEXT("Yin"))) return false;
	AAelyraCharacter* Hero = Scene.Hero;
	UAelyraCombatComponent* Combat = Hero->GetCombat();
	USkeletalMeshComponent* Skin = Hero->GetMesh();
	TestTrue(TEXT("il porte le modèle de son école"), Skin->GetSkeletalMeshAsset() == Mesh);
	UAelyraAnimInstance* Moves = Dress(Hero, Mesh);
	if (!TestNotNull(TEXT("un modèle sans animations reçoit les gestes"), Moves)) return false;
	const UStaticMeshComponent* Weapon = nullptr;
	for (const UStaticMeshComponent* Part : TInlineComponentArray<UStaticMeshComponent*>(Hero)) if (Part->GetAttachParent() == Skin && Part->GetStaticMesh() == Rod) Weapon = Part;
	if (!TestNotNull(TEXT("et son arme"), Weapon)) return false;
	TestTrue(TEXT("tenue par l'os de l'arme"), Weapon->GetAttachSocketName() == Moves->WeaponBone);

	// Debout : les deux pieds portent, la tête est en haut, le squelette est celui que la bibliothèque a calculé.
	Put(Scene, {-250, Lane, 100});
	FWatch Still{Hero, Moves};
	for (int32 Step = 0; Step < 60; ++Step) { Scene.Wrapper.TickTestWorld(Frame); Still.Look(); }
	TestTrue(TEXT("debout sur ses deux pieds"), Moves->GetShow().down[0] && Moves->GetShow().down[1]);
	TestTrue(TEXT("la tête en haut"), Still.Bone("head").Z > 130);
	TestTrue(*FString::Printf(TEXT("squelette posé là où il faut : %.2f cm (%s)"), Still.Apart, *Still.Where), Still.Apart < 1);
	TestTrue(*FString::Printf(TEXT("debout, rien ne bouge au sol : %.2f cm"), Still.Slide), Still.Slide < .05);
	// Il regarde devant lui : la pointe du pied est devant la cheville.
	TestTrue(TEXT("il regarde devant lui"), (Still.Bone("ball_r") - Still.Bone("foot_r")).Dot(Hero->GetActorForwardVector()) > 5);

	// Rampe et escalier, aller et retour : aucun pied posé ne glisse.
	FWatch Walk{Hero, Moves};
	Cross(Scene, StairsTo + 250, 0, 1, [&] { Walk.Look(); });
	Cross(Scene, -150, 0, 1, [&] { Walk.Look(); });
	TestTrue(*FString::Printf(TEXT("aucun pied posé ne glisse : %.2f cm"), Walk.Slide), Walk.Slide < .6);
	TestTrue(*FString::Printf(TEXT("pointe du pied dans le sol : %.1f cm au plus"), Walk.Sink), Walk.Sink < 12);
	TestTrue(*FString::Printf(TEXT("%d pas comptés"), Walk.Steps), Walk.Steps > 20);
	AddInfo(FString::Printf(TEXT("marche : glissement %.2f cm, pointe dans le sol %.1f cm, %d pas"), Walk.Slide, Walk.Sink, Walk.Steps));

	// Une technique et une esquive, demandées comme un joueur : le corps les montre.
	const auto Shows = [&](float Seconds, auto Wanted) { for (; Seconds > 0; Seconds -= Frame) { Scene.Wrapper.TickTestWorld(Frame); if (Wanted(AelyraNative::ToStd(Moves->Showing))) return true; } return false; };
	TestTrue(TEXT("esquive acceptée"), Combat->Dodge(FVector(1, 0, 0)));
	TestTrue(TEXT("l'esquive se voit"), Shows(.2f, [](const std::string& Id) { return Id.rfind("esquive_", 0) == 0; }));
	Scene.Pass(1.5f);
	Hero->TeleportTo(FVector(1500, 0, 100), FRotator::ZeroRotator);
	Scene.Pass(1.5f);
	AAelyraCreature* Foe = Scene.Nearest();
	if (!TestNotNull(TEXT("un camp s'est réveillé"), Foe)) return false;
	Hero->TeleportTo(Foe->GetActorLocation() + FVector(-180, 0, 40), FRotator::ZeroRotator);
	Scene.Player->SetTarget(Foe);
	Scene.Pass(.3f);
	Scene.Player->UseSlot(0);
	const std::string First = AelyraNative::ToStd(Combat->AbilityAt(0));
	TestTrue(*FString::Printf(TEXT("la technique demandée se voit (%s)"), *Combat->AbilityAt(0).ToString()), Shows(.3f, [&](const std::string& Id) { return Id == First; }));

	// Un coup reçu se voit dans le dos, puis s'efface.
	Scene.Pass(2);
	FAelyraCue Blow;
	Blow.Kind = TEXT("damage");
	Blow.What = TEXT("ab_axe_1");
	Blow.Amount = Combat->HealthMax * .2f;
	Blow.Source = Foe;
	const FVector Was = Skin->GetSocketLocation(TEXT("head")) - Hero->GetActorLocation();
	Hero->Show(Blow);
	double Shaken = 0;
	for (int32 Step = 0; Step < 15; ++Step) { Scene.Wrapper.TickTestWorld(Frame); Shaken = FMath::Max(Shaken, FVector::Dist(Skin->GetSocketLocation(TEXT("head")) - Hero->GetActorLocation(), Was)); }
	TestTrue(*FString::Printf(TEXT("le corps accuse le coup : la tête bouge de %.1f cm"), Shaken), Shaken > 2 && Shaken < 60);

	// Tomber, suivre son poids, se relever.
	Put(Scene, {-250, 0, 100});
	Scene.Edit(Hero)->alive = false;
	Scene.Edit(Hero)->hp = 0;
	TestTrue(TEXT("il s'affaisse"), Shows(.3f, [](const std::string& Id) { return Id == "mort"; }));
	Scene.Pass(Hero->FallAfter + .1f);
	TestTrue(TEXT("puis son poids l'emporte"), Skin->IsSimulatingPhysics());
	double Highest = 0;
	for (float Left = 2.5f; Left > 0; Left -= Frame) { Scene.Wrapper.TickTestWorld(Frame); for (const char* Bone : {"pelvis", "head", "hand_l", "hand_r", "foot_l", "foot_r"}) Highest = FMath::Max(Highest, Skin->GetSocketLocation(FName(Bone)).Z); }
	TestTrue(*FString::Printf(TEXT("rien ne le lance en l'air : %.0f cm au plus"), Highest), Highest < 140);
	const double Pelvis = Skin->GetSocketLocation(TEXT("pelvis")).Z, Head = Skin->GetSocketLocation(TEXT("head")).Z;
	const FName Hand = Weapon->GetAttachSocketName();
	TestTrue(*FString::Printf(TEXT("son arme est restée dans sa main (%s)"), *Hand.ToString()), Hand != Moves->WeaponBone && FVector::Dist(Weapon->GetComponentLocation(), Skin->GetSocketLocation(Hand)) < 30);
	TestTrue(*FString::Printf(TEXT("il gît sur le sol, pas dessous (bassin à %.0f cm, tête à %.0f cm)"), Pelvis, Head), Pelvis > -2 && Pelvis < 60 && Head > -5 && Head < 90);
	Scene.Edit(Hero)->hp = Combat->HealthMax;
	Scene.Edit(Hero)->alive = true;
	Scene.Pass(1.5f);
	TestTrue(TEXT("relevé, l'animation reprend le corps"), Combat->bAlive && !Skin->IsSimulatingPhysics());
	TestTrue(TEXT("et l'arme suit de nouveau ses gestes"), Weapon->GetAttachSocketName() == Moves->WeaponBone);
	FWatch Risen{Hero, Moves};
	for (int32 Step = 0; Step < 10; ++Step) { Scene.Wrapper.TickTestWorld(Frame); Risen.Look(); }
	TestTrue(*FString::Printf(TEXT("et le modèle est revenu sous la capsule : %.2f cm"), Risen.Apart), Risen.Apart < 1 && Risen.Bone("head").Z > 130);

	// Chaque technique de chaque école sur ce squelette : bon geste, bonne arme, aucun os déplacé. Ce corps-là n'est dans aucune zone.
	AAelyraCharacter* Puppet = Scene.World->SpawnActor<AAelyraCharacter>(FVector(-600, 800, 90), FRotator::ZeroRotator);
	UAelyraAnimInstance* Acts = Puppet ? Dress(Puppet, Mesh) : nullptr;
	if (!TestNotNull(TEXT("un corps pour les gestes"), Acts)) return false;
	UAelyraCombatComponent* Played = Puppet->GetCombat();
	Played->bFighting = true;
	int32 Count = 0;
	double Apart = 0, Askew = 0, Fastest = 0;
	for (const auto& Entry : Book->all())
	{
		const aelyra::gesture::Gesture& Sheet = Entry.second;
		if (Entry.first.rfind("ab_", 0) != 0 || Sheet.weapon.empty()) continue;
		++Count;
		const FString Name = AelyraNative::ToString(Entry.first);
		Acts->Weapon = AelyraNative::ToName(Sheet.weapon);
		Scene.Pass(.3f);
		FAelyraGesture& Told = Played->Gesture;
		Told = FAelyraGesture();
		Told.Serial = Count;
		Told.Ability = AelyraNative::ToName(Entry.first);
		Told.Start = Played->ServerTime();
		Told.Strike = Told.Start + float(Sheet.drawn);
		Told.Beat = EAelyraBeat::Ready;
		FWatch Seen{Puppet, Acts};
		bool bShown = false;
		for (float Spent = 0; Spent < Sheet.end + .3; Spent += Frame)
		{
			if (Spent > Sheet.drawn) { Told.Beat = EAelyraBeat::Strike; Told.Touched = 1; }
			if (Spent > Sheet.end) Told.Beat = EAelyraBeat::None;
			Scene.Wrapper.TickTestWorld(Frame);
			Seen.Look(false);
			bShown |= Acts->Showing == Told.Ability;
			const FVector Blade = AelyraPose::ToVector(Acts->GetShow().body.blade).GetSafeNormal();
			Askew = FMath::Max(Askew, FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Puppet->GetMesh()->GetSocketTransform(Acts->WeaponBone).GetUnitAxis(EAxis::Z).Dot(Blade), -1., 1.))));
		}
		TestTrue(*FString::Printf(TEXT("%s se joue"), *Name), bShown);
		TestTrue(*FString::Printf(TEXT("%s : squelette juste à %.2f cm (%s)"), *Name, Seen.Apart, *Seen.Where), Seen.Apart < 1);
		TestTrue(*FString::Printf(TEXT("%s : la main va à %.0f m/s au plus"), *Name, Seen.Fastest / 100), Seen.Fastest > 100 && Seen.Fastest < 6200);
		Apart = FMath::Max(Apart, Seen.Apart);
		Fastest = FMath::Max(Fastest, Seen.Fastest);
	}
	TestTrue(*FString::Printf(TEXT("%d techniques jouées"), Count), Count >= 46);
	TestTrue(*FString::Printf(TEXT("l'arme suit sa fiche à %.2f degrés près"), Askew), Askew < 1);
	AddInfo(FString::Printf(TEXT("%d techniques : os à %.2f cm près, arme à %.2f degrés, main à %.0f m/s au plus"), Count, Apart, Askew, Fastest / 100));
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

// Ce que coûtent trente joueurs à l'écran, tous au plus près et sans aucun allègement : zone, déplacements, pieds, gestes, os. Sans
// carte graphique : le dessin de l'image n'est pas compté.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraCrowdTest, "Aelyra.Charge", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraCrowdTest::RunTest(const FString&)
{
	USkeletalMesh* Mesh = Model();
	FStage Scene;
	if (!TestNotNull(TEXT("mannequin du moteur"), Mesh) || !Scene.Open(*this)) return false;
	constexpr int32 Crowd = 30;
	struct FTime { double Middle = 0, Worst = 0; };
	// Durée d'une image : au milieu, et celle que cinq images sur cent dépassent.
	const auto Measure = [&](float Seconds, auto Each)
	{
		TArray<double> Took;
		for (; Seconds > 0; Seconds -= Frame)
		{
			Each();
			const double From = FPlatformTime::Seconds();
			Scene.Wrapper.TickTestWorld(Frame);
			Took.Add((FPlatformTime::Seconds() - From) * 1000);
		}
		Took.Sort();
		return FTime{Took[Took.Num() / 2], Took[Took.Num() * 95 / 100]};
	};
	Scene.Pass(.5f);
	const FTime Alone = Measure(2, [] {});
	TArray<AAelyraCharacter*> Bodies;
	TArray<FVector> Homes;
	for (int32 N = 0; N < Crowd; ++N)
	{
		Homes.Add(FVector(-2000 + 400 * (N % 6), 800 + 400 * (N / 6), 100));
		Bodies.Add(Scene.Add(FString::Printf(TEXT("foule%d"), N), Homes.Last()));
		if (!TestNotNull(TEXT("chacun son geste"), Dress(Bodies.Last(), Mesh))) return false;
	}
	Scene.Pass(1);
	const FTime Still = Measure(2, [] {});
	float Clock = 0;
	const auto Walk = [&]
	{
		Clock += Frame;
		for (int32 N = 0; N < Crowd; ++N) Bodies[N]->AddMovementInput(FRotator(0, 90 * Clock + 37 * N, 0).Vector());
	};
	const FTime Walking = Measure(4, Walk);
	int32 Frames = 0, Struck = 0;
	const FTime Fighting = Measure(4, [&]
	{
		Walk();
		// Chacun frappe dès qu'il le peut, sans que tous partent à la même image.
		if (AAelyraCharacter* Body = Bodies[Frames++ % Crowd])
		{
			Scene.Edit(Body)->endurance = 100;
			Struck += Body->GetCombat()->UseAbilityAt(Body->GetCombat()->AbilityAt(0), Body->Feet() + Body->GetActorForwardVector() * 200);
		}
	});
	for (int32 N = 0; N < Crowd; ++N) TestTrue(TEXT("chacun a marché, et vit"), Bodies[N]->GetCombat()->bAlive && FVector::Dist2D(Bodies[N]->GetActorLocation(), Homes[N]) > 30);
	TestTrue(*FString::Printf(TEXT("%d coups demandés"), Struck), Struck > Crowd);
	const double Cost = (Fighting.Middle - Alone.Middle) / Crowd;
	AddInfo(FString::Printf(TEXT("une image, au milieu puis au pire de vingt : seul %.2f et %.2f ms ; %d debout %.2f et %.2f ms ; en marche %.2f et %.2f ms ; en combat %.2f et %.2f ms, soit %.3f ms par personne"),
		Alone.Middle, Alone.Worst, Crowd, Still.Middle, Still.Worst, Walking.Middle, Walking.Worst, Fighting.Middle, Fighting.Worst, Cost));
	// Large exprès : un PC occupé ralentit tout. Il ne crie que si le coût change d'ordre de grandeur.
	TestTrue(*FString::Printf(TEXT("%.3f ms par personne en combat"), Cost), Cost < 1);
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

// Les quinze départs : chaque école avec chaque voie, et leurs dix techniques demandées par les touches d'un joueur. Avec la première
// voie, debout face à sa cible ; avec la deuxième, en tournant autour d'elle, une fois sur deux en sautant ; avec la troisième, sur une
// pente de 18 degrés, une fois sur deux au sortir d'une esquive.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraStartsTest, "Aelyra.Departs", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraStartsTest::RunTest(const FString&)
{
	using aelyra::Shape;
	const aelyra::Library* Data = FAelyraData::Get();
	USkeletalMesh* Mesh = Model();
	if (!TestNotNull(TEXT("données"), Data) || !TestNotNull(TEXT("mannequin du moteur"), Mesh)) return false;
	const FName Voies[] = {TEXT("Kwang"), TEXT("Yin"), TEXT("Voyageur")};
	const double Rise = FMath::Tan(FMath::DegreesToRadians(18.)), Thick = 10 / FMath::Cos(FMath::DegreesToRadians(18.));
	int32 Played = 0;
	FString Missed;
	for (int32 Ground = 0; Ground < 3; ++Ground)
	{
		double Slide = 0, Apart = 0, Late = 0;
		FString Slid;
		for (const auto& Starter : Data->starters)
		{
			const FName Class = AelyraNative::ToName(Starter.first);
			FStage Scene;
			if (!Scene.Open(*this, Class, Voies[Ground], false, 24)) return false;
			AAelyraCharacter* Hero = Scene.Hero;
			UAelyraCombatComponent* Combat = Hero->GetCombat();
			UAelyraAnimInstance* Moves = Dress(Hero, Mesh);
			if (!TestNotNull(TEXT("un corps qui reçoit les gestes"), Moves)) return false;
			Hero->TeleportTo(FVector(1500, 0, 100), FRotator::ZeroRotator);
			Scene.Pass(1.5f);
			AAelyraCreature* Foe = Scene.Nearest();
			if (!TestNotNull(*FString::Printf(TEXT("%s : un camp s'est réveillé"), *Class.ToString()), Foe)) return false;
			// Un adversaire qui encaisse : ni coup, ni pas, ni ouverture. Les autres attendent plus loin.
			for (TActorIterator<AAelyraCreature> It(Scene.World); It; ++It)
			{
				aelyra::Unit* Beast = Scene.Edit(*It);
				if (!Beast) continue;
				Beast->action = aelyra::Action();
				Beast->acting = false;
				Beast->stats.abilities.clear();
				Beast->stats.trait.clear();
				Beast->stats.speed = 0;
				Beast->stats.leash = Beast->stats.poise_max = Beast->hp = Beast->hp_max = 1e9;
				if (*It != Foe) It->TeleportTo(FVector(1500, 2500, 100), FRotator::ZeroRotator);
			}
			if (Ground == 2)
			{
				AActor* Ramp = Scene.World->SpawnActor<AActor>();
				UBoxComponent* Slab = NewObject<UBoxComponent>(Ramp);
				Ramp->SetRootComponent(Slab);
				Slab->SetBoxExtent(FVector(1200, 600, 10));
				Slab->SetCollisionProfileName(TEXT("BlockAll"));
				Slab->RegisterComponent();
				Ramp->SetActorLocationAndRotation(FVector(1500, 0, 400), FRotator(18, 0, 0));
			}
			// Un point du terrain, et un corps posé dessus.
			const auto Stand = [&](AAelyraBody* Body, double Along, double Aside)
			{
				Body->TeleportTo(FVector(1500 + Along, Aside, (Ground == 2 ? 400 + Thick + Along * Rise : 0) + Body->GetSimpleCollisionHalfHeight() + 6), FRotator::ZeroRotator);
				Body->GetCharacterMovement()->StopMovementImmediately();
			};
			AAelyraCharacter* Mate = Starter.first == "staff" ? Scene.Add(TEXT("ami"), FVector(1700, 250, 100)) : nullptr;
			const auto Rested = [&]
			{
				aelyra::Unit* Me = Scene.Edit(Hero);
				Me->hp = Me->hp_max * .6;
				Me->endurance = Me->stats.endurance_max;
				Me->gauge = Me->stats.gauge_max;
				Me->busy_until = 0;
				Me->cooldowns.clear();
				Me->statuses.clear();
				Scene.Edit(Foe)->statuses.clear();
				Scene.Edit(Foe)->poise = 0;
			};
			for (int32 Slot = 0; Slot < 10; ++Slot)
			{
				const FName Id = Combat->AbilityAt(Slot);
				const aelyra::Ability* Known = Id.IsNone() ? nullptr : Scene.Player->GetProfile()->Known(Id);
				const FString What = FString::Printf(TEXT("%s, %s, %s"), *Class.ToString(), *Voies[Ground].ToString(), *Id.ToString());
				if (!TestNotNull(*(What + TEXT(" : apprise")), Known)) continue;
				const bool bFriendly = Known->shape == Shape::Self || Known->shape == Shape::Ally || Known->shape == Shape::AlliesAround;
				const bool bCircles = Ground == 1, bJumps = bCircles && Slot % 2, bDodges = Ground == 2 && Slot % 2;
				const double Gap = bFriendly ? 300 : 100 * FMath::Clamp(Known->shape == Shape::Around ? Known->radius * .6 : Known->range * .75, 1.3, 6.);
				bool bRevives = false, bLands = false;
				for (const aelyra::Effect& Each : Known->effects) { bRevives |= Each.type == aelyra::Fx::Revive; bLands |= Each.lands; }

				// Chacun à sa place, reposé.
				const double Roll = 100 * Data->reference.rules.dodge_distance;
				Stand(Foe, Gap - 400, 0);
				Stand(Hero, -400, bDodges ? -Roll : 0);
				Scene.Player->SetTarget(Foe);
				Scene.Player->SetControlRotation(FRotator::ZeroRotator);
				if (Mate) { Stand(Mate, 200, 250); Scene.Edit(Mate)->alive = !bRevives; Scene.Edit(Mate)->hp = bRevives ? 0 : Scene.Edit(Mate)->hp_max * .5; }
				Rested();
				Scene.Pass(.5f);
				if (Known->needs_echo) { Scene.Player->UseSlot(2); Scene.Pass(1.8f); }
				Rested();
				Scene.Pass(.1f);

				FWatch Seen{Hero, Moves};
				const auto Tick = [&]
				{
					if (bCircles)
					{
						const FVector Out = (Hero->GetActorLocation() - Foe->GetActorLocation()).GetSafeNormal2D();
						Scene.Player->SetControlRotation((-Out).Rotation());
						Hero->AddMovementInput(FVector(-Out.Y, Out.X, 0));
					}
					Scene.Wrapper.TickTestWorld(Frame);
					Seen.Look();
				};
				const auto Spend = [&](double Seconds) { for (; Seconds > 0; Seconds -= Frame) Tick(); };
				if (bCircles) Spend(.3);
				if (bJumps) { Hero->Jump(); Spend(.1); TestTrue(*(What + TEXT(" : en l'air")), Hero->GetMovement()->IsFalling()); }
				if (bDodges) { TestTrue(*(What + TEXT(" : esquive acceptée")), Combat->Dodge(FVector(0, 1, 0))); Spend(Data->reference.rules.dodge_duration - .1); }

				// La touche, puis tout le geste jusqu'au retour en garde.
				const int32 Before = Combat->Gesture.Serial;
				const double Had = Scene.Unit()->endurance, Life = Scene.Unit()->hp, Hurt = Scene.Edit(Foe)->hp;
				Scene.Edit(Hero)->guarded_at = Scene.Zone->GetRealm()->now();
				Scene.Player->UseSlot(Slot);
				bool bShown = false, bStruck = false, bBack = false;
				float Said = -1, Cool = 0;
				double Least = Had;
				int32 Touched = 0;
				for (double Spent = 0; Spent < Known->cast + Known->recover + 3 && !bBack; Spent += Frame)
				{
					Tick();
					const FAelyraGesture& Now = Combat->Gesture;
					if (Now.Serial == Before || Now.Ability != Id) continue;
					bShown |= Moves->Showing == Id;
					Least = FMath::Min(Least, Scene.Unit()->endurance);
					if (Now.Beat == EAelyraBeat::Ready) Said = Now.Strike;
					else if (!bStruck)
					{
						bStruck = Now.Beat == EAelyraBeat::Strike || Now.Beat == EAelyraBeat::Done;
						Late = FMath::Max(Late, FMath::Abs(double(Combat->ServerTime() - Now.Strike)));
						if (Said >= 0) Late = FMath::Max(Late, FMath::Abs(double(Now.Strike - Said)));
						Cool = Combat->CooldownLeft(Id);
						Touched = Now.Touched;
					}
					else bBack = Now.Beat != EAelyraBeat::Strike && Moves->Showing.IsNone();
				}
				if (!bStruck)
				{
					const aelyra::Reply Why = const_cast<aelyra::Realm*>(Scene.Zone->GetRealm())->ask(Combat->Id, AelyraNative::ToStd(Id), bFriendly ? 0 : Foe->GetCombat()->Id);
					AddError(FString::Printf(TEXT("%s : rien n'est parti (%s)"), *What, *AelyraNative::ToString(Why.ok ? "acceptée au second essai" : Why.why)));
					continue;
				}
				++Played;
				TestTrue(*(What + TEXT(" : le corps la montre")), bShown);
				TestTrue(*(What + TEXT(" : puis revient en garde")), bBack);
				TestTrue(*FString::Printf(TEXT("%s : endurance dépensée, %.1f pour %.1f"), *What, Had - Least, Known->cost), FMath::Abs(Had - Least - Known->cost) < .6);
				// La recharge d'un bond court depuis son départ, pas depuis son coup.
				const double Due = FMath::Max(0., Known->cooldown - (bLands ? aelyra::kLeap : 0));
				TestTrue(*FString::Printf(TEXT("%s : recharge de %.1f s, %.1f attendue"), *What, Cool, Due), FMath::Abs(Cool - Due) < .15);
				if (!bFriendly)
				{
					// En tournant, un cône ou une ligne qui se prépare longtemps peut manquer : c'est le jeu, pas un défaut.
					const bool bMayMiss = bCircles && Known->cast > .2 && (Known->shape == Shape::Cone || Known->shape == Shape::Line);
					if (bMayMiss && !Touched) Missed += TEXT(" ") + Id.ToString();
					else TestTrue(*(What + TEXT(" : elle touche, et blesse si elle a de la puissance")), Touched > 0 && (Scene.Edit(Foe)->hp < Hurt) == (Known->power > 0));
				}
				if (bRevives && Mate) TestTrue(*(What + TEXT(" : l'ami est relevé")), Scene.Edit(Mate)->alive);
				TestTrue(*FString::Printf(TEXT("%s : squelette juste à %.2f cm (%s)"), *What, Seen.Apart, *Seen.Where), Seen.Apart < 1);
				TestTrue(*FString::Printf(TEXT("%s : pied posé, glissement %.2f cm"), *What, Seen.Slide), Seen.Slide < .6);
				TestTrue(*(What + TEXT(" : il est resté entier")), Combat->bAlive && Scene.Unit()->hp >= Life - 1);
				if (Seen.Slide > Slide) { Slide = Seen.Slide; Slid = What; }
				Apart = FMath::Max(Apart, Seen.Apart);
			}
			Scene.Wrapper.ForwardErrorMessages(this);
		}
		TestTrue(*FString::Printf(TEXT("le coup part à l'heure dite, à %.0f ms près"), Late * 1000), Late < .07);
		const TCHAR* const Where[] = {TEXT("debout sur le plat"), TEXT("en tournant et en sautant"), TEXT("sur une pente et au sortir d'une esquive")};
		AddInfo(FString::Printf(TEXT("%s : glissement d'un pied posé %.2f cm au plus (%s), os à %.2f cm près, coup à %.0f ms près"), Where[Ground], Slide, *Slid, Apart, Late * 1000));
	}
	TestEqual(TEXT("dix techniques pour chacun des quinze départs"), Played, 150);
	AddInfo(FString::Printf(TEXT("%d techniques jouées ; parties dans le vide en tournant :%s"), Played, Missed.IsEmpty() ? TEXT(" aucune") : *Missed));
	return !HasAnyErrors();
}

// Chaque technique face à un mur, dos au mur et de côté, mesurée sur les os d'Unreal : sans la règle puis avec.
// La tête suit qui compte : celui qu'une scène désigne, puis celui que vise un geste ; et elle revient quand plus rien ne la retient.
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraGazeTest, "Aelyra.Regard", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraGazeTest::RunTest(const FString&)
{
	USkeletalMesh* Mesh = Model();
	FStage Scene;
	if (!TestNotNull(TEXT("mannequin du moteur"), Mesh) || !Scene.Open(*this, TEXT("blade"), TEXT("Yin"))) return false;
	const FVector Spot(-600, 800, 90);
	AAelyraCharacter* Puppet = Scene.World->SpawnActor<AAelyraCharacter>(Spot, FRotator::ZeroRotator);
	AAelyraCharacter* Other = Scene.World->SpawnActor<AAelyraCharacter>(Spot + FRotator(0, 50, 0).RotateVector(FVector(300, 0, 0)), FRotator::ZeroRotator);
	UAelyraAnimInstance* Acts = Puppet ? Dress(Puppet, Mesh) : nullptr;
	if (!TestNotNull(TEXT("un corps"), Acts) || !TestNotNull(TEXT("et quelqu'un"), Other)) return false;
	const auto Skull = [Puppet]() { return Puppet->GetMesh()->GetSocketQuaternion(TEXT("head")); };
	const auto Turned = [](const FQuat& From, const FQuat& To) { return FRotator::NormalizeAxis((To * From.Inverse()).Rotator().Yaw); };
	Scene.Pass(1);
	const FQuat Calm = Skull();
	Acts->Attention = Other;
	Scene.Pass(1);
	const double Found = Turned(Calm, Skull());
	TestTrue(*FString::Printf(TEXT("la tête se tourne vers lui : %.0f degrés pour 50"), Found), FMath::Abs(Found - 50) < 8);
	Acts->bGaze = false;
	Scene.Pass(1);
	TestTrue(*FString::Printf(TEXT("éteint, elle revient (%.1f degrés)"), Turned(Calm, Skull())), FMath::Abs(Turned(Calm, Skull())) < 4);
	Acts->bGaze = true;
	Acts->Attention = nullptr;
	// Un geste qui le vise suffit, tant que le combat dure.
	UAelyraCombatComponent* Played = Puppet->GetCombat();
	Played->bFighting = true;
	Scene.Pass(1);
	const FQuat Ready = Skull();
	Played->Gesture.Goal = Other;
	Scene.Pass(1);
	const double Foe = Turned(Ready, Skull());
	TestTrue(*FString::Printf(TEXT("en garde, elle suit celui qu'il vise : %.0f degrés"), Foe), Foe > 25 && Foe < 70);
	Played->Gesture.Goal = nullptr;
	Played->bFighting = false;
	Scene.Pass(1);
	TestTrue(*FString::Printf(TEXT("le combat fini, elle regarde devant (%.1f degrés)"), Turned(Calm, Skull())), FMath::Abs(Turned(Calm, Skull())) < 4);
	AddInfo(FString::Printf(TEXT("la tête tourne de %.0f degrés vers quelqu'un à 50, de %.0f en garde"), Found, Foe));
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraWallTest, "Aelyra.Murs", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraWallTest::RunTest(const FString&)
{
	const TSharedPtr<const aelyra::gesture::Book> Book = FAelyraData::Gestures();
	USkeletalMesh* Mesh = Model();
	if (!TestTrue(TEXT("les gestes se chargent"), Book.IsValid()) || !TestNotNull(TEXT("mannequin du moteur"), Mesh)) return false;
	FStage Scene;
	if (!Scene.Open(*this, TEXT("blade"), TEXT("Yin"))) return false;
	const FVector Spot(-600, 800, 90);
	AAelyraCharacter* Puppet = Scene.World->SpawnActor<AAelyraCharacter>(Spot, FRotator::ZeroRotator);
	UAelyraAnimInstance* Acts = Puppet ? Dress(Puppet, Mesh) : nullptr;
	if (!TestNotNull(TEXT("un corps pour les gestes"), Acts)) return false;
	AActor* Wall = Scene.World->SpawnActor<AActor>();
	UBoxComponent* Slab = NewObject<UBoxComponent>(Wall);
	Wall->SetRootComponent(Slab);
	Slab->SetBoxExtent(FVector(50, 600, 400));
	Slab->SetCollisionProfileName(TEXT("BlockAll"));
	Slab->RegisterComponent();
	Wall->SetActorLocation(FVector(Spot.X + 50 + 50, Spot.Y, 0));
	const double Face = Spot.X + 50;
	UAelyraCombatComponent* Played = Puppet->GetCombat();
	Played->bFighting = true;
	int32 Serial = 0;
	struct FTold { int32 Frames = 0, Hands = 0, Blade = 0, Rubs = 0; double Deepest = 0; FString Where; } Told[2];
	for (const bool bWalls : {false, true})
	{
		Acts->bWalls = bWalls;
		FTold& Sum = Told[bWalls];
		for (const double Yaw : {0., 90., 180.}) for (const auto& Entry : Book->all())
		{
			const aelyra::gesture::Gesture& Sheet = Entry.second;
			if (Entry.first.rfind("ab_", 0) != 0 || Sheet.weapon.empty()) continue;
			const aelyra::gesture::Arm& Arm = Book->arm(Sheet.weapon);
			Puppet->SetActorLocationAndRotation(Spot, FRotator(0, Yaw, 0), false, nullptr, ETeleportType::TeleportPhysics);
			Acts->Weapon = AelyraNative::ToName(Sheet.weapon);
			Scene.Pass(.3f);
			FAelyraGesture& Now = Played->Gesture;
			Now = FAelyraGesture();
			Now.Serial = ++Serial;
			Now.Ability = AelyraNative::ToName(Entry.first);
			Now.Start = Played->ServerTime();
			Now.Strike = Now.Start + float(Sheet.drawn);
			Now.Beat = EAelyraBeat::Ready;
			for (float Spent = 0; Spent < Sheet.end + .2; Spent += Frame)
			{
				if (Spent > Sheet.drawn) Now.Beat = EAelyraBeat::Strike;
				if (Spent > Sheet.end) Now.Beat = EAelyraBeat::None;
				Scene.Wrapper.TickTestWorld(Frame);
				const USkeletalMeshComponent* Skin = Puppet->GetMesh();
				const FTransform Held = Skin->GetSocketTransform(Acts->WeaponBone, RTS_World);
				double Blade = -99, Hand = -99;
				for (const aelyra::body::Vec& End : {Arm.heel, Arm.tip})
					if (const FVector At = Held.GetLocation() + Held.GetRotation().RotateVector(AelyraPose::ToVector(End) * AelyraNative::Meter); At.Z > 50) Blade = FMath::Max(Blade, At.X - Face);
				for (const char* Bone : {"hand_r", "hand_l"}) Hand = FMath::Max(Hand, Skin->GetSocketLocation(FName(Bone)).X - Face);
				++Sum.Frames;
				Sum.Hands += Hand > 2;
				Sum.Blade += Blade > 2;
				Sum.Rubs += Acts->GetShow().rub.on;
				if (Blade > Sum.Deepest) { Sum.Deepest = Blade; Sum.Where = FString::Printf(TEXT("%s, tourné de %.0f, à %.2f s"), *Now.Ability.ToString(), Yaw, Spent); }
			}
		}
		AddInfo(FString::Printf(TEXT("%s la règle : arme dans le mur sur %.1f %% des images (%.0f cm au plus, %s), mains %.1f %%, l'arme racle sur %.1f %%"), bWalls ? TEXT("avec") : TEXT("sans"),
			100. * Sum.Blade / Sum.Frames, Sum.Deepest, *Sum.Where, 100. * Sum.Hands / Sum.Frames, 100. * Sum.Rubs / Sum.Frames));
	}
	const auto Share = [](int32 Part, const FTold& Sum) { return 100. * Part / FMath::Max(1, Sum.Frames); };
	TestTrue(*FString::Printf(TEXT("sans la règle, l'arme traverse : %.1f %%"), Share(Told[0].Blade, Told[0])), Share(Told[0].Blade, Told[0]) > 10 && Told[0].Rubs == 0);
	TestTrue(*FString::Printf(TEXT("avec elle, l'arme reste devant le mur : %.1f %% des images dedans"), Share(Told[1].Blade, Told[1])), Share(Told[1].Blade, Told[1]) < 4);
	TestTrue(*FString::Printf(TEXT("et les mains : %.1f %%"), Share(Told[1].Hands, Told[1])), Share(Told[1].Hands, Told[1]) < 3);
	TestTrue(TEXT("l'arme racle le mur : les effets savent où"), Told[1].Rubs > 0);
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}
#endif
