"""Tipos de Go (spec §Types) y las relaciones entre ellos.

Cada tipo es un objeto: básicos, con nombre, punteros, slices, arreglos,
maps, canales, firmas, structs, interfaces, parámetros de tipo y tuplas
(los resultados de una llamada). Aquí están la identidad, el tipo
subyacente, la asignabilidad, la comparabilidad, la búsqueda de campos y
métodos, la implementación de interfaces y la sustitución de genéricos.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class Tipo:
    """Base de todos los tipos."""

    def subyacente(self) -> Tipo:
        """Tipo subyacente (spec §Underlying types); los tipos literales son su propio subyacente."""
        return self

    def __repr__(self) -> str:
        """Representación para depurar: la misma que en los mensajes."""
        return str(self)


# ---------------------------------------------------------------------------
# Básicos
# ---------------------------------------------------------------------------

class Basico(Tipo):
    """bool, string, los numéricos, sus versiones sin tipo, nil y el tipo inválido.

    `clase` agrupa los que se operan igual: bool, int, float, complex,
    string, nil o invalido. `canon` unifica los alias byte=uint8 y rune=int32.
    """

    def __init__(self, nombre: str, clase: str, bits: int = 0, sin_signo: bool = False,
                 sin_tipo: bool = False, canon: str | None = None):
        """Crea el tipo básico; `bits` es el tamaño de los numéricos."""
        self.nombre = nombre
        self.clase = clase
        self.bits = bits
        self.sin_signo = sin_signo
        self.sin_tipo = sin_tipo
        self.canon = canon or nombre

    def __str__(self) -> str:
        """El nombre tal como lo escribe Go (`untyped int` para las constantes sin tipo)."""
        return self.nombre


INVALIDO = Basico("inválido", "invalido")

BOOL = Basico("bool", "bool")
STRING = Basico("string", "string")
INT = Basico("int", "int", 64)
INT8 = Basico("int8", "int", 8)
INT16 = Basico("int16", "int", 16)
INT32 = Basico("int32", "int", 32)
INT64 = Basico("int64", "int", 64)
UINT = Basico("uint", "int", 64, True)
UINT8 = Basico("uint8", "int", 8, True)
UINT16 = Basico("uint16", "int", 16, True)
UINT32 = Basico("uint32", "int", 32, True)
UINT64 = Basico("uint64", "int", 64, True)
UINTPTR = Basico("uintptr", "int", 64, True)
BYTE = Basico("byte", "int", 8, True, canon="uint8")
RUNE = Basico("rune", "int", 32, canon="int32")
FLOAT32 = Basico("float32", "float", 32)
FLOAT64 = Basico("float64", "float", 64)
COMPLEX64 = Basico("complex64", "complex", 64)
COMPLEX128 = Basico("complex128", "complex", 128)

SIN_TIPO_BOOL = Basico("untyped bool", "bool", sin_tipo=True)
SIN_TIPO_INT = Basico("untyped int", "int", sin_tipo=True)
SIN_TIPO_RUNE = Basico("untyped rune", "int", sin_tipo=True)
SIN_TIPO_FLOAT = Basico("untyped float", "float", sin_tipo=True)
SIN_TIPO_COMPLEX = Basico("untyped complex", "complex", sin_tipo=True)
SIN_TIPO_STRING = Basico("untyped string", "string", sin_tipo=True)
SIN_TIPO_NIL = Basico("untyped nil", "nil", sin_tipo=True)

BASICOS = {t.nombre: t for t in (BOOL, STRING, INT, INT8, INT16, INT32, INT64, UINT, UINT8,
                                  UINT16, UINT32, UINT64, UINTPTR, BYTE, RUNE, FLOAT32,
                                  FLOAT64, COMPLEX64, COMPLEX128)}

# Orden de las constantes sin tipo: al operar dos, el resultado es el de mayor rango.
RANGO_SIN_TIPO = {SIN_TIPO_INT: 0, SIN_TIPO_RUNE: 1, SIN_TIPO_FLOAT: 2, SIN_TIPO_COMPLEX: 3}


def por_defecto(t: Tipo) -> Tipo:
    """Tipo que toma una constante sin tipo cuando el contexto no fija otro (spec §Constants)."""
    return {SIN_TIPO_BOOL: BOOL, SIN_TIPO_INT: INT, SIN_TIPO_RUNE: RUNE, SIN_TIPO_FLOAT: FLOAT64,
            SIN_TIPO_COMPLEX: COMPLEX128, SIN_TIPO_STRING: STRING}.get(t, t)


def sin_tipo(t: Tipo) -> bool:
    """True para las constantes sin tipo y nil."""
    return isinstance(t, Basico) and t.sin_tipo


def mostrar(t: Tipo) -> str:
    """Nombre del tipo para un mensaje: una constante sin tipo se muestra con su tipo por defecto.

    Así `var x int = "a"` dice 'string' y no 'untyped string', como en la Tabla 11.
    """
    if t is SIN_TIPO_NIL:
        return "nil"
    return str(por_defecto(t))


# ---------------------------------------------------------------------------
# Tipos compuestos
# ---------------------------------------------------------------------------

class Puntero(Tipo):
    """*T."""

    def __init__(self, base: Tipo):
        """Puntero a `base`."""
        self.base = base

    def __str__(self) -> str:
        """*T."""
        return f"*{self.base}"


class Slice(Tipo):
    """[]T."""

    def __init__(self, elem: Tipo):
        """Slice de `elem`."""
        self.elem = elem

    def __str__(self) -> str:
        """[]T."""
        return f"[]{self.elem}"


class Arreglo(Tipo):
    """[N]T; `largo` es None si la longitud no se pudo calcular."""

    def __init__(self, largo: int | None, elem: Tipo):
        """Arreglo de `largo` elementos de tipo `elem`."""
        self.largo = largo
        self.elem = elem

    def __str__(self) -> str:
        """[N]T."""
        return f"[{'?' if self.largo is None else self.largo}]{self.elem}"


class Map(Tipo):
    """map[K]V."""

    def __init__(self, clave: Tipo, valor: Tipo):
        """Map de `clave` a `valor`."""
        self.clave = clave
        self.valor = valor

    def __str__(self) -> str:
        """map[K]V."""
        return f"map[{self.clave}]{self.valor}"


class Canal(Tipo):
    """chan T, chan<- T (solo envía) o <-chan T (solo recibe)."""

    AMBOS, ENVIO, RECEPCION = "ambos", "envio", "recepcion"

    def __init__(self, elem: Tipo, direccion: str = "ambos"):
        """Canal de `elem` con su dirección."""
        self.elem = elem
        self.direccion = direccion

    def __str__(self) -> str:
        """chan T, chan<- T o <-chan T."""
        if self.direccion == Canal.ENVIO:
            return f"chan<- {self.elem}"
        if self.direccion == Canal.RECEPCION:
            return f"<-chan {self.elem}"
        elem = str(self.elem)
        return f"chan ({elem})" if elem.startswith("<-") else f"chan {elem}"


@dataclass
class Var:
    """Un parámetro, resultado o campo: nombre (puede ser "") y tipo."""
    nombre: str
    tipo: Tipo


class Firma(Tipo):
    """func(params) resultados; también la de un método (con receptor) o una función genérica."""

    def __init__(self, params: list[Var], resultados: list[Var], variadica: bool = False,
                 tparams: list[ParamTipo] | None = None):
        """Firma con sus parámetros, resultados y, si es genérica, sus parámetros de tipo."""
        self.params = params
        self.resultados = resultados
        self.variadica = variadica
        self.tparams = tparams or []

    def texto_params(self) -> str:
        """(int, ...string) sin nombres."""
        partes = []
        for i, p in enumerate(self.params):
            if self.variadica and i == len(self.params) - 1 and isinstance(p.tipo, Slice):
                partes.append(f"...{p.tipo.elem}")
            else:
                partes.append(str(p.tipo))
        return "(" + ", ".join(partes) + ")"

    def texto_resultados(self) -> str:
        """`T`, `(T1, T2)` o "" sin resultados."""
        if not self.resultados:
            return ""
        if len(self.resultados) == 1:
            return " " + str(self.resultados[0].tipo)
        return " (" + ", ".join(str(r.tipo) for r in self.resultados) + ")"

    def __str__(self) -> str:
        """func(int) (int, error)."""
        return "func" + self.texto_params() + self.texto_resultados()


@dataclass
class Campo:
    """Campo de un struct; uno embebido se llama como su tipo."""
    nombre: str
    tipo: Tipo
    embebido: bool = False
    linea: int = 0
    tag: str = ""  # forma parte de la identidad del struct


class Struct(Tipo):
    """struct{...}."""

    def __init__(self, campos: list[Campo]):
        """Struct con sus campos en orden."""
        self.campos = campos

    def __str__(self) -> str:
        """struct{a int; T}."""
        partes = [str(c.tipo) if c.embebido else f"{c.nombre} {c.tipo}" for c in self.campos]
        return "struct{" + "; ".join(partes) + "}"


@dataclass
class Termino:
    """Un término de una restricción: T, o ~T (todo tipo cuyo subyacente es T)."""
    tilde: bool
    tipo: Tipo

    def __str__(self) -> str:
        """~T o T."""
        return ("~" if self.tilde else "") + str(self.tipo)


class Interfaz(Tipo):
    """interface{...}: métodos, interfaces embebidas y uniones de términos.

    Se completa de forma perezosa (las interfaces embebidas pueden
    declararse después): `metodos_todos()` y `terminos()` dan el conjunto de
    métodos y el conjunto de tipos (None = todos los tipos).
    """

    def __init__(self, metodos: dict[str, Firma] | None = None, embebidos: list[Tipo] | None = None,
                 uniones: list[list[Termino]] | None = None, comparable: bool = False):
        """Interfaz con sus elementos tal como se escribieron."""
        self.metodos = metodos or {}
        self.embebidos = embebidos or []
        self.uniones = uniones or []
        self.es_comparable = comparable
        self._completa = None
        self.implicita = False  # `[T ~int]`: restricción sin interface{}

    def _completar(self, _profundidad: int = 0):
        """Junta los métodos y términos propios con los de las interfaces embebidas."""
        if self._completa is not None:
            return self._completa
        if _profundidad > _MAX_PROFUNDIDAD:
            return {}, None, False  # crece sin fin (interface{ B[*T] } dentro de B): se reporta al declararlo
        self._completa = ({}, None, False)  # corta ciclos (interface que se embebe a sí misma)
        metodos = dict(self.metodos)
        terminos: list[Termino] | None = None
        comparable = self.es_comparable
        # Un tipo embebido que todavía se está resolviendo deja la interfaz incompleta: no se guarda.
        incompleta = any(isinstance(e, Nombrado) and e._sub is None for e in self.embebidos)
        for u in self.uniones:
            expandida = _expandir_union(u)
            if expandida is not None:
                terminos = intersecar(terminos, expandida)
        for e in self.embebidos:
            sub = e.subyacente()
            if isinstance(sub, Interfaz):
                m, t, c = sub._completar(_profundidad + 1)
                for nombre, firma in m.items():
                    metodos.setdefault(nombre, firma)
                if t is not None:
                    terminos = intersecar(terminos, t)
                comparable = comparable or c
            elif sub is not INVALIDO:
                terminos = intersecar(terminos, [Termino(False, e)])
        completa = (metodos, terminos, comparable)
        self._completa = None if incompleta else completa
        return completa

    def metodos_todos(self) -> dict[str, Firma]:
        """Conjunto de métodos, con los de las interfaces embebidas."""
        return self._completar()[0]

    def terminos(self) -> list[Termino] | None:
        """Conjunto de tipos como lista de términos; None si admite cualquier tipo."""
        return self._completar()[1]

    def comparable(self) -> bool:
        """True si embebe `comparable` (solo como restricción)."""
        return self._completar()[2]

    def es_restriccion(self) -> bool:
        """True si solo sirve como restricción: tiene términos o `comparable`."""
        return self.terminos() is not None or self.comparable()

    def vacia(self) -> bool:
        """interface{} / any: la implementan todos los tipos."""
        return not self.metodos_todos() and not self.es_restriccion()

    def __str__(self) -> str:
        """interface{ M(); ~int | string }, o `any` si está vacía."""
        if self.implicita and self.uniones:
            return " | ".join(str(t) for t in self.uniones[0])
        partes = [str(e) for e in self.embebidos]
        partes += [" | ".join(str(t) for t in u) for u in self.uniones]
        partes += [n + str(f)[4:] for n, f in self.metodos.items()]
        if self.es_comparable:
            partes.append("comparable")
        return "interface{" + "; ".join(partes) + "}" if partes else "interface{}"


def _expandir_union(union: list[Termino]) -> list[Termino] | None:
    """Reemplaza las interfaces de una unión (`A | B` con A y B interfaces) por sus términos.

    None si alguna admite cualquier tipo (la unión entonces no restringe).
    """
    salida: list[Termino] = []
    for t in union:
        sub = t.tipo.subyacente() if not t.tilde else None
        if isinstance(sub, Interfaz):
            interna = sub.terminos()
            if interna is None:
                return None
            salida += interna
        else:
            salida.append(t)
    return salida


def intersecar(a: list[Termino] | None, b: list[Termino]) -> list[Termino]:
    """Intersección de dos conjuntos de tipos dados como términos (None = todos)."""
    if a is None:
        return list(b)
    salida = []
    for x in a:
        for y in b:
            if x.tilde and y.tilde:
                if identicos(x.tipo.subyacente(), y.tipo.subyacente()):
                    salida.append(x)
            elif x.tilde:
                if identicos(x.tipo.subyacente(), y.tipo.subyacente()):
                    salida.append(y)
            elif y.tilde:
                if identicos(x.tipo.subyacente(), y.tipo.subyacente()):
                    salida.append(x)
            elif identicos(x.tipo, y.tipo):
                salida.append(x)
    return salida


class Tupla(Tipo):
    """Los varios resultados de una llamada: (T1, T2)."""

    def __init__(self, tipos: list[Tipo]):
        """Tupla con los tipos de cada valor."""
        self.tipos = tipos

    def __str__(self) -> str:
        """(T1, T2)."""
        return "(" + ", ".join(str(t) for t in self.tipos) + ")"


class ParamTipo(Tipo):
    """Un parámetro de tipo de un genérico: T en `func f[T any]`."""

    def __init__(self, nombre: str, restriccion: Tipo | None = None):
        """Parámetro `nombre`; la restricción se fija después de resolverla."""
        self.nombre = nombre
        self.restriccion = restriccion or Interfaz()

    def interfaz(self) -> Interfaz:
        """La restricción como interfaz."""
        sub = self.restriccion.subyacente()
        return sub if isinstance(sub, Interfaz) else Interfaz()

    def subyacente(self) -> Tipo:
        """El subyacente de un parámetro de tipo es su restricción (como en go/types)."""
        return self.interfaz()

    def __str__(self) -> str:
        """El nombre del parámetro."""
        return self.nombre


class Nombrado(Tipo):
    """Tipo definido con `type T ...` (o predeclarado como error), quizá genérico o instanciado.

    El subyacente se fija al resolver la declaración, o se calcula al pedirlo
    en una instancia (`Lista[int]` sustituye T por int en el de `Lista`).
    """

    def __init__(self, nombre: str, paquete: str = "", subyacente: Tipo | None = None):
        """Tipo `nombre` del `paquete` ("" para el programa)."""
        self.nombre = nombre
        self.paquete = paquete
        self._sub = subyacente
        self.metodos: dict[str, object] = {}  # nombre -> Objeto de la función
        self.tparams: list[ParamTipo] = []
        self.targs: list[Tipo] = []
        self.origen: Nombrado | None = None
        self.desplegando = 0  # instancias de este genérico cuyo subyacente se está calculando
        self.resolver = None  # se llama para resolver el subyacente de un tipo declarado después

    def subyacente(self) -> Tipo:
        """Subyacente, siguiendo una cadena de tipos con nombre (type A B)."""
        if self._sub is None and self.resolver is not None:
            resolver, self.resolver = self.resolver, None
            resolver()
        if self._sub is None and self.origen is not None:
            if self.origen.desplegando > _MAX_PROFUNDIDAD:
                return INVALIDO  # type N[P any] M[P]; type M[P any] N[P]: no termina, se reporta al declararlo
            self.origen.desplegando += 1
            try:
                return self._subyacente_instancia()
            finally:
                self.origen.desplegando -= 1
        return self._final()

    def _subyacente_instancia(self) -> Tipo:
        """Subyacente de `Lista[int]`: el del genérico con sus parámetros sustituidos."""
        if self._sub is None:
            sub_origen = self.origen.subyacente()
            if self.origen._sub is None:
                return INVALIDO  # el genérico se está resolviendo: se calcula en el próximo pedido
            self._sub = sustituir(sub_origen, dict(zip(self.origen.tparams, self.targs)))
        return self._final()

    def _final(self) -> Tipo:
        """Sigue la cadena de tipos con nombre hasta uno literal o básico."""
        if self._sub is None:
            return INVALIDO
        sub = self._sub
        visto = set()
        while isinstance(sub, Nombrado) and id(sub) not in visto:
            visto.add(id(sub))
            sub = sub._sub if sub._sub is not None else sub.subyacente()
        return sub if not isinstance(sub, Nombrado) else INVALIDO

    def fijar(self, sub: Tipo) -> None:
        """Fija el tipo que define (el de la derecha en `type T ...`)."""
        self._sub = sub

    def base(self) -> Nombrado:
        """El genérico de origen de una instancia, o el mismo tipo."""
        return self.origen or self

    def metodo(self, nombre: str):
        """Objeto del método `nombre` declarado para este tipo (o su genérico), o None."""
        return self.base().metodos.get(nombre)

    def __str__(self) -> str:
        """Persona, time.Duration o Lista[int]."""
        texto = f"{self.paquete}.{self.nombre}" if self.paquete else self.nombre
        if self.targs:
            texto += "[" + ", ".join(str(t) for t in self.targs) + "]"
        return texto


# ---------------------------------------------------------------------------
# Identidad y propiedades
# ---------------------------------------------------------------------------

def identicos(a: Tipo, b: Tipo, _pares: set | None = None) -> bool:
    """Identidad de tipos (spec §Type identity)."""
    if a is b:
        return True
    if isinstance(a, Interfaz) and isinstance(b, Interfaz):
        # Interfaces que se nombran a sí mismas en sus métodos: un par ya en curso se da por idéntico.
        _pares = _pares if _pares is not None else set()
        if (id(a), id(b)) in _pares:
            return True
        _pares.add((id(a), id(b)))
        return _interfaces_identicas(a, b, _pares)
    if isinstance(a, Basico) and isinstance(b, Basico):
        return a.canon == b.canon and a.sin_tipo == b.sin_tipo
    if isinstance(a, Nombrado) and isinstance(b, Nombrado):
        return (a.base() is b.base() and len(a.targs) == len(b.targs)
                and all(identicos(x, y) for x, y in zip(a.targs, b.targs)))
    if type(a) is not type(b) and not (isinstance(a, Interfaz) and isinstance(b, Interfaz)):
        return False
    if isinstance(a, Puntero):
        return identicos(a.base, b.base)
    if isinstance(a, Slice):
        return identicos(a.elem, b.elem)
    if isinstance(a, Arreglo):
        return (a.largo is None or b.largo is None or a.largo == b.largo) and identicos(a.elem, b.elem)
    if isinstance(a, Map):
        return identicos(a.clave, b.clave) and identicos(a.valor, b.valor)
    if isinstance(a, Canal):
        return a.direccion == b.direccion and identicos(a.elem, b.elem)
    if isinstance(a, Firma):
        return (a.variadica == b.variadica and len(a.params) == len(b.params)
                and len(a.resultados) == len(b.resultados)
                and all(identicos(x.tipo, y.tipo) for x, y in zip(a.params, b.params))
                and all(identicos(x.tipo, y.tipo) for x, y in zip(a.resultados, b.resultados)))
    if isinstance(a, Struct):
        return (len(a.campos) == len(b.campos)
                and all(x.nombre == y.nombre and x.embebido == y.embebido and x.tag == y.tag
                        and identicos(x.tipo, y.tipo)
                        for x, y in zip(a.campos, b.campos)))
    if isinstance(a, Tupla):
        return len(a.tipos) == len(b.tipos) and all(identicos(x, y) for x, y in zip(a.tipos, b.tipos))
    return False


def _interfaces_identicas(a: Interfaz, b: Interfaz, pares: set) -> bool:
    """Mismos métodos con firmas idénticas, mismo conjunto de tipos y misma comparabilidad."""
    ma, mb = a.metodos_todos(), b.metodos_todos()
    if ma.keys() != mb.keys() or not all(_firmas_identicas(ma[k], mb[k], pares) for k in ma):
        return False
    ta, tb = a.terminos(), b.terminos()
    if (ta is None) != (tb is None):
        return False
    if ta is not None and len(ta) != len(tb):
        return False
    return a.comparable() == b.comparable()


def _firmas_identicas(a: Firma, b: Firma, pares: set) -> bool:
    """Identidad de dos firmas de métodos, pasando el registro de interfaces en curso."""
    return (a.variadica == b.variadica and len(a.params) == len(b.params)
            and len(a.resultados) == len(b.resultados)
            and all(_identicos_con(x.tipo, y.tipo, pares) for x, y in zip(a.params + a.resultados,
                                                                           b.params + b.resultados)))


def _identicos_con(a: Tipo, b: Tipo, pares: set) -> bool:
    """identicos() que sigue el registro de interfaces dentro de punteros, slices y otras interfaces."""
    if isinstance(a, Interfaz) and isinstance(b, Interfaz):
        return identicos(a, b, pares)
    return identicos(a, b)


def es_nombrado(t: Tipo) -> bool:
    """Tipos con nombre según la spec: predeclarados, definidos y parámetros de tipo."""
    return isinstance(t, (Nombrado, ParamTipo)) or (isinstance(t, Basico) and not t.sin_tipo)


def invalido(t: Tipo | None) -> bool:
    """True si el tipo no se pudo determinar (ya se reportó o no se conoce)."""
    return t is None or t is INVALIDO


def terminos_de(t: Tipo) -> list[Termino] | None:
    """Conjunto de tipos de un parámetro de tipo; None si admite cualquiera."""
    if isinstance(t, ParamTipo):
        return t.interfaz().terminos()
    return [Termino(False, t)]


def todos_cumplen(t: Tipo, prueba) -> bool:
    """`prueba(subyacente)` vale para t o, si es un parámetro de tipo, para cada tipo de su conjunto."""
    if isinstance(t, ParamTipo):
        terminos = t.interfaz().terminos()
        return bool(terminos) and all(prueba(x.tipo.subyacente()) for x in terminos)
    return prueba(t.subyacente())


def nucleo(t: Tipo) -> Tipo | None:
    """El subyacente, o el común a todo el conjunto de tipos de un parámetro de tipo.

    Varios canales con el mismo elemento se resumen en uno que solo puede lo
    que pueden todos: `chan int | <-chan int` recibe pero no envía (spec
    §Send statements, §Receive operator).
    """
    if not isinstance(t, ParamTipo):
        return t.subyacente()
    terminos = t.interfaz().terminos()
    if not terminos:
        return None
    primero = terminos[0].tipo.subyacente()
    subs = [x.tipo.subyacente() for x in terminos]
    if all(identicos(s, primero) for s in subs[1:]):
        return primero
    if all(isinstance(s, Canal) and identicos(s.elem, primero.elem) for s in subs):
        direcciones = {s.direccion for s in subs} - {Canal.AMBOS}
        return Canal(primero.elem, direcciones.pop()) if len(direcciones) == 1 else None
    return None


def es_clase(t: Tipo, *clases: str) -> bool:
    """True si el subyacente (o todo el conjunto de un parámetro de tipo) es básico de esas clases."""
    return todos_cumplen(t, lambda s: isinstance(s, Basico) and s.clase in clases)


def es_entero(t: Tipo) -> bool:
    """Enteros, con o sin signo (también las runas)."""
    return es_clase(t, "int")


def es_numerico(t: Tipo) -> bool:
    """Enteros, flotantes y complejos."""
    return es_clase(t, "int", "float", "complex")


def es_string(t: Tipo) -> bool:
    """string o un tipo cuyo subyacente es string."""
    return es_clase(t, "string")


def es_bool(t: Tipo) -> bool:
    """bool o un tipo cuyo subyacente es bool."""
    return es_clase(t, "bool")


def es_interfaz(t: Tipo) -> bool:
    """Interfaz que no es un parámetro de tipo."""
    return not isinstance(t, ParamTipo) and isinstance(t.subyacente(), Interfaz)


def ordenado(t: Tipo) -> bool:
    """Se puede usar con < <= > >=: enteros, flotantes y strings."""
    return es_clase(t, "int", "float", "string")


def comparable(t: Tipo, vistos=None) -> bool:
    """Se puede usar con == y != (spec §Comparison operators)."""
    vistos = vistos or set()
    if id(t) in vistos:
        return True
    vistos = vistos | {id(t)}
    if isinstance(t, ParamTipo):
        i = t.interfaz()
        if i.comparable():
            return True
        terminos = i.terminos()
        return bool(terminos) and all(comparable(x.tipo, vistos) for x in terminos)
    s = t.subyacente()
    if isinstance(s, Basico):
        return s.clase != "nil"
    if isinstance(s, (Puntero, Canal, Interfaz)):
        return True
    if isinstance(s, Struct):
        return all(comparable(c.tipo, vistos) for c in s.campos)
    if isinstance(s, Arreglo):
        return comparable(s.elem, vistos)
    return False


def admite_nil(t: Tipo) -> bool:
    """Tipos cuyo valor cero es nil: punteros, funciones, slices, maps, canales e interfaces."""
    if isinstance(t, ParamTipo):
        # nil vale para un parámetro de tipo si vale para cada tipo de su conjunto.
        terminos = t.interfaz().terminos()
        return bool(terminos) and all(admite_nil(x.tipo) for x in terminos)
    return isinstance(t.subyacente(), (Puntero, Firma, Slice, Map, Canal, Interfaz)) \
        or t.subyacente() is SIN_TIPO_NIL


# ---------------------------------------------------------------------------
# Campos y métodos (spec §Selectors, §Method sets)
# ---------------------------------------------------------------------------

# Niveles de campos embebidos que se recorren como mucho.
_MAX_PROFUNDIDAD = 40


@dataclass
class Miembro:
    """Resultado de buscar `x.nombre`: un campo o un método.

    `indirecto`: se llegó a través de un puntero (así un método de receptor
    *T sirve). `ambiguo`: hay más de uno a la misma profundidad.
    """
    clase: str  # "campo" o "metodo"
    tipo: Tipo | None = None
    objeto: object = None
    indirecto: bool = False
    ambiguo: bool = False
    receptor_puntero: bool = False
    de_interfaz: bool = False
    ruta: list[int] = field(default_factory=list)


def buscar_miembro(t: Tipo, nombre: str, obtener_firma) -> Miembro | None:
    """Busca el campo o método `nombre` en t, siguiendo los campos embebidos por profundidad.

    `obtener_firma(objeto)` resuelve la firma de un método declarado.
    """
    indirecto = solo_campos = False
    if isinstance(t, Puntero) and isinstance(t.base.subyacente(), Interfaz):
        return None  # un puntero a interfaz no tiene métodos (y casi siempre es un error)
    if isinstance(t, Puntero) and isinstance(t.base, Nombrado):
        t, indirecto = t.base, True
    elif isinstance(t.subyacente(), Puntero) and not isinstance(t, ParamTipo):
        # Un tipo con nombre que es un puntero (type P *T) tiene los campos de T, no sus métodos.
        solo_campos = isinstance(t, Nombrado)
        t, indirecto = t.subyacente().base, True
    if isinstance(t, ParamTipo):
        firma = t.interfaz().metodos_todos().get(nombre)
        if firma is not None:
            return Miembro("metodo", firma, de_interfaz=True)
        # Los campos no: x.f no vale aunque todos los tipos del conjunto tengan el campo f.
        return None
    nivel = [(t, indirecto, [])]
    vistos: list[Nombrado] = []
    while nivel:
        encontrados: list[Miembro] = []
        siguiente = []
        # Cada instancia de un genérico es un objeto nuevo: se comparan por identidad de tipos, y la
        # profundidad se acota por si crecen sin fin (type G[P any] struct{ *G[*P] }).
        previos = len(vistos)
        for actual, ind, ruta in nivel if len(nivel[0][2]) < _MAX_PROFUNDIDAD else []:
            if isinstance(actual, Nombrado):
                if any(identicos(actual, v) for v in vistos[:previos]):
                    continue
                vistos.append(actual)
                obj = None if solo_campos else actual.metodo(nombre)
                if obj is not None:
                    firma = obtener_firma(obj, actual)
                    encontrados.append(Miembro("metodo", firma, obj, ind,
                                               receptor_puntero=getattr(obj, "receptor_puntero", False),
                                               ruta=ruta))
                    continue
            sub = actual.subyacente()
            if isinstance(sub, Struct):
                for i, c in enumerate(sub.campos):
                    if c.nombre == nombre:
                        encontrados.append(Miembro("campo", c.tipo, c, ind, ruta=ruta + [i]))
                    elif c.embebido:
                        emb, emb_ind = c.tipo, ind
                        if isinstance(emb, Puntero):
                            emb, emb_ind = emb.base, True
                        siguiente.append((emb, emb_ind, ruta + [i]))
            elif isinstance(sub, Interfaz) and not solo_campos:
                firma = sub.metodos_todos().get(nombre)
                if firma is not None:
                    encontrados.append(Miembro("metodo", firma, None, ind, de_interfaz=True, ruta=ruta))
        if len(encontrados) == 1:
            return encontrados[0]
        if len(encontrados) > 1:
            m = encontrados[0]
            m.ambiguo = True
            return m
        nivel = siguiente
    return None


def falta_para_implementar(t: Tipo, i: Interfaz, obtener_firma) -> str | None:
    """Explica por qué t no implementa i, o None si la implementa (spec §Implementing an interface)."""
    for nombre, esperada in sorted(i.metodos_todos().items()):
        if nombre == "_":
            continue  # un método _ no se puede llamar ni implementar: ya se reportó al declararlo
        m = buscar_miembro(t, nombre, obtener_firma)
        if m is None or m.clase != "metodo":
            return f"le falta el método {nombre}"
        if m.ambiguo:
            return f"el método {nombre} es ambiguo"
        if m.receptor_puntero and not m.indirecto and not isinstance(t, Puntero):
            return f"el método {nombre} tiene receptor puntero (*{t}): usa &valor"
        if m.tipo is not None and m.tipo.tparams:
            return f"el método {nombre} es genérico y el de la interfaz no"
        if m.tipo is not None and not identicos(m.tipo, esperada) and not _con_invalido(m.tipo):
            return f"el método {nombre} tiene la firma {m.tipo}, pero se espera {esperada}"
    terminos = i.terminos()
    if terminos is not None:
        candidatos = terminos_de(t)
        if candidatos is None or not all(
                any(_en_termino(c.tipo, x) for x in terminos) for c in candidatos):
            return f"{t} no está en {' | '.join(str(x) for x in terminos)}"
    if i.comparable() and not comparable(t):
        return f"{t} no es comparable"
    return None


def _con_invalido(f: Firma) -> bool:
    """Una firma con un tipo que no se pudo resolver (ya se reportó): no se compara."""
    return any(v.tipo is INVALIDO for v in f.params + f.resultados)


def _en_termino(t: Tipo, termino: Termino) -> bool:
    """True si t pertenece al conjunto de tipos del término."""
    if termino.tilde:
        return identicos(t.subyacente(), termino.tipo.subyacente())
    return identicos(t, termino.tipo)


# ---------------------------------------------------------------------------
# Genéricos: sustitución de parámetros de tipo
# ---------------------------------------------------------------------------

def sustituir(t: Tipo, mapa: dict) -> Tipo:
    """Reemplaza los parámetros de tipo de `t` según `mapa` (ParamTipo -> Tipo)."""
    if not mapa:
        return t
    if isinstance(t, ParamTipo):
        return mapa.get(t, t)
    if isinstance(t, Puntero):
        return Puntero(sustituir(t.base, mapa))
    if isinstance(t, Slice):
        return Slice(sustituir(t.elem, mapa))
    if isinstance(t, Arreglo):
        return Arreglo(t.largo, sustituir(t.elem, mapa))
    if isinstance(t, Map):
        return Map(sustituir(t.clave, mapa), sustituir(t.valor, mapa))
    if isinstance(t, Canal):
        return Canal(sustituir(t.elem, mapa), t.direccion)
    if isinstance(t, Firma):
        propios = [p for p in (t.tparams or []) if p not in mapa]
        if any(contiene_param(p.restriccion) for p in propios):
            # func (G[F]) m[P *F](P): en G[int], P es otro parámetro, con la restricción *int.
            nuevos = [ParamTipo(p.nombre) for p in propios]
            mapa = {**mapa, **dict(zip(propios, nuevos))}
            for p, nuevo in zip(propios, nuevos):
                nuevo.restriccion = sustituir(p.restriccion, mapa)
            propios = nuevos
        return Firma([Var(p.nombre, sustituir(p.tipo, mapa)) for p in t.params],
                     [Var(r.nombre, sustituir(r.tipo, mapa)) for r in t.resultados], t.variadica, propios)
    if isinstance(t, Struct):
        return Struct([Campo(c.nombre, sustituir(c.tipo, mapa), c.embebido, c.linea, c.tag) for c in t.campos])
    if isinstance(t, Interfaz):
        nueva = Interfaz({n: sustituir(f, mapa) for n, f in t.metodos.items()},
                         [sustituir(e, mapa) for e in t.embebidos],
                         [[Termino(x.tilde, sustituir(x.tipo, mapa)) for x in u] for u in t.uniones],
                         t.es_comparable)
        nueva.implicita = t.implicita
        return nueva
    if isinstance(t, Tupla):
        return Tupla([sustituir(x, mapa) for x in t.tipos])
    if isinstance(t, Nombrado) and t.targs:
        return instanciar(t.base(), [sustituir(a, mapa) for a in t.targs])
    return t


def instanciar(generico: Nombrado, targs: list[Tipo]) -> Nombrado:
    """`Lista[int]`: un Nombrado nuevo cuyo subyacente se calcula sustituyendo al pedirlo."""
    inst = Nombrado(generico.nombre, generico.paquete)
    inst.origen = generico
    inst.targs = targs
    return inst


def sin_tags(t: Tipo) -> Tipo:
    """El mismo tipo sin los tags de sus structs (las conversiones los ignoran, spec §Conversions)."""
    if isinstance(t, Struct):
        return Struct([Campo(c.nombre, sin_tags(c.tipo), c.embebido, c.linea) for c in t.campos])
    if isinstance(t, Puntero):
        return Puntero(sin_tags(t.base))
    if isinstance(t, Slice):
        return Slice(sin_tags(t.elem))
    if isinstance(t, Arreglo):
        return Arreglo(t.largo, sin_tags(t.elem))
    if isinstance(t, Map):
        return Map(sin_tags(t.clave), sin_tags(t.valor))
    if isinstance(t, Canal):
        return Canal(sin_tags(t.elem), t.direccion)
    if isinstance(t, Firma):
        return Firma([Var(p.nombre, sin_tags(p.tipo)) for p in t.params],
                     [Var(r.nombre, sin_tags(r.tipo)) for r in t.resultados], t.variadica, t.tparams)
    return t


def contiene_param(t: Tipo, vistos=None) -> bool:
    """True si `t` menciona algún parámetro de tipo (no se puede evaluar hasta instanciar)."""
    vistos = vistos or set()
    if id(t) in vistos:
        return False
    vistos.add(id(t))
    if isinstance(t, ParamTipo):
        return True
    if isinstance(t, Nombrado):
        return any(contiene_param(a, vistos) for a in t.targs)
    hijos = []
    if isinstance(t, (Puntero,)):
        hijos = [t.base]
    elif isinstance(t, (Slice, Arreglo, Canal)):
        hijos = [t.elem]
    elif isinstance(t, Map):
        hijos = [t.clave, t.valor]
    elif isinstance(t, Firma):
        hijos = [v.tipo for v in t.params + t.resultados]
    elif isinstance(t, Struct):
        hijos = [c.tipo for c in t.campos]
    elif isinstance(t, Tupla):
        hijos = t.tipos
    elif isinstance(t, Interfaz):
        hijos = [*t.metodos.values(), *t.embebidos, *(x.tipo for u in t.uniones for x in u)]
    return any(contiene_param(h, vistos) for h in hijos)
