using System.IO;
using UnrealBuildTool;

public class AelyraRuntime : ModuleRules
{
	public AelyraRuntime(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		// Les règles sont des fichiers .cpp complets, inclus un par un : les regrouper ferait se heurter leurs noms privés.
		bUseUnity = false;
		// Mêmes arrondis dans l'éditeur, en jeu et dans les traces de référence.
		FPSemantics = FPSemanticsMode.Precise;

		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "NetCore", "InputCore", "EnhancedInput", "AIModule", "DeveloperSettings" });
		PrivateDependencyModuleNames.AddRange(new[] { "CoreOnline", "Projects", "NavigationSystem", "Niagara" });
		// Écrans : fiches JSON construites par UAelyraEcran.
		PublicDependencyModuleNames.AddRange(new[] { "UMG", "Slate", "SlateCore" });

		// Règles et données viennent du dépôt. Copié ailleurs par tools/unreal/pack_plugin.py, le plugin les porte dans Shared/.
		string Shared = FindShared();
		PrivateIncludePaths.Add(Path.Combine(Shared, "native"));
		string Data = Path.Combine(Shared, "design", "data");
		foreach (string Pattern in new[] { "*.json", "quest_scripts/*.json" })
		{
			string Folder = Path.GetDirectoryName(Path.Combine(Data, Pattern));
			foreach (string Source in Directory.GetFiles(Folder, "*.json"))
			{
				RuntimeDependencies.Add(Path.Combine("$(PluginDir)", "Data", Path.GetRelativePath(Data, Source)), Source, StagedFileType.UFS);
				ExternalDependencies.Add(Source);
			}
		}
		// Fiches d'écran, catalogue, liste des images et polices. Les textures passent par la cuisson, comme tout autre contenu.
		string Sheets = Path.Combine(Shared, "design", "interface");
		foreach (string Needed in new[] { "catalogue.json", "images.json", "polices/Alegreya-Medium.ttf" })
		{
			// Sans eux, les écrans s'ouvriraient vides ou sans leur police, sans que la construction ne dise rien.
			if (!File.Exists(Path.Combine(Sheets, Needed))) throw new BuildException("AELYRA : il manque design/interface/" + Needed + ". Voir tools/interface/images.py.");
		}
		foreach (string Source in Directory.GetFiles(Sheets, "*", SearchOption.AllDirectories))
		{
			RuntimeDependencies.Add(Path.Combine("$(PluginDir)", "Interface", Path.GetRelativePath(Sheets, Source)), Source, StagedFileType.UFS);
			ExternalDependencies.Add(Source);
		}
		// Dans l'éditeur, les données du dépôt sont lues sur place : une règle changée se voit sans recompiler.
		if (Target.bBuildEditor)
		{
			PrivateDefinitions.Add("AELYRA_LIVE_DATA=\"" + Data.Replace('\\', '/') + "\"");
		}
	}

	private string FindShared()
	{
		for (DirectoryInfo At = new DirectoryInfo(ModuleDirectory); At != null; At = At.Parent)
		{
			if (File.Exists(Path.Combine(At.FullName, "native", "zone", "realm.h"))) return At.FullName;
		}
		string Packed = Path.GetFullPath(Path.Combine(ModuleDirectory, "..", "..", "Shared"));
		if (File.Exists(Path.Combine(Packed, "native", "zone", "realm.h"))) return Packed;
		throw new BuildException("AELYRA : règles introuvables. Attendu native/zone/realm.h dans un dossier parent, ou Shared/ à côté de Source/.");
	}
}
