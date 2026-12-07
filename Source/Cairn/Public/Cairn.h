#pragma once

#include "CoreMinimal.h"
#include "Modules/ModuleManager.h"

DECLARE_LOG_CATEGORY_EXTERN(LogCairn, Log, All);

/**
 * Game module. Loads at PostConfigInit so shader source is mapped before materials compile.
 * Custom material expressions live in this module; their editor compile paths stay behind WITH_EDITOR.
 */
class FCairnModule : public IModuleInterface
{
public:
	virtual void StartupModule() override;
	virtual void ShutdownModule() override;
};
