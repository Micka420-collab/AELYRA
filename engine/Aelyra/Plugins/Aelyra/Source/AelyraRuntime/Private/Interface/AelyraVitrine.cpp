// Vitrine : montre chaque écran dans le vrai moteur avec des données enregistrées, le photographie et mesure ce qu'il coûte.
//
//   Aelyra.Vitrine DOSSIER [Écran…] [quitter]
//
// DOSSIER contient un <Écran>.json par écran, écrit par tools/interface/vitrine.mjs : ce que la page d'essai a donné à l'écran en
// l'ouvrant. Les photos et `mesures.json` vont dans Saved/Vitrine. Aucun serveur n'est joué : chaque demande est refusée, et le
// profil du joueur n'est ni lu ni changé. Absente du jeu publié.
#include "Interface/AelyraEcrans.h"

#if !UE_BUILD_SHIPPING

#include "AelyraNative.h"
#include "AelyraTypes.h"
#include "Engine/LocalPlayer.h"
#include "Engine/Texture2D.h"
#include "Containers/Ticker.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Interface/AelyraEcran.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "UnrealClient.h"

THIRD_PARTY_INCLUDES_START
#include "combat/json.h"
#include "interface/ui.h"
THIRD_PARTY_INCLUDES_END

using AelyraNative::ToStd;
using AelyraNative::ToString;

namespace
{
	constexpr double Settle = 2.0, Patience = 20.0;              // entrées en scène finies ; images ou photo attendues, en secondes
	constexpr int32 Sample = 120;                                // images mesurées par écran

	struct FTour
	{
		TWeakObjectPtr<UAelyraEcrans> Host;
		FString From, To;
		TArray<FName> Left;
		FName Now;
		TArray<double> Ends;                                     // fin de chaque image mesurée
		double Since = 0;
		bool bQuit = false, bShot = false, bAlone = true;
		int32 Failed = 0;
		FString Report;
	};

	// La durée du milieu : une image lente pendant un chargement ne fausse pas la mesure.
	double Middle(const TArray<double>& Ends)
	{
		TArray<double> Each;
		for (int32 At = 1; At < Ends.Num(); ++At) Each.Add((Ends[At] - Ends[At - 1]) * 1000);
		Each.Sort();
		return Each.IsEmpty() ? 0 : Each[Each.Num() / 2];
	}

