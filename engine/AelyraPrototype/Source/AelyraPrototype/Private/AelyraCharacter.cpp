#include "AelyraCharacter.h"

#include "AelyraCombatRules.h"
#include "AelyraInteractable.h"
#include "AelyraPlayerState.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Controller.h"
#include "GameFramework/SpringArmComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"

AAelyraCharacter::AAelyraCharacter()
{
    GetCapsuleComponent()->InitCapsuleSize(42.0f, 96.0f);
    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = false;
    bUseControllerRotationRoll = false;

    GetCharacterMovement()->bOrientRotationToMovement = true;
    GetCharacterMovement()->RotationRate = FRotator(0.0f, 540.0f, 0.0f);
    GetCharacterMovement()->JumpZVelocity = 650.0f;
    GetCharacterMovement()->AirControl = 0.35f;
    GetCharacterMovement()->MaxWalkSpeed = 520.0f;

    CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
    CameraBoom->SetupAttachment(RootComponent);
    CameraBoom->TargetArmLength = 420.0f;
    CameraBoom->bUsePawnControlRotation = true;
    CameraBoom->SocketOffset = FVector(0.0f, 0.0f, 70.0f);

    FollowCamera = CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
    FollowCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
    FollowCamera->bUsePawnControlRotation = false;

    SetReplicates(true);
}

void AAelyraCharacter::BeginPlay()
{
    Super::BeginPlay();
    CheckpointLocation = GetActorLocation();
    if (HasAuthority())
    {
        Health = MaxHealth;
    }

    if (APlayerController* PlayerController = Cast<APlayerController>(GetController()))
    {
        if (ULocalPlayer* LocalPlayer = PlayerController->GetLocalPlayer())
        {
            if (UEnhancedInputLocalPlayerSubsystem* Subsystem = LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
            {
                if (DefaultMappingContext)
                {
                    Subsystem->AddMappingContext(DefaultMappingContext, 0);
                }
            }
        }
    }
}

float AAelyraCharacter::TakeDamage(float DamageAmount, FDamageEvent const& DamageEvent, AController* EventInstigator, AActor* DamageCauser)
{
    const float AppliedDamage = Super::TakeDamage(DamageAmount, DamageEvent, EventInstigator, DamageCauser);
    if (!HasAuthority() || bDefeated || AppliedDamage <= 0.0f)
    {
        return AppliedDamage;
    }

    Health = FMath::Clamp(Health - AppliedDamage, 0.0f, MaxHealth);
    if (Health <= 0.0f)
    {
        bDefeated = true;
        if (AAelyraPlayerState* AelyraState = Cast<AAelyraPlayerState>(GetPlayerState()))
        {
            AelyraState->ApplyDeathPenalty();
        }
        OnRep_Defeated();
        BP_OnDefeated();
        GetWorldTimerManager().SetTimer(RespawnTimer, this, &AAelyraCharacter::RespawnAtCheckpoint, 2.0f, false);
    }
    return AppliedDamage;
}

void AAelyraCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
    Super::SetupPlayerInputComponent(PlayerInputComponent);

    if (UEnhancedInputComponent* EnhancedInput = Cast<UEnhancedInputComponent>(PlayerInputComponent))
    {
        if (MoveAction) EnhancedInput->BindAction(MoveAction, ETriggerEvent::Triggered, this, &AAelyraCharacter::Move);
        if (LookAction) EnhancedInput->BindAction(LookAction, ETriggerEvent::Triggered, this, &AAelyraCharacter::Look);
        if (JumpAction) EnhancedInput->BindAction(JumpAction, ETriggerEvent::Started, this, &AAelyraCharacter::JumpStarted);
        if (AttackAction) EnhancedInput->BindAction(AttackAction, ETriggerEvent::Started, this, &AAelyraCharacter::PrimaryAttack);
        if (InteractAction) EnhancedInput->BindAction(InteractAction, ETriggerEvent::Started, this, &AAelyraCharacter::Interact);
    }

    PlayerInputComponent->BindAxis(TEXT("MoveForward"), this, &AAelyraCharacter::MoveForwardLegacy);
    PlayerInputComponent->BindAxis(TEXT("MoveRight"), this, &AAelyraCharacter::MoveRightLegacy);
    PlayerInputComponent->BindAxis(TEXT("LookRight"), this, &AAelyraCharacter::LookRightLegacy);
    PlayerInputComponent->BindAxis(TEXT("LookUp"), this, &AAelyraCharacter::LookUpLegacy);
    PlayerInputComponent->BindAction(TEXT("Jump"), IE_Pressed, this, &ACharacter::Jump);
    PlayerInputComponent->BindAction(TEXT("Jump"), IE_Released, this, &ACharacter::StopJumping);
    PlayerInputComponent->BindAction(TEXT("PrimaryAttack"), IE_Pressed, this, &AAelyraCharacter::PrimaryAttack);
    PlayerInputComponent->BindAction(TEXT("Interact"), IE_Pressed, this, &AAelyraCharacter::Interact);
}

