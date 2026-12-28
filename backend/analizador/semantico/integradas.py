"""Funciones integradas (spec §Built-in functions): len, cap, append, make, new, copy, delete..."""

from __future__ import annotations

from ..modelos import Nodo
from . import constantes as C
from . import expresiones as E
from . import nucleo as N
from . import tipos as T
from .nucleo import reportar
from .universo import ANY

# Cantidad de argumentos (mínimo, máximo; None = sin máximo) de cada integrada.
_ARGUMENTOS = {
    "append": (1, None), "cap": (1, 1), "clear": (1, 1), "close": (1, 1), "complex": (2, 2),
    "copy": (2, 2), "delete": (2, 2), "imag": (1, 1), "len": (1, 1), "make": (1, 3),
    "max": (1, None), "min": (1, None), "new": (1, 1), "panic": (1, 1), "print": (0, None),
    "println": (0, None), "real": (1, 1), "recover": (0, 0),
}


def _error(az: N.Analizador, n: Nodo, nombre: str, mensaje: str, sugerencia: str) -> E.Op:
    """Reporta con la regla Funciones integradas y devuelve un operando inválido."""
    reportar(az, N.R_INTEG, n, mensaje, sugerencia, texto=nombre)
    return E.invalido(n)


def llamar(az: N.Analizador, n: Nodo, nombre: str, args: list[Nodo], pista: T.Tipo | None) -> E.Op:
    """Revisa la llamada a la integrada `nombre` y devuelve su resultado."""
    n.es_panic = nombre == "panic"  # para las sentencias terminantes: un panic redeclarado no cuenta
    minimo, maximo = _ARGUMENTOS[nombre]
    puntos = bool(args) and args[-1].tipo == "Ellipsis"
    if puntos and nombre != "append":
        E._visitar_argumentos(az, args)
        return _error(az, n, nombre, f"'{nombre}' no admite '...' en su último argumento.",
                      "Solo append acepta un slice con '...': append(a, b...).")
    if (len(args) < minimo and len(args) != 1) or (maximo is not None and len(args) > maximo):
        E._visitar_argumentos(az, args)
        cuantos = str(minimo) if minimo == maximo else (f"al menos {minimo}" if maximo is None
                                                        else f"entre {minimo} y {maximo}")
        return _error(az, n, nombre, f"'{nombre}' recibe {cuantos} argumento(s), y se le pasaron {len(args)}.",
                      f"Revisa la forma de uso de {nombre}.")
    if nombre in ("make", "new"):
        return globals()["_" + nombre](az, n, args)
    if nombre == "append":
        return _append(az, n, args, puntos, pista)
    ops = []
    if len(args) == 1:
        # f(g()) con g de varios resultados reparte sus valores (copy(f()), complex(f())...).
        op = E.evaluar(az, args[0])
        if op.modo != E.INVALIDO and isinstance(op.tipo, T.Tupla):
            ops = [E.Op(E.VALOR, t, nodo=args[0]) for t in op.tipo.tipos]
        else:
            op = E.como_valor(az, op, args[0])
            if op.modo == E.INVALIDO or not E.exigir_valor(az, op, N.R_INTEG, nodo=n):
                return E.invalido(n)
            ops = [op]
    else:
        for i, a in enumerate(args):
            op = E.valor(az, a)
            if op.modo == E.INVALIDO or not E.exigir_valor(az, op, N.R_INTEG, nodo=n):
                for resto in args[i + 1:]:
                    E.evaluar(az, resto)
                return E.invalido(n)
            ops.append(op)
    if len(ops) < minimo or (maximo is not None and len(ops) > maximo):
        return _error(az, n, nombre, f"'{nombre}' recibe al menos {minimo} argumento(s), y recibió {len(ops)}.",
                      f"Revisa la forma de uso de {nombre}.")
    # Cada integrada se revisa en la función _<nombre> de este módulo.
    return globals()["_" + nombre](az, n, ops)


# ---------------------------------------------------------------------------
# Longitud y capacidad
# ---------------------------------------------------------------------------

def _len(az, n, ops) -> E.Op:
    """len(x): string, arreglo, puntero a arreglo, slice, map o canal; constante si x lo es."""
    return _medida(az, n, ops[0], "len")


def _cap(az, n, ops) -> E.Op:
    """cap(x): arreglo, puntero a arreglo, slice o canal."""
    return _medida(az, n, ops[0], "cap")


