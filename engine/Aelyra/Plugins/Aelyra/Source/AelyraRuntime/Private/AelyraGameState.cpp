#include "AelyraGameState.h"

#include "AelyraSettings.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "Misc/DateTime.h"
#include "Net/Core/PushModel/PushModel.h"
#include "Net/UnrealNetwork.h"

namespace
{
	constexpr double Metre = 100;  // centimètres d'Unreal
	// En dessous, on laisse courir : corriger sans cesse ferait trembler le ciel et la musique pour un écart que personne ne voit.
	constexpr double Lag = .25;

	double Utc()
	{
		static const int64 Epoch = FDateTime(1970, 1, 1).GetTicks();
		return double(FDateTime::UtcNow().GetTicks() - Epoch) / double(ETimespan::TicksPerSecond);
	}
}

void AAelyraGameState::PostInitializeComponents()
{
	Chart = FName(UWorld::RemovePIEPrefix(GetWorld()->GetMapName()));
	Super::PostInitializeComponents();
}

const FAelyraMap* AAelyraGameState::Map() const { return GetDefault<UAelyraSettings>()->Maps.Find(Chart); }

void AAelyraGameState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	FDoRepLifetimeParams All;
	All.bIsPushBased = true;
	DOREPLIFETIME_WITH_PARAMS_FAST(AAelyraGameState, Began, All);
}

const AAelyraGameState* AAelyraGameState::Get(const UObject* Context)
{
	const UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	return World ? World->GetGameState<AAelyraGameState>() : nullptr;
}

// Unreal borne la durée d'une image : après un long chargement, le temps de son monde a pris du retard sur l'heure vraie, et ce retard
// ne se rattrape jamais. On le rend ici, toujours vers l'avant : une heure qui recule rejouerait une nuit ou un délai déjà passés.
void AAelyraGameState::UpdateServerTimeSeconds()
{
	Super::UpdateServerTimeSeconds();
	const UWorld* World = GetWorld();
	if (!World || !HasAuthority()) return;
	const double Now = Utc() - World->GetTimeSeconds();
	if (Began > 0 && Now < Began + Lag) return;
	Began = Now;
	MARK_PROPERTY_DIRTY_FROM_NAME(AAelyraGameState, Began, this);
}

double AAelyraGameState::ServerUtc() const { return Began > 0 ? Began + GetServerWorldTimeSeconds() : 0; }

FVector AAelyraGameState::ToWorld(const FVector& Point) const
{
	const FAelyraMap* Here = Map();
	return Here ? Here->Origin + FRotator(0, Here->Yaw, 0).RotateVector(Point / Metre) : Point / Metre;
}

FVector AAelyraGameState::FromWorld(const FVector& Metres) const
{
	const FAelyraMap* Here = Map();
	return Here ? FRotator(0, Here->Yaw, 0).UnrotateVector(Metres - Here->Origin) * Metre : Metres * Metre;
}

FName AAelyraGameState::ZoneAt(const FVector& Point) const
{
	const FAelyraMap* Here = Map();
	return Here ? Here->Zone : NAME_None;
}
