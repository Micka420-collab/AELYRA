#include "Voice/AelyraMicrophone.h"

#include "AelyraTypes.h"
#include "AudioCaptureCore.h"
#include "HAL/PlatformMisc.h"
#include "Misc/ScopeLock.h"
#include "Voice/AelyraVoiceSocket.h"

using aelyra::voice::Mic;

FAelyraMicrophone::FAelyraMicrophone(aelyra::voice::Headset& To) : Headset(To), Thread(TEXT("AelyraMicro"), [this] { Run(); }, 0, TPri_AboveNormal) {}

FAelyraMicrophone::~FAelyraMicrophone()
{
	bStopping = true;
	Bell->Trigger();
	Thread.Join();
}

void FAelyraMicrophone::Open(bool bOpen)
{
	bWanted = bOpen;
	Bell->Trigger();
}

void FAelyraMicrophone::Choose(const FString& Id)
{
	{
		FScopeLock Lock(&Door);
		if (Device.Equals(Id)) return;
		Device = Id;
	}
	bMoved = true;
	Bell->Trigger();
}

void FAelyraMicrophone::Find()
{
	bFind = true;
	Bell->Trigger();
}

void FAelyraMicrophone::Found(TArray<FAelyraMicrophoneName>& Out, uint32& Seen) const
{
	FScopeLock Lock(&Door);
	if (Seen == Edition) return;
	Seen = Edition;
	Out = Names;
}

void FAelyraMicrophone::Run()
{
#if PLATFORM_WINDOWS
	FPlatformMisc::CoInitialize();
#endif
	{
		Audio::FAudioCapture Capture;
		bool bOpen = false;
		while (!bStopping)
		{
			Bell->Wait(bOpen ? uint32(Mute / 3) : MAX_uint32);
			if (bFind.exchange(false)) List(Capture);
			const bool bWant = bWanted && !bStopping, bLost = bOpen && AelyraVoiceNow() > HeardAt + Mute;
			if (bOpen && (!bWant || bMoved || bLost))
			{
				Capture.StopStream();
				Capture.CloseStream();
				bOpen = false;
				// Débranché en pleine phrase : elle s'arrête, et ne reprendra pas toute seule.
				if (bWant && bLost)
				{
					Headset.opened(Mic::Missing);
					continue;
				}
			}
			if (!bWant || bOpen) continue;
			const Mic Got = Start(Capture);
			bOpen = Got == Mic::Fine;
			if (!bOpen) UE_LOG(LogAelyra, Warning, TEXT("Voix : %s"), Got == Mic::Missing ? TEXT("aucun micro branché") : TEXT("le micro ne s'ouvre pas"));
			Headset.opened(Got);
		}
		if (bOpen)
		{
			Capture.StopStream();
			Capture.CloseStream();
		}
	}
#if PLATFORM_WINDOWS
	FPlatformMisc::CoUninitialize();
#endif
}

void FAelyraMicrophone::List(Audio::FAudioCapture& Capture)
{
	TArray<Audio::FCaptureDeviceInfo> All;
	Capture.GetCaptureDevicesAvailable(All);
	FScopeLock Lock(&Door);
	++Edition;
	Names.Reset();
	// Certains systèmes rendent aussi les sorties, sans aucune entrée.
	for (const Audio::FCaptureDeviceInfo& Row : All)
	{
		if (Row.InputChannels <= 0) continue;
		FAelyraMicrophoneName& Name = Names.AddDefaulted_GetRef();
		Name.Id = Row.DeviceId;
		Name.Name = Row.DeviceName;
	}
}

Mic FAelyraMicrophone::Start(Audio::FAudioCapture& Capture)
{
	bMoved = false;
	FString Wanted;
	{
		FScopeLock Lock(&Door);
		Wanted = Device;
	}
	Audio::FAudioCaptureDeviceParams Params;
	Audio::FCaptureDeviceInfo Info;
	if (!Wanted.IsEmpty())
	{
		TArray<Audio::FCaptureDeviceInfo> All;
		Capture.GetCaptureDevicesAvailable(All);
		const int32 At = All.IndexOfByPredicate([&Wanted](const Audio::FCaptureDeviceInfo& Row) { return Row.DeviceId.Equals(Wanted); });
		// Débranché depuis : celui que le système propose.
		if (At != INDEX_NONE && Capture.GetCaptureDeviceInfo(Info, At) && Info.DeviceId.Equals(Wanted)) Params.DeviceIndex = At;
	}
	if (!Capture.GetCaptureDeviceInfo(Info, Params.DeviceIndex) || Info.InputChannels <= 0) return Mic::Missing;
	Audio::FOnAudioCaptureFunction Take = [this](const void* Sound, int32 Frames, int32 Channels, int32 Rate, double, bool)
	{
		HeardAt = AelyraVoiceNow();
		if (Sound && Frames > 0 && Channels > 0) Headset.sound(static_cast<const float*>(Sound), size_t(Frames), size_t(Channels), Rate);
	};
	const uint32 Chunk = uint32(FMath::Clamp(Info.PreferredSampleRate, 8000, 192000)) / 100;  // dix millisecondes
	if (Capture.OpenAudioCaptureStream(Params, MoveTemp(Take), Chunk) && Capture.StartStream())
	{
		HeardAt = AelyraVoiceNow() + Mute;      // l'ouverture a pu durer, et un casque sans fil met parfois deux secondes de plus à donner son premier son
		return Mic::Fine;
	}
	Capture.CloseStream();
	return Mic::Refused;
}
