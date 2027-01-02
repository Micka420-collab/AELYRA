#include "AelyraHUD.h"

#include "AelyraBody.h"
#include "AelyraCombatComponent.h"
#include "AelyraFocusComponent.h"
#include "AelyraInteractableComponent.h"
#include "AelyraPlayerController.h"
#include "AelyraProfileComponent.h"
#include "AelyraRealmSubsystem.h"
#include "AelyraData.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/LocalPlayer.h"
#include "Interface/AelyraReglages.h"
#include "Voice/AelyraVoiceSubsystem.h"

void AAelyraHUD::Bar(float X, float Y, float Width, float Height, float Share, const FLinearColor& Color, const FString& Label)
{
	DrawRect(FLinearColor(0, 0, 0, .55f), X, Y, Width, Height);
	DrawRect(Color, X + 1, Y + 1, (Width - 2) * FMath::Clamp(Share, 0.f, 1.f), Height - 2);
	DrawText(Label, FLinearColor::White, X + 6, Y + 1, GEngine->GetSmallFont());
}

void AAelyraHUD::Line(const FString& Text, float X, float& Y, const FLinearColor& Color, float Size)
{
	DrawText(Text, Color, X, Y, GEngine->GetSmallFont(), Size);
	Y += 17 * Size;
}

void AAelyraHUD::DrawHUD()
{
	Super::DrawHUD();
	const AAelyraPlayerController* Player = Cast<AAelyraPlayerController>(GetOwningPlayerController());
	const AAelyraBody* Body = Player ? Cast<AAelyraBody>(Player->GetPawn()) : nullptr;
	if (Canvas) DrawVoice();       // même sans corps, le temps d'un passage : un micro ouvert se voit toujours
	if (!Body || !Canvas) return;
	const UAelyraCombatComponent* Combat = Body->GetCombat();
	const UAelyraProfileComponent* Profile = Player->GetProfile();
	const float Bottom = Canvas->ClipY, Middle = Canvas->ClipX / 2;
	const FLinearColor Dim(.75f, .75f, .75f), Gilt(1, .82f, .45f);
	const UAelyraReglages* Reglages = ULocalPlayer::GetSubsystem<UAelyraReglages>(Player->GetLocalPlayer());
	// Celle que la personne a choisie, sur l'appareil qu'elle a en main.
	auto Key = [Reglages, Player](const FString& Action) { return Reglages ? Reglages->GetKeyLabel(Action, Player->UsesPad()) : FString(); };

	Bar(24, Bottom - 74, 280, 20, Combat->Health / FMath::Max(1.f, Combat->HealthMax), FLinearColor(.62f, .1f, .1f), FString::Printf(TEXT("Vie %.0f / %.0f"), Combat->Health, Combat->HealthMax));
	Bar(24, Bottom - 50, 280, 16, Combat->Endurance / FMath::Max(1.f, Combat->EnduranceMax), FLinearColor(.1f, .45f, .25f), FString::Printf(TEXT("Endurance %.0f"), Combat->Endurance));
	Bar(24, Bottom - 30, 280, 14, float(Combat->Gauge) / FMath::Max(1, Combat->GaugeMax), FLinearColor(.55f, .42f, .1f), FString::Printf(TEXT("%s  %d / %d"), *Profile->Voie.ToString(), Combat->Gauge, Combat->GaugeMax));
	const FAelyraBelt& Belt = Combat->Belt;
	auto Sip = [&](const TCHAR* Action, FName Item, int32 Count, bool bLeft, float Ready, float Left)
	{
		if (Item.IsNone()) return;
		const float Wait = Ready - Combat->ServerTime();
		const FString Press = Key(Action), Lead = Press.IsEmpty() ? FString() : Press + TEXT(" : ");
		const FString Rest = Wait > 0 ? FString::Printf(TEXT("  %.0f s"), Wait) : FString();
		DrawText(FString::Printf(TEXT("%s%s x%d%s"), *Lead, *FAelyraData::ItemName(Item).ToString(), Count, *Rest), bLeft && Wait <= 0 ? FLinearColor::White : Dim, Left, Bottom - 94, GEngine->GetSmallFont());
	};
	Sip(TEXT("potion"), Belt.Flask, Belt.Flasks, Belt.bFlask, Belt.FlaskReady, 24);
	Sip(TEXT("remede"), Belt.Remedy, Belt.Remedies, Belt.bRemedy, Belt.RemedyReady, 244);
	if (!Belt.Ward.IsNone()) DrawText(FString::Printf(TEXT("Garde : %s, %.0f min"), *Belt.Ward.ToString(), FMath::CeilToFloat((Belt.WardUntil - Combat->ServerTime()) / 60)), Gilt, 24, Bottom - 112, GEngine->GetSmallFont());

	float X = Middle - 5 * 92;
	const TCHAR* Slots[] = {TEXT("technique_1"), TEXT("technique_2"), TEXT("technique_3"), TEXT("technique_4"), TEXT("technique_5"), TEXT("technique_6"), TEXT("technique_7"), TEXT("technique_8"), TEXT("voie_x"), TEXT("voie_l")};
	const TArray<FAelyraAbilityView> Views = Profile->AbilityViews();
	for (int32 Row = 0; Row < int32(UE_ARRAY_COUNT(Slots)); ++Row, X += 92)
	{
		const FName Id = Combat->AbilityAt(Row);
		const FAelyraAbilityView* Found = Id.IsNone() ? nullptr : Views.FindByPredicate([Id](const FAelyraAbilityView& V) { return V.Id == Id; });
		if (!Found) continue;
		const FAelyraAbilityView& View = *Found;
		Bar(X, Bottom - 40, 88, 32, View.Cooldown > 0 ? 1 - View.Remaining / View.Cooldown : 1.f, View.bReady ? FLinearColor(.12f, .3f, .42f, .9f) : FLinearColor(.2f, .2f, .2f, .9f), Key(Slots[Row]));
		DrawText(View.Name.ToString().Left(13), View.bReady ? FLinearColor::White : Dim, X + 6, Bottom - 24, GEngine->GetSmallFont(), .85f);
	}
	if (const AAelyraBody* Foe = Player->GetTarget())
	{
		const UAelyraCombatComponent* Theirs = Foe->GetCombat();
		Bar(Middle - 170, 28, 340, 22, Theirs->Health / FMath::Max(1.f, Theirs->HealthMax), FLinearColor(.62f, .1f, .1f), FString::Printf(TEXT("%s  niv. %d   %.0f / %.0f"), *Foe->Title().ToString(), Theirs->Level, Theirs->Health, Theirs->HealthMax));
		// La posture : pleine, la créature s'ouvre.
		const bool bOpen = Theirs->IsOpen();
		Bar(Middle - 170, 52, 340, 12, bOpen ? 1.f : Theirs->Poise / 100.f, bOpen ? FLinearColor(.95f, .8f, .35f) : FLinearColor(.3f, .42f, .5f), bOpen ? TEXT("ouverte") : FString());
		if (Theirs->IsCasting())
		{
			const float Span = FMath::Max(.01f, Theirs->Casting.End - Theirs->Casting.Start);
			Bar(Middle - 170, 66, 340, 14, (Theirs->ServerTime() - Theirs->Casting.Start) / Span, FLinearColor(.75f, .5f, .1f), TEXT("prépare un coup"));
		}
	}

	float Y = 28;
	const FString Learned = Profile->PointsNext ? FString::Printf(TEXT(" (%d / %d)"), Profile->Points, Profile->PointsNext) : FString();
	Line(FString::Printf(TEXT("%s   niveau %d%s   %lld or"), *Body->Title().ToString(), Profile->Level, *Learned, Profile->Gold), 24, Y, Gilt);
	for (const FAelyraQuestView& Quest : Profile->Journal())
	{
		if (Quest.Status != EAelyraQuestStatus::Active) continue;
		Line(Quest.Title.ToString(), 24, Y);
		Line(Quest.Total > 1 ? FString::Printf(TEXT("   %s  (%d / %d)"), *Quest.Objective.ToString(), Quest.Count, Quest.Total) : TEXT("   ") + Quest.Objective.ToString(), 24, Y, Dim);
	}

	Y = Bottom * .52f;
	if (!Combat->bAlive) Line(FString::Printf(TEXT("Tu es à terre. %s : te relever au refuge"), *Key(TEXT("interagir"))), Middle - 130, Y, Gilt, 1.2f);
	else if (!Profile->With.IsNone())
	{
		const UAelyraRealmSubsystem* Zone = UAelyraRealmSubsystem::Get(this);
		const UAelyraInteractableComponent* Thing = Zone ? Zone->FindThing(Profile->With) : nullptr;
		DrawRect(FLinearColor(0, 0, 0, .6f), Middle - 330, Y - 10, 660, 210);
		int32 Row = 0;                                           // une réponse se choisit avec la touche de la technique du même rang
		auto Answers = [&] { for (const FAelyraEntry& Entry : Player->Entries()) Line(FString::Printf(TEXT("%s : %s"), *(Row < 8 ? Key(Slots[Row++]) : FString()), *Entry.Label.ToString()), Middle - 300, Y, Gilt); };
		if (Thing && Thing->Kind == EAelyraKind::Chest)
		{
			Line(TEXT("Ton coffre"), Middle - 310, Y, Gilt, 1.2f);
			Line(FString::Printf(TEXT("%lld or déposé, %d objets"), Profile->Account, Profile->Vault.Num()), Middle - 310, Y);
			Answers();
			for (const FAelyraStack& Stack : Profile->Vault) Line(FString::Printf(TEXT("%s x%lld"), *FAelyraData::ItemName(Stack.Item).ToString(), Stack.Count), Middle - 300, Y, Dim);
		}
		else
		{
			if (Thing) Line(Thing->Title().ToString(), Middle - 310, Y, Gilt, 1.2f);
			for (const FAelyraTopic& Topic : Profile->Talk())
				for (const FAelyraLine& Said : Topic.Lines) Line(Said.Text.ToString(), Middle - 310, Y);
			Answers();
		}
		Line(FString::Printf(TEXT("%s : fermer"), *Key(TEXT("interagir"))), Middle - 310, Y, Dim);
	}
	else if (const FAelyraFocus& Focus = Player->GetFocusFinder()->Current; !Focus.Target.IsEmpty())
		Line(FString::Printf(TEXT("%s : %s  %s"), *Key(TEXT("interagir")), *Focus.Prompt.ToString(), *Focus.Title.ToString()), Middle - 90, Y, Gilt, 1.2f);
	if (Player->NoticeAge() < 3)
	{
		Y = Bottom * .72f;
		Line(Player->LastNotice(), Middle - 120, Y, FLinearColor(1, .6f, .5f));
	}
}

