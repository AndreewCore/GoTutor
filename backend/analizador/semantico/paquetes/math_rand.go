// Generado por herramientas/stubs a partir de Go 1.27.3-X:nodwarf5. No editar.
package rand
func ExpFloat64() float64
func Float32() float32
func Float64() float64
func Int() int
func Int31() int32
func Int31n(int32) int32
func Int63() int64
func Int63n(int64) int64
func Intn(int) int
func New(Source) *Rand
func NewSource(int64) Source
func NewZipf(*Rand, float64, float64, uint64) *Zipf
func NormFloat64() float64
func Perm(int) []int
type Rand struct{_ int}
func (*Rand) ExpFloat64() float64
func (*Rand) NormFloat64() float64
func (*Rand) Seed(int64)
func (*Rand) Int63() int64
func (*Rand) Uint32() uint32
func (*Rand) Uint64() uint64
func (*Rand) Int31() int32
func (*Rand) Int() int
func (*Rand) Int63n(int64) int64
func (*Rand) Int31n(int32) int32
func (*Rand) Intn(int) int
func (*Rand) Float64() float64
func (*Rand) Float32() float32
func (*Rand) Perm(int) []int
func (*Rand) Shuffle(int, func(int, int))
func (*Rand) Read([]byte) (int, error)
func Read([]byte) (int, error)
func Seed(int64)
func Shuffle(int, func(int, int))
type Source interface{ Int63() int64; Seed(int64) }
type Source64 interface{ Source; Uint64() uint64 }
func Uint32() uint32
func Uint64() uint64
type Zipf struct{_ int}
func (*Zipf) Uint64() uint64
