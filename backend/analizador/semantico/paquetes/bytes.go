// Generado por herramientas/stubs a partir de Go 1.27.3-X:nodwarf5. No editar.
package bytes
import io "io"
import iter "iter"
import unicode "unicode"
type Buffer struct{_ int}
func (*Buffer) Bytes() []byte
func (*Buffer) AvailableBuffer() []byte
func (*Buffer) String() string
func (*Buffer) Peek(int) ([]byte, error)
func (*Buffer) Len() int
func (*Buffer) Cap() int
func (*Buffer) Available() int
func (*Buffer) Truncate(int)
func (*Buffer) Reset()
func (*Buffer) Grow(int)
func (*Buffer) Write([]byte) (int, error)
func (*Buffer) WriteString(string) (int, error)
func (*Buffer) ReadFrom(io.Reader) (int64, error)
func (*Buffer) WriteTo(io.Writer) (int64, error)
func (*Buffer) WriteByte(byte) error
func (*Buffer) WriteRune(rune) (int, error)
func (*Buffer) Read([]byte) (int, error)
func (*Buffer) Next(int) []byte
func (*Buffer) ReadByte() (byte, error)
func (*Buffer) ReadRune() (rune, int, error)
func (*Buffer) UnreadRune() error
func (*Buffer) UnreadByte() error
func (*Buffer) ReadBytes(byte) ([]byte, error)
func (*Buffer) ReadString(byte) (string, error)
func Clone([]byte) []byte
func Compare([]byte, []byte) int
func Contains([]byte, []byte) bool
func ContainsAny([]byte, string) bool
func ContainsFunc([]byte, func(rune) bool) bool
func ContainsRune([]byte, rune) bool
func Count([]byte, []byte) int
func Cut([]byte, []byte) ([]byte, []byte, bool)
func CutLast([]byte, []byte) ([]byte, []byte, bool)
func CutPrefix([]byte, []byte) ([]byte, bool)
func CutSuffix([]byte, []byte) ([]byte, bool)
func Equal([]byte, []byte) bool
func EqualFold([]byte, []byte) bool
var ErrTooLarge error
func Fields([]byte) [][]byte
func FieldsFunc([]byte, func(rune) bool) [][]byte
func FieldsFuncSeq([]byte, func(rune) bool) iter.Seq[[]byte]
func FieldsSeq([]byte) iter.Seq[[]byte]
func HasPrefix([]byte, []byte) bool
func HasSuffix([]byte, []byte) bool
func Index([]byte, []byte) int
func IndexAny([]byte, string) int
func IndexByte([]byte, byte) int
func IndexFunc([]byte, func(rune) bool) int
func IndexRune([]byte, rune) int
func Join([][]byte, []byte) []byte
func LastIndex([]byte, []byte) int
func LastIndexAny([]byte, string) int
func LastIndexByte([]byte, byte) int
func LastIndexFunc([]byte, func(rune) bool) int
func Lines([]byte) iter.Seq[[]byte]
func Map(func(rune) rune, []byte) []byte
const MinRead = 512
func NewBuffer([]byte) *Buffer
func NewBufferString(string) *Buffer
func NewReader([]byte) *Reader
type Reader struct{_ int}
func (*Reader) Len() int
func (*Reader) Size() int64
func (*Reader) Read([]byte) (int, error)
func (*Reader) ReadAt([]byte, int64) (int, error)
func (*Reader) ReadByte() (byte, error)
func (*Reader) UnreadByte() error
func (*Reader) ReadRune() (rune, int, error)
func (*Reader) UnreadRune() error
func (*Reader) Seek(int64, int) (int64, error)
func (*Reader) WriteTo(io.Writer) (int64, error)
func (*Reader) Reset([]byte)
func Repeat([]byte, int) []byte
func Replace([]byte, []byte, []byte, int) []byte
func ReplaceAll([]byte, []byte, []byte) []byte
func Runes([]byte) []rune
func Split([]byte, []byte) [][]byte
func SplitAfter([]byte, []byte) [][]byte
func SplitAfterN([]byte, []byte, int) [][]byte
func SplitAfterSeq([]byte, []byte) iter.Seq[[]byte]
func SplitN([]byte, []byte, int) [][]byte
func SplitSeq([]byte, []byte) iter.Seq[[]byte]
func Title([]byte) []byte
func ToLower([]byte) []byte
func ToLowerSpecial(unicode.SpecialCase, []byte) []byte
func ToTitle([]byte) []byte
func ToTitleSpecial(unicode.SpecialCase, []byte) []byte
func ToUpper([]byte) []byte
func ToUpperSpecial(unicode.SpecialCase, []byte) []byte
func ToValidUTF8([]byte, []byte) []byte
func Trim([]byte, string) []byte
func TrimFunc([]byte, func(rune) bool) []byte
func TrimLeft([]byte, string) []byte
func TrimLeftFunc([]byte, func(rune) bool) []byte
func TrimPrefix([]byte, []byte) []byte
func TrimRight([]byte, string) []byte
func TrimRightFunc([]byte, func(rune) bool) []byte
func TrimSpace([]byte) []byte
func TrimSuffix([]byte, []byte) []byte
