#include "AelyraTrial.h"

#include "AelyraAnimInstance.h"
#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraData.h"
#include "AelyraMovementComponent.h"
#include "AelyraPlayerController.h"
#include "AelyraPose.h"
#include "AelyraProfileComponent.h"
#include "AelyraSettings.h"
#include "AelyraTargeting.h"
#include "Camera/PlayerCameraManager.h"
#include "CollisionQueryParams.h"
#include "Components/SkeletalMeshComponent.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerStart.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "NavigationPath.h"
#include "NavigationSystem.h"
#include "RenderTimer.h"
#include "UnrealClient.h"

using namespace AelyraNative;

// Un espace nommé, et non anonyme : un nom aussi court y masquerait ceux des modèles du moteur, ce que MSVC refuse.
namespace AelyraTrial
{
	constexpr float Patience = 60, Brawl = 120;  // secondes accordées à une route, puis à un duel
	constexpr double Arrive = 1400;              // cm : la créature est là, le duel commence
	constexpr int32 Roll = 40;                   // images au plus

	FString Quoted(const FString& Text) { return TEXT("\"") + Text.ReplaceCharWithEscapedChar() + TEXT("\""); }
	FString List(const TArray<FString>& Rows) { return Rows.IsEmpty() ? FString(TEXT("[]")) : TEXT("[\n    ") + FString::Join(Rows, TEXT(",\n    ")) + TEXT("\n  ]"); }
	FString Spot(const FVector& At) { return FString::Printf(TEXT("[%.2f, %.2f, %.2f]"), At.X / Meter, At.Y / Meter, At.Z / Meter); }

#if !UE_BUILD_SHIPPING
	static FAutoConsoleCommandWithWorldAndArgs Command(
		TEXT("aelyra.essai"),
		TEXT("Joue une partie seule et la mesure : aelyra.essai [images] [duels=3] [quitter]"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateLambda([](const TArray<FString>& Words, UWorld* World)
		{
			UAelyraTrial* Trial = World ? World->GetSubsystem<UAelyraTrial>() : nullptr;
			if (!Trial || Trial->IsOn()) return;
			int32 Fights = 3;
			for (const FString& Word : Words) FParse::Value(*Word, TEXT("duels="), Fights);
			Trial->Begin(Words.Contains(TEXT("images")), FMath::Clamp(Fights, 0, 20), Words.Contains(TEXT("quitter")));
		}));
#endif
}

bool UAelyraTrial::ShouldCreateSubsystem(UObject* Outer) const
{
#if UE_BUILD_SHIPPING
	return false;
#else
	const UWorld* World = Cast<UWorld>(Outer);
	return World && World->IsGameWorld() && Super::ShouldCreateSubsystem(Outer);
#endif
}

TStatId UAelyraTrial::GetStatId() const { RETURN_QUICK_DECLARE_CYCLE_STAT(UAelyraTrial, STATGROUP_Tickables); }

int32 UAelyraTrial::GetWins() const
{
	int32 Count = 0;
	for (const FDuel& Duel : Duels) Count += Duel.bWon;
	return Count;
}

AAelyraPlayerController* UAelyraTrial::Player() const
{
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		if (AAelyraPlayerController* Mind = Cast<AAelyraPlayerController>(It->Get()); Mind && Mind->IsLocalController()) return Mind;
	return nullptr;
}

void UAelyraTrial::Begin(bool bInPictures, int32 Fights, bool bLeave)
{
	bPictures = bInPictures && GEngine && GEngine->GameViewport;
	bQuit = bLeave;
	Wanted = Fights;
	Taken = Steps = Slips = 0;
	Alive = 0;
	Slide = Jolt = Tick0 = 0;
	Pictured = Answered = -10;
	bWatched = bRan = bJumped = bRolled = false;
	Course = INDEX_NONE;
	Foe = nullptr;
	Camps.Reset();
	Duels.Reset();
	Ground.Reset();
	Halts.Reset();
	Used.Reset();
	Images.Reset();
	Report.Reset();
	Go(ELeg::Settle);
}

void UAelyraTrial::Go(ELeg Next)
{
	Leg = Next;
	Clock = NextPath = MarkAt = Blocked = 0;
	Path.Reset();
}

// ---------------------------------------------------------------- étapes

void UAelyraTrial::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (!IsOn()) return;
	Clock += DeltaTime;
	Alive += DeltaTime;
	AAelyraPlayerController* Mind = Player();
	AAelyraCharacter* Hero = Mind ? Cast<AAelyraCharacter>(Mind->GetPawn()) : nullptr;
	if (!Hero || !Hero->GetCombat()->Id)
	{
		if (Clock > 60) End(TEXT("personne n'est entré en jeu"));
		return;
	}
	if (Leg != ELeg::Settle) Watch(*Mind, *Hero);
	if (!Hero->GetCombat()->bAlive && Leg != ELeg::Duel) return End(TEXT("tombé en chemin"));