def _medida(az, n, x: E.Op, nombre: str) -> E.Op:
    """len o cap según el tipo del argumento."""
    if x.tipo is T.SIN_TIPO_NIL:
        return _error(az, n, nombre, f"{nombre}(nil) no tiene sentido: nil no tiene tipo.",
                      "Pasa un slice, map, string o canal.")
    if x.modo == E.CONST and T.es_string(x.tipo) and nombre == "len":
        return E.Op(E.CONST, T.INT, C.largo_string(x.valor), n)

    def admite(s):
        """El argumento tiene longitud (y capacidad, para cap)."""
        if isinstance(s, T.Basico):
            return s.clase == "string" and nombre == "len"
        if isinstance(s, T.Puntero):
            return isinstance(s.base.subyacente(), T.Arreglo)
        if isinstance(s, T.Map):
            return nombre == "len"
        return isinstance(s, (T.Arreglo, T.Slice, T.Canal))
    if not T.todos_cumplen(x.tipo, admite):
        validos = "strings, arreglos, slices, maps y canales" if nombre == "len" else "arreglos, slices y canales"
        return _error(az, n, nombre, f"{nombre} no se aplica a un valor de tipo '{T.mostrar(x.tipo)}'.",
                      f"{nombre} se usa con {validos}.")
    sub = x.tipo.subyacente()
    if isinstance(sub, T.Puntero):
        sub = sub.base.subyacente()
    if isinstance(sub, T.Arreglo) and sub.largo is not None and not _tiene_llamadas(x.nodo):
        return E.Op(E.CONST, T.INT, sub.largo, n)
    return E.Op(E.VALOR, T.INT, nodo=n)


def _tiene_llamadas(n: Nodo | None) -> bool:
    """len(a) de un arreglo es constante salvo que la expresión llame funciones o reciba de canales.

    `efecto` lo deja E._llamada: las conversiones y las integradas constantes no son llamadas.
    """
    # El cuerpo de un func(){...} no se ejecuta al evaluar la expresión.
    if n is None or n.tipo == "FuncLit":
        return False
    efecto = getattr(n, "efecto", "llamada")
    if n.tipo == "CallExpr" and efecto == "constante":
        return False
    if (n.tipo == "CallExpr" and efecto == "llamada") or (n.tipo == "UnaryExpr" and n.dato == "<-"):
        return True
    return any(_tiene_llamadas(h) for h in n.hijos)


# ---------------------------------------------------------------------------
# Construcción: append, make, new
# ---------------------------------------------------------------------------

def _append(az, n, args, puntos, pista) -> E.Op:
    """append(s, v...): s es un slice y cada v es de su elemento (o un slice con '...')."""
    nodos = [a.hijos[0] if a.tipo == "Ellipsis" else a for a in args]
    if len(nodos) == 1 and not puntos:
        multiple = E.evaluar(az, nodos[0], pista)
        if multiple.modo != E.INVALIDO and isinstance(multiple.tipo, T.Tupla) and multiple.tipo.tipos:
            tipos = multiple.tipo.tipos
            sub = T.nucleo(tipos[0])
            if not isinstance(sub, T.Slice):
                return _error(az, n, "append", f"El primer valor de append tiene que ser un slice, y es de tipo "
                                               f"'{T.mostrar(tipos[0])}'.", "append agrega elementos a un slice.")
            firma = T.Firma([T.Var("", tipos[0]), T.Var("", T.Slice(sub.elem))], [T.Var("", tipos[0])], variadica=True)
            E.argumentos(az, n, firma, args, "append", [E.Op(E.VALOR, t, nodo=nodos[0]) for t in tipos], False)
            return E.Op(E.VALOR, tipos[0], nodo=n)
    s = E.valor(az, nodos[0], pista)
    if s.modo == E.INVALIDO or not E.exigir_valor(az, s, N.R_INTEG, nodo=n):
        for a in nodos[1:]:
            E.evaluar(az, a)
        return E.invalido(n)
    if s.tipo is T.SIN_TIPO_NIL:
        for a in nodos[1:]:
            E.evaluar(az, a)
        return _error(az, n, "append", "El primer argumento de append no puede ser nil: no tiene tipo.",
                      "Declara el slice con su tipo: var s []int; s = append(s, 1).")
    sub = T.nucleo(s.tipo)
    if not isinstance(sub, T.Slice):
        for a in nodos[1:]:
            E.evaluar(az, a)
        return _error(az, n, "append", f"El primer argumento de append tiene que ser un slice, y es de tipo "
                                       f"'{T.mostrar(s.tipo)}'.",
                      "append agrega elementos a un slice: s = append(s, v).")
    firma = T.Firma([T.Var("", s.tipo), T.Var("", T.Slice(sub.elem))], [T.Var("", s.tipo)], variadica=True)
    if puntos and len(nodos) == 2:
        v = E.valor(az, nodos[1], s.tipo)
        if v.modo == E.INVALIDO or not E.exigir_valor(az, v, N.R_INTEG, nodo=n):
            return E.Op(E.VALOR, s.tipo, nodo=n)
        # append([]byte, string...) es un caso especial (también con un parámetro ~string | ~[]byte).
        if T.todos_cumplen(v.tipo, _bytes_o_string) and isinstance(sub.elem.subyacente(), T.Basico) \
                and sub.elem.subyacente().canon == "uint8":
            return E.Op(E.VALOR, s.tipo, nodo=n)
        E.argumentos(az, n, firma, args, "append", [s, v], True)
        return E.Op(E.VALOR, s.tipo, nodo=n)
    ops = [s] + [E.valor(az, a, sub.elem) for a in nodos[1:]]
    E.argumentos(az, n, firma, args, "append", ops, puntos)
    return E.Op(E.VALOR, s.tipo, nodo=n)


