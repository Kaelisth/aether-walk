#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CairnSimulation.h"
#include "CairnAtmosphereController.generated.h"

class UDirectionalLightComponent;
class USkyLightComponent;
class USkyAtmosphereComponent;
class UVolumetricCloudComponent;
class UExponentialHeightFogComponent;

UCLASS()
class CAIRN_API ACairnAtmosphereController : public AActor
{
	GENERATED_BODY()

public:
	ACairnAtmosphereController();

	void Apply(const FCairnWeatherSample& Sample, float Hours);

private:
	UPROPERTY(VisibleAnywhere, Category = "Cairn")
	TObjectPtr<UDirectionalLightComponent> Sun;

	UPROPERTY(VisibleAnywhere, Category = "Cairn")
	TObjectPtr<USkyLightComponent> SkyLight;

	UPROPERTY(VisibleAnywhere, Category = "Cairn")
	TObjectPtr<USkyAtmosphereComponent> SkyAtmosphere;

	UPROPERTY(VisibleAnywhere, Category = "Cairn")
	TObjectPtr<UVolumetricCloudComponent> Clouds;

	UPROPERTY(VisibleAnywhere, Category = "Cairn")
	TObjectPtr<UExponentialHeightFogComponent> Fog;
};
