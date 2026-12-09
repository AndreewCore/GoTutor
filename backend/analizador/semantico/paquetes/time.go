// Generado por herramientas/stubs a partir de Go 1.27.3-X:nodwarf5. No editar.
package time
const ANSIC = "Mon Jan _2 15:04:05 2006"
func After(Duration) <-chan Time
func AfterFunc(Duration, func()) *Timer
const April Month = 4
const August Month = 8
func Date(int, Month, int, int, int, int, int, *Location) Time
const DateOnly = "2006-01-02"
const DateTime = "2006-01-02 15:04:05"
const December Month = 12
type Duration int64
func (Duration) String() string
func (Duration) Nanoseconds() int64
func (Duration) Microseconds() int64
func (Duration) Milliseconds() int64
func (Duration) Seconds() float64
func (Duration) Minutes() float64
func (Duration) Hours() float64
func (Duration) Truncate(Duration) Duration
func (Duration) Round(Duration) Duration
func (Duration) Abs() Duration
const February Month = 2
func FixedZone(string, int) *Location
const Friday Weekday = 5
const Hour Duration = 3600000000000
const January Month = 1
const July Month = 7
const June Month = 6
const Kitchen = "3:04PM"
const Layout = "01/02 03:04:05PM '06 -0700"
func LoadLocation(string) (*Location, error)
func LoadLocationFromTZData(string, []byte) (*Location, error)
var Local *Location
type Location struct{_ int}
func (*Location) String() string
const March Month = 3
const May Month = 5
const Microsecond Duration = 1000
const Millisecond Duration = 1000000
const Minute Duration = 60000000000
const Monday Weekday = 1
type Month int
func (Month) String() string
const Nanosecond Duration = 1
func NewTicker(Duration) *Ticker
func NewTimer(Duration) *Timer
const November Month = 11
func Now() Time
const October Month = 10
func Parse(string, string) (Time, error)
func ParseDuration(string) (Duration, error)
type ParseError struct{Layout string; Value string; LayoutElem string; ValueElem string; Message string}
func (*ParseError) Error() string
func ParseInLocation(string, string, *Location) (Time, error)
const RFC1123 = "Mon, 02 Jan 2006 15:04:05 MST"
const RFC1123Z = "Mon, 02 Jan 2006 15:04:05 -0700"
const RFC3339 = "2006-01-02T15:04:05Z07:00"
const RFC3339Nano = "2006-01-02T15:04:05.999999999Z07:00"
const RFC822 = "02 Jan 06 15:04 MST"
const RFC822Z = "02 Jan 06 15:04 -0700"
const RFC850 = "Monday, 02-Jan-06 15:04:05 MST"
const RubyDate = "Mon Jan 02 15:04:05 -0700 2006"
const Saturday Weekday = 6
const Second Duration = 1000000000
const September Month = 9
func Since(Time) Duration
func Sleep(Duration)
const Stamp = "Jan _2 15:04:05"
const StampMicro = "Jan _2 15:04:05.000000"
const StampMilli = "Jan _2 15:04:05.000"
const StampNano = "Jan _2 15:04:05.000000000"
const Sunday Weekday = 0
const Thursday Weekday = 4
func Tick(Duration) <-chan Time
type Ticker struct{C <-chan Time; _ int}
func (*Ticker) Stop()
func (*Ticker) Reset(Duration)
type Time struct{_ int}
func (Time) String() string
func (Time) GoString() string
func (Time) Format(string) string
func (Time) AppendFormat([]byte, string) []byte
func (Time) IsZero() bool
func (Time) After(Time) bool
func (Time) Before(Time) bool
func (Time) Compare(Time) int
func (Time) Equal(Time) bool
func (Time) Date() (int, Month, int)
func (Time) Year() int
func (Time) Month() Month
func (Time) Day() int
func (Time) Weekday() Weekday
func (Time) ISOWeek() (int, int)
func (Time) Clock() (int, int, int)
func (Time) Hour() int
func (Time) Minute() int
func (Time) Second() int
func (Time) Nanosecond() int
func (Time) YearDay() int
func (Time) Add(Duration) Time
func (Time) Sub(Time) Duration
func (Time) AddDate(int, int, int) Time
func (Time) UTC() Time
func (Time) Local() Time
func (Time) In(*Location) Time
func (Time) Location() *Location
func (Time) Zone() (string, int)
func (Time) ZoneBounds() (Time, Time)
func (Time) Unix() int64
func (Time) UnixMilli() int64
func (Time) UnixMicro() int64
func (Time) UnixNano() int64
func (Time) AppendBinary([]byte) ([]byte, error)
func (Time) MarshalBinary() ([]byte, error)
func (*Time) UnmarshalBinary([]byte) error
func (Time) GobEncode() ([]byte, error)
func (*Time) GobDecode([]byte) error
func (Time) MarshalJSON() ([]byte, error)
func (*Time) UnmarshalJSON([]byte) error
func (Time) AppendText([]byte) ([]byte, error)
func (Time) MarshalText() ([]byte, error)
func (*Time) UnmarshalText([]byte) error
func (Time) IsDST() bool
func (Time) Truncate(Duration) Time
func (Time) Round(Duration) Time
const TimeOnly = "15:04:05"
type Timer struct{C <-chan Time; _ int}
func (*Timer) Stop() bool
func (*Timer) Reset(Duration) bool
const Tuesday Weekday = 2
var UTC *Location
func Unix(int64, int64) Time
const UnixDate = "Mon Jan _2 15:04:05 MST 2006"
func UnixMicro(int64) Time
func UnixMilli(int64) Time
func Until(Time) Duration
const Wednesday Weekday = 3
type Weekday int
func (Weekday) String() string
