"""El semántico: las seis reglas de la Tabla 11, las validaciones agregadas
después de la sustentación (v0.3.1), los tipos de los literales y la tabla
de símbolos.

`PruebasLimitacionesConocidas` marca con expectedFailure lo que Go rechaza o
acepta y el semántico todavía no: si alguna se corrige, la prueba avisa
(unexpected success) para quitar la marca.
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


class PruebasLimitacionesConocidas(_ConReglas):
    """Diferencias con Go fuera de la Tabla 11 o pendientes (ver semantico.py)."""

    @unittest.expectedFailure
    def test_not_sobre_un_numero(self):
        self.assertRegla(en_main("fmt.Println(!1)"), "Operaciones permitidas")

    @unittest.expectedFailure
    def test_redeclarar_con_dos_puntos_igual(self):
        self.assertRegla(en_main("x := 1\nx := 2\nfmt.Println(x)"), "Identificadores")

    @unittest.expectedFailure
    def test_elementos_de_slice_y_map(self):
        self.assertRegla(en_main('s := []int{1, "b"}\nfmt.Println(s)'), "Asignación de tipo")

    @unittest.expectedFailure
    def test_negativo_de_un_string(self):
        self.assertRegla(en_main('fmt.Println(-"a")'), "Operaciones permitidas")

    @unittest.expectedFailure
    def test_guardar_el_resultado_de_una_funcion_sin_retorno(self):
        self.assertRegla("func f() {}\n\n" + en_main("x := f()\nfmt.Println(x)"), "Asignación de tipo")

    @unittest.expectedFailure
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
    """Formas que el sintáctico acepta desde que sigue toda la especificación.

    El semántico no gana reglas: solo registra los nombres que declaran (sin
    errores falsos de Identificadores ni de variables sin usar) y lo que no
    modela toma el tipo error. Las reglas de la Tabla 11 siguen disparando
    dentro de las formas nuevas.
    """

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

    def test_tipos_fuera_de_la_tabla_9_dan_error_y_no_se_revisan(self):
        # int64 no está en la Tabla 9: mezclarlo con int no da mensajes falsos.
        self.assertSinErrores(en_main("var a int64 = 1\nb := 2\nfmt.Println(a, b)"))

    def test_retorno_sin_valores_con_resultados_con_nombre(self):
        self.assertSinErrores("func f() (n int) {\n\tn = 1\n\treturn\n}\n\n" + en_main("fmt.Println(f())"))
        self.assertRegla("func f() int {\n\treturn\n}\n\n" + en_main("fmt.Println(f())"),
                         "Retorno de funciones")


if __name__ == "__main__":
    unittest.main()
