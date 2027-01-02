"""Módulo 2: números, runas y cadenas."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="literales",
    titulo="Números, runas y cadenas",
    explicacion=(
        "Un **literal** es un valor escrito tal cual en el código. Los enteros admiten cuatro bases: `42`, `0x2A`, `0o52` y `0b101010`. "
        "El guion bajo separa cifras, como en `1_000_000`, pero nunca va al principio, al final ni dos veces seguidas.",
        "Una **runa** es un solo carácter entre comillas simples: `'a'`, `'ñ'` o `'\\n'`. Por dentro es un número entero.",
        "Una **cadena** entre comillas dobles cabe en una línea y entiende escapes como `\\n`. Entre acentos graves se escribe una cadena cruda: "
        "puede ocupar varias líneas y no interpreta nada.",
    ),
    ejemplo='''package main

import "fmt"

func main() {
	fmt.Println(0xFF, 1_500, 2.5e3)
	fmt.Println('A')
	fmt.Println("uno\\ndos", `uno\\ndos`)
}
''',
    nota="`'A'` se imprime como 65, su código. Las dos cadenas se ven distintas: solo la primera convierte `\\n` en un salto de línea.",
    secciones=("Integer_literals", "Floating-point_literals", "Rune_literals", "String_literals"),
    retos=(
        Reto(
            id="literales-millon", tipo="corrige", titulo="Un millón mal separado",
            enunciado="La constante debería valer un millón, pero está mal escrita. Corrígela sin cambiar su valor.",
            caso="integer-literals-2",
            inicial='''package main

import "fmt"

const habitantes = 1__000_000

func main() {
	fmt.Println("Habitantes:", habitantes)
}
''',
            solucion='''package main

import "fmt"

const habitantes = 1_000_000

func main() {
	fmt.Println("Habitantes:", habitantes)
}
''',
            pide=(pide("", "const habitantes = 1000000 ;", texto="la constante `habitantes` con el valor de un millón"),
                  pide("main", 'fmt.Println("Habitantes:", habitantes) ;')),
            pistas=("El número no se llega a leer completo: es un error léxico.",
                    "Entre dos cifras cabe un guion bajo, pero no dos.",
                    "Deja un solo `_` después del primer `1`."),
        ),
        Reto(
            id="literales-nota", tipo="corrige", titulo="Dos caracteres en una runa",
            enunciado="La nota del alumno es A+, con los dos caracteres. Guárdala completa en la variable `nota`.",
            caso="rune-literals-1",
            inicial='''package main

import "fmt"

func main() {
	nota := 'A+'
	fmt.Println("Nota final:", nota)
}
''',
            solucion='''package main

import "fmt"

func main() {
	nota := "A+"
	fmt.Println("Nota final:", nota)
}
''',
            pide=(pide("main", 'nota := "A+" ;', "nota := `A+` ;", 'var nota = "A+" ;', 'var nota string = "A+" ;',
                       texto="la variable `nota` con el texto A+ completo"),
                  pide("main", 'fmt.Println("Nota final:", nota) ;')),
            pistas=("Las comillas simples y las dobles no significan lo mismo en Go.",
                    "Una runa guarda un solo carácter. Para un texto hace falta una cadena.",
                    "Cambia las comillas simples por dobles."),
        ),
        Reto(
            id="literales-abierta", tipo="provoca", titulo="Una cadena mal escrita",
            enunciado="Haz que el analizador léxico no pueda reconocer la cadena de `saludo`. Por ejemplo, que no sepa dónde termina.",
            caso="string-literals-1",
            inicial='''package main

import "fmt"

func main() {
	saludo := "Buenos días"
	fmt.Println(saludo)
}
''',
            solucion='''package main

import "fmt"

func main() {
	saludo := "Buenos días
	fmt.Println(saludo)
}
''',
            pide=(pide("", "saludo :=", texto="la declaración de `saludo`"), pide("", "fmt.Println(saludo) ;")),
            error=pide("", "saludo := …", "saludo :=", texto="el texto de `saludo`"),
            pistas=("Una cadena entre comillas dobles no puede pasar a la línea siguiente.",
                    "Hay un solo carácter que marca dónde termina el texto.",
                    "Borra la comilla doble del final de «Buenos días»."),
        ),
    ),
)
