#include "AelyraPose.h"

#include "AelyraAnimInstance.h"
#include "AelyraBody.h"
#include "AelyraCombatComponent.h"
#include "AelyraData.h"
#include "AelyraFocusComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraPlayerController.h"
#include "Animation/AnimNodeBase.h"
#include "BoneContainer.h"
#include "BonePose.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

using namespace aelyra;
using namespace AelyraPose;

namespace
{
	FCompactPoseBoneIndex FindBone(const FBoneContainer& Bones, FName Name)
	{
		const int32 Mesh = Bones.GetPoseBoneIndexForBoneName(Name);
		return Mesh == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh));
	}
	FName Sided(const TCHAR* Name, int32 Side) { return FName(*FString::Printf(TEXT("%s_%s"), Name, Side ? TEXT("l") : TEXT("r"))); }
}

bool FAelyraRig::Fits(const FBoneContainer& Bones, const FTransform& At) const
{
	return Marks.Num() == Bones.GetCompactPoseNumBones() && Serial == Bones.GetSerialNumber() && Frame.Equals(At, 1e-3);
}

void FAelyraRig::Fit(const FBoneContainer& Bones, const FTransform& At, FName Weapon)
{
	Serial = Bones.GetSerialNumber();
	Frame = At;
	const int32 Count = Bones.GetCompactPoseNumBones();
	Marks.Reset();
	Marks.SetNum(Count);
	Rest.SetNumUninitialized(Count);
	for (int32 I = 0; I < Count; ++I)
	{
		const FCompactPoseBoneIndex Bone(I), On = Bones.GetParentBoneIndex(Bone);
		Rest[I] = Bones.GetRefPoseTransform(Bone);
		if (On.GetInt() != INDEX_NONE) Rest[I] *= Rest[On.GetInt()];
	}
	const FQuat Turn = Frame.GetRotation();
	const auto Where = [&](int32 Bone) { return Frame.TransformPosition(Rest[Bone].GetLocation()); };

	body::Vec Joints[gesture::kJoints];
	int32 Found[gesture::kJoints];
	bHuman = true;
	for (int32 J = 0; J < gesture::kJoints; ++J)
	{
		Found[J] = FindBone(Bones, FName(gesture::name(gesture::Joint(J)))).GetInt();
		if (Found[J] == INDEX_NONE) { bHuman = false; return; }
		Joints[J] = ToVec(Where(Found[J]) / AelyraNative::Meter);
		Marks[Found[J]].Part = EPart::Joint;
		Marks[Found[J]].Joint = uint8(J);
	}
	Build = gesture::Build(Joints);

	// Doigts : ils se ferment autour de la ligne des phalanges, vers la paume. Le pouce reste où il est.
	static const TCHAR* const Names[] = {TEXT("index"), TEXT("middle"), TEXT("ring"), TEXT("pinky")};
	constexpr double Loose[] = {14, 18, 10}, Tight[] = {62, 85, 45};
	for (int32 Side = 0; Side < 2; ++Side)
	{
		const int32 Hand = Found[Side ? gesture::HandL : gesture::HandR], Lower = Found[Side ? gesture::LowerArmL : gesture::LowerArmR];
		FVector Palm = FVector::ZeroVector;
		for (const TCHAR* Name : Names)
			for (int32 K = 0; K < 3; ++K)
			{
				const FCompactPoseBoneIndex Bone = FindBone(Bones, Sided(*FString::Printf(TEXT("%s_%02d"), Name, K + 1), Side));
				if (Bone.GetInt() == INDEX_NONE) continue;
				FMark& Mark = Marks[Bone.GetInt()];
				Mark.Part = EPart::Finger;
				Mark.Side = uint8(Side);
				Mark.Loose = FMath::DegreesToRadians(Loose[K]);
				Mark.Tight = FMath::DegreesToRadians(Tight[K]);
				Mark.Axis = Rest[Bone.GetInt()].GetRotation().UnrotateVector(Turn.UnrotateVector(FVector(Side ? 1 : -1, 0, 0)));
				if (K == 0) Palm += Where(Bone.GetInt()) - Where(Hand);
			}
		if (Palm.Normalize()) Build.palm[Side] = ToVec(Palm);
		// Torsion : les os répartis le long de l'avant-bras tournent avec la main, d'autant plus qu'ils en sont près.
		const FTransform Arm = Rest[Hand].GetRelativeTransform(Rest[Lower]);
		const FVector Along = Arm.GetLocation().GetSafeNormal();
		for (const TCHAR* Name : {TEXT("lowerarm_twist_01"), TEXT("lowerarm_twist_02")})
		{
			const FCompactPoseBoneIndex Bone = FindBone(Bones, Sided(Name, Side));
			if (Bone.GetInt() == INDEX_NONE || Bones.GetParentBoneIndex(Bone).GetInt() != Lower) continue;
			FMark& Mark = Marks[Bone.GetInt()];
			Mark.Part = EPart::Twist;
			Mark.Side = uint8(Side);
			Mark.Axis = Along;
			Mark.Tight = FMath::Clamp(Rest[Bone.GetInt()].GetRelativeTransform(Rest[Lower]).GetLocation().Dot(Along) / FMath::Max(Arm.GetLocation().Size(), 1.), 0., 1.);
		}
	}
	if (const FCompactPoseBoneIndex Bone = FindBone(Bones, Weapon); Bone.GetInt() != INDEX_NONE && Marks[Bone.GetInt()].Part == EPart::None) Marks[Bone.GetInt()].Part = EPart::Weapon;
}

