# SPDX-License-Identifier: LicenseRef-AELYRA
"""Les scripts qui appellent Blender sont publiés sous GPL, les autres fichiers restent réservés.

Blender demande que tout script publié qui utilise son interface Python soit partagé sous une
licence compatible avec la GPL (https://www.blender.org/about/license/). L'exception de LICENSE
suit donc la ligne SPDX de chaque fichier. Cet essai refuse un oubli, et aussi un excès : un fichier
qui n'appelle pas Blender lui-même, comme un module de calcul ou une règle du jeu, reste réservé.
"""
import ast
import subprocess
import unittest
from pathlib import Path

DEPOT = Path(__file__).resolve().parents[3]
GPL = '# SPDX-License-Identifier: GPL-3.0-or-later'
BLENDER = {'aud', 'bgl', 'blf', 'bl_math', 'bl_ui', 'bmesh', 'bpy', 'bpy_extras', 'bpy_types', 'freestyle', 'gpu',
           'gpu_extras', 'idprop', 'imbuf', 'mathutils'}


def noms_importes(source: str) -> set[tuple[int, str]]:
    """Chaque module cité par un import, avec son nombre de points (import relatif)."""
    noms = set()
    for noeud in ast.walk(ast.parse(source)):
        if isinstance(noeud, ast.Import):
            noms |= {(0, alias.name) for alias in noeud.names}
        elif isinstance(noeud, ast.ImportFrom):
            base = noeud.module or ''
            noms.add((noeud.level, base))
            noms |= {(noeud.level, f'{base}.{alias.name}'.strip('.')) for alias in noeud.names}
        elif isinstance(noeud, ast.Call) and noeud.args and isinstance(noeud.args[0], ast.Constant):
            appel = noeud.func.attr if isinstance(noeud.func, ast.Attribute) else getattr(noeud.func, 'id', '')
            if appel in ('import_module', '__import__') and isinstance(noeud.args[0].value, str):
                noms.add((0, noeud.args[0].value))
    return {(points, nom) for points, nom in noms if nom}


def appelle_blender(source: str) -> bool:
    """Un import, un usage de « bpy.… » reçu d'un autre module, ou un script Blender écrit dans un texte."""
    if any(p == 0 and n.split('.')[0] in BLENDER for p, n in noms_importes(source)):
        return True
    for noeud in ast.walk(ast.parse(source)):
        if isinstance(noeud, ast.Attribute) and isinstance(noeud.value, ast.Name) and noeud.value.id == 'bpy':
            return True
        if isinstance(noeud, ast.Constant) and isinstance(noeud.value, str) and 'bpy.' in noeud.value:
            try:
                if appelle_blender(noeud.value):
                    return True
            except (SyntaxError, ValueError):
                pass  # une phrase, pas un script
    return False


def scripts_blender(sources: dict[str, str]) -> set[str]:
    return {f for f, s in sources.items() if appelle_blender(s)}


def lit_sources(depot: Path) -> dict[str, str]:
    # Fichiers suivis et nouveaux, sans les fichiers ignorés.
    sortie = subprocess.run(['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--', '*.py'],
                            cwd=depot, check=True, capture_output=True).stdout.decode('utf-8')
    return {f: (depot / f).read_text(encoding='utf-8-sig') for f in sortie.split('\0') if f and (depot / f).is_file()}


def porte_gpl(source: str) -> bool:
    return GPL in source.splitlines()[:3]


class LicenceBlender(unittest.TestCase):
    def test_chaque_script_blender_porte_sa_licence(self):
        sources = lit_sources(DEPOT)
        attendus = scripts_blender(sources)
        self.assertTrue(attendus)
        portes = {f for f, s in sources.items() if porte_gpl(s)}
        self.assertEqual(sorted(attendus - portes), [], f'ajouter « {GPL} » en première ligne de ces fichiers')
        self.assertEqual(sorted(portes - attendus), [], 'ces fichiers sont ouverts sous GPL sans appeler Blender')

    def test_textes(self):
        texte = (DEPOT / 'LICENSES' / 'GPL-3.0-or-later.txt').read_text(encoding='utf-8')
        self.assertIn('GNU GENERAL PUBLIC LICENSE', texte)
        self.assertIn('Version 3, 29 June 2007', texte)
        self.assertIn('END OF TERMS AND CONDITIONS', texte)
        licence = (DEPOT / 'LICENSE').read_text(encoding='utf-8')
        self.assertEqual(licence.count('SPDX-License-Identifier: GPL-3.0-or-later'), 2)
        self.assertEqual(licence.count('LICENSES/GPL-3.0-or-later.txt'), 2)

    def test_recherche(self):
        blender = ('import bpy\n', 'def f():\n    import bpy\n', 'import os, bmesh as b\n', 'from mathutils import Vector\n',
                   'from bpy_extras.object_utils import x\n', 'import importlib\nimportlib.import_module("mathutils.noise")\n',
                   '__import__("bpy")\n', 'b' + 'py = moteur()\nb' + 'py.ops.x()\n', 'S = "import b' + 'py; b' + 'py.ops.x()"\n')
        autres = ('import math\n', '"""import bpy"""\n# import bpy\nbpy = 1\n', 'from . import bpy\n', 'import bpyx\n',
                  'from outils import bpy\n', 'S = "voir b' + 'py.ops pour la suite"\n')
        for source in blender:
            with self.subTest(source=source):
                self.assertEqual(scripts_blender({'a.py': source}), {'a.py'})
        for source in autres:
            with self.subTest(source=source):
                self.assertEqual(scripts_blender({'a.py': source}), set())

    def test_ligne_exacte(self):
        self.assertTrue(porte_gpl('#!/usr/bin/env python3\n' + GPL + '\nimport bpy\n'))
        for source in ('import bpy\n', GPL + ' WITH X\n', '\n\n\n' + GPL + '\n', '"""' + GPL + '"""\n'):
            with self.subTest(source=source):
                self.assertFalse(porte_gpl(source))


if __name__ == '__main__':
    unittest.main()
