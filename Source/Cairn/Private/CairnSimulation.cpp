#include "CairnSimulation.h"

namespace
{
	float LerpField(float A, float B, float Alpha)
	{
		return FMath::Lerp(A, B, Alpha);
	}
}

FCairnWeatherSample CairnWeatherPreset(ECairnWeatherState State)
{
	FCairnWeatherSample Sample;
	switch (State)
	{
	case ECairnWeatherState::Clear:
		Sample = {120000.f, 0.15f, 0.f, 2.f, 0.10f, 0.f, 0.002f, 0.f, 0.f};
		break;
	case ECairnWeatherState::Cirrus:
		Sample = {110000.f, 0.35f, 0.f, 4.f, 0.20f, 0.f, 0.003f, 0.f, 0.f};
		break;
	case ECairnWeatherState::ValleyFog:
		Sample = {90000.f, 0.25f, 0.15f, 1.f, 0.05f, 0.f, 0.015f, 0.05f, 0.f};
		break;
	case ECairnWeatherState::Overcast:
		Sample = {35000.f, 0.85f, 0.25f, 5.f, 0.35f, 0.f, 0.008f, 0.10f, 0.f};
		break;
	case ECairnWeatherState::Rain:
		Sample = {18000.f, 0.95f, 0.65f, 8.f, 0.55f, 0.55f, 0.020f, 0.45f, 0.f};
		break;
	case ECairnWeatherState::Downpour:
		Sample = {8000.f, 1.f, 1.f, 14.f, 0.85f, 1.f, 0.035f, 1.f, 0.f};
		break;
	default:
		break;
	}
	return Sample;
}

FCairnWeatherSample CairnLerpWeather(const FCairnWeatherSample& A, const FCairnWeatherSample& B, float Alpha)
{
	const float T = FMath::Clamp(Alpha, 0.f, 1.f);
	FCairnWeatherSample Out;
	Out.SunLux = LerpField(A.SunLux, B.SunLux, T);
	Out.CloudCoverage = LerpField(A.CloudCoverage, B.CloudCoverage, T);
	Out.Wetness = LerpField(A.Wetness, B.Wetness, T);
	Out.WindMetersPerSecond = LerpField(A.WindMetersPerSecond, B.WindMetersPerSecond, T);
	Out.WindGust = LerpField(A.WindGust, B.WindGust, T);
	Out.RainIntensity = LerpField(A.RainIntensity, B.RainIntensity, T);
	Out.FogDensity = LerpField(A.FogDensity, B.FogDensity, T);
	Out.PuddleAmount = LerpField(A.PuddleAmount, B.PuddleAmount, T);
	Out.SnowAmount = LerpField(A.SnowAmount, B.SnowAmount, T);
	return Out;
}

float CairnSlopeSpeedScale(float SlopeDegrees, float Uphill)
{
	const float Grade = FMath::Clamp(SlopeDegrees / 45.f, 0.f, 1.f);
	const float Facing = FMath::Clamp(Uphill, -1.f, 1.f);
	if (Facing >= 0.f)
	{
		return FMath::Lerp(1.f, 0.55f, Grade * Facing);
	}
	return FMath::Lerp(1.f, 1.08f, Grade * -Facing);
}

float CairnClampAlbedo(float LinearAlbedo, bool bSnow)
{
	const float Upper = bSnow ? 0.92f : 0.90f;
	return FMath::Clamp(LinearAlbedo, 0.02f, Upper);
}

float CairnSunElevation01(float Hours)
{
	const float Wrapped = FMath::Fmod(Hours, 24.f);
	const float SafeHours = Wrapped < 0.f ? Wrapped + 24.f : Wrapped;
	const float Solar = (SafeHours - 6.f) / 12.f;
	if (Solar <= 0.f || Solar >= 1.f)
	{
		return 0.f;
	}
	return FMath::Sin(Solar * PI);
}

float CairnSunColorTemperature(float Hours)
{
	return FMath::Lerp(4800.f, 5800.f, CairnSunElevation01(Hours));
}

bool CairnWeatherFromName(const FString& Name, ECairnWeatherState& OutState)
{
	const FString Key = Name.TrimStartAndEnd().ToLower();
	if (Key == TEXT("clear")) { OutState = ECairnWeatherState::Clear; return true; }
	if (Key == TEXT("cirrus")) { OutState = ECairnWeatherState::Cirrus; return true; }
	if (Key == TEXT("valleyfog") || Key == TEXT("fog")) { OutState = ECairnWeatherState::ValleyFog; return true; }
	if (Key == TEXT("overcast")) { OutState = ECairnWeatherState::Overcast; return true; }
	if (Key == TEXT("rain")) { OutState = ECairnWeatherState::Rain; return true; }
	if (Key == TEXT("downpour")) { OutState = ECairnWeatherState::Downpour; return true; }
	return false;
}
