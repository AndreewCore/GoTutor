"""El sintáctico: cada producción de la gramática, la forma del AST y los errores.

Las clases siguen las secciones de sintactico.py. Para cada construcción hay
un caso válido (partición válida) y, cuando la gramática la limita, el caso
que debe rechazar. La inserción de ';' tiene sus pruebas en
test_punto_y_coma.py.
"""

import unittest
from pathlib import Path

from analizador.modelos import Nodo
from analizador.sintactico import analizar_sintactico

ENCABEZADO = 'package main\nimport "fmt"\n'


def errores(codigo: str) -> list:
    """Errores sintácticos de `codigo` (programa completo)."""
    return analizar_sintactico(codigo)[1]


def en_main(cuerpo: str) -> list:
    """Errores sintácticos de `cuerpo` dentro de `func main`."""
    return errores(f"{ENCABEZADO}func main() {{\n{cuerpo}\n}}\n")


def arbol(codigo: str) -> Nodo:
    """AST de `codigo`; falla si hubo errores."""
    ast, errs = analizar_sintactico(codigo)
    assert not errs, [(e.linea, e.mensaje) for e in errs]
    return ast


def recorrer(nodo: Nodo):
    """Todos los nodos del árbol, en preorden."""
    yield nodo
    for hijo in nodo.hijos:
        yield from recorrer(hijo)


def tipos_en(codigo: str) -> set[str]:
    """Tipos de nodo que aparecen en el AST de `codigo`."""
    return {n.tipo for n in recorrer(arbol(codigo))}


class Programa(unittest.TestCase):
    def test_minimo(self):
        ast = arbol("package main\n")
        self.assertEqual((ast.tipo, [h.tipo for h in ast.hijos]), ("Program", ["PackageClause"]))

    def test_varios_imports(self):
        ast = arbol('package main\nimport "fmt"\nimport "os"\n')
        self.assertEqual([h.dato for h in ast.hijos if h.tipo == "ImportDecl"], ['"fmt"', '"os"'])

    def test_sin_package(self):
        self.assertEqual(errores("func main() {}\n")[0].mensaje, "Token inesperado: 'func'.")

    def test_vacio(self):
        self.assertIn("Fin de archivo", errores("")[0].mensaje)

    def test_import_con_parentesis_no_soportado(self):
        self.assertTrue(errores('package main\nimport (\n"fmt"\n)\n'))


class Declaraciones(unittest.TestCase):
    def test_var_const(self):
        codigo = ENCABEZADO + 'var a int\nvar b string = "x"\nvar c = 10\nconst N = 3\n'
        ast = arbol(codigo)
        self.assertEqual([(h.tipo, h.dato) for h in ast.hijos[2:]],
                         [("VarDecl", "a"), ("VarDecl", "b"), ("VarDecl", "c"), ("ConstDecl", "N")])

    def test_tipos_compuestos(self):
        codigo = ENCABEZADO + "var a []int\nvar b [3]float64\nvar c map[string][]bool\n"
        self.assertEqual(len(arbol(codigo).hijos), 5)

    def test_asignaciones(self):
        self.assertEqual(en_main("x := 1\nx = 2\nx += 1\nx -= 1\nx *= 2\nx /= 2\nx++\nx--"), [])

    def test_asignacion_compuesta_sin_regla(self):
        # %= y los de bits existen en el léxico, no en la Tabla 11.
        self.assertTrue(en_main("x := 1\nx %= 2"))

    def test_asignar_a_un_indice_no_soportado(self):
        self.assertTrue(en_main('m := map[string]int{"a": 1}\nm["a"] = 2'))

    def test_declaracion_multiple_no_soportada(self):
        self.assertTrue(en_main("a, b := 1, 2"))


class Funciones(unittest.TestCase):
    def test_tres_formas(self):
        codigo = (ENCABEZADO + "func f(a int, b float64) int { return a }\nfunc g() {}\n"
                  'func h(x int) (int, string) { return x, "s" }\n')
        self.assertEqual([h.dato for h in arbol(codigo).hijos if h.tipo == "FuncDecl"], ["f", "g", "h"])

    def test_parametro_compuesto(self):
        self.assertEqual(errores(ENCABEZADO + "func f(n []float64, m map[string]int) {}\n"), [])

    def test_return_sin_valor_y_con_varios(self):
        self.assertEqual(en_main("return"), [])
        self.assertEqual(errores(ENCABEZADO + "func f() (int, int) { return 1, 2 }\n"), [])

    def test_llamadas(self):
        self.assertEqual(en_main("f()\nf(1)\nf(1, 2)\nfmt.Println()\nfmt.Scan(&x)"), [])


class Control(unittest.TestCase):
    def test_cuatro_formas_de_for(self):
        cuerpo = ("for x < 3 { x++ }\nfor { break }\nfor i := 0; i < 3; i++ { continue }\n"
                  "for i := 3; i > 0; i-- { }\nfor i, v := range xs { fmt.Println(i, v) }")
        self.assertEqual(en_main(cuerpo), [])

    def test_range_solo_sobre_un_id(self):
        self.assertTrue(en_main("for i, v := range []int{1} { }"))

    def test_if_else_encadenado(self):
        self.assertEqual(en_main("if x > 1 { } else if x < 0 { } else { }"), [])

    def test_switch(self):
        self.assertEqual(en_main("switch x {\ncase 1:\nx = 2\ncase 2:\nx = 3\ndefault:\nx = 4\n}"), [])

    def test_case_vacio_no_soportado(self):
        self.assertTrue(en_main("switch x {\ncase 1:\ndefault:\nx = 4\n}"))


