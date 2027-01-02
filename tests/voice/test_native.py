"""Ce que la voix du jeu (native/voice) recopie d'ailleurs reste d'accord avec sa source.

Le C++ ne lit pas les fichiers de `design/data` : ses quelques nombres sont écrits en dur, et vérifiés ici. De même pour les fichiers
de Monocypher, qui ne doivent jamais être retouchés chez nous.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]
VOICE = ROOT / "native" / "voice"
CIPHER = ROOT / "native" / "third_party" / "monocypher"


def number(path, name):
    """La valeur d'une constante, en C++ ou en Rust."""
    found = re.findall(r"\b%s(?:: \w+)? ?= ?(\d+)|\b%s = (\d+)\)" % (name, name), (ROOT / path).read_text("utf-8"))
    assert len(found) == 1, (path, name, found)
    return int("".join(found[0]))


class Native(unittest.TestCase):
    def test_monocypher_est_celui_de_son_auteur(self):
        page = (CIPHER / "PROVENANCE.md").read_text("utf-8")
        known = {name: digest for digest, name in re.findall(r"^([0-9a-f]{64})  (\S+)$", page, re.M)}
        here = {p.name: sha256(p.read_bytes()).hexdigest() for p in CIPHER.iterdir() if p.name != "PROVENANCE.md"}
        self.assertEqual(here, known)
        self.assertEqual(len(here), 3)

    def test_les_nombres_viennent_des_donnees(self):
        data = json.loads((ROOT / "design" / "data" / "voice.json").read_text("utf-8"))
        rules, codec = data["rules"], data["codec"]
        contract = json.loads((ROOT / "server" / "contract.json").read_text("utf-8"))
        sound = dict(contract["groups"]["talk_up"]["messages"]["sound"])
        self.assertEqual(codec["name"], "opus")
        self.assertEqual(number("native/voice/opus_codec.h", "kBitrate"), codec["kbps"] * 1000)
        self.assertEqual(number("native/voice/codec.h", "kSliceMs"), codec["slice_ms"])
        self.assertEqual(number("native/voice/codec.h", "kFrame"), number("native/voice/codec.h", "kRate") * codec["slice_ms"] // 1000)
        self.assertEqual((sound["opus"], sound["before"]), ("bytes:%d" % number("native/voice/codec.h", "kMostOpus"),) * 2)
        self.assertEqual(number("native/voice/ears.h", "kReceipt"), rules["report_window_s"] * 1000)
        self.assertEqual(number("native/voice/post.h", "every"), 1000 // rules["update_hz"])
        self.assertEqual(number("native/voice/seal.h", "kMost"), number("server/crates/voiced/src/session.rs", "MOST"))

    def test_un_groupe_complet_s_entend_toujours_en_entier(self):
        """Le groupe passe d'abord, sans toucher aux places gardées pour les voix proches : tous ses autres membres y tiennent."""
        rules = json.loads((ROOT / "design" / "data" / "voice.json").read_text("utf-8"))["rules"]
        party = json.loads((ROOT / "design" / "data" / "network.json").read_text("utf-8"))["party"]
        self.assertLessEqual(party["max"] - 1, rules["speakers_max"] - rules["near_min"])


if __name__ == "__main__":
    unittest.main()
