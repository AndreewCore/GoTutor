"""El sintáctico: cada producción de la gramática, la forma del AST y los errores.

Las clases siguen las secciones de la especificación de Go. Por cada
construcción hay casos válidos e inválidos (particiones) y, donde hay una
cantidad o una posición, sus valores límite (RBVA): listas con 0, 1, 2 y
varios elementos, coma final y coma doble, los índices de un rebanado, las
partes de un for, la profundidad de anidamiento y cada par de niveles de
precedencia vecinos.

`PruebasContraGo` compara con gofmt (el parser oficial) cuando está instalado.
La inserción de ';' tiene sus pruebas en test_punto_y_coma.py.
"""

import shutil
import subprocess
import tempfile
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


def arbol_main(cuerpo: str) -> list[Nodo]:
    """Sentencias del cuerpo de `func main` con `cuerpo` adentro."""
    return arbol(f"package main\nfunc main() {{\n{cuerpo}\n}}\n").hijos[1].hijos[-1].hijos


def recorrer(nodo: Nodo):
    """Todos los nodos del árbol, en preorden."""
    yield nodo
    for hijo in nodo.hijos:
        yield from recorrer(hijo)


def tipos_en(codigo: str) -> set[str]:
    """Tipos de nodo que aparecen en el AST de `codigo`."""
    return {n.tipo for n in recorrer(arbol(codigo))}


class _Casos(unittest.TestCase):
    def acepta(self, *cuerpos: str):
        """Cada cuerpo, dentro de main, no tiene errores sintácticos."""
        for cuerpo in cuerpos:
            with self.subTest(cuerpo=cuerpo):
                self.assertEqual([(e.linea, e.mensaje) for e in en_main(cuerpo)], [])

    def rechaza(self, *cuerpos: str, mensaje: str = ""):
        """Cada cuerpo, dentro de main, tiene un error (con `mensaje` en el primero)."""
        for cuerpo in cuerpos:
            with self.subTest(cuerpo=cuerpo):
                errs = en_main(cuerpo)
                self.assertTrue(errs)
                self.assertIn(mensaje, errs[0].mensaje)

    def acepta_arriba(self, *decls: str):
        """Cada declaración de nivel superior no tiene errores."""
        for d in decls:
            with self.subTest(decl=d):
                self.assertEqual([(e.linea, e.mensaje) for e in errores(f"package main\n{d}\n")], [])

    def rechaza_arriba(self, *decls: str, mensaje: str = ""):
        """Cada declaración de nivel superior tiene un error."""
        for d in decls:
            with self.subTest(decl=d):
                errs = errores(f"package main\n{d}\n")
                self.assertTrue(errs)
                self.assertIn(mensaje, errs[0].mensaje)


class Programa(_Casos):
    def test_minimo(self):
        ast = arbol("package main\n")
        self.assertEqual((ast.tipo, [h.tipo for h in ast.hijos]), ("Program", ["PackageClause"]))

    def test_varios_imports(self):
        ast = arbol('package main\nimport "fmt"\nimport "os"\n')
        self.assertEqual([h.dato for h in ast.hijos if h.tipo == "ImportDecl"], ['"fmt"', '"os"'])

    def test_import_agrupado_rbva(self):
        # 0, 1, 2 y varios paquetes; con y sin ';' final.
        for grupo, n in (("()", 0), ('("fmt")', 1), ('(\n"fmt"\n"os"\n)', 2),
                         ('("a"; "b"; "c";)', 3)):
            with self.subTest(grupo=grupo):
                ast = arbol(f"package main\nimport {grupo}\n")
                self.assertEqual(len([h for h in ast.hijos if h.tipo == "ImportDecl"]), n)

    def test_import_con_alias_punto_y_vacio(self):
        ast = arbol('package main\nimport (\nf "fmt"\n. "math"\n_ "os"\n)\n')
        self.assertEqual([h.hijos[0].dato for h in ast.hijos[1:]], ["f", ".", "_"])

    def test_import_mal_formado(self):
        self.rechaza_arriba('import fmt', 'import ("a" "b")', 'import f g "x"')

    def test_import_despues_de_una_declaracion(self):
        self.assertTrue(errores('package main\nvar x int\nimport "fmt"\n'))

    def test_sin_package(self):
        self.assertEqual(errores("func main() {}\n")[0].mensaje, "Token inesperado: 'func'.")

    def test_vacio(self):
        self.assertIn("Fin de archivo", errores("")[0].mensaje)

    def test_sentencia_fuera_de_una_funcion(self):
        for linea in ("x := 1", "if true {}", "fmt.Println(1)", "return"):
            with self.subTest(linea=linea):
                e = errores(f"package main\n{linea}\n")[0]
                self.assertIn("Fuera de una función solo puede haber declaraciones", e.mensaje)
                self.assertEqual(e.linea, 2)

    def test_funcion_dentro_de_otra(self):
        e = en_main("func g() {}")[0]
        self.assertIn("no permite declarar la función 'g' dentro de otra", e.mensaje)


