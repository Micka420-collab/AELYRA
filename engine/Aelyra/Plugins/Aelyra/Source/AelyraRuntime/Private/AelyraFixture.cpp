#include "AelyraFixture.h"

#include "AelyraData.h"
#include "AelyraInteractableComponent.h"
#include "AelyraNative.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "UObject/ConstructorHelpers.h"

AAelyraFixture::AAelyraFixture()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	bReplicates = true;
	NetDormancy = DORM_DormantAll;  // n'occupe le réseau que lorsqu'on s'en sert
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Thing = CreateDefaultSubobject<UAelyraInteractableComponent>(TEXT("Thing"));
	Base = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Base"));
	Base->SetupAttachment(RootComponent);
	Hinge = CreateDefaultSubobject<USceneComponent>(TEXT("Hinge"));
	Hinge->SetupAttachment(RootComponent);
	Leaf = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Leaf"));
	Leaf->SetupAttachment(Hinge);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Box(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Pillar(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (Box.Succeeded()) Leaf->SetStaticMesh(Box.Object);
	if (Pillar.Succeeded()) Base->SetStaticMesh(Pillar.Object);
}

void AAelyraFixture::BeginPlay()
{
	Super::BeginPlay();
	const aelyra::Library* Data = FAelyraData::Get();
	Rest = float(GetActorRotation().Yaw);
	// Tailles en centimètres ; les formes du moteur mesurent un mètre.
	auto Size = [](UStaticMeshComponent* Shape, const FVector& Center, const FVector& Extent)
	{
		Shape->SetRelativeLocation(Center);
		Shape->SetRelativeScale3D(Extent / 100);
	};
	const bool bDoor = Thing->Kind == EAelyraKind::Door, bChest = Thing->Kind == EAelyraKind::Chest, bBench = Thing->Kind == EAelyraKind::Bench;
	const bool bLeaf = bDoor || bChest || bBench;
	Leaf->SetVisibility(bLeaf);
	Leaf->SetCollisionEnabled(bLeaf ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	if (bDoor && Data)
	{
		// La référence tourne autour du bord du battant.
		const float Half = float(Data->rules.door_hinge * AelyraNative::Meter);
		Hinge->SetRelativeLocation(FVector(0, -Half, 0));
		Size(Leaf, FVector(0, Half, 105), FVector(8, 2 * Half, 210));
		Size(Base, FVector(0, 0, 215), FVector(12, 2 * Half + 20, 10));
	}
	else if (bChest)
	{
		Size(Base, FVector(0, 0, 25), FVector(60, 90, 50));
		Hinge->SetRelativeLocation(FVector(-30, 0, 50));
		Size(Leaf, FVector(30, 0, 6), FVector(60, 90, 12));
	}
	else if (bBench)
	{
		// Un pied, et un plateau à hauteur de main.
		Size(Base, FVector(0, 0, 42), FVector(50, 120, 84));
		Size(Leaf, FVector(0, 0, 88), FVector(75, 190, 8));
	}
	else if (Thing->Kind == EAelyraKind::Npc) Size(Base, FVector(0, 0, 88), FVector(55, 55, 176));
	else Size(Base, FVector(0, 0, 15), FVector(30, 30, 30));
	Thing->OnState.AddDynamic(this, &AAelyraFixture::Stir);
	if (Thing->IsOpen()) Stir();
}

void AAelyraFixture::Stir()
{
	if (const aelyra::Library* Data = FAelyraData::Get(); Data && Thing->Kind == EAelyraKind::Npc) TalkUntil = GetWorld()->GetTimeSeconds() + Data->rules.talk;
	SetActorTickEnabled(true);
}

void AAelyraFixture::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const aelyra::Library* Data = FAelyraData::Get();
	if (!Data) return SetActorTickEnabled(false);
	const aelyra::RealmRules& Rules = Data->rules;
	bool bBusy = false;
	if (Thing->Kind == EAelyraKind::Door || Thing->Kind == EAelyraKind::Chest)
	{
		const bool bDoor = Thing->Kind == EAelyraKind::Door;
		const float Goal = Thing->IsOpen() ? 1.f : 0.f;
		const double Seconds = bDoor ? Rules.door_swing : Rules.chest_open;
		Share = FMath::FInterpConstantTo(Share, Goal, DeltaSeconds, Seconds > 0 ? float(1 / Seconds) : 100.f);
		const float Ease = FMath::SmoothStep(0.f, 1.f, Share);
		Hinge->SetRelativeRotation(bDoor ? FRotator(0, float(Rules.door_angle) * Ease, 0) : FRotator(100 * Ease, 0, 0));
		bBusy = Share != Goal;
	}
	else if (Thing->Kind == EAelyraKind::Npc)
	{
		const bool bTalks = Thing->User && GetWorld()->GetTimeSeconds() < TalkUntil;
		const float Goal = bTalks ? float((Thing->User->GetActorLocation() - GetActorLocation()).Rotation().Yaw) : Rest;
		const float Yaw = FMath::FixedTurn(float(GetActorRotation().Yaw), Goal, float(Rules.npc_turn) * DeltaSeconds);
		SetActorRotation(FRotator(0, Yaw, 0));
		bBusy = bTalks || FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw, Goal)) > .1f;
	}
	if (!bBusy) SetActorTickEnabled(false);
}
