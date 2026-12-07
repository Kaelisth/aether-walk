#include "CairnCharacterMovement.h"

#include "CairnSimulation.h"

UCairnCharacterMovement::UCairnCharacterMovement()
{
	MaxWalkSpeed = CruiseSpeedCm;
	MaxAcceleration = 450.f;
	BrakingDecelerationWalking = 600.f;
	BrakingFrictionFactor = 1.f;
	GroundFriction = 8.f;
	bUseSeparateBrakingFriction = false;
	JumpZVelocity = 0.f;
	AirControl = 0.05f;
	RotationRate = FRotator(0.f, 0.f, 0.f);
	bOrientRotationToMovement = false;
}

void UCairnCharacterMovement::SetHurry(bool bInHurry)
{
	bHurry = bInHurry;
}

float UCairnCharacterMovement::GetMaxSpeed() const
{
	const float Base = bHurry ? HurrySpeedCm : CruiseSpeedCm;
	if (!CurrentFloor.IsWalkableFloor())
	{
		return Base;
	}

	const FVector FloorNormal = CurrentFloor.HitResult.ImpactNormal;
	if (FloorNormal.IsNearlyZero())
	{
		return Base;
	}

	const float SlopeDegrees = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(FloorNormal.Z, -1.f, 1.f)));
	const FVector Downhill = FVector(FloorNormal.X, FloorNormal.Y, 0.f).GetSafeNormal();
	const FVector Horizontal = Velocity.SizeSquared2D() > 1.f ? Velocity.GetSafeNormal2D() : FVector::ZeroVector;
	const float Uphill = Downhill.IsNearlyZero() || Horizontal.IsNearlyZero()
		? 0.f
		: FVector::DotProduct(Horizontal, -Downhill);
	return Base * CairnSlopeSpeedScale(SlopeDegrees, Uphill);
}
