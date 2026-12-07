#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "CairnSimulation.h"
#include "CairnPhotoMode.generated.h"

class UCineCameraComponent;

UCLASS(ClassGroup = (Cairn), meta = (BlueprintSpawnableComponent))
class CAIRN_API UCairnPhotoMode : public UActorComponent
{
	GENERATED_BODY()

public:
	UCairnPhotoMode();

	void Toggle();
	bool IsOpen() const { return bOpen; }

	void SetFocalLengthMm(float Millimeters);
	void SetAperture(float FStop);
	void SetExposureCompensation(float EV);
	void SetShutterSeconds(float Seconds);
	void SetFocusDistanceCm(float Centimeters);
	void SetSunHours(float Hours);
	void SetWeather(ECairnWeatherState Weather);

	float GetFocalLengthMm() const { return FocalLengthMm; }
	float GetAperture() const { return Aperture; }
	float GetExposureCompensation() const { return ExposureCompensation; }
	float GetShutterSeconds() const { return ShutterSeconds; }
	float GetFocusDistanceCm() const { return FocusDistanceCm; }

protected:
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

private:
	void Open();
	void Close();
	void ApplyCamera();
	float ShutterToMotionBlur(float Seconds) const;

	bool bOpen = false;
	float FocalLengthMm = 50.f;
	float Aperture = 8.f;
	float ExposureCompensation = 0.f;
	float ShutterSeconds = 1.f / 125.f;
	float FocusDistanceCm = 800.f;

	TSharedPtr<class SCairnPhotoPanel> Panel;
};
