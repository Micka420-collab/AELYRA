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
		PrivateDependencyModuleNames.AddRange(new[] { "CoreOnline", "Projects", "NavigationSystem", "Niagara", "RenderCore" });
		// Écrans : fiches JSON construites par UAelyraEcran.
		PublicDependencyModuleNames.AddRange(new[] { "UMG", "Slate", "SlateCore" });
		// Réglages : manette branchée et mémoire de la carte graphique.
		PrivateDependencyModuleNames.AddRange(new[] { "ApplicationCore", "RHI" });

		// Voix : prise vers le relais, micro, casque, codec.
		PrivateDependencyModuleNames.AddRange(new[] { "Sockets", "AudioCaptureCore", "AudioMixer" });
		AddEngineThirdPartyPrivateStaticDependencies(Target, "libOpus");
		// native/voice refuse une libOpus plus ancienne que la 1.1.4. Celle d'Unreal 5.9 pour Windows ne dit pas son numéro : il se
		// lit sur son dossier. Ailleurs, le moteur en est resté à la 1.1, et la voix reste fermée.
		if (Target.Platform == UnrealTargetPlatform.Win64 && Target.Architecture == UnrealArch.X64 && Directory.Exists(Path.Combine(EngineDirectory, "Source", "ThirdParty", "libOpus", "opus-1.3.1-12")))
		{
			PrivateDefinitions.Add("AELYRA_OPUS_VERSION=\"1.3.1\"");
		}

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
		// Sans eux, les écrans s'ouvriraient vides ou sans leur police, sans que la construction ne dise rien.
		foreach (string Needed in new[] { "catalogue.json", "images.json", "polices/Alegreya-Medium.ttf" })
		{
			if (!File.Exists(Path.Combine(Shared, "design", "interface", Needed))) throw new BuildException("AELYRA : il manque design/interface/" + Needed + ". Voir tools/interface/images.py.");
		}
		// Fiches des écrans et des effets, écrites par leurs équipes : copiées à côté du plugin quand elles existent.
		foreach (string Extra in new[] { "interface", "vfx" })
		{
			string From = Path.Combine(Shared, "design", Extra);
			if (!Directory.Exists(From)) continue;
			foreach (string Source in Directory.GetFiles(From, "*", SearchOption.AllDirectories))
			{
				string Name = Extra == "interface" ? "Interface" : Extra;
				RuntimeDependencies.Add(Path.Combine("$(PluginDir)", Name, Path.GetRelativePath(From, Source)), Source, StagedFileType.UFS);
				ExternalDependencies.Add(Source);
			}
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
