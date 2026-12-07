#pragma once

#include "CoreMinimal.h"
#include "Materials/MaterialExpressionCustom.h"
#include "MaterialExpressionCairn.generated.h"

UCLASS(collapsecategories, hidecategories = Object, meta = (DisplayName = "Cairn Hex Tiling"))
class CAIRN_API UMaterialExpressionCairnHexTiling : public UMaterialExpressionCustom
{
	GENERATED_BODY()

public:
	UMaterialExpressionCairnHexTiling();

#if WITH_EDITOR
	virtual int32 Compile(FMaterialCompiler* Compiler, int32 OutputIndex) override;
	virtual void GetCaption(TArray<FString>& OutCaptions) const override;
#endif
};

UCLASS(collapsecategories, hidecategories = Object, meta = (DisplayName = "Cairn Triplanar"))
class CAIRN_API UMaterialExpressionCairnTriplanar : public UMaterialExpressionCustom
{
	GENERATED_BODY()

public:
	UMaterialExpressionCairnTriplanar();

#if WITH_EDITOR
	virtual int32 Compile(FMaterialCompiler* Compiler, int32 OutputIndex) override;
	virtual void GetCaption(TArray<FString>& OutCaptions) const override;
#endif
};

UCLASS(collapsecategories, hidecategories = Object, meta = (DisplayName = "Cairn Distance Blend"))
class CAIRN_API UMaterialExpressionCairnDistanceBlend : public UMaterialExpressionCustom
{
	GENERATED_BODY()

public:
	UMaterialExpressionCairnDistanceBlend();

#if WITH_EDITOR
	virtual int32 Compile(FMaterialCompiler* Compiler, int32 OutputIndex) override;
	virtual void GetCaption(TArray<FString>& OutCaptions) const override;
#endif
};

UCLASS(collapsecategories, hidecategories = Object, meta = (DisplayName = "Cairn Wetness"))
class CAIRN_API UMaterialExpressionCairnWetness : public UMaterialExpressionCustom
{
	GENERATED_BODY()

public:
	UMaterialExpressionCairnWetness();

#if WITH_EDITOR
	virtual int32 Compile(FMaterialCompiler* Compiler, int32 OutputIndex) override;
	virtual void GetCaption(TArray<FString>& OutCaptions) const override;
#endif
};

UCLASS(collapsecategories, hidecategories = Object, meta = (DisplayName = "Cairn Wind"))
class CAIRN_API UMaterialExpressionCairnWind : public UMaterialExpressionCustom
{
	GENERATED_BODY()

public:
	UMaterialExpressionCairnWind();

#if WITH_EDITOR
	virtual int32 Compile(FMaterialCompiler* Compiler, int32 OutputIndex) override;
	virtual void GetCaption(TArray<FString>& OutCaptions) const override;
#endif
};
