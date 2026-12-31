"""Cada caso del catálogo falla con la regla que declara y su corrección no tiene errores.

El catálogo (frontend/src/datos/catalogo.json) es la fuente de los programas
con error de la documentación y de los ejemplos, y será la del curso.
"""

import json
import re
import unittest
from pathlib import Path

import servicio
from analizador.reglas import REGLAS

from .compilador import rechazados

RAIZ = Path(__file__).resolve().parents[2]
CASOS = json.loads((RAIZ / "frontend" / "src" / "datos" / "catalogo.json").read_text(encoding="utf-8"))
CAMPOS = ["id", "seccion", "fase", "regla", "linea", "mensaje", "codigo", "corregido"]


def _fases(codigo: str) -> dict:
    """Resultado de cada fase al analizar `codigo`."""
    return servicio.analizar(codigo, "main.go", escribir_logs=False)["fases"]


class PruebasCatalogo(unittest.TestCase):
    def test_forma(self):
        ids = [c["id"] for c in CASOS]
        self.assertEqual(len(ids), len(set(ids)), "hay ids repetidos")
        for c in CASOS:
            with self.subTest(c.get("id")):
                self.assertEqual(list(c), CAMPOS)
                self.assertTrue(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", c["id"]))
                self.assertIn(c["regla"], REGLAS[c["fase"]])
                self.assertNotEqual(c["codigo"], c["corregido"])

    def test_cada_caso_falla_con_su_regla(self):
        for c in CASOS:
            with self.subTest(c["id"]):
                fases = _fases(c["codigo"])
                for anterior in servicio.FASES[:servicio.FASES.index(c["fase"])]:
                    self.assertEqual(fases[anterior]["estado"], "ok", fases[anterior]["errores"])
                errores = fases[c["fase"]]["errores"]
                self.assertIn((c["regla"], c["linea"], c["mensaje"]),
                              [(e["regla"], e["linea"], e["mensaje"]) for e in errores])

    def test_cada_correccion_no_tiene_errores(self):
        for c in CASOS:
            with self.subTest(c["id"]):
                for fase, datos in _fases(c["corregido"]).items():
                    self.assertEqual(datos["estado"], "ok", f"{fase}: {datos['errores']}")

    def test_todas_las_reglas_tienen_un_caso(self):
        declaradas = {(fase, regla) for fase, reglas in REGLAS.items() for regla in reglas}
        self.assertEqual(declaradas - {(c["fase"], c["regla"]) for c in CASOS}, set())

    def test_contra_el_compilador(self):
        """Go rechaza todos los `codigo` y acepta todos los `corregido`."""
        programas = {(c["id"], campo): c[campo] for c in CASOS for campo in ("codigo", "corregido")}
        self.assertEqual(rechazados(programas), {(c["id"], "codigo") for c in CASOS})


class PruebasReglas(unittest.TestCase):
    def test_todo_error_lleva_una_regla_de_su_fase(self):
        """También los errores que no son el que un caso declara."""
        codigos = [c["codigo"] for c in CASOS]
        codigos += [p.read_text(encoding="utf-8") for p in sorted((RAIZ / "algoritmos").glob("*.go"))]
        for codigo in codigos:
            for fase, datos in _fases(codigo).items():
                for e in datos["errores"]:
                    with self.subTest(mensaje=e["mensaje"]):
                        self.assertIn(e["regla"], REGLAS[fase])
                        if fase == "sem":
                            self.assertTrue(e["mensaje"].startswith(f"[{e['regla']}] "))


if __name__ == "__main__":
    unittest.main()
