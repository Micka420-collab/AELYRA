#include "AelyraFocusComponent.h"

#include "AelyraBody.h"
#include "AelyraCombatComponent.h"
#include "AelyraData.h"
#include "AelyraInteractableComponent.h"
#include "AelyraNative.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "GameFramework/PlayerController.h"

using namespace AelyraNative;

UAelyraFocusComponent::UAelyraFocusComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = .1f;
	PrimaryComponentTick.bAllowTickOnDedicatedServer = false;
}

FAelyraFocus UAelyraFocusComponent::Search() const
{
	FAelyraFocus Best;
	const APlayerController* Controller = Cast<APlayerController>(GetOwner());
	const AAelyraBody* Body = Controller ? Cast<AAelyraBody>(Controller->GetPawn()) : nullptr;
	const aelyra::Library* Data = FAelyraData::Get();
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	const UAelyraProfileComponent* Profile = GetOwner()->FindComponentByClass<UAelyraProfileComponent>();
	if (!Body || !Data || !Zone || !Profile || !Body->GetCombat()->bAlive) return Best;
	const FVector Feet = Body->Feet();
	double Low = TNumericLimits<double>::Max();
	// Priorité du genre d'abord, distance ensuite. Ce qui est déjà choisi garde un avantage : l'invite ne clignote pas.
	auto Offer = [&](const FString& Target, const FVector& At, double Radius, const char* Kind, const FText& Name, AActor* Actor)
	{
		const auto Row = Data->rules.kinds.find(Kind);
		const double Distance = FVector::Dist2D(Feet, At);
		if (Row == Data->rules.kinds.end() || Distance > Radius || FMath::Abs(Feet.Z - At.Z) > Data->rules.height * Meter) return;
		const double Score = Row->second.priority * 1.e6 + Distance * (Target == Current.Target ? .8 : 1);
		if (Score >= Low) return;
		Low = Score;
		Best.Target = Target;
		Best.Title = Name;
		Best.Prompt = FText::FromString(ToString(Row->second.prompt));
		Best.Actor = Actor;
	};
	for (const auto& Row : Zone->GetThings())
	{
		const UAelyraInteractableComponent* Thing = Row.Value.Get();
		if (!Thing || Thing->Kind == EAelyraKind::Area || Thing->GetOwner()->IsHidden()) continue;
		if (Thing->Kind == EAelyraKind::Loot && Profile->Taken.Contains(Thing->Key)) continue;
		const aelyra::Fixture Fixture = Thing->Describe();
		Offer(Row.Key.ToString(), Thing->Place(), Thing->Reach(), Fixture.kind.c_str(), Thing->Title(), Thing->GetOwner());
	}
	const auto Rest = Data->rules.kinds.find("remains");
	for (const FAelyraRemains& Left : Profile->Remains)
		Offer(FString::Printf(TEXT("r:%u"), Left.Id), Left.At, Rest == Data->rules.kinds.end() ? 0 : Rest->second.radius * Meter, "remains", FAelyraData::CreatureName(Left.Creature), nullptr);
	return Best;
}

void UAelyraFocusComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* Function)
{
	Super::TickComponent(DeltaTime, TickType, Function);
	const APlayerController* Controller = Cast<APlayerController>(GetOwner());
	if (!Controller || !Controller->IsLocalController()) return SetComponentTickEnabled(false);
	const FAelyraFocus Fresh = Search();
	const bool bNew = Fresh.Target != Current.Target;
	Current = Fresh;
	if (bNew) OnFocus.Broadcast(Current);
}
