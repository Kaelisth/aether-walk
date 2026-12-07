#pragma once

#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "CairnCharacterMovement.generated.h"

UCLASS()
class CAIRN_API UCairnCharacterMovement : public UCharacterMovementComponent
{
	GENERATED_BODY()

public:
	UCairnCharacterMovement();

	void SetHurry(bool bInHurry);

	static constexpr float CruiseSpeedCm = 145.f;
	static constexpr float HurrySpeedCm = 260.f;

	virtual float GetMaxSpeed() const override;

private:
	bool bHurry = false;
};
