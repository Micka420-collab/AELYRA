// La voix, côté serveur de zone : où sont ceux qui l'ont ouverte, et combien de murs les séparent.
//
// Quatre fois par seconde, la zone le dit au relais vocal, qui choisit seul qui entend qui. Elle ne sait ni qui parle, ni ce qui se
// dit. Un client a aussi ce sous-système, vide. Voir docs/production/VOIX.md.
#pragma once
#include "Components/ActorComponent.h"
#include "Subsystems/WorldSubsystem.h"
#include "Templates/PimplPtr.h"
#include <array>
#include <string>
#include "AelyraVoicePost.generated.h"

struct FAelyraVoicePostLine;

// Sur un corps : le nom public de la personne, « c:… », pour que chaque jeu sache de quel côté vient sa voix.
UCLASS(NotBlueprintable)
class AELYRARUNTIME_API UAelyraVoiceName : public UActorComponent
{
	GENERATED_BODY()
public:
	UAelyraVoiceName();
	void Set(const FString& Name);
	const FString& Get() const { return Who; }
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
	UPROPERTY(ReplicatedUsing = OnRep_Who) FString Who;
	UFUNCTION() void OnRep_Who();
};

UCLASS()
class AELYRARUNTIME_API UAelyraVoicePost : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UAelyraVoicePost* Get(const UObject* Context);

	// -- le lien avec le Royaume (native/net/zone_link.h) : sa place `voice()`, et chaque personne. La même place, redite, ne change rien
	void Open(uint32 Seat, const std::array<uint8, 32>& Secret, const std::string& Address, uint16 Port);
	void Close();
	// À redire quand l'époque ou `ties.voice` de cette personne change. Un corps n'a qu'une époque ; `bVoice` faux : il n'en a plus ici.
	void Follow(AActor* Body, const FString& Who, uint64 Epoch, bool bVoice);

	// Murs entre deux têtes, quatre au plus : au-delà, aucune voix ne passe. Un poteau ou un tronc n'est pas un mur, le son en fait le
	// tour. `Budget` perd un à chaque rayon.
	int32 Walls(const AActor& One, const AActor& Other, int32& Budget) const;

	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	TPimplPtr<FAelyraVoicePostLine> Line;
	TMap<uint64, TWeakObjectPtr<AActor>> People;   // par époque

	void Tell(uint64 Now);
	void Count();
};