	switch (Leg)
	{
	case ELeg::Settle:
		// La première vue d'une carte charge encore ses matières : elle ne dirait rien du jeu.
		if (Clock < 6) return;
		School = Spelled(Hero->GetCombat()->Kind);
		Folder = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Aelyra/essai") / School);
		Was = Hero->GetActorLocation();
		Survey();
		Picture(TEXT("arrivee"));
		return Go(ELeg::Travel);
	case ELeg::Travel: return Travel(*Mind, *Hero, DeltaTime);
	case ELeg::Duel: return Fight(*Mind, *Hero, DeltaTime);
	case ELeg::Rest:
		if (Clock < 2.5f) return;
		if (Hero->GetCombat()->Health < Hero->GetCombat()->HealthMax * .6f)
		{
			if (Clock < 20) { if (FMath::Fmod(Clock, 4.f) < DeltaTime) Hero->GetCombat()->DrinkPotion(); return; }
		}
		return Go(ELeg::Travel);
	default: return;
	}
}

// Ce que la carte offre : sans sol ou sans navigation sous un camp, sa créature ne marche pas, et l'image ne le dirait pas.
void UAelyraTrial::Survey()
{
	const aelyra::Library* Data = FAelyraData::Get();
	const aelyra::Place* Here = Data ? Data->place(ToStd(GetDefault<UAelyraSettings>()->Place)) : nullptr;
	const UNavigationSystemV1* Nav = UNavigationSystemV1::GetCurrent(GetWorld());
	for (TActorIterator<APlayerStart> It(GetWorld()); It; ++It)
		Ground.Add(FString::Printf(TEXT("{\"lieu\": %s, \"position_m\": %s, \"regard_deg\": %.1f}"), *AelyraTrial::Quoted(TEXT("PlayerStart")), *AelyraTrial::Spot(It->GetActorLocation()), It->GetActorRotation().Yaw));
	if (!Here) return;
	for (const aelyra::Camp& Camp : Here->camps)
	{
		const FVector At = FVector(Camp.x, Camp.y, Camp.z) * Meter;
		Camps.Add({ToString(Camp.key), At});
		FHitResult Hit;
		const bool bFloor = GetWorld()->LineTraceSingleByChannel(Hit, At + FVector(0, 0, 300), At - FVector(0, 0, 1000), ECC_Pawn, FCollisionQueryParams(NAME_None, false, Player()->GetPawn()));
		FNavLocation Walkable;
		const bool bNav = Nav && Nav->ProjectPointToNavigation(At, Walkable, FVector(100, 100, 250));
		Ground.Add(FString::Printf(TEXT("{\"lieu\": %s, \"position_m\": %s, \"sol\": %s, \"ecart_au_sol_cm\": %.1f, \"navigation\": %s}"), *AelyraTrial::Quoted(ToString(Camp.key)), *AelyraTrial::Spot(At),
			bFloor ? TEXT("true") : TEXT("false"), bFloor ? At.Z - Hit.ImpactPoint.Z : 0., bNav ? TEXT("true") : TEXT("false")));
	}
}

