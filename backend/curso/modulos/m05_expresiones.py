"""Módulo 5: expresiones y precedencia."""

from ..modelos import Modulo, Reto, pide

_MINIMO = ("edad >= 13", "edad > 12", "13 <= edad", "12 < edad")
_MAXIMO = ("edad <= 19", "edad < 20", "19 >= edad", "20 > edad")
# Las formas de escribir el rango, en los dos órdenes y con o sin paréntesis.
_RANGO = tuple(f"return {forma} ;" for a in _MINIMO for b in _MAXIMO
               for x, y in ((a, b), (b, a)) for izq in (x, f"({x})") for der in (y, f"({y})")
               for forma in (f"{izq} && {der}", f"({izq} && {der})"))
_FORMATOS = tuple(f'etiqueta := fmt.Sprintf("{a}{b}", "Precio: ", precio) ;' for a in ("%s", "%v") for b in ("%d", "%v"))

MODULO = Modulo(
    id="expresiones",
    titulo="Expresiones y precedencia",
    explicacion=(
        "Una **expresión** calcula un valor. Cuando mezcla operadores, la precedencia decide cuáles se agrupan primero. Entre los más comunes: "
        "`*`, `/` y `%`; después `+` y `-`; luego las comparaciones, `&&` y, al final, `||`. Los paréntesis cambian ese orden.",
        "Cada operador acepta ciertos tipos. `+` suma números o une cadenas, pero no las mezcla; `%` solo trabaja con enteros; "
        "`&&` y `||` piden `bool` a cada lado.",
        "`x++` y `x = 5` no son expresiones, sino instrucciones: no dan un valor que se pueda guardar. Al revés, una expresión sola, como `1 + 2`, "
        "no sirve como instrucción. Las llamadas a funciones sí.",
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
                  pide("esAdolescente", *_RANGO, texto="un `return` que compare `edad` con los dos extremos, unidos con `&&`"),
                  pide("main", "fmt.Println(esAdolescente(15), esAdolescente(30)) ;")),
            pistas=("Mira qué tipo tiene lo que está a cada lado de `&&`.",
                    "`19` es un número, no una condición. Hay que comparar `edad` dos veces.",
                    "Después de `&&` escribe `edad <= 19`."),
        ),
        Reto(
            id="expresiones-etiqueta", tipo="corrige", titulo="Un texto más un número",
            enunciado="En esa misma línea, `etiqueta` debe unir el texto «Precio: », con su espacio al final, y el valor de la variable `precio`. Usa `fmt.Sprint`, `fmt.Sprintf` o `strconv.Itoa`, que está en el paquete `strconv`.",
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
            pide=(pide("main", "precio := 25 ;"), pide(
                      "main", 'etiqueta := fmt.Sprint("Precio: ", precio) ;', 'etiqueta := "Precio: " + fmt.Sprint(precio) ;',
                      'etiqueta := "Precio: " + strconv.Itoa(precio) ;', 'etiqueta := fmt.Sprintf("Precio: %d", precio) ;',
                      'etiqueta := fmt.Sprintf("Precio: %v", precio) ;', 'etiqueta := "Precio: " + fmt.Sprintf("%d", precio) ;',
                      'etiqueta := "Precio: " + fmt.Sprintf("%v", precio) ;', *_FORMATOS,
                      texto="`etiqueta` con el texto «Precio: » y el valor de `precio`"),
                  pide("main", "fmt.Println(etiqueta) ;")),
            pistas=("`+` une dos cadenas o suma dos números, pero aquí hay uno de cada tipo.",
                    "`fmt.Sprint` convierte en texto todo lo que recibe y lo une.",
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
            error=pide("main", "total / personas", texto="la división de `main`"),
            pistas=("No hace falta tocar `main`.",
                    "Con una variable, este error aparecería al ejecutar. Con una constante se ve antes.",
                    "Escribe `const personas = 0`."),
        ),
    ),
)
