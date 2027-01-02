"""Módulo 9: arreglos, slices y maps."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="colecciones",
    titulo="Arreglos, slices y maps",
    explicacion=(
        "Un **arreglo** tiene una longitud fija que es parte de su tipo: `[3]int`. Se cuenta desde 0, así que el último índice es la longitud menos uno.",
        "Un **slice**, `[]int`, puede crecer. `append` no cambia tu variable: devuelve el slice con el elemento agregado, y hay que guardarlo.",
        "Un **map** asocia claves con valores: `map[string]int`. En un literal no se repite una clave constante, y su tipo tiene que poder compararse con `==`.",
    ),
    ejemplo='''package main

import "fmt"

func main() {
	vocales := [5]string{"a", "e", "i", "o", "u"}
	pares := []int{2, 4}
	pares = append(pares, 6)
	edades := map[string]int{"Leo": 20, "Mar": 22}
	fmt.Println(vocales[4], pares[1:], edades["Mar"], len(edades))
}
''',
    nota="`vocales[4]` es la quinta vocal. `pares[1:]` es la parte del slice que empieza en el índice 1.",
    secciones=("Array_types", "Slice_types", "Map_types", "Composite_literals", "Index_expressions", "Slice_expressions",
               "Appending_and_copying_slices", "Clear", "Deletion_of_map_elements", "Length_and_capacity",
               "Making_slices_maps_and_channels", "Allocation"),
    retos=(
        Reto(
            id="colecciones-ultima", tipo="corrige", titulo="La última nota",
            enunciado="El programa quiere mostrar la última de las tres notas, pero se pasa del final del arreglo. Corrige el índice: pon el número que corresponde o calcúlalo con `len(notas)`.",
            caso="index-expressions-2",
            inicial='''package main

import "fmt"

func main() {
	notas := [3]int{80, 95, 70}
	fmt.Println("Última nota:", notas[3])
}
''',
            solucion='''package main

import "fmt"

func main() {
	notas := [3]int{80, 95, 70}
	fmt.Println("Última nota:", notas[2])
}
''',
            pide=(pide("main", "notas := [3]int{80, 95, 70} ;"),
                  pide("main", *(f'fmt.Println("Última nota:", notas[{i}]) ;' for i in ("2", "len(notas) - 1")),
                       texto="`fmt.Println` con la última nota del arreglo")),
            pistas=("¿Qué índice tiene la primera nota?",
                    "Con 3 elementos, los índices son 0, 1 y 2.",
                    "Cambia `notas[3]` por `notas[2]`."),
        ),
        Reto(
            id="colecciones-append", tipo="corrige", titulo="La tarea que se perdió",
            enunciado="La segunda tarea se agrega, pero nadie guarda el resultado. Haz que `tareas` tenga las dos.",
            caso="expression-statements-2",
            inicial='''package main

import "fmt"

func main() {
	tareas := []string{"leer"}
	append(tareas, "practicar")
	fmt.Println(tareas)
}
''',
            solucion='''package main

import "fmt"

func main() {
	tareas := []string{"leer"}
	tareas = append(tareas, "practicar")
	fmt.Println(tareas)
}
''',
            pide=(pide("main", 'tareas := []string{"leer"} ;'),
                  pide("main", 'tareas = append(tareas, "practicar") ;', texto="`tareas` actualizada con lo que devuelve `append`"),
                  pide("main", "fmt.Println(tareas) ;")),
            pistas=("`append` no cambia la variable que recibe.",
                    "Devuelve el slice con la tarea agregada. ¿Dónde debería quedar?",
                    "Escribe `tareas = append(tareas, \"practicar\")`."),
        ),
        Reto(
            id="colecciones-clave", tipo="provoca", titulo="Una clave repetida",
            enunciado="Agrega al map una entrada que el compilador no pueda aceptar porque su clave ya está.",
            caso="composite-literals-1",
            inicial='''package main

import "fmt"

func main() {
	capitales := map[string]string{
		"Ecuador": "Quito",
		"Perú":    "Lima",
	}
	fmt.Println(capitales["Ecuador"])
}
''',
            solucion='''package main

import "fmt"

func main() {
	capitales := map[string]string{
		"Ecuador": "Quito",
		"Perú":    "Lima",
		"Ecuador": "Guayaquil",
	}
	fmt.Println(capitales["Ecuador"])
}
''',
            pide=(pide("main", "capitales := map[string]string{"), pide("main", '"Ecuador": "Quito"'), pide("main", '"Perú": "Lima"'),
                  pide("main", 'fmt.Println(capitales["Ecuador"]) ;')),
            error=pide("main", *(f"{clave}:" for clave in ('"Ecuador"', '"Perú"')), texto="la entrada con la clave repetida"),
            pistas=("El valor puede ser cualquiera: lo que importa es la clave.",
                    "No olvides la coma al final de la línea nueva.",
                    "Agrega `\"Ecuador\": \"Guayaquil\",` después de Perú."),
        ),
    ),
)