AAelyraCreature* UAelyraTrial::Near(const FVector& Around, double Reach) const
{
	AAelyraCreature* Best = nullptr;
	double Far = Reach;
	for (TActorIterator<AAelyraCreature> It(GetWorld()); It; ++It)
	{
		const UAelyraCombatComponent* Combat = It->GetCombat();
		const double Gap = FVector::Dist2D(It->GetActorLocation(), Around);
		if (Combat->bAlive && !Combat->bReturning && !It->IsAlly() && Gap < Far) { Far = Gap; Best = *It; }
	}
	return Best;
}

// Marcher, courir, sauter une fois, esquiver une fois : ce que les mains font en allant quelque part.
void UAelyraTrial::Travel(AAelyraPlayerController& Mind, AAelyraCharacter& Hero, float Step)
{
	if (Duels.Num() >= Wanted) return End(TEXT("fini"));
	if (!Camps.IsValidIndex(Course))
	{
		double Far = TNumericLimits<double>::Max();
		for (int32 Row = 0; Row < Camps.Num(); ++Row)
		{
			const double Gap = FVector::Dist2D(Camps[Row].At, Hero.GetActorLocation());
			if (!Camps[Row].bDone && Gap < Far) { Far = Gap; Course = Row; }
		}
		if (!Camps.IsValidIndex(Course)) return End(Camps.IsEmpty() ? TEXT("aucun camp dans ce lieu") : TEXT("fini"));
	}
	FCamp& Camp = Camps[Course];
	const FVector Here = Hero.GetActorLocation();
	if (AAelyraCreature* Beast = Near(Here, AelyraTrial::Arrive); Beast && FVector::Dist2D(Beast->GetActorLocation(), Camp.At) < 3000)
	{
		Camp.bDone = true;
		Course = INDEX_NONE;
		Foe = Beast;
		Mind.SetTarget(Beast);
		FDuel& Duel = Duels.AddDefaulted_GetRef();
		Duel.Foe = Beast->Title().ToString();
		Before = Hero.GetCombat()->Health;
		Hero.GetMovement()->Sprint(false);
		Picture(TEXT("face-a-face"));
		return Go(ELeg::Duel);
	}
	const double Gap = FVector::Dist2D(Camp.At, Here);
	if (Gap < 200 && Clock > 8)
	{
		Halts.Add(FString::Printf(TEXT("{\"camp\": %s, \"position_m\": %s, \"raison\": \"aucune créature\"}"), *AelyraTrial::Quoted(Camp.Key), *AelyraTrial::Spot(Here)));
		Camp.bDone = true;
		Course = INDEX_NONE;
		return Go(ELeg::Travel);
	}
	Hero.GetMovement()->Sprint(Clock > 2.5f && Gap > 900);
	if (Gap > 200 && !Walk(Hero, Camp.At, Step))
	{
		Halts.Add(FString::Printf(TEXT("{\"camp\": %s, \"position_m\": %s, \"raison\": \"route fermée\"}"), *AelyraTrial::Quoted(Camp.Key), *AelyraTrial::Spot(Here)));
		Camp.bDone = true;
		Course = INDEX_NONE;
		return Go(ELeg::Travel);
	}
	Turn(Mind, Path.Num() > 1 ? Path[1] : Camp.At, Step);
	if (!bJumped && Clock > 4) { bJumped = true; Hero.Jump(); Picture(TEXT("saut")); }
	else if (bJumped && Clock > 4.4f) Hero.StopJumping();
	if (!bRolled && Clock > 5.5f && !Hero.GetMovement()->IsFalling()) { bRolled = true; Hero.GetCombat()->Dodge(Hero.GetActorForwardVector()); Picture(TEXT("esquive")); }
	if (!bRan && Clock > 3.2f) { bRan = true; Picture(TEXT("course")); }
	if (Clock > AelyraTrial::Patience) End(TEXT("trajet trop long"));
}

