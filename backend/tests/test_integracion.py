"""Las tres fases reales juntas, sin dobles de prueba.

Los archivos de algoritmos/ son los programas de la entrega: los válidos
deben pasar las tres fases y cada archivo de errores debe fallar en la fase
que indica su nombre (errorN léxico, errorsynN sintáctico, errorsemN
semántico), con su primer error en la línea esperada. Si un cambio del
analizador mueve uno de estos resultados, la prueba lo muestra.
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

import bitacora
import servicio

ALGORITMOS = Path(__file__).resolve().parents[2] / "algoritmos"

# archivo -> (fase que falla, línea del primer error)
ERRORES_ESPERADOS = {
    "algoritmo1_error1.go": ("lex", 18),
    "algoritmo1_error2.go": ("lex", 18),
    "algoritmo1_errorsyn1.go": ("syn", 18),
    "algoritmo1_errorsyn2.go": ("syn", 22),
    "algoritmo1_errorsem1.go": ("sem", 19),
    "algoritmo1_errorsem2.go": ("sem", 30),
    "algoritmo2_error1.go": ("lex", 36),
    "algoritmo2_error2.go": ("lex", 39),
    # La línea 26 (`for _, nota = range notas`) es sintaxis válida de Go:
    # el primer error sintáctico es el for clásico de la línea 62.
    "algoritmo2_errorsyn1.go": ("syn", 62),
    "algoritmo2_errorsyn2.go": ("syn", 21),
    "algoritmo2_errorsem1.go": ("sem", 34),
    "algoritmo2_errorsem2.go": ("sem", 30),
    # `~` y `|` son operadores de Go: el léxico los acepta. `~` solo va en
    # las restricciones de un genérico, así que `~turno` es un error
    # sintáctico. `turno >= 1 | turno <= 3` es sintaxis válida (`|` va antes
    # que las comparaciones): el semántico encuentra la variable sin usar de
    # la línea 7 y la comparación de un bool con un int de la línea 14.
    "algoritmo3_error1.go": ("syn", 16),
    "algoritmo3_error2.go": ("sem", 7),
    "algoritmo3_errorsyn1.go": ("syn", 6),
    "algoritmo3_errorsyn2.go": ("syn", 5),
    "algoritmo3_errorsem1.go": ("sem", 8),
    "algoritmo3_errorsem2.go": ("sem", 9),
}

VALIDOS = ("algoritmo1.go", "algoritmo2.go", "algoritmo3.go")


def analizar(codigo: str, escribir_logs: bool = False) -> dict:
    """Corre el servicio real sobre `codigo`."""
    return servicio.analizar(codigo, "main.go", escribir_logs=escribir_logs)


def estados(r: dict) -> list[str]:
    """Estados de las tres fases, en orden."""
    return [r["fases"][f]["estado"] for f in servicio.FASES]


class PruebasAlgoritmos(unittest.TestCase):
    def test_estan_todos_los_archivos(self):
        presentes = {p.name for p in ALGORITMOS.glob("*.go")}
        self.assertEqual(presentes, set(ERRORES_ESPERADOS) | set(VALIDOS))

    def test_validos_pasan_las_tres_fases(self):
        for nombre in VALIDOS:
            with self.subTest(archivo=nombre):
                r = analizar((ALGORITMOS / nombre).read_text(encoding="utf-8"))
                self.assertEqual(estados(r), ["ok", "ok", "ok"],
                                 [r["fases"][f]["errores"][:1] for f in servicio.FASES])

    def test_errores_en_su_fase_y_linea(self):
        for nombre, (fase, linea) in ERRORES_ESPERADOS.items():
            with self.subTest(archivo=nombre):
                r = analizar((ALGORITMOS / nombre).read_text(encoding="utf-8"))
                indice = servicio.FASES.index(fase)
                esperado = ["ok"] * indice + ["error"] + ["pendiente"] * (2 - indice)
                self.assertEqual(estados(r), esperado)
                self.assertEqual(r["fases"][fase]["errores"][0]["linea"], linea)


class PruebasFlujo(unittest.TestCase):
    VALIDO = 'package main\n\nimport "fmt"\n\nfunc main() {\n\tfmt.Println(1)\n}\n'

    def test_salida_completa(self):
        r = analizar(self.VALIDO)
        self.assertEqual(estados(r), ["ok", "ok", "ok"])
        self.assertEqual(r["tokens"][0], {"tipo": "PACKAGE", "valor": "package", "linea": 1, "columna": 1})
        self.assertEqual(r["ast"]["tipo"], "Program")
        self.assertIn("main", [s["nombre"] for s in r["simbolos"]])

    def test_error_lexico_detiene_las_demas(self):
        r = analizar("package main\n  @\n")
        self.assertEqual(estados(r), ["error", "pendiente", "pendiente"])
        self.assertIsNone(r["ast"])
        e = r["fases"]["lex"]["errores"][0]
        self.assertEqual((e["linea"], e["columna"]), (2, 3))

    def test_error_sintactico_detiene_el_semantico(self):
        r = analizar("package main\n\nfunc main( {\n}\n")
        self.assertEqual(estados(r), ["ok", "error", "pendiente"])
        self.assertIsNone(r["simbolos"])

    def test_los_errores_no_se_arrastran(self):
        analizar("package main\nfunc main(")
        analizar("package main\n@")
        self.assertEqual(estados(analizar(self.VALIDO)), ["ok", "ok", "ok"])

    def test_logs_de_las_tres_fases(self):
        with tempfile.TemporaryDirectory() as logs, \
             mock.patch.object(bitacora, "CARPETA", Path(logs)), \
             mock.patch.object(bitacora, "usuario_git", return_value="prueba"):
            r = analizar(self.VALIDO, escribir_logs=True)
            self.assertEqual([Path(ruta).name.split("-")[0] for ruta in r["logs"]],
                             ["lexico", "sintactico", "semantico"])
            for ruta in r["logs"]:
                self.assertTrue((Path(logs) / Path(ruta).name).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