def _bytes_o_string(sub: T.Tipo) -> bool:
    """string o []byte (lo que append y copy aceptan para un []byte)."""
    if isinstance(sub, T.Basico):
        return sub.clase == "string"
    return isinstance(sub, T.Slice) and isinstance(sub.elem.subyacente(), T.Basico) \
        and sub.elem.subyacente().canon == "uint8"


def _make(az, n, args) -> E.Op:
    """make(T, tamaños): T es un slice (con largo), un map o un canal."""
    t = N.tipo_de(az, args[0])
    tamanos = args[1:]
    if T.invalido(t):
        for a in tamanos:
            E.evaluar(az, a)
        return E.invalido(n)
    sub = T.nucleo(t)
    if isinstance(sub, T.Slice):
        if not tamanos:
            return _error(az, n, "make", f"make de un slice necesita la longitud: make({t}, n).",
                          f"Escribe make({t}, 0) para un slice vacío, o make({t}, n, capacidad).")
    elif isinstance(sub, (T.Map, T.Canal)):
        if len(tamanos) > 1:
            return _error(az, n, "make", f"make de un {'map' if isinstance(sub, T.Map) else 'canal'} recibe a lo más un tamaño.",
                          f"Escribe make({t}) o make({t}, n).")
    else:
        for a in tamanos:
            E.evaluar(az, a)
        return _error(az, n, "make", f"make solo crea slices, maps y canales, no '{t}'.",
                      "Para otros tipos usa un literal (T{}) o new(T).")
    valores = []
    for a in tamanos:
        v = _tamano(az, n, a)
        if v is None:
            return E.Op(E.VALOR, t, nodo=n)
        valores.append(v)
    if len(valores) == 2 and valores[0] >= 0 and valores[1] >= 0 and valores[0] > valores[1]:
        return _error(az, n, "make", f"En make la longitud ({valores[0]}) no puede ser mayor que la capacidad ({valores[1]}).",
                      "Usa una capacidad mayor o igual que la longitud.")
    return E.Op(E.VALOR, t, nodo=n)


def _tamano(az, n, a: Nodo) -> int | None:
    """Un tamaño de make: entero no negativo. Devuelve su valor (-1 si no es constante) o None."""
    op = E.valor(az, a)
    if op.modo == E.INVALIDO or not E.exigir_valor(az, op, N.R_INTEG, nodo=n):
        return None
    if op.modo == E.CONST and (T.sin_tipo(op.tipo) or T.es_entero(op.tipo)):
        v, motivo = C.representar(op.valor, T.INT)
        if motivo:
            reportar(az, N.R_INTEG, n, f"Los tamaños de make son enteros, y {C.texto(op.valor)} no lo es.",
                     "Usa un número entero.", texto="make")
            return None
        if v < 0:
            reportar(az, N.R_INTEG, n, f"Un tamaño de make no puede ser negativo ({v}).",
                     "Usa 0 o un número positivo.", texto="make")
            return None
        return int(v)
    if op.desplazado and T.sin_tipo(op.tipo):
        # make([]int, 1. << s): el desplazamiento sin tipo es un int
        return -1 if E.pendientes_caben(az, op, T.INT, n) else None
    if not T.es_entero(op.tipo):
        reportar(az, N.R_INTEG, n, f"Los tamaños de make son enteros, y '{E.texto_expr(a)}' es de tipo "
                                   f"'{T.mostrar(op.tipo)}'.",
                 "Usa un número entero (convierte con int(x) si hace falta).", texto="make")
        return None
    return -1


