#include "AelyraPlayerController.h"

#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraFocusComponent.h"
#include "AelyraInteractableComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/HitResult.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "EnhancedActionKeyMapping.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputCoreTypes.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Voice/AelyraVoiceSubsystem.h"

#define LOCTEXT_NAMESPACE "Aelyra"

AAelyraPlayerController::AAelyraPlayerController()
{
	Profile = CreateDefaultSubobject<UAelyraProfileComponent>(TEXT("Profile"));
	FocusFinder = CreateDefaultSubobject<UAelyraFocusComponent>(TEXT("Focus"));
}

// Avant BeginPlay : le serveur peut répondre dès la prise en main, et cette réponse-là ne se répète pas.
void AAelyraPlayerController::PostInitializeComponents()
{
	Super::PostInitializeComponents();
	Profile->OnReply.AddUniqueDynamic(this, &AAelyraPlayerController::Replied);
}

// Par défaut, Unreal croit le client sur l'endroit d'où il regarde, et lui envoie ce qui s'y trouve : un client modifié verrait
// toute la carte. Ici, le serveur place lui-même la caméra derrière le personnage.
void AAelyraPlayerController::SpawnPlayerCameraManager()
{
	Super::SpawnPlayerCameraManager();
	if (PlayerCameraManager) PlayerCameraManager->bUseClientSideCameraUpdates = false;
}

// Un client peut demander une caméra fixe : le serveur continuerait de lui envoyer l'endroit d'où il est parti. Ni ce mode ni les
// autres ne servent ici.
void AAelyraPlayerController::ServerCamera_Implementation(FName) {}

void AAelyraPlayerController::AcknowledgePossession(APawn* Body)
{
	Super::AcknowledgePossession(Body);
	if (AAelyraBody* Mine = Cast<AAelyraBody>(Body)) Mine->GetCombat()->OnRefused.AddUniqueDynamic(this, &AAelyraPlayerController::Refused);
}

// ---------------------------------------------------------------- touches

