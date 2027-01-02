"""Módulo 12: canales, select, go y defer."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="concurrencia",
    titulo="Canales, select, go y defer",
    explicacion=(
        "`go f()` lanza `f` en otra **goroutine**, que avanza a la vez que el resto, y `defer f()` la deja para cuando termine la función actual. Las dos necesitan una **llamada**, con sus paréntesis.",
        "Un **canal** lleva valores de un tipo entre goroutines: `c <- 5` envía y `<-c` recibe. "
        "En los parámetros se puede limitar su dirección: `chan<- int` solo envía y `<-chan int` solo recibe.",
        "`select` espera en varios canales a la vez, y cada `case` tiene que enviar o recibir; también puede haber un `default`. `close(c)` avisa que no habrá más valores, y eso termina un `for range`.",
    ),
    ejemplo='''package main

import "fmt"

func contar(hasta int, salida chan<- int) {
	defer close(salida)
	for i := 1; i <= hasta; i++ {
		salida <- i
	}
}

func main() {
	c := make(chan int)
	go contar(3, c)
	for n := range c {
		fmt.Println(n)
	}
}
''',
    nota="`contar` solo puede enviar por `salida`. El `defer` cierra el canal al final, y así termina el `for` de `main`.",
    secciones=("Channel_types", "Receive_operator", "Send_statements", "Go_statements", "Select_statements", "Defer_statements", "Close"),
    retos=(
        Reto(
            id="concurrencia-direccion", tipo="corrige", titulo="La flecha al revés",
            enunciado="`producir` envía números por el canal, pero su parámetro dice lo contrario. Corrige la firma.",
            caso="channel-types-1",
            inicial='''package main

import "fmt"

func producir(salida <-chan int) {
	for i := 10; i <= 30; i += 10 {
		salida <- i
	}
	close(salida)
}

func main() {
	numeros := make(chan int)
	go producir(numeros)
	for n := range numeros {
		fmt.Println(n)
	}
}
''',
            solucion='''package main

import "fmt"

func producir(salida chan<- int) {
	for i := 10; i <= 30; i += 10 {
		salida <- i
	}
	close(salida)
}

func main() {
	numeros := make(chan int)
	go producir(numeros)
	for n := range numeros {
		fmt.Println(n)
	}
}
''',
            pide=(pide("producir", "(salida chan<- int) {", "(salida chan int) {", texto="`producir` con un canal por el que pueda enviar"),
                  pide("producir", "for i := 10; i <= 30; i += 10 {"), pide("producir", "salida <- i ;"), pide("producir", "close(salida) ;"),
                  pide("main", "go producir(numeros) ;"), pide("main", "for n := range numeros {"), pide("main", "fmt.Println(n) ;")),
            pistas=("Lee la flecha como el camino del dato: ¿sale del canal o entra en él?",
                    "`<-chan int` solo permite recibir. Para enviar, la flecha va del otro lado de `chan`.",
                    "Escribe `salida chan<- int`."),
        ),
        Reto(
            id="concurrencia-defer", tipo="corrige", titulo="Una despedida sin llamar",
            enunciado="`despedir` debe ejecutarse al terminar `main`, después de «Trabajando». Mantén el `defer` en la primera línea.",
            caso="go-statements-1",
            inicial='''package main

import "fmt"

func despedir() {
	fmt.Println("Adiós")
}

func main() {
	defer despedir
	fmt.Println("Trabajando")
}
''',
            solucion='''package main

import "fmt"

func despedir() {
	fmt.Println("Adiós")
}

func main() {
	defer despedir()
	fmt.Println("Trabajando")
}
''',
            pide=(pide("despedir", 'fmt.Println("Adiós") ;'),
                  pide("main", 'func main() { defer despedir() ; fmt.Println("Trabajando") ;', texto="el `defer` de `despedir` en la primera línea de `main`, y después «Trabajando»")),
            pistas=("`despedir` es el nombre de la función. ¿Cómo se pide que se ejecute?",
                    "Después de `defer` va una llamada completa.",
                    "Escribe `defer despedir()`."),
        ),
        Reto(
            id="concurrencia-envio", tipo="provoca", titulo="El valor equivocado",
            enunciado="Por `mensajes` solo viajan cadenas. Intenta enviar otra cosa.",
            caso="send-statements-1",
            inicial='''package main

import "fmt"

func main() {
	mensajes := make(chan string, 1)
	mensajes <- "listo"
	fmt.Println(<-mensajes)
}
''',
            solucion='''package main

import "fmt"

func main() {
	mensajes := make(chan string, 1)
	mensajes <- 7
	fmt.Println(<-mensajes)
}
''',
            pide=(pide("main", "mensajes := make(chan string, 1) ;"), pide("main", "mensajes <-", texto="un envío por `mensajes`"),
                  pide("main", "fmt.Println(<-mensajes) ;")),
            error=pide("main", "mensajes <-", texto="el envío por `mensajes`"),
            pistas=("El tipo del canal está en `make`.",
                    "Cambia lo que va a la derecha de la flecha por un valor de otro tipo.",
                    "Escribe `mensajes <- 7`."),
        ),
    ),
)
