// Types montrés à Blueprint et envoyés sur le réseau. Aucune règle ici : tout vient du moteur de zone.
#pragma once
#include "CoreMinimal.h"
#include "Engine/NetSerialization.h"
#include "AelyraTypes.generated.h"

AELYRARUNTIME_API DECLARE_LOG_CATEGORY_EXTERN(LogAelyra, Log, All);

// Même ordre que aelyra::St, vérifié à la compilation.
UENUM(BlueprintType)
enum class EAelyraStatus : uint8
{
	Slow, Root, Stun, Bleed, Rot, Burn, Weaken, Vulnerable, Fracture, Guard, Invulnerable, Airborne, Haste, Speed, Regen, Taunt, Lifesteal, Empower, None
};

// Les temps d'un geste, dans l'ordre où ils se montrent. Même ordre que aelyra::Beat, vérifié à la compilation.
UENUM(BlueprintType)
enum class EAelyraBeat : uint8
{
	None, Ready, Strike, Done, Broken
};

// Ce qu'une technique couvre. Même ordre que aelyra::Shape, vérifié à la compilation.
UENUM(BlueprintType)
enum class EAelyraShape : uint8
{
	Target, Self, Ally, Everyone, Cone, Line, Circle, Around, AlliesAround, CircleEach
};

UENUM(BlueprintType)
enum class EAelyraKind : uint8
{
	Npc, Chest, Door, Loot, Clue, Area, Bench, Remains
};

USTRUCT(BlueprintType)
struct FAelyraStatusRow
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraStatus Kind = EAelyraStatus::None;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Until = 0;  // heure du serveur

	bool operator==(const FAelyraStatusRow& O) const { return Kind == O.Kind && FMath::IsNearlyEqual(Until, O.Until, .02f); }
};

// Geste en cours, pour la barre d'incantation et l'annonce des coups de créature.
USTRUCT(BlueprintType)
struct FAelyraCast
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Ability;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Start = 0;  // heure du serveur
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float End = 0;
	// Où le coup tombera, au sol : de quoi le dessiner avant qu'il ne parte, et sortir du cercle.
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TArray<FVector_NetQuantize10> Marks;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Radius = 0;  // cm
	// Direction du coup au sol, longueur 1. Figée au début du geste : le corps peut tourner, pas la zone frappée.
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector_NetQuantizeNormal Way = FVector_NetQuantizeNormal(ForceInitToZero);

	bool operator==(const FAelyraCast& O) const { return Ability == O.Ability && FMath::IsNearlyEqual(End, O.End, .02f) && Marks == O.Marks && Way == O.Way; }
};

// Le geste d'un corps, de la préparation au retour en garde : de quoi animer un coup sans rien deviner. Heures du serveur, en cm.
USTRUCT(BlueprintType)
struct FAelyraGesture
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Serial = 0;             // change à chaque geste ; 0 : deviné, ou aucun
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraBeat Beat = EAelyraBeat::None;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Ability;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Mutation;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") uint8 Rank = 1;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Start = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Strike = 0;             // le coup part ; prévu tant que Beat vaut Ready
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float End = 0;                // retour en garde fini
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector_NetQuantizeNormal Way = FVector_NetQuantizeNormal(ForceInitToZero);  // direction du coup au sol, figée au départ
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TObjectPtr<AActor> Goal;      // qui est visé ; nul si personne, ou si ce corps n'existe pas ici
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector_NetQuantize10 At = FVector_NetQuantize10(ForceInitToZero);  // point du sol frappé, si bPlaced
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bPlaced = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bTurned = false;         // vise quelqu'un ou quelque part : le corps se tourne vers Way
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bChained = false;        // forme enchaînée
	UPROPERTY() bool bAfter = false;                                                // le geste d'avant avait frappé
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") uint8 Touched = 0;            // combien le coup en a touché, connu dès Strike
	// Ce qu'il couvre, mutation et enchaînement compris.
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraShape Shape = EAelyraShape::Target;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Range = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Radius = 0;             // de la forme, ou du sol qu'il pose s'il est plus large
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Width = 0;              // ligne
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float HalfAngle = 0;          // cône, en degrés
	// Notre propre corps se prépare avant la réponse du serveur. Ne voyage pas.
	UPROPERTY(NotReplicated, BlueprintReadOnly, Category = "Aelyra") bool bPredicted = false;

	bool operator==(const FAelyraGesture& O) const
	{
		return Serial == O.Serial && Beat == O.Beat && Ability == O.Ability && Goal == O.Goal && Touched == O.Touched && At == O.At && bPredicted == O.bPredicted
			&& FMath::IsNearlyEqual(Strike, O.Strike, .02f) && FMath::IsNearlyEqual(End, O.End, .02f);
	}
};

