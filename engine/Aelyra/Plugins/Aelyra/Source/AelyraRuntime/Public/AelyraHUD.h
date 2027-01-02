// Affichage d'essai, en texte et en barres. L'interface du jeu est un autre chantier ; celle-ci montre que tout ce qu'elle lira existe.
#pragma once
#include "GameFramework/HUD.h"
#include "AelyraHUD.generated.h"

UCLASS()
class AELYRARUNTIME_API AAelyraHUD : public AHUD
{
	GENERATED_BODY()
public:
	virtual void DrawHUD() override;

private:
	void DrawVoice();
	void Bar(float X, float Y, float Width, float Height, float Share, const FLinearColor& Color, const FString& Label);
	void Line(const FString& Text, float X, float& Y, const FLinearColor& Color = FLinearColor::White, float Size = 1);
};
