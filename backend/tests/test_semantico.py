"""El semántico: las seis reglas de la Tabla 11, las validaciones agregadas
después de la sustentación, las reglas de toda la especificación (una por
tema), los tipos de los literales y la tabla de símbolos.
"""

import unittest

import servicio
from analizador.semantico import tipo_literal

ENCABEZADO = 'package main\n\nimport "fmt"\n\n'


def errores_sem(cuerpo: str) -> list[str]:
    """Analiza `cuerpo` (sin package ni import) y devuelve los mensajes semánticos.

    Falla si el léxico o el sintáctico no terminan bien: el caso estaría mal escrito.
    """
    r = servicio.analizar(ENCABEZADO + cuerpo, "main.go", escribir_logs=False)
    for fase in ("lex", "syn"):
        assert r["fases"][fase]["estado"] == "ok", r["fases"][fase]["errores"]
    return [e["mensaje"] for e in r["fases"]["sem"]["errores"]]


class _ConReglas(unittest.TestCase):
    def assertRegla(self, cuerpo: str, regla: str):
        """Exige que `cuerpo` produzca al menos un error de `regla`."""
        mensajes = errores_sem(cuerpo)
        self.assertTrue(any(m.startswith(f"[{regla}]") for m in mensajes), mensajes)

    def assertSinErrores(self, cuerpo: str):
        """Exige que `cuerpo` pase el semántico sin errores."""
        self.assertEqual(errores_sem(cuerpo), [])


def en_main(cuerpo: str) -> str:
    """`cuerpo` dentro de `func main`."""
    return "func main() {\n" + cuerpo + "\n}"


class PruebasTabla11(_ConReglas):
    """Un caso que viola y uno que respeta cada regla de la Tabla 11."""

    def test_identificador_sin_declarar(self):
        self.assertRegla(en_main("fmt.Println(y)"), "Identificadores")

    def test_identificador_fuera_de_su_ambito(self):
        self.assertRegla(en_main("if true {\n\tz := 1\n\tfmt.Println(z)\n}\nfmt.Println(z)"),
                         "Identificadores")
        self.assertRegla(en_main("for i := 0; i < 2; i++ {\n}\nfmt.Println(i)"), "Identificadores")

    def test_identificador_de_un_ambito_externo(self):
        self.assertSinErrores("var g = 1\n\n" + en_main("if true {\n\tfmt.Println(g)\n}"))

    def test_asignacion_de_tipo(self):
        self.assertRegla(en_main('var x int = "a"\nfmt.Println(x)'), "Asignación de tipo")
        self.assertRegla(en_main('x := 1\nx = "a"\nfmt.Println(x)'), "Asignación de tipo")
        self.assertSinErrores(en_main('var x string = "a"\nx = "b"\nfmt.Println(x)'))

    def test_retorno_de_tipo_distinto(self):
        self.assertRegla('func f() int { return "a" }\n' + en_main("fmt.Println(f())"),
                         "Retorno de funciones")

    def test_retorno_con_cantidad_distinta(self):
        # RBVA sobre la cantidad de valores: 0, 1 (de menos) y 2 (exacto) para una firma de 2.
        for valores in ("", "1"):
            self.assertRegla(f"func f() (int, int) {{ return {valores} }}\n" + en_main("fmt.Println(f())"),
                             "Retorno de funciones")
        self.assertSinErrores("func f() (int, int) { return 1, 2 }\n" + en_main("fmt.Println(f())"))

    def test_return_con_valor_en_funcion_sin_retorno(self):
        self.assertRegla("func f() { return 1 }\n" + en_main("f()\nfmt.Println()"),
                         "Retorno de funciones")

    def test_operaciones_invalidas(self):
        for expr in ('"a" - 1', "true + false", "1.5 % 2.0", "1 && 2", '1 == "a"', '"a" < 1'):
            self.assertRegla(en_main(f"fmt.Println({expr})"), "Operaciones permitidas")

    def test_operaciones_validas(self):
        for expr in ('"a" + "b"', "7 % 2", "1 + 2.5", "true && !false", '"a" < "b"', "1.5 <= 2"):
            with self.subTest(expr=expr):
                self.assertSinErrores(en_main(f"fmt.Println({expr})"))

    def test_case_de_otro_tipo(self):
        self.assertRegla(en_main('x := 1\nswitch x {\ncase "a":\n\tx = 2\n}\nfmt.Println(x)'),
                         "Operaciones permitidas")

    def test_condiciones_que_no_son_bool(self):
        self.assertRegla(en_main("if 1 {\n}\nfmt.Println()"), "Estructuras de control")
        self.assertRegla(en_main('for "a" {\n}\nfmt.Println()'), "Estructuras de control")
        self.assertRegla(en_main("for i := 0; i; i++ {\n}\nfmt.Println()"), "Estructuras de control")

    def test_conversion_implicita(self):
        self.assertRegla(en_main("var i int = 1.5\nfmt.Println(i)"), "Conversión")
        self.assertSinErrores(en_main("var f float64 = 1\nfmt.Println(f)"))


class PruebasTiposDerivados(_ConReglas):
    """El tipo que el semántico deduce de índices, range y llamadas."""

    def test_indice_de_un_map(self):
        self.assertRegla(en_main('m := map[string]int{"a": 1}\nvar s string = m["a"]\nfmt.Println(s)'),
                         "Asignación de tipo")

    def test_range_sobre_map_y_slice(self):
        # map[K]V da (K, V); un slice da (int, elemento).
        self.assertRegla(en_main('m := map[string]int{"a": 1}\nfor k, v := range m {\n'
                                 '\tvar s string = v\n\tfmt.Println(k, s)\n}'), "Asignación de tipo")
        self.assertRegla(en_main("xs := []float64{1}\nfor i, v := range xs {\n"
                                 "\tvar s string = i\n\tfmt.Println(v, s)\n}"), "Asignación de tipo")

    def test_range_con_identificador_vacio(self):
        self.assertSinErrores(en_main("xs := []int{1}\nfor _, v := range xs {\n\tfmt.Println(v)\n}"))

    def test_entero_en_slice_de_float64(self):
        self.assertSinErrores(en_main("xs := []float64{1, 2.5}\nfmt.Println(xs)"))

    def test_funcion_sin_retorno_en_una_operacion(self):
        self.assertRegla("func f() {}\n\n" + en_main("fmt.Println(f() + 1)"), "Operaciones permitidas")

    def test_llamada_a_funcion_sin_declarar(self):
        self.assertRegla(en_main("fmt.Println(g(1))"), "Identificadores")

    def test_structs_y_metodos_sin_errores_falsos(self):
        self.assertSinErrores('type P struct {\n\tn string\n}\n\nfunc (p P) Nombre() string { return p.n }\n\n'
                              + en_main('var q P = P{n: "x"}\nfmt.Println(q.n, q.Nombre())'))

    def test_incrementar_una_constante(self):
        self.assertRegla("const N = 1\n\n" + en_main("N++\nfmt.Println(N)"), "Constantes")


