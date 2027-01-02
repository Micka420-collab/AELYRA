#include "Interface/AelyraEcran.h"

#include "AelyraEcranParts.h"
#include "AelyraNative.h"
#include "AelyraTypes.h"
#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ScaleBox.h"
#include "Components/ScaleBoxSlot.h"
#include "Components/ScrollBox.h"
#include "Components/ScrollBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/SizeBoxSlot.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Containers/Ticker.h"
#include "Engine/Texture2D.h"
#include "Framework/Application/SlateApplication.h"
#include "Interface/AelyraEcrans.h"
#include "Misc/App.h"

THIRD_PARTY_INCLUDES_START
#include "interface/layout.h"
#include "interface/screens.h"
THIRD_PARTY_INCLUDES_END

namespace ui = aelyra::ui;
using AelyraNative::ToStd;
using AelyraNative::ToString;

namespace
{
	constexpr float Line = 1.361f;                               // hauteur de ligne d'Alegreya, la même que dans l'essai
	constexpr float Patience = 0.4f;                             // attente des images avant de paraître sans elles, en secondes
	constexpr float FarEnough = 8, Rung = 44, Held = 0.52f, Spirit = 60;   // glisser, faire défiler au doigt, appui long, image emportée

	struct FPart
	{
		bool bShown = true, bEnabled = true;
		std::string Image, Style;
		FLinearColor Color = FLinearColor::White, Tint = FLinearColor::White;
		float Zoom = 1;
	};

	// Une pièce animée. Since : heure où elle a paru, négative tant qu'elle est cachée.
	struct FMove
	{
		int32 Part = 0;
		double Since = -1;
		bool bDone = false;
	};

	FLinearColor Linear(const ui::Paint& P)
	{
		auto Byte = [](float V) { return uint8(FMath::RoundToInt(FMath::Clamp(V, 0.0f, 1.0f) * 255)); };
		return FLinearColor::FromSRGBColor(FColor(Byte(P.r), Byte(P.g), Byte(P.b), Byte(P.a)));
	}
	// Plus clair ou plus sombre comme à l'œil, donc sur les valeurs sRGB : ce que fait « brightness » dans la page d'essai.
	FLinearColor Tone(const FLinearColor& From, float Times)
	{
		auto Byte = [Times](uint8 V) { return uint8(FMath::Clamp(FMath::RoundToInt(V * Times), 0, 255)); };
		const FColor Now = From.ToFColor(true);
		return FLinearColor::FromSRGBColor(FColor(Byte(Now.R), Byte(Now.G), Byte(Now.B), Now.A));
	}
	FText Say(const std::string& S) { return FText::AsCultureInvariant(ToString(S)); }
	EHorizontalAlignment Across(ui::Side S) { return S == ui::Side::Start ? HAlign_Left : S == ui::Side::Center ? HAlign_Center : S == ui::Side::End ? HAlign_Right : HAlign_Fill; }
	EVerticalAlignment Down(ui::Side S) { return S == ui::Side::Start ? VAlign_Top : S == ui::Side::Center ? VAlign_Center : S == ui::Side::End ? VAlign_Bottom : VAlign_Fill; }

	template <class TSlot> void Fit(TSlot* Slot, const ui::Node& N)
	{
		// Une taille écrite dans la fiche l'emporte sur l'étirement.
		Slot->SetHorizontalAlignment(Across(N.w > 0 && N.slot.across == ui::Side::Fill ? ui::Side::Start : N.slot.across));
		Slot->SetVerticalAlignment(Down(N.h > 0 && N.slot.down == ui::Side::Fill ? ui::Side::Start : N.slot.down));
		Slot->SetPadding(FMargin(N.slot.pad[0], N.slot.pad[1], N.slot.pad[2], N.slot.pad[3]));
	}
	FSlateChildSize Grow(const ui::Node& N)
	{
		FSlateChildSize Size(N.slot.grow > 0 ? ESlateSizeRule::Fill : ESlateSizeRule::Automatic);
		if (N.slot.grow > 0) Size.Value = N.slot.grow;
		return Size;
	}

	// Clavier français d'abord, comme les déplacements du jeu : Z, S, Q, D, puis A et E pour les onglets.
	const TMap<FKey, ui::Act>& Gestures()
	{
		static const TMap<FKey, ui::Act> Table = {
			{EKeys::Up, ui::Act::Up}, {EKeys::Down, ui::Act::Down}, {EKeys::Left, ui::Act::Left}, {EKeys::Right, ui::Act::Right},
			{EKeys::Z, ui::Act::Up}, {EKeys::S, ui::Act::Down}, {EKeys::Q, ui::Act::Left}, {EKeys::D, ui::Act::Right},
			{EKeys::Enter, ui::Act::Accept}, {EKeys::SpaceBar, ui::Act::Accept}, {EKeys::Escape, ui::Act::Back},
			{EKeys::A, ui::Act::PrevTab}, {EKeys::E, ui::Act::NextTab}, {EKeys::PageUp, ui::Act::PageUp}, {EKeys::PageDown, ui::Act::PageDown},
			{EKeys::F, ui::Act::Alt1}, {EKeys::R, ui::Act::Alt2}, {EKeys::Delete, ui::Act::Alt3}, {EKeys::Home, ui::Act::Home}, {EKeys::End, ui::Act::End},
			{EKeys::Gamepad_DPad_Up, ui::Act::Up}, {EKeys::Gamepad_DPad_Down, ui::Act::Down}, {EKeys::Gamepad_DPad_Left, ui::Act::Left}, {EKeys::Gamepad_DPad_Right, ui::Act::Right},
			{EKeys::Gamepad_LeftStick_Up, ui::Act::Up}, {EKeys::Gamepad_LeftStick_Down, ui::Act::Down}, {EKeys::Gamepad_LeftStick_Left, ui::Act::Left}, {EKeys::Gamepad_LeftStick_Right, ui::Act::Right},
			{EKeys::Gamepad_FaceButton_Bottom, ui::Act::Accept}, {EKeys::Gamepad_FaceButton_Right, ui::Act::Back}, {EKeys::Gamepad_FaceButton_Left, ui::Act::Alt1}, {EKeys::Gamepad_FaceButton_Top, ui::Act::Alt2},
			{EKeys::Gamepad_LeftShoulder, ui::Act::PrevTab}, {EKeys::Gamepad_RightShoulder, ui::Act::NextTab}, {EKeys::Gamepad_LeftTrigger, ui::Act::PageUp}, {EKeys::Gamepad_RightTrigger, ui::Act::PageDown},
			{EKeys::Gamepad_RightThumbstick, ui::Act::Alt3}};
		return Table;
	}
	bool Repeats(ui::Act Act)
	{
		return Act == ui::Act::Up || Act == ui::Act::Down || Act == ui::Act::Left || Act == ui::Act::Right || Act == ui::Act::PageUp || Act == ui::Act::PageDown;
	}
}

