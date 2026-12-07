#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "CairnPlayerController.generated.h"

class UCairnPhotoMode;

UCLASS()
class CAIRN_API ACairnPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	ACairnPlayerController();

	void TogglePhotoMode();
	UCairnPhotoMode* GetPhotoMode() const { return PhotoMode; }

private:
	UPROPERTY(VisibleAnywhere, Category = "Cairn")
	TObjectPtr<UCairnPhotoMode> PhotoMode;
};
