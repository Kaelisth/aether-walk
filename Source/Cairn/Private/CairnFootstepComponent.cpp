#include "CairnFootstepComponent.h"

#include "Cairn.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace
{
	const TCHAR* SurfaceSoundPaths[UCairnFootstepComponent::SurfaceCount] = {
		TEXT("/Game/Audio/Footsteps/MS_Footstep_Gravel.MS_Footstep_Gravel"),
		TEXT("/Game/Audio/Footsteps/MS_Footstep_WetMud.MS_Footstep_WetMud"),
		TEXT("/Game/Audio/Footsteps/MS_Footstep_Grass.MS_Footstep_Grass"),
		TEXT("/Game/Audio/Footsteps/MS_Footstep_ShallowWater.MS_Footstep_ShallowWater"),
		TEXT("/Game/Audio/Footsteps/MS_Footstep_Wood.MS_Footstep_Wood"),
		TEXT("/Game/Audio/Footsteps/MS_Footstep_Snow.MS_Footstep_Snow"),
		TEXT("/Game/Audio/Footsteps/MS_Footstep_Rock.MS_Footstep_Rock"),
		TEXT("/Game/Audio/Footsteps/MS_Footstep_Needles.MS_Footstep_Needles")
	};
}

UCairnFootstepComponent::UCairnFootstepComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	Attenuation = CreateDefaultSubobject<USoundAttenuation>(TEXT("FootstepAttenuation"));
	Attenuation->Attenuation.bAttenuate = true;
	Attenuation->Attenuation.bSpatialize = true;
	Attenuation->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
	Attenuation->Attenuation.FalloffDistance = 1800.f;
	Attenuation->Attenuation.AttenuationShapeExtents = FVector(40.f);
}

void UCairnFootstepComponent::BeginPlay()
{
	Super::BeginPlay();
	Sounds.SetNum(SurfaceCount);
	for (int32 Index = 0; Index < SurfaceCount; ++Index)
	{
		Sounds[Index] = LoadObject<USoundBase>(nullptr, SurfaceSoundPaths[Index]);
	}
}

int32 UCairnFootstepComponent::SurfaceIndexFromType(EPhysicalSurface Surface) const
{
	switch (Surface)
	{
	case SurfaceType1: return 0;
	case SurfaceType2: return 1;
	case SurfaceType3: return 2;
	case SurfaceType4: return 3;
	case SurfaceType5: return 4;
	case SurfaceType6: return 5;
	case SurfaceType7: return 6;
	case SurfaceType8: return 7;
	default: return 2;
	}
}

void UCairnFootstepComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	const ACharacter* Character = Cast<ACharacter>(GetOwner());
	if (!Character || !Character->GetCharacterMovement() || !Character->GetCharacterMovement()->IsMovingOnGround())
	{
		DistanceCm = 0.f;
		return;
	}

	const float Speed = Character->GetVelocity().Size2D();
	if (Speed < 20.f)
	{
		return;
	}

	DistanceCm += Speed * DeltaTime;
	if (DistanceCm >= StepLengthCm)
	{
		DistanceCm = 0.f;
		PlayStep();
	}
}

void UCairnFootstepComponent::PlayStep()
{
	AActor* Owner = GetOwner();
	UWorld* World = GetWorld();
	if (!Owner || !World)
	{
		return;
	}

	const FVector Start = Owner->GetActorLocation();
	const FVector End = Start - FVector(0.f, 0.f, 160.f);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CairnFootstep), false, Owner);
	Params.bReturnPhysicalMaterial = true;
	FHitResult Hit;
	EPhysicalSurface Surface = SurfaceType_Default;
	if (World->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params))
	{
		if (const UPhysicalMaterial* Material = Hit.PhysMaterial.Get())
		{
			Surface = Material->SurfaceType;
		}
	}

	const int32 Index = SurfaceIndexFromType(Surface);
	USoundBase* Sound = Sounds.IsValidIndex(Index) ? Sounds[Index].Get() : nullptr;
	if (!Sound)
	{
		if (!bLoggedMissing)
		{
			bLoggedMissing = true;
			UE_LOG(LogCairn, Verbose, TEXT("Footstep sound is not imported yet for surface %d. Expected /Game/Audio/Footsteps/MS_Footstep_*."), static_cast<int32>(Surface));
		}
		return;
	}

	const float Hash = FMath::Frac(static_cast<float>(StepIndex) * 0.754877f);
	++StepIndex;
	const float Pitch = FMath::Lerp(0.96f, 1.04f, Hash);
	const float Volume = FMath::GetMappedRangeValueClamped(FVector2D(20.f, 260.f), FVector2D(0.35f, 1.f), Owner->GetVelocity().Size2D());
	UGameplayStatics::PlaySoundAtLocation(this, Sound, Hit.bBlockingHit ? Hit.ImpactPoint : Start, Volume, Pitch, 0.f, Attenuation);
}
