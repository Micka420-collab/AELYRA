// Point d'accroche des animations, effets et sons. Le jeu tourne sans : une entrée absente ne montre rien.
//
// Une entrée se cherche du plus précis au plus général : « damage.fire », puis « damage » ; « ability.ab_axe_1 », puis « ability ».
// Les genres sont ceux de FAelyraCue. Rien ici ne décide d'un dégât ni d'une durée.
#pragma once
#include "Engine/DataAsset.h"
#include "AelyraPresentation.generated.h"

class UAnimMontage;
class UNiagaraSystem;
class USoundBase;
struct FAelyraCue;

USTRUCT(BlueprintType)
struct FAelyraLook
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") TSoftObjectPtr<UAnimMontage> Montage;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") TSoftObjectPtr<UNiagaraSystem> Effect;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") FName Socket;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") TSoftObjectPtr<USoundBase> Sound;
};

UCLASS(BlueprintType)
class AELYRARUNTIME_API UAelyraPresentation : public UPrimaryDataAsset
{
	GENERATED_BODY()
public:
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") TMap<FName, FAelyraLook> Looks;

	const FAelyraLook* Find(FName Kind, FName What) const;
	// Joue l'entrée qui convient sur ce corps. Charge les ressources en arrière-plan la première fois ; la zone les garde ensuite.
	void Play(ACharacter* Body, const FAelyraCue& Cue) const;
};
