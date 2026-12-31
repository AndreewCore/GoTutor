"""Comparación con el compilador oficial de Go, para las pruebas que lo necesitan."""

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

VERSION = "go1.27"  # la de la especificación que cita la vista Documentación


def rechazados(programas: dict[str, str]) -> set[str]:
    """Claves de los programas que `go build` no acepta; omite la prueba si no está esa versión de Go.

    Un paquete por programa y un solo `go build` para todos: el compilador nombra los que fallan.
    """
    if not shutil.which("go"):
        raise unittest.SkipTest("se necesita Go para comparar")
    version = subprocess.run(["go", "env", "GOVERSION"], capture_output=True, text=True).stdout.strip()
    if not version.startswith(VERSION):
        raise unittest.SkipTest(f"Go instalado ({version}) no es {VERSION}")
    claves = list(programas)
    with tempfile.TemporaryDirectory() as carpeta:
        Path(carpeta, "go.mod").write_text(f"module x\n\ngo {VERSION[2:]}\n", encoding="utf-8")
        for i, clave in enumerate(claves):
            Path(carpeta, f"e{i}").mkdir()
            Path(carpeta, f"e{i}", "main.go").write_text(programas[clave], encoding="utf-8")
        # Los que ni siquiera se pueden cargar (un comentario abierto, un import tardío) detendrían a los demás.
        lista = subprocess.run(["go", "list", "-e", "-buildvcs=false", "-f", "{{.Dir}} {{if .Error}}mal{{else}}bien{{end}}", "./..."],
                               cwd=carpeta, capture_output=True, text=True).stdout.splitlines()
        estado = {Path(ruta).name: e for ruta, e in (linea.rsplit(" ", 1) for linea in lista)}
        if len(estado) != len(claves):
            raise AssertionError(f"go list reconoció {len(estado)} de {len(claves)} programas")
        compilables = [f"./{d}" for d, e in estado.items() if e == "bien"]
        r = subprocess.run(["go", "build", "-buildvcs=false", *compilables], cwd=carpeta, capture_output=True, text=True)
    fallan = {int(d[1:]) for d, e in estado.items() if e == "mal"}
    fallan |= {int(i) for i in re.findall(r"^e(\d+)/main\.go:", r.stderr, re.M)}
    if r.returncode and not fallan:
        raise AssertionError(f"go build falló sin nombrar un programa: {r.stderr[:1500]}")
    return {claves[i] for i in fallan}
