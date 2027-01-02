#include "AelyraEcranParts.h"

#include "Engine/Texture2D.h"
#include "Rendering/DrawElements.h"
#include "Styling/SlateBrush.h"
#include "Widgets/Input/SEditableText.h"
#include "Widgets/SLeafWidget.h"

// Dessine l'image en un ou neuf morceaux de la même texture, sur la même couche : Slate les envoie en un seul lot.
class SAelyraEcranPicture : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SAelyraEcranPicture) {}
	SLATE_END_ARGS()

	void Construct(const FArguments&) { SetCanTick(false); }

	void Set(const FAelyraEcranPicture& Fresh, UTexture2D* Texture)
	{
		const bool bResized = !(Picture.Wanted == Fresh.Wanted);
		Picture = Fresh;
		Pieces.Reset();
		if (Texture && Picture.bDraw)
		{
			const aelyra::ui::Frame At = aelyra::ui::frame(Picture.Info, Picture.Info.w, Picture.Info.h);   // seule la part du fichier compte ici
			const int32 Step = At.cells == 3 ? 1 : 3;
			for (int32 Row = 0; Row < 3; Row += Step)
				for (int32 Column = 0; Column < 3; Column += Step)
				{
					FSlateBrush& Brush = Pieces.AddDefaulted_GetRef();
					Brush.SetResourceObject(Texture);
					Brush.DrawAs = ESlateBrushDrawType::Image;
					Brush.ImageSize = FVector2D(Picture.Info.w, Picture.Info.h);
					Brush.SetUVRegion(FBox2f(FVector2f(At.u[Column], At.v[Row]), FVector2f(At.u[Column + Step], At.v[Row + Step])));
				}
		}
		Invalidate(bResized ? EInvalidateWidgetReason::Layout : EInvalidateWidgetReason::Paint);
	}

	virtual FVector2D ComputeDesiredSize(float) const override { return Picture.Wanted; }

	virtual int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer, const FWidgetStyle& Style, bool) const override
	{
		const FVector2f Room(Geometry.GetLocalSize());
		const FLinearColor Whole = Style.GetColorAndOpacityTint(), Tint = Whole * Picture.Tint;
		if (Whole.A <= 0 || Room.X <= 0 || Room.Y <= 0) return Layer;
		auto Box = [&](int32 Depth, const FLinearColor& Color, const FVector2f& At, const FVector2f& Size, const FSlateBrush* Brush)
		{
			if (Size.X > 0 && Size.Y > 0)
				FSlateDrawElement::MakeBox(Out, Depth, Geometry.ToPaintGeometry(Size, FSlateLayoutTransform(At)), Brush, ESlateDrawEffect::None, Color);
		};
		const int32 Top = Picture.Ring > 0 ? Layer + 1 : Layer;
		if (Picture.Ring > 0)                                    // par-dessus l'image, même si elle manque
		{
			const float In = FMath::Min(Picture.Ring, FMath::Min(Room.X, Room.Y) / 5), Thick = 3, Wide = Room.X - 2 * In, High = Room.Y - 2 * In;
			Box(Top, Whole, FVector2f(In, In), FVector2f(Wide, Thick), &Plain);
			Box(Top, Whole, FVector2f(In, In + High - Thick), FVector2f(Wide, Thick), &Plain);
			Box(Top, Whole, FVector2f(In, In + Thick), FVector2f(Thick, High - 2 * Thick), &Plain);
			Box(Top, Whole, FVector2f(In + Wide - Thick, In + Thick), FVector2f(Thick, High - 2 * Thick), &Plain);
		}
		if (!Picture.bDraw || Tint.A <= 0) return Top;
		auto Draw = [&](const FVector2f& At, const FVector2f& Size, const FSlateBrush* Brush) { Box(Layer, Tint, At, Size, Brush); };
		const float Width = Room.X * Picture.Part;
		if (Pieces.IsEmpty()) Draw(FVector2f::ZeroVector, FVector2f(Width, Room.Y), &Plain);
		else if (Picture.bCover)
		{
			const FVector2f Full(Picture.Info.w, Picture.Info.h), Size = Full * FMath::Max(Room.X / Full.X, Room.Y / Full.Y);
			Draw((Room - Size) * 0.5f, Size, &Pieces[0]);
		}
		else if (Width > 0)
		{
			const aelyra::ui::Frame At = aelyra::ui::frame(Picture.Info, Width, Room.Y);
			const int32 Step = At.cells == 3 ? 1 : 3;
			int32 Piece = 0;
			for (int32 Row = 0; Row < 3; Row += Step)
				for (int32 Column = 0; Column < 3; Column += Step)
					Draw(FVector2f(At.x[Column], At.y[Row]), FVector2f(At.x[Column + Step] - At.x[Column], At.y[Row + Step] - At.y[Row]), &Pieces[Piece++]);
		}
		return Top;
	}