// Par la navigation si la carte en a une, tout droit sinon. Un obstacle : sauter une fois, puis renoncer.
bool UAelyraTrial::Walk(AAelyraCharacter& Hero, const FVector& To, float Step)
{
	const FVector Here = Hero.GetActorLocation();
	if (Clock >= NextPath)
	{
		NextPath = Clock + 1;
		const UNavigationPath* Route = UNavigationSystemV1::GetCurrent(GetWorld()) ? UNavigationSystemV1::FindPathToLocationSynchronously(GetWorld(), Hero.Feet(), To, &Hero) : nullptr;
		Path = Route && Route->IsValid() && !Route->IsPartial() ? Route->PathPoints : TArray<FVector>();
	}
	while (Path.Num() > 2 && FVector::Dist2D(Path[1], Here) < 80) Path.RemoveAt(0);
	Hero.AddMovementInput(((Path.Num() > 1 ? Path[1] : To) - Here).GetSafeNormal2D());
	if (Clock - MarkAt < 1) return true;
	Blocked = FVector::Dist2D(Mark, Here) < 30 && MarkAt > 0 ? Blocked + 1 : 0;
	Mark = Here;
	MarkAt = Clock;
	if (Blocked == 1) Hero.Jump();
	return Blocked < 5;
}

// L'œil d'un joueur : derrière l'épaule, un peu au-dessus, et jamais d'un coup sec.
void UAelyraTrial::Turn(AAelyraPlayerController& Mind, const FVector& To, float Step) const
{
	const APawn* Body = Mind.GetPawn();
	FRotator Wish = (To - Body->GetActorLocation()).GetSafeNormal2D().Rotation();
	Wish.Pitch = -9;
	if (Leg == ELeg::Duel) Wish.Yaw += 14 * FMath::Sin(Clock * .35);
	Mind.SetControlRotation(FMath::RInterpTo(Mind.GetControlRotation(), Wish, Step, 3.5f));
}

void UAelyraTrial::Fight(AAelyraPlayerController& Mind, AAelyraCharacter& Hero, float Step)
{
	FDuel& Duel = Duels.Last();
	UAelyraCombatComponent* Mine = Hero.GetCombat();
	AAelyraCreature* Rival = Foe.Get();
	const bool bDown = !Rival || !Rival->GetCombat()->bAlive;
	Duel.Time = Clock;
	Duel.Hurt += Mine->Health < Before - .5f;
	Before = Mine->Health;
	if (bDown || !Mine->bAlive || Clock > AelyraTrial::Brawl)
	{
		Duel.bWon = bDown && Mine->bAlive;
		Duel.Left = Mine->Health;
		Duel.Full = Mine->HealthMax;
		Picture(Duel.bWon ? TEXT("victoire") : TEXT("defaite"));
		return Mine->bAlive && Duels.Num() < Wanted ? Go(ELeg::Rest) : End(Mine->bAlive ? TEXT("fini") : TEXT("vaincu"));
	}

	const FVector Here = Hero.GetActorLocation(), There = Rival->GetActorLocation();
	const FVector Ahead = (There - Here).GetSafeNormal2D(), Side(-Ahead.Y, Ahead.X, 0);
	const double Gap = FVector::Dist2D(Here, There) - Rival->GetSimpleCollisionRadius();
	Turn(Mind, There, Step);

	// Le coup d'en face se voit venir : attendre son dernier instant, puis sortir de sa ligne.
	const FAelyraCast& Threat = Rival->GetCombat()->Casting;
	if (!Threat.Ability.IsNone() && Threat.Start != Answered)
	{
		const float Left = Threat.End - Mine->ServerTime();
		const bool bReaches = Threat.Marks.ContainsByPredicate([&](const FVector& At) { return FVector::Dist2D(At, Here) < Threat.Radius + 60; }) || Gap < 420;
		if (Left < .55f) Picture(TEXT("menace-") + Spelled(Threat.Ability));
		if (Left < .28f && bReaches && Mine->CanDodge())
		{
			Answered = Threat.Start;
			if (Mine->Dodge(Duel.Dodged % 2 ? Side : -Side)) { ++Duel.Dodged; return; }
		}
	}

	// La technique prête la moins montrée d'abord : en trois duels, toutes passent.
	const UAelyraProfileComponent* Profile = Mind.GetProfile();
	double Reach = 250;
	if (const aelyra::Ability* First = Profile->Known(Mine->AbilityAt(0))) Reach = FMath::Max(aelyra::aim::reach(*First) * Meter, 180.);
	int32 Best = INDEX_NONE, Fewest = MAX_int32;
	for (int32 Slot = 0; Slot < 10 && Mine->BusyLeft() <= 0; ++Slot)
	{
		const FName Id = Mine->AbilityAt(Slot);
		const aelyra::Ability* Known = Id.IsNone() ? nullptr : Profile->Known(Id);
		if (!Known || !Mine->CanUse(*Known)) continue;
		const double Far = aelyra::aim::reach(*Known) * Meter;
		const int32 Times = Used.FindRef(Id);
		if ((Far <= 0 || Gap < Far * .92) && Times < Fewest) { Fewest = Times; Best = Slot; }
	}
	if (Best != INDEX_NONE) Mind.UseSlot(Best);

	// Chaque coup parti, une fois.
	const FAelyraGesture& Gesture = Mine->Gesture;
	if (Gesture.Beat == EAelyraBeat::Strike && (Gesture.Serial != Seen || Gesture.Ability != Shown))
	{
		Seen = Gesture.Serial;
		Shown = Gesture.Ability;
		++Duel.Struck;
		if (Used.FindOrAdd(Shown)++ == 0) Picture(TEXT("coup-") + Spelled(Shown));
	}
	if (Mine->Health < Mine->HealthMax * .4f && FMath::Fmod(Clock, 1.f) < Step) Mine->DrinkPotion();

	// Garder sa distance en tournant autour : un duel n'est pas deux poteaux face à face.
	if (Mine->BusyLeft() > 0) return;
	const double Keep = FMath::Clamp(Reach * .7, 130., 900.);
	const double Drift = FMath::Sin(Clock * .8) > 0 ? .55 : -.55;
	if (Gap > Keep * 1.15) Hero.AddMovementInput(Ahead);
	else Hero.AddMovementInput(Side * Drift + Ahead * (Gap < Keep * .6 ? -.5 : 0.));
}

