"""Photographie une scène montée dans Unreal, depuis ses propres caméras, et mesure ce qu'elle coûte.

À lancer dans l'éditeur, hors partie, la carte ouverte, après construire_scene.py :

    py "C:/chemin/capturer_scene.py" "C:/chemin/paquet"                       les instants choisis dans scene.json
    py "C:/chemin/capturer_scene.py" "C:/chemin/paquet" 6,23.5,80,104 2560    ces instants-là, en 2560 de large

Ce sont des captures de l'éditeur, pas du jeu compilé. Le script rend la main tout de suite et travaille au fil des images :
à chaque instant il place la séquence, laisse la lumière se poser, photographie, puis passe au suivant. Images et bilan dans
Saved/Scenes/. La carte n'est ni modifiée ni enregistrée ; la séquence est refermée à la fin, même après une erreur.
"""
import json
import os
import sys
import time

import unreal as u

ATTENTE = 75            # images laissées à Lumen, aux ombres et aux textures pour se poser
MESURE = 30             # les dernières servent à mesurer
PATIENCE = 40.          # secondes accordées à l'écriture d'une capture


class Photographe:
    def __init__(self, dossier, instants=None, large=1920):
        with open(os.path.join(dossier, "scene.json"), encoding="utf-8") as f:
            self.s = json.load(f)
        self.instants = [float(t) for t in instants or self.s["photos"]]
        if not all(0 <= t * self.s["ips"] < self.s["images"] for t in self.instants):
            raise ValueError("un instant est hors de la scène")
        self.taille = int(large), int(round(int(large) * self.s["capteur"][1] / self.s["capteur"][0] / 2)) * 2
        self.sortie = os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir()), "Scenes")
        os.makedirs(self.sortie, exist_ok=True)
        self.bilan = {"scene": self.s["scene"], "nature": "captures de l'éditeur", "moteur": u.SystemLibrary.get_engine_version(), "taille": self.taille, "termine": False, "photos": [], "erreurs": []}
        self.ed = u.LevelSequenceEditorBlueprintLibrary
        self.k, self.tic, self.durees, self.depuis, self.poignee, self.ouverte = 0, 0, [], None, None, False

    def commencer(self):
        if u.get_editor_subsystem(u.LevelEditorSubsystem).is_in_play_in_editor():
            raise RuntimeError("arrêter la partie d'abord")
        nom = f"/Game/Aelyra/Scenes/{self.s['nom_asset']}/LS_{self.s['nom_asset']}"
        q = u.load_asset(nom) if u.EditorAssetLibrary.does_asset_exist(nom) else None
        if not isinstance(q, u.LevelSequence):
            raise RuntimeError("la scène n'est pas montée : construire_scene.py d'abord")
        if not self.ed.open_level_sequence(q):
            raise RuntimeError("la séquence ne s'ouvre pas")
        self.ouverte = True
        self.ed.set_lock_camera_cut_to_viewport(True)
        self.poignee = u.register_slate_post_tick_callback(self.image)

    def fichier(self, t):
        return os.path.join(self.sortie, f"{self.s['scene']}-{t:07.3f}.png".replace(".", "_", 1))

    def image(self, delta):
        """Appelée par l'éditeur à chaque image."""
        try:
            self.avancer(delta)
        except Exception as x:
            self.bilan["erreurs"].append(f"{type(x).__name__} : {x}")
            self.finir()

    def avancer(self, delta):
        if self.k == len(self.instants):
            self.bilan["termine"] = True
            return self.finir()
        t = self.instants[self.k]
        if self.tic == 0:
            self.ed.set_current_time(int(round(t * self.s["ips"])))
            self.ed.force_update()
            self.durees = []
        elif self.tic > ATTENTE - MESURE and self.depuis is None:
            self.durees.append(delta)
        self.tic += 1
        if self.tic <= ATTENTE:
            return None
        f = self.fichier(t)
        if self.depuis is None:
            if os.path.exists(f):
                os.remove(f)                                # l'ancienne capture du même instant, faite par ce script
            if not u.AutomationLibrary.take_high_res_screenshot(self.taille[0], self.taille[1], f):
                raise RuntimeError("capture refusée")
            self.depuis = time.time()
        elif os.path.exists(f) and os.path.getsize(f):
            d = sorted(self.durees)
            self.bilan["photos"].append({"t": t, "fichier": os.path.basename(f), "octets": os.path.getsize(f), "ms_mediane": round(1000 * d[len(d) // 2], 1), "ms_pire": round(1000 * d[-1], 1)})
            self.k, self.tic, self.depuis = self.k + 1, 0, None
        elif time.time() - self.depuis > PATIENCE:
            raise RuntimeError(f"rien d'écrit pour {t} s")
        return None

    def finir(self):
        if self.poignee is not None:
            u.unregister_slate_post_tick_callback(self.poignee)
            self.poignee = None
        if self.ouverte:
            self.ed.set_lock_camera_cut_to_viewport(False)
            self.ed.close_level_sequence()
            self.ouverte = False
        with open(os.path.join(self.sortie, f"{self.s['scene']}-captures.json"), "w", encoding="utf-8") as f:
            json.dump(self.bilan, f, ensure_ascii=False, indent=1)
        u.log(f"[scene] {len(self.bilan['photos'])} captures sur {len(self.instants)}" + "".join(" ; " + e for e in self.bilan["erreurs"]))


def capturer(dossier, instants=None, large=1920):
    p = Photographe(dossier, instants, large)
    try:
        p.commencer()
    except Exception as x:
        p.bilan["erreurs"].append(f"{type(x).__name__} : {x}")
        p.finir()
    return p


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("il manque le dossier du paquet")
    EN_COURS = capturer(sys.argv[1], sys.argv[2].split(",") if len(sys.argv) > 2 else None, sys.argv[3] if len(sys.argv) > 3 else 1920)
