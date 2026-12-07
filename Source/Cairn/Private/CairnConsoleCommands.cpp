#include "CairnSimulation.h"
#include "CairnWeatherSubsystem.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

namespace
{
	void CairnSetTime(const TArray<FString>& Args, UWorld* World)
	{
		if (!World || Args.Num() < 1)
		{
			return;
		}
		if (UCairnWeatherSubsystem* Weather = World->GetSubsystem<UCairnWeatherSubsystem>())
		{
			Weather->SetTimeOfDay(FCString::Atof(*Args[0]));
		}
	}

	void CairnSetWeather(const TArray<FString>& Args, UWorld* World)
	{
		if (!World || Args.Num() < 1)
		{
			return;
		}
		ECairnWeatherState State = ECairnWeatherState::Clear;
		if (!CairnWeatherFromName(Args[0], State))
		{
			return;
		}
		if (UCairnWeatherSubsystem* Weather = World->GetSubsystem<UCairnWeatherSubsystem>())
		{
			Weather->SetWeather(State);
		}
	}

	void CairnSetWetness(const TArray<FString>& Args, UWorld* World)
	{
		if (!World || Args.Num() < 1)
		{
			return;
		}
		if (UCairnWeatherSubsystem* Weather = World->GetSubsystem<UCairnWeatherSubsystem>())
		{
			Weather->SetWetness(FCString::Atof(*Args[0]));
		}
	}

	void CairnSetHeadBob(const TArray<FString>& Args)
	{
		if (Args.Num() < 1)
		{
			return;
		}
		if (IConsoleVariable* Variable = IConsoleManager::Get().FindConsoleVariable(TEXT("cairn.HeadBob")))
		{
			Variable->Set(FCString::Atof(*Args[0]), ECVF_SetByConsole);
		}
	}

	FAutoConsoleCommandWithWorldAndArgs CmdSetTime(
		TEXT("Cairn.SetTime"),
		TEXT("Set the time of day in hours. Usage: Cairn.SetTime 8.5"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&CairnSetTime));

	FAutoConsoleCommandWithWorldAndArgs CmdSetWeather(
		TEXT("Cairn.SetWeather"),
		TEXT("Set the weather. Names: Clear, Cirrus, ValleyFog, Overcast, Rain, Downpour."),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&CairnSetWeather));

	FAutoConsoleCommandWithWorldAndArgs CmdSetWetness(
		TEXT("Cairn.Wetness"),
		TEXT("Set material wetness from 0 to 1. Usage: Cairn.Wetness 0.4"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&CairnSetWetness));

	FAutoConsoleCommand CmdSetHeadBob(
		TEXT("Cairn.HeadBob"),
		TEXT("Set head-bob amplitude in centimeters. 0 disables it. Usage: Cairn.HeadBob 0.6"),
		FConsoleCommandWithArgsDelegate::CreateStatic(&CairnSetHeadBob));
}
