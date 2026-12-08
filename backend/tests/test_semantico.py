"""Validaciones semánticas agregadas después de la sustentación (v0.3.1)."""

import unittest

import servicio

ENCABEZADO = 'package main\n\nimport "fmt"\n\n'


def errores_sem(cuerpo: str) -> list[str]:
    """Analiza `cuerpo` (sin package ni import) y devuelve los mensajes semánticos.

    Falla si el léxico o el sintáctico no terminan bien: el caso estaría mal escrito.
    """
    r = servicio.analizar(ENCABEZADO + cuerpo, "main.go", escribir_logs=False)
    for fase in ("lex", "syn"):
        assert r["fases"][fase]["estado"] == "ok", r["fases"][fase]["errores"]
    return [e["mensaje"] for e in r["fases"]["sem"]["errores"]]


class PruebasValidacionesNuevas(unittest.TestCase):
    def assertRegla(self, cuerpo: str, regla: str):
        """Exige que `cuerpo` produzca al menos un error de `regla`."""
        mensajes = errores_sem(cuerpo)
        self.assertTrue(any(m.startswith(f"[{regla}]") for m in mensajes), mensajes)

    def test_programa_valido_sin_errores(self):
        cuerpo = """const N = 3

func main() {
	var f float64 = 0
	f = f * 2
	f += 1
	x := doble(4)
	x++
	s := "a"
	s += "b"
	fmt.Println(f, 2.5-N, x, s, suma(divide(1, 2)))
}

func doble(n int) int { return n * 2 }
func divide(a float64, b float64) (float64, float64) { return a / b, 1 }
func suma(a float64, b float64) float64 { return a + b }
"""
        self.assertEqual(errores_sem(cuerpo), [])

    def test_cantidad_de_argumentos(self):
        self.assertRegla('func main() { fmt.Println(doble(1, 2)) }\nfunc doble(n int) int { return n }',
                         "Llamadas a funciones")

    def test_tipo_de_argumento(self):
        self.assertRegla('func main() { fmt.Println(doble("x")) }\nfunc doble(n int) int { return n }',
                         "Llamadas a funciones")

    def test_argumento_int_en_float64_es_conversion(self):
        self.assertRegla('func main() {\n\ti := 1\n\tfmt.Println(mitad(i))\n}\n'
                         'func mitad(x float64) float64 { return x / 2 }', "Conversión")

    def test_asignacion_compuesta(self):
        self.assertRegla('func main() {\n\ts := "a"\n\ts += 1\n\tfmt.Println(s)\n}', "Operaciones permitidas")

    def test_incremento_de_string(self):
        self.assertRegla('func main() {\n\ts := "a"\n\ts++\n\tfmt.Println(s)\n}', "Operaciones permitidas")

    def test_constante_inmutable(self):
        self.assertRegla('const N = 3\n\nfunc main() {\n\tN = 4\n\tfmt.Println(N)\n}', "Constantes")

    def test_variable_sin_usar(self):
        self.assertRegla('func main() {\n\tx := 1\n\tfmt.Println("hola")\n}', "Declaraciones sin usar")

    def test_paquete_sin_usar(self):
        mensajes = errores_sem("func main() {\n}")
        self.assertTrue(any("'fmt'" in m for m in mensajes), mensajes)

    def test_funcion_usada_antes_de_declararse(self):
        self.assertEqual(errores_sem('func main() { fmt.Println(doble(2)) }\n'
                                     'func doble(n int) int { return n * 2 }'), [])

    def test_variable_int_sigue_sin_convertirse(self):
        self.assertRegla('func main() {\n\ti := 1\n\tvar f float64 = i\n\tfmt.Println(f)\n}', "Conversión")


if __name__ == "__main__":
    unittest.main()