class PruebasTipoLiteral(unittest.TestCase):
    """Particiones del lexema: cadenas, bool, enteros por base y flotantes decimal/hex."""

    def test_particiones(self):
        casos = {
            '"a"': "string", "`a`": "string", "true": "bool", "false": "bool",
            "0": "int", "42": "int", "0b1": "int", "0o7": "int", "0x1F": "int",
            "0x1e": "int",  # la e es un dígito hexadecimal, no un exponente
            "0x1E3": "int",
            "1.5": "float64", ".5": "float64", "1.": "float64", "1e3": "float64",
            "1E-3": "float64", "0x1p-2": "float64", "0X1P2": "float64",
        }
        for lexema, tipo in casos.items():
            self.assertEqual(tipo_literal(lexema), tipo, lexema)


class PruebasTablaDeSimbolos(unittest.TestCase):
    def test_categorias_ambitos_y_usos(self):
        codigo = (ENCABEZADO + "const N = 2\n\nfunc f(a int) int {\n\tb := a\n\treturn b\n}\n\n"
                  "func main() { fmt.Println(f(N)) }\n")
        r = servicio.analizar(codigo, "main.go", escribir_logs=False)
        tabla = {s["nombre"]: (s["categoria"], s["ambito"], s["tipo"], s["usos"]) for s in r["simbolos"]}
        self.assertEqual(tabla, {
            "fmt": ("Paquete", "global", "paquete", 1),
            "N": ("Constante", "global", "int", 1),
            "f": ("Función", "global", "func(int) int", 1),
            "a": ("Parámetro", "f", "int", 1),
            "b": ("Variable", "f", "int", 1),
            "main": ("Función", "global", "func()", 0),
        })

    def test_sin_declarar_queda_marcado(self):
        r = servicio.analizar(ENCABEZADO + en_main("fmt.Println(y)"), "main.go", escribir_logs=False)
        y = next(s for s in r["simbolos"] if s["nombre"] == "y")
        self.assertEqual((y["categoria"], y["error"]), ("Sin declarar", True))

    def test_errores_con_posicion(self):
        r = servicio.analizar(ENCABEZADO + en_main("\tfmt.Println(y)"), "main.go", escribir_logs=False)
        e = r["fases"]["sem"]["errores"][0]
        self.assertEqual((e["linea"], e["columna"]), (6, 14))
        self.assertTrue(e["sugerencia"])


class PruebasAntesLimitaciones(_ConReglas):
    """Lo que la versión de la sustentación no detectaba y ahora sí."""

    def test_not_sobre_un_numero(self):
        self.assertRegla(en_main("fmt.Println(!1)"), "Operaciones permitidas")

    def test_redeclarar_con_dos_puntos_igual(self):
        self.assertRegla(en_main("x := 1\nx := 2\nfmt.Println(x)"), "Declaración corta")

    def test_elementos_de_slice_y_map(self):
        self.assertRegla(en_main('s := []int{1, "b"}\nfmt.Println(s)'), "Asignación de tipo")

    def test_negativo_de_un_string(self):
        self.assertRegla(en_main('fmt.Println(-"a")'), "Operaciones permitidas")

    def test_guardar_el_resultado_de_una_funcion_sin_retorno(self):
        self.assertRegla("func f() {}\n\n" + en_main("x := f()\nfmt.Println(x)"), "Asignación de tipo")

    def test_constante_flotante_exacta_en_int(self):
        # Go acepta 1e3 en un int porque el valor es entero.
        self.assertSinErrores(en_main("var i int = 1e3\nfmt.Println(i)"))


class PruebasValidacionesNuevas(_ConReglas):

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


