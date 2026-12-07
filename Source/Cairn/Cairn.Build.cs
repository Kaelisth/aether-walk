using UnrealBuildTool;

public class Cairn : ModuleRules
{
	public Cairn(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

		PublicDependencyModuleNames.AddRange(new string[]
		{
			"Core",
			"CoreUObject",
			"Engine",
			"InputCore",
			"EnhancedInput",
			"CinematicCamera",
			"Projects",
			"RenderCore",
			"PhysicsCore"
		});

		PrivateDependencyModuleNames.AddRange(new string[]
		{
			"Slate",
			"SlateCore",
			"Niagara",
			"MetasoundEngine",
			"DeveloperSettings"
		});

		// UMaterialExpression subclasses live in this runtime module.
		// Editor-only modules must not be linked into the cooked game target.
		if (Target.bBuildEditor)
		{
			PrivateDependencyModuleNames.AddRange(new string[]
			{
				"UnrealEd",
				"MaterialEditor"
			});
		}
	}
}
