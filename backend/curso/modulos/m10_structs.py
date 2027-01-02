"""Módulo 10: structs, métodos e interfaces."""

from ..modelos import Modulo, Reto, pide

MODULO = Modulo(
    id="structs",
    titulo="Structs, métodos e interfaces",
    explicacion=(
        "Un **struct** agrupa campos con nombre. Un **método** es una función con receptor: en `func (r Rect) Area() int`, el receptor es `r`.",
        "Las **interfaces** de este módulo son listas de métodos; en el de genéricos verás otras, que limitan los tipos. Un tipo cumple una interfaz si tiene todos sus métodos, con el mismo nombre y la misma firma. "
        "No hay que declararlo, pero las mayúsculas cuentan: `area` no es `Area`.",
        "Si el receptor es un puntero, `*T`, el método puede modificar el valor. Entonces quien cumple la interfaz es `&valor`, no `valor`.",
    ),
    ejemplo='''package main

import "fmt"

type Animal interface {
	Sonido() string
}

type Gato struct {
	nombre string
}

func (g Gato) Sonido() string {
	return g.nombre + " dice miau"
}

func main() {
	var a Animal = Gato{nombre: "Mishi"}
	fmt.Println(a.Sonido())
}
''',
    nota="Nada en `Gato` menciona a `Animal`. La cumple solo porque tiene el método `Sonido() string`.",
    secciones=("Struct_types", "Basic_interfaces", "Embedded_interfaces", "Implementing_an_interface", "Method_sets",
               "Method_declarations", "Selectors", "Method_expressions", "Type_assertions", "Type_switches", "Errors"),
    retos=(
        Reto(
            id="structs-interfaz", tipo="corrige", titulo="Casi una figura",
            enunciado="`Cuadrado` debería ser una `Figura`, pero Go dice que no lo es. Corrige el método, no la interfaz.",
            caso="implementing-an-interface-1",
            inicial='''package main

import "fmt"

type Figura interface {
	Area() float64
}

type Cuadrado struct {
	lado float64
}

func (c Cuadrado) area() float64 {
	return c.lado * c.lado
}

func main() {
	var f Figura = Cuadrado{lado: 3}
	fmt.Println(f.Area())
}
''',
            solucion='''package main

import "fmt"

type Figura interface {
	Area() float64
}

type Cuadrado struct {
	lado float64
}

func (c Cuadrado) Area() float64 {
	return c.lado * c.lado
}

func main() {
	var f Figura = Cuadrado{lado: 3}
	fmt.Println(f.Area())
}
''',
            pide=(pide("", "type Figura interface { Area() float64 ;", texto="la interfaz `Figura` con `Area() float64`"),
                  pide("", "lado float64 ;", texto="el campo `lado float64` de `Cuadrado`"),
                  pide("", "func (c Cuadrado) Area() float64 {", texto="el método de `Cuadrado` que calcula el área, con el nombre correcto"),
                  pide("Area", "return c.lado * c.lado ;"),
                  pide("main", "var f Figura = Cuadrado{lado: 3} ;"), pide("main", "fmt.Println(f.Area()) ;")),
            pistas=("Compara, letra por letra, el método que pide la interfaz con el que tiene `Cuadrado`.",
                    "Go distingue mayúsculas de minúsculas en los nombres.",
                    "Cambia `area` por `Area` en la línea 13."),
        ),
        Reto(
            id="structs-puntero", tipo="corrige", titulo="El contador que necesita su dirección",
            enunciado="`Sumar` modifica el contador, por eso su receptor es un puntero. Cambia la línea de `s`, y solo esa, para que pueda guardar un contador.",
            caso="method-sets-1",
            inicial='''package main

import "fmt"

type Sumador interface {
	Sumar() int
}

type Contador struct {
	valor int
}

func (c *Contador) Sumar() int {
	c.valor++
	return c.valor
}

func main() {
	var s Sumador = Contador{valor: 10}
	fmt.Println(s.Sumar())
}
''',
            solucion='''package main

import "fmt"

type Sumador interface {
	Sumar() int
}

type Contador struct {
	valor int
}

func (c *Contador) Sumar() int {
	c.valor++
	return c.valor
}

func main() {
	var s Sumador = &Contador{valor: 10}
	fmt.Println(s.Sumar())
}
''',
            pide=(pide("", "type Sumador interface { Sumar() int ;", texto="la interfaz `Sumador` con `Sumar() int`"),
                  pide("", "func (c *Contador) Sumar() int {"), pide("Sumar", "c.valor++ ;"), pide("Sumar", "return c.valor ;"),
                  pide("main", "var s Sumador = &Contador{valor: 10} ;", "var s Sumador = (&Contador{valor: 10}) ;",
                       "var s Sumador = &Contador{10} ;", "var s Sumador = (&Contador{10}) ;",
                       texto="`s` con un contador que empiece en 10"),
                  pide("main", "fmt.Println(s.Sumar()) ;")),
            pistas=("El mensaje del analizador dice qué tipo de receptor tiene el método.",
                    "Quien cumple la interfaz es el puntero al contador, no el contador.",
                    "Escribe `&Contador{valor: 10}`."),
        ),
        Reto(
            id="structs-metodo", tipo="provoca", titulo="Un método para quien no puede",
            enunciado="Solo puedes agregar métodos a los tipos de tu propio paquete. Demuéstralo: agrega un método a `string`, un tipo de Go.",
            caso="method-declarations-1",
            inicial='''package main

import "fmt"

type Cuenta struct {
	saldo int
}

func (c Cuenta) Saldo() int {
	return c.saldo
}

func main() {
	cuenta := Cuenta{saldo: 80}
	fmt.Println(cuenta.Saldo())
}
''',
            solucion='''package main

import "fmt"

type Cuenta struct {
	saldo int
}

func (c Cuenta) Saldo() int {
	return c.saldo
}

func (s string) Gritar() string {
	return s + "!"
}

func main() {
	cuenta := Cuenta{saldo: 80}
	fmt.Println(cuenta.Saldo())
}
''',
            pide=(pide("", "func (c Cuenta) Saldo() int {"), pide("Saldo", "return c.saldo ;"),
                  pide("main", "cuenta := Cuenta{saldo: 80} ;"), pide("main", "fmt.Println(cuenta.Saldo()) ;")),
            error=pide("", "func (… string)", "func (… *string)", "func (string)", "func (*string)", texto="el método de `string`"),
            pistas=("Un método se escribe igual que `Saldo`, pero con otro receptor.",
                    "Deja `Cuenta` como está y escribe debajo un método con receptor `s string`.",
                    "Agrega `func (s string) Gritar() string { return s + \"!\" }`."),
        ),
    ),
)