class Declaraciones(_Casos):
    def test_var_const(self):
        codigo = ENCABEZADO + 'var a int\nvar b string = "x"\nvar c = 10\nconst N = 3\n'
        ast = arbol(codigo)
        self.assertEqual([(h.tipo, h.dato) for h in ast.hijos[2:]],
                         [("VarDecl", "a"), ("VarDecl", "b"), ("VarDecl", "c"), ("ConstDecl", "N")])

    def test_tipos_compuestos(self):
        codigo = ENCABEZADO + "var a []int\nvar b [3]float64\nvar c map[string][]bool\n"
        self.assertEqual(len(arbol(codigo).hijos), 5)

    def test_var_con_varios_nombres_rbva(self):
        # 1, 2 y 3 nombres: un VarDecl por nombre con el mismo tipo.
        for nombres in ("a", "a, b", "a, b, c"):
            with self.subTest(nombres=nombres):
                ast = arbol(f"package main\nvar {nombres} int\n")
                decls = ast.hijos[1:]
                self.assertEqual([d.dato for d in decls], nombres.split(", "))
                self.assertTrue(all(d.hijos[0].dato == "int" for d in decls))

    def test_var_con_valores_uno_a_uno(self):
        decls = arbol("package main\nvar a, b = 1, 2\n").hijos[1:]
        self.assertEqual([(d.tipo, d.dato, d.hijos[0].dato) for d in decls],
                         [("VarDecl", "a", "1"), ("VarDecl", "b", "2")])

    def test_var_con_distinta_cantidad_de_valores(self):
        # a, b = f() no se puede repartir: queda un ValueSpec.
        for decl in ("var a, b = f()", "var a, b int = f()", "var a = 1, 2"):
            with self.subTest(decl=decl):
                spec = arbol(f"package main\n{decl}\n").hijos[1]
                self.assertEqual((spec.tipo, spec.dato), ("ValueSpec", "var"))

    def test_grupos_rbva(self):
        for grupo, n in (("()", 0), ("(a int)", 1), ("(\na int\nb = 2\n)", 2),
                         ("(a int; b int; c int;)", 3)):
            with self.subTest(grupo=grupo):
                self.assertEqual(len(arbol(f"package main\nvar {grupo}\n").hijos) - 1, n)

    def test_var_mal_formada(self):
        self.rechaza_arriba("var", "var x", "var = 1", "var x int =", "var x, int",
                            "var (x int y int)")

    def test_const_formas(self):
        self.acepta_arriba("const X = 1", "const X int = 1", "const a, b = 1, 2",
                           "const (\nA = iota\nB\nC\n)", "const (A, B = iota, 1; C, D)")

    def test_const_iota_repite_la_expresion(self):
        decls = arbol("package main\nconst (\nA = iota\nB\n)\n").hijos[1:]
        self.assertEqual([(d.dato, len(d.hijos)) for d in decls], [("A", 1), ("B", 0)])

    def test_const_sin_valor(self):
        self.rechaza_arriba("const X", "const (\nX\nY = 1\n)", mensaje="no tiene valor")
        self.rechaza_arriba("const X int", mensaje="tiene tipo pero no valor")

    def test_type_formas(self):
        self.acepta_arriba("type Edad int", "type A = string", "type L []int",
                           "type F func(int) bool", "type (\nA int\nB = A\n)",
                           "type S struct{}", "type I interface{}")

    def test_struct_mismo_nodo_que_el_avance_2(self):
        ast = arbol("package main\ntype P struct {\nn string\ne int\n}\n")
        decl = ast.hijos[1]
        self.assertEqual((decl.tipo, decl.dato, [(c.tipo, c.dato) for c in decl.hijos]),
                         ("StructDecl", "P", [("Field", "n"), ("Field", "e")]))

    def test_campos_agrupados_embebidos_y_tags(self):
        decl = arbol('package main\ntype P struct {\na, b int `json:"a"`\nBase\n*Otro\nfmt.Stringer\n}\n').hijos[1]
        self.assertEqual([c.dato for c in decl.hijos], ["a", "b", "Base", "Otro", "Stringer"])
        self.assertEqual(decl.hijos[0].hijos[1].tipo, "Tag")

    def test_campos_mal_separados(self):
        # En Go los campos van en líneas distintas o separados con ';', no con ','.
        self.rechaza_arriba("type P struct { a int, b int }", "type P struct { a int b int }")

    def test_genericos(self):
        self.acepta_arriba("type L[T any] []T", "type P[K comparable, V any] struct{ k K; v V }",
                           "type N[T ~int | ~float64] struct{}", "type M[K, V any] map[K]V")

    def test_genericos_contra_arreglo(self):
        # [N]int con N constante es un arreglo; [P any] son parámetros de tipo.
        arreglo = arbol("package main\ntype A [N]int\n").hijos[1]
        generico = arbol("package main\ntype A[P any] int\n").hijos[1]
        self.assertEqual(arreglo.hijos[0].dato, "[N]int")
        self.assertEqual(generico.hijos[0].tipo, "TypeParam")