void AAelyraCharacter::Move(const FInputActionValue& Value)
{
    const FVector2D MovementVector = Value.Get<FVector2D>();
    if (Controller)
    {
        const FRotator YawRotation(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
        AddMovementInput(FRotationMatrix(YawRotation).GetUnitAxis(EAxis::X), MovementVector.Y);
        AddMovementInput(FRotationMatrix(YawRotation).GetUnitAxis(EAxis::Y), MovementVector.X);
    }
}

void AAelyraCharacter::Look(const FInputActionValue& Value)
{
    const FVector2D LookAxis = Value.Get<FVector2D>();
    AddControllerYawInput(LookAxis.X);
    AddControllerPitchInput(LookAxis.Y);
}

void AAelyraCharacter::JumpStarted(const FInputActionValue& Value)
{
    Jump();
}

void AAelyraCharacter::MoveForwardLegacy(float Value)
{
    if (Controller && !FMath::IsNearlyZero(Value))
    {
        const FRotator YawRotation(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
        AddMovementInput(FRotationMatrix(YawRotation).GetUnitAxis(EAxis::X), Value);
    }
}

void AAelyraCharacter::MoveRightLegacy(float Value)
{
    if (Controller && !FMath::IsNearlyZero(Value))
    {
        const FRotator YawRotation(0.0f, Controller->GetControlRotation().Yaw, 0.0f);
        AddMovementInput(FRotationMatrix(YawRotation).GetUnitAxis(EAxis::Y), Value);
    }
}

void AAelyraCharacter::LookRightLegacy(float Value)
{
    AddControllerYawInput(Value);
}

void AAelyraCharacter::LookUpLegacy(float Value)
{
    AddControllerPitchInput(Value);
}

bool AAelyraCharacter::IsAttackOnCooldown() const
{
    return !AelyraRules::IsAttackReady(GetWorld()->GetTimeSeconds(), LastAttackSeconds, AttackCooldownSeconds);
}

void AAelyraCharacter::PrimaryAttack()
{
    if (HasAuthority())
    {
        PerformPrimaryAttack();
    }
    else
    {
        ServerPrimaryAttack();
    }
}

void AAelyraCharacter::ServerPrimaryAttack_Implementation()
{
    PerformPrimaryAttack();
}

void AAelyraCharacter::PerformPrimaryAttack()
{
    if (!GetWorld() || IsAttackOnCooldown())
    {
        return;
    }

    LastAttackSeconds = GetWorld()->GetTimeSeconds();
    const FVector Start = FollowCamera ? FollowCamera->GetComponentLocation() : GetActorLocation();
    const FVector End = Start + (FollowCamera ? FollowCamera->GetForwardVector() : GetActorForwardVector()) * AttackRange;
    FHitResult Hit;
    FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(AelyraAttack), false, this);
    if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Pawn, QueryParams) && Hit.GetActor() && Hit.GetActor() != this)
    {
        UGameplayStatics::ApplyDamage(Hit.GetActor(), AttackDamage, GetController(), this, UDamageType::StaticClass());
    }
}

AActor* AAelyraCharacter::FindInteractableInFront() const
{
    if (!GetWorld())
    {
        return nullptr;
    }

    const FVector Start = FollowCamera ? FollowCamera->GetComponentLocation() : GetActorLocation();
    const FVector End = Start + (FollowCamera ? FollowCamera->GetForwardVector() : GetActorForwardVector()) * InteractionRange;
    FHitResult Hit;
    FCollisionQueryParams QueryParams(SCENE_QUERY_STAT(AelyraInteract), false, this);
    if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, QueryParams) && Hit.GetActor())
    {
        if (Hit.GetActor()->GetClass()->ImplementsInterface(UAelyraInteractable::StaticClass()))
        {
            return Hit.GetActor();
        }
    }
    return nullptr;
}

void AAelyraCharacter::Interact()
{
    if (AActor* Target = FindInteractableInFront())
    {
        if (HasAuthority())
        {
            PerformInteraction(Target);
        }
        else
        {
            ServerInteract(Target);
        }
    }
}

void AAelyraCharacter::ServerInteract_Implementation(AActor* TargetActor)
{
    if (IsValid(TargetActor) && FVector::DistSquared(TargetActor->GetActorLocation(), GetActorLocation()) <= FMath::Square(InteractionRange))
    {
        PerformInteraction(TargetActor);
    }
}

void AAelyraCharacter::PerformInteraction(AActor* TargetActor)
{
    if (IsValid(TargetActor) && TargetActor->GetClass()->ImplementsInterface(UAelyraInteractable::StaticClass()))
    {
        IAelyraInteractable::Execute_Interact(TargetActor, this);
    }
}

void AAelyraCharacter::SetCheckpointHere()
{
    if (HasAuthority())
    {
        CheckpointLocation = GetActorLocation();
    }
}

void AAelyraCharacter::OnRep_Health()
{
    Health = FMath::Clamp(Health, 0.0f, MaxHealth);
}

void AAelyraCharacter::OnRep_Defeated()
{
    if (bDefeated)
    {
        GetCharacterMovement()->DisableMovement();
        SetActorEnableCollision(false);
    }
    else
    {
        GetCharacterMovement()->SetMovementMode(MOVE_Walking);
        SetActorEnableCollision(true);
    }
}

void AAelyraCharacter::RespawnAtCheckpoint()
{
    if (!HasAuthority())
    {
        return;
    }

    bDefeated = false;
    Health = MaxHealth;
    SetActorLocation(CheckpointLocation);
    OnRep_Defeated();
    BP_OnRespawned();
}

void AAelyraCharacter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AAelyraCharacter, Health);
    DOREPLIFETIME(AAelyraCharacter, bDefeated);
}

