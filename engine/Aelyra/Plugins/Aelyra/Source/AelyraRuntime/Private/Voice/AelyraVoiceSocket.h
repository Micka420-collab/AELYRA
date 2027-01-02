// Une prise UDP vers le relais vocal. Un seul fil s'en sert à la fois. À créer sur le fil du jeu, qui charge les prises du moteur.
#pragma once
#include "CoreMinimal.h"
#include "HAL/PlatformTime.h"
#include <string>
#include <string_view>

class FInternetAddr;
class FSocket;
class ISocketSubsystem;

// L'heure de la voix, en millisecondes. Elle ne recule jamais, et tous les fils lisent la même.
inline uint64 AelyraVoiceNow() { return uint64(FPlatformTime::Seconds() * 1000); }

class FAelyraVoiceSocket
{
public:
	FAelyraVoiceSocket();
	~FAelyraVoiceSocket();
	FAelyraVoiceSocket(const FAelyraVoiceSocket&) = delete;
	FAelyraVoiceSocket& operator=(const FAelyraVoiceSocket&) = delete;

	// Cherche l'adresse, ce qui peut prendre des secondes : jamais depuis le fil du jeu. Un nom mène parfois à plusieurs adresses,
	// dont une que ce réseau n'atteint pas : chaque nouvel essai prend la suivante.
	bool Open(const std::string& Address, uint16 Port);
	void Close();
	bool IsOpen() const { return Socket != nullptr; }
	void Send(std::string_view Packet);
	// Faux : plus rien pour l'instant. Un paquet venu d'ailleurs que du relais est rendu vide : il compte dans la limite de l'appelant.
	bool Receive(std::string& Packet);
	void Wait(uint32 Ms);

private:
	ISocketSubsystem* Sockets;
	FSocket* Socket = nullptr;
	TSharedPtr<FInternetAddr> Relay, From;
	uint32 Tries = 0;
	uint8 Room[2048];  // plus que le plus gros paquet du relais
};
