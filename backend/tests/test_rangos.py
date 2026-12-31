"""El rango de tokens y la columna de cada nodo, con los que la interfaz enlaza árbol y código."""

import json
import unittest
from pathlib import Path

from analizador.lexico import analizar_lexico
from analizador.punto_y_coma import _CIERRAN_LINEA
from analizador.sintactico import analizar_sintactico

RAIZ = Path(__file__).resolve().parents[2]
CATALOGO = json.loads((RAIZ / "frontend/src/datos/catalogo.json").read_text(encoding="utf-8"))

# Los únicos nodos sin texto propio: marcan una parte opcional que no se escribió.
SIN_TEXTO = {"Empty", "Init"}


def programas():
    """(nombre, código) de los programas del repositorio, con y sin errores."""
    for ruta in sorted([*(RAIZ / "algoritmos").rglob("*.go"), *(RAIZ / "backend/tests/datos").glob("*.go")]):
        yield ruta.name, ruta.read_text(encoding="utf-8")
    yield "paréntesis", PARENTESIS
    casos = CATALOGO if isinstance(CATALOGO, list) else CATALOGO["casos"]
    for caso in casos:
        yield caso["id"], caso["codigo"]
        yield caso["id"] + " corregido", caso["corregido"]


def nodos(nodo, padre=None):
    """Pares (nodo, padre) en preorden."""
    yield nodo, padre
    for hijo in nodo.hijos:
        yield from nodos(hijo, nodo)


def textos(codigo: str, tipo: str) -> list[str]:
    """Tokens que abarca cada nodo de ese tipo, separados por espacios."""
    tokens, _ = analizar_lexico(codigo)
    ast, errores = analizar_sintactico(codigo)
    assert not errores, [e.mensaje for e in errores]
    return [" ".join(t.valor for t in tokens[n.desde:n.hasta + 1])
            for n, _ in nodos(ast) if n.tipo == tipo and n.desde is not None]


def en_main(cuerpo: str) -> str:
    """Programa con `cuerpo` dentro de main."""
    return f"package main\nfunc main() {{\n{cuerpo}\n}}\n"


def en_vertical(codigo: str) -> str:
    """El mismo programa con un salto de línea tras cada token donde Go no inserta un ';'."""
    salida = []
    for t in analizar_lexico(codigo)[0]:
        automatico = t.tipo == "PUNTO_COMA" and t.valor != ";"
        salida.append(";\n" if automatico else t.valor + (" " if t.tipo in _CIERRAN_LINEA else "\n"))
    return "".join(salida)


_PAREJAS = {"PAREN_DER": "PAREN_IZQ", "CORCHETE_DER": "CORCHETE_IZQ", "LLAVE_DER": "LLAVE_IZQ"}

# Tipos entre paréntesis en cada sitio donde Go los acepta: es donde un rango queda a medias.
PARENTESIS = """package main
type A[P (C) | D,] int
type B[P *(C) | (D),] int
type E[P ([]int)] struct{}
type F[P *(func()) | (string)] struct{}
type G[P ((C)), Q ~(int) | (string)] int
type H[P interface{ (C) }] map[(string)](int)
type I struct {
a, b (int)
c [](int)
d *(int)
}
type J interface { M((int)) (string) }
var x (int) = (1)
var y [2](int)
var z chan (<-chan (int))
var w T[(int), (string)]
var u, v = (f)((1)), [](int){(1)}
func (p (*T)) M(a, b (int), c ...(string)) ((int), (error)) {
g := (func(x (int)) (int))(nil)
h := m.((T))
k := T[(int)]{}
l := []([]int){{1}, {2}}
switch q := (x).(type) {
case (int), *(string):
}
return (g), (h)
}
"""


def desparejados(tokens) -> bool:
    """Indica si queda un paréntesis, corchete o llave sin su pareja."""
    pila = []
    for t in tokens:
        if t.tipo in _PAREJAS.values():
            pila.append(t.tipo)
        elif t.tipo in _PAREJAS and (not pila or pila.pop() != _PAREJAS[t.tipo]):
            return True
    return bool(pila)


