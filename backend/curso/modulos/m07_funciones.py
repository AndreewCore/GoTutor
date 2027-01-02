"""Módulo 7: funciones y return."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="funciones",
    titulo="Funciones y return",
    explicacion=(
        "La **firma** de una función dice qué recibe y qué devuelve: `func dividir(a, b int) (int, int)` recibe dos enteros y devuelve otros dos.",
        "Quien la llama pasa un argumento por cada parámetro, con un tipo que encaje; solo una función variádica (`...int`) admite más o menos. "
        "Si guardas los resultados, hay que recibirlos todos, y el que no interese se descarta con `_`.",
        "Si la función devuelve algo, ningún camino puede llegar a la llave final: lo normal es que todos terminen en un `return`, un `panic` o un bucle sin salida. "
        "Go lo revisa antes de ejecutar: un `if` sin `else` deja un camino abierto.",
    ),
    ejemplo='''package main

import "fmt"

func minimoYMaximo(a, b int) (int, int) {
	if a < b {
		return a, b
	}
	return b, a
}

func main() {
	_, mayor := minimoYMaximo(8, 3)
	fmt.Println("El mayor es", mayor)
}
''',
    nota="El segundo `return` cubre todos los casos en que la condición es falsa, así que no hace falta un `else`.",
    secciones=("Function_types", "Function_declarations", "Function_literals", "Calls", "Passing_arguments_to_..._parameters",
               "Return_statements", "Terminating_statements", "Built-in_functions", "Handling_panics", "Bootstrapping"),
    retos=(
        Reto(
            id="funciones-camino", tipo="corrige", titulo="Un camino sin respuesta",
            enunciado="`resultado` responde cuando la nota alcanza, pero no dice nada cuando es menor. Haz que en ese caso devuelva «reprobado».",
            caso="function-declarations-1",
            inicial='''package main

import "fmt"

func resultado(nota int) string {
	if nota >= 60 {
		return "aprobado"
	}
}

func main() {
	fmt.Println(resultado(45))
}
''',
            solucion='''package main

import "fmt"

func resultado(nota int) string {
	if nota >= 60 {
		return "aprobado"
	}
	return "reprobado"
}

func main() {
	fmt.Println(resultado(45))
}
''',
            pide=(pide("", "func resultado(nota int) string {"), pide(
                      "resultado", *(f'if nota >= 60 {{ return "aprobado" ; }} {fin}' for fin in (
                          '; return "reprobado" ;', 'else { return "reprobado" ; }', '; if nota < 60 { return "reprobado" ; }')),
                      texto="el `if` de «aprobado», seguido de un camino que devuelva «reprobado»"),
                  pide("main", "fmt.Println(resultado(45)) ;")),
            pistas=("Sigue el programa con `nota` igual a 45. ¿Dónde termina?",
                    "Falta un `return` para cuando la condición es falsa.",
                    "Agrega `return \"reprobado\"` después de la llave que cierra el `if`."),
        ),
        Reto(
            id="funciones-resto", tipo="corrige", titulo="Falta la mitad de la respuesta",
            enunciado="`dividir` promete el cociente y el resto de `a` entre `b`, pero solo entrega uno. Complétalo en el mismo `return`, sin cambiar la firma.",
            caso="return-statements-2",
            inicial='''package main

import "fmt"

func dividir(a, b int) (int, int) {
	return a / b
}

func main() {
	cociente, resto := dividir(17, 5)
	fmt.Println(cociente, resto)
}
''',
            solucion='''package main

import "fmt"

func dividir(a, b int) (int, int) {
	return a / b, a % b
}

func main() {
	cociente, resto := dividir(17, 5)
	fmt.Println(cociente, resto)
}
''',
            pide=(pide("", "func dividir(a, b int) (int, int) {"), 
                  pide("dividir", *(f"return {c}, {r} ;" for c in ("a / b", "(a / b)")
                                    for r in ("a % b", "(a % b)", "a - b * (a / b)", "a - (a / b) * b", "a - a / b * b")),
                       texto="un `return` con el cociente y el resto de `a` entre `b`"),
                  pide("main", "cociente, resto := dividir(17, 5) ;"), pide("main", "fmt.Println(cociente, resto) ;")),
            pistas=("Cuenta los tipos que hay después de los parámetros y los valores del `return`.",
                    "El resto de una división entera se calcula con `%`.",
                    "Escribe `return a / b, a % b`."),
        ),
        Reto(
            id="funciones-argumentos", tipo="provoca", titulo="Una llamada incompleta",
            enunciado="Cambia la llamada que hay en `main` para que no coincida con la firma de `saludar`.",
            caso="calls-1",
            inicial='''package main

import "fmt"

func saludar(nombre string, veces int) {
	for i := 0; i < veces; i++ {
		fmt.Println("Hola,", nombre)
	}
}

func main() {
	saludar("Rosa", 2)
}
''',
            solucion='''package main

import "fmt"

func saludar(nombre string, veces int) {
	for i := 0; i < veces; i++ {
		fmt.Println("Hola,", nombre)
	}
}

func main() {
	saludar("Rosa")
}
''',
            pide=(pide("", "func saludar(nombre string, veces int) {"), pide("saludar", 'fmt.Println("Hola,", nombre) ;'),
                  pide("main", "saludar(", texto="una llamada a `saludar` en `main`")),
            error=pide("main", "saludar(", texto="la llamada a `saludar`"),
            pistas=("La firma pide dos argumentos, en un orden y con un tipo cada uno.",
                    "Puedes quitar uno, agregar otro o cambiar su tipo.",
                    "Escribe `saludar(\"Rosa\")`."),
        ),
    ),
)