class PruebasGramaticaCompleta(_ConReglas):
    """Formas de toda la gramática: no dan errores falsos y las reglas de la Tabla 11 siguen disparando."""

    def test_formas_nuevas_sin_errores_falsos(self):
        casos = {
            "declaración múltiple": "a, b := 1, 2\nfmt.Println(a, b)",
            "redeclarar con :=": "a, b := 1, 2\na, c := 3, 4\nfmt.Println(a, b, c)",
            "var agrupado": "var (\n\ta int\n\tb = 2\n)\nfmt.Println(a, b)",
            "const con iota": "const (\n\tA = iota\n\tB\n)\nfmt.Println(A, B)",
            "asignación múltiple": "a, b := 1, 2\na, b = b, a\nfmt.Println(a, b)",
            "asignar a un índice": 'm := map[string]int{}\nm["a"] = 1\nm["a"]++\nfmt.Println(m)',
            "función literal": "f := func(x int) int { return x * 2 }\nfmt.Println(f(2))",
            "if con inicio": "if x := 2; x > 1 {\n\tfmt.Println(x)\n}",
            "switch con inicio": "switch x := 2; x {\ncase 1, 2:\n\tfmt.Println(x)\n}",
            "switch sin expresión": "x := 1\nswitch {\ncase x > 0:\n\tfmt.Println(x)\n}",
            "type switch": "var i interface{} = 1\nswitch v := i.(type) {\ncase int:\n\tfmt.Println(v)\n}",
            "for range con una variable": "for i := range []int{1} {\n\tfmt.Println(i)\n}",
            "for range sobre un int": "for i := range 3 {\n\tfmt.Println(i + 1)\n}",
            "for range sin variables": "for range 3 {\n\tfmt.Println(1)\n}",
            "for sin partes": "for ;; {\n\tbreak\n}\nfmt.Println()",
            "integradas y nil": "s := make([]int, 0)\ns = append(s, 1)\nfmt.Println(len(s), s != nil)",
            "conversión explícita": "x := 3\nfmt.Println(float64(x) / 2.0)",
            "canales y select": "ch := make(chan int, 1)\nch <- 1\nselect {\ncase v := <-ch:\n\tfmt.Println(v)\ndefault:\n}",
            "goroutine y defer": "defer fmt.Println(1)\ngo func() {}()",
            "etiquetas": "Fuera:\nfor {\n\tbreak Fuera\n}\nfmt.Println()",
            "punteros": "x := 1\np := &x\n*p = 2\nfmt.Println(*p)",
            "rebanado": "s := []int{1, 2, 3}\nfmt.Println(s[1:], s[:2:3])",
            "runas e int64": "var r rune = 'a'\nvar n int64 = 3\nfmt.Println(r, n)",
        }
        for nombre, cuerpo in casos.items():
            with self.subTest(nombre):
                self.assertSinErrores(en_main(cuerpo))

    def test_declaraciones_de_nivel_superior(self):
        self.assertSinErrores(
            "type Edad int\n\ntype Pila[T any] struct{ items []T }\n\n"
            "func (p *Pila[T]) Push(v T) { p.items = append(p.items, v) }\n\n"
            "func Suma[T ~int | ~float64](xs ...T) (total T) {\n\tfor _, x := range xs {\n"
            "\t\ttotal += x\n\t}\n\treturn\n}\n\n"
            "func dividir(a, b float64) (float64, error) { return a / b, nil }\n\n"
            + en_main("q, err := dividir(1, 2)\nfmt.Println(q, err, Edad(3), Suma(1, 2))"))

    def test_import_con_alias_y_punto(self):
        r = servicio.analizar('package main\n\nimport (\n\tf "fmt"\n\t. "math"\n)\n\n'
                              "func main() {\n\tf.Println(Sqrt(2))\n}", "main.go", escribir_logs=False)
        self.assertEqual(r["fases"]["sem"]["errores"], [])

    def test_las_reglas_siguen_en_las_formas_nuevas(self):
        self.assertRegla(en_main("a, b := 1, 2\nfmt.Println(a, b, c)"), "Identificadores")
        self.assertRegla(en_main('if x := "a"; x {\n\tfmt.Println(x)\n}'), "Estructuras de control")
        self.assertRegla(en_main('switch x := 1; x {\ncase 1, "b":\n\tfmt.Println(x)\n}'),
                         "Operaciones permitidas")
        self.assertRegla(en_main('f := func() int { return "a" }\nfmt.Println(f)'), "Retorno de funciones")
        self.assertRegla(en_main("a, b := 1, 2\nfmt.Println(a)"), "Declaraciones sin usar")
        self.assertRegla("const N int = \"a\"\n\n" + en_main("fmt.Println(N)"), "Asignación de tipo")

    def test_operadores_de_bits_solo_con_enteros(self):
        self.assertSinErrores(en_main("x := 6\nfmt.Println(x | 1, x & 2, x ^ 3, x &^ 4, x << 1, x >> 1)"))
        self.assertRegla(en_main("x := 1.5\nfmt.Println(x << 1)"), "Operaciones permitidas")
        self.assertRegla(en_main('fmt.Println(true | false)'), "Operaciones permitidas")

    def test_int64_e_int_son_tipos_distintos(self):
        self.assertSinErrores(en_main("var a int64 = 1\nb := 2\nfmt.Println(a, b)"))
        self.assertRegla(en_main("var a int64 = 1\nb := 2\nfmt.Println(a + b)"), "Conversión")

    def test_retorno_sin_valores_con_resultados_con_nombre(self):
        self.assertSinErrores("func f() (n int) {\n\tn = 1\n\treturn\n}\n\n" + en_main("fmt.Println(f())"))
        self.assertRegla("func f() int {\n\treturn\n}\n\n" + en_main("fmt.Println(f())"),
                         "Retorno de funciones")


