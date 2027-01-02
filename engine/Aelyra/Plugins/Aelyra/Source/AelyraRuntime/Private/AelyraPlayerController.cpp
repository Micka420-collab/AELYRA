#include "AelyraPlayerController.h"

#include "AelyraCharacter.h"
#include "AelyraCombatComponent.h"
#include "AelyraCreature.h"
#include "AelyraData.h"
#include "AelyraFocusComponent.h"
#include "AelyraInteractableComponent.h"
#include "AelyraMovementComponent.h"
#include "AelyraNative.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "AelyraTargeting.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedActionKeyMapping.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/HUD.h"
#include "InputAction.h"
#include "InputCoreTypes.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "Interface/AelyraEcrans.h"
#include "Interface/AelyraReglages.h"
#include "Voice/AelyraVoiceSubsystem.h"
#include <algorithm>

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

// Sans corps, un client dit lui-même d'où il regarde, et le serveur lui enverrait tout ce qui s'y passe : il reste où il entrera.
void AAelyraPlayerController::ServerSetSpectatorLocation_Implementation(FVector, FRotator) { Super::ServerSetSpectatorLocation_Implementation(GetSpawnLocation(), FRotator::ZeroRotator); }

void AAelyraPlayerController::AcknowledgePossession(APawn* Body)
{
	Super::AcknowledgePossession(Body);
	bLatched = false;  // un corps neuf ne court pas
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
	auto Stick = [this](const UInputAction* For, const FKey& Key)
	{
		UInputModifierDeadZone* Rest = NewObject<UInputModifierDeadZone>(Keys);
		Rest->Type = EDeadZoneType::Radial;  // par axe, les diagonales accrocheraient
		Rest->LowerThreshold = PadDeadZone;
		Keys->MapKey(For, Key).Modifiers.Add(Rest);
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
	Stick(Go, EKeys::Gamepad_Left2D);
	Input->BindAction(Go, ETriggerEvent::Triggered, this, &AAelyraPlayerController::Move);
	Input->BindAction(Go, ETriggerEvent::Completed, this, &AAelyraPlayerController::Stand);

	Input->BindAction(Action(TEXT("Look"), {EKeys::Mouse2D}, EInputActionValueType::Axis2D), ETriggerEvent::Triggered, this, &AAelyraPlayerController::Look);
	const UInputAction* Turn = Action(TEXT("Orbit"), {}, EInputActionValueType::Axis2D);  // un manche donne une vitesse, la souris une distance
	Stick(Turn, EKeys::Gamepad_Right2D);
	Input->BindAction(Turn, ETriggerEvent::Triggered, this, &AAelyraPlayerController::Orbit);
	const UInputAction* Jump = Action(TEXT("Jump"), {EKeys::SpaceBar});
	Input->BindAction(Jump, ETriggerEvent::Started, this, &AAelyraPlayerController::Leap);
	Input->BindAction(Jump, ETriggerEvent::Completed, this, &AAelyraPlayerController::Land);
	const UInputAction* Sprint = Action(TEXT("Sprint"), {EKeys::LeftShift});
	Input->BindAction(Sprint, ETriggerEvent::Started, this, &AAelyraPlayerController::Run);
	Input->BindAction(Sprint, ETriggerEvent::Completed, this, &AAelyraPlayerController::Walk);
	Input->BindAction(Action(TEXT("Dodge"), {EKeys::A}), ETriggerEvent::Started, this, &AAelyraPlayerController::Dodge);
	Input->BindAction(Action(TEXT("Interact"), {EKeys::E}), ETriggerEvent::Started, this, &AAelyraPlayerController::Interact);
	Input->BindAction(Action(TEXT("Second"), {EKeys::F}), ETriggerEvent::Started, this, &AAelyraPlayerController::Second);
	Input->BindAction(Action(TEXT("View"), {EKeys::V}), ETriggerEvent::Started, this, &AAelyraPlayerController::SwitchView);
	Input->BindAction(Action(TEXT("Curtain"), {EKeys::H}), ETriggerEvent::Started, this, &AAelyraPlayerController::Curtain);
	Input->BindAction(Action(TEXT("Target"), {EKeys::Tab}), ETriggerEvent::Started, this, &AAelyraPlayerController::NextTarget);
	Input->BindAction(Action(TEXT("Potion"), {EKeys::W}), ETriggerEvent::Started, this, &AAelyraPlayerController::Drink);
	// L'appui répond toujours ; tant que le bouton reste tenu, le coup se répète dès qu'il peut toucher.
	const UInputAction* Strike = Action(TEXT("Strike"), {EKeys::LeftMouseButton});
	Input->BindAction(Strike, ETriggerEvent::Started, this, &AAelyraPlayerController::UseSlot, int32(0));
	Input->BindAction(Strike, ETriggerEvent::Triggered, this, &AAelyraPlayerController::Hold, int32(0));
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
	// Les touches ci-dessus sont celles de départ, au clavier. Les réglages les reconnaissent, posent celles que la personne a
	// choisies et ajoutent les boutons de la manette : leur table fait loi (design/interface/tables/reglages.json).
	if (UAelyraReglages* Choices = ULocalPlayer::GetSubsystem<UAelyraReglages>(GetLocalPlayer())) Choices->Adopt(*this, *Keys);
}

// Le dernier appareil qui a vraiment servi. Un manche au repos n'est jamais tout à fait à zéro : il ne compte pas.
bool AAelyraPlayerController::InputKey(const FInputKeyEventArgs& Params)
{
	if (!Params.Key.IsAnalog()) bPad = Params.Key.IsGamepadKey();
	else if (Params.Key.IsGamepadKey() && FMath::Abs(Params.AmountDepressed) > .5f) bPad = true;
	return Super::InputKey(Params);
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
	// Deux touches ensemble dépassent 1, un manche à peine penché reste en dessous : on marche alors doucement.
	if (AAelyraBody* Body = Hero()) Body->AddMovementInput(Heading(Way), float(FMath::Min(1., Way.Size())));
}

// À la manette, la course lancée d'une pression s'arrête avec le manche. Au clavier, changer de direction lâche parfois toutes les
// touches un instant : la course basculée attend sa seconde pression.
void AAelyraPlayerController::Stand()
{
	Way = FVector2D::ZeroVector;
	if (bLatched && bPad) Halt();
}

void AAelyraPlayerController::Look(const FInputActionValue& Value)
{
	const FVector2D Turn = Value.Get<FVector2D>();
	AddYawInput(float(Turn.X));
	AddPitchInput(float(-Turn.Y));  // l'échelle du moteur est négative : vers le haut doit lever les yeux
}

// En degrés, pour garder la même vitesse à toute cadence. Près du centre, le manche vise finement.
void AAelyraPlayerController::Orbit(const FInputActionValue& Value)
{
	if (IsLookInputIgnored()) return;
	const FVector2D Tilt = Value.Get<FVector2D>();
	const double Rate = FMath::Pow(Tilt.Size(), double(PadCurve) - 1) * GetWorld()->GetDeltaSeconds();
	RotationInput.Yaw += Tilt.X * PadYaw * Rate;
	RotationInput.Pitch += Tilt.Y * PadPitch * Rate;
}

void AAelyraPlayerController::Leap() { if (AAelyraBody* Body = Hero()) Body->Jump(); }
void AAelyraPlayerController::Land() { if (AAelyraBody* Body = Hero()) Body->StopJumping(); }
// Tenir enfoncé le manche que l'on pousse fait mal au pouce : à la manette, une pression suffit toujours.
void AAelyraPlayerController::Run()
{
	AAelyraBody* Body = Hero();
	if (bLatched || !Body) return Halt();
	const UAelyraReglages* Choices = ULocalPlayer::GetSubsystem<UAelyraReglages>(GetLocalPlayer());
	bLatched = bPad || (Choices && Choices->GetValue(TEXT("courir")) == TEXT("basculer"));
	Body->GetMovement()->Sprint(true);
}
void AAelyraPlayerController::Walk() { if (!bLatched) Halt(); }
void AAelyraPlayerController::Halt()
{
	bLatched = false;
	if (AAelyraBody* Body = Hero()) Body->GetMovement()->Sprint(false);
}
void AAelyraPlayerController::SwitchView() { if (AAelyraCharacter* Body = Cast<AAelyraCharacter>(GetPawn())) Body->SwitchView(); }
void AAelyraPlayerController::Curtain() { if (AHUD* Shown = GetHUD()) Shown->ShowHUD(); }  // dans Unreal, ce nom veut dire « inverser »
void AAelyraPlayerController::Dodge() { if (AAelyraBody* Body = Hero()) Body->GetCombat()->Dodge(Way.IsNearlyZero() ? FVector::ZeroVector : Heading(Way)); }
void AAelyraPlayerController::Drink() { if (AAelyraBody* Body = Hero()) Body->GetCombat()->DrinkPotion(); }

void AAelyraPlayerController::Speak(int32 Channel) { if (UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(this)) Voice->Talk(EAelyraVoiceChannel(Channel), true); }
void AAelyraPlayerController::Hush(int32 Channel) { if (UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(this)) Voice->Talk(EAelyraVoiceChannel(Channel), false); }

// ---------------------------------------------------------------- combat

AAelyraBody* AAelyraPlayerController::GetTarget() const
{
	AAelyraBody* Body = Target.Get();
	const AAelyraBody* Mine = Hero();
	if (!Body || !Mine || !Body->GetCombat()->bAlive || Body->GetCombat()->bReturning) return nullptr;
	return FVector::Dist2D(Body->GetActorLocation(), Mine->GetActorLocation()) - Body->GetSimpleCollisionRadius() > aelyra::aim::Feel().lose * AelyraNative::Meter ? nullptr : Body;
}

// Une cible choisie le reste tant qu'elle est là ; une cible prise d'office laisse la place à la plus évidente.
void AAelyraPlayerController::SetTarget(AAelyraBody* Body)
{
	Target = Body;
	bLocked = Body != nullptr;
}

void AAelyraPlayerController::NextTarget()
{
	const AAelyraBody* Mine = Hero();
	if (!Mine) return;
	const FAelyraScene Scene(*this, *Mine);
	const std::vector<uint32> Near = aelyra::aim::order(Scene.Sight, Scene.Foes, Scene.Sees(0));
	const AAelyraBody* Held = GetTarget();
	const size_t Row = Held ? size_t(std::find(Near.begin(), Near.end(), Held->GetCombat()->Id) - Near.begin()) : Near.size();
	// Seule en vue et déjà choisie : la même touche la lâche.
	const bool bAlone = Near.size() == 1 && Row == 0 && bLocked;
	SetTarget(Near.empty() || bAlone ? nullptr : Scene.Find(Near[Row < Near.size() ? (Row + 1) % Near.size() : 0]));
}

void AAelyraPlayerController::UseSlot(int32 Slot) { Fire(Slot, false); }

// Un clic tenu enchaîne sans jamais gaspiller : il attend que le coup puisse partir et toucher.
void AAelyraPlayerController::Hold(int32 Slot) { Fire(Slot, true); }

void AAelyraPlayerController::Fire(int32 Slot, bool bHeld)
{
	using aelyra::aim::Need;
	AAelyraBody* Mine = Hero();
	const aelyra::Library* Data = FAelyraData::Get();
	UAelyraCombatComponent* Combat = Mine ? Mine->GetCombat() : nullptr;
	const FName Id = Combat ? Combat->AbilityAt(Slot) : FName();
	if (!Data || Id.IsNone()) return;
	const aelyra::Ability* Known = Profile->Known(Id);
	// Pas encore apprise : le serveur dira pourquoi.
	if (!Known) { if (!bHeld) Combat->UseAbility(Id, nullptr); return; }
	if (bHeld && !Combat->CanUse(*Known, float(Data->rules.buffer))) return;

	const FAelyraScene Scene(*this, *Mine);
	const double Reach = aelyra::aim::reach(*Known);
	const aelyra::aim::Seen Sees = Scene.Sees(Reach);
	AAelyraBody* Held = Target.Get();
	const uint32 Key = Held ? Held->GetCombat()->Id : 0;
	auto Go = [&](const FVector& Point) { Combat->UseAbilityAt(Id, Point); };
	// La créature visée par un coup devient la cible affichée, sauf si le joueur a choisi quelqu'un.
	auto Pick = [&]
	{
		const aelyra::aim::Choice Choice = aelyra::aim::foe(Scene.Sight, Scene.Foes, Reach, Key, bLocked, Sees);
		if (AAelyraBody* Foe = Scene.Find(Choice.key); Foe && (!bLocked || !GetTarget()))
		{
			Target = Foe;
			bLocked = false;
		}
		return Choice;
	};
	switch (aelyra::aim::need(*Known))
	{
	case Need::Nothing:
		Combat->UseAbility(Id, nullptr);
		return;
	case Need::Turn:
		return Go(Scene.Toward(aelyra::aim::facing(Scene.Sight, Scene.Foes, Key)));
	case Need::Flee:
	case Need::Ahead:
		// En marche, on part où l'on va.
		if (!Way.IsNearlyZero()) return Go(Mine->Feet() + Heading(Way) * 300);
		return Go(Scene.Toward(aelyra::aim::need(*Known) == Need::Flee ? aelyra::aim::away(Scene.Sight, Scene.Foes) : aelyra::aim::ahead(Scene.Sight)));
	case Need::Friend:
	{
		// Une aide ne vise jamais une créature. Sans personne en vue, elle est pour soi.
		const bool bRevives = FAelyraScene::Revives(*Known);
		const AAelyraCharacter* Chosen = Cast<AAelyraCharacter>(Held);
		const bool bFits = Chosen && Chosen != Mine && (bRevives || Chosen->GetCombat()->bAlive);
		Combat->UseAbility(Id, bFits ? Held : Scene.Find(aelyra::aim::ally(Scene.Sight, Scene.Friends, Reach, bRevives, Sees)));
		return;
	}
	case Need::Foe:
	{
		const aelyra::aim::Choice Choice = Pick();
		// Trop loin : un appui demande quand même, et l'écran dit pourquoi rien ne part. Un clic tenu se tait.
		if (Choice.within || !bHeld) Combat->UseAbility(Id, Scene.Find(Choice.key));
		return;
	}
	case Need::Front:
	{
		const aelyra::aim::Choice Choice = Pick();
		AAelyraBody* Foe = Scene.Find(Choice.key);
		// Une technique à longue recharge part vers sa cible ou pas du tout : le serveur la refuse sans rien prendre. Un coup simple fend l'air.
		const bool bCostly = Known->gauge_cost > 0 || Known->cooldown > 2;
		if (Foe && (Choice.within || bCostly)) { if (Choice.within || !bHeld) Combat->UseAbility(Id, Foe); }
		else if (!bHeld || !Foe) Go(Scene.Toward(Foe ? FAelyraScene::ToPoint((Foe->Feet() - Mine->Feet()).GetSafeNormal2D() * AelyraNative::Meter) : aelyra::aim::ahead(Scene.Sight)));
		return;
	}
	case Need::Ground:
	{
		AAelyraBody* Foe = bLocked && Held && FAelyraScene::IsFoe(*Held) && !FAelyraScene::Mends(*Known) ? GetTarget() : nullptr;
		if (Foe && !(FVector::Dist2D(Foe->Feet(), Mine->Feet()) - Foe->GetSimpleCollisionRadius() <= Reach * AelyraNative::Meter && Sees({Key, FAelyraScene::ToPoint(Foe->Feet())}))) Foe = nullptr;
		const FVector Point = Foe ? FVector::ZeroVector : Scene.Ground(*Known);
		if (!Foe) Foe = Scene.Under(Point, *Known);
		if (Foe) Combat->UseAbility(Id, Foe);
		else Go(Point);
		return;
	}
	}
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

void AAelyraPlayerController::Second()
{
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	const UAelyraInteractableComponent* Thing = Zone ? Zone->FindThing(Profile->With) : nullptr;
	if (Thing && Thing->Kind == EAelyraKind::Chest) return Profile->Request(TEXT("withdraw"), {TEXT("tout")});
	UAelyraEcrans* Screens = ULocalPlayer::GetSubsystem<UAelyraEcrans>(GetLocalPlayer());
	const FName Near = Profile->With.IsNone() ? FName(*FocusFinder->Current.Target) : Profile->With;
	if (!Screens || Near.IsNone()) return;
	for (const FAelyraQuestView& Quest : Profile->Journal())
	{
		const bool bHere = Quest.Npc == Near || (Near == Profile->With && Profile->Subjects.ContainsByPredicate([&Quest](const FAelyraSubject& Row) { return Row.Quest == Quest.Quest; }));
		if (Quest.Status != EAelyraQuestStatus::Active || !bHere) continue;
		const bool bLeave = Screens->GetTracked() == Quest.Quest;
		Screens->Track(bLeave ? NAME_None : Quest.Quest);
		return Tell(FText::Format(bLeave ? LOCTEXT("Untracked", "Tu ne suis plus : {0}") : LOCTEXT("Tracked", "Tu suis : {0}"), Quest.Title).ToString());
	}
}

TArray<FAelyraEntry> AAelyraPlayerController::Entries() const
{
	TArray<FAelyraEntry> Out;
	const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
	const UAelyraInteractableComponent* Thing = Zone ? Zone->FindThing(Profile->With) : nullptr;
	if (Thing && Thing->Kind == EAelyraKind::Chest)
	{
		Out.Add({LOCTEXT("PutAll", "Tout déposer"), TEXT("deposit"), {TEXT("tout")}});
		Out.Add({LOCTEXT("PutGold", "Déposer l’or"), TEXT("deposit"), {TEXT("or")}});
		Out.Add({LOCTEXT("TakeAll", "Tout reprendre"), TEXT("withdraw"), {TEXT("tout")}});
		Out.Add({LOCTEXT("TakeGold", "Reprendre l’or"), TEXT("withdraw"), {TEXT("or")}});
	}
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

// Pendant une conversation ou devant un coffre ouvert, les chiffres répondent ; le reste du temps, ils lancent une technique.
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

void AAelyraPlayerController::Refused(FName, const FString& Why) { Tell(Why); }

void AAelyraPlayerController::Tell(const FString& Text)
{
	Notice = Text;
	NoticeAt = GetWorld()->GetTimeSeconds();
}

double AAelyraPlayerController::NoticeAge() const { return GetWorld()->GetTimeSeconds() - NoticeAt; }

#undef LOCTEXT_NAMESPACE
