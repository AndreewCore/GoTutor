// Generado por herramientas/stubs a partir de Go 1.27.3-X:nodwarf5. No editar.
package sync
type Cond struct{L Locker; _ int}
func (*Cond) Wait()
func (*Cond) Signal()
func (*Cond) Broadcast()
type Locker interface{ Lock(); Unlock() }
type Map struct{_ int}
func (*Map) Load(any) (any, bool)
func (*Map) Store(any, any)
func (*Map) Clear()
func (*Map) LoadOrStore(any, any) (any, bool)
func (*Map) LoadAndDelete(any) (any, bool)
func (*Map) Delete(any)
func (*Map) Swap(any, any) (any, bool)
func (*Map) CompareAndSwap(any, any, any) (bool)
func (*Map) CompareAndDelete(any, any) (bool)
func (*Map) Range(func(any, any) bool)
type Mutex struct{_ int}
func (*Mutex) Lock()
func (*Mutex) TryLock() bool
func (*Mutex) Unlock()
func NewCond(Locker) *Cond
type Once struct{_ int}
func (*Once) Do(func())
func OnceFunc(func()) func()
func OnceValue[T any](func() T) func() T
func OnceValues[T1 any, T2 any](func() (T1, T2)) func() (T1, T2)
type Pool struct{New func() any; _ int}
func (*Pool) Put(any)
func (*Pool) Get() any
type RWMutex struct{_ int}
func (*RWMutex) RLock()
func (*RWMutex) TryRLock() bool
func (*RWMutex) RUnlock()
func (*RWMutex) Lock()
func (*RWMutex) TryLock() bool
func (*RWMutex) Unlock()
func (*RWMutex) RLocker() Locker
type WaitGroup struct{_ int}
func (*WaitGroup) Add(int)
func (*WaitGroup) Done()
func (*WaitGroup) Wait()
func (*WaitGroup) Go(func())
