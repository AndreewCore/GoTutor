"""Módulo 6: if, switch y for."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="control",
    titulo="if, switch y for",
    explicacion=(
        "La condición de un `if` o de un `for` tiene que ser un `bool`. Go no convierte números: `if x` no vale si `x` es un entero; hay que escribir `if x != 0`.",
        "`switch` compara un valor con varios `case` y ejecuta el primero que coincide, sin seguir con el siguiente. "
        "Un mismo valor constante no puede estar en dos `case`.",
        "`for` es el único bucle de Go: con tres partes, solo con una condición, sin nada o con `range`. "
        "`break` sale del bucle, `switch` o `select` donde está, y `continue` pasa a la siguiente vuelta del bucle. En otro lugar no tienen sentido, y Go los rechaza.",
    ),
    ejemplo='''package main

import "fmt"

func main() {
	for i := 1; i <= 5; i++ {
		switch {
		case i == 2:
			continue
		case i%2 == 1:
			fmt.Println(i, "es impar")
		default:
			fmt.Println(i, "es par")
		}
	}
}
''',
    nota="El 2 no se imprime: `continue` salta a la siguiente vuelta del `for`, aunque esté dentro de un `switch`.",
    secciones=("Label_scopes", "Labeled_statements", "If_statements", "Switch_statements", "Expression_switches", "For_statements",
               "For_condition", "For_clause", "For_range", "Break_statements", "Continue_statements", "Goto_statements",
               "Fallthrough_statements"),
    retos=(
        Reto(
            id="control-stock", tipo="corrige", titulo="Un número como condición",
            enunciado="El mensaje debe aparecer solo si queda al menos una unidad en `stock`.",
            caso="if-statements-1",
            inicial='''package main

import "fmt"

func main() {
	stock := 4
	if stock {
		fmt.Println("Hay unidades")
	}
}
''',
            solucion='''package main

import "fmt"

func main() {
	stock := 4
	if stock > 0 {
		fmt.Println("Hay unidades")
	}
}
''',
            pide=(pide("main", "stock := 4 ;"),
                  pide("main", *(f"if {a}{c}{b} {{" for c in ("stock > 0", "stock >= 1", "0 < stock", "1 <= stock")
                                 for a, b in (("", ""), ("(", ")"))), texto="un `if` que pregunte si `stock` es mayor que cero"),
                  pide("main", '{ fmt.Println("Hay unidades") ; }', texto="`fmt.Println(\"Hay unidades\")` dentro del `if`")),
            pistas=("En Go, un número no es verdadero ni falso.",
                    "La condición tiene que ser una comparación, que da un `bool`.",
                    "Escribe `if stock > 0 {`."),
        ),
        Reto(
            id="control-dias", tipo="corrige", titulo="El viernes repetido",
            enunciado="Los días van de 1, lunes, a 7, domingo. Un día aparece en dos `case`: déjalo solo como laborable.",
            caso="expression-switches-2",
            inicial='''package main

import "fmt"

func tipoDeDia(dia int) string {
	switch dia {
	case 1, 2, 3, 4, 5:
		return "laborable"
	case 5, 6, 7:
		return "fin de semana"
	}
	return "no existe"
}

func main() {
	fmt.Println(tipoDeDia(5))
}
''',
            solucion='''package main

import "fmt"

func tipoDeDia(dia int) string {
	switch dia {
	case 1, 2, 3, 4, 5:
		return "laborable"
	case 6, 7:
		return "fin de semana"
	}
	return "no existe"
}

func main() {
	fmt.Println(tipoDeDia(5))
}
''',
            pide=(pide("tipoDeDia", "switch dia {"),
                  pide("tipoDeDia", 'case 1, 2, 3, 4, 5: return "laborable" ;', texto="el `case` del 1 al 5, con «laborable»"),
                  pide("tipoDeDia", *(f'case {c}: return "fin de semana" ;' for c in ("6, 7", "7, 6")),
                       texto="un `case` con el 6 y el 7, con «fin de semana»"),
                  pide("tipoDeDia", 'return "no existe" ;'), pide("main", "fmt.Println(tipoDeDia(5)) ;")),
            pistas=("Compara los valores de los dos `case`.",
                    "El 5 está en los dos, y solo se ejecutaría el primero.",
                    "Quita el `5` del segundo `case`."),
        ),
        Reto(
            id="control-continue", tipo="provoca", titulo="continue sin bucle",
            enunciado="Aquí `continue` salta la segunda vuelta. Llévalo a un lugar donde no haya ninguna vuelta que saltar.",
            caso="continue-statements-1",
            inicial='''package main

import "fmt"

func main() {
	for i := 1; i <= 3; i++ {
		if i == 2 {
			continue
		}
		fmt.Println("Vuelta", i)
	}
	fmt.Println("Fin")
}
''',
            solucion='''package main

import "fmt"

func main() {
	for i := 1; i <= 3; i++ {
		fmt.Println("Vuelta", i)
	}
	continue
	fmt.Println("Fin")
}
''',
            pide=(pide("main", "for i := 1; i <= 3; i++ {"), pide("main", 'fmt.Println("Vuelta", i) ;'), pide("main", "continue ;"),
                  pide("main", 'fmt.Println("Fin") ;')),
            error=pide("main", "continue ;", texto="la línea de `continue`"),
            pistas=("El programa se lee sin problemas; el error aparece al revisar el significado.",
                    "Busca un sitio de `main` que no esté entre las llaves del `for`.",
                    "Escribe `continue` justo antes de `fmt.Println(\"Fin\")`."),
        ),
    ),
)
