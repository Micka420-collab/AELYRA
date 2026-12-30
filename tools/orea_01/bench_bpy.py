"""Chroniques des Titans | phase 0, aller-retour FBX sans accès au projet.

blender -b --factory-startup --threads 3 --python-exit-code 1 --python code/bench_bpy.py
La ligne BENCH_JSON= contient le résultat. Les temps ne comprennent ni le lancement
de Blender, ni la validation de la géométrie, ni la suppression des objets.
"""
import json
import math
from pathlib import Path
import statistics
import sys
import tempfile
from time import perf_counter

import bpy

TRIANGLES = 20_480
ITERATIONS = 3
TOLERANCE_M = 0.0001


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def measure(operation, **kwargs):
    started = perf_counter()
    status = operation(**kwargs)
    elapsed = (perf_counter() - started) * 1000
    check("FINISHED" in status, "Opération Blender inachevée")
    return elapsed


def verify(obj, expected_dimensions):
    mesh = obj.data
    mesh.calc_loop_triangles()
    triangles = len(mesh.loop_triangles)
    check(triangles == TRIANGLES, f"Nombre de triangles incorrect ({triangles})")
    uv = mesh.uv_layers.active
    check(uv is not None and len(uv.uv) == len(mesh.loops), "Couche UV absente ou incomplète")
    dims = tuple(float(d) for d in obj.dimensions)
    check(all(math.isfinite(d) and d > 0 for d in dims), "Dimensions invalides")
    error = max(abs(a - b) for a, b in zip(dims, expected_dimensions))
    check(error <= TOLERANCE_M, "Échelle incorrecte après import")
    return {
        "triangles": triangles,
        "uv_loops": len(uv.uv),
        "dimensions_m": [round(d, 7) for d in dims],
        "max_dim_error_m": round(error, 9),
    }


def operators():
    # Les deux postes doivent utiliser la même famille d'opérateurs si disponible.
    if "fbx" in dir(bpy.ops.export_scene) and "fbx" in dir(bpy.ops.import_scene):
        return (bpy.ops.export_scene.fbx, {"use_selection": True, "bake_anim": False},
                bpy.ops.import_scene.fbx, {"use_anim": False}, "export_scene.fbx/import_scene.fbx")
    return (bpy.ops.wm.fbx_export, {}, bpy.ops.wm.fbx_import, {}, "wm.fbx_export/wm.fbx_import")


def main():
    check(bpy.app.background and not bpy.data.filepath,
          "Exécuter en arrière-plan avec --factory-startup, sans ouvrir de projet")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    export, exp_args, load, imp_args, adapter = operators()
    build_ms = measure(bpy.ops.mesh.primitive_ico_sphere_add,
                       subdivisions=6, radius=1.0, calc_uvs=True)
    source = bpy.context.active_object
    source.name = "Icosphere_20480"
    dimensions = tuple(source.dimensions)
    original = verify(source, (2., 2., 2.))
    times = []
    with tempfile.TemporaryDirectory(prefix="chroniques_bench_") as folder:
        for iteration in range(1, ITERATIONS + 1):
            bpy.ops.object.select_all(action="DESELECT")
            source.select_set(True)
            bpy.context.view_layer.objects.active = source
            path = Path(folder) / f"sphere_{iteration}.fbx"
            write_ms = measure(export, filepath=str(path), **exp_args)
            size = path.stat().st_size
            check(size > 0, "Fichier FBX vide")
            before = set(bpy.data.objects)
            read_ms = measure(load, filepath=str(path), **imp_args)
            added = set(bpy.data.objects) - before
            meshes = [obj for obj in added if obj.type == "MESH"]
            check(len(meshes) == 1, "Un seul maillage attendu après import")
            check_result = verify(meshes[0], dimensions)
            times.append({
                "iteration": iteration,
                "write_ms": round(write_ms, 3),
                "read_ms": round(read_ms, 3),
                "roundtrip_ms": round(write_ms + read_ms, 3),
                "fbx_bytes": size,
                **check_result,
            })
            for obj in added:
                data = obj.data
                bpy.data.objects.remove(obj, do_unlink=True)
                if isinstance(data, bpy.types.Mesh) and not data.users:
                    bpy.data.meshes.remove(data)
    result = {
        "platform": sys.platform,
        "blender": bpy.app.version_string,
        "python_embedded": sys.version.split()[0],
        "headless": bool(bpy.app.background),
        "fbx_operators": adapter,
        "build_mesh_ms": round(build_ms, 3),
        "source": original,
        "iterations": times,
        "median_ms": {
            field: statistics.median(row[field + "_ms"] for row in times)
            for field in ("write", "read", "roundtrip")
        },
        "tolerance_m": TOLERANCE_M,
        "status": "pass",
    }
    print("BENCH_JSON=" + json.dumps(result, ensure_ascii=True, separators=(",", ":"),
                                     allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