struct FAelyraEcranBody
{
	std::unique_ptr<ui::Screen> Screen;
	ui::Layout Sheet;
	TArray<FPart> Parts;
	TArray<FMove> Moves;
	int32 Stick = INDEX_NONE;                                    // texte que le manche droit fait défiler
	int32 Map = INDEX_NONE;                                      // carte que la main, la molette et le manche droit parcourent

	int32 Over = INDEX_NONE, Pressed = INDEX_NONE;
	bool bSliding = false, bCarrying = false, bSpent = false, bFinger = false, bTouring = false;   // bSpent : l'appui a déjà servi, pas de clic à la fin
	FVector2D From = FVector2D::ZeroVector;
	std::string Load;                                            // image de ce que la pièce pressée laisse emporter

	FTSTicker::FDelegateHandle Holding, Turning, Fading, Writing, Moving;
	bool bFlushing = false;
	bool bWaiting = false;                                       // ouvert mais encore invisible : ses images arrivent
	bool bLeaving = false;                                       // fermé pour le joueur ; le jeu attend que la touche se relève
	double Since = 0;
	FKey Down, Wish;                                             // touche tenue ; la même si elle ouvre ou ferme un écran
	FKey Asked;                                                  // touche qui a ouvert la question affichée : tenue, elle n'y répond pas
	FString Hearing;                                             // « clavier » ou « manette » : l'écran attend une touche
	FKey Lead;                                                   // LT ou RT tenu pendant cette attente
	bool bLed = false;                                           // il a déjà servi à une combinaison
	int32 Style = 0;

	bool IsBlind() const { return bWaiting || bLeaving; }
	bool IsAsking() const { const ui::Change* Shown = Screen->view().find("Dialogue", ui::Prop::Shown); return Shown && Shown->a; }
	~FAelyraEcranBody() { for (auto* Handle : {&Holding, &Turning, &Fading, &Writing, &Moving}) FTSTicker::RemoveTicker(*Handle); }
	bool IsSeen(int32 Part) const { for (; Part >= 0; Part = Node(Part).parent) if (!Parts[Part].bShown) return false; return true; }
	const std::string& Name(int32 Part) const { return Sheet.nodes[size_t(Part)].name; }
	const ui::Node& Node(int32 Part) const { return Sheet.nodes[size_t(Part)]; }
	const ui::Font* Letter(int32 Part) const { const auto Found = Sheet.fonts.find(Node(Part).font); return Found == Sheet.fonts.end() ? nullptr : &Found->second; }
};

// ---------------------------------------------------------------- Construction

bool UAelyraEcran::Setup(FName InId, UAelyraEcrans& InHost)
{
	Id = InId;
	Host = &InHost;
	Body = MakePimpl<FAelyraEcranBody>();
	std::string Name, Why;                                       // un FName oublie la casse dans un jeu livré : on reprend le nom exact
	for (const std::string& Known : ui::screen_ids()) if (AelyraNative::ToName(Known) == Id) Name = Known;
	Body->Screen = ui::make_screen(Name, InHost.Catalog());
	if (!Body->Screen || !InHost.ReadSheet(Name, Body->Sheet, Why) || !WidgetTree)
	{
		UE_LOG(LogAelyra, Error, TEXT("Écran %s refusé : %s"), *Id.ToString(), *ToString(Why.empty() ? "écran inconnu" : Why));
		Body.Reset();
		return false;
	}
	SetIsFocusable(true);
	SetVisibility(ESlateVisibility::Visible);                    // l'écran entier reçoit la souris, ses pièces non
	Build();
	return true;
}

ui::Screen& UAelyraEcran::GetScreen() const
{
	check(Body.IsValid());
	return *Body->Screen;
}

void UAelyraEcran::Build()
{
	const int32 Count = int32(Body->Sheet.nodes.size());
	Body->Parts.SetNum(Count);
	Inner.SetNum(Count);
	Outer.SetNum(Count);
	for (int32 Part = 0; Part < Count; ++Part)                   // un parent précède toujours ses enfants
	{
		const ui::Node& N = Body->Node(Part);
		FPart& State = Body->Parts[Part];
		State.bShown = N.shown;
		State.Image = N.image;
		const ui::Font* Letter = Body->Letter(Part);
		State.Color = N.has_color ? Linear(N.color) : Letter ? Linear(Letter->color) : FLinearColor::White;
		State.Tint = N.has_tint ? Linear(N.tint) : FLinearColor::White;
		if (N.stick && Body->Stick == INDEX_NONE) Body->Stick = Part;
		if (N.explore && Body->Map == INDEX_NONE) Body->Map = Part;
		if (N.motion.moves()) Body->Moves.Add({Part});
		Inner[Part] = Outer[Part] = Make(Part);
		Attach(Part);
		if (N.clip) Inner[Part]->SetClipping(EWidgetClipping::ClipToBounds);
		Dress(Part);
		if (N.opacity < 1) Inner[Part]->SetRenderOpacity(N.opacity);
		Paint(Part);
		if (!N.start.empty()) Look(Part, N.start);
		Show(Part);
	}
	Body->Style = Host->GetStyle();
	// Au-dessus de tout : l'image emportée par la souris.
	if (UOverlay* Root = Cast<UOverlay>(Inner[0]))
	{
		UCanvasPanel* Layer = WidgetTree->ConstructWidget<UCanvasPanel>();
		UOverlaySlot* Seat = Root->AddChildToOverlay(Layer);
		Seat->SetHorizontalAlignment(HAlign_Fill);
		Seat->SetVerticalAlignment(VAlign_Fill);
		Layer->SetVisibility(ESlateVisibility::HitTestInvisible);
		Ghost = WidgetTree->ConstructWidget<UAelyraEcranImage>();
		Layer->AddChildToCanvas(Ghost)->SetAlignment(FVector2D(0.5, 0.5));
		Ghost->SetVisibility(ESlateVisibility::Collapsed);
	}
}