void FAelyraRig::Read(const FCompactPose& Pose, gesture::Placed& Out)
{
	const FQuat Turn = Frame.GetRotation();
	Space.SetNumUninitialized(Pose.GetNumBones());
	for (const FCompactPoseBoneIndex Bone : Pose.ForEachBoneIndex())
	{
		const FCompactPoseBoneIndex On = Pose.GetParentBoneIndex(Bone);
		const int32 I = Bone.GetInt();
		Space[I] = Pose[Bone];
		if (On.GetInt() != INDEX_NONE) Space[I] *= Space[On.GetInt()];
		if (Marks[I].Part != EPart::Joint) continue;
		Out.turn[Marks[I].Joint] = ToQuat((Turn * Space[I].GetRotation() * Rest[I].GetRotation().Inverse() * Turn.Inverse()).GetNormalized());
		Out.at[Marks[I].Joint] = ToVec(Frame.TransformPosition(Space[I].GetLocation()) / AelyraNative::Meter);
	}
}

void FAelyraRig::Write(const gesture::Show& Show, bool bTwist, FCompactPose& Pose)
{
	const FQuat Turn = Frame.GetRotation(), Back = Turn.Inverse();
	const gesture::Placed& Body = Show.body;
	const auto Place = [&](const body::Vec& At) { return Frame.InverseTransformPosition(ToVector(At) * AelyraNative::Meter); };
	Space.SetNumUninitialized(Pose.GetNumBones());
	for (const FCompactPoseBoneIndex Bone : Pose.ForEachBoneIndex())
	{
		const int32 I = Bone.GetInt();
		const FCompactPoseBoneIndex On = Pose.GetParentBoneIndex(Bone);
		const FTransform Above = On.GetInt() == INDEX_NONE ? FTransform::Identity : Space[On.GetInt()];
		const FMark& Mark = Marks[I];
		FTransform& Local = Pose[Bone];
		switch (Mark.Part)
		{
		case EPart::Joint:
			Local.SetRotation((Above.GetRotation().Inverse() * Back * ToTurn(Body.turn[Mark.Joint]) * Turn * Rest[I].GetRotation()).GetNormalized());
			if (Mark.Joint == gesture::PelvisJ) Local.SetTranslation(Above.InverseTransformPosition(Place(Body.at[gesture::PelvisJ])));
			break;
		case EPart::Weapon:
			Local.SetRotation((Above.GetRotation().Inverse() * Back * FRotationMatrix::MakeFromZX(ToVector(Body.blade), ToVector(Show.edge)).ToQuat()).GetNormalized());
			Local.SetTranslation(Above.InverseTransformPosition(Place(Body.grip)));
			break;
		case EPart::Finger:
			Local.SetRotation(Pose.GetRefPose(Bone).GetRotation() * FQuat(Mark.Axis, FMath::Lerp(Mark.Loose, Mark.Tight, Show.fist[Mark.Side])));
			break;
		case EPart::Twist:
			if (bTwist)
			{
				const gesture::Joint Lower = Mark.Side ? gesture::LowerArmL : gesture::LowerArmR, Hand = gesture::Joint(Lower + 1);
				// Les deux mêmes os, tournés par le corps : ce que la main a de plus que l'avant-bras, autour de lui.
				const FQuat Apart = (Back * ToTurn(-Body.turn[Lower] * Body.turn[Hand]) * Turn);
				const FQuat Base = Rest[On.GetInt()].GetRotation();
				Local.SetRotation(FQuat(Mark.Axis, (Base.Inverse() * Apart * Base).GetTwistAngle(Mark.Axis) * Mark.Tight) * Pose.GetRefPose(Bone).GetRotation());
			}
			break;
		default: break;
		}
		Space[I] = Local * Above;
	}
}

