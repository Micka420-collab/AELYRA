#if WITH_DEV_AUTOMATION_TESTS
#include "AelyraStage.h"

THIRD_PARTY_INCLUDES_START
#include "combat/talents.h"
THIRD_PARTY_INCLUDES_END

using namespace AelyraTests;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraTrameTest, "Aelyra.Trame", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraTrameTest::RunTest(const FString&)
{
	// Neuf points posés d'un coup, vus pareil par la règle, par l'écran et sur la barre de vie ; puis repris.
	const FString Whole = TEXT("31131");
	FStage Scene;
	if (!Scene.Open(*this, TEXT("axe"), TEXT("Kwang"), false, 10)) return false;
	UAelyraProfileComponent* Profile = Scene.Player->GetProfile();
	const UAelyraCombatComponent* Combat = Scene.Hero->GetCombat();
	const float Bare = Combat->HealthMax;
	TestTrue(TEXT("au niveau 10, neuf points et rien de posé"), Profile->FreeTalents() == 9 && Profile->Trees.IsEmpty());
	TestEqual(TEXT("un arbre permis"), Profile->RefuseTalents(Whole), FString());
	for (const TCHAR* Bad : {TEXT("4"), TEXT("a"), TEXT("3113111"), TEXT("0000000001")})
		TestFalse(FString::Printf(TEXT("« %s » se refuse avant même de demander"), Bad), Profile->RefuseTalents(Bad).IsEmpty());

	const auto Ask = [&Scene](const FString& School, const FString& Pattern) { const FAelyraReply Reply = Scene.Zone->Request(Scene.Hero, TEXT("weave"), {School, Pattern}); Scene.Pass(.1f); return Reply; };
	TestFalse(TEXT("l'arbre d'une autre école"), Ask(TEXT("bow"), Whole).bOk);
	aelyra::Realm* Realm = const_cast<aelyra::Realm*>(Scene.Zone->GetRealm());
	Realm->sealed = true;
	TestEqual(TEXT("là où les arbres sont fermés"), Ask(TEXT("axe"), Whole).Why, FString(TEXT("La Trame ne se recoud pas ici")));
	Realm->sealed = false;
	TestTrue(TEXT("et rien n'a changé"), Profile->Trees.IsEmpty() && Combat->HealthMax == Bare);

	const FAelyraReply Sewn = Ask(TEXT("axe"), Whole);
	if (!TestTrue(TEXT("cousu : ") + Sewn.Why, Sewn.bOk)) return false;
	const float Full = Combat->HealthMax;
	TestTrue(TEXT("l'arbre est arrivé, et il ne reste rien à poser"), Profile->Talents() == Whole && Profile->FreeTalents() == 0);
	TestTrue(FString::Printf(TEXT("la vie suit : %.0f contre %.0f"), Full, Bare), Full > Bare);
	const auto Same = [&](const TCHAR* What)
	{
		const aelyra::Stats& Real = Scene.Unit()->stats;
		TestTrue(FString::Printf(TEXT("%s : le souffle"), What), Combat->EnduranceMax == float(Real.endurance_max));
		for (const aelyra::Ability& Ability : Real.abilities)
		{
			const aelyra::Ability* Shown = Profile->Known(AelyraNative::ToName(Ability.id));
			if (Realm->library.innate.count(Ability.id)) continue;
			TestTrue(FString::Printf(TEXT("%s : %s a les mêmes chiffres à l'écran"), What, *AelyraNative::ToString(Ability.id)), Shown && Shown->power == Ability.power && Shown->cooldown == Ability.cooldown && Shown->cost == Ability.cost && Shown->poise == Ability.poise && Shown->effects.size() == Ability.effects.size());
		}
	};
	Same(TEXT("avec l'arbre"));

	// Une autre arme a son arbre à elle ; celui qu'on pose l'attend, et l'écran peut le montrer.
	const std::string Axe = Realm->library.starters.at("axe").at("weapon"), Bow = Realm->library.starters.at("bow").at("weapon");
	Scene.Give(Scene.Hero, Bow, 1);
	const auto Hold = [&Scene](const std::string& Weapon) { const FAelyraReply Reply = Scene.Zone->Request(Scene.Hero, TEXT("equip"), {AelyraNative::ToString(Weapon)}); Scene.Pass(.1f); return Reply; };
	const FAelyraReply Drawn = Hold(Bow);
	if (!TestTrue(TEXT("prendre l'arc : ") + Drawn.Why, Drawn.bOk)) return false;
	TestTrue(TEXT("l'arc n'a rien de cousu"), Profile->Class == TEXT("bow") && Profile->Talents().IsEmpty() && Profile->FreeTalents() == 9);
	TestEqual(TEXT("l'arbre de la hache se lit encore"), Profile->Talents(TEXT("axe")), Whole);
	TestTrue(TEXT("trois points pour l'arc"), Ask(TEXT("bow"), TEXT("3")).bOk && Profile->Talents() == TEXT("3") && Profile->Trees.Num() == 2);
	Same(TEXT("avec l'arbre de l'arc"));
	TestTrue(TEXT("la hache reprise retrouve le sien"), Hold(Axe).bOk && Profile->Talents() == Whole && Profile->FreeTalents() == 0 && Combat->HealthMax == Full);

	TestTrue(TEXT("tout reprendre ne coûte rien"), Ask(TEXT("axe"), FString()).bOk);
	TestTrue(TEXT("les points reviennent"), Profile->Talents().IsEmpty() && Profile->FreeTalents() == 9 && Combat->HealthMax == Bare);
	Same(TEXT("sans l'arbre"));
	AddInfo(FString::Printf(TEXT("neuf points dans l'écorce : %.0f points de vie contre %.0f"), Full, Bare));
	return true;
}
#endif
