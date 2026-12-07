#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "InputActionValue.h"
#include "CairnCharacter.generated.h"

class UCineCameraComponent;
class UCairnCharacterMovement;
class UCairnFootstepComponent;
class UInputAction;
class UInputMappingContext;

UCLASS()
class CAIRN_API ACairnCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	ACairnCharacter(const FObjectInitializer& ObjectInitializer = FObjectInitializer::Get());

	virtual void PawnClientRestart() override;
	virtual void SetupPlayerInputComponent(UInputComponent* PlayerInputComponent) override;
	virtual void Tick(float DeltaSeconds) override;

	void SetPhotoMode(bool bEnabled);
	UCineCameraComponent* GetCineCamera() const { return Camera; }

	void Move(const FInputActionValue& Value);
	void Look(const FInputActionValue& Value);
	void LookRate(const FInputActionValue& Value);
	void HurryStarted(const FInputActionValue& Value);
	void HurryCompleted(const FInputActionValue& Value);
	void PhotoStarted(const FInputActionValue& Value);

private:
	void BuildInput();
	void ApplyHeadBob(float DeltaSeconds);
	float GameplayFocalLengthMm() const;

	UPROPERTY(VisibleAnywhere, Category = "Cairn")
	TObjectPtr<UCineCameraComponent> Camera;

	UPROPERTY(VisibleAnywhere, Category = "Cairn")
	TObjectPtr<UCairnFootstepComponent> Footsteps;

	UPROPERTY()
	TObjectPtr<UInputMappingContext> MappingContext;

	UPROPERTY()
	TObjectPtr<UInputAction> MoveAction;

	UPROPERTY()
	TObjectPtr<UInputAction> LookAction;

	UPROPERTY()
	TObjectPtr<UInputAction> LookRateAction;

	UPROPERTY()
	TObjectPtr<UInputAction> HurryAction;

	UPROPERTY()
	TObjectPtr<UInputAction> PhotoAction;

	FVector CameraBaseRelative = FVector::ZeroVector;
	float BobPhase = 0.f;
	bool bPhotoMode = false;

	static constexpr float SensorWidthMm = 36.f;
	static constexpr float GameplayFovDegrees = 75.f;
	static constexpr float EyeHeightCm = 164.f;
};
