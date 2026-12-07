#include "MaterialExpressionCairn.h"

#if WITH_EDITOR
#include "MaterialCompiler.h"
#endif

#if WITH_EDITORONLY_DATA
namespace
{
	FCustomInput CairnInput(const TCHAR* Name)
	{
		FCustomInput Input;
		Input.InputName = Name;
		return Input;
	}

	FCustomOutput CairnOutput(const TCHAR* Name, ECustomMaterialOutputType Type)
	{
		FCustomOutput Output;
		Output.OutputName = Name;
		Output.OutputType = Type;
		return Output;
	}
}
#endif

UMaterialExpressionCairnHexTiling::UMaterialExpressionCairnHexTiling()
{
#if WITH_EDITORONLY_DATA
	OutputType = CMOT_Float3;
	Description = TEXT("Cairn Hex Tiling");
	bShowOutputNameOnPin = true;
	IncludeFilePaths.Add(TEXT("/Cairn/CairnHexTiling.ush"));
	Inputs.Add(CairnInput(TEXT("UV")));
	Inputs.Add(CairnInput(TEXT("Tiling")));
	AdditionalOutputs.Add(CairnOutput(TEXT("UV0"), CMOT_Float2));
	AdditionalOutputs.Add(CairnOutput(TEXT("UV1"), CMOT_Float2));
	AdditionalOutputs.Add(CairnOutput(TEXT("UV2"), CMOT_Float2));
	RebuildOutputs();
	Code = TEXT(
		"float2 HexUV0, HexUV1, HexUV2;\n"
		"float3 HexW;\n"
		"CairnHexTile(UV, Tiling, HexUV0, HexUV1, HexUV2, HexW);\n"
		"UV0 = HexUV0;\n"
		"UV1 = HexUV1;\n"
		"UV2 = HexUV2;\n"
		"return HexW;");
#endif
}

UMaterialExpressionCairnTriplanar::UMaterialExpressionCairnTriplanar()
{
#if WITH_EDITORONLY_DATA
	OutputType = CMOT_Float3;
	Description = TEXT("Cairn Triplanar");
	bShowOutputNameOnPin = true;
	IncludeFilePaths.Add(TEXT("/Cairn/CairnTriplanar.ush"));
	Inputs.Add(CairnInput(TEXT("WorldPosition")));
	Inputs.Add(CairnInput(TEXT("WorldNormal")));
	Inputs.Add(CairnInput(TEXT("Scale")));
	Inputs.Add(CairnInput(TEXT("Sharpness")));
	AdditionalOutputs.Add(CairnOutput(TEXT("UVX"), CMOT_Float2));
	AdditionalOutputs.Add(CairnOutput(TEXT("UVY"), CMOT_Float2));
	AdditionalOutputs.Add(CairnOutput(TEXT("UVZ"), CMOT_Float2));
	RebuildOutputs();
	Code = TEXT(
		"float2 Xuv, Yuv, Zuv;\n"
		"float3 TriW;\n"
		"CairnTriplanar(WorldPosition, WorldNormal, Scale, Sharpness, Xuv, Yuv, Zuv, TriW);\n"
		"UVX = Xuv;\n"
		"UVY = Yuv;\n"
		"UVZ = Zuv;\n"
		"return TriW;");
#endif
}

UMaterialExpressionCairnDistanceBlend::UMaterialExpressionCairnDistanceBlend()
{
#if WITH_EDITORONLY_DATA
	OutputType = CMOT_Float3;
	Description = TEXT("Cairn Distance Blend");
	IncludeFilePaths.Add(TEXT("/Cairn/CairnDistanceBlend.ush"));
	Inputs.Add(CairnInput(TEXT("NearColor")));
	Inputs.Add(CairnInput(TEXT("FarColor")));
	Inputs.Add(CairnInput(TEXT("DistanceCm")));
	Inputs.Add(CairnInput(TEXT("NearCm")));
	Inputs.Add(CairnInput(TEXT("FarCm")));
	Code = TEXT("return CairnApplyDistanceBlend(NearColor, FarColor, DistanceCm, NearCm, FarCm);");
#endif
}

