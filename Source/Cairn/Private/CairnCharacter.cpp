#include "CairnCharacter.h"

#include "CairnCharacterMovement.h"
#include "CairnFootstepComponent.h"
#include "CairnPlayerController.h"
#include "Camera/CameraComponent.h"
#include "CineCameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "EnhancedInputComponent.h"
#include "InputActionValue.h"
#include "EnhancedInputSubsystems.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputModifiers.h"
#include "InputTriggers.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"

namespace
{
	TAutoConsoleVariable<float> CVarCairnHeadBob(
		TEXT("cairn.HeadBob"),
		0.6f,
		TEXT("Head-bob amplitude in centimeters. 0 disables bob."),
		ECVF_Default);
}

ACairnCharacter::ACairnCharacter(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer.SetDefaultSubobjectClass<UCairnCharacterMovement>(ACharacter::CharacterMovementComponentName))
{
	PrimaryActorTick.bCanEverTick = true;
	bUseControllerRotationPitch = false;
	bUseControllerRotationYaw = true;
	bUseControllerRotationRoll = false;

	GetCapsuleComponent()->InitCapsuleSize(34.f, 90.f);

	GetMesh()->SetVisibility(false);
	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	Camera = CreateDefaultSubobject<UCineCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(GetCapsuleComponent());
	Camera->bUsePawnControlRotation = true;
	CameraBaseRelative = FVector(0.f, 0.f, EyeHeightCm - 90.f);
	Camera->SetRelativeLocation(CameraBaseRelative);
	Camera->SetFieldOfView(GameplayFovDegrees);
	Camera->Filmback.SensorWidth = SensorWidthMm;
	Camera->Filmback.SensorHeight = 24.f;
	Camera->CurrentFocalLength = GameplayFocalLengthMm();
	Camera->CurrentAperture = 8.f;
	Camera->FocusSettings.FocusMethod = ECameraFocusMethod::Manual;
	Camera->FocusSettings.ManualFocusDistance = 800.f;

	Footsteps = CreateDefaultSubobject<UCairnFootstepComponent>(TEXT("Footsteps"));
	BuildInput();
}

float ACairnCharacter::GameplayFocalLengthMm() const
{
	const float HalfRadians = FMath::DegreesToRadians(GameplayFovDegrees * 0.5f);
	return SensorWidthMm / (2.f * FMath::Tan(HalfRadians));
}

