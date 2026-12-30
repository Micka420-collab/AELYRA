// Les deux widgets que l'UMG d'origine ne fournit pas tels quels : une image de fiche et un champ de saisie.
#pragma once
#include "Components/Widget.h"
#include "Fonts/SlateFontInfo.h"

THIRD_PARTY_INCLUDES_START
#include "interface/layout.h"
THIRD_PARTY_INCLUDES_END

#include "AelyraEcranParts.generated.h"

class SAelyraEcranPicture;
class SEditableText;
class UTexture2D;

// Ce qu'une image de fiche dessine. Les bords d'une image étirable sont en points d'écran, pas en pixels du
// fichier : une image livrée en double ou en quadruple définition n'épaissit donc pas ses cadres.
struct FAelyraEcranPicture
{
	aelyra::ui::Picture Info;                                    // taille en points, bords, débord, part utile du fichier
	bool bCover = false;                                         // garde ses proportions et déborde, comme un décor
	bool bDraw = false;
	FLinearColor Tint = FLinearColor::White;
	float Part = 1;                                              // une jauge ne montre que sa part gauche
	FVector2D Wanted = FVector2D::ZeroVector;                    // taille souhaitée : un fond étiré ne doit rien élargir
};                                // part utile du fichier, de haut gauche à bas droite
	float Slice[4] = {0, 0, 0, 0};                               // gauche, haut, droite, bas, en fraction
	bool bSliced = false;
	bool bCover = false;                                         // garde ses proportions et déborde, comme un décor
	bool bDraw = false;
	FLinearColor Tint = FLinearColor::White;
	float Part = 1;                                              // une jauge ne montre que sa part gauche
	FVector2D Wanted = FVector2D::ZeroVector;                    // taille souhaitée : un fond étiré ne doit rien élargir
};

UCLASS(NotBlueprintable)
class UAelyraEcranImage : public UWidget
{
	GENERATED_BODY()
public:
	FAelyraEcranPicture Picture;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> Texture;         // nulle : couleur unie

	void Refresh();                                              // après avoir changé ce qui précède
	virtual void ReleaseSlateResources(bool bReleaseChildren) override;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;

private:
	TSharedPtr<SAelyraEcranPicture> Box;
};

DECLARE_DELEGATE_OneParam(FAelyraEcranWritten, const FString&);
DECLARE_DELEGATE_RetVal_OneParam(FReply, FAelyraEcranTyped, const FKeyEvent&);

UCLASS(NotBlueprintable)
class UAelyraEcranField : public UWidget
{
	GENERATED_BODY()
public:
	FSlateFontInfo Font;
	FLinearColor Color = FLinearColor::White;
	FText Hint;
	int32 Most = 64;
	bool bCentered = false;
	FAelyraEcranWritten OnWritten;
	FAelyraEcranTyped OnTyped;                                   // les touches passent d'abord par l'écran

	void Write(const FString& Text);                             // écrit par l'écran : n'est pas une saisie
	void SetColor(const FLinearColor& Fresh);
	void Edit();                                                 // donne le clavier au champ, texte choisi
	bool IsEditing() const;

	virtual void ReleaseSlateResources(bool bReleaseChildren) override;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;

private:
	TSharedPtr<SEditableText> Box;
	FString Now;
	bool bQuiet = false;

	void Changed(const FText& Text);
};
