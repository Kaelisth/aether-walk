#pragma once

#include "CoreMinimal.h"
#include "CairnSimulation.h"
#include "Subsystems/WorldSubsystem.h"
#include "CairnWeatherSubsystem.generated.h"

class ACairnAtmosphereController;

UCLASS()
class CAIRN_API UCairnWeatherSubsystem : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;
	virtual bool IsTickableInEditor() const override { return false; }

	void SetWeather(ECairnWeatherState NewWeather);
	void SetTimeOfDay(float Hours);
	void SetWetness(float Wetness);

	ECairnWeatherState GetWeather() const { return TargetWeather; }
	float GetTimeOfDay() const { return TimeOfDayHours; }
	const FCairnWeatherSample& GetCurrentSample() const { return Current; }

	static const TCHAR* ParameterCollectionPath;

private:
	void EnsureAtmosphere();
	void PushParameters();

	ECairnWeatherState TargetWeather = ECairnWeatherState::ValleyFog;
	FCairnWeatherSample BlendFrom;
	FCairnWeatherSample BlendTo;
	FCairnWeatherSample Current;
	float BlendAlpha = 1.f;
	float TimeOfDayHours = 8.f;
	TWeakObjectPtr<ACairnAtmosphereController> Atmosphere;
};
