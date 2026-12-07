#include "Misc/AutomationTest.h"
#include "CairnSimulation.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnWeatherLerpTest, "Cairn.Weather.Lerp", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FCairnWeatherLerpTest::RunTest(const FString& Parameters)
{
	const FCairnWeatherSample Clear = CairnWeatherPreset(ECairnWeatherState::Clear);
	const FCairnWeatherSample Downpour = CairnWeatherPreset(ECairnWeatherState::Downpour);
	TestEqual(TEXT("clear lux"), Clear.SunLux, 120000.f);
	TestEqual(TEXT("downpour lux"), Downpour.SunLux, 8000.f);
	TestEqual(TEXT("downpour wetness"), Downpour.Wetness, 1.f);

	const FCairnWeatherSample Start = CairnLerpWeather(Clear, Downpour, 0.f);
	const FCairnWeatherSample Mid = CairnLerpWeather(Clear, Downpour, 0.5f);
	const FCairnWeatherSample End = CairnLerpWeather(Clear, Downpour, 1.f);
	TestEqual(TEXT("alpha 0 stays clear"), Start.Wetness, 0.f);
	TestEqual(TEXT("alpha 1 reaches downpour"), End.RainIntensity, 1.f);
	TestEqual(TEXT("mid wetness"), Mid.Wetness, 0.5f, 0.001f);
	TestEqual(TEXT("mid wind"), Mid.WindMetersPerSecond, 8.f, 0.001f);
	TestEqual(TEXT("clamp above 1"), CairnLerpWeather(Clear, Downpour, 2.f).CloudCoverage, 1.f, 0.001f);

	ECairnWeatherState Parsed = ECairnWeatherState::Clear;
	TestTrue(TEXT("parse fog alias"), CairnWeatherFromName(TEXT("fog"), Parsed) && Parsed == ECairnWeatherState::ValleyFog);
	TestFalse(TEXT("reject unknown"), CairnWeatherFromName(TEXT("purple"), Parsed));
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnSlopeScaleTest, "Cairn.Movement.SlopeScale", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FCairnSlopeScaleTest::RunTest(const FString& Parameters)
{
	TestEqual(TEXT("flat"), CairnSlopeSpeedScale(0.f, 1.f), 1.f, 0.001f);
	TestTrue(TEXT("uphill slows"), CairnSlopeSpeedScale(30.f, 1.f) < 0.75f);
	TestTrue(TEXT("downhill does not slow"), CairnSlopeSpeedScale(30.f, -1.f) > 1.f);
	TestTrue(TEXT("downhill stays slight"), CairnSlopeSpeedScale(45.f, -1.f) <= 1.08f + KINDA_SMALL_NUMBER);
	TestEqual(TEXT("45 uphill floor"), CairnSlopeSpeedScale(45.f, 1.f), 0.55f, 0.001f);
	TestEqual(TEXT("sideways is flat speed"), CairnSlopeSpeedScale(40.f, 0.f), 1.f, 0.001f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FCairnAlbedoClampTest, "Cairn.Shading.AlbedoClamp", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FCairnAlbedoClampTest::RunTest(const FString& Parameters)
{
	TestEqual(TEXT("floor"), CairnClampAlbedo(0.001f, false), 0.02f, 0.0001f);
	TestEqual(TEXT("mid stays"), CairnClampAlbedo(0.18f, false), 0.18f, 0.0001f);
	TestEqual(TEXT("rock cap"), CairnClampAlbedo(0.99f, false), 0.90f, 0.0001f);
	TestEqual(TEXT("snow cap"), CairnClampAlbedo(0.99f, true), 0.92f, 0.0001f);
	TestTrue(TEXT("noon elevation"), CairnSunElevation01(12.f) > 0.99f);
	TestEqual(TEXT("night elevation"), CairnSunElevation01(2.f), 0.f, 0.0001f);
	TestTrue(TEXT("horizon is not candlelight"), CairnSunColorTemperature(6.f) >= 4800.f);
	TestTrue(TEXT("noon is daylight"), CairnSunColorTemperature(12.f) > 5700.f && CairnSunColorTemperature(12.f) < 5900.f);
	return true;
}

#endif
