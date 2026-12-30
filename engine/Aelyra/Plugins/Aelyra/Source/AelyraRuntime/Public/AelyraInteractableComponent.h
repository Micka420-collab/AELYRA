// Rend un acteur utilisable : personne, coffre, porte, butin, indice ou lieu de quête. À poser sur n'importe quel acteur d'une carte.
//
// Le composant décrit l'objet au serveur et dit à l'acteur dans quel état il est. L'acteur, lui, ne s'occupe que de l'image :
// lire IsOpen() quand OnState part.
#pragma once
#include "Components/ActorComponent.h"
#include "AelyraTypes.h"
#include "AelyraInteractableComponent.generated.h"

class AAelyraBody;
namespace aelyra { struct Fixture; }

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FAelyraStateSignature);

UCLASS(ClassGroup = "Aelyra", meta = (BlueprintSpawnableComponent))
class AELYRARUNTIME_API UAelyraInteractableComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UAelyraInteractableComponent();

	// Nom unique et stable dans la zone : minuscules, chiffres, « _ ».
	UPROPERTY(ReplicatedUsing = OnRep_Key, EditAnywhere, BlueprintReadOnly, Category = "Aelyra") FName Key;
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadOnly, Category = "Aelyra") EAelyraKind Kind = EAelyraKind::Clue;
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadOnly, Category = "Aelyra") FName Npc;    // pour une personne : son identifiant
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadOnly, Category = "Aelyra") FName Zone;
	// Étapes que ce lieu fait avancer : « q_first.chest ».
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") TArray<FString> Steps;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraStack> Items;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Aelyra") int64 Gold = 0;
	// En centimètres. Zéro : la portée de ce genre d'objet.
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadOnly, Category = "Aelyra") float Radius = 0;

	UPROPERTY(ReplicatedUsing = OnRep_State, BlueprintReadOnly, Category = "Aelyra") bool bOpen = false;   // porte, pour tous
	UPROPERTY(ReplicatedUsing = OnRep_State, BlueprintReadOnly, Category = "Aelyra") TObjectPtr<AActor> User;  // dernier à s'en être servi
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraStateSignature OnState;

	// Ouvert pour tous, ou ouvert par le joueur de cet écran.
	UFUNCTION(BlueprintPure, Category = "Aelyra") bool IsOpen() const { return bOpen || bHeld; }
	UFUNCTION(BlueprintPure, Category = "Aelyra") FText Title() const;
	// Pieds de l'objet, là où se mesure la portée.
	FVector Place() const;
	float Reach() const;
	const char* Genre() const;  // nom du genre dans les règles

	void Configure(const aelyra::Fixture& From);
	aelyra::Fixture Describe() const;
	void Used(AAelyraBody* By, bool bNowOpen);
	void Hold(bool bNow);

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	bool bHeld = false;
	UFUNCTION() void OnRep_Key();
	UFUNCTION() void OnRep_State();
};