// ---------------------------------------------------------------- images et mesures

void UAelyraTrial::Picture(const FString& Moment)
{
	if (!bPictures || Taken >= AelyraTrial::Roll || Alive - Pictured < 1) return;
	Pictured = Alive;
	FScreenshotRequest::RequestScreenshot(Folder / FString::Printf(TEXT("%02d-%s.png"), ++Taken, *Moment), false, false);
}

void UAelyraTrial::Watch(const AAelyraPlayerController& Mind, const AAelyraCharacter& Hero)
{
	const double Now = FPlatformTime::Seconds();
	if (Tick0 > 0 && Images.Num() < 200000)
		Images.Add({float((Now - Tick0) * 1000), float(FPlatformTime::ToMilliseconds(GGameThreadTime)), float(FPlatformTime::ToMilliseconds(GRenderThreadTime)), float(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()))});
	Tick0 = Now;

	const FVector At = Hero.GetActorLocation(), Look = Mind.PlayerCameraManager ? Mind.PlayerCameraManager->GetCameraLocation() : At;
	const bool bLeapt = FVector::Dist(At, Was) > 300;  // téléporté : rien de cela n'est un mouvement
	if (bWatched && !bLeapt) Jolt = FMath::Max(Jolt, FVector::Dist(Look, Eye));
	const UAelyraAnimInstance* Moves = Cast<UAelyraAnimInstance>(Hero.GetMesh()->GetAnimInstance());
	for (int32 Side = 0; Side < 2 && Moves; ++Side)
	{
		const FVector Ankle = Hero.GetMesh()->GetSocketLocation(FName(Side ? TEXT("foot_l") : TEXT("foot_r")));
		const bool bDown = Moves->GetShow().down[Side];
		if (bWatched && bDown && bHeld[Side] && !bLeapt)
		{
			const double Slid = FVector::Dist2D(Ankle, Foot[Side]);
			Slide = FMath::Max(Slide, Slid);
			Slips += Slid > 1;
		}
		Steps += bDown && !bHeld[Side];
		bHeld[Side] = bDown;
		Foot[Side] = Ankle;
	}
	Was = At;
	Eye = Look;
	bWatched = true;
}

