// Generado por herramientas/stubs a partir de Go 1.27.3-X:nodwarf5. No editar.
package utf8
func AppendRune([]byte, rune) []byte
func DecodeLastRune([]byte) (rune, int)
func DecodeLastRuneInString(string) (rune, int)
func DecodeRune([]byte) (rune, int)
func DecodeRuneInString(string) (rune, int)
func EncodeRune([]byte, rune) int
func FullRune([]byte) bool
func FullRuneInString(string) bool
const MaxRune = 1114111
func RuneCount([]byte) int
func RuneCountInString(string) (int)
const RuneError = 65533
func RuneLen(rune) int
const RuneSelf = 128
func RuneStart(byte) bool
const UTFMax = 4
func Valid([]byte) bool
func ValidRune(rune) bool
func ValidString(string) bool
