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
	struct FBlock { FVector Center, Size; };
	// Un sol, un mur percé pour la porte du refuge, une marche et un muret derrière lequel se cacher.
	const FBlock Layout[] = {
		{{1500, 0, -50}, {8000, 6000, 100}},
		{{900, -340, 120}, {20, 600, 240}},
		{{900, 340, 120}, {20, 600, 240}},
		{{1500, 700, 15}, {400, 300, 30}},
		{{2000, -600, 100}, {40, 500, 200}},
	};
	for (int32 Row = 0; Row < UE_ARRAY_COUNT(Layout); ++Row)
	{
		UStaticMeshComponent* Block = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Block%d"), Row));
		Block->SetupAttachment(RootComponent);
		if (Box.Succeeded()) Block->SetStaticMesh(Box.Object);
		Block->SetRelativeLocation(Layout[Row].Center);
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
