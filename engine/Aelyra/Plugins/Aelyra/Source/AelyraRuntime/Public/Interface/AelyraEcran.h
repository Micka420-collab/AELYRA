// Un écran d'AELYRA dans Unreal : construit ses widgets d'après une fiche JSON, puis applique ce que dit l'écran portable.
//
// Aucune règle et aucun texte ici : tout vient de native/interface, essayé sans Unreal. Il n'y a ni Tick ni liaison évaluée à
// chaque image ; un écran ouvert et immobile ne coûte que son dessin. UAelyraEcrans crée, ouvre et ferme ces widgets.
#pragma once
#include "Blueprint/UserWidget.h"
#include "Templates/PimplPtr.h"
#include <string>
#include "AelyraEcran.generated.h"

class UAelyraEcrans;
struct FAelyraEcranBody;
namespace aelyra::ui { class Screen; }

UCLASS(NotBlueprintable, meta = (DisableNativeTick))
class AELYRARUNTIME_API UAelyraEcran : public UUserWidget
{
	GENERATED_BODY()
public:
	// À appeler juste après CreateWidget. Faux si la fiche manque ou ne se construit pas ; la raison est dans le journal.
	bool Setup(FName InId, UAelyraEcrans& InHost);
	aelyra::ui::Screen& GetScreen() const;
	FName GetId() const { return Id; }

	void Reveal();                                               // à l'ouverture, une fois posé dans la fenêtre
	void Conceal();                                              // à la fermeture : rend les images, garde l'état
	void Flush();                                                // affiche ce qui a changé et transmet demandes, sons et fermeture
	void ImageReady(const FString& Key);
	bool IsStuck() const;                                        // fermeture demandée, mais la touche n'a jamais été relâchée
	void Listen(const FString& Kind);                            // « clavier » ou « manette » : la prochaine touche va à l'écran. Vide : plus rien
	void Restyle();                                              // taille du texte, contraste ou aide des touches : si l'un a changé

protected:
	virtual FReply NativeOnKeyDown(const FGeometry& Geometry, const FKeyEvent& Event) override;
	virtual FReply NativeOnKeyUp(const FGeometry& Geometry, const FKeyEvent& Event) override;
	virtual FNavigationReply NativeOnNavigation(const FGeometry& Geometry, const FNavigationEvent& Event, const FNavigationReply& Default) override;
	virtual FReply NativeOnAnalogValueChanged(const FGeometry& Geometry, const FAnalogInputEvent& Event) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& Geometry, const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseButtonDoubleClick(const FGeometry& Geometry, const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& Geometry, const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseMove(const FGeometry& Geometry, const FPointerEvent& Event) override;
	virtual FReply NativeOnMouseWheel(const FGeometry& Geometry, const FPointerEvent& Event) override;
	virtual void NativeOnMouseLeave(const FPointerEvent& Event) override;
	virtual void NativeOnMouseCaptureLost(const FCaptureLostEvent& Event) override;
	virtual FCursorReply NativeOnCursorQuery(const FGeometry& Geometry, const FPointerEvent& Event) override;

private:
	TPimplPtr<FAelyraEcranBody> Body;
	UPROPERTY(Transient) TArray<TObjectPtr<UWidget>> Inner;      // un widget par nœud de la fiche
	UPROPERTY(Transient) TArray<TObjectPtr<UWidget>> Outer;      // le même, ou la boîte de taille qui l'entoure
	UPROPERTY(Transient) TObjectPtr<UWidget> Ghost;              // ce que la souris emporte
	TWeakObjectPtr<UAelyraEcrans> Host;
	FName Id;

	void Build();
	UWidget* Make(int32 Part);
	void Attach(int32 Part);
	void Apply();
	void Show(int32 Part);
	void Paint(int32 Part);                                      // image ou couleur du nœud, dans son état actuel
	void Look(int32 Part, const std::string& Name);
	void Dress(int32 Part);                                      // police, couleur et hauteur d'un texte, selon les réglages
	void Ink(int32 Part);

	int32 HitAt(const FVector2D& Point) const;                  // widget sensible le plus haut sous ce point, ou INDEX_NONE
	void Hover(int32 Part);
	void Slide(const FVector2D& Point);
	bool Explore(const FVector2D& Point, const FVector2D& Way, double Zoom);   // parcourt la carte ; Point et Way en pixels d'écran
	bool IsOnMap(int32 Part) const;
	void Carry(const FVector2D& Point);
	void Let(bool bDrop, const FVector2D& Point);               // fin d'un appui, avec ou sans dépôt
	bool Send(uint8 Gesture, int32 Part);                        // Gesture : aelyra::ui::Mouse
	void Do(uint8 Gesture);                                      // Gesture : aelyra::ui::Act
	void Hear(const FKey& Key, uint32 Code);                     // touche attendue par l'écran des réglages
	FReply Typed(int32 Part, const FKeyEvent& Event);
	bool IsTyping() const;
	void Leave();                                                // rend la main au jeu, touche relâchée
	void Turn();                                                 // page tournée : texte ramené en haut, entrée douce
	void FadeIn();
	void Stir();                                                 // entrées en scène et battements : lance ceux qui paraissent, arrête les autres
	bool Sway();                                                 // une image de mouvement ; faux quand plus rien ne bouge
};
