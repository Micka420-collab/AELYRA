// Un joueur dans un vrai monde Unreal, sans écran, que les essais avancent à la main.
#pragma once
#if WITH_DEV_AUTOMATION_TESTS
#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraData.h"
#include "AelyraFixture.h"
#include "AelyraInteractableComponent.h"
#include "AelyraNative.h"
#include "AelyraPlayerController.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Misc/AutomationTest.h"
#include "Tests/AutomationCommon.h"

namespace AelyraTests
{
	inline constexpr float Frame = 1.f / 60;

	struct FStage
	{
		FTestWorldWrapper Wrapper;
		UWorld* World = nullptr;
		UAelyraRealmSubsystem* Zone = nullptr;
		AAelyraPlayerController* Player = nullptr;
		AAelyraCharacter* Hero = nullptr;
		FString Refusal;

		// `bFirst` : seul ou hôte, le joueur reçoit son corps avant l'ouverture de la zone, comme dans LoadMap.
		bool Open(FAutomationTestBase& Test, FName Class = TEXT("axe"), FName Voie = TEXT("Kwang"), bool bFirst = false, int32 Level = 1)
		{
			Wrapper.CreateTestWorld(EWorldType::Game);
			World = Wrapper.GetTestWorld();
			if (!World) { Test.AddError(TEXT("monde d'essai non créé")); return false; }
			Zone = UAelyraRealmSubsystem::Get(World);
			auto Enter = [&]
			{
				Player = World->SpawnActor<AAelyraPlayerController>();
				if (Player) Player->SetAsLocalPlayerController();  // sans cela, sans écran, personne ne serait au clavier
				Hero = World->SpawnActor<AAelyraCharacter>(FVector(0, 0, 200), FRotator::ZeroRotator);
				if (!Player || !Hero) return;
				Player->GetProfile()->Sheet = {TEXT("essai"), TEXT("Essai"), Class, Voie, Level};
				Player->Possess(Hero);
				if (bFirst) Test.TestTrue(TEXT("le joueur attend l'ouverture de la zone"), Zone && !Zone->GetRealm() && Hero->GetCombat()->Id == 0);
			};
			const FDelegateHandle Early = World->OnActorsInitialized.AddLambda([&](const FActorsInitializedParams&) { if (bFirst) Enter(); });
			const bool bBegan = Wrapper.BeginPlayInTestWorld();
			World->OnActorsInitialized.Remove(Early);
			if (!bBegan) { Test.AddError(TEXT("monde d'essai non créé")); return false; }
			if (!Test.TestTrue(TEXT("la zone s'ouvre"), Zone && Zone->GetRealm())) { Test.AddError(FAelyraData::Error()); return false; }
			// Toujours de jour : la zone suit l'heure vraie, et la nuit rend les bêtes deux fois plus dures. Un essai lancé à la
			// mauvaise minute échouerait sans rien dire du jeu.
			const_cast<aelyra::Realm*>(Zone->GetRealm())->sky = false;
			if (!bFirst) Enter();
			if (!Test.TestTrue(TEXT("joueur créé"), Player && Hero)) return false;
			Pass(.5f);
			return Test.TestTrue(TEXT("le personnage est entré dans la zone"), Hero->GetCombat()->Id != 0);
		}

		// Un autre joueur, sans personne au clavier.
		AAelyraCharacter* Add(const FString& Key, const FVector& At)
		{
			AAelyraPlayerController* Other = World->SpawnActor<AAelyraPlayerController>();
			AAelyraCharacter* Body = World->SpawnActor<AAelyraCharacter>(At, FRotator::ZeroRotator);
			Other->GetProfile()->Sheet = {Key, Key, TEXT("axe"), TEXT("Kwang"), 1};
			Other->Possess(Body);
			Body->TeleportTo(At, FRotator::ZeroRotator);
			Pass(.1f);
			return Body;
		}

		// Ce que l'essai change lui-même dans les règles : vie, recharges.
		aelyra::Unit* Edit(const AAelyraBody* Body) const { return const_cast<aelyra::Unit*>(Zone->GetRealm()->unit(Body->GetCombat()->Id)); }

		// Met un objet dans le sac, comme un butin.
		void Give(const AAelyraBody* Body, const std::string& Item, int64 Count) const
		{
			aelyra::Realm* Realm = const_cast<aelyra::Realm*>(Zone->GetRealm());
			std::string Error;
			Realm->ledger.apply({{"", Realm->hero(Body->GetCombat()->Id)->record->bag(), Item, Count, "essai"}}, Error);
		}

		void Pass(float Seconds)
		{
			for (float Left = Seconds; Left > 0; Left -= Frame) Wrapper.TickTestWorld(Frame);
		}

		// Avance vers un point en marchant, comme un joueur. Vrai si on y arrive.
		bool Walk(const FVector& To, double Near, float Limit = 12)
		{
			for (float Left = Limit; Left > 0; Left -= Frame)
			{
				const FVector Gap = To - Hero->GetActorLocation();
				if (Gap.Size2D() <= Near) return true;
				Hero->AddMovementInput(Gap.GetSafeNormal2D());
				Wrapper.TickTestWorld(Frame);
			}
			return false;
		}

		AAelyraFixture* Find(FName Key) const
		{
			UAelyraInteractableComponent* Thing = Zone->FindThing(Key);
			return Thing ? Cast<AAelyraFixture>(Thing->GetOwner()) : nullptr;
		}

		AAelyraCreature* Nearest() const
		{
			AAelyraCreature* Best = nullptr;
			for (TActorIterator<AAelyraCreature> It(World); It; ++It)
				if (It->GetCombat()->bAlive && (!Best || FVector::Dist2D(It->GetActorLocation(), Hero->GetActorLocation()) < FVector::Dist2D(Best->GetActorLocation(), Hero->GetActorLocation()))) Best = *It;
			return Best;
		}

		const aelyra::Unit* Unit() const { return Zone->GetRealm()->unit(Hero->GetCombat()->Id); }
	};
}
#endif
