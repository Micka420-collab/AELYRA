// Ce que les animations ont besoin de savoir, et les gestes posés sur le squelette.
//
// Seule, cette classe anime un corps fait comme Manny : marche, garde, gestes des techniques, esquives, sauts, coups reçus, pieds sur
// le sol. Un Blueprint d'animation qui en dérive garde son graphe : gestes, garde, poids et pieds se posent par-dessus.
#pragma once
#include "Animation/AnimInstance.h"
#include "AelyraTypes.h"
#include "AelyraAnimInstance.generated.h"

class AAelyraBody;
namespace aelyra { namespace gesture { struct Show; } }

UCLASS()
class AELYRARUNTIME_API UAelyraAnimInstance : public UAnimInstance
{
	GENERATED_BODY()
public:
	// -- état du corps, pour un graphe
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector Velocity = FVector::ZeroVector;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Speed = 0;       // au sol, cm/s
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Direction = 0;   // degrés entre le corps et sa marche
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bMoving = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bSprinting = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bFalling = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bLunging = false;  // esquive, charge ou bond
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bFighting = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bAlive = true;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bStunned = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bGuarding = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Casting;          // technique qui se prépare
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Kind;             // classe, donc arme, ou créature
	// -- ce que le corps montre
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Showing;          // fiche de geste en cours, vide sinon
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float ShowingTime = 0;  // sa seconde
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float HipYaw = 0;       // degrés dont le bassin se tourne vers la marche
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bBackward = false; // jouer la marche à l'envers
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bRightDown = true; // ce pied porte : un pas s'entend quand il se pose
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bLeftDown = true;

	// -- réglages
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") bool bGestures = true;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") bool bFeet = true;              // les pieds cherchent le sol
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") FName Weapon;                   // « epee », « hache »… ; vide, celle de sa classe
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Aelyra") FName WeaponBone = TEXT("ik_hand_gun");  // porte l'arme : Z vers la pointe, X vers le tranchant
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra", meta = (Units = "cm")) float FeetRange = 3500;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") bool bWalls = true;             // ni les mains ni l'arme n'entrent dans les murs
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra", meta = (Units = "cm")) float WallRange = 2000;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") bool bGaze = true;              // la tête suit la cible
	// Qui regarder : une scène, un dialogue. Vide, son propre joueur regarde ce qu'il désigne, et les autres celui que visait leur dernier geste.
	UPROPERTY(BlueprintReadWrite, Transient, Category = "Aelyra") TWeakObjectPtr<AActor> Attention;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra", meta = (Units = "s")) float ImpactStop = .05f;  // arrêt du geste sur ce qu'il touche

	// Le corps vient de recevoir un coup, dans ce sens, d'une force de 0 à 1. `bHeavy` : il en perd son geste.
	void Hit(const FVector& Way, float Force, bool bHeavy);
	void Parry() { bParry = true; }
	// Le corps entier tel qu'il vient d'être montré, dans son repère. Du fil de jeu, hors du calcul des animations.
	const aelyra::gesture::Show& GetShow() const;

	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	struct FBlow { FVector Way; float Force; bool bHeavy; };
	TArray<FBlow, TInlineAllocator<2>> Blows;
	bool bParry = false;
};