// Sol qui agit : brûlure, soin, ralentissement. Tenu par le corps qui l'a posé ; qui arrive en cours de route le reçoit aussi.
USTRUCT(BlueprintType)
struct FAelyraGround
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector_NetQuantize10 At = FVector_NetQuantize10(ForceInitToZero);  // sans objet si bFollows
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Radius = 0;  // cm
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Until = 0;   // heure du serveur
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Affinity;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bFollows = false;  // reste autour de son auteur
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bHeals = false;

	bool operator==(const FAelyraGround& O) const { return At == O.At && FMath::IsNearlyEqual(Until, O.Until, .02f) && Radius == O.Radius && Affinity == O.Affinity && bFollows == O.bFollows && bHeals == O.bHeals; }
};

USTRUCT(BlueprintType)
struct FAelyraCooldown
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Ability;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Until = 0;  // heure du serveur

	bool operator==(const FAelyraCooldown& O) const { return Ability == O.Ability && FMath::IsNearlyEqual(Until, O.Until, .02f); }
};

// Ce qui se boit d'une touche. Une fiole et un remède par combat, puis la recharge ; la garde, elle, se boit au calme et dure.
USTRUCT(BlueprintType)
struct FAelyraBelt
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Flask;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Remedy;                 // vide : aucun
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Flasks = 0;             // combien il en reste dans le sac
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Remedies = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bFlask = false;          // faux : déjà bue pendant ce combat, ou plus aucune
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bRemedy = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float FlaskReady = 0;         // heure du serveur ; 0 : pas de recharge en cours
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float RemedyReady = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Ward;                   // affinité adoucie ; vide : aucune garde
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float WardUntil = 0;

	bool operator==(const FAelyraBelt& O) const
	{
		return Flask == O.Flask && Remedy == O.Remedy && Flasks == O.Flasks && Remedies == O.Remedies && bFlask == O.bFlask && bRemedy == O.bRemedy && Ward == O.Ward
			&& FMath::IsNearlyEqual(FlaskReady, O.FlaskReady, .02f) && FMath::IsNearlyEqual(RemedyReady, O.RemedyReady, .02f) && FMath::IsNearlyEqual(WardUntil, O.WardUntil, .02f);
	}
};

// Fait à montrer. Genres : damage, heal, cast, aim, ability, death, dodge, guard, evade, interrupt, stagger, accord, lunge...
USTRUCT(BlueprintType)
struct FAelyraCue
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Kind;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName What;       // technique, affinité ou état
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TObjectPtr<AActor> Source;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Amount = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Absorbed = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bFlag = false;  // coup critique, garde parfaite ou enchaînement
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector_NetQuantize10 At = FVector_NetQuantize10(ForceInitToZero);  // « aim » seulement : point du sol visé
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector_NetQuantizeNormal Way = FVector_NetQuantizeNormal(ForceInitToZero);  // « cast » et « ability » : direction du coup
};

