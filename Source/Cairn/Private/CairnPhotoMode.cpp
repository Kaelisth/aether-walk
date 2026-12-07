#include "CairnPhotoMode.h"

#include "CairnCharacter.h"
#include "CairnWeatherSubsystem.h"
#include "CineCameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SSlider.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

class SCairnPhotoPanel : public SCompoundWidget
{
public:
	SLATE_BEGIN_ARGS(SCairnPhotoPanel) {}
		SLATE_ARGUMENT(TWeakObjectPtr<UCairnPhotoMode>, PhotoMode)
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs)
	{
		PhotoMode = InArgs._PhotoMode;
		const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle("Regular", 11);
		const FLinearColor Ink(0.86f, 0.84f, 0.78f, 1.f);

		ChildSlot
		[
			SNew(SOverlay)
			+ SOverlay::Slot()
			.HAlign(HAlign_Left)
			.VAlign(VAlign_Top)
			.Padding(FMargin(24.f, 24.f, 0.f, 0.f))
			[
				SNew(SBox)
				.WidthOverride(360.f)
				[
				SNew(SBorder)
				.BorderBackgroundColor(FLinearColor(0.02f, 0.025f, 0.028f, 0.82f))
				.Padding(FMargin(16.f))
				[
					SNew(SVerticalBox)
					+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 0.f, 0.f, 10.f)
					[
						SNew(STextBlock).Text(FText::FromString(TEXT("Cairn"))).Font(FCoreStyle::GetDefaultFontStyle("Regular", 18)).ColorAndOpacity(Ink)
					]
					+ SVerticalBox::Slot().AutoHeight()[Row(TEXT("Focal length"), 23.5f, 135.f, 50.f, Font, [this](float V) { OnFocal(V); })]
					+ SVerticalBox::Slot().AutoHeight()[Row(TEXT("Aperture"), 2.f, 16.f, 8.f, Font, [this](float V) { OnAperture(V); })]
					+ SVerticalBox::Slot().AutoHeight()[Row(TEXT("Exposure"), -3.f, 3.f, 0.f, Font, [this](float V) { OnExposure(V); })]
					+ SVerticalBox::Slot().AutoHeight()[Row(TEXT("Shutter"), 1.f / 1000.f, 1.f / 30.f, 1.f / 125.f, Font, [this](float V) { OnShutter(V); })]
					+ SVerticalBox::Slot().AutoHeight()[Row(TEXT("Focus cm"), 50.f, 20000.f, 800.f, Font, [this](float V) { OnFocus(V); })]
					+ SVerticalBox::Slot().AutoHeight()[Row(TEXT("Sun hours"), 0.f, 24.f, 8.f, Font, [this](float V) { OnSun(V); })]
					+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 8.f, 0.f, 4.f)
					[
						SNew(STextBlock).Text(FText::FromString(TEXT("Weather"))).Font(Font).ColorAndOpacity(Ink)
					]
					+ SVerticalBox::Slot().AutoHeight()[WeatherRow()]
					+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 12.f, 0.f, 0.f)
					[
						SNew(SButton)
						.OnClicked(this, &SCairnPhotoPanel::OnClose)
						[
							SNew(STextBlock).Text(FText::FromString(TEXT("Close"))).Font(Font).ColorAndOpacity(Ink)
						]
					]
				]
				]
			]
		];
	}

private:
	TSharedRef<SWidget> Row(const TCHAR* Label, float Min, float Max, float Value, const FSlateFontInfo& Font, TFunction<void(float)> Handler)
	{
		return SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(STextBlock).Text(FText::FromString(Label)).Font(Font).ColorAndOpacity(FLinearColor(0.86f, 0.84f, 0.78f))
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 2.f, 0.f, 8.f)
			[
				SNew(SSlider)
				.MinValue(Min)
				.MaxValue(Max)
				.Value(Value)
				.OnValueChanged(FOnFloatValueChanged::CreateLambda([Handler](float NewValue) { Handler(NewValue); }))
			];
	}

	TSharedRef<SWidget> WeatherButton(const TCHAR* Label, ECairnWeatherState Weather)
	{
		return SNew(SButton)
			.OnClicked(FOnClicked::CreateLambda([this, Weather]()
			{
				if (UCairnPhotoMode* Mode = PhotoMode.Get())
				{
					Mode->SetWeather(Weather);
				}
				return FReply::Handled();
			}))
			[
				SNew(STextBlock)
				.Text(FText::FromString(Label))
				.Font(FCoreStyle::GetDefaultFontStyle("Regular", 10))
			];
	}

	TSharedRef<SWidget> WeatherRow()
	{
		return SNew(SVerticalBox)
			+ SVerticalBox::Slot().AutoHeight()
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot()[WeatherButton(TEXT("Clear"), ECairnWeatherState::Clear)]
				+ SHorizontalBox::Slot()[WeatherButton(TEXT("Cirrus"), ECairnWeatherState::Cirrus)]
				+ SHorizontalBox::Slot()[WeatherButton(TEXT("Fog"), ECairnWeatherState::ValleyFog)]
			]
			+ SVerticalBox::Slot().AutoHeight().Padding(0.f, 4.f, 0.f, 0.f)
			[
				SNew(SHorizontalBox)
				+ SHorizontalBox::Slot()[WeatherButton(TEXT("Overcast"), ECairnWeatherState::Overcast)]
				+ SHorizontalBox::Slot()[WeatherButton(TEXT("Rain"), ECairnWeatherState::Rain)]
				+ SHorizontalBox::Slot()[WeatherButton(TEXT("Downpour"), ECairnWeatherState::Downpour)]
			];
	}

	void OnFocal(float Value) { if (UCairnPhotoMode* Mode = PhotoMode.Get()) { Mode->SetFocalLengthMm(Value); } }
	void OnAperture(float Value) { if (UCairnPhotoMode* Mode = PhotoMode.Get()) { Mode->SetAperture(Value); } }
	void OnExposure(float Value) { if (UCairnPhotoMode* Mode = PhotoMode.Get()) { Mode->SetExposureCompensation(Value); } }
	void OnShutter(float Value) { if (UCairnPhotoMode* Mode = PhotoMode.Get()) { Mode->SetShutterSeconds(Value); } }
	void OnFocus(float Value) { if (UCairnPhotoMode* Mode = PhotoMode.Get()) { Mode->SetFocusDistanceCm(Value); } }
	void OnSun(float Value) { if (UCairnPhotoMode* Mode = PhotoMode.Get()) { Mode->SetSunHours(Value); } }

	FReply OnClose()
	{
		if (UCairnPhotoMode* Mode = PhotoMode.Get())
		{
			Mode->Toggle();
		}
		return FReply::Handled();
	}

	TWeakObjectPtr<UCairnPhotoMode> PhotoMode;
};