def _new(az, n, args) -> E.Op:
    """new(T) da *T; desde Go 1.26 también new(valor), que da un puntero a una copia."""
    op = E.evaluar(az, args[0])
    if op.modo == E.TIPO:
        if T.invalido(E.instanciado(az, op.tipo, n)):
            return E.invalido(n)
        return E.Op(E.VALOR, T.Puntero(op.tipo), nodo=n)
    op = E.valor(az, args[0]) if op.modo in (E.PAQUETE, E.INTEGRADA) else op
    if op.modo == E.INVALIDO or not E.exigir_valor(az, op, N.R_INTEG, nodo=n):
        return E.invalido(n)
    if op.tipo is T.SIN_TIPO_NIL:
        return _error(az, n, "new", "new(nil) no tiene sentido: nil no tiene tipo.", "Escribe new(T) con un tipo.")
    t = T.por_defecto(op.tipo)
    if op.modo == E.CONST and T.sin_tipo(op.tipo):
        E.asignar(az, op, t, n, "argumento", "new", args[0], 1)
    return E.Op(E.VALOR, T.Puntero(t), nodo=n)


# ---------------------------------------------------------------------------
# Slices, maps y canales
# ---------------------------------------------------------------------------

def _copy(az, n, ops) -> E.Op:
    """copy(dst, src): dos slices del mismo elemento (o src string si dst es []byte); da int."""
    dst, src = ops
    ds, ss = T.nucleo(dst.tipo), T.nucleo(src.tipo)
    if not isinstance(ds, T.Slice):
        return _error(az, n, "copy", f"El destino de copy tiene que ser un slice, y es de tipo '{T.mostrar(dst.tipo)}'.",
                      "Escribe copy(destino, origen) con dos slices.")
    if T.es_string(src.tipo) and isinstance(ds.elem.subyacente(), T.Basico) and ds.elem.subyacente().canon == "uint8":
        return E.Op(E.VALOR, T.INT, nodo=n)
    if not isinstance(ss, T.Slice):
        return _error(az, n, "copy", f"El origen de copy tiene que ser un slice, y es de tipo '{T.mostrar(src.tipo)}'.",
                      "Escribe copy(destino, origen) con dos slices.")
    if not T.identicos(ds.elem, ss.elem):
        return _error(az, n, "copy", f"copy necesita slices del mismo elemento, y recibe '{dst.tipo}' y '{src.tipo}'.",
                      "Los dos slices tienen que tener elementos del mismo tipo.")
    return E.Op(E.VALOR, T.INT, nodo=n)


def _delete(az, n, ops) -> E.Op:
    """delete(m, k): m es un map y k es del tipo de su clave."""
    m, k = ops
    sub = T.nucleo(m.tipo)
    if sub is None and isinstance(m.tipo, T.ParamTipo):
        # Sin tipo núcleo basta que todos sean maps con la misma clave.
        maps = [x.tipo.subyacente() for x in m.tipo.interfaz().terminos() or []]
        if maps and all(isinstance(x, T.Map) for x in maps) and all(T.identicos(x.clave, maps[0].clave) for x in maps):
            sub = maps[0]
    if not isinstance(sub, T.Map):
        return _error(az, n, "delete", f"El primer argumento de delete tiene que ser un map, y es de tipo "
                                       f"'{T.mostrar(m.tipo)}'.",
                      "delete borra una clave de un map: delete(m, clave).")
    E.asignar(az, k, sub.clave, n, "argumento", "delete", k.nodo, 2)
    return E.Op(E.NOVALOR, nodo=n)


