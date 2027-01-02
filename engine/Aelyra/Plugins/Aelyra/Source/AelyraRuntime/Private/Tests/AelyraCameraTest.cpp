// La caméra dans un vrai monde : escaliers, murs, autres joueurs, vue par les yeux.
#if WITH_DEV_AUTOMATION_TESTS
#include "AelyraStage.h"
#include "AelyraCameraArm.h"
#include "AelyraMovementComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"

using namespace AelyraTests;

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FAelyraCameraTest, "Aelyra.Camera", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)
bool FAelyraCameraTest::RunTest(const FString&)
{
	FStage Scene;
	if (!Scene.Open(*this)) return false;
	AAelyraCharacter* Hero = Scene.Hero;
	const UCameraComponent* Lens = Hero->FindComponentByClass<UCameraComponent>();
	if (!TestNotNull(TEXT("une caméra"), Lens) || !TestNotNull(TEXT("son bras"), Hero->GetArm())) return false;
	const auto Eye = [&] { return Lens->GetComponentLocation(); };
	const auto Seat = [&] { return Hero->GetActorLocation() + Scene.Player->GetControlRotation().RotateVector(FVector(-420, 40, 60)); };
	const auto Put = [&](const FVector& At, double Yaw)
	{
		Hero->TeleportTo(At, FRotator::ZeroRotator);
		Hero->GetMovement()->StopMovementImmediately();
		Scene.Player->SetControlRotation(FRotator(0, Yaw, 0));
		Scene.Pass(1.2f);
	};

	// Au repos, l'œil est à sa place ; tourner le regard le déplace à l'image même.
	const FVector Open(-900, 1200, 100);
	Put(Open, 0);
	TestTrue(*FString::Printf(TEXT("l'œil derrière l'épaule, à %.1f cm près"), FVector::Dist(Eye(), Seat())), FVector::Dist(Eye(), Seat()) < 2);
	Scene.Player->SetControlRotation(FRotator(0, 70, 0));
	Scene.Pass(Frame);
	TestTrue(*FString::Printf(TEXT("le regard n'attend pas : %.1f cm"), FVector::Dist(Eye(), Seat())), FVector::Dist(Eye(), Seat()) < 2);

	// Un escalier de douze marches : le corps monte par à-coups, l'œil glisse.
	constexpr double Lane = -2000, Edge = 549.5, Bottom = Edge + 400 + 330;
	Put({Bottom + 200, Lane, 100}, 90);
	double Bump = 0, Smooth = 0, Late = 0;
	for (float Left = 6; Left > 0 && Hero->GetActorLocation().X > Edge + 250; Left -= Frame)
	{
		const double Body = Hero->GetActorLocation().Z, Was = Eye().Z;
		Hero->AddMovementInput(FVector(-1, 0, 0));
		Scene.Wrapper.TickTestWorld(Frame);
		Bump = FMath::Max(Bump, FMath::Abs(Hero->GetActorLocation().Z - Body));
		Smooth = FMath::Max(Smooth, FMath::Abs(Eye().Z - Was));
		Late = FMath::Max(Late, FMath::Abs(Eye().Z - Seat().Z));
	}
	TestTrue(*FString::Printf(TEXT("l'escalier est monté (%.0f cm)"), Hero->Feet().Z), FMath::Abs(Hero->Feet().Z - 200) < 5);
	TestTrue(*FString::Printf(TEXT("dans l'escalier, l'œil monte de %.1f cm par image au plus quand le corps saute de %.1f"), Smooth, Bump), Smooth < Bump * .6 && Late < 46);
	AddInfo(FString::Printf(TEXT("escalier : le corps saute de %.1f cm par image, l'œil de %.1f, avec %.1f cm de retard au plus"), Bump, Smooth, Late));

	// Un mur dans le dos : l'œil passe devant à l'image même. Le mur parti, il recule sans sauter.
	Put(Open, 0);
	AActor* Wall = Scene.World->SpawnActor<AActor>();
	UBoxComponent* Slab = NewObject<UBoxComponent>(Wall);
	Wall->SetRootComponent(Slab);
	Slab->SetBoxExtent(FVector(10, 600, 400));
	Slab->SetCollisionProfileName(TEXT("BlockAll"));
	Slab->RegisterComponent();
	Wall->SetActorLocation(Hero->GetActorLocation() + FVector(-200, 0, 0));
	Scene.Pass(Frame * 2);
	const double Front = Wall->GetActorLocation().X + 10;
	TestTrue(*FString::Printf(TEXT("l'œil à %.0f cm devant le mur"), Eye().X - Front), Eye().X > Front + 5 && Eye().X < Front + 60);
	Wall->Destroy();
	double Fastest = 0;
	for (float Left = 1.5f; Left > 0; Left -= Frame) { const FVector Was = Eye(); Scene.Wrapper.TickTestWorld(Frame); Fastest = FMath::Max(Fastest, FVector::Dist(Eye(), Was) / Frame); }
	TestTrue(*FString::Printf(TEXT("le mur parti, l'œil revient à sa place (%.1f cm), à %.0f cm/s au plus"), FVector::Dist(Eye(), Seat()), Fastest), FVector::Dist(Eye(), Seat()) < 3 && Fastest < 2600);

	// Quelqu'un dans le dos n'est pas un mur.
	AAelyraCharacter* Other = Scene.Add(TEXT("voisin"), Hero->GetActorLocation() + FVector(-180, 20, 0));
	Scene.Pass(.3f);
	TestTrue(TEXT("un autre joueur est bien là"), Other && FVector::Dist2D(Other->GetActorLocation(), Hero->GetActorLocation()) < 260);
	TestTrue(*FString::Printf(TEXT("un autre joueur ne ramène pas la caméra (%.1f cm)"), FVector::Dist(Eye(), Seat())), FVector::Dist(Eye(), Seat()) < 3);

	// Par les yeux, son corps ne cache rien ; de retour à l'épaule, il se montre.
	Hero->SwitchView();
	Scene.Pass(Frame * 2);
	TestTrue(TEXT("l'œil est dans la tête, et le corps ne se dessine plus pour soi"), FVector::Dist2D(Eye(), Hero->GetActorLocation()) < 1 && Hero->GetMesh()->bOwnerNoSee);
	Hero->SwitchView();
	Scene.Pass(1.2f);
	TestTrue(TEXT("retour derrière l'épaule, corps visible"), FVector::Dist(Eye(), Seat()) < 3 && !Hero->GetMesh()->bOwnerNoSee);

	// Un coup pousse l'œil le temps d'une image, et rien ne reste.
	Hero->GetArm()->Shake(FVector(-15, 0, 10), FVector::ZeroVector, 2, .1f);
	Scene.Wrapper.TickTestWorld(Frame);
	TestTrue(TEXT("un coup se sent"), FVector::Dist(Eye(), Seat()) > 10 && Lens->FieldOfView < 85);
	Scene.Wrapper.TickTestWorld(Frame);
	TestTrue(TEXT("et il n'en reste rien"), FVector::Dist(Eye(), Seat()) < 3 && FMath::IsNearlyEqual(Lens->FieldOfView, 90.f, .1f));
	Scene.Wrapper.ForwardErrorMessages(this);
	return !HasAnyErrors();
}
#endif
