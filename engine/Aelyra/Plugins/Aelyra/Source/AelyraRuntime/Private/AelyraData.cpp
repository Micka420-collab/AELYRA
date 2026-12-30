#include "AelyraData.h"

#include "AelyraNative.h"
#include "AelyraTypes.h"
#include "HAL/FileManager.h"
#include "Interfaces/IPluginManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

namespace
{
	TSharedPtr<const aelyra::Library> Loaded;
	FString Reason;
	bool bTried = false;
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

const FString& FAelyraData::Error() { Share(); return Reason; }
void FAelyraData::Forget() { bTried = false; }

FText FAelyraData::ItemName(FName Item) { return NameOf(&aelyra::Library::items, Item); }
FText FAelyraData::NpcName(FName Npc) { return NameOf(&aelyra::Library::folk, Npc); }
FText FAelyraData::CreatureName(FName Creature) { return NameOf(&aelyra::Library::creatures, Creature); }