UWidget* UAelyraEcran::Make(int32 Part)
{
	const ui::Node& N = Body->Node(Part);
	const FName Name = N.name.empty() ? FName() : FName(*ToString(N.name));
	switch (N.kind)
	{
	case ui::Kind::Canvas: return WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), Name);
	case ui::Kind::Overlay: return WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), Name);
	case ui::Kind::Row: return WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Name);
	case ui::Kind::Column: return WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Name);
	case ui::Kind::Size:
	{
		USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Name);
		if (N.w > 0) Box->SetWidthOverride(N.w);
		if (N.h > 0) Box->SetHeightOverride(N.h);
		return Box;
	}
	case ui::Kind::Scale:
	{
		UScaleBox* Box = WidgetTree->ConstructWidget<UScaleBox>(UScaleBox::StaticClass(), Name);
		Box->SetStretch(EStretch::ScaleToFit);
		return Box;
	}
	case ui::Kind::Scroll:
	{
		UScrollBox* Box = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), Name);
		Box->SetScrollBarVisibility(ESlateVisibility::Collapsed);
		Box->SetAnimateWheelScrolling(true);
		Box->SetConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible);
		return Box;
	}
	case ui::Kind::Text:
	{
		UTextBlock* Text = WidgetTree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
		Text->SetJustification(N.justify == ui::Side::Center ? ETextJustify::Center : N.justify == ui::Side::End ? ETextJustify::Right : ETextJustify::Left);
		if (N.wrap > 0) Text->SetWrapTextAt(N.wrap);
		if (N.lines > 0) Text->SetTextOverflowPolicy(ETextOverflowPolicy::MultilineEllipsis);
		else if (N.ellipsis) Text->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
		Text->SetShadowOffset(FVector2D(0, 1.5));
		Text->SetText(Say(N.text));
		return Text;
	}
	case ui::Kind::Field:
	{
		UAelyraEcranField* Field = WidgetTree->ConstructWidget<UAelyraEcranField>(UAelyraEcranField::StaticClass(), Name);
		Field->Hint = Say(N.hint);
		Field->Most = N.max > 0 ? N.max : 64;
		Field->bCentered = N.justify == ui::Side::Center;
		Field->OnWritten.BindWeakLambda(this, [this, Part](const FString& Text)
		{
			Body->Screen->type(Body->Name(Part), ToStd(Text));
			Flush();
		});
		Field->OnTyped.BindWeakLambda(this, [this, Part](const FKeyEvent& Event) { return Typed(Part, Event); });
		return Field;
	}
	case ui::Kind::Image:
	case ui::Kind::Bar: break;
	}
	UAelyraEcranImage* Image = WidgetTree->ConstructWidget<UAelyraEcranImage>(UAelyraEcranImage::StaticClass(), Name);
	Image->Picture.Wanted = FVector2D(N.w, N.h);
	Image->Picture.bCover = N.name == "Decor";
	Image->Picture.Part = N.kind == ui::Kind::Bar ? 0 : 1;
	return Image;
}

// Pose un widget dans son parent. Une boîte de taille l'entoure quand la fiche fixe un seul côté, ou un nombre de lignes.
void UAelyraEcran::Attach(int32 Part)
{
	const ui::Node& N = Body->Node(Part);
	if (N.parent < 0) { WidgetTree->RootWidget = Outer[Part]; return; }
	const ui::Node& Over = Body->Node(N.parent);
	const bool bOnCanvas = Over.kind == ui::Kind::Canvas, bOwnSize = N.kind == ui::Kind::Size || N.kind == ui::Kind::Image || N.kind == ui::Kind::Bar;
	const float Width = bOnCanvas && N.slot.sized_w ? N.slot.w : N.w, Height = bOnCanvas && N.slot.sized_h ? N.slot.h : N.h;
	const bool bLimited = N.lines > 0 && Body->Letter(Part);     // hauteur bornée par Dress
	const bool bWhole = bOnCanvas && Width > 0 && Height > 0;

	if (!bWhole && (bLimited || (!bOwnSize && (Width > 0 || Height > 0)) || (bOnCanvas && bOwnSize && N.kind != ui::Kind::Size && (Width > 0 || Height > 0))))
	{
		USizeBox* Box = WidgetTree->ConstructWidget<USizeBox>();
		if (Width > 0) Box->SetWidthOverride(Width);
		if (Height > 0) Box->SetHeightOverride(Height);
		Box->AddChild(Outer[Part]);
		Outer[Part] = Box;
	}
	UWidget* Child = Outer[Part];
	UPanelWidget* Parent = CastChecked<UPanelWidget>(Inner[N.parent]);
	switch (Over.kind)
	{
	case ui::Kind::Canvas:
	{
		UCanvasPanelSlot* Seat = CastChecked<UCanvasPanel>(Parent)->AddChildToCanvas(Child);
		Seat->SetPosition(FVector2D(N.slot.x, N.slot.y));
		Seat->SetAlignment(FVector2D(N.slot.pivot_x, N.slot.pivot_y));
		if (bWhole) Seat->SetSize(FVector2D(Width, Height));
		else Seat->SetAutoSize(true);
		Seat->SetZOrder(N.slot.z);
		break;
	}
	case ui::Kind::Overlay: Fit(CastChecked<UOverlay>(Parent)->AddChildToOverlay(Child), N); break;
	case ui::Kind::Row:
	{
		UHorizontalBoxSlot* Seat = CastChecked<UHorizontalBox>(Parent)->AddChildToHorizontalBox(Child);
		Fit(Seat, N);
		Seat->SetSize(Grow(N));
		break;
	}
	case ui::Kind::Column:
	{
		UVerticalBoxSlot* Seat = CastChecked<UVerticalBox>(Parent)->AddChildToVerticalBox(Child);
		Fit(Seat, N);
		Seat->SetSize(Grow(N));
		break;
	}
	case ui::Kind::Size: Fit(CastChecked<USizeBoxSlot>(Parent->AddChild(Child)), N); break;
	case ui::Kind::Scroll: Fit(CastChecked<UScrollBoxSlot>(Parent->AddChild(Child)), N); break;
	case ui::Kind::Scale:
	{
		UScaleBoxSlot* Seat = CastChecked<UScaleBoxSlot>(Parent->AddChild(Child));
		Seat->SetHorizontalAlignment(HAlign_Center);
		Seat->SetVerticalAlignment(VAlign_Center);
		break;
	}
	default: checkNoEntry();
	}
}

// ---------------------------------------------------------------- Affichage

void UAelyraEcran::Dress(int32 Part)
{
	const ui::Font* Letter = Body->Letter(Part);
	UTextBlock* Text = Cast<UTextBlock>(Inner[Part]);
	UAelyraEcranField* Field = Cast<UAelyraEcranField>(Inner[Part]);
	if (!Text && !Field) return;
	if (Text && Letter) Text->SetFont(Host->Font(*Letter));
	if (Field && Letter) Field->SetFont(Host->Font(*Letter));
	Ink(Part);
	const ui::Node& N = Body->Node(Part);
	if (N.lines <= 0 || !Letter) return;
	const float Tallest = FMath::CeilToFloat(N.lines * Host->Grown(Letter->size) * Line);
	if (Outer[Part] != Inner[Part]) CastChecked<USizeBox>(Outer[Part])->SetMaxDesiredHeight(Tallest);
	else if (UCanvasPanelSlot* Seat = Cast<UCanvasPanelSlot>(Outer[Part]->Slot))
	{
		const float Height = N.slot.sized_h ? N.slot.h : N.h;
		Seat->SetSize(FVector2D(N.slot.sized_w ? N.slot.w : N.w, FMath::Min(Height, Tallest)));
	}
}