UMaterialExpressionCairnWetness::UMaterialExpressionCairnWetness()
{
#if WITH_EDITORONLY_DATA
	OutputType = CMOT_Float3;
	Description = TEXT("Cairn Wetness");
	bShowOutputNameOnPin = true;
	IncludeFilePaths.Add(TEXT("/Cairn/CairnWetness.ush"));
	Inputs.Add(CairnInput(TEXT("Albedo")));
	Inputs.Add(CairnInput(TEXT("Roughness")));
	Inputs.Add(CairnInput(TEXT("WorldNormal")));
	Inputs.Add(CairnInput(TEXT("Height01")));
	Inputs.Add(CairnInput(TEXT("Porosity")));
	Inputs.Add(CairnInput(TEXT("Wetness")));
	Inputs.Add(CairnInput(TEXT("PuddleAmount")));
	AdditionalOutputs.Add(CairnOutput(TEXT("RoughnessOut"), CMOT_Float1));
	AdditionalOutputs.Add(CairnOutput(TEXT("Puddle"), CMOT_Float1));
	RebuildOutputs();
	Code = TEXT(
		"float3 WetAlbedo;\n"
		"float WetRough;\n"
		"float WetPuddle;\n"
		"CairnWetness(Albedo, Roughness, WorldNormal, Height01, Porosity, Wetness, PuddleAmount, WetAlbedo, WetRough, WetPuddle);\n"
		"RoughnessOut = WetRough;\n"
		"Puddle = WetPuddle;\n"
		"return WetAlbedo;");
#endif
}

UMaterialExpressionCairnWind::UMaterialExpressionCairnWind()
{
#if WITH_EDITORONLY_DATA
	OutputType = CMOT_Float3;
	Description = TEXT("Cairn Wind");
	IncludeFilePaths.Add(TEXT("/Cairn/CairnWind.ush"));
	Inputs.Add(CairnInput(TEXT("WorldPosition")));
	Inputs.Add(CairnInput(TEXT("ObjectPosition")));
	Inputs.Add(CairnInput(TEXT("Height01")));
	Inputs.Add(CairnInput(TEXT("Strength")));
	Inputs.Add(CairnInput(TEXT("Gust")));
	Inputs.Add(CairnInput(TEXT("TimeSeconds")));
	Code = TEXT("return CairnWindOffset(WorldPosition, ObjectPosition, Height01, Strength, Gust, TimeSeconds);");
#endif
}

#if WITH_EDITOR

int32 UMaterialExpressionCairnHexTiling::Compile(FMaterialCompiler* Compiler, int32 OutputIndex)
{
	return Super::Compile(Compiler, OutputIndex);
}

void UMaterialExpressionCairnHexTiling::GetCaption(TArray<FString>& OutCaptions) const
{
	OutCaptions.Add(TEXT("Cairn Hex Tiling"));
}

int32 UMaterialExpressionCairnTriplanar::Compile(FMaterialCompiler* Compiler, int32 OutputIndex)
{
	return Super::Compile(Compiler, OutputIndex);
}

void UMaterialExpressionCairnTriplanar::GetCaption(TArray<FString>& OutCaptions) const
{
	OutCaptions.Add(TEXT("Cairn Triplanar"));
}

int32 UMaterialExpressionCairnDistanceBlend::Compile(FMaterialCompiler* Compiler, int32 OutputIndex)
{
	return Super::Compile(Compiler, OutputIndex);
}

void UMaterialExpressionCairnDistanceBlend::GetCaption(TArray<FString>& OutCaptions) const
{
	OutCaptions.Add(TEXT("Cairn Distance Blend"));
}

int32 UMaterialExpressionCairnWetness::Compile(FMaterialCompiler* Compiler, int32 OutputIndex)
{
	return Super::Compile(Compiler, OutputIndex);
}

void UMaterialExpressionCairnWetness::GetCaption(TArray<FString>& OutCaptions) const
{
	OutCaptions.Add(TEXT("Cairn Wetness"));
}

int32 UMaterialExpressionCairnWind::Compile(FMaterialCompiler* Compiler, int32 OutputIndex)
{
	return Super::Compile(Compiler, OutputIndex);
}

void UMaterialExpressionCairnWind::GetCaption(TArray<FString>& OutCaptions) const
{
	OutCaptions.Add(TEXT("Cairn Wind"));
}

#endif
