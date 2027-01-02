// L'écran des compétences dans un vrai monde Unreal, sans image : sa touche l'ouvre, la souris coud, le serveur relit, et le
// personnage en sort plus solide. Ses règles et ses gestes ont leurs essais dans native/interface ; ici, seulement le branchement.
#if WITH_DEV_AUTOMATION_TESTS
#include "AelyraStage.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "Interface/AelyraEcran.h"
#include "Interface/AelyraEcrans.h"
#include "Interface/AelyraReglages.h"
#include "Tickable.h"
#include "UObject/UObjectIterator.h"

THIRD_PARTY_INCLUDES_START
#include "interface/loom.h"
THIRD_PARTY_INCLUDES_END

using namespace AelyraTests;
namespace ui = aelyra::ui;

namespace
{
	const FName LoomScreen(TEXT("Competences"));

	// Une personne devant le jeu : ses touches passent par Unreal, et viennent de la table des réglages.
	struct FLoomSeat
	{
		FStage& Scene;
		ULocalPlayer* Local;
		UAelyraEcrans* Screens;
		UAelyraReglages* Choices;

		explicit FLoomSeat(FStage& InScene) : Scene(InScene), Local(NewObject<ULocalPlayer>(GEngine, GEngine->LocalPlayerClass))
		{
			Scene.World->GetGameInstance()->AddLocalPlayer(Local, FPlatformUserId::CreateFromInternalId(0));
			Scene.Player->SetPlayer(Local);
			Scene.Player->ClientRestart(Scene.Hero);
			Screens = ULocalPlayer::GetSubsystem<UAelyraEcrans>(Local);
			Choices = ULocalPlayer::GetSubsystem<UAelyraReglages>(Local);
			Pass(.3f);
		}
		~FLoomSeat() { Scene.World->GetGameInstance()->RemoveLocalPlayer(Local); }

		// Une image du moteur, que le monde d'essai ne joue pas en entier : sans elle, Enhanced Input n'applique aucune touche.
		void Pass(float Seconds)
		{
			for (float Left = Seconds; Left > Frame / 2; Left -= Frame)
			{
				++GFrameCounter;
				FTickableGameObject::TickObjects(nullptr, LEVELTICK_All, false, Frame);
				Scene.Wrapper.TickTestWorld(Frame);
			}
		}
		void Send(const FString& Key, EInputEvent Event) { Scene.Player->InputKey(FInputKeyEventArgs::CreateSimulated(FKey(*Key), Event, Event == IE_Pressed ? 1.f : 0.f, -1)); }
		// « touche » : C au clavier. « bouton » : LT tenu, puis croix droite.
		void Tap(const TCHAR* Column)
		{
			TArray<FString> Held;
			Choices->GetValue(FString::Printf(TEXT("%s.competences"), Column)).ParseIntoArray(Held, TEXT("+"));
			for (const FString& Key : Held) { Send(Key, IE_Pressed); Pass(.05f); }
			for (int32 At = Held.Num(); At-- > 0;) Send(Held[At], IE_Released);
			Pass(.05f);
		}
		UAelyraEcran* Widget() const
		{
			for (TObjectIterator<UAelyraEcran> It; It; ++It)
				if (It->GetId() == LoomScreen && It->GetOwningLocalPlayer() == Local) return *It;
			return nullptr;
		}
	};
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraLoomTest, "Aelyra.Competences", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraLoomTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this, TEXT("axe"), TEXT("Kwang"), false, 10)) return false;
	const UAelyraProfileComponent* Profile = Scene.Player->GetProfile();
	const UAelyraCombatComponent* Combat = Scene.Hero->GetCombat();
	const float Bare = Combat->HealthMax;
	FLoomSeat Seat(Scene);
	if (!TestTrue(TEXT("écrans et réglages en place"), Seat.Screens && Seat.Choices && Seat.Choices->IsReady())) return false;

	Seat.Tap(TEXT("touche"));
	UAelyraEcran* Widget = Seat.Widget();
	if (!TestTrue(TEXT("sa touche l'ouvre"), Seat.Screens->GetCurrent() == LoomScreen && Widget)) return false;
	ui::Loom& Page = static_cast<ui::Loom&>(Widget->GetScreen());
	const auto Click = [&](const char* Name) { Page.mouse(ui::Mouse::Click, Name); Widget->Flush(); Seat.Pass(.2f); };
	TestTrue(TEXT("l'école en main, et neuf points libres"), Page.mine() && !Page.changed() && Page.left() == 9 && Profile->FreeTalents() == 9);

	for (int32 Rank = 0; Rank < 3; ++Rank) Click("Point_00");    // « Os de strate » : de la vitalité
	TestTrue(TEXT("composer ne demande rien au serveur"), Page.changed() && Page.left() == 6 && Profile->Trees.IsEmpty() && Combat->HealthMax == Bare);
	Click("Valider_00");
	TestEqual(TEXT("le serveur a l'arbre composé"), Profile->Talents(), FString(TEXT("3")));
	TestTrue(TEXT("l'écran le montre cousu"), !Page.changed() && Page.left() == 6 && Profile->FreeTalents() == 6);
	const float Full = Combat->HealthMax;
	TestTrue(FString::Printf(TEXT("la vie suit : %.0f contre %.0f"), Full, Bare), Full > Bare);

	// Refusé : rien ne change chez le serveur, et le brouillon attend, même l'écran refermé entre-temps.
	aelyra::Realm* Realm = const_cast<aelyra::Realm*>(Scene.Zone->GetRealm());
	Realm->sealed = true;
	Click("Point_01");
	Click("Valider_00");
	Realm->sealed = false;
	TestTrue(TEXT("refusé, le brouillon reste"), Page.changed() && Page.left() == 5 && Profile->Talents() == TEXT("3"));
	Seat.Tap(TEXT("touche"));
	TestTrue(TEXT("la même touche le referme"), Seat.Screens->GetCurrent().IsNone());
	Seat.Tap(TEXT("bouton"));
	TestTrue(TEXT("la manette le rouvre, brouillon compris"), Seat.Screens->GetCurrent() == LoomScreen && Seat.Widget() == Widget && Page.changed());
	Click("Valider_00");
	TestTrue(TEXT("et cette fois, il est cousu"), Profile->Talents() == TEXT("31") && !Page.changed());

	Click("Pied_01");                                             // tout reprendre
	Click("Valider_00");
	TestTrue(TEXT("les neuf points reviennent, et la vie d'avant"), Profile->Talents().IsEmpty() && Page.left() == 9 && Combat->HealthMax == Bare);
	Seat.Tap(TEXT("touche"));
	AddInfo(FString::Printf(TEXT("trois rangs d'« Os de strate » cousus à l'écran : %.0f points de vie contre %.0f"), Full, Bare));
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}
#endif