class PruebasEspecificacion(_ConReglas):
    """Una regla por tema de la especificación de Go: un caso que la viola y, si aplica, uno válido."""

    def test_redeclaracion(self):
        self.assertRegla(en_main("x := 1\nvar x = 2\nfmt.Println(x)"), "Redeclaración")
        self.assertRegla("func f(a int, a string) {}\n\n" + en_main("f(1, \"\")\nfmt.Println()"), "Redeclaración")
        self.assertRegla("func f() {}\nfunc f() {}\n\n" + en_main("fmt.Println()"), "Redeclaración")

    def test_sombra_en_un_bloque_interno_es_valida(self):
        self.assertSinErrores(en_main("x := 1\nif true {\n\tx := 2\n\tfmt.Println(x)\n}\nfmt.Println(x)"))

    def test_declaracion_corta(self):
        self.assertRegla(en_main("a, a := 1, 2\nfmt.Println(a)"), "Declaración corta")
        self.assertSinErrores(en_main("a := 1\na, b := 2, 3\nfmt.Println(a, b)"))

    def test_asignaciones(self):
        self.assertRegla(en_main("a, b := 1\nfmt.Println(a, b)"), "Asignaciones")
        self.assertRegla(en_main('s := "ab"\ns[0] = 120\nfmt.Println(s)'), "Asignaciones")
        self.assertRegla("func f() (int, int) { return 1, 2 }\n\n" + en_main("x := f()\nfmt.Println(x)"),
                         "Asignaciones")

    def test_sentencias_terminantes(self):
        self.assertRegla("func f(x int) int {\n\tif x > 0 {\n\t\treturn 1\n\t}\n}\n\n"
                         + en_main("fmt.Println(f(1))"), "Sentencias terminantes")
        self.assertSinErrores("func f(x int) int {\n\tif x > 0 {\n\t\treturn 1\n\t} else {\n\t\treturn 2\n\t}\n}\n\n"
                              "func g() int {\n\tfor {\n\t}\n}\n\n"
                              "func h(x int) int {\n\tswitch {\n\tcase x > 0:\n\t\treturn 1\n\tdefault:\n\t\tpanic(x)\n\t}\n}\n\n"
                              + en_main("fmt.Println(f(1), g(), h(1))"))

    def test_return_que_falta_se_senala_en_la_llave(self):
        r = servicio.analizar(ENCABEZADO + "func f() int {\n\tfmt.Println()\n}\n\n" + en_main("f()"),
                              "main.go", escribir_logs=False)
        e = r["fases"]["sem"]["errores"][0]
        self.assertEqual((e["linea"], e["columna"]), (7, 1))

    def test_etiquetas(self):
        self.assertRegla(en_main("goto Fin\nfmt.Println()"), "Etiquetas")
        self.assertRegla(en_main("Fin:\nfmt.Println()"), "Etiquetas")
        self.assertRegla(en_main("for {\n\tcontinue Fuera\n}"), "Etiquetas")
        self.assertRegla(en_main("goto L\nx := 1\nL:\nfmt.Println(x)"), "Etiquetas")

    def test_break_y_continue_fuera_de_lugar(self):
        self.assertRegla(en_main("break\nfmt.Println()"), "Estructuras de control")
        self.assertRegla(en_main("switch {\ndefault:\n\tcontinue\n}\nfmt.Println()"), "Estructuras de control")

    def test_identificador_vacio(self):
        self.assertRegla(en_main("x := _\nfmt.Println(x)"), "Identificador vacío")
        self.assertSinErrores(en_main("_, b := 1, 2\n_ = b\nfmt.Println()"))

    def test_funciones_main_e_init(self):
        mensajes = errores_sem("func inicio() {\n\tfmt.Println()\n}")
        self.assertTrue(any(m.startswith("[Funciones main e init]") for m in mensajes), mensajes)
        self.assertRegla("func main() int {\n\tfmt.Println()\n\treturn 0\n}", "Funciones main e init")
        self.assertRegla("func init(x int) {}\n\n" + en_main("fmt.Println()"), "Funciones main e init")

    def test_representacion_de_constantes(self):
        self.assertRegla(en_main("var b byte = 300\nfmt.Println(b)"), "Representación de constantes")
        self.assertRegla(en_main("var x int8 = 127 + 1\nfmt.Println(x)"), "Representación de constantes")
        self.assertRegla(en_main("x := 1 / 0\nfmt.Println(x)"), "Operaciones permitidas")

    def test_declaraciones_de_tipo(self):
        self.assertRegla("type P struct {\n\ta int\n\ta string\n}\n\n" + en_main("fmt.Println(P{})"),
                         "Declaraciones de tipo")
        self.assertRegla("type Nodo struct {\n\tsig Nodo\n}\n\n" + en_main("fmt.Println(Nodo{})"),
                         "Declaraciones de tipo")
        self.assertRegla(en_main("var m map[[]int]string\nfmt.Println(m)"), "Declaraciones de tipo")
        self.assertSinErrores("type Nodo struct {\n\tsig *Nodo\n}\n\n" + en_main("fmt.Println(Nodo{})"))

    def test_metodos(self):
        self.assertRegla("func (i int) Doble() int { return i * 2 }\n\n" + en_main("fmt.Println()"), "Métodos")
        self.assertRegla("type T struct{}\n\nfunc (T) M() {}\nfunc (*T) M() {}\n\n" + en_main("fmt.Println()"),
                         "Métodos")
        self.assertSinErrores("type C struct{ n int }\n\nfunc (c *C) Inc() { c.n++ }\n\n"
                              + en_main("var c C\nc.Inc()\nfmt.Println(c.n)"))

    def test_selectores(self):
        self.assertRegla("type P struct{ Nombre string }\n\n" + en_main("p := P{}\nfmt.Println(p.Edad)"),
                         "Selectores")

    def test_indices(self):
        self.assertRegla(en_main("a := [3]int{}\nfmt.Println(a[5])"), "Índices")
        self.assertRegla(en_main('s := []int{1}\nfmt.Println(s["0"])'), "Índices")
        self.assertRegla(en_main("x := 5\nfmt.Println(x[0])"), "Índices")

    def test_literales_compuestos(self):
        self.assertRegla("type P struct{ X, Y int }\n\n" + en_main("fmt.Println(P{X: 1, Z: 2})"),
                         "Literales compuestos")
        self.assertRegla(en_main('m := map[string]int{"a": 1, "a": 2}\nfmt.Println(m)'), "Literales compuestos")
        self.assertRegla("type P struct{ X, Y int }\n\n" + en_main("fmt.Println(P{1})"), "Literales compuestos")

    def test_funciones_integradas(self):
        self.assertRegla(en_main("fmt.Println(len(5))"), "Funciones integradas")
        self.assertRegla(en_main("s := append(1, 2)\nfmt.Println(s)"), "Funciones integradas")
        self.assertRegla(en_main("m := make(int)\nfmt.Println(m)"), "Funciones integradas")
        self.assertRegla(en_main("s := []int{}\nappend(s, 1)\nfmt.Println(s)"), "Funciones integradas")

    def test_paquetes(self):
        self.assertRegla(en_main('fmt.println("x")'), "Paquetes")
        self.assertRegla(en_main('fmt.Imprimir("x")'), "Paquetes")
        self.assertRegla('import "fmt"\n\n' + en_main("fmt.Println()"), "Paquetes")

    def test_biblioteca_estandar_con_tipos(self):
        self.assertSinErrores('import (\n\t"strconv"\n\t"strings"\n)\n\n' + en_main(
            'n, err := strconv.Atoi("4")\npartes := strings.Split("a,b", ",")\n'
            'fmt.Println(n+1, err != nil, len(partes), strings.ToUpper(partes[0]))'))
        self.assertRegla('import "strconv"\n\n' + en_main('n := strconv.Atoi("4")\nfmt.Println(n)'),
                         "Asignaciones")

    def test_interfaces(self):
        self.assertRegla(en_main("var s fmt.Stringer = 3\nfmt.Println(s)"), "Interfaces")
        self.assertRegla(en_main("x := 1\nfmt.Println(x.(int))"), "Interfaces")
        self.assertSinErrores("type Gato struct{}\n\nfunc (Gato) String() string { return \"miau\" }\n\n"
                              + en_main("var s fmt.Stringer = Gato{}\nif g, ok := s.(Gato); ok {\n"
                                        "\tfmt.Println(g, s)\n}"))

    def test_genericos(self):
        base = "type Numero interface{ ~int | ~float64 }\n\nfunc Max[T Numero](a, b T) T {\n" \
               "\tif a > b {\n\t\treturn a\n\t}\n\treturn b\n}\n\n"
        self.assertSinErrores(base + en_main("fmt.Println(Max(1, 2), Max(1.5, 2))"))
        self.assertRegla(base + en_main('fmt.Println(Max("a", "b"))'), "Genéricos")
        self.assertRegla(base + en_main("var n Numero\nfmt.Println(n)"), "Genéricos")

    def test_canales(self):
        self.assertRegla("func f(c <-chan int) {\n\tc <- 1\n}\n\n" + en_main("fmt.Println()"), "Canales")
        self.assertRegla("func f(c chan<- int) int {\n\treturn <-c\n}\n\n" + en_main("fmt.Println()"),
                         "Canales")
        self.assertRegla(en_main("x := 1\nx <- 2\nfmt.Println(x)"), "Canales")

    def test_inicializacion(self):
        self.assertRegla("var a = b\nvar b = a\n\n" + en_main("fmt.Println(a, b)"), "Inicialización")

    def test_programa_completo_valido(self):
        self.assertSinErrores("""type Figura interface {
	Area() float64
}

type Rect struct{ Ancho, Alto float64 }

func (r Rect) Area() float64 { return r.Ancho * r.Alto }

type Pila[T any] struct{ items []T }

func (p *Pila[T]) Push(v T) { p.items = append(p.items, v) }

func (p *Pila[T]) Pop() (T, bool) {
	var cero T
	if len(p.items) == 0 {
		return cero, false
	}
	v := p.items[len(p.items)-1]
	p.items = p.items[:len(p.items)-1]
	return v, true
}

func main() {
	figuras := []Figura{Rect{2, 3}, Rect{Ancho: 1, Alto: 1}}
	total := 0.0
	for _, f := range figuras {
		total += f.Area()
	}
	var p Pila[string]
	p.Push("a")
	v, ok := p.Pop()
	conteo := map[string]int{}
	for _, c := range "hola" {
		conteo[string(c)]++
	}
	ch := make(chan int, 1)
	go func() { ch <- len(conteo) }()
	fmt.Println(total, v, ok, <-ch)
}""")


