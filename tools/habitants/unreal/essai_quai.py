"""Étape 3 : une vraie partie sur le quai avec six habitants. Mesure, photographie, puis enlève tout ce qu'elle a posé.

Les corps sont posés dans la carte ouverte le temps de la partie, jamais enregistrés. Rend la main tout de suite : c'est
fini quand Saved/Habitants/Essai-quai.json contient "statut" différent de "En cours" (moins de quatre minutes).
"""
import csv
import glob
import gzip
import json
import math
import os
import sys
import time
import traceback

import unreal as u

ICI = os.path.dirname(os.path.abspath(__file__))
JEU = os.path.join(ICI, "jeu")
if JEU not in sys.path:
    sys.path.insert(0, JEU)
for n in ("orea_foule", "orea_partition"):
    sys.modules.pop(n, None)
import orea_foule
import orea_play as jeu

SAVED = u.Paths.convert_relative_path_to_full(u.Paths.project_saved_dir())
SORTIE = os.path.join(SAVED, "Habitants")
IMAGES = os.path.join(SORTIE, "captures")
HEURE = json.load(open(os.path.join(JEU, "essai.json"), encoding="utf-8"))["heure"]
RUE = (-146.6, .35, 180., -7.)
FREIN = "bThrottleCPUWhenNotForeground"
LIMITE = 260.


def moyenne(L):
    return round(sum(L) / max(len(L), 1), 3)