// En contraste renforcé, un texte clair s'éclaircit sur une ombre noire ; l'encre posée sur une plaque claire noircit.
void UAelyraEcran::Ink(int32 Part)
{
	const ui::Node& N = Body->Node(Part);
	const ui::Font* Letter = Body->Letter(Part);
	const bool bStrong = Host.IsValid() && Host->IsContrasted(), bDark = Letter && !N.has_color && Letter->color.r < 0.5f;
	const FLinearColor Color = bStrong ? Tone(Body->Parts[Part].Color, bDark ? 0.3f : 1.35f) : Body->Parts[Part].Color;
	if (UAelyraEcranField* Field = Cast<UAelyraEcranField>(Inner[Part])) Field->SetColor(Color);
	UTextBlock* Text = Cast<UTextBlock>(Inner[Part]);
	if (!Text) return;
	Text->SetColorAndOpacity(FSlateColor(Color));
	Text->SetShadowColorAndOpacity(bStrong ? (bDark ? FLinearColor::Transparent : FLinearColor::Black) : N.shadow ? Linear({0.008f, 0.024f, 0.039f, 0.85f}) : FLinearColor::Transparent);
}

void UAelyraEcran::Restyle()
{
	if (!Body.IsValid() || !Host.IsValid() || Body->Style == Host->GetStyle()) return;
	Body->Style = Host->GetStyle();
	for (int32 Part = 0; Part < Body->Parts.Num(); ++Part) { Dress(Part); Paint(Part); Show(Part); }
	Stir();                                                      // « mouvements réduits » vient peut-être de changer
}

void UAelyraEcran::Show(int32 Part)
{
	const bool bShown = Body->Parts[Part].bShown && (Body->Name(Part) != "Aide" || Host->IsHelpful());
	auto Seen = [bShown](UWidget* Widget, ui::Kind Kind, bool bPanel)
	{
		// Seuls le champ et le texte à faire défiler reçoivent la souris eux-mêmes ; le reste passe par l'écran.
		const bool bOwn = Kind == ui::Kind::Field || Kind == ui::Kind::Scroll;
		Widget->SetVisibility(!bShown ? ESlateVisibility::Collapsed : bOwn && !bPanel ? ESlateVisibility::Visible : bPanel ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::HitTestInvisible);
	};
	const ui::Kind Kind = Body->Node(Part).kind;
	const bool bWall = Body->Node(Part).hit;                     // un dialogue arrête la souris au-dessus du champ et du texte qu'il couvre
	const bool bLeaf = Kind == ui::Kind::Text || Kind == ui::Kind::Image || Kind == ui::Kind::Bar || Kind == ui::Kind::Field || Kind == ui::Kind::Scroll;
	Seen(Inner[Part], Kind, !bLeaf);
	if (bShown && !bLeaf && bWall) Inner[Part]->SetVisibility(ESlateVisibility::Visible);
	if (Outer[Part] != Inner[Part]) Seen(Outer[Part], Kind, true);
}

void UAelyraEcran::Paint(int32 Part)
{
	UAelyraEcranImage* Image = Cast<UAelyraEcranImage>(Inner[Part]);
	if (!Image) return;
	const FPart& State = Body->Parts[Part];
	FAelyraEcranPicture& To = Image->Picture;
	Image->Texture = nullptr;
	To.bDraw = false;
	To.Tint = State.Tint;
	To.Ring = 0;
	if (Host.IsValid() && Host->IsContrasted())
	{
		const ui::Node& N = Body->Node(Part);
		const std::string& Now = State.Style;
		if (To.bCover) To.Tint = Tone(To.Tint, 0.3f);            // le décor s'efface derrière le texte
		else if (Now == "Vif" || Now == "Vive" || Now == "Choisi" || Now == "Choisie" || Now == "ChoisiVif") To.Ring = 5;
		else if (N.looks.empty() && N.name.size() > 6 && N.name.compare(N.name.size() - 6, 6, "_Lueur") == 0) To.Ring = 10;
	}
	if (State.Image.empty())
	{
		To.bDraw = Body->Node(Part).has_color;
		if (To.bDraw) To.Tint = State.Color;
	}
	else if (const ui::Picture* Known = Host.IsValid() ? Host->Picture(State.Image) : nullptr)
	{
		Image->Texture = Host->Texture(State.Image);             // nulle tant qu'elle se charge : ImageReady repassera ici
		To.bDraw = Image->Texture != nullptr;
		To.Info = *Known;
	}
	Image->Refresh();
}

void UAelyraEcran::Look(int32 Part, const std::string& Name)
{
	const ui::Node& N = Body->Node(Part);
	const auto Found = N.looks.find(Name);
	if (Found == N.looks.end())
	{
		UE_LOG(LogAelyra, Warning, TEXT("Écran %s : état « %s » absent de %s"), *Id.ToString(), *ToString(Name), *ToString(N.name));
		return;
	}
	const ui::Look& To = Found->second;
	FPart& State = Body->Parts[Part];
	const bool bRing = Host.IsValid() && Host->IsContrasted() && State.Style != Name;
	State.Style = Name;
	if (To.has_image) State.Image = To.image;
	if (To.has_tint) State.Tint = Linear(To.tint);
	if (To.has_color) State.Color = Linear(To.color);
	if (To.has_color) Ink(Part);
	if (To.has_image || To.has_tint || To.has_color || bRing) Paint(Part);
	if (To.has_opacity) Inner[Part]->SetRenderOpacity(To.opacity);
	const float Zoom = To.has_scale ? To.scale : 1;
	if (Zoom != State.Zoom)
	{
		State.Zoom = Zoom;
		Inner[Part]->SetRenderScale(FVector2D(Zoom, Zoom));
	}
}

void UAelyraEcran::Apply()
{
	bool bStirs = false;
	for (const ui::Change& C : Body->Screen->view().take())
	{
		const auto Found = Body->Sheet.named.find(C.widget);
		if (Found == Body->Sheet.named.end())
		{
			UE_LOG(LogAelyra, Warning, TEXT("Écran %s : widget « %s » absent de la fiche"), *Id.ToString(), *ToString(C.widget));
			continue;
		}
		const int32 Part = Found->second;
		FPart& State = Body->Parts[Part];
		switch (C.prop)
		{
		case ui::Prop::Text:
			if (UTextBlock* Text = Cast<UTextBlock>(Inner[Part])) Text->SetText(Say(C.text));
			else if (UAelyraEcranField* Field = Cast<UAelyraEcranField>(Inner[Part])) Field->Write(ToString(C.text));
			break;
		case ui::Prop::Shown:
			if (State.bShown != (C.a != 0)) { State.bShown = C.a != 0; Show(Part); bStirs = true; }
			break;
		case ui::Prop::Style: Look(Part, C.text); break;
		case ui::Prop::Image:
			if (State.Image != C.text) { State.Image = C.text; Paint(Part); }
			break;
		case ui::Prop::Tint:                                      // aplat dont la couleur vient des données : la robe d'une monture
			State.Color = FLinearColor::FromSRGBColor(FColor::FromHex(ToString(C.text)));
			Paint(Part);
			break;
		case ui::Prop::Enabled: State.bEnabled = C.a != 0; break;
		case ui::Prop::About:
			if (UScrollBox* Roll = Cast<UScrollBox>(Inner[Part])) Roll->ScrollToStart();
			break;
		case ui::Prop::Place:
			if (UCanvasPanelSlot* Seat = Cast<UCanvasPanelSlot>(Outer[Part]->Slot)) Seat->SetPosition(FVector2D(C.a, C.b));
			break;
		case ui::Prop::Size:
			if (UCanvasPanelSlot* Seat = Cast<UCanvasPanelSlot>(Outer[Part]->Slot)) { Seat->SetAutoSize(false); Seat->SetSize(FVector2D(C.a, C.b)); }
			else UE_LOG(LogAelyra, Warning, TEXT("Écran %s : « %s » change de taille hors d'un canevas"), *Id.ToString(), *ToString(C.widget));
			break;
		case ui::Prop::Value:
			if (Body->Node(Part).kind == ui::Kind::Bar)
			{
				UAelyraEcranImage* Bar = CastChecked<UAelyraEcranImage>(Inner[Part]);
				Bar->Picture.Part = float(FMath::Clamp(C.a, 0.0, 1.0));
				Bar->Refresh();
			}
			else Inner[Part]->SetRenderTransformAngle(float(C.a * 360));
			break;
		case ui::Prop::Count: break;
		}
	}
	if (bStirs) Stir();
}

