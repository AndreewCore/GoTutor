"""Punto y coma: inserción automática (punto_y_coma.py) y separador entre sentencias.

Como Go, el lexer inserta ';' al final de una línea que termina en un
identificador, un literal, return/break/continue/fallthrough, ++, -- o un
cierre ), ] o }. El sintáctico exige un ';' entre dos sentencias, así que
`x := 1 y := 2` en una misma línea es un error.
"""

import unittest

from analizador.lexico import analizar_lexico
from analizador.punto_y_coma import VALOR_AUTOMATICO
from analizador.sintactico import analizar_sintactico


def _errores(cuerpo: str) -> list:
    """Analiza `cuerpo` dentro de `func main` y devuelve los errores."""
    codigo = f"package main\nfunc main() {{\n{cuerpo}\n}}\n"
    return analizar_sintactico(codigo)[1]


def _con_insertados(codigo: str) -> list[str]:
    """Valores de los tokens de `codigo`, con ';' donde el lexer lo insertó."""
    return [";" if t.valor == VALOR_AUTOMATICO else t.valor for t in analizar_lexico(codigo)[0]]


class PruebasInsercion(unittest.TestCase):
    """Dónde inserta ';' el lexer (spec §Semicolons, regla 1)."""

    def test_tras_los_tokens_que_cierran_linea(self):
        for linea in ("x", "int", "true", "1", "1.5", "2i", "'a'", '"s"', "`s`",
                      "return", "break", "continue", "fallthrough",
                      "x++", "x--", "f()", "a[0]", "{}"):
            self.assertEqual(_con_insertados(f"{linea}\ny")[-3], ";", linea)

    def test_no_tras_operadores_comas_ni_aperturas(self):
        for linea in ("x +", "x,", "f(", "a[", "{", "x :=", "else", "x ="):
            self.assertNotIn(";", _con_insertados(f"{linea}\ny")[:-1], linea)

    def test_al_final_del_archivo(self):
        self.assertEqual(_con_insertados("x := 1"), ["x", ":=", "1", ";"])

    def test_comentarios_cuentan_como_salto_de_linea(self):
        self.assertEqual(_con_insertados("a // c\nb"), ["a", ";", "b", ";"])
        self.assertEqual(_con_insertados("a /* c\n */ b"), ["a", ";", "b", ";"])
        self.assertEqual(_con_insertados("a /* c */ b"), ["a", "b", ";"])

    def test_cadena_cruda_de_varias_lineas(self):
        self.assertEqual(_con_insertados("s := `a\nb`\nt"), ["s", ":=", "`a\nb`", ";", "t", ";"])

    def test_entrada_sin_tokens(self):
        self.assertEqual(_con_insertados(""), [])
        self.assertEqual(_con_insertados("// solo un comentario\n"), [])

    def test_varias_lineas_vacias_insertan_uno(self):
        self.assertEqual(_con_insertados("x\n\n\ny"), ["x", ";", "y", ";"])

    def test_no_duplica_un_punto_y_coma_escrito(self):
        toks = analizar_lexico("x;\ny")[0]
        self.assertEqual([(t.tipo, t.valor) for t in toks[:2]], [("ID", "x"), ("PUNTO_COMA", ";")])
        self.assertEqual(len(toks), 4)

    def test_comentario_al_final_del_archivo(self):
        self.assertEqual(_con_insertados("x // c"), ["x", ";"])
        self.assertEqual(_con_insertados("x /* c */"), ["x", ";"])

    def test_salto_de_linea_de_windows(self):
        self.assertEqual(_con_insertados("x\r\ny"), ["x", ";", "y", ";"])

    def test_cada_analisis_empieza_limpio(self):
        analizar_lexico("x")
        self.assertEqual(_con_insertados("+"), ["+"])

    def test_posicion_tras_cadena_cruda_con_retorno_de_carro(self):
        # El valor pierde los \r, pero el ';' va donde termina el texto original.
        auto = analizar_lexico("x := `a\rb\r\nc`")[0][3]
        self.assertEqual((auto.linea, auto.columna), (2, 3))

    def test_posicion_y_valor(self):
        toks, _ = analizar_lexico("x := 10\ny")
        auto = toks[3]
        self.assertEqual((auto.tipo, auto.valor, auto.linea, auto.columna),
                         ("PUNTO_COMA", VALOR_AUTOMATICO, 1, 8))


class PruebasGramaticaConInsercion(unittest.TestCase):
    """Construcciones que dependen del ';' insertado."""

    def test_return_sin_valor_no_toma_la_linea_siguiente(self):
        codigo = "package main\nfunc f() {\nreturn\nf()\n}\n"
        self.assertEqual(analizar_sintactico(codigo)[1], [])

    def test_linea_incompleta(self):
        errores = _errores("x := 1\nif x > 0\n{\n}")
        self.assertIn("quedó incompleta", errores[0].mensaje)
        self.assertEqual(errores[0].linea, 4)

    def test_else_en_otra_linea_es_error(self):
        self.assertNotEqual(_errores("x := 1\nif x > 0 {\n}\nelse {\n}"), [])

    def test_literal_de_varias_lineas_con_coma_final(self):
        self.assertEqual(_errores("l := []int{\n1,\n2,\n}\nm := map[string]int{\n\"a\": 1,\n}"), [])

    def test_literal_de_varias_lineas_sin_coma_final(self):
        self.assertNotEqual(_errores("l := []int{\n1,\n2\n}"), [])

    def test_argumentos_de_varias_lineas(self):
        self.assertEqual(_errores("fmt.Println(\n1,\n2,\n)"), [])

    def test_struct_con_campos_en_lineas(self):
        codigo = "package main\ntype P struct {\nnombre string\nedad int\n}\ntype Q struct { a int; b int }\n"
        self.assertEqual(analizar_sintactico(codigo)[1], [])

    def test_package_e_import_en_una_linea(self):
        codigo = 'package main; import "fmt"; func main() { fmt.Println(1) }'
        self.assertEqual(analizar_sintactico(codigo)[1], [])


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