def _clear(az, n, ops) -> E.Op:
    """clear(x): x es un map o un slice."""
    if not T.todos_cumplen(ops[0].tipo, lambda s: isinstance(s, (T.Map, T.Slice))):
        return _error(az, n, "clear", f"clear se aplica a maps y slices, no a '{T.mostrar(ops[0].tipo)}'.",
                      "Pasa un map o un slice.")
    return E.Op(E.NOVALOR, nodo=n)


def _close(az, n, ops) -> E.Op:
    """close(ch): ch es un canal que puede enviar."""
    if not T.todos_cumplen(ops[0].tipo, lambda x: isinstance(x, T.Canal)):
        reportar(az, N.R_CANAL, n, f"close se aplica a canales, y '{E.texto_expr(ops[0].nodo)}' es de tipo "
                                   f"'{T.mostrar(ops[0].tipo)}'.", "Pasa un canal: close(ch).", texto="close")
        return E.invalido(n)
    if not T.todos_cumplen(ops[0].tipo, lambda x: x.direccion != T.Canal.RECEPCION):
        reportar(az, N.R_CANAL, n, f"No se puede cerrar '{E.texto_expr(ops[0].nodo)}': es un canal solo para recibir.",
                 "Cierra el canal desde quien envía.", texto="close")
        return E.invalido(n)
    return E.Op(E.NOVALOR, nodo=n)


# ---------------------------------------------------------------------------
# Números: complex, real, imag, min, max
# ---------------------------------------------------------------------------

_PARTES = {"complex64": T.FLOAT32, "complex128": T.FLOAT64}
_COMPLEJOS = {"float32": T.COMPLEX64, "float64": T.COMPLEX128}


def _complex(az, n, ops) -> E.Op:
    """complex(r, i): dos flotantes del mismo tipo; da el complejo correspondiente."""
    r, i = ops
    if r.modo == E.CONST and i.modo == E.CONST and T.sin_tipo(r.tipo) and T.sin_tipo(i.tipo):
        if not (T.es_numerico(r.tipo) and T.es_numerico(i.tipo)):
            return _error(az, n, "complex", "complex recibe dos números.", "Escribe complex(1, 2).")
        partes = [C.representar(o.valor, T.SIN_TIPO_FLOAT) for o in (r, i)]
        if any(m for _, m in partes):
            return _error(az, n, "complex", "Las partes de complex tienen que ser números reales.",
                          "Usa dos números reales.")
        return E.Op(E.CONST, T.SIN_TIPO_COMPLEX, C.Complejo(partes[0][0], partes[1][0]), n)
    r, i = E._igualar(az, n, "+", r, i)
    if r is None:
        return E.invalido(n)
    for o in (r, i):
        if T.sin_tipo(o.tipo):
            if o.desplazado and o.modo != E.CONST:
                E._error_desplazamiento_contexto(az, n, o, T.FLOAT64)
                return E.invalido(n)
            o.tipo = T.FLOAT64
    if not T.identicos(r.tipo, i.tipo) or not T.es_clase(r.tipo, "float"):
        return _error(az, n, "complex", f"complex recibe dos flotantes del mismo tipo, y recibe '{T.mostrar(r.tipo)}' "
                                        f"y '{T.mostrar(i.tipo)}'.",
                      "Usa float32 con float32 o float64 con float64.")
    if isinstance(r.tipo, T.ParamTipo):
        return _error(az, n, "complex", "complex no admite un valor cuyo tipo es un parámetro de tipo.",
                      "Convierte las partes a float64: complex(float64(x), 0).")
    resultado = _COMPLEJOS.get(r.tipo.subyacente().canon, T.COMPLEX128)
    if r.modo == E.CONST and i.modo == E.CONST:
        return E.Op(E.CONST, resultado, C.Complejo(r.valor, i.valor), n)
    return E.Op(E.VALOR, resultado, nodo=n)