void UAelyraEcran::Flush()
{
	if (!Body.IsValid() || Body->bFlushing || Body->bLeaving || !Host.IsValid()) return;
	const TGuardValue<bool> Guard(Body->bFlushing, true);
	for (int32 Round = 0; Round < 8; ++Round)                    // une réponse immédiate peut changer l'affichage
	{
		Apply();
		for (const std::string& Cue : Body->Screen->cues())
		{
			if (Cue == "Page") Turn();
			Host->Play(FName(*ToString(Cue)));
		}
		if (const std::string Field = Body->Screen->editing(); !Field.empty())
			if (const auto Found = Body->Sheet.named.find(Field); Found != Body->Sheet.named.end())
				if (UAelyraEcranField* Box = Cast<UAelyraEcranField>(Inner[Found->second]))
				{
					// À l'image suivante : la lettre de la touche qui ouvre le champ ne doit pas s'y écrire.
					FTSTicker::RemoveTicker(Body->Writing);
					Body->Writing = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this, Into = TWeakObjectPtr<UAelyraEcranField>(Box)](float)
					{
						if (IsInViewport() && !Body->bLeaving && Into.IsValid()) Into->Edit();
						return false;
					}));
				}
		const std::vector<ui::Request> Asked = Body->Screen->requests();
		for (const ui::Request& R : Asked)
		{
			TArray<FString> Args;
			for (const std::string& Arg : R.args) Args.Add(ToString(Arg));
			Host->Ask(*this, ToString(R.verb), Args);
		}
		if (Body->Screen->closing()) { Leave(); return; }
		if (Asked.empty()) return;
	}
}

void UAelyraEcran::ImageReady(const FString& Key)
{
	if (!Body.IsValid()) return;
	const std::string Name = ToStd(Key);
	for (int32 Part = 0; Part < Body->Parts.Num(); ++Part)
		if (Body->Parts[Part].Image == Name) Paint(Part);
	if (Body->bWaiting && Host.IsValid() && !Host->IsLoading()) FadeIn();
}

// Une touche encore tenue se répète : rendue trop tôt, le jeu la prendrait pour un appui et rouvrirait l'écran, ou ferait esquiver.
void UAelyraEcran::Leave()
{
	if (!Body->Down.IsValid()) { Host->Close(); return; }
	Body->bLeaving = true;
	Body->Since = FPlatformTime::Seconds();
	FTSTicker::RemoveTicker(Body->Fading);
	SetRenderOpacity(0);
}

bool UAelyraEcran::IsStuck() const { return Body.IsValid() && Body->bLeaving && FPlatformTime::Seconds() - Body->Since > 1; }

void UAelyraEcran::Reveal()
{
	SetRenderOpacity(0);                                         // paraît d'un bloc, quand ses images sont là
	Restyle();
	for (int32 Part = 0; Part < Body->Parts.Num(); ++Part) Paint(Part);
	Body->Screen->opened();
	Body->Screen->reopen();
	Body->bLeaving = false;
	Body->Down = Body->Wish = FKey();
	Listen(FString());
	Body->bWaiting = true;
	Flush();
	if (Host.IsValid() && !Host->IsLoading()) FadeIn();
	else Body->Fading = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this](float) { FadeIn(); return false; }), Patience);
	SetUserFocus(GetOwningPlayer());
}

void UAelyraEcran::Conceal()
{
	Let(false, FVector2D::ZeroVector);
	Hover(INDEX_NONE);
	Listen(FString());
	Body->bWaiting = Body->bLeaving = false;
	FTSTicker::RemoveTicker(Body->Fading);
	FTSTicker::RemoveTicker(Body->Writing);
	FTSTicker::RemoveTicker(Body->Moving);
	Body->Moving.Reset();
	for (FMove& Move : Body->Moves) Move.Since = -1;             // la prochaine ouverture rejoue les entrées
	for (UWidget* Widget : Inner)
		if (UAelyraEcranImage* Image = Cast<UAelyraEcranImage>(Widget)) { Image->Texture = nullptr; Image->Picture.bDraw = false; Image->Refresh(); }
}

void UAelyraEcran::FadeIn()
{
	Body->bWaiting = false;
	FTSTicker::RemoveTicker(Body->Fading);
	Stir();
	if (!Host.IsValid() || Host->IsCalm()) { SetRenderOpacity(1); return; }
	Body->Fading = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this, Start = FPlatformTime::Seconds()](float)
	{
		const float Done = float((FPlatformTime::Seconds() - Start) / 0.14);
		SetRenderOpacity(FMath::Clamp(Done, 0.0f, 1.0f));
		return Done < 1;
	}));
}

void UAelyraEcran::Stir()
{
	if (Body->Moves.IsEmpty() || Body->IsBlind()) return;        // encore invisible : FadeIn repassera
	const double Now = FPlatformTime::Seconds();
	bool bAny = false;
	for (FMove& Move : Body->Moves)
	{
		if (!Body->IsSeen(Move.Part)) { Move.Since = -1; continue; }
		if (Move.Since < 0) { Move.Since = Now; Move.bDone = false; }
		bAny |= !Move.bDone;
	}
	if (!bAny || !Sway() || Body->Moving.IsValid()) return;      // la première image tout de suite : rien ne paraît à sa place avant d'entrer
	Body->Moving = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this](float)
	{
		if (Sway()) return true;
		Body->Moving.Reset();
		return false;
	}));
}

