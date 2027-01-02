#include "AelyraTestGround.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"

AAelyraTestGround::AAelyraTestGround()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	NetDormancy = DORM_DormantAll;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Box(TEXT("/Engine/BasicShapes/Cube.Cube"));
	struct FBlock { FVector Center, Size; double Pitch = 0; };
	// Un sol, un mur percé pour la porte du refuge, une marche et un muret derrière lequel se cacher.
	TArray<FBlock> Layout = {
		{{1500, 0, -50}, {8000, 6000, 100}},
		{{900, -340, 120}, {20, 600, 240}},
		{{900, 340, 120}, {20, 600, 240}},
		{{1500, 700, 15}, {400, 300, 30}},
		{{2000, -600, 100}, {40, 500, 200}},
	};
	// Le parcours des pieds, à gauche du lieu : une rampe de 20 degrés, un palier à deux mètres, douze marches pour en redescendre ;
	// à côté, une rampe raide, à la limite de ce qu'un corps gravit, et une marche trop haute pour l'être.
	const auto Ramp = [&](double From, double Side, double Degrees, double Height)
	{
		const double Run = Height / FMath::Tan(FMath::DegreesToRadians(Degrees)), Long = Height / FMath::Sin(FMath::DegreesToRadians(Degrees));
		const FVector Up = FRotator(Degrees, 0, 0).RotateVector(FVector::UpVector);
		Layout.Add({FVector(From + Run / 2, Side, Height / 2) - Up * 10, {Long, 300, 20}, Degrees});
		return From + Run;
	};
	constexpr double Top = 200, Rise = Top / 12, Tread = 30;
	const double Edge = Ramp(0, -2000, 20, Top);
	Layout.Add({{Edge + 200, -2000, Top / 2}, {400, 300, Top}});
	for (int32 Step = 1; Step < 12; ++Step) Layout.Add({{Edge + 400 + (Step - .5) * Tread, -2000, (Top - Step * Rise) / 2}, {Tread, 300, Top - Step * Rise}});
	const double Steep = Ramp(0, -1500, 38, Top);
	Layout.Add({{Steep + 150, -1500, Top / 2}, {300, 300, Top}});
	Layout.Add({{1200, -1500, 35}, {200, 300, 70}});
	for (int32 Row = 0; Row < Layout.Num(); ++Row)
	{
		UStaticMeshComponent* Block = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Block%d"), Row));
		Block->SetupAttachment(RootComponent);
		if (Box.Succeeded()) Block->SetStaticMesh(Box.Object);
		Block->SetRelativeLocationAndRotation(Layout[Row].Center, FRotator(Layout[Row].Pitch, 0, 0));
		Block->SetRelativeScale3D(Layout[Row].Size / 100);
		Block->SetCollisionProfileName(TEXT("BlockAll"));
		Blocks.Add(Block);
	}
	Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	Sun->SetupAttachment(RootComponent);
	Sun->SetRelativeRotation(FRotator(-48, 35, 0));
	Sun->SetIntensity(8);
	Air = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Air"));
	Air->SetupAttachment(RootComponent);
	Sky = CreateDefaultSubobject<USkyLightComponent>(TEXT("Sky"));
	Sky->SetupAttachment(RootComponent);
	Sky->bRealTimeCapture = true;
}
