#include "AelyraBeast.h"

#include "AelyraBody.h"
#include "AelyraCombatComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

THIRD_PARTY_INCLUDES_START
#include "gesture/beast.h"
THIRD_PARTY_INCLUDES_END

using namespace aelyra;

namespace AelyraBeasts
{
	// Une animation à lire, à une seconde donnée.
	struct FPlay
	{
		const UAnimSequence* Sequence = nullptr;
		double Time = 0;
		float Weight = 0;
		bool bLoop = false;

		bool IsOn() const { return Sequence && Weight > .001f; }
		void Read(FPoseContext& Out, double At) const
		{
			FAnimationPoseData Data(Out);
			Sequence->GetAnimationPose(Data, FAnimExtractContext(At, false, {}, bLoop));
		}
	};

	double Length(const UAnimSequence* Sequence) { return Sequence ? Sequence->GetPlayLength() : 0.; }
}

// Le calcul du geste se fait dans le fil de jeu, il ne coûte presque rien ; lire les animations et les mêler, hors de lui.
struct FAelyraBeastProxy : public FAnimInstanceProxy
{
	explicit FAelyraBeastProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	gesture::Beast Mind;
	TArray<AelyraBeasts::FPlay, TInlineAllocator<5>> Layers;  // mêlées dans l'ordre, chacune couvrant les précédentes de son poids
	AelyraBeasts::FPlay Jolt;
	FTransform Footing;

protected:
	virtual bool Evaluate(FPoseContext& Output) override
	{
		Mix(Output);
		if (!Output.Pose.GetNumBones()) return true;
		FTransform& Root = Output.Pose[FCompactPoseBoneIndex(0)];
		Root = Root * Footing;
		return true;
	}

private:
	void Mix(FPoseContext& Output) const
	{
		Output.ResetToRefPose();
		bool bAny = false;
		for (const AelyraBeasts::FPlay& Play : Layers)
		{
			if (!Play.IsOn()) continue;
			if (!bAny || Play.Weight > .999f) Play.Read(Output, Play.Time);
			else
			{
				FPoseContext Over(Output), Mixed(Output);
				Play.Read(Over, Play.Time);
				FAnimationPoseData Out(Mixed);
				FAnimationRuntime::BlendTwoPosesTogether(FAnimationPoseData(Output), FAnimationPoseData(Over), 1 - Play.Weight, Out);
				Output = Mixed;
			}
			bAny = true;
		}
		if (!Jolt.IsOn()) return;
		FPoseContext Extra(Output);
		Jolt.Read(Extra, Jolt.Time);
		const bool bReady = Jolt.Sequence->IsValidAdditive();
		if (!bReady)
		{
			FPoseContext Still(Output);
			Jolt.Read(Still, 0);
			FAnimationRuntime::ConvertPoseToAdditive(Extra.Pose, Still.Pose);
			Extra.Curve.Empty();  // ses courbes ne sont pas des écarts
		}
		FAnimationPoseData Base(Output);
		FAnimationRuntime::AccumulateAdditivePose(Base, FAnimationPoseData(Extra), Jolt.Weight, bReady ? Jolt.Sequence->GetAdditiveAnimType() : AAT_LocalSpaceBase);
		Output.Pose.NormalizeRotations();
	}
};

FAnimInstanceProxy* UAelyraBeastAnim::CreateAnimInstanceProxy() { return new FAelyraBeastProxy(this); }
void UAelyraBeastAnim::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) { delete static_cast<FAelyraBeastProxy*>(InProxy); }
void UAelyraBeastAnim::Hit(float Force, bool bHeavy) { GetProxyOnGameThread<FAelyraBeastProxy>().Mind.hit(Force, bHeavy); }
const gesture::Prowling& UAelyraBeastAnim::GetShow() const { return GetProxyOnGameThread<FAelyraBeastProxy>().Mind.show(); }

// Quatre rayons disent comment est le sol sous ses pattes. Trop loin pour qu'on la voie pencher, elle reste droite.
FTransform UAelyraBeastAnim::Settle(const AAelyraBody& Body, float DeltaSeconds)
{
	using AelyraNative::Meter;
	const USkeletalMeshComponent* Skin = GetSkelMeshComponent();
	const UWorld* World = Body.GetWorld();
	const FVector At = Skin->GetComponentLocation();  // ce que l'on voit, et non la capsule : chez un client, l'un suit l'autre en douceur
	const double Round = Body.GetCapsuleComponent()->GetScaledCapsuleRadius();
	gesture::Stand Here;
	Here.dt = DeltaSeconds;
	Here.x = At.X / Meter;
	Here.y = At.Y / Meter;
	Here.z = At.Z / Meter;
	Here.yaw = FMath::DegreesToRadians(Skin->GetComponentRotation().Yaw);
	Here.ahead = (Beast->Paws.X > 0 ? Beast->Paws.X : Round) / Meter;
	Here.aside = (Beast->Paws.Y > 0 ? Beast->Paws.Y : Round) / Meter;
	Here.grounded = !Body.GetMovement()->IsFalling();
	gesture::Soil Soil;
	FVector Eye = At;
	FRotator Way;
	if (const APlayerController* Viewer = World->GetFirstPlayerController()) Viewer->GetPlayerViewPoint(Eye, Way);
	if (Here.grounded && FVector::DistSquared(Eye, At) < FMath::Square(5000 + 10 * Round))
	{
		const FCollisionQueryParams Query(SCENE_QUERY_STAT(AelyraPaws), false, &Body);
		const FVector Tall(0, 0, gesture::Beast::reach(Here) * Meter);
		double Corners[4][2];
		gesture::Beast::corners(Here, Corners);
		for (int32 I = 0; I < 4; ++I)
		{
			FHitResult Hit;
			const FVector Spot(Corners[I][0] * Meter, Corners[I][1] * Meter, At.Z);
			Soil.hit[I] = World->LineTraceSingleByChannel(Hit, Spot + Tall, Spot - Tall, ECC_Visibility, Query) && !Hit.bStartPenetrating;
			Soil.height[I] = Hit.ImpactPoint.Z / Meter;
		}
	}
	const gesture::Lean& Lean = GetProxyOnGameThread<FAelyraBeastProxy>().Mind.settle(Here, Soil);
	const FVector Normal = FVector(-Lean.ahead * Beast->Tilt, -Lean.aside * Beast->Tilt, 1).GetSafeNormal();
	return FTransform(FQuat::FindBetweenNormals(FVector::UpVector, Normal), FVector(0, 0, Lean.lift * Meter / FMath::Max(.01, Skin->GetComponentScale().Z)));
}

