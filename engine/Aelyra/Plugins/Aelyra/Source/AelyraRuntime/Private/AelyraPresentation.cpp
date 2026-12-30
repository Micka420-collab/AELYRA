#include "AelyraPresentation.h"

#include "AelyraRealmSubsystem.h"
#include "AelyraTypes.h"
#include "Animation/AnimMontage.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"

const FAelyraLook* UAelyraPresentation::Find(FName Kind, FName What) const
{
	if (!What.IsNone())
		if (const FAelyraLook* Exact = Looks.Find(FName(*(Kind.ToString() + TEXT(".") + What.ToString())))) return Exact;
	return Looks.Find(Kind);
}

void UAelyraPresentation::Play(ACharacter* Body, const FAelyraCue& Cue) const
{
	const FAelyraLook* Look = Find(Cue.Kind, Cue.What);
	if (!Look || !Body || Body->GetNetMode() == NM_DedicatedServer) return;
	TArray<FSoftObjectPath> Paths;
	for (const FSoftObjectPath& Path : {Look->Montage.ToSoftObjectPath(), Look->Effect.ToSoftObjectPath(), Look->Sound.ToSoftObjectPath()})
		if (!Path.IsNull()) Paths.Add(Path);
	if (Paths.IsEmpty()) return;
	auto Start = [Body = TWeakObjectPtr<ACharacter>(Body), Chosen = *Look, At = FVector(Cue.At)]
	{
		ACharacter* Who = Body.Get();
		if (!Who) return;
		if (UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(Who))
			for (UObject* Asset : {static_cast<UObject*>(Chosen.Montage.Get()), static_cast<UObject*>(Chosen.Effect.Get()), static_cast<UObject*>(Chosen.Sound.Get())}) Zone->Keep(Asset);
		if (UAnimMontage* Montage = Chosen.Montage.Get()) Who->PlayAnimMontage(Montage);
		// Un sort posé se montre là où il tombe ; tout le reste, sur le corps.
		const bool bPlaced = !At.IsZero();
		UNiagaraSystem* Effect = Chosen.Effect.Get();
		if (Effect && bPlaced) UNiagaraFunctionLibrary::SpawnSystemAtLocation(Who, Effect, At);
		else if (Effect) UNiagaraFunctionLibrary::SpawnSystemAttached(Effect, Who->GetMesh(), Chosen.Socket, FVector::ZeroVector, FRotator::ZeroRotator, EAttachLocation::SnapToTarget, true);
		if (USoundBase* Sound = Chosen.Sound.Get()) UGameplayStatics::PlaySoundAtLocation(Who, Sound, bPlaced ? At : Who->GetActorLocation());
	};
	UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths), FStreamableDelegate::CreateLambda(MoveTemp(Start)));
}
