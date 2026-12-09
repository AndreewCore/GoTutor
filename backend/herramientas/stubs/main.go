// Genera los resúmenes de paquetes de la biblioteca estándar que usa el
// semántico (backend/analizador/semantico/paquetes/*.go): solo las
// declaraciones exportadas, sin cuerpos, en sintaxis de Go.
//
// Uso, desde backend/:
//
//	go run herramientas/stubs/main.go analizador/semantico/paquetes fmt strings ...
//
// Con eso GoTutor sabe que strings.Split devuelve []string sin depender de
// tener Go instalado al analizar.
package main

import (
	"bytes"
	"fmt"
	"go/constant"
	"go/importer"
	"go/token"
	"go/types"
	"math/big"
	"os"
	"path/filepath"
	"runtime"
	"sort"
	"strings"
)

// generador arma el resumen de un paquete.
type generador struct {
	pkg       *types.Package
	pendiente []*types.TypeName        // tipos no exportados que se usan y hay que declarar
	vistos    map[*types.TypeName]bool // para no declarar un tipo dos veces
}

// main escribe un resumen <ruta con _>.go por cada paquete pedido en la carpeta de salida.
func main() {
	if len(os.Args) < 3 {
		fmt.Fprintln(os.Stderr, "uso: stubs <carpeta> <paquete>...")
		os.Exit(2)
	}
	carpeta := os.Args[1]
	imp := importer.ForCompiler(token.NewFileSet(), "source", nil)
	for _, ruta := range os.Args[2:] {
		pkg, err := imp.Import(ruta)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
		g := &generador{pkg: pkg, vistos: map[*types.TypeName]bool{}}
		texto := g.paquete()
		nombre := strings.ReplaceAll(ruta, "/", "_") + ".go"
		if err := os.WriteFile(filepath.Join(carpeta, nombre), []byte(texto), 0o644); err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(1)
		}
	}
}

// paquete devuelve el resumen completo: imports, constantes, variables,
// tipos con sus métodos y funciones.
func (g *generador) paquete() string {
	var cuerpo bytes.Buffer
	ambito := g.pkg.Scope()
	nombres := ambito.Names()
	sort.Strings(nombres)
	for _, n := range nombres {
		obj := ambito.Lookup(n)
		if !obj.Exported() {
			continue
		}
		switch o := obj.(type) {
		case *types.Const:
			fmt.Fprintf(&cuerpo, "const %s%s = %s\n", n, g.tipoConstante(o), g.valor(o.Val()))
		case *types.Var:
			fmt.Fprintf(&cuerpo, "var %s %s\n", n, g.tipo(o.Type()))
		case *types.Func:
			fmt.Fprintf(&cuerpo, "func %s%s\n", n, g.firma(o.Type().(*types.Signature), true))
		case *types.TypeName:
			g.declararTipo(&cuerpo, o)
		}
	}
	// Los no exportados que aparecen en las firmas, para que estas se puedan resolver.
	for len(g.pendiente) > 0 {
		t := g.pendiente[0]
		g.pendiente = g.pendiente[1:]
		g.declararTipo(&cuerpo, t)
	}
	var salida bytes.Buffer
	fmt.Fprintf(&salida, "// Generado por herramientas/stubs a partir de Go %s. No editar.\n", strings.TrimPrefix(strings.Fields(runtime.Version())[0], "go"))
	fmt.Fprintf(&salida, "package %s\n", g.pkg.Name())
	var importados []string
	for _, i := range g.pkg.Imports() {
		if bytes.Contains(cuerpo.Bytes(), []byte(i.Name()+".")) {
			importados = append(importados, fmt.Sprintf("import %s %q\n", i.Name(), i.Path()))
		}
	}
	sort.Strings(importados)
	for _, i := range importados {
		salida.WriteString(i)
	}
	salida.Write(cuerpo.Bytes())
	return salida.String()
}

