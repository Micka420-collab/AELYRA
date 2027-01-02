// Pose sur un squelette d'Unreal ce que le corps des gestes (native/gesture, native/body) montre, et lance ses rayons.
//
// Tout se calcule dans la tâche d'animation, hors du fil de jeu : `Gather` copie ce qu'il faut avant, `Evaluate` ne touche ensuite
// qu'à cette copie et lit la scène physique, ce que le moteur permet depuis n'importe quel fil.
#pragma once
#include "AelyraNative.h"
#include "Animation/AnimInstanceProxy.h"
#include "CollisionQueryParams.h"

THIRD_PARTY_INCLUDES_START
#include "gesture/performer.h"
THIRD_PARTY_INCLUDES_END

class AAelyraBody;
class UAelyraAnimInstance;

namespace AelyraPose
{
	inline FVector ToVector(const aelyra::body::Vec& V) { return FVector(V.x, V.y, V.z); }
	inline aelyra::body::Vec ToVec(const FVector& V) { return {V.X, V.Y, V.Z}; }
	inline FQuat ToTurn(const aelyra::body::Quat& Q) { return FQuat(Q.x, Q.y, Q.z, Q.w); }
	inline aelyra::body::Quat ToQuat(const FQuat& Q) { return {Q.X, Q.Y, Q.Z, Q.W}; }
}

// Les os d'un squelette fait comme celui de Manny, et ce qu'il faut pour passer de l'un à l'autre.
class FAelyraRig
{
public:
	// `Frame` mène du composant au corps : X devant, Y à droite, Z en haut, l'origine sous les pieds, en centimètres.
	void Fit(const FBoneContainer& Bones, const FTransform& Frame, FName Weapon);
	bool Fits(const FBoneContainer& Bones, const FTransform& Frame) const;
	bool IsHuman() const { return bHuman; }                             // il a tous les os dont les gestes parlent
	const aelyra::gesture::Build& GetBuild() const { return Build; }
	void Read(const FCompactPose& Pose, aelyra::gesture::Placed& Out);  // la pose d'un graphe d'animation
	void Write(const aelyra::gesture::Show& Show, bool bTwist, FCompactPose& Pose);

private:
	enum class EPart : uint8 { None, Joint, Weapon, Finger, Twist };
	struct FMark
	{
		EPart Part = EPart::None;
		uint8 Joint = 0, Side = 0;       // articulation ; 0 à droite, 1 à gauche
		double Loose = 0, Tight = 0;     // doigts : ouverts et fermés, en radians ; torsion : part de l'avant-bras
		FVector Axis = FVector::ZeroVector;
	};
	aelyra::gesture::Build Build;
	TArray<FMark> Marks;
	TArray<FTransform> Rest, Space;
	FTransform Frame;
	uint16 Serial = 0;
	bool bHuman = false;
};

struct FAelyraAnimProxy : public FAnimInstanceProxy
{
	explicit FAelyraAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	void Gather(const UAelyraAnimInstance& Instance, const AAelyraBody& Body, float DeltaSeconds);
	void Hit(const FVector& Way, float Force, bool bHeavy) { Performer.hit(AelyraPose::ToVec(Way), Force, bHeavy); }
	void Parry() { Performer.parry(); }
	void Reset() { Performer.reset(); }
	const aelyra::gesture::Show& Last() const { return Performer.show(); }
	const aelyra::gesture::Build* GetBuild() const { return Rig.IsHuman() ? &Rig.GetBuild() : nullptr; }

protected:
	virtual bool Evaluate(FPoseContext& Output) override;

private:
	aelyra::body::Ground Trace(const aelyra::body::Ray& Ray) const;

	TSharedPtr<const aelyra::gesture::Book> Book;
	aelyra::gesture::Performer Performer;
	aelyra::gesture::Scene Scene;
	aelyra::gesture::Placed Under;
	FAelyraRig Rig;
	FTransform Frame;
	FName WeaponBone, Kind, Held;         // classe ou créature dont on connaît l'arme ; arme imposée
	std::string Weapon;
	// La technique suivie, pour reconnaître un nouveau geste du même nom.
	FName Ability;
	int32 Serial = 0;
	float Start = 0;
	const UWorld* World = nullptr;
	FCollisionQueryParams Query;
	FVector Was = FVector::ZeroVector;
	TWeakObjectPtr<const AActor> Foe;  // celui que visait le dernier geste
	bool bOn = false, bTwist = true, bInside = false;
};
