// Le bras de la caméra d'un joueur : native/camera décide où est l'œil, le moteur dit ce qu'il y a autour.
//
// Seul le joueur qui regarde paie ce calcul. Le serveur garde la place d'origine, derrière l'épaule, sans chercher les murs : elle ne sert
// qu'à savoir quoi lui envoyer. Recul, décalage et taille de la bille restent ceux du composant d'Unreal, réglables dans un Blueprint.
#pragma once
#include "GameFramework/SpringArmComponent.h"
#include "Templates/PimplPtr.h"
#include "AelyraCameraArm.generated.h"

struct FAelyraCameraBody;

UCLASS(ClassGroup = Aelyra, meta = (BlueprintSpawnableComponent))
class AELYRARUNTIME_API UAelyraCameraArm : public USpringArmComponent
{
	GENERATED_BODY()
public:
	UAelyraCameraArm();

	// Ce qu'un coup fait à l'œil pendant l'image en cours, à redire à chaque image : décalages de l'œil et du point visé en centimètres,
	// roulis en degrés, part du champ de vision qui se resserre. Le réglage « Secousses de la caméra » est à l'affaire de qui appelle.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Shake(const FVector& Eye, const FVector& Aim, float Roll, float Narrow);
	void SetEyes(bool bOn) { bEyes = bOn; }
	void Cut();                                             // après une téléportation décidée par le jeu

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void UpdateDesiredArmLocation(bool bDoTrace, bool bDoLocationLag, bool bDoRotationLag, float DeltaTime) override;

private:
	TPimplPtr<FAelyraCameraBody> Body;
	FVector Push = FVector::ZeroVector, Turn = FVector::ZeroVector;
	float Tilt = 0, Squeeze = 0;
	bool bEyes = false;
};