class Funciones(_Casos):
    def test_tres_formas(self):
        codigo = (ENCABEZADO + "func f(a int, b float64) int { return a }\nfunc g() {}\n"
                  'func h(x int) (int, string) { return x, "s" }\n')
        self.assertEqual([h.dato for h in arbol(codigo).hijos if h.tipo == "FuncDecl"], ["f", "g", "h"])

    def test_forma_del_avance_2(self):
        # Un resultado: Param sueltos y Results; varios: Params y Results.
        f, h = [d for d in arbol("package main\nfunc f(a int) int { return a }\n"
                                 "func h(a int) (int, bool) { return a, true }\n").hijos[1:]]
        self.assertEqual([x.tipo for x in f.hijos], ["Param", "Results", "Block"])
        self.assertEqual([x.tipo for x in h.hijos], ["Params", "Results", "Block"])

    def test_parametros_rbva(self):
        # 0, 1, 2 y varios parámetros, agrupados o no, con coma final.
        casos = {"()": [], "(a int)": ["a"], "(a int, b int)": ["a", "b"], "(a, b int)": ["a", "b"],
                 "(a, b int, c, d string, e bool)": ["a", "b", "c", "d", "e"],
                 "(\na int,\nb int,\n)": ["a", "b"]}
        for params, nombres in casos.items():
            with self.subTest(params=params):
                decl = arbol(f"package main\nfunc f{params} {{}}\n").hijos[1]
                self.assertEqual([p.dato for p in decl.hijos if p.tipo == "Param"], nombres)

    def test_parametros_sin_nombre(self):
        decl = arbol("package main\nfunc f(int, string) {}\n").hijos[1]
        self.assertEqual([(p.dato, p.hijos[0].dato) for p in decl.hijos[:2]], [("", "int"), ("", "string")])

    def test_parametros_mal_formados(self):
        self.rechaza_arriba("func f(a int, []string) {}", mensaje="si un parámetro tiene nombre")
        self.rechaza_arriba("func f(a int, b) {}", mensaje="le falta el tipo")
        self.rechaza_arriba("func f(a int,, b int) {}", "func f(a int b int) {}")

    def test_variadico_solo_al_final(self):
        self.acepta_arriba("func f(xs ...int) {}", "func f(a int, xs ...int) {}", "func f(...int) {}")
        self.rechaza_arriba("func f(xs ...int, y int) {}", mensaje="Solo el último parámetro")

    def test_resultados_rbva(self):
        self.acepta_arriba("func f() {}", "func f() int { return 1 }", "func f() (int) { return 1 }",
                           "func f() (int, error) { return 1, nil }",
                           "func f() (a, b int, c string) { return }")

    def test_resultados_con_nombre(self):
        res = arbol("package main\nfunc f() (n int, err error) { return }\n").hijos[1].hijos[1]
        self.assertEqual([(r.tipo, r.dato) for r in res.hijos], [("Param", "n"), ("Param", "err")])

    def test_resultados_mezclados(self):
        self.rechaza_arriba("func f() (n int, error) { return }")

    def test_genericas(self):
        self.acepta_arriba("func f[T any](x T) T { return x }",
                           "func f[K comparable, V any](m map[K]V) {}",
                           "func f[T ~int | ~string,](x T) {}")
        self.rechaza_arriba("func f[](x int) {}", "func f[T](x T) {}")

    def test_sin_cuerpo(self):
        self.assertEqual(arbol("package main\nfunc f(int) int\n").hijos[1].hijos[-1].tipo, "Results")

    def test_metodos(self):
        self.acepta_arriba("func (p P) M() {}", "func (p *P) M() int { return 1 }",
                           "func (P) M() {}", "func (l *Lista[T]) M(v T) {}",
                           "func (p P) M() (int, error) { return 0, nil }")
        metodo = arbol("package main\nfunc (p *P) M() {}\n").hijos[1]
        self.assertEqual((metodo.hijos[0].tipo, metodo.hijos[0].dato, metodo.hijos[0].hijos[0].dato),
                         ("Receiver", "p", "*P"))

    def test_receptor_rbva(self):
        # 0 y 2 receptores son error; 1 es el único válido.
        self.rechaza_arriba("func () M() {}", "func (a, b P) M() {}", mensaje="exactamente un receptor")

    def test_metodo_generico(self):
        # Go 1.27 admite parámetros de tipo propios en los métodos.
        metodo = arbol("package main\nfunc (p P) M[T any](x T) {}\n").hijos[1]
        self.assertEqual([h.tipo for h in metodo.hijos], ["Receiver", "TypeParam", "Param", "Block"])
        self.rechaza_arriba("func (p P) M[]() {}")

    def test_parametro_compuesto(self):
        self.assertEqual(errores(ENCABEZADO + "func f(n []float64, m map[string]int) {}\n"), [])

    def test_return_sin_valor_y_con_varios(self):
        self.acepta("return", "return 1", "return 1, 2", "return 1, 2, 3")
        self.rechaza("return 1,", "return ,1")

    def test_funcion_literal(self):
        self.acepta("f := func() {}", "f := func(a, b int) (int, error) { return a, nil }",
                    "func() { fmt.Println(1) }()", "x := func() int { return 1 }()")
        self.assertIn("FuncLit", tipos_en("package main\nvar f = func() {}\n"))


class Tipos(_Casos):
    def test_todas_las_clases(self):
        self.acepta_arriba("var a *int", "var b func(int) (string, error)", "var c chan int",
                           "var d <-chan int", "var e chan<- int", "var f interface{ M() }",
                           "var g struct{ a int }", "var h pkg.T", "var i Lista[int]",
                           "var j map[string]*T", "var k [3][4]int", "var l (int)")

    def test_anidamiento_rbva(self):
        # Profundidad 1, 2 y varias del mismo constructor de tipo.
        for profundidad in (1, 2, 5):
            for prefijo in ("[]", "*", "[2]", "chan "):
                tipo = prefijo * profundidad + "int"
                with self.subTest(tipo=tipo):
                    self.assertEqual(errores(f"package main\nvar x {tipo}\n"), [])

    def test_texto_del_tipo(self):
        decls = arbol("package main\nvar a []map[string]int\nvar b chan<- chan int\n"
                      "var c chan (<-chan int)\nvar d *[]int\n").hijos[1:]
        self.assertEqual([d.hijos[0].dato for d in decls],
                         ["[]map[string]int", "chan<- chan int", "chan <-chan int", "*[]int"])

    def test_arreglo_con_longitud_constante_o_expresion(self):
        self.acepta_arriba("var a [N]int", "var a [2 * N]int", "var a [len(x)]int")

    def test_arreglo_implicito_solo_en_literales(self):
        self.acepta("a := [...]int{1, 2}")
        self.rechaza_arriba("var a [...]int")

    def test_interfaces(self):
        self.acepta_arriba("type I interface {\nM()\nN(int) string\n}",
                           "type I interface{ fmt.Stringer; ~int | ~float64 }",
                           "type I interface{ M(); }")

    def test_tipo_mal_formado(self):
        self.rechaza_arriba("var a []", "var a map[]int", "var a map[int]", "var a chan",
                            "var a *", "var a func", "var a struct{ a }x")


