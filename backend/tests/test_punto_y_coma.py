"""Validación de ';' entre sentencias (sintactico._validar_separador).

GoTutor no inserta ';' como Go, pero exige un ';' o un salto de línea entre
dos sentencias seguidas: `x := 1 y := 2` en una misma línea es un error.
"""

import unittest

from analizador.sintactico import analizar_sintactico


def _errores(cuerpo: str) -> list:
    """Analiza `cuerpo` dentro de `func main` y devuelve los errores."""
    codigo = f"package main\nfunc main() {{\n{cuerpo}\n}}\n"
    return analizar_sintactico(codigo)[1]


class PruebasPuntoYComa(unittest.TestCase):
    """Casos que Go acepta o rechaza según el separador entre sentencias."""

    def test_sentencias_en_lineas_distintas(self):
        self.assertEqual(_errores("x := 1\ny := 2\nfmt.Println(x, y)"), [])

    def test_sentencias_separadas_con_punto_y_coma(self):
        self.assertEqual(_errores("x := 1; y := 2;; fmt.Println(x, y)"), [])

    def test_for_clasico_y_bloques_en_una_linea(self):
        cuerpo = ("for i := 0; i < 3; i++ { fmt.Println(i) }\n"
                  "x := 1\nif x > 0 { x = 2 } else { x = 3 }")
        self.assertEqual(_errores(cuerpo), [])

    def test_falta_punto_y_coma(self):
        errores = _errores("x := 1 y := 2")
        self.assertEqual(len(errores), 1)
        self.assertEqual((errores[0].fase, errores[0].linea, errores[0].columna), ("syn", 3, 7))
        self.assertIn("';'", errores[0].mensaje)

    def test_falta_punto_y_coma_tras_una_llave(self):
        errores = _errores("if true { } x := 1")
        self.assertEqual([e.linea for e in errores], [3])

    def test_falta_punto_y_coma_en_un_case(self):
        errores = _errores("x := 1\nswitch x { case 1: x = 2 x = 3\ndefault: x = 4 }")
        self.assertEqual([e.linea for e in errores], [4])

    def test_sin_errores_en_cascada(self):
        errores = _errores("x := ) y := 2")
        self.assertEqual(len(errores), 1)
        self.assertTrue(errores[0].mensaje.startswith("Token inesperado"))


if __name__ == "__main__":
    unittest.main()