UCairnPhotoMode::UCairnPhotoMode()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false;
}

void UCairnPhotoMode::Toggle()
{
	if (bOpen)
	{
		Close();
	}
	else
	{
		Open();
	}
}

void UCairnPhotoMode::Open()
{
	if (bOpen)
	{
		return;
	}
	bOpen = true;
	SetComponentTickEnabled(true);
	if (APlayerController* PC = Cast<APlayerController>(GetOwner()))
	{
		PC->SetShowMouseCursor(true);
		FInputModeGameAndUI Mode;
		Mode.SetHideCursorDuringCapture(false);
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		PC->SetInputMode(Mode);
		if (ACairnCharacter* Character = Cast<ACairnCharacter>(PC->GetPawn()))
		{
			Character->SetPhotoMode(true);
		}
	}
	if (GEngine && GEngine->GameViewport)
	{
		Panel = SNew(SCairnPhotoPanel).PhotoMode(this);
		GEngine->GameViewport->AddViewportWidgetContent(Panel.ToSharedRef(), 50);
	}
	ApplyCamera();
}

void UCairnPhotoMode::Close()
{
	if (!bOpen)
	{
		return;
	}
	bOpen = false;
	SetComponentTickEnabled(false);
	if (Panel.IsValid() && GEngine && GEngine->GameViewport)
	{
		GEngine->GameViewport->RemoveViewportWidgetContent(Panel.ToSharedRef());
	}
	Panel.Reset();
	if (APlayerController* PC = Cast<APlayerController>(GetOwner()))
	{
		PC->SetShowMouseCursor(false);
		PC->SetInputMode(FInputModeGameOnly());
		if (ACairnCharacter* Character = Cast<ACairnCharacter>(PC->GetPawn()))
		{
			Character->SetPhotoMode(false);
		}
	}
}

void UCairnPhotoMode::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (bOpen)
	{
		ApplyCamera();
	}
}

void UCairnPhotoMode::SetFocalLengthMm(float Millimeters) { FocalLengthMm = FMath::Clamp(Millimeters, 23.5f, 135.f); }
void UCairnPhotoMode::SetAperture(float FStop) { Aperture = FMath::Clamp(FStop, 1.4f, 16.f); }
void UCairnPhotoMode::SetExposureCompensation(float EV) { ExposureCompensation = FMath::Clamp(EV, -3.f, 3.f); }
void UCairnPhotoMode::SetShutterSeconds(float Seconds) { ShutterSeconds = FMath::Clamp(Seconds, 1.f / 1000.f, 1.f / 30.f); }
void UCairnPhotoMode::SetFocusDistanceCm(float Centimeters) { FocusDistanceCm = FMath::Clamp(Centimeters, 30.f, 50000.f); }

void UCairnPhotoMode::SetSunHours(float Hours)
{
	if (UWorld* World = GetWorld())
	{
		if (UCairnWeatherSubsystem* Weather = World->GetSubsystem<UCairnWeatherSubsystem>())
		{
			Weather->SetTimeOfDay(Hours);
		}
	}
}

void UCairnPhotoMode::SetWeather(ECairnWeatherState Weather)
{
	if (UWorld* World = GetWorld())
	{
		if (UCairnWeatherSubsystem* Subsystem = World->GetSubsystem<UCairnWeatherSubsystem>())
		{
			Subsystem->SetWeather(Weather);
		}
	}
}

float UCairnPhotoMode::ShutterToMotionBlur(float Seconds) const
{
	return FMath::GetMappedRangeValueClamped(FVector2D(1.f / 1000.f, 1.f / 30.f), FVector2D(0.02f, 1.f), Seconds);
}

void UCairnPhotoMode::ApplyCamera()
{
	APlayerController* PC = Cast<APlayerController>(GetOwner());
	ACairnCharacter* Character = PC ? Cast<ACairnCharacter>(PC->GetPawn()) : nullptr;
	UCineCameraComponent* Camera = Character ? Character->GetCineCamera() : nullptr;
	if (!Camera)
	{
		return;
	}

	Camera->CurrentFocalLength = FocalLengthMm;
	Camera->CurrentAperture = Aperture;
	Camera->FocusSettings.FocusMethod = ECameraFocusMethod::Manual;
	Camera->FocusSettings.ManualFocusDistance = FocusDistanceCm;
	Camera->PostProcessSettings.bOverride_AutoExposureBias = true;
	Camera->PostProcessSettings.AutoExposureBias = ExposureCompensation;
	Camera->PostProcessSettings.bOverride_MotionBlurAmount = true;
	Camera->PostProcessSettings.MotionBlurAmount = ShutterToMotionBlur(ShutterSeconds);
	Camera->PostProcessBlendWeight = 1.f;
}
