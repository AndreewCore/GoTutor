// Generado por herramientas/stubs a partir de Go 1.27.3-X:nodwarf5. No editar.
package bufio
import io "io"
var ErrAdvanceTooFar error
var ErrBadReadCount error
var ErrBufferFull error
var ErrFinalToken error
var ErrInvalidUnreadByte error
var ErrInvalidUnreadRune error
var ErrNegativeAdvance error
var ErrNegativeCount error
var ErrTooLong error
const MaxScanTokenSize = 65536
func NewReadWriter(*Reader, *Writer) *ReadWriter
func NewReader(io.Reader) *Reader
func NewReaderSize(io.Reader, int) *Reader
func NewScanner(io.Reader) *Scanner
func NewWriter(io.Writer) *Writer
func NewWriterSize(io.Writer, int) *Writer
type ReadWriter struct{*Reader; *Writer}
type Reader struct{_ int}
func (*Reader) Size() int
func (*Reader) Reset(io.Reader)
func (*Reader) Peek(int) ([]byte, error)
func (*Reader) Discard(int) (int, error)
func (*Reader) Read([]byte) (int, error)
func (*Reader) ReadByte() (byte, error)
func (*Reader) UnreadByte() error
func (*Reader) ReadRune() (rune, int, error)
func (*Reader) UnreadRune() error
func (*Reader) Buffered() int
func (*Reader) ReadSlice(byte) ([]byte, error)
func (*Reader) ReadLine() ([]byte, bool, error)
func (*Reader) ReadBytes(byte) ([]byte, error)
func (*Reader) ReadString(byte) (string, error)
func (*Reader) WriteTo(io.Writer) (int64, error)
func ScanBytes([]byte, bool) (int, []byte, error)
func ScanLines([]byte, bool) (int, []byte, error)
func ScanRunes([]byte, bool) (int, []byte, error)
func ScanWords([]byte, bool) (int, []byte, error)
type Scanner struct{_ int}
func (*Scanner) Err() error
func (*Scanner) Bytes() []byte
func (*Scanner) Text() string
func (*Scanner) Scan() bool
func (*Scanner) Buffer([]byte, int)
func (*Scanner) Split(SplitFunc)
type SplitFunc func([]byte, bool) (int, []byte, error)
type Writer struct{_ int}
func (*Writer) Size() int
func (*Writer) Reset(io.Writer)
func (*Writer) Flush() error
func (*Writer) Available() int
func (*Writer) AvailableBuffer() []byte
func (*Writer) Buffered() int
func (*Writer) Write([]byte) (int, error)
func (*Writer) WriteByte(byte) error
func (*Writer) WriteRune(rune) (int, error)
func (*Writer) WriteString(string) (int, error)
func (*Writer) ReadFrom(io.Reader) (int64, error)
