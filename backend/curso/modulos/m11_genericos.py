"""Módulo 11: genéricos."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="genericos",
    titulo="Genéricos",
    explicacion=(
        "Una función genérica trabaja con varios tipos. En `func primero[T any](lista []T) T`, `T` es un **parámetro de tipo** y `any` es su **restricción**.",
        "La restricción dice qué tipos se aceptan y, por eso, qué se puede hacer con ellos. Con `any` casi nada: ni sumar ni comparar con `>`. "
        "Con `int | float64` sí, porque los dos tipos lo permiten.",
        "Casi siempre Go deduce `T` a partir de los argumentos. Si no dicen nada sobre `T`, hay que escribirlo: `crear[string]()`.",
    ),
    ejemplo='''package main

import "fmt"

func contar[T comparable](lista []T, buscado T) int {
	n := 0
	for _, x := range lista {
		if x == buscado {
			n++
		}
	}
	return n
}

func main() {
	fmt.Println(contar([]int{1, 2, 1}, 1), contar([]string{"a", "b"}, "b"))
}
''',
    nota="`comparable` es la restricción que permite usar `==`. La misma función sirve para enteros y para cadenas.",
    secciones=("General_interfaces", "Type_parameter_declarations", "Type_constraints", "Satisfying_a_type_constraint",
               "Instantiations", "Type_inference", "Type_unification"),
    retos=(
        Reto(
            id="genericos-maximo", tipo="corrige", titulo="Comparar sin permiso",
            enunciado="`maximo` debe funcionar con enteros y con decimales. Cambia su restricción para que `>` esté permitido.",
            caso="type-constraints-1",
            inicial='''package main

import "fmt"

func maximo[T any](a, b T) T {
	if a > b {
		return a
	}
	return b
}

func main() {
	fmt.Println(maximo(3, 8), maximo(2.5, 1.5))
}
''',
            solucion='''package main

import "fmt"

func maximo[T int | float64](a, b T) T {
	if a > b {
		return a
	}
	return b
}

func main() {
	fmt.Println(maximo(3, 8), maximo(2.5, 1.5))
}
''',
            pide=(pide("", "func maximo[T", texto="la función genérica `maximo`"), pide("maximo", "(a, b T) T {"), 
                  pide("maximo", "if a > b { return a ; } ; return b ;", texto="la comparación `a > b`, con sus dos `return`"),
                  pide("main", "fmt.Println(maximo(3, 8), maximo(2.5, 1.5)) ;")),
            pistas=("Con `any`, `T` podría ser un tipo que no tiene orden, como un map.",
                    "La restricción puede ser una lista de tipos separados por `|`.",
                    "Cambia `any` por `int | float64`."),
        ),
        Reto(
            id="genericos-inferir", tipo="corrige", titulo="¿Una lista de qué?",
            enunciado="`lista` crea un slice del tipo que se le pida, pero en la llamada no se dice cuál. Los nombres son cadenas.",
            caso="type-inference-1",
            inicial='''package main

import "fmt"

func lista[T any](n int) []T {
	return make([]T, n)
}

func main() {
	nombres := lista(2)
	nombres[0] = "Inés"
	fmt.Println(len(nombres), nombres[0])
}
''',
            solucion='''package main

import "fmt"

func lista[T any](n int) []T {
	return make([]T, n)
}

func main() {
	nombres := lista[string](2)
	nombres[0] = "Inés"
	fmt.Println(len(nombres), nombres[0])
}
''',
            pide=(pide("", "func lista[T any](n int) []T {"), pide("lista", "return make([]T, n) ;"),
                  pide("main", "nombres := lista[string](2) ;", texto="la llamada a `lista` con 2 elementos y su tipo"),
                  pide("main", 'nombres[0] = "Inés" ;'), pide("main", "fmt.Println(len(nombres), nombres[0]) ;")),
            pistas=("El único argumento es `2`, que no dice nada sobre `T`.",
                    "Cuando Go no puede deducir el tipo, se escribe entre corchetes después del nombre.",
                    "Escribe `lista[string](2)`."),
        ),
        Reto(
            id="genericos-restriccion", tipo="provoca", titulo="Un tipo que no está en la lista",
            enunciado="Agrega en `main` una llamada a `sumar` con un tipo que su restricción no acepte.",
            caso="satisfying-a-type-constraint-1",
            inicial='''package main

import "fmt"

func sumar[T int | float64](a, b T) T {
	return a + b
}

func main() {
	fmt.Println(sumar(1, 2))
}
''',
            solucion='''package main

import "fmt"

func sumar[T int | float64](a, b T) T {
	return a + b
}

func main() {
	fmt.Println(sumar(1, 2))
	fmt.Println(sumar("a", "b"))
}
''',
            pide=(pide("", "func sumar[T int | float64](a, b T) T {"), pide("sumar", "return a + b ;"),
                  pide("main", "fmt.Println(sumar(1, 2)) ;")),
            error=pide("main", "sumar(", "sumar[", texto="una llamada a `sumar`"),
            pistas=("La restricción solo nombra dos tipos.",
                    "Las cadenas también se unen con `+`, pero `string` no está en la lista. Los dos argumentos deben ser del mismo tipo.",
                    "Agrega `fmt.Println(sumar(\"a\", \"b\"))`."),
        ),
    ),
)