bool UAelyraEcran::Sway()
{
	const bool bCalm = !Host.IsValid() || Host->IsCalm();
	const double Now = FPlatformTime::Seconds();
	bool bMoving = false;
	for (FMove& Move : Body->Moves)
	{
		if (Move.Since < 0 || (Move.bDone && !bCalm)) continue;
		const ui::Pose To = bCalm ? ui::Pose() : ui::pose(Body->Node(Move.Part).motion, (Now - Move.Since) * 1000);
		UWidget* Widget = Outer[Move.Part];                       // la boîte de taille entière : l'état du widget garde son propre rendu
		Widget->SetRenderOpacity(To.opacity);
		Widget->SetRenderTranslation(FVector2D(To.x, To.y));
		Widget->SetRenderScale(FVector2D(To.scale, To.scale));
		Move.bDone = To.done;
		bMoving |= !To.done;
	}
	return bMoving;
}

void UAelyraEcran::Turn()
{
	if (Body->Stick == INDEX_NONE) return;
	UScrollBox* Page = Cast<UScrollBox>(Inner[Body->Stick]);
	if (!Page) return;
	Page->ScrollToStart();
	FTSTicker::RemoveTicker(Body->Turning);
	if (!Host.IsValid() || Host->IsCalm()) { Page->SetRenderOpacity(1); Page->SetRenderTranslation(FVector2D::ZeroVector); return; }
	Body->Turning = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [Page = TWeakObjectPtr<UScrollBox>(Page), Start = FPlatformTime::Seconds()](float)
	{
		if (!Page.IsValid()) return false;
		const float Done = FMath::Clamp(float((FPlatformTime::Seconds() - Start) / 0.22), 0.0f, 1.0f), Rest = FMath::Square(1 - Done);
		Page->SetRenderOpacity(1 - Rest);
		Page->SetRenderTranslation(FVector2D(14 * Rest, 0));
		return Done < 1;
	}));
}

// ---------------------------------------------------------------- Souris et doigt

int32 UAelyraEcran::HitAt(const FVector2D& Point) const
{
	if (Body->IsBlind()) return INDEX_NONE;                      // on n'agit pas sur ce qu'on ne voit pas
	const std::vector<int>& Hits = Body->Sheet.hits;             // du dessous vers le dessus
	for (size_t Rank = Hits.size(); Rank-- > 0;)
	{
		const int32 Part = Hits[Rank];
		if (!Inner[Part]->GetCachedGeometry().IsUnderLocation(Point)) continue;
		bool bLive = true;
		for (int32 At = Part; bLive && At >= 0; At = Body->Node(At).parent)
		{
			const ui::Node& N = Body->Node(At);                  // ce qui dépasse d'un cadre coupé ne se touche pas non plus
			bLive = Body->Parts[At].bShown && Body->Parts[At].bEnabled && ((N.kind != ui::Kind::Scroll && !N.clip) || Inner[At]->GetCachedGeometry().IsUnderLocation(Point));
		}
		if (bLive) return Part;
	}
	return INDEX_NONE;
}

bool UAelyraEcran::Send(uint8 Gesture, int32 Part)
{
	const bool bUsed = Body->Screen->mouse(ui::Mouse(Gesture), Body->Name(Part));
	Flush();
	return bUsed;
}

void UAelyraEcran::Hover(int32 Part)
{
	if (Part == Body->Over) return;
	const int32 Before = Body->Over;
	Body->Over = Part;
	if (Before != INDEX_NONE) Body->Screen->mouse(ui::Mouse::Leave, Body->Name(Before));
	if (Part != INDEX_NONE) Body->Screen->mouse(ui::Mouse::Enter, Body->Name(Part));
	Flush();
}

void UAelyraEcran::Slide(const FVector2D& Point)
{
	const FGeometry& Box = Inner[Body->Pressed]->GetCachedGeometry();
	const double Width = Box.GetLocalSize().X;
	if (Width <= 0) return;
	Body->Screen->slide(Body->Name(Body->Pressed), FMath::Clamp(double(Box.AbsoluteToLocal(Point).X) / Width, 0.0, 1.0));
	Flush();
}

// Une carte se parcourt au point près : l'écran reçoit la place du pointeur, le glissement et l'agrandissement, en points de maquette.
bool UAelyraEcran::Explore(const FVector2D& Point, const FVector2D& Way, double Zoom)
{
	const FGeometry& Box = Inner[Body->Map]->GetCachedGeometry();
	const FVector2D Here(Box.AbsoluteToLocal(Point)), Gone = Here - FVector2D(Box.AbsoluteToLocal(Point - Way));
	const bool bMoved = Body->Screen->explore(Body->Name(Body->Map), Here.X, Here.Y, Gone.X, Gone.Y, Zoom);
	Flush();
	return bMoved;
}

bool UAelyraEcran::IsOnMap(int32 Part) const
{
	while (Part != INDEX_NONE && Part != Body->Map) Part = Body->Node(Part).parent;
	return Part != INDEX_NONE;
}

void UAelyraEcran::Carry(const FVector2D& Point)
{
	UAelyraEcranImage* Image = Cast<UAelyraEcranImage>(Ghost);
	UCanvasPanelSlot* Seat = Image ? Cast<UCanvasPanelSlot>(Image->Slot) : nullptr;
	if (!Seat) return;
	const FGeometry& Window = GetCachedGeometry();
	if (!Body->bCarrying)
	{
		Body->bCarrying = Body->bSpent = true;
		const float Scale = float(FMath::Min(Window.GetLocalSize().X / Body->Sheet.width, Window.GetLocalSize().Y / Body->Sheet.height));
		Image->Texture = Host.IsValid() ? Host->Texture(Body->Load) : nullptr;
		Image->Picture.bDraw = Image->Texture != nullptr;
		if (const ui::Picture* Known = Host.IsValid() ? Host->Picture(Body->Load) : nullptr) Image->Picture.Info = *Known;
		Image->Refresh();
		Seat->SetSize(FVector2D(Spirit * Scale, Spirit * Scale));
		Image->SetVisibility(ESlateVisibility::HitTestInvisible);
	}
	Seat->SetPosition(FVector2D(Window.AbsoluteToLocal(Point)));
	Hover(HitAt(Point));
}

void UAelyraEcran::Let(bool bDrop, const FVector2D& Point)
{
	FTSTicker::RemoveTicker(Body->Holding);
	const int32 Part = Body->Pressed;
	const bool bCarried = Body->bCarrying, bClick = bDrop && !Body->bSpent && !Body->bSliding;
	Body->Pressed = INDEX_NONE;
	Body->bCarrying = Body->bSliding = Body->bSpent = Body->bTouring = false;
	if (Ghost) Ghost->SetVisibility(ESlateVisibility::Collapsed);
	if (Part == INDEX_NONE) return;
	const int32 Under = bDrop ? HitAt(Point) : Part;            // appui interrompu : la pièce revient à sa place
	if (bCarried)
	{
		Body->Screen->drop(Body->Name(Part), Under == INDEX_NONE ? std::string() : Body->Name(Under));
		Flush();
	}
	else if (bClick && Under == Part)
	{
		if (IsOnMap(Part)) Explore(Point, FVector2D::ZeroVector, 1);
		Send(uint8(ui::Mouse::Click), Part);
	}
}

