// Ce qu'il y a à faire devant soi. Tourne chez le joueur, dix fois par seconde ; le serveur revérifie portée et obstacles.
#pragma once
#include "Components/ActorComponent.h"
#include "AelyraTypes.h"
#include "AelyraFocusComponent.generated.h"

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FAelyraFocusSignature, const FAelyraFocus&, Focus);

UCLASS(ClassGroup = "Aelyra", meta = (BlueprintSpawnableComponent))
class AELYRARUNTIME_API UAelyraFocusComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UAelyraFocusComponent();

	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FAelyraFocus Current;
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraFocusSignature OnFocus;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* Function) override;
	FAelyraFocus Search() const;
};