void AAelyraPlayerController::SetupInputComponent()
{
	Super::SetupInputComponent();
	if (!GetLocalPlayer()) return;  // personne au clavier : essai automatique
	UEnhancedInputComponent* Input = Cast<UEnhancedInputComponent>(InputComponent);
	UEnhancedInputLocalPlayerSubsystem* Local = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer());
	if (!Input || !Local)
	{
		UE_LOG(LogAelyra, Error, TEXT("Touches inactives : Config/DefaultInput.ini doit choisir EnhancedPlayerInput et EnhancedInputComponent"));
		return;
	}
	Keys = NewObject<UInputMappingContext>(this, TEXT("Keys"));
	auto Action = [this](const TCHAR* Name, std::initializer_list<FKey> Bound, EInputActionValueType Type = EInputActionValueType::Boolean)
	{
		UInputAction* Made = NewObject<UInputAction>(Keys, Name);
		Made->ValueType = Type;
		for (const FKey& Key : Bound) Keys->MapKey(Made, Key);
		return Made;
	};

	UInputAction* Go = Action(TEXT("Move"), {}, EInputActionValueType::Axis2D);
	Go->AccumulationBehavior = EInputActionAccumulationBehavior::Cumulative;  // deux touches opposées s'annulent
	auto Toward = [this, Go](const FKey& Key, bool bForward, bool bBack)
	{
		FEnhancedActionKeyMapping& Row = Keys->MapKey(Go, Key);
		if (bForward) Row.Modifiers.Add(NewObject<UInputModifierSwizzleAxis>(Keys));
		if (bBack) Row.Modifiers.Add(NewObject<UInputModifierNegate>(Keys));
	};
	Toward(EKeys::Z, true, false);
	Toward(EKeys::S, true, true);
	Toward(EKeys::Q, false, true);
	Toward(EKeys::D, false, false);
	Input->BindAction(Go, ETriggerEvent::Triggered, this, &AAelyraPlayerController::Move);
	Input->BindAction(Go, ETriggerEvent::Completed, this, &AAelyraPlayerController::Stand);

	Input->BindAction(Action(TEXT("Look"), {EKeys::Mouse2D}, EInputActionValueType::Axis2D), ETriggerEvent::Triggered, this, &AAelyraPlayerController::Look);
	const UInputAction* Jump = Action(TEXT("Jump"), {EKeys::SpaceBar});
	Input->BindAction(Jump, ETriggerEvent::Started, this, &AAelyraPlayerController::Leap);
	Input->BindAction(Jump, ETriggerEvent::Completed, this, &AAelyraPlayerController::Land);
	const UInputAction* Sprint = Action(TEXT("Sprint"), {EKeys::LeftShift});
	Input->BindAction(Sprint, ETriggerEvent::Started, this, &AAelyraPlayerController::Run);
	Input->BindAction(Sprint, ETriggerEvent::Completed, this, &AAelyraPlayerController::Walk);
	Input->BindAction(Action(TEXT("Dodge"), {EKeys::A}), ETriggerEvent::Started, this, &AAelyraPlayerController::Dodge);
	Input->BindAction(Action(TEXT("Interact"), {EKeys::E}), ETriggerEvent::Started, this, &AAelyraPlayerController::Interact);
	Input->BindAction(Action(TEXT("Target"), {EKeys::Tab}), ETriggerEvent::Started, this, &AAelyraPlayerController::NextTarget);
	Input->BindAction(Action(TEXT("Potion"), {EKeys::W}), ETriggerEvent::Started, this, &AAelyraPlayerController::Drink);
	Input->BindAction(Action(TEXT("Strike"), {EKeys::LeftMouseButton}), ETriggerEvent::Triggered, this, &AAelyraPlayerController::Hold, int32(0));
	Input->BindAction(Action(TEXT("VoieX"), {EKeys::X}), ETriggerEvent::Started, this, &AAelyraPlayerController::UseSlot, int32(8));
	Input->BindAction(Action(TEXT("VoieL"), {EKeys::L}), ETriggerEvent::Started, this, &AAelyraPlayerController::UseSlot, int32(9));
	// Parler : autour de soi, à son groupe, à sa guilde. Redit à chaque image, pour qu'une touche perdue ferme le micro.
	const TPair<const TCHAR*, FKey> Voices[] = {{TEXT("Talk"), EKeys::T}, {TEXT("TalkParty"), EKeys::B}, {TEXT("TalkGuild"), EKeys::Y}};
	for (int32 Channel = 0; Channel < 3; ++Channel)
	{
		const UInputAction* Say = Action(Voices[Channel].Key, {Voices[Channel].Value});
		Input->BindAction(Say, ETriggerEvent::Triggered, this, &AAelyraPlayerController::Speak, Channel);
		Input->BindAction(Say, ETriggerEvent::Completed, this, &AAelyraPlayerController::Hush, Channel);
	}
	// La rangée des chiffres d'un clavier AZERTY sort des signes, celle d'un QWERTY des chiffres.
	const FKey Azerty[] = {EKeys::Ampersand, EKeys::E_AccentAigu, EKeys::Quote, EKeys::Apostrophe, EKeys::LeftParantheses, EKeys::Hyphen, EKeys::E_AccentGrave, EKeys::Underscore};
	const FKey Qwerty[] = {EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six, EKeys::Seven, EKeys::Eight};
	for (int32 Digit = 0; Digit < 8; ++Digit)
		Input->BindAction(Action(*FString::Printf(TEXT("Digit%d"), Digit + 1), {Azerty[Digit], Qwerty[Digit]}), ETriggerEvent::Started, this, &AAelyraPlayerController::Press, Digit);
	Local->AddMappingContext(Keys, 0);
}

// ---------------------------------------------------------------- déplacement

AAelyraBody* AAelyraPlayerController::Hero() const { return Cast<AAelyraBody>(GetPawn()); }

FVector AAelyraPlayerController::Heading(const FVector2D& Input) const
{
	const FRotator Yaw(0, GetControlRotation().Yaw, 0);
	return Yaw.RotateVector(FVector(Input.Y, Input.X, 0)).GetSafeNormal2D();
}

void AAelyraPlayerController::Move(const FInputActionValue& Value)
{
	Way = Value.Get<FVector2D>();
	if (AAelyraBody* Body = Hero()) Body->AddMovementInput(Heading(Way));
}

void AAelyraPlayerController::Look(const FInputActionValue& Value)
{
	const FVector2D Turn = Value.Get<FVector2D>();
	AddYawInput(float(Turn.X));
	AddPitchInput(float(-Turn.Y));  // l'échelle du moteur est négative : vers le haut doit lever les yeux
}

void AAelyraPlayerController::Leap() { if (AAelyraBody* Body = Hero()) Body->Jump(); }
void AAelyraPlayerController::Land() { if (AAelyraBody* Body = Hero()) Body->StopJumping(); }
void AAelyraPlayerController::Run() { if (AAelyraBody* Body = Hero()) Body->GetMovement()->Sprint(true); }
void AAelyraPlayerController::Walk() { if (AAelyraBody* Body = Hero()) Body->GetMovement()->Sprint(false); }
void AAelyraPlayerController::Dodge() { if (AAelyraBody* Body = Hero()) Body->GetCombat()->Dodge(Way.IsNearlyZero() ? FVector::ZeroVector : Heading(Way)); }
void AAelyraPlayerController::Drink() { if (AAelyraBody* Body = Hero()) Body->GetCombat()->DrinkPotion(); }

