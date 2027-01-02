#include "Voice/AelyraVoiceSocket.h"

#include "AddressInfoTypes.h"
#include "AelyraNative.h"
#include "AelyraTypes.h"
#include "IPAddress.h"
#include "SocketSubsystem.h"
#include "Sockets.h"

FAelyraVoiceSocket::FAelyraVoiceSocket() : Sockets(ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)) {}
FAelyraVoiceSocket::~FAelyraVoiceSocket() { Close(); }

bool FAelyraVoiceSocket::Open(const std::string& Address, uint16 Port)
{
	Close();
	if (!Sockets) return false;
	const FAddressInfoResult Found = Sockets->GetAddressInfo(*AelyraNative::ToString(Address), nullptr, EAddressInfoFlags::OnlyUsableAddresses, NAME_None, ESocketType::SOCKTYPE_Datagram);
	if (Found.Results.IsEmpty())
	{
		UE_LOG(LogAelyra, Warning, TEXT("Voix : adresse du relais introuvable"));
		return false;
	}
	Relay = Found.Results[int32(Tries++ % uint32(Found.Results.Num()))].Address;
	Relay->SetPort(Port);
	const FName Family = Relay->GetProtocolType();
	From = Sockets->CreateInternetAddr(Family);
	Socket = Sockets->CreateSocket(NAME_DGram, TEXT("AelyraVoix"), Family);
	if (!Socket) return false;
	int32 Got = 0;
	Socket->SetReceiveBufferSize(256 * 1024, Got);  // douze voix pendant qu'un chargement occupe la machine
	if (Socket->SetNonBlocking(true)) return true;
	Close();
	return false;
}

void FAelyraVoiceSocket::Close()
{
	if (!Socket) return;
	Socket->Close();
	Sockets->DestroySocket(Socket);
	Socket = nullptr;
}

void FAelyraVoiceSocket::Send(std::string_view Packet)
{
	int32 Sent = 0;
	if (Socket) Socket->SendTo(reinterpret_cast<const uint8*>(Packet.data()), int32(Packet.size()), Sent, *Relay);
}

bool FAelyraVoiceSocket::Receive(std::string& Packet)
{
	int32 Size = 0;
	if (!Socket || !Socket->RecvFrom(Room, int32(sizeof Room), Size, *From, ESocketReceiveFlags::None) || Size <= 0) return false;
	if (*From == *Relay) Packet.assign(reinterpret_cast<const char*>(Room), size_t(Size));
	else Packet.clear();
	return true;
}

void FAelyraVoiceSocket::Wait(uint32 Ms)
{
	if (Socket) Socket->Wait(ESocketWaitConditions::WaitForRead, FTimespan::FromMilliseconds(double(Ms)));
}