void UAelyraTrial::End(const FString& Why)
{
	auto Row = [&](const TCHAR* Name, float FSpell::* Part)
	{
		TArray<float> All;
		for (const FSpell& One : Images) All.Add(One.*Part);
		All.Sort();
		auto At = [&](double Share) { return All.IsEmpty() ? 0.f : All[FMath::Min(All.Num() - 1, int32(All.Num() * Share))]; };
		return FString::Printf(TEXT("%s: {\"mediane\": %.2f, \"p95\": %.2f, \"p99\": %.2f, \"pire\": %.2f}"), *AelyraTrial::Quoted(Name), At(.5), At(.95), At(.99), All.IsEmpty() ? 0.f : All.Last());
	};
	TArray<FString> Fights, Spells;
	for (const FDuel& Duel : Duels)
		Fights.Add(FString::Printf(TEXT("{\"contre\": %s, \"gagne\": %s, \"secondes\": %.1f, \"coups\": %d, \"esquives\": %d, \"coups_recus\": %d, \"vie\": [%.0f, %.0f]}"), *AelyraTrial::Quoted(Duel.Foe),
			Duel.bWon ? TEXT("true") : TEXT("false"), Duel.Time, Duel.Struck, Duel.Dodged, Duel.Hurt, Duel.Left, Duel.Full));
	for (const auto& One : Used) Spells.Add(FString::Printf(TEXT("{\"technique\": %s, \"fois\": %d}"), *AelyraTrial::Quoted(Spelled(One.Key)), One.Value));
	FIntPoint Size(0, 0);
	if (GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport) Size = GEngine->GameViewport->Viewport->GetSizeXY();
	Report = FString::Printf(TEXT("{\n  \"carte\": %s,\n  \"ecole\": %s,\n  \"fin\": %s,\n  \"secondes\": %.1f,\n  \"prises\": %d,\n  \"vue\": [%d, %d],\n  \"images\": {\"nombre\": %d, %s},\n  \"images_ms\": {%s, %s, %s, %s},\n"),
		*AelyraTrial::Quoted(GetWorld()->GetMapName()), *AelyraTrial::Quoted(School), *AelyraTrial::Quoted(Why), Alive, Taken, Size.X, Size.Y, Images.Num(), bPictures ? TEXT("\"valable\": false") : TEXT("\"valable\": true"),
		*Row(TEXT("image"), &FSpell::Whole), *Row(TEXT("jeu"), &FSpell::Game), *Row(TEXT("dessin"), &FSpell::Draw), *Row(TEXT("carte_graphique"), &FSpell::Gpu));
	Report += FString::Printf(TEXT("  \"corps\": {\"pas\": %d, \"pied_pose_glisse_cm\": %.2f, \"images_ou_il_glisse_de_plus_d_un_cm\": %d, \"oeil_cm_par_image\": %.1f},\n"), Steps, Slide, Slips, Jolt);
	Report += FString::Printf(TEXT("  \"duels\": %s,\n  \"techniques\": %s,\n  \"carte_sous_les_lieux\": %s,\n  \"arrets\": %s\n}\n"), *AelyraTrial::List(Fights), *AelyraTrial::List(Spells), *AelyraTrial::List(Ground), *AelyraTrial::List(Halts));
	Leg = ELeg::Over;
	if (Folder.IsEmpty()) Folder = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Aelyra/essai"));
	const FString File = Folder / (bPictures ? TEXT("images.json") : TEXT("mesures.json"));
	FFileHelper::SaveStringToFile(Report, *File, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	UE_LOG(LogAelyra, Display, TEXT("AELYRA essai : %s, %d duels gagnés sur %d, écrit dans %s"), *Why, GetWins(), Duels.Num(), *FPaths::GetCleanFilename(File));
	if (bQuit) FPlatformMisc::RequestExit(false);
}
