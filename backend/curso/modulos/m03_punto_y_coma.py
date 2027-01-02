"""Módulo 3: punto y coma automático."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="punto-y-coma",
    titulo="Punto y coma automático",
    explicacion=(
        "La gramática de Go separa las instrucciones con `;`, aunque casi nunca lo escribas: el analizador léxico lo agrega por ti.",
        "La regla mira el último token de cada línea. Si es un nombre, un literal, `return`, `break`, `continue`, `fallthrough`, "
        "`++`, `--`, `)`, `]` o `}`, pone un `;` después. Si la línea termina en un operador, una coma o `{`, no pone nada y la instrucción continúa abajo.",
        "Por eso la llave de un `if` o de una función va en la misma línea, y una suma larga se corta después del `+` y no antes.",
    ),
    ejemplo='''package main

import "fmt"

func main() {
	total := 10 +
		20 +
		30
	fmt.Println(total); fmt.Println("Fin")
}
''',
    nota="Las líneas que terminan en `+` continúan en la siguiente. A mano, el `;` se escribe para separar las partes de un `for` o dos instrucciones en la misma línea.",
    secciones=("Semicolons",),
    retos=(
        Reto(
            id="punto-y-coma-llave", tipo="corrige", titulo="La llave en su propia línea",
            enunciado="En otros lenguajes esto es cuestión de estilo. En Go no compila. Arréglalo sin quitar la condición.",
            caso="semicolons-1",
            inicial='''package main

import "fmt"

func main()
{
	puntos := 12
	if puntos > 10 {
		fmt.Println("Ganaste")
	}
}
''',
            solucion='''package main

import "fmt"

func main() {
	puntos := 12
	if puntos > 10 {
		fmt.Println("Ganaste")
	}
}
''',
            pide=(pide("main", "puntos := 12 ;"), pide("main", "if puntos > 10 {"), pide("main", 'fmt.Println("Ganaste") ;')),
            pistas=("Piensa dónde pone Go un `;` que tú no escribiste.",
                    "La línea 5 termina en `)`, así que recibe un `;` y la función se queda sin cuerpo.",
                    "Sube la `{` al final de la línea 5."),
        ),
        Reto(
            id="punto-y-coma-suma", tipo="corrige", titulo="Una suma en varias líneas",
            enunciado="El total debe sumar el precio, el envío y el impuesto. Está escrito en varias líneas, pero Go no lo lee como una sola suma.",
            caso="expression-statements-1",
            inicial='''package main

import "fmt"

func main() {
	precio, envio, impuesto := 100, 20, 15
	total := precio
		+ envio
		+ impuesto
	fmt.Println("Total:", total)
}
''',
            solucion='''package main

import "fmt"

func main() {
	precio, envio, impuesto := 100, 20, 15
	total := precio +
		envio +
		impuesto
	fmt.Println("Total:", total)
}
''',
            pide=(pide("main", "precio, envio, impuesto := 100, 20, 15 ;"),
                  pide("main", *(f"total := {a} + {b} + {c} ;" for a, b, c in (
                      ("precio", "envio", "impuesto"), ("precio", "impuesto", "envio"), ("envio", "precio", "impuesto"),
                      ("envio", "impuesto", "precio"), ("impuesto", "precio", "envio"), ("impuesto", "envio", "precio"))),
                      texto="`total` con la suma de los tres valores"),
                  pide("main", 'fmt.Println("Total:", total) ;')),
            pistas=("La línea `total := precio` ya es una instrucción completa.",
                    "Una línea que termina en un operador continúa en la siguiente.",
                    "Pasa cada `+` al final de la línea anterior."),
        ),
        Reto(
            id="punto-y-coma-junto", tipo="provoca", titulo="Dos instrucciones pegadas",
            enunciado="Escribe dos de estas instrucciones en la misma línea, sin nada que las separe.",
            caso="semicolons-2",
            inicial='''package main

import "fmt"

func main() {
	ancho := 3
	alto := 4
	fmt.Println("Área:", ancho * alto)
}
''',
            solucion='''package main

import "fmt"

func main() {
	ancho := 3 alto := 4
	fmt.Println("Área:", ancho * alto)
}
''',
            pide=(pide("", "ancho := 3"), pide("", "alto := 4"), pide("", 'fmt.Println("Área:", ancho * alto)')),
            error=pide("", "ancho := 3", "alto := 4", 'fmt.Println("Área:"', texto="una de las tres instrucciones"),
            pistas=("Go solo agrega el `;` al final de una línea, no en medio.",
                    "Une las líneas 6 y 7.",
                    "Escribe `ancho := 3 alto := 4`."),
        ),
    ),
)