void ACairnCharacter::BuildInput()
{
	MappingContext = CreateDefaultSubobject<UInputMappingContext>(TEXT("IMC_Cairn"));
	MoveAction = CreateDefaultSubobject<UInputAction>(TEXT("IA_Move"));
	LookAction = CreateDefaultSubobject<UInputAction>(TEXT("IA_Look"));
	LookRateAction = CreateDefaultSubobject<UInputAction>(TEXT("IA_LookRate"));
	HurryAction = CreateDefaultSubobject<UInputAction>(TEXT("IA_Hurry"));
	PhotoAction = CreateDefaultSubobject<UInputAction>(TEXT("IA_PhotoMode"));

	MoveAction->ValueType = EInputActionValueType::Axis2D;
	LookAction->ValueType = EInputActionValueType::Axis2D;
	LookRateAction->ValueType = EInputActionValueType::Axis2D;
	HurryAction->ValueType = EInputActionValueType::Boolean;
	PhotoAction->ValueType = EInputActionValueType::Boolean;

	auto AddSwizzle = [this](const TCHAR* Name)
	{
		UInputModifierSwizzleAxis* Swizzle = CreateDefaultSubobject<UInputModifierSwizzleAxis>(Name);
		Swizzle->Order = EInputAxisSwizzle::YXZ;
		return Swizzle;
	};
	auto AddNegate = [this](const TCHAR* Name, bool bX, bool bY)
	{
		UInputModifierNegate* Negate = CreateDefaultSubobject<UInputModifierNegate>(Name);
		Negate->bX = bX;
		Negate->bY = bY;
		Negate->bZ = false;
		return Negate;
	};

	{
		FEnhancedActionKeyMapping& W = MappingContext->MapKey(MoveAction, EKeys::W);
		W.Modifiers.Add(AddSwizzle(TEXT("MoveW_Swizzle")));
	}
	{
		FEnhancedActionKeyMapping& S = MappingContext->MapKey(MoveAction, EKeys::S);
		S.Modifiers.Add(AddSwizzle(TEXT("MoveS_Swizzle")));
		S.Modifiers.Add(AddNegate(TEXT("MoveS_Negate"), true, true));
	}
	MappingContext->MapKey(MoveAction, EKeys::D);
	{
		FEnhancedActionKeyMapping& A = MappingContext->MapKey(MoveAction, EKeys::A);
		A.Modifiers.Add(AddNegate(TEXT("MoveA_Negate"), true, false));
	}

	UInputModifierDeadZone* MoveDeadZone = CreateDefaultSubobject<UInputModifierDeadZone>(TEXT("MoveDeadZone"));
	MoveDeadZone->LowerThreshold = 0.12f;
	MoveDeadZone->UpperThreshold = 1.f;
	MoveDeadZone->Type = EDeadZoneType::Axial;
	FEnhancedActionKeyMapping& StickMove = MappingContext->MapKey(MoveAction, EKeys::Gamepad_Left2D);
	StickMove.Modifiers.Add(MoveDeadZone);

	{
		FEnhancedActionKeyMapping& Mouse = MappingContext->MapKey(LookAction, EKeys::Mouse2D);
		Mouse.Modifiers.Add(AddNegate(TEXT("LookMouse_NegateY"), false, true));
	}

	UInputModifierDeadZone* LookDeadZone = CreateDefaultSubobject<UInputModifierDeadZone>(TEXT("LookDeadZone"));
	LookDeadZone->LowerThreshold = 0.08f;
	LookDeadZone->UpperThreshold = 1.f;
	LookDeadZone->Type = EDeadZoneType::Axial;
	FEnhancedActionKeyMapping& StickLook = MappingContext->MapKey(LookRateAction, EKeys::Gamepad_Right2D);
	StickLook.Modifiers.Add(LookDeadZone);
	StickLook.Modifiers.Add(AddNegate(TEXT("LookStick_NegateY"), false, true));

	MappingContext->MapKey(HurryAction, EKeys::LeftShift);
	MappingContext->MapKey(HurryAction, EKeys::Gamepad_LeftTrigger);

	{
		FEnhancedActionKeyMapping& Photo = MappingContext->MapKey(PhotoAction, EKeys::P);
		UInputTriggerPressed* Pressed = CreateDefaultSubobject<UInputTriggerPressed>(TEXT("PhotoPressed"));
		Photo.Triggers.Add(Pressed);
	}
	MappingContext->MapKey(PhotoAction, EKeys::Gamepad_Special_Right);
}

void ACairnCharacter::PawnClientRestart()
{
	Super::PawnClientRestart();
	if (APlayerController* PC = Cast<APlayerController>(GetController()))
	{
		if (ULocalPlayer* LocalPlayer = PC->GetLocalPlayer())
		{
			if (UEnhancedInputLocalPlayerSubsystem* Subsystem = LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
			{
				Subsystem->RemoveMappingContext(MappingContext);
				Subsystem->AddMappingContext(MappingContext, 0);
			}
		}
	}
}

void ACairnCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	if (UEnhancedInputComponent* Enhanced = Cast<UEnhancedInputComponent>(PlayerInputComponent))
	{
		Enhanced->BindAction(MoveAction, ETriggerEvent::Triggered, this, &ACairnCharacter::Move);
		Enhanced->BindAction(LookAction, ETriggerEvent::Triggered, this, &ACairnCharacter::Look);
		Enhanced->BindAction(LookRateAction, ETriggerEvent::Triggered, this, &ACairnCharacter::LookRate);
		Enhanced->BindAction(HurryAction, ETriggerEvent::Started, this, &ACairnCharacter::HurryStarted);
		Enhanced->BindAction(HurryAction, ETriggerEvent::Completed, this, &ACairnCharacter::HurryCompleted);
		Enhanced->BindAction(PhotoAction, ETriggerEvent::Started, this, &ACairnCharacter::PhotoStarted);
	}
}

void ACairnCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	ApplyHeadBob(DeltaSeconds);
}

void ACairnCharacter::SetPhotoMode(bool bEnabled)
{
	bPhotoMode = bEnabled;
	if (!bEnabled && Camera)
	{
		Camera->SetRelativeLocation(CameraBaseRelative);
		Camera->SetRelativeRotation(FRotator::ZeroRotator);
		Camera->CurrentFocalLength = GameplayFocalLengthMm();
		Camera->CurrentAperture = 8.f;
		Camera->PostProcessSettings.bOverride_AutoExposureBias = false;
		Camera->PostProcessSettings.bOverride_MotionBlurAmount = false;
	}
}

void ACairnCharacter::Move(const FInputActionValue& Value)
{
	if (bPhotoMode)
	{
		return;
	}
	const FVector2D Axis = Value.Get<FVector2D>();
	const FRotator Yaw(0.f, GetControlRotation().Yaw, 0.f);
	const FRotationMatrix Basis(Yaw);
	AddMovementInput(Basis.GetUnitAxis(EAxis::X), Axis.Y);
	AddMovementInput(Basis.GetUnitAxis(EAxis::Y), Axis.X);
}

void ACairnCharacter::Look(const FInputActionValue& Value)
{
	if (bPhotoMode)
	{
		return;
	}
	const FVector2D Axis = Value.Get<FVector2D>();
	AddControllerYawInput(Axis.X);
	AddControllerPitchInput(Axis.Y);
}

void ACairnCharacter::LookRate(const FInputActionValue& Value)
{
	if (bPhotoMode)
	{
		return;
	}
	const float DeltaSeconds = GetWorld() ? GetWorld()->GetDeltaSeconds() : 0.f;
	const FVector2D Axis = Value.Get<FVector2D>();
	constexpr float DegreesPerSecond = 90.f;
	AddControllerYawInput(Axis.X * DegreesPerSecond * DeltaSeconds);
	AddControllerPitchInput(Axis.Y * DegreesPerSecond * DeltaSeconds);
}

void ACairnCharacter::HurryStarted(const FInputActionValue& Value)
{
	(void)Value;
	if (UCairnCharacterMovement* CairnMovement = Cast<UCairnCharacterMovement>(GetCharacterMovement()))
	{
		CairnMovement->SetHurry(true);
	}
}

void ACairnCharacter::HurryCompleted(const FInputActionValue& Value)
{
	(void)Value;
	if (UCairnCharacterMovement* CairnMovement = Cast<UCairnCharacterMovement>(GetCharacterMovement()))
	{
		CairnMovement->SetHurry(false);
	}
}

void ACairnCharacter::PhotoStarted(const FInputActionValue& Value)
{
	(void)Value;
	if (ACairnPlayerController* CairnPC = Cast<ACairnPlayerController>(GetController()))
	{
		CairnPC->TogglePhotoMode();
	}
}

void ACairnCharacter::ApplyHeadBob(float DeltaSeconds)
{
	if (!Camera || bPhotoMode)
	{
		return;
	}

	const float AmplitudeCm = CVarCairnHeadBob.GetValueOnGameThread();
	const float Speed = GetVelocity().Size2D();
	if (AmplitudeCm <= KINDA_SMALL_NUMBER || Speed < 20.f)
	{
		BobPhase = 0.f;
		Camera->SetRelativeLocation(CameraBaseRelative);
		Camera->SetRelativeRotation(FRotator::ZeroRotator);
		return;
	}

	constexpr float StepLengthCm = 72.f;
	BobPhase += DeltaSeconds * (Speed / StepLengthCm) * 2.f * PI;
	const float Vertical = FMath::Sin(BobPhase) * AmplitudeCm;
	const float Lateral = FMath::Cos(BobPhase * 0.5f) * AmplitudeCm * 0.35f;
	const float Pitch = FMath::Sin(BobPhase) * 0.15f * FMath::Clamp(AmplitudeCm / 0.6f, 0.f, 1.f);
	Camera->SetRelativeLocation(CameraBaseRelative + FVector(0.f, Lateral, Vertical));
	Camera->SetRelativeRotation(FRotator(Pitch, 0.f, 0.f));
}
