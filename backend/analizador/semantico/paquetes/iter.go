// Generado por herramientas/stubs a partir de Go 1.27.3-X:nodwarf5. No editar.
package iter
func Pull[V any](Seq[V]) (func() (V, bool), func())
func Pull2[K any, V any](Seq2[K, V]) (func() (K, V, bool), func())
type Seq[V any] func(func(V) bool)
type Seq2[K any, V any] func(func(K, V) bool)