USTRUCT(BlueprintType)
struct FAelyraStack
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Item;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int64 Count = 0;

	bool operator==(const FAelyraStack& O) const { return Item == O.Item && Count == O.Count; }
};

USTRUCT(BlueprintType)
struct FAelyraWorn
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Slot;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Item;

	bool operator==(const FAelyraWorn& O) const { return Slot == O.Slot && Item == O.Item; }
};

USTRUCT(BlueprintType)
struct FAelyraRank
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Ability;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Rank = 1;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Mutation;

	bool operator==(const FAelyraRank& O) const { return Ability == O.Ability && Rank == O.Rank && Mutation == O.Mutation; }
};

// L'arbre de compétences cousu pour une école : un chiffre par point, dans l'ordre de `nodes` dans talents.json, sans les zéros de la fin.
USTRUCT(BlueprintType)
struct FAelyraTree
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName School;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FString Pattern;

	bool operator==(const FAelyraTree& O) const { return School == O.School && Pattern == O.Pattern; }
};

USTRUCT(BlueprintType)
struct FAelyraActiveQuest
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Quest;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Step;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Count = 0;

	bool operator==(const FAelyraActiveQuest& O) const { return Quest == O.Quest && Step == O.Step && Count == O.Count; }
};

// Un métier d'artisan, et ce que cette main en a déjà fait.
USTRUCT(BlueprintType)
struct FAelyraTrade
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Trade;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Level = 1;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int64 Made = 0;     // recettes réussies
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int64 Masters = 0;  // chefs-d'œuvre

	bool operator==(const FAelyraTrade& O) const { return Trade == O.Trade && Level == O.Level && Made == O.Made && Masters == O.Masters; }
};

// Ouvrage soigné laissé sur l'établi. Sans recette, il n'y en a pas.
USTRUCT(BlueprintType)
struct FAelyraWork
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Recipe;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int64 Count = 0;       // fournées
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Need = 0;        // forme qu'il faut pour que l'objet tienne
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Hold = 0;        // gestes qui restent
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Form = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Care = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Mood;            // humeur de la matière, puis celle qui vient
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Next;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Last;            // dernier geste : le refaire aussitôt rend moins
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bSigned = false;  // le geste du métier est déjà fait

	bool operator==(const FAelyraWork& O) const
	{
		return Recipe == O.Recipe && Count == O.Count && Need == O.Need && Hold == O.Hold && Form == O.Form && Care == O.Care
			&& Mood == O.Mood && Next == O.Next && Last == O.Last && bSigned == O.bSigned;
	}
};

// Technique telle que la barre d'action la montre.
USTRUCT(BlueprintType)
struct FAelyraAbilityView
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Id;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Name;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Affinity;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Range = 0;      // cm
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Cast = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Cooldown = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Remaining = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Endurance = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Gauge = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bReady = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bAimed = false;  // se pose au sol
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bAlly = false;   // pour soi ou pour un autre joueur
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bRevives = false; // relève un joueur à terre ; les autres aides ne vont qu'aux joueurs debout
};

USTRUCT(BlueprintType)
struct FAelyraLine
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Speaker;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Text;
};

USTRUCT(BlueprintType)
struct FAelyraChoice
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Id;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Label;
};

// Ce dont on peut parler avec la personne en face, tel que le serveur l'envoie. Le texte se lit dans les données, chez le client.
USTRUCT(BlueprintType)
struct FAelyraSubject
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Quest;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Step;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bCompletes = false;

	bool operator==(const FAelyraSubject& O) const { return Quest == O.Quest && Step == O.Step && bCompletes == O.bCompletes; }
};

// Ce qu'une créature vaincue a laissé pour ce personnage.
USTRUCT(BlueprintType)
struct FAelyraRemains
{
	GENERATED_BODY()
	UPROPERTY() uint32 Id = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector_NetQuantize At = FVector_NetQuantize(ForceInitToZero);
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Creature;

	bool operator==(const FAelyraRemains& O) const { return Id == O.Id; }
};