// La voix. Le signe suit le micro, jamais la touche ; une touche qui ne mène à rien dit pourquoi.
void AAelyraHUD::DrawVoice()
{
	const UAelyraVoiceSubsystem* Voice = UAelyraVoiceSubsystem::Get(this);
	if (!Voice) return;
	const FAelyraVoiceState& State = Voice->GetState();
	const TCHAR* const To[] = {TEXT("autour de toi"), TEXT("à ton groupe"), TEXT("à ta guilde")};
	const TCHAR* const Of[] = {TEXT(""), TEXT("  (groupe)"), TEXT("  (guilde)")};
	const FString Why = Voice->Why().ToString();
	float Y = Canvas->ClipY - 136;       // au-dessus des fioles et de la garde
	if (State.bOpen) Bar(24, Y, 280, 20, State.Level, FLinearColor(.7f, .16f, .1f), FString(TEXT("Micro ouvert, ")) + To[uint8(State.Channel)]);
	else if (State.bOpening) Line(TEXT("Le micro s'ouvre"), 24, Y, FLinearColor(.75f, .75f, .75f));
	else if (Voice->AskedAge() < 4 && !Why.IsEmpty()) Line(Why, 24, Y, FLinearColor(1, .6f, .5f));
	Y = Canvas->ClipY * .4f;
	for (const FAelyraVoice& One : State.Around)
	{
		if (!One.bTalking) continue;
		const AAelyraBody* Speaker = Cast<AAelyraBody>(Voice->BodyOf(One.Who));
		Line((Speaker ? Speaker->Title().ToString() : One.Who) + Of[uint8(One.Channel)], Canvas->ClipX - 260, Y);
	}
}