class Expresiones(_Casos):
    def expresion(self, texto: str) -> Nodo:
        """Nodo de la expresión `texto` asignada con `x := texto`."""
        return arbol_main(f"x := {texto}")[0].hijos[1]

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
        for op in ("-", "/", "<<", "&^", "==", "&&", "||"):
            with self.subTest(op=op):
                self.assertEqual(self.forma(self.expresion(f"a {op} b {op} c")),
                                 f"((a {op} b) {op} c)")

    def test_precedencia_logica(self):
        # Los seis comparadores comparten nivel (spec §Operator precedence).
        self.assertEqual(self.forma(self.expresion("a || b && c == d < e + 1")),
                         "(a || (b && ((c == d) < (e + 1))))")

    def test_cada_par_de_niveles_vecinos(self):
        # RBVA de precedencia: el operador del nivel de arriba agrupa primero,
        # en los dos órdenes, para cada par de niveles contiguos.
        niveles = [["||"], ["&&"], ["==", "!=", "<", "<=", ">", ">="],
                   ["+", "-", "|", "^"], ["*", "/", "%", "<<", ">>", "&", "&^"]]
        for bajo, alto in zip(niveles, niveles[1:]):
            for b in bajo:
                for a in alto:
                    with self.subTest(bajo=b, alto=a):
                        self.assertEqual(self.forma(self.expresion(f"x {b} y {a} z")),
                                         f"(x {b} (y {a} z))")
                        self.assertEqual(self.forma(self.expresion(f"x {a} y {b} z")),
                                         f"((x {a} y) {b} z)")

    def test_unarios(self):
        self.assertEqual(self.forma(self.expresion("-a * !b")), "(-a * !b)")
        for op in ("+", "-", "!", "^", "*", "&", "<-"):
            with self.subTest(op=op):
                self.assertEqual(self.forma(self.expresion(f"{op}a + b")), f"({op}a + b)")

    def test_unarios_encadenados(self):
        self.assertEqual(self.forma(self.expresion("- -!^a")), "--!^a")

    def test_parentesis(self):
        self.assertEqual(self.forma(self.expresion("(1 + 2) * 3")), "((1 + 2) * 3)")

    def test_literales_de_todas_las_clases(self):
        for literal in ("1", "1.5", "2i", "'a'", '"s"', "`s`", "0x1p-2"):
            with self.subTest(literal=literal):
                self.assertEqual(self.expresion(literal).tipo, "BasicLit")

    def test_true_y_false_son_identificadores(self):
        # Son constantes predeclaradas, no literales (spec §Predeclared identifiers).
        self.assertEqual((self.expresion("true").tipo, self.expresion("true").dato), ("Ident", "true"))

    def test_operador_que_no_existe(self):
        self.rechaza("x := 1 ? 2 : 3", "x := ~1", "x := a +", "x := * ", "x := 1 2")

    def test_selectores_rbva(self):
        # Profundidad 1 (forma del avance 2), 2 y varias.
        self.assertEqual((self.expresion("a.b").tipo, self.expresion("a.b").dato), ("SelectorExpr", "a.b"))
        for cadena in ("a.b.c", "a.b.c.d.e", "f().x", "a[0].b"):
            with self.subTest(cadena=cadena):
                n = self.expresion(cadena)
                self.assertEqual((n.tipo, len(n.hijos)), ("SelectorExpr", 1))

    def test_indices(self):
        n = self.expresion("a[0]")
        self.assertEqual((n.tipo, n.dato, len(n.hijos)), ("IndexExpr", "a", 1))
        for texto in ("a[0][1]", "f()[0]", "a.b[0]", "m[1, 2]", "f[int]", "f[[]int, string]"):
            with self.subTest(texto=texto):
                self.assertEqual(self.expresion(texto).tipo, "IndexExpr")
        self.rechaza("x := a[]", "x := a[1,,2]")

    def test_rebanado_rbva(self):
        # 2 índices: cada uno opcional; 3 índices: el 2.º y el 3.º obligatorios.
        for texto in ("s[:]", "s[1:]", "s[:2]", "s[1:2]", "s[:2:3]", "s[1:2:3]"):
            with self.subTest(texto=texto):
                self.assertEqual(self.expresion(texto).tipo, "SliceExpr")
        self.rechaza("x := s[::]", "x := s[::3]", "x := s[1::3]", "x := s[1:2:]",
                     "x := s[1:2:3:4]", "x := s[:::]")

    def test_llamadas_rbva(self):
        self.acepta("f()", "f(1)", "f(1, 2)", "f(1, 2, 3, 4, 5)", "f(1,)", "f(\n1,\n2,\n)",
                    "f(xs...)", "f(1, xs...)", "fmt.Println()", "fmt.Scan(&x)",
                    "f()()", "a.b.c()", "f()(1)(2)", "(f)(1)")
        self.rechaza("f(,)", "f(1,,2)", "f(1 2)", "f(...)", "f(xs......)")

    def test_llamada_mantiene_el_nombre(self):
        self.assertEqual(self.expresion("fmt.Sprint(1)").dato, "fmt.Sprint")
        self.assertEqual(self.expresion("f()()").dato, "")

    def test_conversiones(self):
        for texto in ("float64(3)", "int(x)", "[]byte(s)", "(*int)(nil)", "(func())(f)",
                      "map[string]int(m)", "interface{}(1)", "Edad(3)", "(<-chan int)(c)"):
            with self.subTest(texto=texto):
                self.assertEqual(self.expresion(texto).tipo, "CallExpr")

    def test_aserciones_de_tipo(self):
        n = self.expresion("a.(int)")
        self.assertEqual((n.tipo, n.dato), ("TypeAssertExpr", ".(int)"))
        self.acepta("x := a.([]int)", "x := a.(*T)", "x, ok := a.(fmt.Stringer)")
        self.rechaza("x := a.()", "x := a.(1)")

    def test_type_fuera_de_un_switch(self):
        self.rechaza("x := a.(type)", mensaje="solo puede ir en la cabecera de un switch")

    def test_tipos_como_argumentos(self):
        self.acepta("x := make([]int, 3)", "x := make(map[string]int)", "x := make(chan int, 1)",
                    "x := new(int)", "x := new(func())", "x := f[map[int]bool]()")