private:
	FAelyraEcranPicture Picture;
	TArray<FSlateBrush, TInlineAllocator<1>> Pieces;
	FSlateBrush Plain;                                           // sans image : un rectangle blanc, teinté
};

TSharedRef<SWidget> UAelyraEcranImage::RebuildWidget()
{
	SAssignNew(Box, SAelyraEcranPicture);
	Box->Set(Picture, Texture);
	return Box.ToSharedRef();
}

void UAelyraEcranImage::Refresh()
{
	if (Box.IsValid()) Box->Set(Picture, Texture);
}

void UAelyraEcranImage::ReleaseSlateResources(bool bReleaseChildren)
{
	Super::ReleaseSlateResources(bReleaseChildren);
	Box.Reset();
}

TSharedRef<SWidget> UAelyraEcranField::RebuildWidget()
{
	SAssignNew(Box, SEditableText)
		.Text(FText::AsCultureInvariant(Now))
		.HintText(Hint)
		.Font(Font)
		.ColorAndOpacity(FSlateColor(Color))
		.Justification(bCentered ? ETextJustify::Center : ETextJustify::Left)
		.SelectAllTextWhenFocused(true)
		.RevertTextOnEscape(false)
		.ClearKeyboardFocusOnCommit(false)
		.AllowContextMenu(false)
		.OnKeyDownHandler(FOnKeyDown::CreateWeakLambda(this, [this](const FGeometry&, const FKeyEvent& Event) { return OnTyped.IsBound() ? OnTyped.Execute(Event) : FReply::Unhandled(); }))
		.OnTextChanged(FOnTextChanged::CreateUObject(this, &UAelyraEcranField::Changed));
	return Box.ToSharedRef();
}

void UAelyraEcranField::ReleaseSlateResources(bool bReleaseChildren)
{
	Super::ReleaseSlateResources(bReleaseChildren);
	Box.Reset();
}

void UAelyraEcranField::Changed(const FText& Text)
{
	if (bQuiet) return;
	const FString Typed = Text.ToString(), Fresh = Typed.Left(Most);
	const bool bSame = Fresh.Equals(Now, ESearchCase::CaseSensitive);         // « == » ne voit pas la différence entre « b » et « B »
	if (Fresh.Len() < Typed.Len()) Write(Fresh);                 // trop long : la fin n'entre pas
	if (bSame) return;
	Now = Fresh;
	OnWritten.ExecuteIfBound(Now);
}

void UAelyraEcranField::Write(const FString& Text)
{
	const TGuardValue<bool> Guard(bQuiet, true);
	Now = Text;
	if (Box.IsValid() && !Box->GetText().ToString().Equals(Text, ESearchCase::CaseSensitive)) Box->SetText(FText::AsCultureInvariant(Text));
}

void UAelyraEcranField::SetColor(const FLinearColor& Fresh)
{
	Color = Fresh;
	if (Box.IsValid()) Box->SetColorAndOpacity(FSlateColor(Fresh));
}

void UAelyraEcranField::SetFont(const FSlateFontInfo& Fresh)
{
	Font = Fresh;
	if (Box.IsValid()) Box->SetFont(Fresh);
}

void UAelyraEcranField::Edit()
{
	if (!Box.IsValid()) return;
	SetUserFocus(GetOwningPlayer());                             // en écran partagé, chacun garde son clavier
	Box->SelectAllText();
}

bool UAelyraEcranField::IsEditing() const { return Box.IsValid() && Box->HasKeyboardFocus(); }
