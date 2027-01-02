// Une bête modelée : son maillage, ses animations, et ce qui n'apparaît que le temps d'un coup.
//
// Le script d'import d'un monstre remplit une ressource UAelyraBeast, et Paramètres du projet > Jeu > AELYRA la donne à la créature
// (« Beasts »). Le reste vient du serveur : chaque attaque touche à l'instant où la règle frappe, même pressée ou ralentie.
#pragma once
#include "Animation/AnimInstance.h"
#include "Engine/DataAsset.h"
#include "AelyraBeast.generated.h"

class AAelyraBody;
class UAnimSequence;
class USkeletalMesh;
namespace aelyra { namespace gesture { struct Prowling; } }

// L'animation d'une attaque : sur place, sans avancer la racine. Quand la règle fait bondir la bête, c'est le jeu qui la déplace.
USTRUCT(BlueprintType)
struct FAelyraSwing
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TObjectPtr<UAnimSequence> Sequence;
	// Seconde de l'animation où le coup touche. Zéro : la durée de préparation écrite dans creature_combat.json.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra", meta = (Units = "s", ClampMin = 0)) float Strike = 0;
};

// Un maillage à part, avec son propre squelette : une chaîne lancée, des bras de fer. Il suit la racine de la bête, joue son animation à
// la même seconde qu'elle, et ne touche rien : la portée du coup reste celle de la règle.
USTRUCT(BlueprintType)
struct FAelyraBeastPart
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TObjectPtr<USkeletalMesh> Mesh;
	// Courbe de l'animation de la bête (« Montre_Chaine ») : il se montre tant qu'elle dépasse 0,5. Vide : pendant toute l'attaque.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") FName Curve;
	// Par attaque (« ca_… »). Une attaque absente ne le montre pas.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TMap<FName, TObjectPtr<UAnimSequence>> Attacks;
};

UCLASS(BlueprintType)
class AELYRARUNTIME_API UAelyraBeast : public UDataAsset
{
	GENERATED_BODY()
public:
	// X devant, Y à droite, Z en haut, l'origine au sol sous la bête.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TObjectPtr<USkeletalMesh> Mesh;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TObjectPtr<UAnimSequence> Idle;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TObjectPtr<UAnimSequence> Walk;
	// Vitesse à laquelle la marche a été faite. Juste, aucune patte ne glisse à aucune allure.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra", meta = (Units = "cm/s", ClampMin = 0)) float WalkSpeed = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TObjectPtr<UAnimSequence> Run;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra", meta = (Units = "cm/s", ClampMin = 0)) float RunSpeed = 0;
	// De son milieu à ses pattes : devant, et de côté. Zéro : le rayon de sa capsule.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra", meta = (Units = "cm", ClampMin = 0)) FVector2D Paws = FVector2D::ZeroVector;
	// Part de la pente que prend son corps. Un pour ce qui marche sur plusieurs pattes ; près de zéro pour ce qui se tient debout.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra", meta = (ClampMin = 0, ClampMax = 1)) float Tilt = 1;
	// Sursaut, ajouté par-dessus le reste. Additif ou non : dans le second cas, sa première image sert de référence.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TObjectPtr<UAnimSequence> Hit;
	// La dernière image se garde. Sans elle, le corps tombe selon son poids, s'il a des volumes physiques.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TObjectPtr<UAnimSequence> Death;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TMap<FName, FAelyraSwing> Attacks;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TArray<FAelyraBeastPart> Parts;
};

// Joue une UAelyraBeast, ou l'un de ses maillages à part. AAelyraBody la pose tout seul.
UCLASS()
class AELYRARUNTIME_API UAelyraBeastAnim : public UAnimInstance
{
	GENERATED_BODY()
public:
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Showing;          // attaque montrée, vide sinon
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float ShowingTime = 0;  // sa seconde dans l'animation

	// Maillage à part que cette animation fait bouger ; aucun : la bête elle-même.
	int32 Part = INDEX_NONE;

	// La bête vient de recevoir un coup, d'une force de 0 à 1. `bHeavy` : elle en perd son geste.
	void Hit(float Force, bool bHeavy);
	const aelyra::gesture::Prowling& GetShow() const;

	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
	virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy) override;

private:
	// Ce que le calcul lit hors du fil de jeu doit rester en mémoire.
	UPROPERTY(Transient) TObjectPtr<const UAelyraBeast> Beast;
	FTransform Footing;                      // ce que la pente fait à tout son corps, autour de son milieu, au sol
	double Yaw = 0;
	bool bTurned = false;

	FTransform Settle(const AAelyraBody& Body, float DeltaSeconds);
};
