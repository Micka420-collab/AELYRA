#include "AelyraPrototype.h"

#include "Modules/ModuleManager.h"

void FAelyraPrototypeModule::StartupModule()
{
    UE_LOG(LogTemp, Log, TEXT("Aelyra Prototype module started."));
}

void FAelyraPrototypeModule::ShutdownModule()
{
    UE_LOG(LogTemp, Log, TEXT("Aelyra Prototype module stopped."));
}

IMPLEMENT_PRIMARY_GAME_MODULE(FAelyraPrototypeModule, AelyraPrototype, "AelyraPrototype");
