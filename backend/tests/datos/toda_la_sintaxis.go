// Programa que usa toda la sintaxis de Go: lo usa test_sintactico.py (PruebasContraGo).
// Solo se revisa su sintaxis; no tiene que compilar.
package main

import (
	"fmt"
	str "strings"
	_ "os"
	. "math"
)

const (
	A = iota
	B
	C int = 5
	D, E = 1, 2
)

var (
	x, y int
	z    = 3
	w    float64 = 1.5
)

type Edad int
type Alias = string
type Punto struct {
	X, Y int `json:"x"`
	*Base
	fmt.Stringer
	nombre string
}
type Pila[T any] struct{ items []T }
type Num interface {
	~int | ~float64
	String() string
}
type Arr [3]int
type Par[K comparable, V any] struct {
	k K
	v V
}

func (p *Pila[T]) Push(v T) { p.items = append(p.items, v) }
func (Punto) M() {}

func Suma[T Num](xs ...T) (total T, n int) {
	for _, v := range xs {
		total += v
	}
	return
}

func f(a, b int, c string) (int, error) { return a + b, nil }
func g(int, string) {}
func ext()

func main() {
	ch := make(chan int, 3)
	var rc <-chan int = ch
	var sc chan<- int = ch
	go func() { ch <- 1 }()
	defer fmt.Println("fin")
	a, b := 1, 2
	a, b = b, a
	m := map[string][]int{"a": {1, 2}}
	m["a"][0] = 3
	m["b"] = []int{}
	p := &Punto{X: 1, Y: 2}
	p.X++
	(*p).Y--
	s := []int{1, 2, 3, 4}
	t := s[1:3]
	u := s[:2:3]
	v := s[:]
	q := [...]string{2: "c", 0: "a"}
	mat := [][]int{{1}, {2, 3}}
	var i interface{} = 5
	if n, ok := i.(int); ok && n > 0 {
		fmt.Println(n)
	} else if x := 3; x > 2 {
	} else {
	}
	switch t := i.(type) {
	case int, float64:
		fmt.Println(t)
	case nil:
	default:
	}
	switch {
	case a > b:
		fallthrough
	case a < b:
	}
	switch x := 5; x {
	case 1, 2, 3:
	}
	select {
	case v := <-rc:
		_ = v
	case sc <- 2:
	default:
	}
Fuera:
	for i := 0; i < 3; i++ {
		for j := range 10 {
			if j == 2 {
				continue Fuera
			}
			break Fuera
		}
	}
	for range s {
	}
	for i := range s {
		_ = i
	}
	var k, val int
	for k, val = range s {
	}
	for ;; {
		break
	}
	if (Punto{}) == *p {
	}
	for _, e := range []int{1, 2} {
		_ = e
	}
	if func() bool { return true }() {
	}
	goto Fin
Fin:
	fn := func(x int) int { return x * 2 }
	r := float64(a) + Sqrt(2)
	bs := []byte("hola")
	pp := (*int)(nil)
	x := 1 << 3 &^ 2 | 4 ^ 1
	y := -x + ^x
	z := Suma[int](1, 2, 3)
	par := Par[string, int]{k: "a", v: 1}
	fmt.Println(fn, r, bs, pp, x, y, z, par, t, u, v, q, mat, str.ToUpper("a"), 'a', 2i, k, val)
	f(s...)
	{
		x := 2
		_ = x
	}
}