// Ce qu'une personne tombée portait, noué dans son manteau là où elle est tombée. N'arrive qu'à qui a le droit de le dénouer.
USTRUCT(BlueprintType)
struct FAelyraBundle
{
	GENERATED_BODY()
	UPROPERTY() uint32 Id = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FVector_NetQuantize At = FVector_NetQuantize(ForceInitToZero);
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Until = 0;       // après cette heure de la partie, tout se perd
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bMine = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bOthers = false;  // au premier qui le dénoue

	bool operator==(const FAelyraBundle& O) const { return Id == O.Id; }
};

// Ce que l'on perdrait à tomber là où l'on est.
USTRUCT(BlueprintType)
struct FAelyraRisk
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bLoses = false;   // ce que l'on porte y resterait
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bOthers = false;  // et serait à qui le dénoue le premier
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bYoung = false;   // trop jeune pour y perdre quoi que ce soit
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bSeal = false;    // un sceau se briserait à la place
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") float Keep = 0;        // secondes pendant lesquelles le baluchon attendrait

	bool operator==(const FAelyraRisk& O) const { return bLoses == O.bLoses && bOthers == O.bOthers && bYoung == O.bYoung && bSeal == O.bSeal && Keep == O.Keep; }
};

// Issue d'un choix du serveur, commune à tous.
USTRUCT(BlueprintType)
struct FAelyraOutcome
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Choice;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Outcome;

	bool operator==(const FAelyraOutcome& O) const { return Choice == O.Choice && Outcome == O.Outcome; }
};

// Un sujet de conversation. Step vide : une quête à proposer, à prendre avec « accept ».
USTRUCT(BlueprintType)
struct FAelyraTopic
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Quest;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Step;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Title;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Objective;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bCompletes = false;  // « answer » suffit à franchir l'étape
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraLine> Lines;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TArray<FAelyraChoice> Choices;
};

UENUM(BlueprintType)
enum class EAelyraQuestStatus : uint8
{
	Done, Active, Open, Paused, Refused
};

// Une ligne du journal. Aucun champ ne révèle une étape à venir.
USTRUCT(BlueprintType)
struct FAelyraQuestView
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Quest;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Title;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Chapter;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Journal;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") EAelyraQuestStatus Status = EAelyraQuestStatus::Refused;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Reason;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Text;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TArray<FText> Passed;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Objective;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Count = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int32 Total = 0;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Zone;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Npc;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") bool bRiskNotice = false;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TArray<FName> Rewards;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") int64 RewardGold = 0;
};

// Ce qu'il y a à faire juste devant soi.
USTRUCT(BlueprintType)
struct FAelyraFocus
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FString Target;  // clé à passer à « use » ; vide : rien à portée
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Title;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FText Prompt;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TObjectPtr<AActor> Actor;
};

// Un personnage tel que tous le voient. Le héros est le corps, choisi une fois pour toutes ; l'école suit son arme ; l'apparence est
// une suite d'octets que design/data/looks.json explique.
USTRUCT(BlueprintType)
struct FAelyraGuise
{
	GENERATED_BODY()
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName Hero;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") FName School;
	UPROPERTY(BlueprintReadOnly, Category = "Aelyra") TArray<uint8> Look;
	bool operator==(const FAelyraGuise& Other) const { return Hero == Other.Hero && School == Other.School && Look == Other.Look; }
};

// Ce que le serveur sait d'un joueur avant son entrée. Jamais rempli par le client, hors essais.
USTRUCT(BlueprintType)
struct FAelyraSheet
{
	GENERATED_BODY()
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") FString Key;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") FString Name;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") FName Class = TEXT("axe");
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") FName Voie = TEXT("Kwang");
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") int32 Level = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") FName Hero;         // le corps ; vide, celui de sa classe de départ
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Aelyra") TArray<uint8> Look;  // vide : le héros d'origine
};