class EstructurasDeDatos(unittest.TestCase):
    def test_literales(self):
        cuerpo = ('m := map[string]int{"a": 1}\ne := map[string]int{}\ns := []int{1, 2}\n'
                  'a := [3]int{1, 2, 3}\nfmt.Println(m["a"], s[0], a[1])')
        tipos = tipos_en(f"{ENCABEZADO}func main() {{\n{cuerpo}\n}}\n")
        self.assertTrue({"MapLit", "CompositeLit", "ArrayLit", "IndexExpr"} <= tipos, tipos)

    def test_struct_y_metodo(self):
        codigo = (ENCABEZADO + "type P struct {\nn string\ne int\n}\n"
                  "func (p P) Nombre() string { return p.n }\n"
                  'func main() {\nvar q P = P{n: "x", e: 1}\nfmt.Println(q.n, q.Nombre())\n}\n')
        tipos = tipos_en(codigo)
        self.assertTrue({"StructDecl", "Field", "MethodDecl", "SelectorExpr"} <= tipos, tipos)

    def test_literal_struct_solo_tras_var(self):
        self.assertTrue(en_main('p := P{n: "x"}'))


class Expresiones(unittest.TestCase):
    def expresion(self, texto: str) -> Nodo:
        """Nodo de la expresión `texto` asignada con `x := texto`."""
        ast = arbol(f"package main\nfunc main() {{\nx := {texto}\n}}\n")
        return ast.hijos[1].hijos[0].hijos[0].hijos[1]

    def forma(self, n: Nodo) -> str:
        """La expresión con paréntesis explícitos, para revisar precedencia."""
        if n.tipo == "BinaryExpr":
            return f"({self.forma(n.hijos[0])} {n.dato} {self.forma(n.hijos[1])})"
        if n.tipo == "UnaryExpr":
            return f"{n.dato}{self.forma(n.hijos[0])}"
        if n.tipo == "ParenExpr":
            return self.forma(n.hijos[0])
        return n.dato

    def test_precedencia_aritmetica(self):
        self.assertEqual(self.forma(self.expresion("1 + 2 * 3 - 4 / 5 % 6")),
                         "((1 + (2 * 3)) - ((4 / 5) % 6))")

    def test_asociatividad_izquierda(self):
        self.assertEqual(self.forma(self.expresion("1 - 2 - 3")), "((1 - 2) - 3)")

    def test_precedencia_logica(self):
        # Los seis comparadores comparten nivel (spec §Operator precedence).
        self.assertEqual(self.forma(self.expresion("a || b && c == d < e + 1")),
                         "(a || (b && ((c == d) < (e + 1))))")

    def test_unarios(self):
        self.assertEqual(self.forma(self.expresion("-a * !b")), "(-a * !b)")

    def test_parentesis(self):
        self.assertEqual(self.forma(self.expresion("(1 + 2) * 3")), "((1 + 2) * 3)")

    def test_literales_fuera_de_la_gramatica(self):
        # RUNA e IMAGINARIO son válidos en el léxico pero la gramática no los usa.
        for literal in ("'a'", "2i"):
            self.assertEqual(en_main(f"x := {literal}")[0].mensaje, f"Token inesperado: '{literal}'.")

    def test_operadores_de_bits_fuera_de_la_gramatica(self):
        for op in ("|", "^", "<<", "&^"):
            self.assertTrue(en_main(f"x := 1 {op} 2"), op)


class Errores(unittest.TestCase):
    def test_fin_de_archivo_ubicado_tras_el_ultimo_token(self):
        e = errores(ENCABEZADO + "func main() {\n")[0]
        self.assertIn("Fin de archivo", e.mensaje)
        self.assertEqual((e.linea, e.columna), (3, 14))

    def test_token_inesperado(self):
        e = en_main("x := )")[0]
        self.assertEqual((e.linea, e.columna, e.mensaje), (4, 6, "Token inesperado: ')'."))

    def test_linea_incompleta(self):
        e = en_main('fmt.Println("a"\nx := 2')[0]
        self.assertIn("La línea 4 quedó incompleta", e.mensaje)

    def test_linea_que_termina_en_operador_o_coma(self):
        # Sin ';' insertado: el error se ubica al final de la línea abierta.
        for linea, final in (("x := 1 +", "'+'"), ("f(1,", "','")):
            e = en_main(f"{linea}\n")[0]
            self.assertEqual((e.linea, e.columna), (4, len(linea) + 1), linea)
            self.assertIn(f"después de {final}", e.mensaje)

    def test_todos_los_errores_tienen_mensaje_y_sugerencia(self):
        for cuerpo in ("x := )", 'fmt.Println("a"\nx := 2', "x := 1 y := 2", "if x {"):
            for e in en_main(cuerpo):
                self.assertTrue(e.mensaje and e.sugerencia, cuerpo)
                self.assertEqual(e.fase, "syn")

    def test_recupera_y_sigue(self):
        self.assertEqual(len(en_main("x := )\ny := )")), 2)

    def test_no_se_arrastran_entre_analisis(self):
        errores(ENCABEZADO + "func main() {\n")
        self.assertEqual(en_main("x := 1"), [])

    def test_arbol_parcial_con_errores(self):
        ast, errs = analizar_sintactico(ENCABEZADO + "func main() {\nx := )\n}\n")
        self.assertTrue(errs)
        self.assertIsNotNone(ast)
        self.assertIn("Error", {n.tipo for n in recorrer(ast)})


class Tablas(unittest.TestCase):
    def test_no_escribe_tablas_en_el_repo(self):
        en_main("x := 1")
        carpeta = Path(__file__).resolve().parent.parent / "analizador"
        self.assertFalse((carpeta / "parsetab.py").exists())
        self.assertFalse((carpeta / "parser.out").exists())


if __name__ == "__main__":
    unittest.main()