void AAelyraPlayerController::Speak(int32 Channel) { if (UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(this)) Voice->Talk(EAelyraVoiceChannel(Channel), true); }
void AAelyraPlayerController::Hush(int32 Channel) { if (UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(this)) Voice->Talk(EAelyraVoiceChannel(Channel), false); }

// ---------------------------------------------------------------- combat

AAelyraBody* AAelyraPlayerController::GetTarget() const
{
	AAelyraBody* Body = Target.Get();
	return Body && Body->GetCombat()->bAlive ? Body : nullptr;
}

// Créatures debout, devant la caméra, de la plus évidente à la moins évidente.
TArray<AAelyraBody*> AAelyraPlayerController::Foes() const
{
	TArray<TPair<double, AAelyraBody*>> Found;
	const AAelyraBody* Mine = Hero();
	if (!Mine) return {};
	const FVector From = Mine->GetActorLocation(), Eyes = GetControlRotation().Vector().GetSafeNormal2D();
	for (TActorIterator<AAelyraCreature> It(GetWorld()); It; ++It)
	{
		const FVector Gap = It->GetActorLocation() - From;
		const double Distance = Gap.Size2D(), Facing = FVector::DotProduct(Gap.GetSafeNormal2D(), Eyes);
		if (It->IsAlly() || !It->GetCombat()->bAlive || Distance > 4000 || Facing < .2) continue;
		Found.Emplace(Distance * (2 - Facing), *It);
	}
	Found.Sort([](const auto& A, const auto& B) { return A.Key < B.Key; });
	TArray<AAelyraBody*> Out;
	for (const auto& Row : Found) Out.Add(Row.Value);
	return Out;
}

// Joueur qu'une aide vise : celui sous le regard. Un joueur à terre passe d'abord si la technique relève, et ne compte pas sinon.
AAelyraBody* AAelyraPlayerController::Friend(float Range, bool bRevives) const
{
	const AAelyraBody* Mine = Hero();
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	if (!Mine || !Zone) return nullptr;
	AAelyraBody* Best = nullptr;
	double High = .9;  // à moins de 25 degrés du regard
	const FVector From = Mine->GetActorLocation(), Eyes = GetControlRotation().Vector().GetSafeNormal2D();
	for (TActorIterator<AAelyraCharacter> It(GetWorld()); It; ++It)
	{
		const FVector Gap = It->GetActorLocation() - From;
		const double Facing = FVector::DotProduct(Gap.GetSafeNormal2D(), Eyes);
		const bool bDown = !It->GetCombat()->bAlive;
		const double Score = Facing + (bDown ? 1 : 0);
		if (*It == Mine || !It->GetCombat()->Id || Facing < .9 || Gap.Size2D() > Range || Score <= High || (bDown && !bRevives)) continue;
		// Derrière un mur ou à un autre étage, le serveur refuserait : autant se soigner soi-même. Mais relever ne se fait pas sur
		// soi, et un refus vaut mieux que la recharge perdue.
		if (!bRevives && !Zone->Reaches(Mine->Feet(), It->Feet())) continue;
		High = Score;
		Best = *It;
	}
	return Best;
}

void AAelyraPlayerController::NextTarget()
{
	const TArray<AAelyraBody*> Near = Foes();
	Target = Near.IsEmpty() ? nullptr : Near[(Near.IndexOfByKey(GetTarget()) + 1) % Near.Num()];
}

// Point du sol sous le regard, ramené à la portée de la technique.
bool AAelyraPlayerController::Aim(float Range, FVector& Out) const
{
	const AAelyraBody* Mine = Hero();
	if (!Mine) return false;
	FVector Eyes;
	FRotator Turn;
	GetPlayerViewPoint(Eyes, Turn);
	FHitResult Hit;
	const FCollisionQueryParams Query(SCENE_QUERY_STAT(AelyraAim), false, Mine);
	const FVector Far = Eyes + Turn.Vector() * 10000;
	const FVector Seen = GetWorld()->LineTraceSingleByChannel(Hit, Eyes, Far, ECC_Visibility, Query) ? FVector(Hit.ImpactPoint) : Far;
	const FVector Feet = Mine->Feet(), Gap = Seen - Feet;
	if (Gap.Size2D() <= Range) { Out = Seen; return true; }
	const FVector Short = Feet + Gap.GetSafeNormal2D() * Range;
	Out = GetWorld()->LineTraceSingleByChannel(Hit, Short + FVector(0, 0, 300), Short - FVector(0, 0, 600), ECC_Visibility, Query) ? FVector(Hit.ImpactPoint) : Short;
	return true;
}

