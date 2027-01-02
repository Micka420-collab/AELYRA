"""La couture des trempes a deux écritures : Python pour l'atelier, HLSL pour le moteur. Cet essai compile la seconde en C++ et
compare les deux point par point. Il ne dit rien du rendu dans Unreal."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from tools.objets.atelier import couture as C

HLSL = Path(__file__).resolve().parents[1] / "unreal/couture.hlsl"
COMPILATEUR = shutil.which("g++") or shutil.which("clang++")

# Ce qu'il faut de HLSL pour ce fichier, en simple précision comme sur une carte graphique.
CALE = """
#include <cmath>
#include <cstdio>
namespace hlsl {
using std::sin; using std::cos; using std::exp; using std::sqrt; using std::floor; using std::atan2;
struct float2 { float x, y; float2(float a, float b) : x(a), y(b) {} };
struct float3 { float x, y, z; float3(float a, float b, float c) : x(a), y(b), z(c) {} };
struct float4 { float x, y, z, w; float4(float a, float b, float c, float d) : x(a), y(b), z(c), w(d) {} };
float2 operator-(float2 a, float2 b) { return float2(a.x - b.x, a.y - b.y); }
float2 operator-(float2 a, float b) { return float2(a.x - b, a.y - b); }
float2 operator*(float2 a, float b) { return float2(a.x * b, a.y * b); }
float3 operator+(float3 a, float3 b) { return float3(a.x + b.x, a.y + b.y, a.z + b.z); }
float3 operator-(float3 a, float3 b) { return float3(a.x - b.x, a.y - b.y, a.z - b.z); }
float3 operator*(float3 a, float b) { return float3(a.x * b, a.y * b, a.z * b); }
float max(float a, float b) { return a > b ? a : b; }
float min(float a, float b) { return a < b ? a : b; }
int min(int a, int b) { return a < b ? a : b; }
float saturate(float a) { return a < 0 ? 0 : a > 1 ? 1 : a; }
float dot(float2 a, float2 b) { return a.x * b.x + a.y * b.y; }
float length(float2 a) { return sqrtf(dot(a, a)); }
float abs(float a) { return fabsf(a); }
float smoothstep(float a, float b, float x) { x = saturate((x - a) / (b - a)); return x * x * (3 - 2 * x); }
"""
PRINCIPAL = """
}
int main() {
    hlsl::AelyraCouture c; float a[8];
    while (fread(a, 4, 8, stdin) == 8) {
        float f, h, t; hlsl::float4 r = c.calcule(hlsl::float4(a[0], a[1], a[2], a[3]), a[4], a[5], a[6], a[7], f, h, t);
        float s[7] = {r.x, r.y, r.z, r.w, f, h, t}; fwrite(s, 4, 7, stdout);
    }
}
"""


def moteur(c, n, temps, flou, long):
    """Le calcul du moteur pour chaque ligne de `c` : couleur, clarté, fil, halo, trou."""
    texte = HLSL.read_text("utf-8").split("// ---- appel")[0]
    texte = re.sub(r"\bout float (\w+)", r"float &\1", texte)
    with tempfile.TemporaryDirectory() as d:
        source, binaire = Path(d) / "couture.cpp", Path(d) / "couture"
        source.write_text(CALE + texte + PRINCIPAL, "utf-8")
        fait = subprocess.run([COMPILATEUR, "-std=c++17", "-O1", "-w", str(source), "-o", str(binaire)], capture_output=True, text=True)
        if fait.returncode:
            raise AssertionError("couture.hlsl ne compile pas :\n" + fait.stderr[:2000])
        x = np.column_stack([c, *(np.broadcast_to(v, len(c)) for v in (n, temps, flou, long))]).astype("<f4")
        return np.frombuffer(subprocess.run([str(binaire)], input=x.tobytes(), check=True, capture_output=True).stdout, "<f4").reshape(-1, 7)


@unittest.skipUnless(COMPILATEUR, "aucun compilateur C++")
class DeuxEcritures(unittest.TestCase):
    def setUp(s):
        g = np.random.default_rng(7)
        a = g.uniform(0, 2 * np.pi, 20000)
        r = g.choice([1.0, 0.8, 0.5, 0.1], 20000)              # de près, puis de plus en plus loin : la moyenne remplace les points
        s.c = np.column_stack([0.5 + 0.5 * r * np.cos(a), 0.5 + 0.5 * r * np.sin(a), g.uniform(0.02, 0.98, 20000), g.uniform(0, 1, 20000)])

    def test_meme_couture_a_chaque_palier(s):
        for n in range(1, 6):
            for flou, long in ((0.02, 100.0), (0.12, 60.0)):
                fil, halo, trou, couleur = C.lit(s.c, n, flou, long)
                r = moteur(s.c, n, 1.3, flou, long)
                attendu = np.column_stack([couleur, C.battement(s.c[:, 3], 1.3, n), fil, halo, trou])
                # un bord net peut tomber d'un côté ou de l'autre de l'arrondi : un point sur mille y a droit
                loin = (np.abs(r - attendu).max(1) > 4e-3).mean()
                s.assertLess(loin, 1e-3, f"palier {n}, flou {flou} : {loin:.2%} des points diffèrent")

    def test_le_battement_suit_le_palier(s):
        c = np.tile([1.0, 0.5, 0.5, 0.25], (4000, 1))
        temps = np.linspace(0, C.CYCLE, 4000, endpoint=False)
        for n in range(1, 6):
            k = moteur(c, n, temps, 0.02, 100.0)[:, 3]
            s.assertEqual(int(((k[1:] > 0.6) & (k[:-1] <= 0.6)).sum()), n, "autant de battements que de trempes")
            s.assertAlmostEqual(float(k[-1]), C.REPOS, 3, "puis le silence")

    def test_sans_trempe_rien_ne_change(s):
        s.assertEqual(float(np.abs(moteur(s.c, 0, 2.0, 0.02, 100.0)).max()), 0.0)

    def test_les_moyennes_recopiees_sont_les_bonnes(s):
        ecrites = re.search(r"float moyenne\(int n\) \{ return (.*?); \}", HLSL.read_text("utf-8")).group(1)
        s.assertEqual([float(x) for x in re.findall(r"[?:] (0\.\d+)", ecrites)], C.MOYENNES)


class Lecture(unittest.TestCase):
    def test_cinq_points_differents_sans_les_couleurs(s):
        """Une personne qui ne voit pas les couleurs doit distinguer les paliers : leurs dessins se recouvrent peu."""
        x, t = np.meshgrid(np.linspace(-C.PAS / 2, C.PAS / 2, 120), np.linspace(-1.4, 1.4, 112))
        d = [C.dessin(x, t, n) > 0 for n in range(1, 6)]
        for i in range(5):
            for j in range(i):
                s.assertLess((d[i] & d[j]).sum() / (d[i] | d[j]).sum(), 0.62, f"paliers {j + 1} et {i + 1} trop proches")
        s.assertLess(d[0].mean(), d[4].mean(), "la couture grossit avec les trempes")


if __name__ == "__main__":
    unittest.main()
