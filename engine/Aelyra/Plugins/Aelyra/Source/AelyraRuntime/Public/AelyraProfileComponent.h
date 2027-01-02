// Ce que le serveur sait d'un personnage et que lui seul doit voir : or, sac, équipement, quêtes, métiers, conversation en cours.
//
// À poser sur le PlayerController : cet acteur n'existe que chez son propriétaire. Les textes ne voyagent pas ; le client les
// relit dans ses propres données à partir des identifiants reçus.
#pragma once
#include "Components/ActorComponent.h"
#include "AelyraTypes.h"
#include "AelyraProfileComponent.generated.h"

class AAelyraBody;
class UAelyraRealmSubsystem;
namespace aelyra { struct Ability; struct Build; struct Hero; struct Stats; struct StoryState; struct StoryWorld; }

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FAelyraProfileSignature);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_FourParams(FAelyraReplySignature, const FString&, Verb, bool, bOk, const FString&, Why, FName, What);

UCLASS(ClassGroup = "Aelyra", meta = (BlueprintSpawnableComponent))
class AELYRARUNTIME_API UAelyraProfileComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UAelyraProfileComponent();

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int64 Gold = 0;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int64 Account = 0;        // or déposé au coffre
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraStack> Bag;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraStack> Vault;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraWorn> Worn;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraRank> Ranks;
	// Chaque école garde son arbre, même posée. Une école absente n'a rien de cousu.
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraTree> Trees;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") FName Class;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") FName Voie;               // Kwang, Yin ou Voyageur
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") FName Lean;               // conviction
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int32 Level = 1;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int32 Points = 0;         // expérience depuis ce niveau
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int32 PointsNext = 0;     // ce que demande le suivant ; 0 au dernier
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FName> Flags;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FName> Done;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraActiveQuest> Active;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FName> Taken;      // butins uniques déjà ramassés
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraRemains> Remains;
	// Baluchons que cette personne peut dénouer : les siens où qu'ils soient, ceux des autres quand elle en est proche.
	UPROPERTY(ReplicatedUsing = OnRep_Bundles, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraBundle> Bundles;
	// Heure où cède le nœud que ses mains défont. Zéro : elles sont libres.
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") float KnotUntil = 0;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") FAelyraRisk Risk;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") int32 Week = 0;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraOutcome> Outcomes;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraTrade> Trades;
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "Aelyra") FAelyraWork Work;         // ouvrage laissé sur l'établi
	// Ouvrages soignés que l'on peut encore commencer aujourd'hui. Remonte à minuit, sans que rien d'autre n'ait changé.
	UPROPERTY(ReplicatedUsing = OnRep_Revision, BlueprintReadOnly, Category = "Aelyra") int32 WorksLeft = 0;
	UPROPERTY(ReplicatedUsing = OnRep_With, BlueprintReadOnly, Category = "Aelyra") FName With;  // coffre ouvert ou personne en face
	UPROPERTY(ReplicatedUsing = OnRep_Talk, BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraSubject> Subjects;
	// Change à chaque modification de ce qui précède, `With` et `Subjects` exceptés.
	UPROPERTY(ReplicatedUsing = OnRep_Revision, BlueprintReadOnly, Category = "Aelyra") int32 Revision = 0;

	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraProfileSignature OnChanged;
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraProfileSignature OnTalk;     // conversation ou coffre, ouvert ou fermé
	UPROPERTY(BlueprintAssignable, Category = "Aelyra") FAelyraReplySignature OnReply;

	// Demande nommée au serveur : « use », « accept », « answer », « deposit », « withdraw », « equip », « unequip », « voie », « rank »,
	// « mutate », « respec », « weave » (école, arbre entier), « rise », « close », et à l'atelier « craft.make », « forge.undo », « forge.temper », « work.start », « work.play », « work.finish ».
	// La réponse arrive par OnReply, le nouvel état par OnChanged.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Request(const FString& Verb, const TArray<FString>& Args);

	// Entrer avec le héros, la voie et le nom choisis. Réponse par OnReply, verbe « enter » ; en cas de refus, `What` en dit le code :
	// « class », « voie », « look », « short », « long », « letters », « reserved », « taken », « slow », « busy », « closed ».
	// Un personnage que la zone connaît déjà revient tel qu'il était, quoi qu'on demande.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") void Enter(FName Founder, FName ChosenVoie, const FString& Name, const TArray<uint8>& Look);
	// Vrai tant que le serveur attend ce choix : pas encore de corps. OnChanged prévient quand il change.
	UPROPERTY(ReplicatedUsing = OnRep_Revision, BlueprintReadOnly, Category = "Aelyra") bool bChoosing = false;

	// -- écrans, calculés chez le client
	UFUNCTION(BlueprintCallable, Category = "Aelyra") TArray<FAelyraQuestView> Journal() const;
	UFUNCTION(BlueprintCallable, Category = "Aelyra") TArray<FAelyraTopic> Talk() const;
	UFUNCTION(BlueprintCallable, Category = "Aelyra") TArray<FAelyraAbilityView> AbilityViews() const;
	// L'arbre d'une école, de celle en main si l'on n'en dit aucune. Vide : rien de cousu.
	UFUNCTION(BlueprintPure, Category = "Aelyra") FString Talents(FName School = NAME_None) const;
	// Points gagnés et pas encore posés dans l'arbre de l'école en main. Qui les oublie reste nettement plus faible : à rappeler sur les écrans.
	UFUNCTION(BlueprintPure, Category = "Aelyra") int32 FreeTalents() const;
	// Ce que dirait le serveur de cet arbre, à ce niveau. Vide : il l'accepterait.
	UFUNCTION(BlueprintCallable, Category = "Aelyra") FString RefuseTalents(const FString& Pattern) const;
	// Tout ce dont les règles tirent les chiffres de ce personnage, comme le serveur les tire : école, voie, niveau, équipement, rangs, mutations, arbre.
	aelyra::Build Built() const;
	// La technique telle que ce personnage la lance. Nul s'il ne la connaît pas. Ne pas garder : elle change avec l'équipement.
	const aelyra::Ability* Known(FName Ability) const;
	UFUNCTION(BlueprintPure, Category = "Aelyra") AAelyraBody* GetBody() const;
	aelyra::StoryState State() const;
	aelyra::StoryWorld World() const;

	// Serveur seul : la fiche avec laquelle ce joueur entre en jeu. Le GameMode la remplit.
	UPROPERTY(BlueprintReadWrite, Category = "Aelyra") FAelyraSheet Sheet;

	double NextTry = 0;                                       // pas d'autre essai d'entrée avant cette heure du monde
	void SetChoosing(bool bNow);

	// -- appelé par le moteur de zone, sur le serveur
	void Attach(AAelyraBody* Body);
	void Mirror(const UAelyraRealmSubsystem& Zone);
	void Tell(const FAelyraCue& Cue) { Cues.Add(Cue); }
	void Answer(const FString& Verb, bool bOk, const FString& Why, FName What) { ClientReply(Verb, bOk, Why, What); }

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	uint32 Seen = 0;
	double Glance = 0;                                         // serveur : prochain coup d'œil aux baluchons et au danger d'ici
	TMap<uint32, TWeakObjectPtr<AActor>> Tied;                // là où il y a un écran : le baluchon que l'on voit, pour chacun
	TArray<FAelyraCue> Cues;
	mutable TSharedPtr<aelyra::Stats> Skills;                 // techniques chiffrées avec rangs et équipement
	mutable int32 SkillsRevision = -1;

	bool Figure() const;                                      // recalcule `Skills` si le personnage a changé
	bool IsLocal() const;
	UFUNCTION(Server, Reliable, WithValidation) void ServerRequest(const FString& Verb, const TArray<FString>& Args);
	UFUNCTION(Server, Reliable, WithValidation) void ServerEnter(const FString& Founder, const FString& ChosenVoie, const FString& Name, const TArray<uint8>& Look);
	UFUNCTION(Client, Reliable) void ClientReply(const FString& Verb, bool bOk, const FString& Why, FName What);
	UFUNCTION(Client, Reliable) void ClientCues(const TArray<FAelyraCue>& Batch);
	void Survey(const UAelyraRealmSubsystem& Zone, const aelyra::Hero& Hero);
	UFUNCTION() void OnRep_Bundles();
	UFUNCTION() void OnRep_Revision();
	UFUNCTION() void OnRep_With(FName Before);
	UFUNCTION() void OnRep_Talk();
};
