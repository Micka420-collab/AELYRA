// Un monstre modelé, avec ses propres animations, qui se bat pour de vrai : le coup tombe à l'heure, et ce qui l'accompagne aussi.
#if WITH_DEV_AUTOMATION_TESTS
#include "AelyraStage.h"
#include "AelyraBeast.h"
#include "AelyraSettings.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Templates/UnrealTemplate.h"
#include "UObject/StrongObjectPtr.h"

THIRD_PARTY_INCLUDES_START
#include "gesture/beast.h"
THIRD_PARTY_INCLUDES_END

using namespace AelyraTests;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraBeastTest, "Aelyra.Bete", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraBeastTest::RunTest(const FString&)
{
	// Le mannequin du moteur tient lieu de monstre : ses deux animations suffisent à tout vérifier.
	const FString Folder = TEXT("/Engine/Tutorial/SubEditors/TutorialAssets/Character/");
	USkeletalMesh* Mesh = LoadObject<USkeletalMesh>(nullptr, *(Folder + TEXT("TutorialTPP.TutorialTPP")));
	UAnimSequence* Rest = LoadObject<UAnimSequence>(nullptr, *(Folder + TEXT("Tutorial_Idle.Tutorial_Idle")));
	UAnimSequence* Stroll = LoadObject<UAnimSequence>(nullptr, *(Folder + TEXT("Tutorial_Walk_Fwd.Tutorial_Walk_Fwd")));
	if (!TestTrue(TEXT("modèle et animations du moteur"), Mesh && Rest && Stroll)) return false;
	const TStrongObjectPtr<UAelyraBeast> Kin(NewObject<UAelyraBeast>());
	Kin->Mesh = Mesh;
	Kin->Idle = Kin->Death = Rest;
	Kin->Walk = Kin->Hit = Stroll;
	Kin->WalkSpeed = 150;
	const float Strike = Stroll->GetPlayLength() * .4f;
	FAelyraBeastPart Always, Never;
	Always.Mesh = Never.Mesh = Mesh;
	Never.Curve = TEXT("Montre_Rien");
	for (const TCHAR* Attack : {TEXT("ca_crab_pinch"), TEXT("ca_crab_slam")})
	{
		FAelyraSwing& Blow = Kin->Attacks.Add(Attack);
		Blow.Sequence = Stroll;
		Blow.Strike = Strike;
		Always.Attacks.Add(Attack, Stroll);
		Never.Attacks.Add(Attack, Stroll);
	}
	Kin->Parts = {Always, Never};
	UAelyraSettings* Choices = GetMutableDefault<UAelyraSettings>();
	TMap<FName, TSoftObjectPtr<UAelyraBeast>> Beasts;
	Beasts.Add(TEXT("keel_crab"), Kin.Get());
	const TGuardValue<TMap<FName, TSoftObjectPtr<UAelyraBeast>>> Keep(Choices->Beasts, Beasts);

	FStage Scene;
	if (!Scene.Open(*this)) return false;
	AAelyraCharacter* Hero = Scene.Hero;
	Hero->TeleportTo(FVector(1500, 0, 100), FRotator::ZeroRotator);
	Scene.Pass(1.5f);
	AAelyraCreature* Foe = Scene.Nearest();
	if (!TestNotNull(TEXT("un camp s'est réveillé"), Foe)) return false;
	USkeletalMeshComponent* Skin = Foe->GetMesh();
	UAelyraBeastAnim* Moves = ::Cast<UAelyraBeastAnim>(Skin->GetAnimInstance());
	if (!TestTrue(TEXT("le crabe porte le modèle des réglages et ses animations"), Skin->GetSkeletalMeshAsset() == Mesh && Moves && Foe->GetBeast() == Kin.Get())) return false;
	Skin->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	TArray<USkeletalMeshComponent*> Extras;
	for (USkeletalMeshComponent* Piece : TInlineComponentArray<USkeletalMeshComponent*>(Foe)) if (Piece != Skin) Extras.Add(Piece);
	if (!TestEqual(TEXT("ses deux maillages à part"), Extras.Num(), 2)) return false;
	TestTrue(TEXT("cachés tant qu'il n'attaque pas"), !Extras[0]->IsVisible() && !Extras[1]->IsVisible());
	TestTrue(*FString::Printf(TEXT("posé au sol : %.1f cm"), Skin->GetComponentLocation().Z - Foe->Feet().Z), FMath::Abs(Skin->GetComponentLocation().Z - Foe->Feet().Z) < 3);

	// Il attaque pour de vrai. À l'instant où la zone frappe, son animation en est à la seconde du coup.
	Hero->TeleportTo(Foe->GetActorLocation() + FVector(-150, 0, 40), FRotator::ZeroRotator);
	const UAelyraCombatComponent* Combat = Foe->GetCombat();
	const aelyra::gesture::Prowling& Show = Moves->GetShow();
	int32 Struck = 0, Serial = 0;
	double Off = 0, Early = 0, Apart = 0;
	bool bSeen = false, bWrong = false, bLeft = false;
	EAelyraBeat Was = EAelyraBeat::None;
	for (float Left = 14; Left > 0 && Struck < 3; Left -= Frame)
	{
		Scene.Edit(Hero)->hp = Hero->GetCombat()->HealthMax;
		Scene.Wrapper.TickTestWorld(Frame);
		const FAelyraGesture& Now = Combat->Gesture;
		const double Since = Combat->ServerTime() - Now.Strike, Haste = Strike / FMath::Max(.01, double(Now.Strike - Now.Start));
		if (Now.Beat == EAelyraBeat::Ready) Early = FMath::Max(Early, Moves->ShowingTime - Strike - FMath::Max(0., Since) * FMath::Max(1., Haste));
		if (Now.Beat == EAelyraBeat::Strike && (Was != EAelyraBeat::Strike || Serial != Now.Serial))
		{
			++Struck;
			Off = FMath::Max(Off, FMath::Abs(Moves->ShowingTime - Strike) / FMath::Max(1., Haste));
			bSeen |= Extras[0]->IsVisible();
		}
		Was = Now.Beat;
		Serial = Now.Serial;
		bWrong |= Extras[1]->IsVisible();
		bLeft |= Moves->Showing.IsNone() && Extras[0]->IsVisible();
		if (Show.swing.weight > .9999 && Show.hit.weight <= 0 && Extras[0]->IsVisible())
			for (const FName Bone : {FName("hand_r"), FName("foot_l"), FName("head")}) Apart = FMath::Max(Apart, FVector::Dist(Skin->GetSocketLocation(Bone), Extras[0]->GetSocketLocation(Bone)));
	}
	TestTrue(*FString::Printf(TEXT("il a frappé %d fois"), Struck), Struck >= 3);
	TestTrue(*FString::Printf(TEXT("le coup se voit à l'heure : %.0f ms d'écart au plus"), Off * 1000), Off < .07);
	TestTrue(*FString::Printf(TEXT("et jamais avant : %.0f ms"), Early * 1000), Early < .01);
	TestTrue(TEXT("le maillage à part se montre pendant le coup"), bSeen);
	TestTrue(TEXT("pas celui dont la courbe est absente"), !bWrong);
	TestTrue(TEXT("ni entre deux attaques"), !bLeft);
	TestTrue(*FString::Printf(TEXT("même pose que la bête, à %.3f cm près"), Apart), Apart < .1);

	// Un coup reçu se voit, puis s'efface.
	FAelyraCue Blow;
	Blow.Kind = TEXT("damage");
	Blow.What = TEXT("ab_axe_1");
	Blow.Amount = Combat->HealthMax * .2f;
	Blow.Source = Hero;
	Foe->Show(Blow);
	Scene.Wrapper.TickTestWorld(Frame);
	TestTrue(TEXT("il sursaute"), Show.hit.weight > 0);

	// Le sol se dresse sous lui : tout son corps prend la pente, sans flotter ni s'y enfoncer. Le sol redevient plat : lui aussi.
	const FQuat Flat = Skin->GetSocketTransform(TEXT("root"), RTS_Component).GetRotation();
	const auto Upright = [&] { return Skin->GetComponentQuat().RotateVector((Skin->GetSocketTransform(TEXT("root"), RTS_Component).GetRotation() * Flat.Inverse()).GetUpVector()); };
	const FVector Camp = Foe->GetActorLocation();
	AActor* Ramp = Scene.World->SpawnActor<AActor>();
	UBoxComponent* Slab = NewObject<UBoxComponent>(Ramp);
	Ramp->SetRootComponent(Slab);
	Slab->SetBoxExtent(FVector(500, 500, 10));
	Slab->SetCollisionProfileName(TEXT("BlockAll"));
	Slab->RegisterComponent();
	Ramp->SetActorLocationAndRotation(FVector(Camp.X, Camp.Y, 170), FRotator(18, 30, 0));
	Foe->TeleportTo(FVector(Camp.X, Camp.Y, 330), FRotator::ZeroRotator);
	Hero->TeleportTo(FVector(Camp.X - 150, Camp.Y, 380), FRotator::ZeroRotator);
	Scene.Pass(1);
	const FVector Slope = Ramp->GetActorUpVector();
	const double Leaning = FMath::RadiansToDegrees(FMath::Acos(FMath::Min(1., Upright().Dot(Slope))));
	const double Above = (Skin->GetSocketLocation(TEXT("root")) - Ramp->GetActorLocation()).Dot(Slope) - 10;
	TestTrue(TEXT("il est encore sur la rampe"), FVector::Dist2D(Foe->GetActorLocation(), Ramp->GetActorLocation()) < 400);
	TestTrue(*FString::Printf(TEXT("penché comme elle, à %.1f degrés près"), Leaning), Leaning < 2);
	TestTrue(*FString::Printf(TEXT("posé dessus : %.1f cm"), Above), FMath::Abs(Above) < 2);
	Ramp->Destroy();
	Foe->TeleportTo(Camp, FRotator::ZeroRotator);
	Scene.Pass(1);
	TestTrue(TEXT("de retour sur le plat, il est droit"), Upright().Z > .9995);

	// Vaincu : sa dernière image se garde, et son poids ne défait pas ce qui a été animé.
	Scene.Edit(Foe)->hp = 0;
	Scene.Edit(Foe)->alive = false;
	Scene.Pass(Foe->FallAfter + .3f);
	if (TestTrue(TEXT("le corps est encore là"), IsValid(Foe) && !Combat->bAlive))
	{
		TestTrue(TEXT("il joue sa mort"), Show.death.weight > .99 && Show.death.time > .3);
		TestTrue(TEXT("sans devenir un corps inerte"), !Skin->IsSimulatingPhysics());
		TestTrue(TEXT("et plus rien ne l'accompagne"), !Extras[0]->IsVisible());
	}
	AddInfo(FString::Printf(TEXT("bête : %d coups, %.0f ms d'écart au plus, maillage à part à %.3f cm ; sur une pente de 18 degrés, %.1f degré d'écart et %.1f cm du sol"), Struck, Off * 1000, Apart, Leaning, Above));
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}
#endif