class PruebasConformidad(_ConReglas):
    """Reglas de la especificación que la auditoría de conformidad encontró incumplidas; cada caso se comprobó con go build."""

    def acepta(self, *programas: str):
        """Cada programa (declaraciones de nivel superior) pasa sin errores."""
        for cuerpo in programas:
            with self.subTest(cuerpo):
                self.assertSinErrores(cuerpo + "\n" + en_main("fmt.Println()"))

    def rechaza(self, regla: str, *programas: str):
        """Cada programa da un error de `regla`."""
        for cuerpo in programas:
            with self.subTest(cuerpo):
                self.assertRegla(cuerpo + "\n" + en_main("fmt.Println()"), regla)

    def test_ciclos_de_inicializacion_por_funciones(self):
        self.rechaza("Inicialización", "var x = f()\nfunc f() int { return x }",
                     "var x = f()\nfunc f() int { return g() }\nfunc g() int { return x }",
                     "type T int\nfunc (T) m() int { return x }\nvar x = T(0).m()",
                     "var x = T.m\ntype T int\nfunc (T) m() { _ = x }",
                     "var x = func() int { return f() }()\nfunc f() int { return x }")
        self.acepta("func f() int { return g() }\nfunc g() int { return f() }", "var a, b = 1, a",
                    "var x int\nfunc f() int { return x }\nvar y = f()")

    def test_complejos_constantes_con_tipo(self):
        self.acepta("const z = complex(float32(1), float32(2))\nconst r float32 = real(z)\nconst i float32 = imag(z)")
        self.rechaza("Funciones integradas", "func f[P ~complex128](x P) { _ = real(x) }",
                     "func f[P ~float64](x P) { _ = complex(x, 0) }")

    def test_range_sobre_un_entero(self):
        self.acepta("func f(i uint8) { for i = range 3 { _ = i } }", "func f(n int8) { for i := range n { var _ int8 = i } }")
        self.acepta("func f(i any) { for i = range 3 { } }", "func f() { for _ = range 3 { } }")
        self.rechaza("Representación de constantes", "func f(i uint8) { for i = range 256 { _ = i } }",
                     "func f() { for range 'a' << 40 { } }", "func f() { for _ = range 1 << 64 { } }",
                     "func f(i any) { for i = range 1 << 64 { } }",
                     "func f() { for range 1 << 64 { } }")
        self.rechaza("Estructuras de control", "func f() { for range 10.0 { } }",
                     "type B bool\nfunc f() { for range func(yield func() B) { } { } }",
                     "func f(it func(func(...int) bool)) { for range it { } }")

    def test_inferencia_por_restricciones(self):
        self.acepta("func f[T int8](x T) {}\nfunc g() { f(1) }",
                    "func f[S ~[]E, E any](s S) E { return s[0] }\ntype L []int\nvar x int = f(L{1})",
                    "func f[T any](x interface{ m() T }) T { return x.m() }\ntype S struct{}\n"
                    "func (S) m() int { return 0 }\nvar x int = f(S{})",
                    "func f[T any](a, b T) T { return a }\nfunc g(a chan int, b <-chan int) { var _ <-chan int = f(a, b) }",
                    "func ordena[E any](s []E, cmp func(a, b E) int) {}\nfunc c[T any](a, b T) int { return 0 }\n"
                    "func g() { ordena([]int{1}, c) }",
                    "func f[M ~map[K]V, K comparable, V any](M) {}\nfunc g[N map[K]V, K comparable, V any](n N) { f(n) }")
        self.rechaza("Asignación de tipo", "func f[T ~int](x T) {}\nvar g func(string) = f")

    def test_restriccion_de_un_metodo_generico_que_usa_el_receptor(self):
        base = "type G[F any] struct{ f F }\nfunc (G[F]) m[P *F](p P) {}\n"
        self.acepta(base + "func g(i int) { G[int]{}.m(&i); G[int]{}.m[*int](&i) }",
                    base + "func g[A any](x G[A]) { var a A; x.m(&a) }", base + "func (g G[F]) n() { g.m(&g.f) }")
        self.rechaza("Genéricos", base + "var f = G[int]{}.m[*string]")

    def test_campo_embebido_de_tipo_puntero(self):
        self.rechaza("Declaraciones de tipo", "type P *int\ntype T struct{ P }", "type T struct{ P }\ntype P *int")
        self.acepta("type P struct{}\ntype T struct{ *P }", "type P *int\ntype T struct{ p P }")

    def test_fallthrough_en_el_ultimo_case_da_un_solo_error(self):
        self.assertEqual(len(errores_sem(en_main("switch { case true: fallthrough }\nfmt.Println()"))), 1)

    def test_funcion_sin_cuerpo(self):
        self.acepta("func f(x int) int")
        self.rechaza("Llamadas a funciones", "func f[T any](x T)", "func init()")

    def test_usar_antes_de_declarar_da_un_solo_error(self):
        for decl in ("y := 1", "var y = 1", "const y = 1"):
            with self.subTest(decl):
                self.assertEqual(len(errores_sem(en_main(f"fmt.Println(y)\n{decl}\n_ = y"))), 1)
        self.assertEqual(len(errores_sem(en_main("x := x + 1\nfmt.Println(x)"))), 1)

    def test_argumentos_de_tipo_explicitos_no_cambian(self):
        base = "type S []int\nfunc f[A, B any](a A, b B) A { return a }\n"
        self.acepta(base + "func g(x int) { var _ any = f[any](x, 1) }", base + "func g(s S) { var _ S = f[[]int](s, 1) }",
                    base + "func g(s S) { h := f[[]int](s, 1); h = append(h, 1) }")
        self.rechaza("Asignación de tipo", base + "type R []int\nfunc g(s S) { var _ R = f[S](s, 1) }")

    def test_genericos_que_no_terminan_de_desplegarse(self):
        self.rechaza("Selectores", "type G[P any] struct { *G[P] }\nfunc f(g G[int]) { g.nada() }",
                     "type G[P any] struct { *G[*P] }\nfunc f(g G[int]) { g.nada() }")
        self.rechaza("Declaraciones de tipo", "type A[P any] struct { a A[*P] }", "type N[P any] M[P]\ntype M[P any] N[P]",
                     "type B[T any] interface { B[*T] }", "type I interface { I }", "type A = *A")
        self.rechaza("Genéricos", "type F[T any] func(func(F[T]))\nfunc f(F[int]) {}\nfunc g[T any](F[T]) {}\n"
                                  "func h() { g(f) }")
        self.acepta("type a = func(c)\ntype c struct{ a }", "type N[P any] *M[P]\ntype M[P any] *N[P]",
                    "type L[T any] struct { sig *L[T]; v T }")

    def test_metodos_promovidos_con_receptor_puntero(self):
        base = "type A int\nfunc (*A) M() {}\n"
        self.rechaza("Interfaces", base + "type B struct{ A }\nvar _ interface{ M() } = B{}")
        self.acepta(base + "type B struct{ A }\nvar _ interface{ M() } = &B{}",
                    base + "type B struct{ *A }\nvar _ interface{ M() } = B{}")

    def test_clave_de_map_y_comparacion_genericas(self):
        self.rechaza("Declaraciones de tipo", "func f[T any](m map[T]int) {}", "type M map[M]int",
                     "type T struct{ f func() }\nvar m map[T]int")
        self.rechaza("Operaciones permitidas", "func f[T any](a, b T) bool { return a == b }")
        self.acepta("func f[T comparable](m map[T]int) {}", "func f[M ~map[K]V, K comparable, V any](m M) {}",
                    "func f[T comparable](a, b T) bool { return a == b }")

    def test_switch_sobre_una_constante_o_un_parametro_de_tipo(self):
        self.rechaza("Representación de constantes", "func f() { switch 1 << 64 { } }")
        self.rechaza("Estructuras de control", "func f[T any](x, y T) { switch x { case y: } }")
        self.acepta("func f[T comparable](x, y T) { switch x { case y: } }", "func f(s []int) { switch s { case nil: } }")

    def test_case_sobre_una_interfaz(self):
        self.rechaza("Estructuras de control", "func f(x any, s []int) { switch x { case s: } }",
                     "func f(x any) { switch x { case byte(1): case uint8(1): } }",
                     "func f(x any) { switch x { case 'a': case int32(97): } }")
        self.acepta("func f(x any) { switch x { case nil, byte(1), int8(1), 1: } }")

    def test_range_declara_al_menos_una_variable(self):
        self.rechaza("Declaración corta", "func f() { for _ := range 3 { } }", "func f(s []int) { for _, _ := range s { } }")
        self.acepta("func f(s []int) { for _, v := range s { _ = v }; for _, _ = range s { } }")

    def test_string_en_append_y_copy_solo_con_byte(self):
        self.acepta('func f(s []byte) { s = append(s, "abc"...); copy(s, "abc") }',
                    'type L []byte\nfunc f(s L) { s = append(s, "abc"...); copy(s, "abc") }')
        self.rechaza("Funciones integradas", 'type B byte\nfunc f(s []B) { copy(s, "abc") }')
        self.assertNotEqual(errores_sem('type B byte\nfunc f(s []B) { _ = append(s, "abc"...) }\n'
                                        + en_main("fmt.Println()")), [])

    def test_import_con_punto_sin_usar(self):
        for uso, esperados in (("", 1), ("func f() { Println() }", 0), ("type T struct{ Println int }", 1)):
            with self.subTest(uso):
                r = servicio.analizar(f'package main\nimport . "fmt"\n{uso}\nfunc main() {{}}\n', "main.go", escribir_logs=False)
                self.assertEqual(len(r["fases"]["sem"]["errores"]), esperados)

    def test_dos_imports_con_punto_que_chocan(self):
        r = servicio.analizar('package main\nimport . "bytes"\nimport . "strings"\nvar _, _ = NewBuffer, NewReplacer\n'
                              "func main() {}\n", "main.go", escribir_logs=False)
        errores = r["fases"]["sem"]["errores"]
        self.assertEqual([e["linea"] for e in errores], [3])
        self.assertTrue(errores[0]["mensaje"].startswith("[Redeclaración]"))

    def test_nil_repetido_en_type_switch(self):
        self.rechaza("Estructuras de control", "func f(x any) { switch x.(type) { case nil: case nil: } }",
                     "func f(x any) { switch x.(type) { case (nil), int, nil: } }")
        self.acepta("func f(x any) { switch x.(type) { case ((nil)), int: } }")

    def test_panic_redeclarado_no_termina(self):
        self.rechaza("Sentencias terminantes", "func f() int { { panic := func(int) {}; panic(1) } }")
        self.acepta('func f() int { panic("x") }', "func f() int { (panic(0)) }",
                    "func f() int { { panic := 1; _ = panic }; panic(0) }")

    def test_canales_de_un_parametro_de_tipo(self):
        self.acepta("func f[C chan int | <-chan int](c C) int { return <-c }",
                    "func f[C chan int | chan<- int](c C) { c <- 1 }")
        self.rechaza("Canales", "func f[C chan int | <-chan int](c C) { c <- 1 }",
                     "func f[C chan int | chan string](c C) { <-c }")

    def test_terminos_de_una_union(self):
        self.rechaza("Genéricos", "type C interface{ int | ~int }", "type E interface{ m() }\ntype C interface{ int | E }",
                     "func f[A any, B A]() {}", "func f[A any, B interface{ int | A }]() {}", "type C interface{ ~any }",
                     "type C interface{ ~int }\nvar x []C", "type C interface{ ~int }\nvar x = C(1)")
        self.acepta("type C interface{ ~int | ~string }\nfunc f[T C](x T) {}")

    def test_selector_ambiguo_y_campos_de_un_parametro_de_tipo(self):
        self.rechaza("Selectores", "type A struct{ x int }\ntype B struct{ A }\ntype C struct{ A }\n"
                                   "type D struct { B; C }\nvar y = D{}.x",
                     "type S struct{ f int }\nfunc g[P S](p P) { _ = p.f }")

    def test_nil_solo_con_igualdad(self):
        self.rechaza("Operaciones permitidas", "var s []int\nvar b = s < nil")

    def test_receptores_genericos(self):
        self.rechaza("Genéricos", "type T[P any] struct{}\nfunc (t T[[]int]) m() {}")
        self.rechaza("Métodos", "type T[P any] struct{}\ntype A = T[int]\nfunc (A) m() {}")

    def test_campo_promovido_y_su_struct_en_el_mismo_literal(self):
        base = "type C struct{ x, y int }\ntype B struct{ C }\n"
        self.acepta(base + "var b = B{x: 1, y: 2}")
        self.rechaza("Literales compuestos", base + "var b = B{C: C{}, x: 1}")


