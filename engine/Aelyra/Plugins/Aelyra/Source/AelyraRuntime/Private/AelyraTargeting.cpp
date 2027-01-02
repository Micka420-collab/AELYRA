#include "AelyraTargeting.h"

#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraData.h"
#include "AelyraRealmSubsystem.h"
#include "Engine/HitResult.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"

using namespace AelyraNative;

bool FAelyraScene::IsFoe(const AAelyraBody& Body)
{
	const AAelyraCreature* Beast = Cast<AAelyraCreature>(&Body);
	return Beast && !Beast->IsAlly();
}

bool FAelyraScene::Revives(const aelyra::Ability& Ability)
{
	for (const aelyra::Effect& Effect : Ability.effects) if (Effect.type == aelyra::Fx::Revive) return true;
	return false;
}

bool FAelyraScene::Mends(const aelyra::Ability& Ability)
{
	bool bHeals = false;
	for (const aelyra::Effect& Effect : Ability.effects)
	{
		if (Effect.damage_pct > 0) return false;
		bHeals |= Effect.heal_pct > 0;
	}
	return bHeals && Ability.power <= 0;
}

FAelyraScene::FAelyraScene(const APlayerController& Player, const AAelyraBody& Hero) : Mine(Hero), Zone(UAelyraRealmSubsystem::Get(&Hero))
{
	FVector Eyes;
	FRotator Turn;
	Player.GetPlayerViewPoint(Eyes, Turn);
	// La caméra suit ce regard avec une image de retard : la touche part de ce que la souris vient de montrer.
	const FVector Look = Player.GetControlRotation().Vector();
	Sight = {ToPoint(Eyes), {Look.X, Look.Y, Look.Z}, ToPoint(Hero.Feet())};
	for (TActorIterator<AAelyraBody> It(Hero.GetWorld()); It; ++It)
	{
		const UAelyraCombatComponent* Combat = It->GetCombat();
		if (*It == &Hero || !Combat->Id) continue;
		const bool bFoe = IsFoe(**It);
		if (bFoe ? !Combat->bAlive || Combat->bReturning : !It->IsA<AAelyraCharacter>()) continue;
		(bFoe ? Foes : Friends).push_back({Combat->Id, ToPoint(It->Feet()), It->GetSimpleCollisionRadius() / Meter, !Combat->bAlive});
		Bodies.Add(*It);
	}
}

AAelyraBody* FAelyraScene::Find(uint32 Key) const
{
	AAelyraBody* const* Row = Key ? Bodies.FindByPredicate([Key](const AAelyraBody* Body) { return Body->GetCombat()->Id == Key; }) : nullptr;
	return Row ? *Row : nullptr;
}

aelyra::aim::Seen FAelyraScene::Sees(double Range) const
{
	return [this, Range](const aelyra::aim::Mark& Mark) { return Zone && Zone->Reaches(Mine.Feet(), FVector(Mark.feet.x, Mark.feet.y, Mark.feet.z) * Meter, Range * Meter); };
}

FVector FAelyraScene::Toward(const aelyra::aim::Point& Way) const { return Mine.Feet() + FVector(Way.x, Way.y, 0) * 300; }

FVector FAelyraScene::Ground(const aelyra::Ability& Ability) const
{
	const aelyra::Library* Data = FAelyraData::Get();
	const UWorld* World = Mine.GetWorld();
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(AelyraAim), false, &Mine);
	auto Out = [](const aelyra::aim::Point& P) { return FVector(P.x, P.y, P.z) * Meter; };
	const FVector From = Out(aelyra::aim::start(Sight));
	FHitResult Hit;
	const bool bHit = World->LineTraceSingleByChannel(Hit, From, From + FVector(Sight.look.x, Sight.look.y, Sight.look.z) * 20000, ECC_Visibility, Query);
	const aelyra::aim::Point At = ToPoint(Hit.ImpactPoint), Normal{Hit.ImpactNormal.X, Hit.ImpactNormal.Y, Hit.ImpactNormal.Z};
	const double Rise = Data ? Data->rules.reach_height : 2;
	const aelyra::aim::Landing Land = aelyra::aim::ground(Sight, bHit ? &At : nullptr, Normal, Ability.range, Rise);
	const FVector Point = Out(Land.at);
	if (!Land.probe) return Point;
	// Juste au-dessus d'abord : sous un pont, c'est le chemin que l'on vise, pas le pont. Un talus, lui, peut dépasser le point.
	for (const double Up : {.5, Rise + .5 * Ability.range})
		if (World->LineTraceSingleByChannel(Hit, Point + FVector(0, 0, Up * Meter), Point - FVector(0, 0, 3000), ECC_Visibility, Query) && !Hit.bStartPenetrating) return Hit.ImpactPoint;
	return Point;
}

AAelyraBody* FAelyraScene::Under(const FVector& Point, const aelyra::Ability& Ability) const
{
	if (Mends(Ability)) return nullptr;
	for (const uint32 Key : aelyra::aim::order(Sight, Foes, Sees(Ability.range)))
		for (const aelyra::aim::Mark& Mark : Foes)
			if (Mark.key == Key && aelyra::aim::onto(Sight, ToPoint(Point), Mark) && FVector2D(Mark.feet.x - Sight.feet.x, Mark.feet.y - Sight.feet.y).Size() - Mark.radius <= Ability.range) return Find(Key);
	return nullptr;
}
