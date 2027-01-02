// Le moteur de zone branché sur un monde Unreal. N'existe que là où le monde fait autorité.
//
// À chaque image : relever où sont les corps, avancer les règles par pas de 50 ms, recopier le résultat vers les acteurs. Un
// client a aussi ce sous-système, vide : il n'y garde que la liste des objets avec lesquels on interagit.
#pragma once
#include "Subsystems/WorldSubsystem.h"
#include "Templates/PimplPtr.h"
#include "AelyraTypes.h"
#include "AelyraRealmSubsystem.generated.h"

class AAelyraBody;
class AAelyraCharacter;
class UAelyraInteractableComponent;
class UAelyraPresentation;
class UAelyraProfileComponent;
namespace aelyra { class Library; class Realm; struct Note; struct Spot; }

struct FAelyraReply
{
	bool bOk = false;
	FString Why;
	FName What;
};

UCLASS()
class AELYRARUNTIME_API UAelyraRealmSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	static UAelyraRealmSubsystem* Get(const UObject* Context);

	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

	// -- serveur : joueurs
	// Vrai si la zone n'est pas encore ouverte : elle appellera ce personnage dès qu'elle le sera.
	bool Expect(AAelyraCharacter* Body);
	// Un même personnage n'a qu'un corps : s'il est encore là, resté d'une connexion perdue, l'ancien sort d'abord.
	bool Join(AAelyraBody* Body, const FAelyraSheet& Sheet, UAelyraProfileComponent* Profile, FString& Why);
	void Leave(AAelyraBody* Body);
	// La personne aux commandes s'en va. Vrai si son corps reste, sans personne : en plein combat, couper sa connexion n'est pas une
	// fuite. `bBack` : une connexion plus récente la remplace, et reprendra ce corps dans l'instant.
	bool Abandon(AAelyraCharacter* Body, bool bBack);
	bool IsAbandoned(const AAelyraBody* Body) const;
	// Le corps que ce personnage a laissé et qui l'attend encore ; il le retrouve où il est, dans l'état où il est.
	AAelyraCharacter* Awaiting(const FString& Key) const;
	bool Reclaim(AAelyraCharacter* Body, UAelyraProfileComponent* Profile);
	// Tombé hors du monde : ramène le corps au refuge, sans rien lui prendre. Faux s'il n'est pas dans la zone.
	bool Rescue(AAelyraBody* Body);
	bool UseAbility(AAelyraBody* Body, FName Ability, AAelyraBody* Target, const FVector* Point, FString& Why);
	bool Dodge(AAelyraBody* Body, const FVector& Direction);
	// La fiole ou le remède de la ceinture. Le choix se fait par une demande : « belt », flask ou remedy, puis l'objet.
	bool Drink(AAelyraBody* Body, bool bRemedy, FString& Why);
	FAelyraReply Request(AAelyraBody* Body, const FString& Verb, const TArray<FString>& Args);
	// Fait constaté par un autre système du serveur : donjon terminé, escorte arrivée. Franchit l'étape si elle est en cours.
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "Aelyra") bool Witness(AAelyraBody* Body, FName Quest, FName Step);

	// Nouveau niveau, décidé par le serveur. Ne redescend jamais ; en plein geste, les valeurs changent dès sa fin.
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "Aelyra") bool Raise(AAelyraBody* Body, int32 Level);

	// -- serveur : lieux. Une carte pose ses propres objets par UAelyraInteractableComponent, et ses camps ici.
	bool Settle(FName Place, FString& Why);
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "Aelyra") bool AddCamp(FName Key, FName Creature, FName Zone, FVector Center, float Radius, int32 Count, float Respawn = 0);
	UPROPERTY(BlueprintReadWrite, Category = "Aelyra") FVector Shrine = FVector::ZeroVector;  // pieds, où l'on se relève

	// -- partout : objets avec lesquels on interagit
	void Register(UAelyraInteractableComponent* Thing);
	void Unregister(UAelyraInteractableComponent* Thing);
	const TMap<FName, TWeakObjectPtr<UAelyraInteractableComponent>>& GetThings() const { return Things; }
	UAelyraInteractableComponent* FindThing(FName Key) const;

	// Même étage et rien entre les deux, selon la règle du serveur. Points au sol ; un client s'en sert pour ne pas demander en vain.
	// Un tir monte sur un rempart : à moins de `Shot` centimètres en ligne droite, l'étage ne compte plus.
	bool Reaches(const FVector& From, const FVector& To, double Shot = 0) const;

	// -- là où il y a un écran : ce qui se joue pour chaque fait. Gardé en mémoire, sinon tout se rechargerait à chaque coup.
	const UAelyraPresentation* GetLooks() const { return Looks; }
	void Keep(UObject* Asset) { if (Asset) Loaded.Add(Asset); }

	const aelyra::Realm* GetRealm() const { return Realm.Get(); }
	AAelyraBody* Find(uint32 Id) const;
	const TMap<uint32, TWeakObjectPtr<AAelyraBody>>& GetBodies() const { return Bodies; }
	float WorldTime(double RealmTime) const { return float(RealmTime + Offset); }
	double LastStepMs = 0;

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	void Open(UWorld& InWorld);
	TSharedPtr<const aelyra::Library> Library;
	TPimplPtr<aelyra::Realm> Realm;
	TArray<TWeakObjectPtr<AAelyraCharacter>> Early;  // pris en main avant l'ouverture de la zone
	TMap<uint32, TWeakObjectPtr<AAelyraBody>> Bodies;
	TMap<uint32, TWeakObjectPtr<UAelyraProfileComponent>> Profiles;
	TSet<uint32> Abandoned;                          // corps que leur joueur a quittés en plein combat
	TMap<FName, TWeakObjectPtr<UAelyraInteractableComponent>> Things;
	double Offset = 0, Accumulator = 0;
	UPROPERTY(Transient) TObjectPtr<UAelyraPresentation> Looks;
	UPROPERTY(Transient) TSet<TObjectPtr<UObject>> Loaded;

	void Push();
	void Play();
	void Mirror();
	void Retire();
	void Show(const aelyra::Note& Note);
	AAelyraBody* Embody(uint32 Id);
	bool Sees(const aelyra::Spot& From, const FVector& To, const AActor* Ignored) const;
	aelyra::Spot Ground(const aelyra::Spot& Near) const;
	double Floor(const aelyra::Spot& Under) const;
	void Teleport(AAelyraBody* Body, const FVector& Feet);
};