void AAelyraPlayerController::UseSlot(int32 Slot)
{
	AAelyraBody* Mine = Hero();
	const FName Id = Mine ? Mine->GetCombat()->AbilityAt(Slot) : FName();
	if (Id.IsNone()) return;
	const TArray<FAelyraAbilityView> Views = Profile->AbilityViews();
	const FAelyraAbilityView* View = Views.FindByPredicate([Id](const FAelyraAbilityView& V) { return V.Id == Id; });
	if (View && View->bAlly)
	{
		// Une aide ne vise jamais une créature. Sans personne en vue, elle est pour soi.
		AAelyraBody* Chosen = Cast<AAelyraCharacter>(Target.Get());
		if (Chosen && !Chosen->GetCombat()->bAlive && !View->bRevives) Chosen = nullptr;
		Mine->GetCombat()->UseAbility(Id, Chosen ? Chosen : Friend(View->Range, View->bRevives));
		return;
	}
	if (!GetTarget()) NextTarget();
	AAelyraBody* Foe = GetTarget();
	// Un joueur choisi pour l'aider reste choisi, mais les coups vont à la créature devant soi.
	if (const AAelyraCreature* Beast = Cast<AAelyraCreature>(Foe); Foe && (!Beast || Beast->IsAlly()))
	{
		const TArray<AAelyraBody*> Near = Foes();
		Foe = Near.IsEmpty() ? nullptr : Near[0];
	}
	FVector Point;
	// Une zone vise la cible si elle est à portée, sinon le sol sous le regard. Sans cible, un coup part devant soi.
	if (Foe && (!View || !View->bAimed || FVector::Dist2D(Foe->Feet(), Mine->Feet()) <= View->Range)) Mine->GetCombat()->UseAbility(Id, Foe);
	else if (Aim(View && View->bAimed ? View->Range : 300.f, Point)) Mine->GetCombat()->UseAbilityAt(Id, Point);
}

// ---------------------------------------------------------------- objets et personnes

void AAelyraPlayerController::Interact()
{
	const AAelyraBody* Mine = Hero();
	if (!Mine) return;
	const FString& Aimed = FocusFinder->Current.Target;
	if (!Mine->GetCombat()->bAlive) Profile->Request(TEXT("rise"), {});
	// Devant autre chose que ce qui est ouvert, la touche passe à cette chose ; sinon elle referme.
	else if (!Aimed.IsEmpty() && Profile->With.ToString() != Aimed) Profile->Request(TEXT("use"), {Aimed});
	else if (!Profile->With.IsNone()) Profile->Request(TEXT("close"), {});
}

TArray<FAelyraEntry> AAelyraPlayerController::Entries() const
{
	TArray<FAelyraEntry> Out;
	for (const FAelyraTopic& Topic : Profile->Talk())
	{
		if (Topic.Step.IsNone())
		{
			Out.Add({FText::Format(LOCTEXT("Accept", "Accepter : {0}"), Topic.Title), TEXT("accept"), {AelyraNative::Spelled(Topic.Quest)}});
			continue;
		}
		if (!Topic.bCompletes) continue;
		if (Topic.Choices.IsEmpty()) Out.Add({FText::Format(LOCTEXT("Go", "Continuer : {0}"), Topic.Title), TEXT("answer"), {AelyraNative::Spelled(Topic.Quest), AelyraNative::Spelled(Topic.Step)}});
		for (const FAelyraChoice& Choice : Topic.Choices) Out.Add({Choice.Label, TEXT("answer"), {AelyraNative::Spelled(Topic.Quest), AelyraNative::Spelled(Topic.Step), AelyraNative::Spelled(Choice.Id)}});
	}
	return Out;
}

// Pendant une conversation, les chiffres répondent ; le reste du temps, ils lancent une technique.
void AAelyraPlayerController::Press(int32 Digit)
{
	const TArray<FAelyraEntry> Talk = Entries();
	if (Talk.IsEmpty()) UseSlot(Digit);
	else if (Talk.IsValidIndex(Digit)) Profile->Request(Talk[Digit].Verb, Talk[Digit].Args);
}

void AAelyraPlayerController::Replied(const FString&, bool bOk, const FString& Why, FName)
{
	if (!bOk) Refused(NAME_None, Why);
}

void AAelyraPlayerController::Refused(FName, const FString& Why)
{
	Notice = Why;
	NoticeAt = GetWorld()->GetTimeSeconds();
}

double AAelyraPlayerController::NoticeAge() const { return GetWorld()->GetTimeSeconds() - NoticeAt; }

#undef LOCTEXT_NAMESPACE
