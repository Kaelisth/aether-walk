#include "CairnAtmosphereController.h"

#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/VolumetricCloudComponent.h"

ACairnAtmosphereController::ACairnAtmosphereController()
{
	PrimaryActorTick.bCanEverTick = false;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	Sun->SetupAttachment(Root);
	Sun->SetMobility(EComponentMobility::Movable);
	Sun->bAtmosphereSunLight = true;
	Sun->AtmosphereSunLightIndex = 0;
	Sun->SetCastShadows(true);
	Sun->LightSourceAngle = 0.5357f;
	Sun->bEnableLightShaftBloom = false;
	Sun->bUseTemperature = true;
	Sun->Temperature = 5200.f;
	Sun->SetIntensity(45000.f);
	Sun->SetWorldRotation(FRotator(-30.f, 0.f, 0.f));

	SkyLight = CreateDefaultSubobject<USkyLightComponent>(TEXT("SkyLight"));
	SkyLight->SetupAttachment(Root);
	SkyLight->SetMobility(EComponentMobility::Movable);
	SkyLight->SourceType = SLS_CapturedScene;
	SkyLight->bRealTimeCapture = true;
	SkyLight->SetIntensity(1.f);

	SkyAtmosphere = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("SkyAtmosphere"));
	SkyAtmosphere->SetupAttachment(Root);

	Clouds = CreateDefaultSubobject<UVolumetricCloudComponent>(TEXT("Clouds"));
	Clouds->SetupAttachment(Root);
	Clouds->SetLayerBottomAltitude(1.4f);
	Clouds->SetLayerHeight(3.5f);

	Fog = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Fog"));
	Fog->SetupAttachment(Root);
	Fog->SetMobility(EComponentMobility::Movable);
	Fog->bEnableVolumetricFog = true;
	Fog->SetFogDensity(0.015f);
	Fog->SetFogHeightFalloff(0.2f);
	Fog->VolumetricFogDistance = 600000.f;
	Fog->VolumetricFogAlbedo = FColor(214, 218, 216);
}

void ACairnAtmosphereController::Apply(const FCairnWeatherSample& Sample, float Hours)
{
	const float Elevation = CairnSunElevation01(Hours);
	const float Lux = Elevation > 0.02f ? Sample.SunLux * Elevation : 0.3f;
	const float Solar = FMath::Clamp((FMath::Fmod(Hours + 24.f, 24.f) - 6.f) / 12.f, 0.f, 1.f);
	const float Pitch = FMath::Lerp(0.f, -180.f, Solar);

	Sun->SetWorldRotation(FRotator(Pitch, 0.f, 0.f));
	Sun->SetIntensity(Lux);
	Sun->SetTemperature(CairnSunColorTemperature(Hours));
	Sun->SetUseTemperature(true);

	Fog->SetFogDensity(Sample.FogDensity);
	Fog->SetFogInscatteringColor(Sample.RainIntensity > 0.2f ? FLinearColor(0.62f, 0.64f, 0.63f) : FLinearColor(0.78f, 0.82f, 0.84f));
}