def _parte(az, n, ops, nombre) -> E.Op:
    """real(c) e imag(c): la parte flotante de un complejo."""
    c = ops[0]
    if c.modo == E.CONST and T.sin_tipo(c.tipo):
        if not T.es_numerico(c.tipo):
            return _error(az, n, nombre, f"{nombre} recibe un número complejo.", f"Escribe {nombre}(c).")
        v = C.complejo(c.valor)
        return E.Op(E.CONST, T.SIN_TIPO_FLOAT, v.real if nombre == "real" else v.imag, n)
    if not T.es_clase(c.tipo, "complex"):
        return _error(az, n, nombre, f"{nombre} recibe un número complejo, y se le pasó '{T.mostrar(c.tipo)}'.",
                      "Pasa un complex64 o complex128.")
    if isinstance(c.tipo, T.ParamTipo):
        return _error(az, n, nombre, f"{nombre} no admite un valor cuyo tipo es un parámetro de tipo.",
                      f"Conviértelo a complex128: {nombre}(complex128(x)).")
    parte = _PARTES.get(c.tipo.subyacente().canon, T.FLOAT64)
    if c.modo == E.CONST:
        v = C.complejo(c.valor)
        return E.Op(E.CONST, parte, v.real if nombre == "real" else v.imag, n)
    return E.Op(E.VALOR, parte, nodo=n)


def _real(az, n, ops) -> E.Op:
    """real(c)."""
    return _parte(az, n, ops, "real")


def _imag(az, n, ops) -> E.Op:
    """imag(c)."""
    return _parte(az, n, ops, "imag")


def _extremo(az, n, ops, nombre) -> E.Op:
    """min y max: valores ordenados del mismo tipo; constantes si todos lo son."""
    actual = ops[0]
    for o in ops[1:]:
        a, b = E._igualar(az, n, "<", actual, o)
        if a is None:
            return E.invalido(n)
        if not T.identicos(a.tipo, b.tipo):
            return _error(az, n, nombre, f"{nombre} recibe valores del mismo tipo, y mezcla '{T.mostrar(a.tipo)}' "
                                         f"con '{T.mostrar(b.tipo)}'.",
                          "Convierte los valores a un mismo tipo.")
        if a.modo == E.CONST and b.modo == E.CONST:
            try:
                mejor = a.valor if C.comparar("<=" if nombre == "min" else ">=", a.valor, b.valor) else b.valor
            except C.ErrorConstante as e:
                return _error(az, n, nombre, f"{nombre} no puede comparar sus constantes: {e}.", "Usa valores más chicos.")
            actual = E.Op(E.CONST, a.tipo, mejor, n)
        elif T.sin_tipo(a.tipo) and (a.desplazado or b.desplazado):
            actual = E._desplazado(n, a.tipo, a, b)
        else:
            actual = E.Op(E.VALOR, a.tipo, nodo=n)
    if not T.ordenado(actual.tipo):
        return _error(az, n, nombre, f"{nombre} compara valores ordenados (números o strings), no '{T.mostrar(actual.tipo)}'.",
                      "Usa números o strings.")
    if actual.modo != E.CONST and T.sin_tipo(actual.tipo):
        # Como el compilador, el resultado no constante toma ya su tipo por defecto, no el del contexto.
        if not E.desplazamiento_por_defecto(az, actual, n):
            return E.invalido(n)
        actual.tipo = T.por_defecto(actual.tipo)
    return E.Op(actual.modo, actual.tipo, actual.valor, n)


def _min(az, n, ops) -> E.Op:
    """min(x, y...)."""
    return _extremo(az, n, ops, "min")


def _max(az, n, ops) -> E.Op:
    """max(x, y...)."""
    return _extremo(az, n, ops, "max")


# ---------------------------------------------------------------------------
# panic, recover, print
# ---------------------------------------------------------------------------

def _panic(az, n, ops) -> E.Op:
    """panic(v): cualquier valor (se guarda como any)."""
    E.asignar(az, ops[0], ANY, n, "argumento", "panic", ops[0].nodo, 1)
    return E.Op(E.NOVALOR, nodo=n)


def _recover(az, n, ops) -> E.Op:
    """recover() da el valor del panic, como any."""
    return E.Op(E.VALOR, ANY, nodo=n)


def _print(az, n, ops) -> E.Op:
    """print y println: cualquier valor salvo nil sin tipo."""
    for o in ops:
        if o.tipo is T.SIN_TIPO_NIL:
            return _error(az, n, "print", "No se puede imprimir nil con print: no tiene tipo.",
                          "Usa fmt.Println(nil).")
        if o.modo == E.CONST and T.sin_tipo(o.tipo):
            E.asignar(az, o, T.por_defecto(o.tipo), n, "argumento", "print", o.nodo, 1)
    return E.Op(E.NOVALOR, nodo=n)


_println = _print
