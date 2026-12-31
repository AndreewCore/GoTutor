"""Lo que corre en el proceso hijo no puede ejecutar código ni abrir conexiones.

GoTutor lee el código del alumno como texto. Esta prueba falla si el
analizador empieza a usar algo que rompa esa garantía: para agregar un módulo
a la lista hay que decidirlo a propósito.
"""

import ast
import subprocess
import sys
import unittest
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
ARCHIVOS = [*sorted((BACKEND / "analizador").rglob("*.py")), BACKEND / "servicio.py", BACKEND / "trabajador.py"]

PERMITIDOS = {"__future__", "bisect", "copy", "dataclasses", "decimal", "fractions", "functools", "json", "os", "pathlib",
              "ply", "re", "resource", "sys", "traceback", "typing", "unicodedata",
              "analizador", "servicio", "bitacora"}
# `os` también lanza procesos: solo se admite para leer variables y rutas.
ATRIBUTOS_DE_OS = {"environ", "path"}
FUNCIONES_PROHIBIDAS = {"eval", "exec", "compile", "__import__", "breakpoint", "open"}

# De Path: el analizador solo lee los resúmenes de paquetes.
METODOS_PROHIBIDOS = {"open", "write_text", "write_bytes", "unlink", "touch", "mkdir", "rename"}


def infracciones(codigo: str) -> list[str]:
    """Usos no permitidos en el código Python dado, con su línea."""
    malas = []
    for n in ast.walk(ast.parse(codigo)):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name.split(".")[0] not in PERMITIDOS or (a.name.startswith("os") and a.asname):
                    malas.append(f"{n.lineno}: import {a.name}")
        elif isinstance(n, ast.ImportFrom) and not n.level:
            if n.module.split(".")[0] not in PERMITIDOS - {"os"}:
                malas.append(f"{n.lineno}: from {n.module}")
        elif isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "os":
            if n.attr not in ATRIBUTOS_DE_OS:
                malas.append(f"{n.lineno}: os.{n.attr}")
        elif isinstance(n, ast.Attribute) and n.attr in METODOS_PROHIBIDOS:
            malas.append(f"{n.lineno}: .{n.attr}")
        elif isinstance(n, ast.Name) and n.id in FUNCIONES_PROHIBIDAS:
            malas.append(f"{n.lineno}: {n.id}")
    return malas


class PruebasImports(unittest.TestCase):
    def test_solo_lo_permitido(self):
        self.assertGreater(len(ARCHIVOS), 10)
        for archivo in ARCHIVOS:
            with self.subTest(archivo=archivo.name):
                self.assertEqual(infracciones(archivo.read_text(encoding="utf-8")), [])

    def test_la_revision_detecta_lo_prohibido(self):
        for codigo in ("import subprocess", "import socket as s", "from os import system", "import os\nos.system('x')",
                       "import os as o", "eval('1')", "f = exec", "open('x', 'w')", "p.write_text('x')", "import importlib", "from http import client"):
            with self.subTest(codigo=codigo):
                self.assertTrue(infracciones(codigo))
        self.assertEqual(infracciones("import re, os\nre.compile('x')\nos.path.join('a')\nfrom . import tipos"), [])

    def test_modulos_cargados(self):
        """Tampoco llegan de forma indirecta, a través de otra dependencia."""
        codigo = ("import sys, servicio; servicio.analizar('package main\\nimport \"fmt\"\\nfunc main() { fmt.Println() }',"
                  " escribir_logs=False); print(*{'subprocess', 'socket', 'bitacora'} & set(sys.modules))")
        salida = subprocess.run([sys.executable, "-c", codigo], cwd=BACKEND, capture_output=True, text=True, check=True)
        self.assertEqual(salida.stdout.strip(), "")


if __name__ == "__main__":
    unittest.main()
