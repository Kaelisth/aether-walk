#include "CairnWeatherSubsystem.h"

#include "Cairn.h"
#include "CairnAtmosphereController.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"

const TCHAR* UCairnWeatherSubsystem::ParameterCollectionPath = TEXT("/Game/Art/Materials/MPC_CairnWeather.MPC_CairnWeather");

void UCairnWeatherSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	BlendTo = CairnWeatherPreset(TargetWeather);
	BlendFrom = BlendTo;
	Current = BlendTo;
	EnsureAtmosphere();
	PushParameters();
}

void UCairnWeatherSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (BlendAlpha < 1.f)
	{
		BlendAlpha = FMath::Clamp(BlendAlpha + DeltaTime * 0.05f, 0.f, 1.f);
		Current = CairnLerpWeather(BlendFrom, BlendTo, BlendAlpha);
	}
	EnsureAtmosphere();
	PushParameters();
}

TStatId UCairnWeatherSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UCairnWeatherSubsystem, STATGROUP_Tickables);
}

void UCairnWeatherSubsystem::SetWeather(ECairnWeatherState NewWeather)
{
	TargetWeather = NewWeather;
	BlendFrom = Current;
	BlendTo = CairnWeatherPreset(NewWeather);
	BlendAlpha = 0.f;
}

void UCairnWeatherSubsystem::SetTimeOfDay(float Hours)
{
	TimeOfDayHours = FMath::Fmod(Hours, 24.f);
	if (TimeOfDayHours < 0.f)
	{
		TimeOfDayHours += 24.f;
	}
}

void UCairnWeatherSubsystem::SetWetness(float Wetness)
{
	const float Clamped = FMath::Clamp(Wetness, 0.f, 1.f);
	Current.Wetness = Clamped;
	BlendFrom.Wetness = Clamped;
	BlendTo.Wetness = Clamped;
}

void UCairnWeatherSubsystem::EnsureAtmosphere()
{
	UWorld* World = GetWorld();
	if (!World || Atmosphere.IsValid())
	{
		return;
	}

	for (TActorIterator<ACairnAtmosphereController> It(World); It; ++It)
	{
		Atmosphere = *It;
		return;
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.Name = TEXT("CairnAtmosphere");
	Atmosphere = World->SpawnActor<ACairnAtmosphereController>(ACairnAtmosphereController::StaticClass(), FTransform::Identity, Params);
}

void UCairnWeatherSubsystem::PushParameters()
{
	if (ACairnAtmosphereController* Sky = Atmosphere.Get())
	{
		Sky->Apply(Current, TimeOfDayHours);
	}

	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	UMaterialParameterCollection* Collection = LoadObject<UMaterialParameterCollection>(nullptr, ParameterCollectionPath);
	if (!Collection)
	{
		return;
	}

	UMaterialParameterCollectionInstance* Instance = World->GetParameterCollectionInstance(Collection);
	if (!Instance)
	{
		return;
	}

	Instance->SetScalarParameterValue(TEXT("Wetness"), Current.Wetness);
	Instance->SetScalarParameterValue(TEXT("RainIntensity"), Current.RainIntensity);
	Instance->SetScalarParameterValue(TEXT("WindStrength"), Current.WindMetersPerSecond);
	Instance->SetScalarParameterValue(TEXT("WindGust"), Current.WindGust);
	Instance->SetScalarParameterValue(TEXT("PuddleAmount"), Current.PuddleAmount);
	Instance->SetScalarParameterValue(TEXT("SnowAmount"), Current.SnowAmount);
	Instance->SetScalarParameterValue(TEXT("FogDensity"), Current.FogDensity);
	Instance->SetScalarParameterValue(TEXT("CloudCoverage"), Current.CloudCoverage);
	Instance->SetScalarParameterValue(TEXT("TimeOfDayHours"), TimeOfDayHours);
}
