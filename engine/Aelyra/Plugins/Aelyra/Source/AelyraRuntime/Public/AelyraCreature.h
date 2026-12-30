// Corps d'une créature. La tactique vient du moteur de zone ; Unreal trouve le chemin et tient les pieds au sol.
#pragma once
#include "AIController.h"
#include "AelyraBody.h"
#include "AelyraCreature.generated.h"

class UAelyraRealmSubsystem;

UCLASS()
class AELYRARUNTIME_API AAelyraCreature : public AAelyraBody
{
	GENERATED_BODY()
public:
	explicit AAelyraCreature(const FObjectInitializer& Init);

	// Rayon venu des règles, en centimètres. Avant FinishSpawning.
	void SetBuild(float Radius, bool bFriend);
	// Serveur, après chaque pas de zone.
	void Drive(const UAelyraRealmSubsystem& Zone);

	// Invoquée par un joueur : on ne la vise pas et elle ne nous vise pas.
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsAlly() const { return bAlly; }

	virtual FText Title() const override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	UPROPERTY(ReplicatedUsing = OnRep_Build) float Build = 0;
	UPROPERTY(Replicated) bool bAlly = false;
	UFUNCTION() void OnRep_Build();
};

// Mène une créature là où les règles la veulent : par le navmesh s'il existe, tout droit sinon.
UCLASS()
class AELYRARUNTIME_API AAelyraCreatureController : public AAIController
{
	GENERATED_BODY()
public:
	explicit AAelyraCreatureController(const FObjectInitializer& Init);

	void Go(AActor* Goal, const FVector& Point, const FVector& Way);
	void Halt();
	virtual void Tick(float DeltaSeconds) override;

private:
	TWeakObjectPtr<AActor> Heading;
	FVector Straight = FVector::ZeroVector;
	double NextPath = 0;
	bool bPath = false;
};
