"""Módulo 5: expresiones y precedencia."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="expresiones",
    titulo="Expresiones y precedencia",
    explicacion=(
        "Una **expresión** calcula un valor. Cuando mezcla operadores, la precedencia decide cuáles se agrupan primero: "
        "`*`, `/` y `%`; después `+` y `-`; luego las comparaciones, `&&` y, al final, `||`. Los paréntesis cambian ese orden.",
        "Cada operador acepta ciertos tipos. `+` suma números o une cadenas, pero no las mezcla; `%` solo trabaja con enteros; "
        "`&&` y `||` piden `bool` a cada lado.",
        "`x++` y `x = 5` no son expresiones, sino instrucciones: no dan un valor que se pueda guardar. Al revés, una expresión sola, como `1 + 2`, "
        "no es una instrucción.",
    ),
    ejemplo='''package main

import "fmt"

func main() {
	a := 2 + 3*4
	b := (2 + 3) * 4
	fmt.Println(a, b, a < b && b%2 == 0)
}
''',
    nota="Se imprime `14 20 true`. Ábrelo en Análisis libre y mira el árbol: en el primer caso, `3*4` queda debajo de la suma.",
    secciones=("Pointer_types", "Operands", "Operators", "Arithmetic_operators", "Integer_operators", "String_concatenation",
               "Comparison_operators", "Logical_operators", "Address_operators", "Expression_statements", "IncDec_statements",
               "Assignment_statements", "Min_and_max"),
    retos=(
        Reto(
            id="expresiones-rango", tipo="corrige", titulo="Entre dos edades",
            enunciado="`esAdolescente` debe devolver `true` de los 13 a los 19 años, ambos incluidos. La condición se escribió como se dice en voz alta, y Go no la entiende.",
            caso="logical-operators-1",
            inicial='''package main

import "fmt"

func esAdolescente(edad int) bool {
	return edad >= 13 && 19
}

func main() {
	fmt.Println(esAdolescente(15), esAdolescente(30))
}
''',
            solucion='''package main

import "fmt"

func esAdolescente(edad int) bool {
	return edad >= 13 && edad <= 19
}

func main() {
	fmt.Println(esAdolescente(15), esAdolescente(30))
}
''',
            pide=(pide("", "func esAdolescente(edad int) bool {"),
                  pide("esAdolescente", "edad >= 13", "edad > 12", "13 <= edad", "12 < edad", texto="la comparación de `edad` con el mínimo, 13"),
                  pide("esAdolescente", "edad <= 19", "edad < 20", "19 >= edad", "20 > edad", texto="la comparación de `edad` con el máximo, 19"),
                  pide("esAdolescente", "&&"),
                  pide("main", "fmt.Println(esAdolescente(15), esAdolescente(30)) ;")),
            pistas=("Mira qué tipo tiene lo que está a cada lado de `&&`.",
                    "`19` es un número, no una condición. Hay que comparar `edad` dos veces.",
                    "Después de `&&` escribe `edad <= 19`."),
        ),
        Reto(
            id="expresiones-etiqueta", tipo="corrige", titulo="Un texto más un número",
            enunciado="La etiqueta debe unir el texto «Precio: » con el valor de la variable `precio`. Puedes importar otro paquete si lo necesitas.",
            caso="string-concatenation-1",
            inicial='''package main

import "fmt"

func main() {
	precio := 25
	etiqueta := "Precio: " + precio
	fmt.Println(etiqueta)
}
''',
            solucion='''package main

import "fmt"

func main() {
	precio := 25
	etiqueta := fmt.Sprint("Precio: ", precio)
	fmt.Println(etiqueta)
}
''',
            pide=(pide("main", "precio := 25 ;"), pide("main", "etiqueta :="),
                  pide("main", '"Precio: "', '"Precio:"', '"Precio: %d"', '"Precio: %v"', texto="el texto «Precio: »"),
                  pide("main", ", precio)", "(precio)", texto="el valor de `precio` convertido en texto"),
                  pide("main", "fmt.Println(etiqueta) ;")),
            pistas=("`+` une dos cadenas o suma dos números, pero aquí hay uno de cada tipo.",
                    "Hay que convertir el número en texto. `fmt.Sprint` y `strconv.Itoa` sirven para eso.",
                    "Una forma es `etiqueta := fmt.Sprint(\"Precio: \", precio)`."),
        ),
        Reto(
            id="expresiones-cero", tipo="provoca", titulo="Dividir entre nada",
            enunciado="El compilador conoce el valor de las constantes. Cambia una para que descubra, sin ejecutar nada, que esta división es imposible.",
            caso="integer-operators-1",
            inicial='''package main

import "fmt"

const personas = 3

func main() {
	total := 90
	fmt.Println("Cada persona paga", total / personas)
}
''',
            solucion='''package main

import "fmt"

const personas = 0

func main() {
	total := 90
	fmt.Println("Cada persona paga", total / personas)
}
''',
            pide=(pide("", "const personas ="), pide("main", "total := 90 ;"),
                  pide("main", 'fmt.Println("Cada persona paga", total / personas) ;')),
            pistas=("No hace falta tocar `main`.",
                    "Con una variable, este error aparecería al ejecutar. Con una constante se ve antes.",
                    "Escribe `const personas = 0`."),
        ),
    ),
)
