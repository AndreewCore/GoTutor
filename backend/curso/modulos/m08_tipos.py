"""Módulo 8: tipos, constantes y conversiones."""

from ..modelos import Modulo, Reto, pide

_ENTEROS = ("int", "int16", "int32", "int64", "uint", "uint16", "uint32", "uint64", "rune", "float32", "float64")

MODULO = Modulo(
    id="tipos",
    titulo="Tipos, constantes y conversiones",
    explicacion=(
        "Go no mezcla tipos por su cuenta. Un `int` y un `float64` no se suman hasta que conviertes uno: `float64(n)`.",
        "Cada tipo entero tiene un rango. En un `uint8` caben de 0 a 255 y en un `int8`, de -128 a 127. Si una constante no cabe, es un error al compilar.",
        "Una constante se fija al compilar y no cambia nunca. Si no le pones tipo, se adapta al lugar donde la usas: `const k = 2` sirve con enteros y con decimales.",
    ),
    ejemplo='''package main

import "fmt"

const doble = 2

type Celsius float64

func main() {
	var n int = 5 * doble
	var x float64 = 1.5 * doble
	temperatura := Celsius(21.5)
	fmt.Println(n, x, float64(n)+x, temperatura)
}
''',
    nota="`doble` funciona con los dos tipos porque no tiene uno propio. `n + x`, en cambio, necesita una conversión.",
    secciones=("Types", "Boolean_types", "Numeric_types", "String_types", "Type_identity", "Assignability", "Representability",
               "Constants", "Constant_declarations", "Iota", "Constant_expressions", "Integer_overflow", "Conversions",
               "Conversions_to_and_from_a_string_type", "Conversions_from_slice_to_array_or_array_pointer", "Type_definitions",
               "Alias_declarations", "Complex_numbers"),
    retos=(
        Reto(
            id="tipos-promedio", tipo="corrige", titulo="Un promedio con decimales",
            enunciado="`promedio` recibe enteros y debe devolver el resultado con decimales. Corrige la división en el mismo `return`, sin cambiar la firma.",
            caso="operators-1",
            inicial='''package main

import "fmt"

func promedio(suma int, cantidad int) float64 {
	return float64(suma) / cantidad
}

func main() {
	fmt.Println(promedio(17, 2))
}
''',
            solucion='''package main

import "fmt"

func promedio(suma int, cantidad int) float64 {
	return float64(suma) / float64(cantidad)
}

func main() {
	fmt.Println(promedio(17, 2))
}
''',
            pide=(pide("", "func promedio(suma int, cantidad int) float64 {"),
                  pide("promedio", "return float64(suma) / float64(cantidad) ;", "return (float64(suma) / float64(cantidad)) ;",
                       texto="la división de `suma` entre `cantidad`, sin perder los decimales"),
                  pide("main", "fmt.Println(promedio(17, 2)) ;")),
            pistas=("Los dos lados de `/` tienen que ser del mismo tipo.",
                    "`suma` ya se convierte a `float64`, pero `cantidad` sigue siendo `int`.",
                    "Escribe `float64(suma) / float64(cantidad)`."),
        ),
        Reto(
            id="tipos-desborde", tipo="corrige", titulo="No cabe en un int8",
            enunciado="El sitio tuvo 500 visitas y ese número es correcto. Lo que hay que cambiar es el tipo de la variable.",
            caso="integer-overflow-1",
            inicial='''package main

import "fmt"

func main() {
	var visitas int8 = 500
	fmt.Println("Visitas:", visitas)
}
''',
            solucion='''package main

import "fmt"

func main() {
	var visitas int = 500
	fmt.Println("Visitas:", visitas)
}
''',
            pide=(pide("main", "visitas := 500 ;", "var visitas = 500 ;", *(f"var visitas {t} = 500 ;" for t in _ENTEROS),
                       texto="la variable `visitas` con el valor `500`"),
                  pide("main", 'fmt.Println("Visitas:", visitas) ;')),
            pistas=("¿Cuál es el número más grande que cabe en un `int8`?",
                    "Un `int8` llega hasta 127. Hay tipos enteros más grandes.",
                    "Cambia `int8` por `int`."),
        ),
        Reto(
            id="tipos-constante", tipo="provoca", titulo="Una constante que cambia",
            enunciado="Agrega en `main` una instrucción que intente darle otro valor a `impuesto`.",
            caso="assignment-statements-1",
            inicial='''package main

import "fmt"

const impuesto = 15

func main() {
	fmt.Println("Impuesto:", impuesto)
}
''',
            solucion='''package main

import "fmt"

const impuesto = 15

func main() {
	impuesto = 12
	fmt.Println("Impuesto:", impuesto)
}
''',
            pide=(pide("", "const impuesto = 15 ;"), pide("main", 'fmt.Println("Impuesto:", impuesto) ;')),
            error=pide("main", *(f"impuesto {op}" for op in ("=", "+=", "-=", "*=", "/=", "%=", "&=", "|=", "^=", "&^=", "<<=", ">>=", "++", "--")),
                       texto="la instrucción que cambia `impuesto`"),
            pistas=("Con una variable, esa instrucción sería válida.",
                    "Usa `=`. Con `:=` crearías otra variable, que sí es válido.",
                    "Escribe `impuesto = 12` antes de `fmt.Println`."),
        ),
    ),
)