class LiteralesCompuestos(_Casos):
    def test_formas_del_avance_2(self):
        cuerpo = ('m := map[string]int{"a": 1}\ne := map[string]int{}\ns := []int{1, 2}\n'
                  'a := [3]int{1, 2, 3}\nfmt.Println(m["a"], s[0], a[1])')
        tipos = tipos_en(f"{ENCABEZADO}func main() {{\n{cuerpo}\n}}\n")
        self.assertTrue({"MapLit", "CompositeLit", "ArrayLit", "IndexExpr"} <= tipos, tipos)

    def test_elementos_rbva(self):
        # 0, 1, 2 y varios elementos; coma final; varias líneas.
        for elementos, n in (("", 0), ("1", 1), ("1, 2", 2), ("1, 2, 3, 4, 5", 5), ("1, 2,", 2),
                             ("\n1,\n2,\n", 2)):
            with self.subTest(elementos=elementos):
                self.assertEqual(len(arbol_main(f"x := []int{{{elementos}}}")[0].hijos[1].hijos), n)
        self.rechaza("x := []int{,}", "x := []int{1,,2}", "x := []int{1 2}", "x := []int{\n1,\n2\n}")

    def test_con_nombre_de_tipo(self):
        for texto in ("P{}", 'P{n: "x"}', "P{1, 2}", "pkg.T{a: 1}", "Lista[int]{}",
                      "Par[string, int]{k: \"a\"}", "&P{}"):
            with self.subTest(texto=texto):
                self.acepta(f"p := {texto}")
        self.assertEqual(arbol_main("p := P{}")[0].hijos[1].dato, "P")

    def test_tipo_que_no_es_un_nombre(self):
        self.rechaza("x := f(){}", "x := a.b(){1}", mensaje="tiene que ir el tipo del literal")

    def test_con_claves_y_tipos_omitidos(self):
        self.acepta("x := []int{0: 1, 5: 2}", "x := [][]int{{1}, {2, 3}, {}}",
                    "x := map[string]P{\"a\": {1, 2}}", "x := map[P]int{{1, 2}: 3}",
                    "x := [...]string{2: \"c\"}", "x := struct{ a int }{1}",
                    "x := []*P{{}, &P{}}")


class Cabeceras(_Casos):
    """La '{' de if/for/switch (LLAVE_CUERPO) contra la de un literal."""

    def test_literal_con_nombre_necesita_parentesis(self):
        # Como en Go: `T{}` en la cabecera se leería como el cuerpo.
        self.rechaza("if x == T{} {}", "for x := range T{} {}", "switch T{} {}")
        self.acepta("if x == (T{}) {}", "for x := range (T{}) {}", "switch (T{}) {}",
                    "if f(T{}) {}", "if v := (T{}); v.ok {}", "if x := []T{T{}}; x != nil {}")

    def test_literal_de_tipo_compuesto_no_necesita_parentesis(self):
        self.acepta("for _, x := range []int{1, 2} {}", "for k := range map[string]int{\"a\": 1} {}",
                    "for _, s := range []struct{ a int }{{1}} {}", "if len([]int{1}) > 0 {}",
                    "for range [...]int{1, 2, 3} {}", "switch []int{1}[0] { case 1: }")

    def test_funcion_literal_en_la_cabecera(self):
        self.acepta("if func() bool { return true }() {}",
                    "if f := func() bool { if x { return true }; return false }; f() {}",
                    "for i := func() int { return 0 }(); i < 3; i++ {}")

    def test_cabeceras_anidadas_rbva(self):
        # 1, 2 y varios niveles de if/for/switch dentro de cuerpos.
        for niveles in (1, 2, 6):
            cuerpo = "if a {" * niveles + "x := T{}\n_ = x" + "}" * niveles
            with self.subTest(niveles=niveles):
                self.acepta(cuerpo)

    def test_tras_el_cuerpo_la_llave_vuelve_a_ser_de_literal(self):
        self.acepta("if a {}\nx := T{}\n_ = x", "for {}\np := P{}\n_ = p",
                    "switch x {}\np := P{}\n_ = p", "if a {} else {}\np := P{}\n_ = p")


