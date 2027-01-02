"""Módulo 1: tokens, palabras clave y comentarios."""

from ..modelos import Modulo, Reto, pide

_CLAVES = ("break case chan const continue default defer else fallthrough for func go goto if import "
           "interface map package range return select struct switch type var").split()

MODULO = Modulo(
    id="tokens",
    titulo="Tokens, palabras clave y comentarios",
    explicacion=(
        "Antes de entender un programa, el compilador lo parte en **tokens**: las piezas más pequeñas con significado. "
        "En `total := 5` hay tres: el identificador `total`, el operador `:=` y el número `5`. De esto se encarga el análisis léxico.",
        "Un identificador empieza con una letra o `_` y sigue con letras, números o `_`. Go tiene 25 palabras clave, "
        "como `func`, `if` y `range`, que no sirven como nombres.",
        "Los comentarios se descartan: `//` llega hasta el final de la línea y `/* … */` puede ocupar varias, pero hay que cerrarlo.",
    ),
    ejemplo='''package main

import "fmt"

// Este comentario no produce ningún token.
func main() {
	año_actual := 2027 /* ni este */
	fmt.Println(año_actual)
}
''',
    nota="`año_actual` es un nombre válido: para Go, la ñ es una letra como cualquier otra.",
    secciones=("Characters", "Comments", "Identifiers", "Keywords", "Operators_and_punctuation", "Lexical_elements"),
    retos=(
        Reto(
            id="tokens-moneda", tipo="corrige", titulo="Un signo que no es letra",
            enunciado="Este programa suma una propina a la cuenta, pero uno de sus nombres no es válido en Go. Llama `cuenta` a esa variable, sin cambiar lo que se calcula.",
            caso="characters-1",
            inicial='''package main

import "fmt"

func main() {
	cuenta$ := 40
	propina := 6
	fmt.Println("A pagar:", cuenta$ + propina)
}
''',
            solucion='''package main

import "fmt"

func main() {
	cuenta := 40
	propina := 6
	fmt.Println("A pagar:", cuenta + propina)
}
''',
            pide=(pide("main", "cuenta := 40 ;"), pide("main", "propina := 6 ;"),
                  pide("main", 'fmt.Println("A pagar:", cuenta + propina) ;', 'fmt.Println("A pagar:", propina + cuenta) ;')),
            pistas=("El error es léxico: hay un carácter que no puede formar parte de ningún token.",
                    "Un identificador solo lleva letras, números y `_`. Revisa el nombre de la primera variable.",
                    "Quita el `$` del nombre en los dos lugares donde aparece."),
        ),
        Reto(
            id="tokens-comentario", tipo="corrige", titulo="El comentario que se traga el programa",
            enunciado="La función `area` está escrita, pero el compilador no la ve. Haz que vuelva a formar parte del programa.",
            caso="comments-1",
            inicial='''package main

import "fmt"

/* area calcula la superficie
   de un rectángulo.

func area(base int, altura int) int {
	return base * altura
}

func main() {
	fmt.Println(area(3, 4))
}
''',
            solucion='''package main

import "fmt"

/* area calcula la superficie
   de un rectángulo. */

func area(base int, altura int) int {
	return base * altura
}

func main() {
	fmt.Println(area(3, 4))
}
''',
            pide=(pide("", "func area(base int, altura int) int {"), pide("area", "return base * altura ;"),
                  pide("main", "fmt.Println(area(3, 4)) ;")),
            pistas=("Mira de qué color se ve el código después de la línea 5.",
                    "Un comentario que empieza con `/*` sigue hasta encontrar `*/`, aunque pase por varias líneas.",
                    "Escribe `*/` al final de la línea 6, después de «rectángulo.»."),
        ),
        Reto(
            id="tokens-reservada", tipo="provoca", titulo="Un nombre reservado",
            enunciado="El programa es válido. En la línea que declara `limite`, cambia ese nombre por una palabra clave de Go. Observa en qué fase se detecta.",
            caso="keywords-1",
            inicial='''package main

import "fmt"

func main() {
	limite := 10
	fmt.Println("Límite:", limite)
}
''',
            solucion='''package main

import "fmt"

func main() {
	range := 10
	fmt.Println("Límite:", limite)
}
''',
            pide=(pide("", ":= 10 ;", texto="la declaración con el valor `10`"), pide("", 'fmt.Println("Límite:",')),
            error=pide("", *(f"{palabra} := 10 ;" for palabra in _CLAVES), texto="la declaración, con una palabra clave como nombre"),
            pistas=("El léxico reconoce la palabra clave sin problema. Quien la rechaza es la fase siguiente, porque ahí esperaba un nombre.",
                    "Algunas palabras clave son `range`, `type`, `map` y `func`.",
                    "Escribe `range := 10`."),
        ),
    ),
)
