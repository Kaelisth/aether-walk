#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "CairnFootstepComponent.generated.h"

class USoundAttenuation;

UCLASS(ClassGroup = (Cairn), meta = (BlueprintSpawnableComponent))
class CAIRN_API UCairnFootstepComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UCairnFootstepComponent();

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	static constexpr int32 SurfaceCount = 8;

private:
	int32 SurfaceIndexFromType(EPhysicalSurface Surface) const;
	void PlayStep();

	UPROPERTY()
	TObjectPtr<USoundAttenuation> Attenuation;

	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> Sounds;

	float DistanceCm = 0.f;
	int32 StepIndex = 0;
	bool bLoggedMissing = false;

	static constexpr float StepLengthCm = 72.f;
};