class PruebasInvariantes(unittest.TestCase):
    def test_todos_los_programas(self):
        self._revisar(programas())

    def test_todos_los_programas_en_vertical(self):
        """Con cada token en su línea, una línea tomada de otro token sale a la luz."""
        validos = [(n, en_vertical(c)) for n, c in programas() if not analizar_sintactico(c)[1]]
        for nombre, codigo in validos:
            self.assertEqual(analizar_sintactico(codigo)[1], [], nombre)
        self._revisar(validos)

    def _revisar(self, casos):
        """Cada rango es válido, cabe en el del padre y su posición es la de uno de sus tokens."""
        revisados = 0
        for nombre, codigo in casos:
            tokens, _ = analizar_lexico(codigo)
            ast, errores = analizar_sintactico(codigo)
            if ast is None:
                continue
            with self.subTest(programa=nombre):
                for n, padre in nodos(ast):
                    if n.desde is None:
                        self.assertIsNone(n.hasta)
                        if not errores:
                            self.assertIn(n.tipo, SIN_TEXTO, (n.tipo, n.linea))
                        continue
                    revisados += 1
                    self.assertTrue(0 <= n.desde <= n.hasta < len(tokens), (n.tipo, n.desde, n.hasta))
                    if padre is not None:
                        self.assertTrue(padre.desde <= n.desde and n.hasta <= padre.hasta, (padre.tipo, n.tipo))
                    if not errores:
                        self.assertIn((n.linea, n.columna),
                                      {(t.linea, t.columna) for t in tokens[n.desde:n.hasta + 1]}, n.tipo)
                        self.assertFalse(desparejados(tokens[n.desde:n.hasta + 1]),
                                         (n.tipo, " ".join(t.valor for t in tokens[n.desde:n.hasta + 1])))
        self.assertGreater(revisados, 5000)

    def test_el_programa_con_parentesis_es_valido(self):
        self.assertEqual([(e.linea, e.mensaje) for e in analizar_sintactico(PARENTESIS)[1]], [])

    def test_el_programa_abarca_todos_los_tokens(self):
        codigo = en_main("x := 1\n_ = x")
        tokens, _ = analizar_lexico(codigo)
        ast, _ = analizar_sintactico(codigo)
        self.assertEqual((ast.desde, ast.hasta), (0, len(tokens) - 1))