	bool Step(FTour& Tour)
	{
		UAelyraEcrans* Host = Tour.Host.Get();
		if (!Host) return false;
		const double Time = FPlatformTime::Seconds(), Spent = Time - Tour.Since;
		if (Tour.bAlone)                                         // d'abord le monde sans écran, pour savoir ce que l'écran ajoute
		{
			if (Spent > Settle) Tour.Ends.Add(Time);
			if (Tour.Ends.Num() <= Sample) return true;
			Tour.Report = FString::Printf(TEXT("{\n  \"monde_seul_ms\": %.3f,\n  \"ecrans\": {"), Middle(Tour.Ends));
			Tour.bAlone = false;
			Tour.Now = NAME_None;
		}
		else if (!Tour.Now.IsNone())
		{
			const FString Photo = Tour.To / Tour.Now.ToString() + TEXT(".png");
			if (!Tour.bShot)
			{
				if ((Host->IsLoading() && Spent < Patience) || Spent < Settle) return true;
				Tour.Ends.Add(Time);
				if (Tour.Ends.Num() <= Sample) return true;
				int64 Bytes = 0;
				const int32 Images = Host->Weigh(Bytes);
				const bool bWhole = !Host->IsLoading() && Host->GetCurrent() == Tour.Now;
				Tour.Failed += bWhole ? 0 : 1;
				const FString Row = FString::Printf(TEXT("\"%s\": {\"ms\": %.3f, \"images\": %d, \"images_mo\": %.1f, \"complet\": %s}"),
					*Tour.Now.ToString(), Middle(Tour.Ends), Images, double(Bytes) / (1024 * 1024), bWhole ? TEXT("true") : TEXT("false"));
				Tour.Report += (Tour.Report.EndsWith(TEXT("{")) ? TEXT("\n    ") : TEXT(",\n    ")) + Row;
				UE_LOG(LogAelyra, Display, TEXT("Vitrine : %s"), *Row);
				IFileManager::Get().Delete(*Photo, false, true, true);
				FScreenshotRequest::RequestScreenshot(Photo, true, false);
				Tour.bShot = true;
				Tour.Since = Time;
				return true;
			}
			const bool bThere = Spent > 0.5 && IFileManager::Get().FileExists(*Photo) && !FScreenshotRequest::IsScreenshotRequested();
			if (!bThere && Spent < Patience) return true;
			if (!bThere) { ++Tour.Failed; UE_LOG(LogAelyra, Error, TEXT("Vitrine : pas de photo de %s"), *Tour.Now.ToString()); }
			Host->Exhibit(FString(), NAME_None);
			Tour.Now = NAME_None;
			return true;                                         // une image sans écran entre deux
		}
		if (!Tour.Left.IsEmpty())
		{
			Tour.Now = Tour.Left[0];
			Tour.Left.RemoveAt(0);
			Tour.Ends.Reset();
			Tour.bShot = false;
			Tour.Since = Time;
			if (!Host->Exhibit(Tour.From, Tour.Now)) { ++Tour.Failed; UE_LOG(LogAelyra, Error, TEXT("Vitrine : l'écran %s ne s'ouvre pas"), *Tour.Now.ToString()); Tour.Now = NAME_None; }
			return true;
		}
		Tour.Report += FString::Printf(TEXT("\n  },\n  \"defauts\": %d\n}\n"), Tour.Failed);
		FFileHelper::SaveStringToFile(Tour.Report, *(Tour.To / TEXT("mesures.json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
		UE_LOG(LogAelyra, Display, TEXT("Vitrine finie, %d défaut(s) : %s"), Tour.Failed, *FPaths::ConvertRelativePathToFull(Tour.To));
		if (Tour.bQuit) FPlatformMisc::RequestExit(false);
		return false;
	}

	void Start(const TArray<FString>& Args, UWorld* World)
	{
		TSharedRef<FTour> Tour = MakeShared<FTour>();
		Tour->To = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Vitrine"));
		for (const FString& Arg : Args)
		{
			if (Tour->From.IsEmpty()) Tour->From = Arg;
			else if (Arg == TEXT("quitter")) Tour->bQuit = true;
			else Tour->Left.Add(FName(*Arg));
		}
		if (Tour->From.IsEmpty()) { UE_LOG(LogAelyra, Error, TEXT("Aelyra.Vitrine DOSSIER [Écran…] [quitter]")); return; }
		if (Tour->Left.IsEmpty())
		{
			TArray<FString> Files;
			IFileManager::Get().FindFiles(Files, *(Tour->From / TEXT("*.json")), true, false);
			Files.Sort();
			for (const FString& File : Files) Tour->Left.Add(FName(*FPaths::GetBaseFilename(File)));
		}
		if (Tour->Left.IsEmpty()) { UE_LOG(LogAelyra, Error, TEXT("Vitrine : aucun écran enregistré dans %s"), *Tour->From); return; }
		IFileManager::Get().MakeDirectory(*Tour->To, true);
		Tour->Since = FPlatformTime::Seconds();
		// Lancée par -ExecCmds, la commande passe avant l'arrivée du joueur : elle l'attend.
		FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([Tour, Place = TWeakObjectPtr<UWorld>(World)](float)
		{
			if (Tour->Host.IsValid()) return Step(*Tour);
			const APlayerController* Player = Place.IsValid() ? Place->GetFirstPlayerController() : nullptr;
			Tour->Host = Player ? ULocalPlayer::GetSubsystem<UAelyraEcrans>(Player->GetLocalPlayer()) : nullptr;
			const bool bLate = !Tour->Host.IsValid() && FPlatformTime::Seconds() - Tour->Since > Patience;
			if (bLate) UE_LOG(LogAelyra, Error, TEXT("Vitrine : aucun joueur dans cette carte"));
			if (Tour->Host.IsValid()) Tour->Since = FPlatformTime::Seconds();
			if (bLate && Tour->bQuit) FPlatformMisc::RequestExit(false);
			return !bLate;
		}));
	}

	FAutoConsoleCommandWithWorldAndArgs Command(TEXT("Aelyra.Vitrine"), TEXT("Photographie les écrans avec des données enregistrées : DOSSIER [Écran…] [quitter]"),
		FConsoleCommandWithWorldAndArgsDelegate::CreateStatic(&Start));
}

bool UAelyraEcrans::Exhibit(const FString& Folder, FName Screen)
{
	Close();
	// Un écran rempli d'essai ne resservira pas au jeu : l'un et l'autre repartent de neuf.
	Made.Empty();
	Stage.Empty();
	if (Screen.IsNone()) return true;
	Stage = Folder / Screen.ToString() + TEXT(".json");
	if (Open(Screen)) return true;
	Stage.Empty();
	Made.Empty();
	return false;
}

// Rejoue l'enregistrement, dans l'ordre. Une donnée refusée arrête tout : l'écran et la page d'essai ne seraient plus les mêmes.
bool UAelyraEcrans::FillStage(aelyra::ui::Screen& Page)
{
	TArray<uint8> Bytes;
	aelyra::Json Data;
	if (!FFileHelper::LoadFileToArray(Bytes, *Stage) || !aelyra::JsonReader::parse(std::string(reinterpret_cast<const char*>(Bytes.GetData()), size_t(Bytes.Num())), Data))
	{
		UE_LOG(LogAelyra, Error, TEXT("Vitrine : enregistrement illisible, %s"), *Stage);
		return false;
	}
	StageHour = int64(Data["heure"].num()) - int64(FPlatformTime::Seconds());
	Page.clock(static_cast<long long>(Data["heure"].num()));
	for (const aelyra::Json& Row : Data["dits"].items)
		if (Row.items.size() != 2 || !Page.feed(Row.items[0].str(), Row.items[1]))
		{
			UE_LOG(LogAelyra, Error, TEXT("Vitrine : donnée « %s » refusée, %s"), Row.items.empty() ? TEXT("?") : *ToString(Row.items[0].str()), *Stage);
			return false;
		}
	return true;
}

int32 UAelyraEcrans::Weigh(int64& Bytes) const
{
	int32 Count = 0;
	Bytes = 0;
	for (const TPair<FString, TObjectPtr<UTexture2D>>& Row : Textures)
		if (Row.Value) { ++Count; Bytes += Row.Value->CalcTextureMemorySizeEnum(TMC_ResidentMips); }
	return Count;
}

#endif
