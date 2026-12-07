#include "CairnPlayerController.h"

#include "CairnPhotoMode.h"

ACairnPlayerController::ACairnPlayerController()
{
	bShowMouseCursor = false;
	PhotoMode = CreateDefaultSubobject<UCairnPhotoMode>(TEXT("PhotoMode"));
}

void ACairnPlayerController::TogglePhotoMode()
{
	if (IsLocalController() && PhotoMode)
	{
		PhotoMode->Toggle();
	}
}