class PruebasRangos(unittest.TestCase):
    def _revisar(self, casos):
        """Cada (código, tipo, textos esperados)."""
        for codigo, tipo, esperados in casos:
            with self.subTest(codigo=codigo, tipo=tipo):
                self.assertEqual(textos(codigo, tipo), esperados)

    def test_expresiones(self):
        self._revisar([
            (en_main("x := 2 + 3 * y"), "BinaryExpr", ["2 + 3 * y", "3 * y"]),
            (en_main("x := (2 + 3) * y"), "ParenExpr", ["( 2 + 3 )"]),
            (en_main("f(a, b...)"), "Ellipsis", ["b ..."]),
            (en_main("f(a)(b)"), "Fun", ["f ( a )"]),
            (en_main("x := m[1:2]"), "SliceExpr", ["m [ 1 : 2 ]"]),
            (en_main("x := func() { g() }"), "FuncLit", ["func ( ) { g ( ) }"]),
            (en_main("x := P{A: 1}"), "KeyValue", ["A : 1"]),
        ])

    def test_declaraciones(self):
        self._revisar([
            (en_main("var x int = 3"), "VarDecl", ["var x int = 3"]),
            # Con varios nombres, cada declaración va de su nombre a su valor.
            (en_main("var a, b int = 1, 2"), "VarDecl", ["a , b int = 1", "b int = 1 , 2"]),
            (en_main("var a, b = f()"), "ValueSpec", ["var a , b = f ( )"]),
            (en_main("var x = 1, 2"), "Names", ["x"]),
            # Un tipo entre paréntesis los incluye, también dentro de la declaración.
            (en_main("var x (int)"), "VarDecl", ["var x ( int )"]),
            (en_main("var x chan (<-chan int)"), "VarDecl", ["var x chan ( <- chan int )"]),
            ("package main\nfunc f(a (int)) (b (string))\n", "Param", ["a ( int )", "b ( string )"]),
            ("package main\ntype T[P *(C),] int\n", "TypeParam", ["P * ( C )"]),
            ("package main\ntype T[P *C | (D),] int\n", "TypeParam", ["P * C | ( D )"]),
            ("package main\ntype T[P (C),] int\n", "TypeParam", ["P ( C )"]),
            ("package main\nvar x T[(int)]\n", "VarDecl", ["var x T [ ( int ) ]"]),
            (en_main("var (\na = 1\nb = 2\n)"), "VarDecl", ["a = 1", "b = 2"]),
            (en_main("const (\nA = iota\nB\n)"), "ConstDecl", ["A = iota", "B"]),
            ('package main\nimport "fmt"\n', "ImportDecl", ['import "fmt"']),
            ('package main\nimport (\nm "math"\n)\n', "Name", ["m"]),
            ("package main\ntype P struct {\nx, y int\n}\n", "StructDecl", ["type P struct { x , y int \\n }"]),
            ("package main\ntype P struct {\nx, y int\n}\n", "Field", ["x , y int", "y int"]),
            ("package main\ntype T[K, V any] map[K]V\n", "TypeParam", ["K , V any", "V any"]),
            ("package main\ntype T[P *C,] int\n", "TypeParam", ["P * C"]),
            ("package main\nfunc (p *P) M() {}\n", "Receiver", ["p * P"]),
            ("package main\nfunc f(a, b int, c ...string) (int, error)\n", "Param",
             ["a , b int", "b int", "c ... string"]),
            ("package main\nfunc f() (int, error)\n", "Params", ["( )"]),
            ("package main\nfunc f() (int, error)\n", "Results", ["( int , error )"]),
        ])

    def test_sentencias(self):
        self._revisar([
            (en_main("if x := f(); x { g() }"), "Init", ["x := f ( )"]),
            (en_main("a, b = b, a"), "Rhs", ["b , a"]),
            (en_main("L: for { break L }"), "Label", ["L"]),
            (en_main("switch v := x.(type) {\ncase int, bool:\n}"), "TypeSwitchGuard", ["v := x . ( type )"]),
            (en_main("switch v := x.(type) {\ncase int, bool:\n}"), "ExprList", ["int , bool"]),
        ])

    def test_columna(self):
        """Cuenta como el editor: unidades UTF-16, y sigue bien tras una cadena de varias líneas."""
        for cuerpo, tipo, posicion in (
            ('s := "😀" + t', "BinaryExpr", (3, 6)),
            ('f("😀", t)', "CallExpr", (3, 1)),
            ("s := `a\nbc` + t", "Ident", (3, 1)),
        ):
            with self.subTest(cuerpo=cuerpo):
                ast, _ = analizar_sintactico(en_main(cuerpo))
                n = next(n for n, _ in nodos(ast) if n.tipo == tipo)
                self.assertEqual((n.linea, n.columna), posicion)
        for cuerpo, columna in (('f("😀", t)', 9), ("f(`a\nbc`, t)", 6)):
            with self.subTest(cuerpo=cuerpo):
                ast, _ = analizar_sintactico(en_main(cuerpo))
                t = next(n for n, _ in nodos(ast) if n.tipo == "Ident" and n.dato == "t")
                self.assertEqual(t.columna, columna)

    def test_con_punto_y_coma_faltante(self):
        """El ';' que pone la recuperación no está en la lista de tokens y no corre los índices."""
        codigo = en_main("x := 1 y := 2")
        tokens, _ = analizar_lexico(codigo)
        ast, errores = analizar_sintactico(codigo)
        self.assertEqual(len(errores), 1)
        literal = [n for n, _ in nodos(ast) if n.tipo == "BasicLit"][-1]
        self.assertEqual(tokens[literal.desde].valor, "2")


if __name__ == "__main__":
    unittest.main()