def cadence(L):
    d = sorted(L)
    return dict(images=len(d), moyenne_ms=moyenne(d), mediane_ms=round(d[len(d) // 2], 2), p95_ms=round(d[int(len(d) * .95)], 2), pire_ms=round(d[-1], 2)) if d else {}


def colonnes(nom):
    """Temps du moteur lus dans le relevé CSV d'Unreal, s'il existe."""
    L = sorted(glob.glob(os.path.join(SAVED, "Profiling", "CSV", nom + ".csv*")), key=os.path.getmtime)
    if not L:
        return {}
    with (gzip.open if L[-1].endswith(".gz") else open)(L[-1], "rt", encoding="utf-8", errors="replace", newline="") as f:
        T = list(csv.reader(f))
    r = {}
    for i, n in enumerate(T[0] if T else []):
        if n in ("FrameTime", "GameThreadTime", "RenderThreadTime", "GPUTime", "RHIThreadTime"):
            v = []
            for x in T[1:]:
                try:
                    v.append(float(x[i]))
                except (ValueError, IndexError):
                    pass
            r[n] = moyenne(v)
    return r


class Essai:
    def __init__(self):
        self.niveau = u.get_editor_subsystem(u.LevelEditorSubsystem)
        self.acteurs = u.get_editor_subsystem(u.EditorActorSubsystem)
        monde = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
        if self.niveau.is_in_play_in_editor() or not monde.get_path_name().startswith("/Game/Orea/L_Quai"):
            raise RuntimeError("ouvrir L_Quai, hors jeu")
        os.makedirs(IMAGES, exist_ok=True)
        for f in glob.glob(os.path.join(IMAGES, "*.png")):
            os.remove(f)
        self.r = dict(statut="En cours", mesures={}, captures=[], notes=[], gens={})
        self.poses, self.foule, self.session, self.suit, self.pousse = [], None, None, None, None
        self.dernier, self.durees, self.fini = None, None, False
        self.perf = u.get_default_object(u.load_class(None, "/Script/UnrealEd.EditorPerformanceSettings"))
        self.frein = self.perf.get_editor_property(FREIN)
        self.air = None

    # ---- avant la partie
    def pose(self):
        with open(os.path.join(u.Paths.convert_relative_path_to_full(u.Paths.project_content_dir()), "Orea", "Habitants", "Habitants.json"), encoding="utf-8") as f:
            fiche = json.load(f)
        P = orea_foule.Partition.lit(os.path.join(JEU, "orea_foule_fete_epique.json"))
        self.importes = [i for i in P.ids if i in fiche["personnes"]]
        for k, i in enumerate(P.ids):
            if i not in fiche["personnes"]:
                self.r["notes"].append("pas importé : " + i)
                continue
            a = self.acteurs.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(-14000. + 120. * k, 2600., 7000.), u.Rotator(0., 0., 0.))
            self.poses.append(a)
            a.get_component_by_class(u.SkeletalMeshComponent).set_skeletal_mesh_asset(u.load_asset(fiche["personnes"][i]["maillage"]))
            a.set_editor_property("tags", ["Habitant", "Habitant_" + i])
            a.set_actor_label("Hab_" + i)
        cylindre = u.load_asset("/Engine/BasicShapes/Cylinder")
        for k in range(6):
            a = self.acteurs.spawn_actor_from_class(u.StaticMeshActor, u.Vector(-14000. + 120. * k, 2900., 7000.), u.Rotator(0., 0., 0.))
            self.poses.append(a)
            c = a.get_component_by_class(u.StaticMeshComponent)
            c.set_mobility(u.ComponentMobility.MOVABLE)
            c.set_static_mesh(cylindre)
            a.set_actor_scale3d(u.Vector(.58, .58, 1.8))
            a.set_editor_property("tags", ["HabitantBorne"])
            a.set_actor_label(f"Hab_Borne_{k}")
        if not self.poses:
            raise RuntimeError("aucun habitant importé : faire d'abord l'étape 2")

    def reliefs(self):
        """Les cartes de relief des six essais ont le vert à l'envers : creux et bosses s'y éclairent par le bas. L'éditeur les retourne."""
        n = 0
        for i in self.importes:
            for p in ("Etoffe", "Peau"):
                t = u.load_asset(f"/Game/Orea/Habitants/Personnes/{i}/T_Hab_{i}_{p}_N")
                if t is not None and t.get_editor_property("flip_green_channel") is not True:
                    t.set_editor_property("flip_green_channel", True)
                    n += 1
        self.r["reliefs_retournes"] = n

    def enleve(self):
        for a in self.poses:
            try:
                self.acteurs.destroy_actor(a)
            except Exception as e:
                self.r["notes"].append(f"reste dans la carte : {type(e).__name__}")
        self.poses = []

    # ---- pendant la partie
    def console(self, commande):
        u.SystemLibrary.execute_console_command(self.session.world, commande, self.session.pc)

    def touche(self, nom):
        self.console("Input.+key " + nom)
        yield .12
        self.console("Input.-key " + nom)
        yield .1

    def heros(self, x, y, cap, penche=0.):
        p = self.session.pawn
        p.character_movement.stop_movement_immediately()
        p.set_actor_rotation(u.Rotator(yaw=cap, pitch=0., roll=0.), False)
        p.set_actor_location(u.Vector(x * 100., -y * 100., 7925.), False, True)
        self.session.pc.set_control_rotation(u.Rotator(yaw=cap, pitch=penche, roll=0.))

    def ciel(self, heure):
        c = self.session.ciel.clock
        c.transition, c.hour, c.weather, c.hold, c.fast = None, heure, 0., 900., False

    def camera(self, p, distance, hauteur, angle, champ):
        """Une caméra qui accompagne quelqu'un. Angle 0 : de face."""
        a = math.radians(p.corps + angle)
        x, y, z = p.x + distance * math.cos(a), p.y + distance * math.sin(a), p.z + hauteur
        vise = p.z + (p.regard_z() if distance < 1.5 else .52 * p.oeil + .1)
        cap = math.degrees(math.atan2(p.y - y, p.x - x))
        cam = self.session.collection.camera
        cam.set_actor_location_and_rotation(u.Vector(x * 100., -y * 100., z * 100.), u.Rotator(roll=0., pitch=math.degrees(math.atan2(vise - z, distance)), yaw=-cap), False, True)
        cam.get_component_by_class(u.CameraComponent).set_field_of_view(champ)
        return x, y, z

    def capture(self, nom):
        f = os.path.join(IMAGES, nom + ".png").replace("\\", "/")
        self.console(f'Shot filename="{f}" -nosuffix')
        self.r["captures"].append(nom)
        yield .7

    def mesure(self, nom, images=240):
        self.console(f"csvprofile startfile=habitants-{nom}.csv")
        self.console(f"csvprofile frames={images}")
        self.durees = []
        while len(self.durees) < images:
            yield 0.
        self.r["mesures"][nom], self.durees = cadence(self.durees), None
        yield 1.

    def personne(self, ident):
        return next((c for c in self.foule.corps if c.p.id == ident), None)

    def portrait(self, c, nom, distance, hauteur, angle, champ, attente=1.9, regarde=True):
        self.suit = (c.p, distance, hauteur, angle, champ, regarde)
        self.session.pc.set_view_target_with_blend(self.session.collection.camera, 0.)
        yield attente
        yield from self.capture(nom)
        self.suit = None
        self.foule.troupe.impose.clear()

    def au_sol(self):
        """La journée d'essai a été écrite sur un sol supposé plat : chaque point est reposé sur le vrai pont."""
        T, corrections, vides = self.foule.troupe, [], 0
        for i in range(len(T.gens)):
            for a in T.p.actes[i]:
                if not a.t0 - 60. < T.T + 300. or not a.t1 > T.T - 60.:
                    continue
                P = []
                for x, y, z, c in a.points:
                    h = u.SystemLibrary.sphere_trace_single(self.session.world, u.Vector(x * 100., -y * 100., 8010.), u.Vector(x * 100., -y * 100., 7650.), 4.,
                                                            u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], u.DrawDebugTrace.NONE, True)
                    t = h.to_tuple() if h is not None else None
                    if t and t[0]:
                        corrections.append(t[4].z - z * 100.)
                        z = t[4].z * .01
                    else:
                        vides += 1
                    P.append((x, y, z, c))
                a.points = P
        corrections.sort()
        n = len(corrections)
        self.r["sol"] = dict(points=n, vides=vides, **({k: round(corrections[int(q * (n - 1))], 1) for k, q in (("mini_cm", 0.), ("milieu_cm", .5), ("maxi_cm", 1.))} if n else {}))
        for p in T.gens:
            p.k = -1

    def pieds(self):
        """Hauteur des pieds et du sol sous chacun, et place des orteils pendant la marche."""
        for c in self.foule.corps:
            p = c.p
            if not p.montre:
                continue
            g = self.r["gens"].setdefault(p.id, dict(sol=[], pieds=[], marche=[]))
            if len(g["sol"]) < 40 and self.foule.images % 15 == p.rang:
                h = u.SystemLibrary.sphere_trace_single(self.session.world, u.Vector(p.x * 100., -p.y * 100., p.z * 100. + 60.), u.Vector(p.x * 100., -p.y * 100., p.z * 100. - 90.), 3.,
                                                        u.TraceTypeQuery.TRACE_TYPE_QUERY1, True, [], u.DrawDebugTrace.NONE, True)
                t = h.to_tuple() if h is not None else None
                if t and t[0]:
                    g["sol"].append(round(t[4].z - p.z * 100., 1))
                g["pieds"].append(round(min(c.c.get_socket_location(o).z for o in ("ball_l", "ball_r")) - p.z * 100., 1))
            if p.v > .5 and len(g["marche"]) < 150:
                d, q = c.c.get_socket_location("ball_l"), c.c.get_socket_location("ball_r")
                g["marche"].append([round(time.perf_counter() - self.t0, 3), *(round(v, 1) for v in (d.x, d.y, d.z, q.x, q.y, q.z, p.v * 100.))])

    def scenario(self):
        yield 4.
        yield from self.touche("Enter")
        yield 1.2
        yield from self.touche("H")
        self.ciel(HEURE)
        self.heros(*RUE)
        yield 4.
        yield from self.mesure("sans")
        self.foule = orea_foule.Foule(self.session)
        orea_foule.DOSSIER = JEU
        yield .3
        self.au_sol()
        yield 5.
        yield from self.mesure("avec")
        self.r["bilan"] = self.foule.bilan()
        yield from self.capture("01-rue")
        la = [c for c in self.foule.corps if c.p.montre]
        for c in la:
            yield from self.portrait(c, "visage-" + c.p.id, .95, c.p.regard_z() + .02, 18., 34.)
            yield from self.portrait(c, "corps-" + c.p.id, 3.1, 1.25, -28., 42., 1.4, False)
        # quelqu'un qui marche, suivi de profil : six images pour juger le pas
        for _ in range(240):
            c = next((c for c in la if c.p.v > .6 and c.p.acte is not None and c.p.acte.t1 - c.p.t > 4.), None)
            if c:
                break
            yield .1
        if c:
            self.suit = (c.p, 2.8, 1.1, 90., 50., False)
            self.session.pc.set_view_target_with_blend(self.session.collection.camera, 0.)
            yield 1.
            for k in range(5):
                yield from self.capture(f"marche-{k}-{c.p.id}")
            self.suit = None
        self.session.pc.set_view_target_with_blend(self.session.pawn, 0.)
        # le héros avance droit sur quelqu'un qui ne bouge pas : il doit buter
        c = next((c for c in la if c.p.montre and c.p.v < .05 and not c.p.geste.startswith("assis")), None)
        if c:
            a = math.radians(c.p.corps)
            self.heros(c.p.x + 1.5 * math.cos(a), c.p.y + 1.5 * math.sin(a), 0.)
            yield 1.
            self.pousse = c.p
            yield 2.
            q = self.session.pawn.get_actor_location()
            self.r["bute"] = dict(qui=c.p.id, distance_m=round(math.hypot(q.x * .01 - c.p.x, -q.y * .01 - c.p.y), 3), z=round(q.z, 1))
            self.pousse = None
        # le héros se met sur le chemin d'un marcheur
        for _ in range(200):
            c = next((c for c in la if c.p.v > .6 and c.p.acte is not None and c.p.acte.t1 - c.p.t > 6.), None)
            if c:
                break
            yield .1
        if c:
            x, y, *_ = c.p.acte.lieu(c.p.t + 3.)
            self.heros(x, y, 0.)
            mini, fin = 9., time.monotonic() + 6.
            while time.monotonic() < fin:
                q = self.session.pawn.get_actor_location()
                mini = min(mini, math.hypot(q.x * .01 - c.p.x, -q.y * .01 - c.p.y))
                yield 0.
            self.r["croise"] = dict(qui=c.p.id, distance_mini_m=round(mini, 3), **self.foule.troupe.compte)
        # la nuit, sous les lanternes
        self.ciel(22.)
        self.heros(*RUE)
        yield 5.
        yield from self.capture("02-rue-nuit")
        la = [c for c in self.foule.corps if c.p.montre][:2]
        for c in la:
            yield from self.portrait(c, "nuit-" + c.p.id, 1.6, c.p.regard_z() + .02, 20., 38.)
        self.r["bilan_fin"] = self.foule.bilan()
        self.r["moteur"] = {n: colonnes("habitants-" + n) for n in ("sans", "avec")}

    # ---- le fil de l'essai, une image à la fois
    def ecrit(self):
        with open(os.path.join(SORTIE, "Essai-quai.json"), "w", encoding="utf-8") as f:
            json.dump(self.r, f, ensure_ascii=False, indent=1)

    def finit(self, statut):
        if self.fini:
            return
        self.fini = True
        self.r["fin_demandee"] = statut
        if self.foule is not None:
            try:
                self.r.setdefault("bilan_fin", self.foule.bilan())
                self.foule.fermer()
            except Exception:
                self.r["notes"].append(traceback.format_exc()[-600:])
        self.foule = None
        if self.niveau.is_in_play_in_editor():
            self.niveau.editor_request_end_play()

    def image(self, dt):
        t = time.monotonic()
        try:
            if self.fini:
                if self.niveau.is_in_play_in_editor() and t - self.debut < LIMITE + 30.:
                    return
                u.unregister_slate_post_tick_callback(self.poignee)
                self.enleve()
                self.perf.set_editor_property(FREIN, self.frein)
                self.r["statut"] = self.r["fin_demandee"]
                self.r["duree_s"] = round(t - self.debut, 1)
                self.ecrit()
                u.log("HABITANTS etape 3 " + self.r["statut"])
                return
            if t - self.debut > LIMITE:
                raise TimeoutError("trop long")
            if jeu._failed:
                raise RuntimeError(jeu._failed)
            s = jeu._session
            if not self.niveau.is_in_play_in_editor() or not s or not s.pawn:
                if self.session is not None:
                    raise RuntimeError("partie interrompue")
                return
            if self.session is None:
                self.session, self.suite, self.reprise, self.t0 = s, self.scenario(), t, time.perf_counter()
            h = time.perf_counter()
            if self.dernier is not None and self.durees is not None:
                self.durees.append((h - self.dernier) * 1000.)
            self.dernier = h
            if self.foule is not None:
                if self.suit:
                    p, *cadre, regarde = self.suit
                    ou = self.camera(p, *cadre)
                    if regarde:
                        self.foule.troupe.impose[p.rang] = ou
                if self.pousse:
                    q = s.pawn.get_actor_location()
                    s.pawn.add_movement_input(u.Vector(self.pousse.x * 100. - q.x, -self.pousse.y * 100. - q.y, 0.), 1.)
                self.foule.avancer(min(dt, .25), self.air, 3)
                if self.foule.troupe is not None:
                    self.pieds()
            if t >= self.reprise:
                self.reprise = time.monotonic() + next(self.suite)
        except StopIteration:
            self.finit("Termine")
        except Exception:
            self.r["motif"] = traceback.format_exc()[-3000:]
            u.log_error("HABITANTS " + self.r["motif"])
            if self.fini:
                u.unregister_slate_post_tick_callback(self.poignee)
                self.r["statut"] = "Echec en sortant"
                self.ecrit()
            self.finit("Echec")

    def lance(self):
        self.ecrit()
        self.debut = time.monotonic()
        try:
            self.pose()
            self.reliefs()
            jeu.install()
            self.poignee = u.register_slate_post_tick_callback(self.image)
            self.perf.set_editor_property(FREIN, False)
            self.niveau.editor_request_begin_play()
        except Exception:
            self.r.update(statut="Echec", motif=traceback.format_exc()[-3000:])
            self.enleve()
            self.perf.set_editor_property(FREIN, self.frein)
            self.ecrit()
            raise


essai = Essai()
essai.lance()
print("HABITANTS etape 3 lancee : attendre", os.path.join(SORTIE, "Essai-quai.json"))
