#include "CairnGameMode.h"

#include "CairnCharacter.h"
#include "CairnPlayerController.h"

ACairnGameMode::ACairnGameMode()
{
	DefaultPawnClass = ACairnCharacter::StaticClass();
	PlayerControllerClass = ACairnPlayerController::StaticClass();
}