void FAelyraAnimProxy::Gather(const UAelyraAnimInstance& Instance, const AAelyraBody& Body, float DeltaSeconds)
{
	const USkeletalMeshComponent* Skin = Instance.GetSkelMeshComponent();
	bOn = Instance.bGestures && Body.GetNetMode() != NM_DedicatedServer && Skin;
	// Un corps qui tombe selon son poids garde sa dernière pose pour les os que la physique ne tient pas, ses doigts par exemple.
	if (!bOn || Skin->IsSimulatingPhysics()) { Scene.dt = 0; bOn = bOn && Book; return; }
	if (!Book) Book = FAelyraData::Gestures();
	bOn = Book.IsValid();
	if (!bOn) return;

	// Le corps visible : lissé, pour un joueur distant, entre deux nouvelles du serveur.
	const double Size = Body.GetActorScale3D().Z, Half = Body.GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight();
	Frame = FTransform(Body.GetBaseRotationOffset(), Body.GetBaseTranslationOffset(), Skin->GetRelativeScale3D()) * FTransform(FQuat::Identity, FVector(0, 0, Half) * Size, FVector(Size));
	const FTransform& Worn = Skin->GetComponentTransform();
	const double Yaw = (Worn.GetRotation() * Frame.GetRotation().Inverse()).Rotator().Yaw;
	const FVector Low = Worn.GetLocation() - FRotator(0, Yaw, 0).RotateVector(Frame.GetTranslation());

	const UAelyraMovementComponent& Move = *Body.GetMovement();
	const UAelyraCombatComponent& Combat = *Body.GetCombat();
	Scene.dt += DeltaSeconds;
	Scene.velocity = ToVec(Body.GetVelocity());
	if (!Was.IsZero() && FVector::Dist(Low, Was) > Body.GetVelocity().Size() * DeltaSeconds * 2 + 150) Performer.reset();
	Was = Low;
	Scene.at = ToVec(Low);
	Scene.yaw = FMath::DegreesToRadians(Yaw);
	Scene.grounded = !Move.IsFalling();
	Scene.floor = Scene.grounded && Move.CurrentFloor.bBlockingHit ? ToVec(Move.CurrentFloor.HitResult.ImpactNormal) : body::kUp;
	Scene.lunging = Move.IsLunging();
	Scene.alive = Combat.bAlive;
	Scene.fighting = Combat.bFighting;
	Scene.stunned = Combat.HasStatus(EAelyraStatus::Stun);
	Scene.thrown = Combat.HasStatus(EAelyraStatus::Airborne);
	Scene.guarding = Combat.HasStatus(EAelyraStatus::Guard);

	// L'arme de sa classe ; une créature dit la sienne.
	if (Kind != Combat.Kind || Held != Instance.Weapon)
	{
		Kind = Combat.Kind;
		Held = Instance.Weapon;
		Weapon = Held.IsNone() ? Book->weapon(AelyraNative::ToStd(Kind)) : AelyraNative::ToStd(Held);
	}
	Scene.weapon = &Weapon;

	// Un geste deviné ici puis confirmé par le serveur reste le même, à peine décalé : il ne repart pas du début.
	const FAelyraGesture& Now = Combat.Gesture;
	const bool bLive = Now.Beat == EAelyraBeat::Ready || Now.Beat == EAelyraBeat::Strike;
	if (bLive && (Now.Ability != Ability || (Now.Serial && Serial && Now.Serial != Serial) || FMath::Abs(Now.Start - Start) > .3f))
	{
		++Scene.serial;
		Ability = Now.Ability;
		Scene.cast = Book->find(AelyraNative::ToStd(Ability));
		if (!Scene.cast) Scene.cast = Book->like(Weapon, Now.Strike - Now.Start);
	}
	if (bLive) { Serial = Now.Serial; Start = Now.Start; }
	Scene.live = bLive && Scene.cast;
	Scene.since = Combat.ServerTime() - Start;
	Scene.prepare = FMath::Max(0.f, Now.Strike - Now.Start);
	Scene.touched = Now.Beat == EAelyraBeat::Strike && Now.Touched > 0;
	Scene.stop = Instance.ImpactStop;

	// Les pieds ne cherchent le sol, et l'arme les murs, que là où l'œil peut le voir.
	World = Body.GetWorld();
	const bool bNear = World && Skin->GetPredictedLODLevel() < 2;

	// Qui retient son attention.
	if (Now.Goal) Foe = Now.Goal;
	else if (!Combat.bFighting) Foe = nullptr;
	const AActor* Mind = Instance.Attention.Get();
	if (const AAelyraPlayerController* Mine = Mind ? nullptr : Cast<AAelyraPlayerController>(Body.GetController()); Mine && Mine->IsLocalController())
	{
		Mind = Mine->GetTarget();
		if (!Mind && Mine->GetFocusFinder()) Mind = Mine->GetFocusFinder()->Current.Actor;
	}
	if (!Mind) Mind = Foe.Get();
	const AAelyraBody* Someone = Cast<AAelyraBody>(Mind);
	Scene.minding = Instance.bGaze && bNear && Mind && Mind != &Body && !(Someone && !Someone->GetCombat()->bAlive && !Instance.Attention.IsValid());
	if (Scene.minding) Scene.focus = ToVec(Mind->GetActorLocation() + FVector(0, 0, Someone ? Someone->GetSimpleCollisionHalfHeight() * .8 : 0));
	Scene.feet = Instance.bFeet && bNear;
	Scene.walls = Instance.bWalls && bNear;
	if (const APlayerController* Eye = bNear ? World->GetFirstPlayerController() : nullptr)
	{
		FVector At;
		FRotator Way;
		Eye->GetPlayerViewPoint(At, Way);
		const double Far = FVector::DistSquared(At, Low);
		Scene.feet = Scene.feet && Far < FMath::Square(Instance.FeetRange);
		Scene.walls = Scene.walls && Far < FMath::Square(Instance.WallRange);
	}
	if (Query.GetIgnoredSourceObjects().IsEmpty())
	{
		Query = FCollisionQueryParams(SCENE_QUERY_STAT(AelyraFeet), true, &Body);
		Query.bReturnPhysicalMaterial = false;
	}
	// En terrain découvert, une seule question au décor remplace tous les rayons : y a-t-il quelque chose à portée d'arme, au-dessus du genou ?
	if (Scene.walls) Scene.walls = World->OverlapBlockingTestByChannel(Low + FVector(0, 0, 160), FQuat::Identity, ECC_Visibility, FCollisionShape::MakeBox(FVector(210, 210, 105)), Query);
	WeaponBone = Instance.WeaponBone;
	bTwist = !Skin->GetPostProcessInstance();  // Manny tord ses avant-bras lui-même
}