class Sentencias(_Casos):
    def test_asignaciones(self):
        self.acepta("x := 1\nx = 2\nx += 1\nx -= 1\nx *= 2\nx /= 2\nx++\nx--")

    def test_los_doce_operadores_de_asignacion(self):
        for op in ("=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "<<=", ">>=", "&^="):
            with self.subTest(op=op):
                n = arbol_main(f"x {op} 1")[0]
                self.assertEqual((n.tipo, n.dato, n.hijos[0].tipo), ("AssignStmt", op, "Ident"))

    def test_asignacion_multiple_rbva(self):
        for texto in ("a, b = 1, 2", "a, b, c = 1, 2, 3", "a, b = f()", "a[0], p.x, *q = 1, 2, 3"):
            with self.subTest(texto=texto):
                n = arbol_main(texto)[0]
                self.assertEqual([h.tipo for h in n.hijos], ["Lhs", "Rhs"])

    def test_asignar_a_indice_campo_y_puntero(self):
        self.acepta('m["a"] = 2', "p.x.y = 3", "*p = 4", "a[i][j] += 1", "m[k]++", "p.n--")

    def test_asignacion_compuesta_con_varios_valores(self):
        self.rechaza("a, b += 1, 2", "a += 1, 2", mensaje="admite un solo valor")

    def test_declaracion_corta_rbva(self):
        n = arbol_main("x := 1")[0]
        self.assertEqual([h.tipo for h in n.hijos], ["Ident", "BasicLit"])
        for texto in ("a, b := 1, 2", "a, b, c := f()", "a, _ := f()"):
            with self.subTest(texto=texto):
                self.assertEqual(arbol_main(texto)[0].hijos[0].tipo, "Names")

    def test_declaracion_corta_solo_con_nombres(self):
        self.rechaza("a.b := 1", "m[k] := 1", "f() := 1", "a, b.c := 1, 2", mensaje="solo van nombres")
        self.rechaza("x := ", ":= 1", "x, := 1")

    def test_expresion_sola(self):
        self.acepta("f()", "<-ch", "(f())", "fmt.Println(1)")
        self.rechaza("x", "x + 1", "1", '"s"', "a[0]", "p.x", "-x", mensaje="no hace nada")

    def test_envio_por_canal(self):
        self.assertEqual(arbol_main("ch <- 1")[0].tipo, "SendStmt")
        self.rechaza("ch <-", "<- 1 ch")

    def test_go_y_defer(self):
        self.acepta("go f()", "defer f()", "go func() {}()", "defer mu.Unlock()")
        self.rechaza("go f", "defer 1", "go x + 1", mensaje="va una llamada")

    def test_etiquetas_y_saltos(self):
        self.acepta("Fuera:\nfor {\nbreak Fuera\n}", "L: for { continue L }", "goto L\nL:\n",
                    "L: {}", "L: x := 1\n_ = x", "for { break }")
        self.rechaza("goto", "break 1", "L: : x")

    def test_fallthrough(self):
        self.acepta("switch x {\ncase 1:\nfallthrough\ncase 2:\n}")

    def test_bloques_rbva(self):
        for profundidad in (1, 2, 8):
            with self.subTest(profundidad=profundidad):
                self.acepta("{" * profundidad + "x := 1\n_ = x" + "}" * profundidad)

    def test_declaraciones_locales(self):
        self.acepta("var x int\n_ = x", "const N = 1", "type T int", "var (a int; b = 1)\n_, _ = a, b")


class Control(_Casos):
    def test_if(self):
        self.acepta("if x > 1 { } else if x < 0 { } else { }", "if x := f(); x > 0 {}",
                    "if ; x {}", "if a, b := f(); a {}", "if x++; x > 0 {}")
        n = arbol_main("if x := 1; x > 0 {}")[0]
        self.assertEqual([h.tipo for h in n.hijos], ["Init", "BinaryExpr", "Block"])

    def test_if_mal_formado(self):
        self.rechaza("if {}", "if x", "if x {} else", "if x {} else x {}", "if x := 1 {}",
                     "if x; {}", "if x {}\nelse {}")

    def test_switch(self):
        self.acepta("switch x {\ncase 1:\nx = 2\ncase 2:\nx = 3\ndefault:\nx = 4\n}")

    def test_switch_formas(self):
        self.acepta("switch {}", "switch x {}", "switch {\ncase x > 1:\n}",
                    "switch x := f(); x {\ncase 1:\n}", "switch x := f(); {\ndefault:\n}",
                    "switch x {\ncase 1:\ndefault:\nx = 4\n}")

    def test_valores_por_case_rbva(self):
        for valores, n in (("1", None), ("1, 2", 2), ("1, 2, 3", 3)):
            with self.subTest(valores=valores):
                caso = arbol_main(f"switch x {{\ncase {valores}:\n}}")[0].hijos[1]
                cabeza = caso.hijos[0]
                self.assertEqual(cabeza.tipo == "ExprList", n is not None)
                if n:
                    self.assertEqual(len(cabeza.hijos), n)
        self.rechaza("switch x {\ncase:\n}", "switch x {\ncase 1,:\n}", "switch x {\ncase 1,,2:\n}")

    def test_switch_con_sentencia_como_expresion(self):
        self.rechaza("switch x := f() {}", "switch x = 1 {}", mensaje="va una expresión")

    def test_type_switch(self):
        for texto in ("switch v := x.(type) {\ncase int, string:\ncase nil:\ndefault:\n}",
                      "switch x.(type) {\ncase []int:\ncase map[string]int:\ncase func():\ncase *T:\n}",
                      "switch y := f(); v := y.(type) {}"):
            with self.subTest(texto=texto):
                self.assertEqual(arbol_main(texto)[0].tipo, "TypeSwitchStmt")

    def test_select(self):
        self.acepta("select {}", "select {\ncase v := <-ch:\n_ = v\ncase ch <- 1:\ncase <-ch:\ndefault:\n}",
                    "select {\ncase v, ok := <-ch:\n_, _ = v, ok\n}", "select {\ncase x = <-ch:\n}")
        self.rechaza("select {\ncase x:\n}", "select {\ncase x := f():\n}", mensaje="envía")

    def test_select_recepcion_entre_parentesis_y_cantidad(self):
        self.acepta("select {\ncase (<-ch):\ncase v := (<-ch):\n_ = v\n}")
        self.rechaza("select {\ncase a, b, c := <-ch:\n}", "select {\ncase a, b, c = <-ch:\n}",
                     mensaje="envía")

    def test_cuatro_formas_de_for(self):
        cuerpo = ("for x < 3 { x++ }\nfor { break }\nfor i := 0; i < 3; i++ { continue }\n"
                  "for i := 3; i > 0; i-- { }\nfor i, v := range xs { fmt.Println(i, v) }")
        self.acepta(cuerpo)

    def test_for_clasico_partes_opcionales_rbva(self):
        # Las 8 combinaciones de inicio, condición y paso presentes o no.
        for inicio in ("", "i := 0"):
            for cond in ("", "i < 3"):
                for paso in ("", "i++"):
                    texto = f"for {inicio}; {cond}; {paso} {{ break }}"
                    with self.subTest(texto=texto):
                        n = arbol_main(texto)[0]
                        self.assertEqual(n.dato, "clásico")
                        vacios = [h.tipo == "Empty" for h in n.hijos[:3]]
                        self.assertEqual(vacios, [not inicio, not cond, not paso])

    def test_for_clasico_mal_formado(self):
        self.rechaza("for i := 0; i < 3 {}", "for ;;; {}", "for i := 0 i < 3; i++ {}")
        self.rechaza("for i := 0; i < 3; j := 1 {}", mensaje="no puede declarar")

    def test_for_range_variables_rbva(self):
        # 0, 1 y 2 variables son válidas; 3 es el primer valor inválido.
        for texto, clave, valor in (("for range xs {}", "Empty", "Empty"),
                                    ("for i := range xs {}", "Ident", "Empty"),
                                    ("for i, v := range xs {}", "Ident", "Ident")):
            with self.subTest(texto=texto):
                n = arbol_main(texto)[0]
                self.assertEqual((n.dato, n.hijos[0].tipo, n.hijos[1].tipo), ("range", clave, valor))
        self.rechaza("for a, b, c := range xs {}", mensaje="como mucho dos variables")

    def test_for_range_con_asignacion(self):
        n = arbol_main("for k, v = range m {}")[0]
        self.assertEqual(n.dato, "range =")
        self.acepta("for m[k] = range xs {}", "for i := range 10 {}", "for range f() {}",
                    "for _, c := range \"hola\" {}")
        self.rechaza("for m[k] := range xs {}", mensaje="solo van nombres")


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

    def test_falta_la_llave_de_la_cabecera(self):
        # `switch x` + salto de línea es `switch x; {}`, válido en Go: ahí el
        # error es que `x` sola no hace nada, en la misma línea.
        self.assertIn("no hace nada", en_main("switch x\n{\n}")[0].mensaje)
        for cabecera in ("if x > 0", "for i < 3"):
            with self.subTest(cabecera=cabecera):
                errs = en_main(f"{cabecera}\n{{\n}}")
                self.assertEqual(len(errs), 1)
                self.assertIn("falta la '{'", errs[0].mensaje)
                self.assertEqual(errs[0].linea, 4)

    def test_falta_punto_y_coma_no_desarma_los_bloques(self):
        # Se sigue como si estuviera el ';': no hay errores en cascada.
        for cuerpo in ("if true { } x := 1", "for { } x := 1", "{ } x := 1", "x := 1 y := 2 z := 3"):
            with self.subTest(cuerpo=cuerpo):
                errs = en_main(cuerpo)
                self.assertTrue(errs)
                self.assertTrue(all("Faltó ';'" in e.mensaje for e in errs), errs)

    def test_todos_los_errores_tienen_mensaje_y_sugerencia(self):
        for cuerpo in ("x := )", 'fmt.Println("a"\nx := 2', "x := 1 y := 2", "if x {", "x + 1",
                       "a.b := 1", "go f", "x := a.(type)", "for a, b, c := range x {}"):
            for e in en_main(cuerpo):
                self.assertTrue(e.mensaje and e.sugerencia, cuerpo)
                self.assertEqual(e.fase, "syn")

    def test_recupera_y_sigue(self):
        self.assertEqual(len(en_main("x := )\ny := )")), 2)

    def test_errores_ordenados_por_posicion(self):
        errs = en_main("x + 1\ny := )\nz := 3 w := 4")
        self.assertEqual([e.linea for e in errs], sorted(e.linea for e in errs))

    def test_no_se_arrastran_entre_analisis(self):
        errores(ENCABEZADO + "func main() {\n")
        en_main("x := a.(type)")
        self.assertEqual(en_main("x := 1\n_ = x"), [])

    def test_arbol_parcial_con_errores(self):
        ast, errs = analizar_sintactico(ENCABEZADO + "func main() {\nx := )\n}\n")
        self.assertTrue(errs)
        self.assertIsNotNone(ast)
        self.assertIn("Error", {n.tipo for n in recorrer(ast)})


@unittest.skipUnless(shutil.which("gofmt"), "se necesita gofmt para comparar con Go")
class PruebasContraGo(unittest.TestCase):
    """Lo que gofmt -e (el parser oficial) acepta, el sintáctico también.

    gofmt solo revisa la sintaxis: no rechaza lo que el compilador rechaza
    después (`const X` sin valor, una expresión sola, `.(type)` fuera de un
    switch...). Esos casos están en las clases de arriba.
    """

    PROGRAMA = (Path(__file__).resolve().parent / "datos" / "toda_la_sintaxis.go")

    def gofmt_acepta(self, codigo: str) -> bool:
        """True si gofmt -e no encuentra errores en `codigo`."""
        with tempfile.NamedTemporaryFile("w", suffix=".go", delete=False) as f:
            f.write(codigo)
        try:
            return subprocess.run(["gofmt", "-e", f.name], capture_output=True).returncode == 0
        finally:
            Path(f.name).unlink()

    def test_programa_con_toda_la_sintaxis(self):
        codigo = self.PROGRAMA.read_text(encoding="utf-8")
        self.assertTrue(self.gofmt_acepta(codigo))
        self.assertEqual([(e.linea, e.mensaje) for e in errores(codigo)], [])

    def test_mismos_rechazos_que_go(self):
        for cuerpo in ("x := 1 y := 2", "if x {} else x {}", "f(1,,2)", "x := s[1::3]",
                       "for i := 0; i < 3 {}", "if x == T{} {}",
                       "type T struct { a int, b int }", "x := []int{\n1\n}"):
            codigo = f"package main\nfunc main() {{\n{cuerpo}\n}}\n"
            with self.subTest(cuerpo=cuerpo):
                self.assertFalse(self.gofmt_acepta(codigo))
                self.assertTrue(errores(codigo))


class SintaxisRevisadaContraLaBiblioteca(_Casos):
    """Formas que aparecen en la biblioteca estándar de Go y antes se rechazaban."""

    def test_puntero_a_un_tipo_compuesto(self):
        self.acepta("_ = (*[]int)(nil)", "_ = (*[4]byte)(p)", "_ = (*struct{ a int })(nil)",
                    "_ = (*map[string]string)(nil)", "_ = new(*[]int)", "_ = new(**[3]int)",
                    "_ = f[**struct{}]()", "switch x.(type) {\ncase *[]byte:\n}")

    def test_predeclarados_como_nombres(self):
        self.acepta_arriba("func (b *T) string() string { return \"\" }", "type int int32",
                           "type S struct{ bool bool }", "type I interface{ string() string }",
                           "func g(true bool) {}", "var true = false", "type X = C.int")
        self.acepta("w.string(\", \")", "int := 3", "_ = C.int(3)", "int: goto int")

    def test_genericos_sin_nombre(self):
        self.acepta_arriba("func g() (List[int], error) { return nil, nil }", "func g(List[int]) {}",
                           "var f func(List[int])", "type I interface{ M(List[int, string]) }",
                           "func (List[T]) M() {}", "func (l *List[T]) M() {}")

    def test_parametro_con_nombre_y_corchetes(self):
        # Tras el nombre, '[' es un slice o un arreglo si después viene un tipo.
        decl = arbol("package main\nfunc f(a []int, b [N]int) {}\nfunc g(Lista[int], Par[K, V]) {}\n")
        self.assertEqual([(p.dato, p.hijos[0].dato) for f in decl.hijos[1:] for p in f.hijos if p.tipo == "Param"],
                         [("a", "[]int"), ("b", "[N]int"), ("", "Lista[int]"), ("", "Par[K, V]")])
        self.rechaza_arriba("func f(a [1, 2]int) {}", mensaje="una sola expresión")

    def test_campo_embebido_generico(self):
        decl = arbol("package main\ntype S struct {\nList[int]\n*Map[K, V] `tag`\nx [2]int\n}\n").hijos[1]
        self.assertEqual([(c.dato, c.hijos[0].dato) for c in decl.hijos],
                         [("List", "List[int]"), ("Map", "*Map[K, V]"), ("x", "[2]int")])

    def test_parametros_de_tipo_ambiguos(self):
        self.acepta_arriba("type T[P *C,] struct{}", "type T[P *C, Q any] struct{}",
                           "type T[P *C | D, Q any] struct{}", "type T[P []int] struct{}",
                           "type T[S []E, E any] struct{}", "type T[K, V any] map[K]V")
        arreglo = arbol("package main\ntype A [N * M]int\n").hijos[1]
        self.assertEqual(arreglo.hijos[0].dato, "[…]int")
        restriccion = arbol("package main\ntype T[P *C, Q any] struct{}\n").hijos[1].hijos[0]
        self.assertEqual((restriccion.dato, restriccion.hijos[0].dato), ("P", "*C"))

    def test_alias_generico(self):
        alias = arbol("package main\ntype A[P any] = List[P]\n").hijos[1]
        self.assertEqual([h.tipo for h in alias.hijos], ["TypeParam", "Type"])

    def test_conversion_a_canal(self):
        self.acepta("_ = chan struct{}(nil)", "_ = chan int(c)")


class Conformidad(unittest.TestCase):
    """Producciones que la auditoría de conformidad encontró incumplidas; cada caso se comprobó con go build."""

    def comprobar(self, valido: bool, *declaraciones: str):
        """Cada declaración de nivel superior es válida (o no) para el sintáctico."""
        for d in declaraciones:
            with self.subTest(d):
                self.assertEqual(not errores("package p\n" + d + "\n"), valido)

    def test_conversion_a_un_tipo_funcion_con_resultado(self):
        self.comprobar(True, "var f = func() int(nil)", "var f = func(a int) (int, error)(nil)", "var f = (func())(nil)")

    def test_expresion_de_metodo_sobre_un_tipo_literal(self):
        self.comprobar(True, "var f = interface{ M() }.M", "var f = struct{ T }.M")

    def test_primer_parametro_de_tipo_que_empieza_como_expresion(self):
        self.comprobar(True, "type T[P (int),] struct{}", "type T[P *int | ~string] struct{}", "type T[P *struct{}] struct{}",
                       "type T[P *struct{} | ~int | string, Q any] struct{}", "type T[P *int | []int,] struct{}",
                       "type T [N * 2]int", "type T [f(1)]int", "type T[P ([]int)] struct{}", "type T[P (func())] = []P",
                       "type T[P *([]int)] struct{}", "type T[P ([]int) | string] struct{}", "type T [P (C)]int")
        self.assertIn("TypeParam", tipos_en("package p\ntype T[P ([]int)] struct{}\n"))
        self.assertNotIn("TypeParam", tipos_en("package p\ntype T [P (C)]int\n"))
        self.comprobar(False, "type T[3] = int", "type T[P (C)] = int")
        self.comprobar(False, "type T[2 | ~string] struct{}", "type T[a.b *struct{}] struct{}")

    def test_parametros_que_no_son_nombres(self):
        self.comprobar(True, "func f(x, y int) {}", "func f((int), (string)) {}")
        self.comprobar(False, "func f((x), y int) {}", "type T[P(1), Q any] struct{}", "type F func() (...int)",
                       "func f() (a int, b ...int) {}")

    def test_longitud_de_arreglo_sin_coma(self):
        self.comprobar(True, "func f(a [3]int, b G[int,]) {}")
        self.comprobar(False, "func f(a [3,]int) {}", "type T struct { a [3,]int }")

    def test_separador_antes_de_una_clausula(self):
        for forma in ("switch x {{ case 1: {0} case 2: }}", "select {{ case <-c: {0} default: }}",
                      "switch x.(type) {{ case int: {0} default: }}"):
            self.comprobar(True, *("func f() { " + forma.format(s) + " }" for s in ("", "g();", "return;", "{ };")))
            self.comprobar(False, *("func f() { " + forma.format(s) + " }" for s in ("g()", "return", "{ }")))


class Tablas(unittest.TestCase):
    def test_sin_conflictos_ni_avisos(self):
        # La gramática no debe tener conflictos sin resolver (ver el encabezado).
        import io
        from contextlib import redirect_stderr
        from analizador import sintactico
        sintactico._parser.cache_clear()
        salida = io.StringIO()
        with redirect_stderr(salida):
            sintactico._parser()
        self.assertNotIn("conflict", salida.getvalue())

    def test_no_escribe_tablas_en_el_repo(self):
        en_main("x := 1")
        carpeta = Path(__file__).resolve().parent.parent / "analizador"
        self.assertFalse((carpeta / "parsetab.py").exists())
        self.assertFalse((carpeta / "parser.out").exists())


if __name__ == "__main__":
    unittest.main()