class PruebasLimitesConstantes(_ConReglas):
    """Constantes enormes, strings como bytes y len constante; el resultado esperado es el del compilador de Go."""

    def assertConst(self, expresion: str, esperado: str, previo: str = ""):
        """Exige que `expresion` sea una constante bool igual a `esperado` ("true" o "false").

        Un map literal con la clave repetida es un error, así que delata el valor de la constante.
        """
        mapa = f"{previo}\nconst c = {expresion}\nvar m = map[bool]int{{c: 1, %s: 2}}\n"
        otro = "false" if esperado == "true" else "true"
        self.assertSinErrores(mapa % otro + en_main("fmt.Println(m)"))
        self.assertNotEqual(errores_sem(mapa % esperado + en_main("fmt.Println(m)")), [], expresion)

    def test_exponentes_enormes(self):
        for literal in ("0x1p400000000", "0x1p-400000000", "1e400000000", "1e-400000000", "0x1p400000000i",
                        "0x1p" + "9" * 5000, "1e" + "9" * 5000, "-1e400000000"):
            with self.subTest(literal[:20]):
                self.assertSinErrores(f"const x = {literal}\n" + en_main("fmt.Println()"))
        # Go los acepta: es un límite del analizador, y se dice en vez de inventar un valor.
        for expresion in ("1e7002 / 1e7001", "1e7000 * 2", "1 / 1e-7000", "1e7001 > 1e7000", "-1e7000 == -1e7000",
                          "1e7000i == 1e7000i", "min(1e7000, 1e7001)", "-(-1e7002) / 1e7001"):
            with self.subTest(expresion):
                mensajes = errores_sem(f"const x = {expresion}\n" + en_main("fmt.Println()"))
                self.assertTrue(mensajes and "límite del analizador" in mensajes[0], mensajes)
        self.assertConst("1e7000 > 1e5000 && -1e7000 < 1e-7000 && 1e-7000 > 0", "true")
        # Decimales y hexadecimales comparten el umbral: el orden entre ellos se conserva.
        self.assertConst("1e5001 < 0x1p18000 && 1e6021 > 0x1p19999 && 1e6020 < 0x1p20001 && 1e5002 / 1e5001 == 10", "true")
        self.assertConst("float64(1e-7000) == 0 && complex128(1e-7000i) == 0", "true")
        self.assertRegla("var x float64 = 0x1p400000000\n" + en_main("fmt.Println(x)"), "Representación de constantes")
        self.assertConst("1e4002 / 1e4001 == 10", "true")

    def test_flotantes_hexadecimales_exactos(self):
        self.assertConst("0x1.8p1 == 3 && 0x.8p0 == 0.5 && 0x10p-4 == 1", "true")

    def test_flotantes_multiplicados_muchas_veces(self):
        for inicial in ("1e5000", "1e-5000", "1.000000001", "1e5000i"):
            with self.subTest(inicial):
                lineas = [f"const c0 = {inicial}"] + [f"const c{i} = c{i - 1} * c{i - 1}" for i in range(1, 60)]
                mensajes = errores_sem("\n".join(lineas) + "\n" + en_main("fmt.Println()"))
                self.assertTrue(mensajes and "límite del analizador" in mensajes[0], mensajes)

    def test_strings_duplicados(self):
        lineas = ['const c0 = "0123456789abcdef"'] + [f"const c{i} = c{i - 1} + c{i - 1}" for i in range(1, 60)]
        self.assertSinErrores("\n".join(lineas[:15]) + "\n" + en_main("fmt.Println(c14)"))
        self.assertRegla("\n".join(lineas) + "\n" + en_main("fmt.Println()"), "Representación de constantes")

    def test_muchos_strings_grandes(self):
        # Cada uno cabe en el límite por string, pero juntos ocuparían más de 500 MB.
        lineas = ['const c0 = "0123456789abcdef"'] + [f"const c{i} = c{i - 1} + c{i - 1}" for i in range(1, 16)]
        grupo = "const (\n\td0 = c15 + \"a\"\n" + "".join(f"\td{i}\n" for i in range(1, 1000)) + ")\n"
        self.assertRegla("\n".join(lineas) + "\n" + grupo + en_main("fmt.Println()"), "Representación de constantes")

    def test_concatenacion_larga_en_una_expresion(self):
        # Los resultados intermedios no se conservan: no cuentan para el límite.
        partes = " +\n\t".join(['"' + "x" * 300 + '"'] * 600)
        self.assertSinErrores(f"const x = {partes}\nvar a [len(x) - 179999]int\n" + en_main("fmt.Println(a[0])"))

    def test_enteros_de_muchas_cifras(self):
        self.assertSinErrores(f"const x = {'9' * 154}\n" + en_main("fmt.Println()"))
        self.assertSinErrores(f"const x = 0.{'9' * 5000}\n" + en_main("fmt.Println(x)"))
        self.assertSinErrores(f"const x = {'9' * 200}i\n" + en_main("fmt.Println()"))
        for literal in ("9" * 200, "9" * 4301, "0x" + "f" * 150, "9" * 10001, "0." + "9" * 12000):
            with self.subTest(len(literal)):
                self.assertRegla(f"const x = {literal}\n" + en_main("fmt.Println()"), "Representación de constantes")
        self.assertEqual(tipo_literal("9" * 10001), "int")

    def test_desplazamiento_enorme_con_tipo(self):
        for expresion in ("uint(1) << 10001", "uint(1) >> 10001", "uint(1) << 1000"):
            with self.subTest(expresion):
                self.assertRegla(f"const x = {expresion}\n" + en_main("fmt.Println()"), "Operaciones permitidas")

    def test_strings_son_bytes(self):
        for expresion in (r'len("\xff") == 1', r'len("\377\u00e9") == 3', r'"\xc3\xa9" == "é"', r'"\xc3" + "\xa9" == "é"',
                          r'"\xe2" + "\x82" + "\xac" == "€"', r'"\xff" > "😀"', r'"\xff" != "ÿ"', r"'\xff' == 255",
                          r'string(rune(0xd800)) == "\uFFFD"', 'len(`é\\n`) == 4'):
            with self.subTest(expresion):
                self.assertConst(expresion, "true")

    def test_mensaje_con_bytes_sueltos(self):
        mensajes = errores_sem(en_main(r'switch "a" {' + '\ncase "\\xff", "\\xff":\n}\nfmt.Println()'))
        self.assertTrue(any(r'"\xff"' in m for m in mensajes), mensajes)
        "".join(mensajes).encode("utf-8")

    def test_len_constante_de_un_arreglo(self):
        previo = "var v = 1\nvar s []int\nvar ch chan int\n\nfunc f() int { return 1 }\n\n"
        for elemento in ("[1]int{int(1)}", "[1]int{int(v)}", '[1]int{len("a")}', "[1]int{min(1, 2)}",
                         "[1]func(){func() { f() }}", "[1]func(){func() { <-ch }}"):
            with self.subTest(elemento):
                self.assertSinErrores(previo + f"const n = len({elemento})\n" + en_main("fmt.Println(n, s)"))
        for elemento in ("[1]int{f()}", "[1]int{int(f())}", "[1]int{len(s)}", "[1]int{<-ch}", "[1]*int{new(int)}",
                         "[1]int{len([1]int{f()})}"):
            with self.subTest(elemento):
                self.assertRegla(previo + f"const n = len({elemento})\n" + en_main("fmt.Println(s)"), "Constantes")

    def test_float32_se_redondea_una_vez(self):
        for expresion in ("float32(0x1.00000100000001p0) == 0x1.000002p0", "float32(0x1.000001p0) == 1",
                          "float32(0x1.8p-149) == 0x1p-148", "float32(0x1.fffffefffp127) == 0x1.fffffep127",
                          "float32(0x1p-150) == 0", "float32(-0x1.00000100000001p0) == -0x1.000002p0"):
            with self.subTest(expresion):
                self.assertConst(expresion, "true")

    def test_constante_en_una_interfaz_cabe_en_su_tipo_por_defecto(self):
        self.assertSinErrores("var x any = 1 << 40\n" + en_main("fmt.Println(x)"))
        for cuerpo in ("var x any = 1 << 100\nfmt.Println(x)", "var x any = 1e400\nfmt.Println(x)",
                       "fmt.Println(1 << 100)", "var x any\nfmt.Println(x == 1<<100)"):
            with self.subTest(cuerpo):
                self.assertRegla(en_main(cuerpo), "Representación de constantes")
        self.assertIn("'int'", errores_sem(en_main("fmt.Println(1 << 100)"))[0])

    def test_constante_desplazada_cabe_en_el_tipo_del_contexto(self):
        previo = "var n uint\nvar y uint8\nvar s []int\n\nfunc f(a uint8) {}\n\n"
        for valor in ("255 << n", "1<<n + 255", "-(1 << n)", "^(1 << n)", "y + 255<<n"):
            with self.subTest(valor):
                self.assertSinErrores(previo + f"var x uint8 = {valor}\n" + en_main("fmt.Println(x)"))
        for valor in ("256 << n", "-1 << n", "1<<n + 256", "-(256 << n)", "y + 256<<n", "(256 << n) << n",
                      "uint8(256 << n)"):
            with self.subTest(valor):
                self.assertRegla(previo + f"var x uint8 = {valor}\n" + en_main("fmt.Println(x)"),
                                 "Representación de constantes")
        # min y max dan un int, no el tipo del contexto.
        self.assertRegla(previo + "var x uint8 = min(255 << n, 1)\n" + en_main("fmt.Println(x)"), "Conversión")
        self.assertSinErrores(previo + "var x int = min(255 << n, 1)\n" + en_main("fmt.Println(x)"))
        for cuerpo in ("fmt.Println(min(1<<70<<n, 1))", "fmt.Println(max(y, 1, 256<<n))", "f(256 << n)", "y += 256 << n", "x := 1 << 70 << n\nfmt.Println(x)", "fmt.Println(1 << 70 << n)",
                       "fmt.Println(s[1<<70<<n])", "s = make([]int, 1<<70<<n)", "fmt.Println(y == 256<<n)",
                       "fmt.Println(1<<70<<n == 1)", "fmt.Println(n << (1 << 64))", "n <<= 1 << 64"):
            with self.subTest(cuerpo):
                self.assertRegla(previo + en_main(cuerpo), "Representación de constantes")


if __name__ == "__main__":
    unittest.main()
