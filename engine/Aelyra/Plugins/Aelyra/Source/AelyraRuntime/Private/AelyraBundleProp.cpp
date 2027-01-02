#include "AelyraBundleProp.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"

AAelyraBundleProp::AAelyraBundleProp()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Ball(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	// Tailles en centimètres ; la forme du moteur mesure un mètre. Personne ne bute dessus.
	auto Lump = [this](const TCHAR* Name, const FVector& Center, const FVector& Extent)
	{
		UStaticMeshComponent* Shape = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		Shape->SetupAttachment(RootComponent);
		Shape->SetRelativeLocation(Center);
		Shape->SetRelativeScale3D(Extent / 100);
		Shape->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		if (Ball.Succeeded()) Shape->SetStaticMesh(Ball.Object);
		return Shape;
	};
	Cloth = Lump(TEXT("Cloth"), FVector(0, 0, 17), FVector(58, 50, 38));
	Knot = Lump(TEXT("Knot"), FVector(2, 0, 40), FVector(20, 13, 14));
}
