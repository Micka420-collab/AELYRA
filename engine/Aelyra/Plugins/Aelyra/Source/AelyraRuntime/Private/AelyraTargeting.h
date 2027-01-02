// Ce que le joueur local voit et peut viser, mis sous la forme que native/aim attend. Construit le temps d'une touche, puis oublié.
#pragma once
#include "AelyraNative.h"

THIRD_PARTY_INCLUDES_START
#include "aim/aim.h"
THIRD_PARTY_INCLUDES_END

class AAelyraBody;
class APlayerController;
class UAelyraRealmSubsystem;

class FAelyraScene
{
public:
	FAelyraScene(const APlayerController& Player, const AAelyraBody& Hero);

	aelyra::aim::Sight Sight;
	std::vector<aelyra::aim::Mark> Foes, Friends;

	AAelyraBody* Find(uint32 Key) const;
	// Ce que le serveur accepterait : même étage et rien entre les deux, ou un tir assez long pour franchir la hauteur.
	aelyra::aim::Seen Sees(double Range) const;
	// Un point du sol à portée, sous le regard.
	FVector Ground(const aelyra::Ability& Ability) const;
	// La créature sur laquelle ce point du sol tombe presque : la zone se pose sur elle.
	AAelyraBody* Under(const FVector& Point, const aelyra::Ability& Ability) const;
	FVector Toward(const aelyra::aim::Point& Way) const;  // trois mètres dans cette direction

	static bool IsFoe(const AAelyraBody& Body);
	static bool Revives(const aelyra::Ability& Ability);
	static bool Mends(const aelyra::Ability& Ability);    // un sol qui ne fait que du bien
	static aelyra::aim::Point ToPoint(const FVector& V) { return {V.X / AelyraNative::Meter, V.Y / AelyraNative::Meter, V.Z / AelyraNative::Meter}; }

private:
	const AAelyraBody& Mine;
	const UAelyraRealmSubsystem* Zone = nullptr;
	TArray<AAelyraBody*> Bodies;
};