void UAelyraBeastAnim::NativeUpdateAnimation(float DeltaSeconds)
{
	using AelyraBeasts::Length;
	Super::NativeUpdateAnimation(DeltaSeconds);
	AAelyraBody* Body = ::Cast<AAelyraBody>(GetOwningActor());
	FAelyraBeastProxy& Proxy = GetProxyOnGameThread<FAelyraBeastProxy>();
	Proxy.Layers.Reset();
	Proxy.Jolt = {};
	Beast = Body ? Body->GetBeast() : nullptr;
	if (!Beast) return;

	// Un maillage à part lit son animation à la seconde où la bête, passée juste avant lui, en est de la sienne.
	if (Part != INDEX_NONE)
	{
		const UAelyraBeastAnim* Lead = ::Cast<UAelyraBeastAnim>(Body->GetMesh()->GetAnimInstance());
		Showing = Lead ? Lead->Showing : FName();
		ShowingTime = Lead ? Lead->ShowingTime : 0;
		Proxy.Footing = Lead ? Lead->Footing : FTransform::Identity;
		if (Beast->Parts.IsValidIndex(Part)) Proxy.Layers.Add({Beast->Parts[Part].Attacks.FindRef(Showing), ShowingTime, 1});
		return;
	}

	Proxy.Footing = Footing = Settle(*Body, DeltaSeconds);
	const UAelyraCombatComponent& Combat = *Body->GetCombat();
	const FAelyraGesture& Now = Combat.Gesture;
	const FVector Going = Body->GetVelocity();
	const double Facing = Body->GetActorRotation().Yaw;
	gesture::Prowl Scene;
	Scene.dt = DeltaSeconds;
	Scene.speed = Going.Size2D() / AelyraNative::Meter * (Going.Dot(Body->GetActorForwardVector()) < -.3 * Going.Size2D() ? -1 : 1);
	if (bTurned && DeltaSeconds > 1e-4) Scene.turn = FMath::DegreesToRadians(FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw, Facing))) / DeltaSeconds * Body->GetCapsuleComponent()->GetScaledCapsuleRadius() / AelyraNative::Meter;
	Yaw = Facing;
	bTurned = true;
	Scene.alive = Combat.bAlive;
	Scene.grounded = !Body->GetMovement()->IsFalling();
	Scene.serial = Now.Serial;
	Scene.since = Combat.ServerTime() - Now.Start;
	Scene.prepare = Now.Strike - Now.Start;
	Scene.touched = Now.Beat == EAelyraBeat::Strike && Now.Touched > 0;
	const FAelyraSwing* Blow = Beast->Attacks.Find(Now.Ability);
	if (Blow) Scene.swing = {Length(Blow->Sequence), Blow->Strike};
	Scene.live = Blow && (Now.Beat == EAelyraBeat::Ready || Now.Beat == EAelyraBeat::Strike);
	if (Scene.live) Showing = Now.Ability;

	const gesture::Paces Paces{Length(Beast->Idle), Length(Beast->Walk), Beast->WalkSpeed / AelyraNative::Meter, Length(Beast->Run), Beast->RunSpeed / AelyraNative::Meter, Length(Beast->Hit), Length(Beast->Death)};
	const gesture::Prowling& Show = Proxy.Mind.step(Paces, Scene);
	if (Show.swing.weight <= 0) Showing = FName();
	ShowingTime = float(Show.swing.time);

	// Chaque couche couvre les précédentes : la course a sa part de ce qui bouge, puis l'attaque et la mort recouvrent tout.
	const double Moving = Show.walk.weight + Show.run.weight;
	Proxy.Layers.Add({Beast->Idle, Show.idle.time, 1, true});
	Proxy.Layers.Add({Beast->Walk, Show.walk.time, float(Beast->Run ? Show.walk.weight / FMath::Max(1e-6, 1 - Show.run.weight) : Moving), true});
	Proxy.Layers.Add({Beast->Run, Show.run.time, float(Show.run.weight), true});
	const FAelyraSwing* Seen = Beast->Attacks.Find(Showing);
	const UAnimSequence* Act = Seen ? Seen->Sequence.Get() : nullptr;
	Proxy.Layers.Add({Act, Show.swing.time, float(Show.swing.weight)});
	Proxy.Layers.Add({Beast->Death, Show.death.time, float(Show.death.weight)});
	Proxy.Jolt = {Beast->Hit, Show.hit.time, float(Show.hit.weight)};
	Body->ShowParts(Showing, Act, Show.swing.time);
}
