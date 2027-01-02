"""Módulo 4: declaraciones y ámbitos."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="declaraciones",
    titulo="Declaraciones y ámbitos",
    explicacion=(
        "Todo nombre se declara. `var edad int = 20` dice el tipo; `edad := 20` lo deduce y solo sirve dentro de una función.",
        "Cada par de llaves abre un **bloque**, y una variable local existe desde su declaración hasta el final del bloque donde nació. "
        "Un bloque interior ve los nombres de los exteriores, pero no al revés. "
        "Lo que se declara fuera de las funciones se ve en todo el paquete, también antes de su línea.",
        "Go rechaza las variables locales y los paquetes importados que no se usan. Y `:=` declara: para cambiar una variable que ya existe se usa `=`.",
    ),
    ejemplo='''package main

import "fmt"

func main() {
	nivel := 1
	if nivel > 0 {
		nivel := 99
		fmt.Println("Dentro:", nivel)
	}
	fmt.Println("Fuera:", nivel)
}
''',
    nota="Dentro del `if` nace otra variable `nivel` que tapa a la primera. Fuera se imprime 1, porque la original nunca cambió.",
    secciones=("Variables", "Blocks", "Declarations_and_scope", "Blank_identifier", "Exported_identifiers", "Variable_declarations",
               "Short_variable_declarations", "Qualified_identifiers", "Source_file_organization", "Package_clause",
               "Import_declarations", "Package_initialization", "Program_execution"),
    retos=(
        Reto(
            id="declaraciones-ambito", tipo="corrige", titulo="El mensaje que no salió del bloque",
            enunciado="El programa decide un mensaje y lo imprime al final, pero ahí la variable ya no existe. "
                      "Haz que la última línea pueda usarla, sin mover `fmt.Println`.",
            caso="blocks-1",
            inicial='''package main

import "fmt"

func main() {
	edad := 17
	if edad >= 18 {
		mensaje := "Puede votar"
	} else {
		mensaje := "Todavía no puede votar"
	}
	fmt.Println(mensaje)
}
''',
            solucion='''package main

import "fmt"

func main() {
	edad := 17
	var mensaje string
	if edad >= 18 {
		mensaje = "Puede votar"
	} else {
		mensaje = "Todavía no puede votar"
	}
	fmt.Println(mensaje)
}
''',
            pide=(pide("main", "edad := 17 ;"), pide(
                "main",
                'if edad >= 18 { mensaje = "Puede votar" ; } else { mensaje = "Todavía no puede votar" ; } ; fmt.Println(mensaje) ;',
                'mensaje := "Todavía no puede votar" ; if edad >= 18 { mensaje = "Puede votar" ; } ; fmt.Println(mensaje) ;',
                'var mensaje = "Todavía no puede votar" ; if edad >= 18 { mensaje = "Puede votar" ; } ; fmt.Println(mensaje) ;',
                'var mensaje string = "Todavía no puede votar" ; if edad >= 18 { mensaje = "Puede votar" ; } ; fmt.Println(mensaje) ;',
                texto="el `if`, que elige entre los dos mensajes, y justo después `fmt.Println(mensaje)`")),
            pistas=("Fíjate entre qué llaves se declara `mensaje`.",
                    "La variable tiene que nacer en el mismo bloque donde se imprime. Dentro del `if` solo cambia de valor.",
                    "Declara `var mensaje string` antes del `if` y usa `=` en lugar de `:=` en las dos ramas."),
        ),
        Reto(
            id="declaraciones-saldo", tipo="corrige", titulo="Declarar dos veces",
            enunciado="Después del retiro, el saldo debe bajar en 120. Corrige el programa sin crear otra variable.",
            caso="short-variable-declarations-1",
            inicial='''package main

import "fmt"

func main() {
	saldo := 500
	saldo := saldo - 120
	fmt.Println("Saldo:", saldo)
}
''',
            solucion='''package main

import "fmt"

func main() {
	saldo := 500
	saldo = saldo - 120
	fmt.Println("Saldo:", saldo)
}
''',
            pide=(pide("main", "saldo := 500 ;"),
                  pide("main", "saldo = saldo - 120 ;", "saldo -= 120 ;", texto="el retiro de 120 sobre la misma variable"),
                  pide("main", 'fmt.Println("Saldo:", saldo) ;')),
            pistas=("`:=` no cambia una variable: declara una nueva.",
                    "En la línea 7, `saldo` ya existe en este bloque.",
                    "Cambia el segundo `:=` por `=`."),
        ),
        Reto(
            id="declaraciones-sin-usar", tipo="provoca", titulo="Una variable olvidada",
            enunciado="Go no acepta variables locales que nadie lee. Conserva la declaración de `intentos`, pero haz que nadie la use.",
            caso="variable-declarations-3",
            inicial='''package main

import "fmt"

func main() {
	intentos := 3
	fmt.Println("Intentos permitidos:", intentos)
}
''',
            solucion='''package main

import "fmt"

func main() {
	intentos := 3
	fmt.Println("Intentos permitidos:", 3)
}
''',
            pide=(pide("main", "intentos := 3 ;"), pide("main", 'fmt.Println("Intentos permitidos:"')),
            error=pide("main", "intentos := 3 ;", texto="la declaración de `intentos`"),
            pistas=("Declarar una variable y cambiarla no cuenta como usarla: hay que leerla.",
                    "Solo una línea lee `intentos`. Cuida que `fmt` se siga usando.",
                    "Escribe el número `3` en lugar de `intentos` dentro de `fmt.Println`."),
        ),
    ),
)
