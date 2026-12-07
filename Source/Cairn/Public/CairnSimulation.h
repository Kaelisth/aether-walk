#pragma once

#include "CoreMinimal.h"
#include "CairnSimulation.generated.h"

UENUM(BlueprintType)
enum class ECairnWeatherState : uint8
{
	Clear UMETA(DisplayName = "Clear"),
	Cirrus UMETA(DisplayName = "Cirrus"),
	ValleyFog UMETA(DisplayName = "Valley Fog"),
	Overcast UMETA(DisplayName = "Overcast"),
	Rain UMETA(DisplayName = "Rain"),
	Downpour UMETA(DisplayName = "Downpour")
};

/** Plain weather sample. Fields match MPC_CairnWeather and the TDD lux table. */
struct CAIRN_API FCairnWeatherSample
{
	float SunLux = 120000.f;
	float CloudCoverage = 0.15f;
	float Wetness = 0.f;
	float WindMetersPerSecond = 2.f;
	float WindGust = 0.1f;
	float RainIntensity = 0.f;
	float FogDensity = 0.002f;
	float PuddleAmount = 0.f;
	float SnowAmount = 0.f;
};

/** Noon-equivalent preset. The atmosphere controller scales lux by solar elevation. */
CAIRN_API FCairnWeatherSample CairnWeatherPreset(ECairnWeatherState State);

CAIRN_API FCairnWeatherSample CairnLerpWeather(const FCairnWeatherSample& A, const FCairnWeatherSample& B, float Alpha);

/**
 * Speed scale from slope.
 * SlopeDegrees is the angle between the floor normal and world up.
 * Uphill is the horizontal move direction dotted with the uphill direction, -1 to 1.
 * Flat ground returns 1. Uphill falls toward 0.55 at 45 degrees. Downhill rises toward 1.08.
 */
CAIRN_API float CairnSlopeSpeedScale(float SlopeDegrees, float Uphill);

/** Linear albedo clamp. Matches CAIRN_ALBEDO_MIN / MAX / SNOW in CairnCommon.ush. */
CAIRN_API float CairnClampAlbedo(float LinearAlbedo, bool bSnow);

/** 0 at and below the horizon, 1 at noon. Hours are 0-24. */
CAIRN_API float CairnSunElevation01(float Hours);

/** Mild Kelvin curve. Noon is 5800. The horizon stays at 4800, not a purple grade. */
CAIRN_API float CairnSunColorTemperature(float Hours);

CAIRN_API bool CairnWeatherFromName(const FString& Name, ECairnWeatherState& OutState);