FReply UAelyraEcran::NativeOnMouseButtonDown(const FGeometry&, const FPointerEvent& Event)
{
	const FVector2D Point(Event.GetScreenSpacePosition());
	Body->bFinger = Event.IsTouchEvent();
	Body->Screen->device(Body->bFinger ? ui::Device::Touch : ui::Device::Keyboard);
	const int32 Part = HitAt(Point);
	const FReply Taken = FReply::Handled().SetUserFocus(TakeWidget(), EFocusCause::Mouse);   // rien ne passe au jeu derrière l'écran
	if (!Body->Hearing.IsEmpty() && !Body->bFinger)
	{
		// Un clic sur les deux boutons du cadre leur appartient ; tout autre bouton de souris est la réponse attendue.
		const bool bAnswer = Part != INDEX_NONE && (Body->Name(Part) == "Capture_Annuler" || Body->Name(Part) == "Capture_Vider");
		if (!bAnswer || Event.GetEffectingButton() != EKeys::LeftMouseButton) { Hear(Event.GetEffectingButton(), 0); return Taken; }
	}
	if (Part == INDEX_NONE) { Flush(); return Taken; }
	if (Event.GetEffectingButton() == EKeys::RightMouseButton)
	{
		const bool bMap = IsOnMap(Part);
		if (bMap) Explore(Point, FVector2D::ZeroVector, 1);
		Send(uint8(ui::Mouse::Second), bMap ? Body->Map : Part);
		return Taken;
	}
	if (Event.GetEffectingButton() != EKeys::LeftMouseButton && !Body->bFinger) return Taken;
	Body->Pressed = Part;
	Body->From = Point;
	Body->bSpent = Body->bCarrying = false;
	Body->bSliding = Body->Node(Part).slider;
	if (Body->bSliding) Slide(Point);
	else
	{
		Body->Load = Body->Screen->grab(Body->Name(Part));
		Flush();
		if (Body->bFinger)
		{
			FTSTicker::RemoveTicker(Body->Holding);
			Body->Holding = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateWeakLambda(this, [this, Part, Point](float)
			{
				if (Body.IsValid() && Body->Pressed == Part && !Body->bSpent)
				{
					const bool bMap = IsOnMap(Part);
					Body->bSpent = true;
					if (bMap) Explore(Point, FVector2D::ZeroVector, 1);
					Send(uint8(ui::Mouse::Second), bMap ? Body->Map : Part);
				}
				return false;
			}), Held);
		}
	}
	return FReply::Handled().CaptureMouse(TakeWidget()).SetUserFocus(TakeWidget(), EFocusCause::Mouse);
}

FReply UAelyraEcran::NativeOnMouseButtonDoubleClick(const FGeometry& Geometry, const FPointerEvent& Event) { return NativeOnMouseButtonDown(Geometry, Event); }

FReply UAelyraEcran::NativeOnMouseMove(const FGeometry& Geometry, const FPointerEvent& Event)
{
	// Slate rejoue le curseur immobile à chaque image : il ne doit pas reprendre la main à la manette.
	if (Event.GetCursorDelta().IsNearlyZero()) return FReply::Handled();
	const FVector2D Point(Event.GetScreenSpacePosition());
	const float Scale = float(Geometry.GetAccumulatedLayoutTransform().GetScale());
	if (Body->Pressed == INDEX_NONE)
	{
		if (Event.IsTouchEvent()) return FReply::Handled();
		Body->Screen->device(ui::Device::Keyboard);
		Hover(HitAt(Point));
		Flush();
		return FReply::Handled();
	}
	if (Body->bSliding) { Slide(Point); return FReply::Handled(); }
	if (Body->bCarrying) { Carry(Point); return FReply::Handled(); }
	const FVector2D Way = Point - Body->From;
	if (Way.Size() > FarEnough * Scale) FTSTicker::RemoveTicker(Body->Holding);
	if (IsOnMap(Body->Pressed))                                  // la carte suit la main ; un petit tremblement reste un clic
	{
		if (!Body->bTouring && Way.Size() <= FarEnough * Scale) return FReply::Handled();
		Body->bTouring = Body->bSpent = true;
		Body->From = Point;
		Explore(Point, Way, 1);
		return FReply::Handled();
	}
	if (Body->bFinger)
	{
		// Le doigt fait défiler la liste rangée par rangée.
		if (FMath::Abs(Way.Y) >= Rung * Scale)
		{
			Body->From = Point;
			if (Send(uint8(Way.Y > 0 ? ui::Mouse::WheelUp : ui::Mouse::WheelDown), Body->Pressed)) Body->bSpent = true;
		}
	}
	else if (Way.Size() > FarEnough * Scale && !Body->Load.empty()) Carry(Point);
	return FReply::Handled();
}

FReply UAelyraEcran::NativeOnMouseButtonUp(const FGeometry&, const FPointerEvent& Event)
{
	const bool bMain = Event.IsTouchEvent() || Event.GetEffectingButton() == EKeys::LeftMouseButton;
	if (!bMain) return FReply::Handled();                        // le bouton gauche peut encore tenir un objet
	Let(true, FVector2D(Event.GetScreenSpacePosition()));
	return FReply::Handled().ReleaseMouseCapture();
}

FReply UAelyraEcran::NativeOnMouseWheel(const FGeometry&, const FPointerEvent& Event)
{
	const FVector2D Point(Event.GetScreenSpacePosition());
	const int32 Part = HitAt(Point);
	if (IsOnMap(Part)) Explore(Point, FVector2D::ZeroVector, FMath::Exp(FMath::Clamp(double(Event.GetWheelDelta()), -2.0, 2.0) * 0.25));
	else if (Part != INDEX_NONE && Event.GetWheelDelta() != 0) Send(uint8(Event.GetWheelDelta() > 0 ? ui::Mouse::WheelUp : ui::Mouse::WheelDown), Part);
	return FReply::Handled();
}

void UAelyraEcran::NativeOnMouseLeave(const FPointerEvent& Event)
{
	Super::NativeOnMouseLeave(Event);
	if (Body.IsValid() && Body->Pressed == INDEX_NONE) Hover(INDEX_NONE);
}

void UAelyraEcran::NativeOnMouseCaptureLost(const FCaptureLostEvent& Event)
{
	Super::NativeOnMouseCaptureLost(Event);
	if (Body.IsValid()) Let(false, FVector2D::ZeroVector);
}

FCursorReply UAelyraEcran::NativeOnCursorQuery(const FGeometry&, const FPointerEvent&)
{
	return FCursorReply::Cursor(Body->bCarrying ? EMouseCursor::GrabHandClosed : Body->Over != INDEX_NONE ? EMouseCursor::Hand : EMouseCursor::Default);
}

// ---------------------------------------------------------------- Clavier et manette

bool UAelyraEcran::IsTyping() const
{
	for (const auto& [Name, Part] : Body->Sheet.named)
		if (Body->Node(Part).kind == ui::Kind::Field && CastChecked<UAelyraEcranField>(Inner[Part])->IsEditing()) return true;
	return false;
}

