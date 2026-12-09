// Generado por herramientas/stubs a partir de Go 1.27.3-X:nodwarf5. No editar.
package sort
func Find(int, func(int) int) (int, bool)
type Float64Slice []float64
func (Float64Slice) Search(float64) int
func (Float64Slice) Len() int
func (Float64Slice) Less(int, int) bool
func (Float64Slice) Swap(int, int)
func (Float64Slice) Sort()
func Float64s([]float64)
func Float64sAreSorted([]float64) bool
type IntSlice []int
func (IntSlice) Search(int) int
func (IntSlice) Len() int
func (IntSlice) Less(int, int) bool
func (IntSlice) Swap(int, int)
func (IntSlice) Sort()
type Interface interface{ Len() int; Less(int, int) bool; Swap(int, int) }
func Ints([]int)
func IntsAreSorted([]int) bool
func IsSorted(Interface) bool
func Reverse(Interface) Interface
func Search(int, func(int) bool) int
func SearchFloat64s([]float64, float64) int
func SearchInts([]int, int) int
func SearchStrings([]string, string) int
func Slice(any, func(int, int) bool)
func SliceIsSorted(any, func(int, int) bool) bool
func SliceStable(any, func(int, int) bool)
func Sort(Interface)
func Stable(Interface)
type StringSlice []string
func (StringSlice) Search(string) int
func (StringSlice) Len() int
func (StringSlice) Less(int, int) bool
func (StringSlice) Swap(int, int)
func (StringSlice) Sort()
func Strings([]string)
func StringsAreSorted([]string) bool