// declararTipo escribe `type T ...` y sus métodos exportados.
func (g *generador) declararTipo(w *bytes.Buffer, t *types.TypeName) {
	if g.vistos[t] {
		return
	}
	g.vistos[t] = true
	if t.IsAlias() {
		fmt.Fprintf(w, "type %s = %s\n", t.Name(), g.tipo(t.Type()))
		return
	}
	nombrado, ok := t.Type().(*types.Named)
	if !ok {
		return
	}
	fmt.Fprintf(w, "type %s%s %s\n", t.Name(), g.paramsTipo(nombrado.TypeParams()), g.tipo(nombrado.Underlying()))
	for i := 0; i < nombrado.NumMethods(); i++ {
		m := nombrado.Method(i)
		if !m.Exported() {
			continue
		}
		firma := m.Type().(*types.Signature)
		recv := firma.Recv()
		base := t.Name()
		if tps := nombrado.TypeParams(); tps.Len() > 0 {
			var ns []string
			for j := 0; j < tps.Len(); j++ {
				ns = append(ns, tps.At(j).Obj().Name())
			}
			base += "[" + strings.Join(ns, ", ") + "]"
		}
		if _, esPuntero := recv.Type().(*types.Pointer); esPuntero {
			base = "*" + base
		}
		fmt.Fprintf(w, "func (%s) %s%s\n", base, m.Name(), g.firma(firma, false))
	}
}

// tipoConstante devuelve " T" si la constante tiene tipo, o "" si no lo tiene.
func (g *generador) tipoConstante(c *types.Const) string {
	if b, ok := c.Type().(*types.Basic); ok && b.Info()&types.IsUntyped != 0 {
		return ""
	}
	return " " + g.tipo(c.Type())
}

// valor escribe un valor constante como literal de Go exacto.
func (g *generador) valor(v constant.Value) string {
	switch v.Kind() {
	case constant.Float:
		// Un racional a/b se leería como división entera; se escribe en decimal.
		switch x := constant.Val(v).(type) {
		case *big.Rat:
			if x.IsInt() {
				return x.Num().String() + ".0"
			}
			return new(big.Float).SetPrec(512).SetRat(x).Text('g', 60)
		case *big.Float:
			return x.Text('g', 60)
		case float64:
			return fmt.Sprintf("%g", x)
		}
	case constant.Complex:
		return fmt.Sprintf("complex(%s, %s)", g.valor(constant.Real(v)), g.valor(constant.Imag(v)))
	}
	return v.ExactString()
}

// paramsTipo escribe `[T any, K comparable]`, o "" si no hay parámetros de tipo.
func (g *generador) paramsTipo(tps *types.TypeParamList) string {
	if tps == nil || tps.Len() == 0 {
		return ""
	}
	var partes []string
	for i := 0; i < tps.Len(); i++ {
		tp := tps.At(i)
		partes = append(partes, tp.Obj().Name()+" "+g.restriccion(tp.Constraint()))
	}
	return "[" + strings.Join(partes, ", ") + "]"
}

// restriccion escribe una restricción; una interfaz implícita (`~int | ~string`) va sin interface{}.
func (g *generador) restriccion(t types.Type) string {
	if i, ok := t.(*types.Interface); ok && i.IsImplicit() {
		return g.terminos(i)
	}
	return g.tipo(t)
}

// terminos escribe la unión de términos de una interfaz de restricción.
func (g *generador) terminos(i *types.Interface) string {
	var partes []string
	for j := 0; j < i.NumEmbeddeds(); j++ {
		e := i.EmbeddedType(j)
		if u, ok := e.(*types.Union); ok {
			for k := 0; k < u.Len(); k++ {
				term := u.Term(k)
				s := g.tipo(term.Type())
				if term.Tilde() {
					s = "~" + s
				}
				partes = append(partes, s)
			}
		} else {
			partes = append(partes, g.tipo(e))
		}
	}
	return strings.Join(partes, " | ")
}

// firma escribe `[T any](a int, b ...string) (int, error)`.
func (g *generador) firma(s *types.Signature, conParamsTipo bool) string {
	texto := ""
	if conParamsTipo {
		texto = g.paramsTipo(s.TypeParams())
	}
	texto += "(" + g.tupla(s.Params(), s.Variadic()) + ")"
	if r := s.Results(); r.Len() == 1 && r.At(0).Name() == "" {
		texto += " " + g.tipo(r.At(0).Type())
	} else if r.Len() > 0 {
		texto += " (" + g.tupla(r, false) + ")"
	}
	return texto
}