void UAelyraEcran::Do(uint8 Gesture)
{
	Body->Screen->act(ui::Act(Gesture));
	Flush();
}

void UAelyraEcran::Listen(const FString& Kind)
{
	Body->Hearing = Kind;
	Body->Lead = FKey();
	Body->bLed = false;
}

// Rien d'autre ne voit cette touche : ni le jeu, ni l'écran. LT et RT attendent la suite ; seuls, ils comptent en se relevant.
void UAelyraEcran::Hear(const FKey& Key, uint32 Code)
{
	if (!Host.IsValid()) return;
	Body->Screen->device(Key.IsGamepadKey() ? ui::Device::Gamepad : ui::Device::Keyboard);
	if (Key == EKeys::Gamepad_FaceButton_Right && Body->Hearing == TEXT("clavier")) { Do(uint8(ui::Act::Back)); return; }
	if (Host->IsLead(Key) && !Body->Lead.IsValid()) { Body->Lead = Key; Body->bLed = false; Flush(); return; }
	Body->bLed = true;
	Host->Heard(*this, Body->Lead, Key, Code);
	Flush();
}

FReply UAelyraEcran::Typed(int32 Part, const FKeyEvent& Event)
{
	const FKey Key = Event.GetKey();
	const bool bLeave = Key == EKeys::Escape || Key == EKeys::Enter || Key == EKeys::Tab || Key == EKeys::Down || Key.IsGamepadKey();
	if (!bLeave) return FReply::Unhandled();
	SetUserFocus(GetOwningPlayer());
	Body->Down = Key;
	const ui::Act* Act = Gestures().Find(Key);
	if (Key.IsGamepadKey())                                      // à la manette, le premier bouton agit déjà
	{
		Body->Screen->device(ui::Device::Gamepad);
		if (Act) Do(uint8(*Act));
	}
	else if (Key == EKeys::Escape || (Key == EKeys::Enter && Body->Name(Part) == "Dialogue_Nombre")) Do(uint8(*Act));
	return FReply::Handled();
}

FReply UAelyraEcran::NativeOnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event)
{
	const FKey Key = Event.GetKey();
	if (Body.IsValid() && Body->bLeaving) return FReply::Handled();
	if (Body.IsValid() && !Body->Hearing.IsEmpty())
	{
		if (!Event.IsRepeat()) { Body->Down = Key; Hear(Key, Event.GetKeyCode()); }     // la touche qui a ouvert l'attente se répète
		return FReply::Handled();
	}
	if (!Body.IsValid() || IsTyping() || Event.IsControlDown() || Event.IsAltDown() || Event.IsCommandDown()) return Super::NativeOnKeyDown(Geometry, Event);
	if (const ui::Act* Act = Gestures().Find(Key))
	{
		if (!Event.IsRepeat()) Body->Asked = FKey();
		else if (!Repeats(*Act) || Key == Body->Asked || Key != Body->Down) return FReply::Handled();   // celle qui a ouvert l'écran n'y agit pas
		if (Body->bWaiting && *Act != ui::Act::Back) return FReply::Handled();
		Body->Down = Key;
		Body->Screen->device(Key.IsGamepadKey() ? ui::Device::Gamepad : ui::Device::Keyboard);
		const bool bAsking = Body->IsAsking();
		Do(uint8(*Act));
		if (!bAsking && Body->IsAsking()) Body->Asked = Key;
		return FReply::Handled();
	}
	if (Host.IsValid() && Host->IsScreenKey(Key))
	{
		if (!Event.IsRepeat()) Body->Down = Body->Wish = Key;    // agit au relâchement : voir Leave()
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(Geometry, Event);
}

FReply UAelyraEcran::NativeOnKeyUp(const FGeometry& Geometry, const FKeyEvent& Event)
{
	const FKey Key = Event.GetKey();
	if (Body.IsValid() && Host.IsValid() && Body->Lead.IsValid() && Key == Body->Lead)
	{
		Body->Lead = FKey();
		if (!Body->bLed) { Host->Heard(*this, FKey(), Key, Event.GetKeyCode()); Flush(); }
	}
	if (!Body.IsValid() || !Host.IsValid() || Key != Body->Down) return Super::NativeOnKeyUp(Geometry, Event);
	const bool bLeave = Body->bLeaving, bWish = Body->Wish == Key;
	Body->Down = Body->Wish = FKey();
	if (bLeave) Host->Close();
	else if (bWish) Host->KeyPressed(Key);
	return FReply::Handled();
}

// Slate déplace le choix de lui-même avec les flèches, Tab et le manche : l'écran s'en charge déjà.
FNavigationReply UAelyraEcran::NativeOnNavigation(const FGeometry&, const FNavigationEvent&, const FNavigationReply&) { return FNavigationReply::Stop(); }

FReply UAelyraEcran::NativeOnAnalogValueChanged(const FGeometry& Geometry, const FAnalogInputEvent& Event)
{
	if (Body.IsValid() && Body->Map != INDEX_NONE && !Body->IsBlind() && (Event.GetKey() == EKeys::Gamepad_RightX || Event.GetKey() == EKeys::Gamepad_RightY))
	{
		// Le manche droit déplace la carte, à la vitesse où on le penche ; vers le haut, sa valeur est positive.
		const FGeometry& Box = Inner[Body->Map]->GetCachedGeometry();
		const FVector2D Size(Box.GetAbsoluteSize());
		const float Push = Event.GetAnalogValue(), Far = FMath::Max(0.0f, FMath::Abs(Push) - 0.2f) / 0.8f;
		if (Far > 0)
		{
			const double Step = -FMath::Sign(Push) * Far * Size.X * 0.72 * FMath::Min(FApp::GetDeltaTime(), 0.1);
			Body->Screen->device(ui::Device::Gamepad);
			Explore(FVector2D(Box.LocalToAbsolute(Box.GetLocalSize() * 0.5)), Event.GetKey() == EKeys::Gamepad_RightX ? FVector2D(Step, 0) : FVector2D(0, -Step), 1);
		}
		return FReply::Handled();
	}
	if (Body.IsValid() && Body->Stick != INDEX_NONE && Event.GetKey() == EKeys::Gamepad_RightY)
	{
		if (UScrollBox* Page = Cast<UScrollBox>(Inner[Body->Stick]); Page && FMath::Abs(Event.GetAnalogValue()) > 0.2f)
			Page->SetScrollOffset(FMath::Clamp(Page->GetScrollOffset() - Event.GetAnalogValue() * 900 * float(FApp::GetDeltaTime()), 0.0f, Page->GetScrollOffsetOfEnd()));
		return FReply::Handled();
	}
	// Le manche gauche arrive aussi en appuis, déjà traités : sa valeur ne doit pas devenir une navigation de Slate.
	if (Event.GetKey() == EKeys::Gamepad_LeftX || Event.GetKey() == EKeys::Gamepad_LeftY) return FReply::Handled();
	return Super::NativeOnAnalogValueChanged(Geometry, Event);
}