body::Ground FAelyraAnimProxy::Trace(const body::Ray& Ray) const
{
	FHitResult Hit;
	if (!World || !World->LineTraceSingleByChannel(Hit, ToVector(Ray.from), ToVector(Ray.to), ECC_Visibility, Query) || Hit.bStartPenetrating) return {};
	return {true, ToVec(Hit.ImpactPoint), ToVec(Hit.ImpactNormal)};
}

// Le graphe d'abord, s'il y en a un ; puis le geste, la garde et les pieds par-dessus. Un sous-graphe passe aussi par ici : il reste à lui.
bool FAelyraAnimProxy::Evaluate(FPoseContext& Output)
{
	if (bInside || !bOn) return false;
	TGuardValue<bool> Inside(bInside, true);
	EvaluateAnimationNode(Output);
	const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
	if (!Rig.Fits(Bones, Frame)) Rig.Fit(Bones, Frame, WeaponBone);
	if (!Rig.IsHuman()) return true;
	const bool bGraph = HasRootNode();
	if (bGraph) Rig.Read(Output.Pose, Under);
	// Une image qu'on redemande sans que le temps ait passé rend la même pose.
	const gesture::Show& Show = Performer.step(*Book, Rig.GetBuild(), Scene, [this](const body::Ray& Ray) { return Trace(Ray); }, bGraph ? &Under : nullptr);
	Scene.dt = 0;
	Rig.Write(Show, bTwist, Output.Pose);
	return true;
}
