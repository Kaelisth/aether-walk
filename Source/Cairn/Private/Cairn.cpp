#include "Cairn.h"

#include "Misc/Paths.h"
#include "ShaderCore.h"

DEFINE_LOG_CATEGORY(LogCairn);

void FCairnModule::StartupModule()
{
	// Virtual path /Cairn maps to the project's Shaders directory.
	// Feature .usf files are included from material expressions as /Cairn/<File>.ush.
	const FString ShaderDirectory = FPaths::Combine(FPaths::ProjectDir(), TEXT("Shaders"));
	AddShaderSourceDirectoryMapping(TEXT("/Cairn"), ShaderDirectory);
	UE_LOG(LogCairn, Log, TEXT("Shader source mapped: /Cairn -> %s"), *ShaderDirectory);
}

void FCairnModule::ShutdownModule()
{
}

IMPLEMENT_PRIMARY_GAME_MODULE(FCairnModule, Cairn, "Cairn");
