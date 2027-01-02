#include "AelyraData.h"

#include "AelyraNative.h"
#include "AelyraTypes.h"
#include "HAL/FileManager.h"
#include "Interfaces/IPluginManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

THIRD_PARTY_INCLUDES_START
#include "gesture/gesture.h"
THIRD_PARTY_INCLUDES_END

namespace
{
	TSharedPtr<const aelyra::Library> Loaded;
	FString Reason;
	bool bTried = false;
	TSharedPtr<const aelyra::gesture::Book> Moves;
	bool bMoved = false;
	TMap<FName, std::string> Cased;  // identifiants à majuscule ; la recherche, elle, ignore la casse

	bool Read(const FString& Path, std::string& Out)
	{
		TArray<uint8> Bytes;
		if (!FFileHelper::LoadFileToArray(Bytes, *Path, FILEREAD_Silent)) return false;
		Out.assign(reinterpret_cast<const char*>(Bytes.GetData()), size_t(Bytes.Num()));
		return true;
	}

	// Dans l'éditeur, le dossier du dépôt ; ailleurs, la copie faite à la construction.
	FString Folder()
	{
#if defined(AELYRA_LIVE_DATA)
		const FString Live = UTF8_TO_TCHAR(AELYRA_LIVE_DATA);
		if (IFileManager::Get().DirectoryExists(*Live)) return Live;
#endif
		const TSharedPtr<IPlugin> Plugin = IPluginManager::Get().FindPlugin(TEXT("Aelyra"));
		return Plugin.IsValid() ? Plugin->GetBaseDir() / TEXT("Data") : FString();
	}

	template <class T> FText NameOf(std::map<std::string, T> aelyra::Library::* Table, FName Id)
	{
		const aelyra::Library* Data = FAelyraData::Get();
		if (!Data) return FText::FromName(Id);
		const auto Row = (Data->*Table).find(AelyraNative::ToStd(Id));
		return Row == (Data->*Table).end() ? FText::FromName(Id) : FText::FromString(AelyraNative::ToString(Row->second.name));
	}
}

std::string AelyraNative::ToStd(FName Name)
{
	if (Name.IsNone()) return {};
	if (const std::string* Proper = Cased.Find(Name)) return *Proper;
	return ToStd(Name.ToString().ToLower());
}

const TSharedPtr<const aelyra::Library>& FAelyraData::Share()
{
	if (bTried) return Loaded;
	bTried = true;
	Reason.Reset();
	const FString Root = Folder();
	std::map<std::string, std::string> Tables;
	for (const char* Name : aelyra::Library::files())
	{
		const FString Path = Root / UTF8_TO_TCHAR(Name) + TEXT(".json");
		if (!Read(Path, Tables[Name])) Reason = FString::Printf(TEXT("fichier illisible : %s"), *Path);
	}
	TArray<FString> Scripts;
	IFileManager::Get().FindFiles(Scripts, *(Root / TEXT("quest_scripts")), TEXT("json"));
	for (const FString& Script : Scripts) Read(Root / TEXT("quest_scripts") / Script, Tables["quest_scripts/" + AelyraNative::ToStd(FPaths::GetBaseFilename(Script))]);

	TSharedPtr<aelyra::Library> Fresh = MakeShared<aelyra::Library>();
	std::string Why;
	if (Reason.IsEmpty() && !Fresh->load(Tables, Why)) Reason = AelyraNative::ToString(Why);
	if (Reason.IsEmpty())
	{
		Loaded = Fresh;
		Cased.Reset();
		for (const auto& Voie : Fresh->voies) Cased.Add(AelyraNative::ToName(Voie.first), Voie.first);
	}
	else UE_LOG(LogAelyra, Error, TEXT("Données de règles refusées, aucune zone ne peut s'ouvrir : %s"), *Reason);
	return Loaded;
}

const TSharedPtr<const aelyra::gesture::Book>& FAelyraData::Gestures()
{
	if (bMoved) return Moves;
	bMoved = true;
	Moves.Reset();
	// Dans l'éditeur, à côté des données du dépôt ; ailleurs, à côté de la copie du plugin.
	const FString Root = Folder(), Sheets = FPaths::GetPath(Root) / TEXT("vfx");
	std::map<std::string, std::string> Files;
	bool bRead = Read(Root / TEXT("abilities.json"), Files["abilities"]) && Read(Sheets / TEXT("squelette.json"), Files["squelette"]);
	for (const TCHAR* Set : {TEXT("gestes"), TEXT("postures")})
	{
		TArray<FString> Names;
		IFileManager::Get().FindFiles(Names, *(Sheets / Set), TEXT("json"));
		bRead &= !Names.IsEmpty();
		for (const FString& Name : Names) bRead &= Read(Sheets / Set / Name, Files[AelyraNative::ToStd(FPaths::GetBaseFilename(Name))]);
	}
	std::string Why = "fiches absentes ou illisibles";
	TSharedPtr<aelyra::gesture::Book> Fresh = MakeShared<aelyra::gesture::Book>();
	if (bRead && Fresh->load(Files, Why)) Moves = Fresh;
	else UE_LOG(LogAelyra, Warning, TEXT("Gestes refusés (%s) : %s"), *Sheets, *AelyraNative::ToString(Why));
	return Moves;
}

const FString& FAelyraData::Error() { Share(); return Reason; }
void FAelyraData::Forget() { bTried = bMoved = false; }

FText FAelyraData::ItemName(FName Item) { return NameOf(&aelyra::Library::items, Item); }
FText FAelyraData::NpcName(FName Npc) { return NameOf(&aelyra::Library::folk, Npc); }
FText FAelyraData::CreatureName(FName Creature) { return NameOf(&aelyra::Library::creatures, Creature); }
