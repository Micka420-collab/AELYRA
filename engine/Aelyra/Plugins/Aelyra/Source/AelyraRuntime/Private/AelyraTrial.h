// Une partie qui se joue seule, pour des images et des mesures prises dans le vrai jeu, sans que personne tienne la manette.
//
//     aelyra.essai [images] [duels=3] [quitter]
//
// Elle passe par les mêmes portes qu'un joueur : marche, course, touches, esquive, cible. Elle n'a aucun droit de plus, ne change
// rien aux règles ni à la carte, et n'existe pas dans une version publiée. Tout s'écrit dans Saved/Aelyra/essai/<école>.
#pragma once
#include "Subsystems/WorldSubsystem.h"
#include "AelyraTrial.generated.h"

class AAelyraBody;
class AAelyraCharacter;
class AAelyraCreature;
class AAelyraPlayerController;

UCLASS()
class UAelyraTrial : public UTickableWorldSubsystem
{
	GENERATED_BODY()
public:
	// Avec `bInPictures`, chaque coup nouveau est pris en image : chaque prise arrête le jeu un instant, les durées d'image n'y valent donc rien.
	void Begin(bool bInPictures, int32 Fights, bool bLeave);
	bool IsOver() const { return Leg == ELeg::Over; }
	bool IsOn() const { return Leg != ELeg::Off && Leg != ELeg::Over; }
	const FString& GetReport() const { return Report; }
	int32 GetWins() const;

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

private:
	enum class ELeg : uint8 { Off, Settle, Travel, Duel, Rest, Over };
	struct FCamp { FString Key; FVector At; bool bDone = false; };
	struct FDuel
	{
		FString Foe;
		float Time = 0, Left = 0, Full = 0;  // durée ; vie du joueur à la fin, et pleine
		int32 Struck = 0, Dodged = 0, Hurt = 0;
		bool bWon = false;
	};
	struct FSpell { float Whole = 0, Game = 0, Draw = 0, Gpu = 0; };  // une image, en millisecondes

	ELeg Leg = ELeg::Off;
	bool bPictures = false, bQuit = false;
	int32 Wanted = 3, Taken = 0;
	float Clock = 0, Alive = 0;              // secondes dans cette étape, et depuis le début
	FString Folder, School, Report;
	TArray<FCamp> Camps;
	TArray<FDuel> Duels;
	TArray<FString> Ground, Halts;           // ce que la carte offre à chaque camp ; où la route s'est fermée
	TMap<FName, int32> Used;                 // techniques parties, et combien de fois
	TArray<FSpell> Images;
	int32 Course = INDEX_NONE;
	TWeakObjectPtr<AAelyraCreature> Foe;

	// Route
	TArray<FVector> Path;
	float NextPath = 0, Blocked = 0;
	FVector Mark = FVector::ZeroVector;
	float MarkAt = 0;
	bool bRan = false, bJumped = false, bRolled = false;
	// Combat
	int32 Seen = 0;
	FName Shown;
	float Answered = -1, Before = 0;
	// Mesures du corps et de l'œil
	FVector Foot[2], Was = FVector::ZeroVector, Eye = FVector::ZeroVector;
	bool bHeld[2] = {false, false}, bWatched = false;
	double Slide = 0, Jolt = 0;
	int32 Steps = 0, Slips = 0;
	double Tick0 = 0;
	float Pictured = -10;                    // dernière prise, selon `Alive`

	AAelyraPlayerController* Player() const;
	void Go(ELeg Next);
	void Survey();                                                          // sol et navigation sous chaque camp
	void Travel(AAelyraPlayerController& Mind, AAelyraCharacter& Hero, float Step);
	void Fight(AAelyraPlayerController& Mind, AAelyraCharacter& Hero, float Step);
	bool Walk(AAelyraCharacter& Hero, const FVector& To, float Step);       // faux quand la route est fermée
	void Turn(AAelyraPlayerController& Mind, const FVector& To, float Step) const;
	void Watch(const AAelyraPlayerController& Mind, const AAelyraCharacter& Hero);
	void Picture(const FString& Moment);
	AAelyraCreature* Near(const FVector& Around, double Reach) const;
	void End(const FString& Why);
};
