// Règles d'AELYRA vues depuis Unreal. Seul endroit où les en-têtes sans Unreal entrent dans le module, et où les unités se convertissent.
#pragma once
#include "CoreMinimal.h"

THIRD_PARTY_INCLUDES_START
#include "zone/realm.h"
THIRD_PARTY_INCLUDES_END

namespace AelyraNative
{
	// Mètres et centimètres. Mêmes axes des deux côtés.
	inline constexpr double Meter = 100.0;

	inline aelyra::Spot ToSpot(const FVector& V) { return {V.X / Meter, V.Y / Meter, V.Z / Meter}; }
	inline FVector ToVector(const aelyra::Spot& S) { return FVector(S.x, S.y, S.z) * Meter; }

	inline FString ToString(const std::string& S) { return FString(FUTF8ToTCHAR(S.data(), int32(S.size()))); }
	inline FName ToName(const std::string& S) { return S.empty() ? FName() : FName(*ToString(S)); }
	inline std::string ToStd(const FString& S) { const FTCHARToUTF8 U(*S); return std::string(U.Get(), size_t(U.Length())); }
	inline std::string ToStd(FName N) { return N.IsNone() ? std::string() : ToStd(N.ToString()); }
}