// tupla escribe los parámetros o resultados; todos sin nombre, como en una firma de tipo.
func (g *generador) tupla(t *types.Tuple, variadica bool) string {
	var partes []string
	for i := 0; i < t.Len(); i++ {
		tipo := t.At(i).Type()
		if variadica && i == t.Len()-1 {
			partes = append(partes, "..."+g.tipo(tipo.(*types.Slice).Elem()))
			continue
		}
		partes = append(partes, g.tipo(tipo))
	}
	return strings.Join(partes, ", ")
}

// tipo escribe un tipo: los del mismo paquete sin prefijo y los demás con él.
// Los campos y métodos no exportados se omiten; un struct que tenía alguno
// conserva un campo `_` para que no se pueda escribir su literal posicional.
func (g *generador) tipo(t types.Type) string {
	switch x := t.(type) {
	case *types.Basic:
		if x.Kind() == types.UnsafePointer {
			return "uintptr"
		}
		return x.Name()
	case *types.Named:
		obj := x.Obj()
		nombre := obj.Name()
		if obj.Pkg() != nil && obj.Pkg() != g.pkg {
			nombre = obj.Pkg().Name() + "." + nombre
		} else if obj.Pkg() == g.pkg && !obj.Exported() && !g.vistos[obj] {
			g.pendiente = append(g.pendiente, obj)
		}
		if args := x.TypeArgs(); args.Len() > 0 {
			var partes []string
			for i := 0; i < args.Len(); i++ {
				partes = append(partes, g.tipo(args.At(i)))
			}
			nombre += "[" + strings.Join(partes, ", ") + "]"
		}
		return nombre
	case *types.Alias:
		obj := x.Obj()
		if obj.Pkg() != nil && obj.Pkg() != g.pkg {
			return obj.Pkg().Name() + "." + obj.Name()
		}
		if obj.Pkg() == g.pkg && !obj.Exported() {
			return g.tipo(types.Unalias(x))
		}
		return obj.Name()
	case *types.TypeParam:
		return x.Obj().Name()
	case *types.Pointer:
		return "*" + g.tipo(x.Elem())
	case *types.Slice:
		return "[]" + g.tipo(x.Elem())
	case *types.Array:
		return fmt.Sprintf("[%d]%s", x.Len(), g.tipo(x.Elem()))
	case *types.Map:
		return "map[" + g.tipo(x.Key()) + "]" + g.tipo(x.Elem())
	case *types.Chan:
		switch x.Dir() {
		case types.SendOnly:
			return "chan<- " + g.tipo(x.Elem())
		case types.RecvOnly:
			return "<-chan " + g.tipo(x.Elem())
		}
		elem := g.tipo(x.Elem())
		if strings.HasPrefix(elem, "<-") {
			elem = "(" + elem + ")"
		}
		return "chan " + elem
	case *types.Signature:
		return "func" + g.firma(x, false)
	case *types.Struct:
		var campos []string
		oculto := false
		for i := 0; i < x.NumFields(); i++ {
			f := x.Field(i)
			if !f.Exported() {
				oculto = true
				continue
			}
			if f.Embedded() {
				campos = append(campos, g.tipo(f.Type()))
			} else {
				campos = append(campos, f.Name()+" "+g.tipo(f.Type()))
			}
		}
		if oculto {
			campos = append(campos, "_ int")
		}
		return "struct{" + strings.Join(campos, "; ") + "}"
	case *types.Interface:
		if x.IsImplicit() {
			return "interface{ " + g.terminos(x) + " }"
		}
		var elementos []string
		for i := 0; i < x.NumEmbeddeds(); i++ {
			e := x.EmbeddedType(i)
			if _, ok := e.(*types.Union); ok {
				elementos = append(elementos, g.terminos(types.NewInterfaceType(nil, []types.Type{e})))
				continue
			}
			elementos = append(elementos, g.tipo(e))
		}
		for i := 0; i < x.NumExplicitMethods(); i++ {
			m := x.ExplicitMethod(i)
			if m.Exported() {
				elementos = append(elementos, m.Name()+g.firma(m.Type().(*types.Signature), false))
			}
		}
		if len(elementos) == 0 {
			return "interface{}"
		}
		return "interface{ " + strings.Join(elementos, "; ") + " }"
	case *types.Tuple:
		return g.tupla(x, false)
	}
	return "any"
}
