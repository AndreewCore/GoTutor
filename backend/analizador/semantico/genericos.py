"""Genéricos (spec §Instantiations, §Type inference): restricciones, instanciación e inferencia."""

from __future__ import annotations

from ..modelos import Nodo
from . import expresiones as E
from . import nucleo as N
from . import tipos as T
from .nucleo import reportar


def _firma_de_metodo(obj, receptor):
    """Firma de un método declarado, vista desde el receptor."""
    from .declaraciones import firma_metodo
    return firma_metodo(obj, receptor)


def revisar_restricciones(az: N.Analizador, n: Nodo, tparams: list[T.ParamTipo], targs: list[T.Tipo],
                          nombre: str) -> bool:
    """Cada argumento de tipo cumple la restricción de su parámetro (con los demás ya sustituidos)."""
    mapa = dict(zip(tparams, targs))
    bien = True
    for p, a in zip(tparams, targs):
        if T.invalido(N.tipo_usable(az, a, n)):
            bien = bien and T.invalido(a)
            continue
        restriccion = T.sustituir(p.restriccion, mapa).subyacente()
        if not isinstance(restriccion, T.Interfaz):
            continue
        falta = T.falta_para_implementar(a, restriccion, _firma_de_metodo)
        if falta is not None:
            reportar(az, N.R_GEN, n, f"'{a}' no cumple la restricción '{p.restriccion}' del parámetro {p.nombre} "
                                     f"de '{nombre}': {falta}.",
                     f"Usa un tipo que cumpla '{p.restriccion}'.")
            bien = False
    return bien


def instanciar_funcion(az: N.Analizador, n: Nodo, f: E.Op, targs: list[T.Tipo]) -> E.Op:
    """`f[int]`: instancia explícita (los argumentos que falten se infieren al llamar)."""
    firma: T.Firma = f.tipo
    if any(T.invalido(a) for a in targs):
        return E.invalido(n)
    nombre = E.texto_expr(f.nodo)
    if len(targs) > len(firma.tparams):
        reportar(az, N.R_GEN, n, f"'{nombre}' tiene {len(firma.tparams)} parámetro(s) de tipo y recibió {len(targs)}.",
                 "Quita los argumentos de tipo que sobran.", texto=nombre)
        return E.invalido(n)
    if len(targs) < len(firma.tparams):
        # Los que faltan se deducen de las restricciones (f2[byte] con B interface{ []A }) o al llamar.
        mapa = dict(zip(firma.tparams, targs))
        _por_restricciones(firma.tparams, mapa)
        if any(p not in mapa for p in firma.tparams):
            op = E.Op(E.VALOR, firma, nodo=n, objeto=f.objeto)
            op.targs = targs
            return op
        targs = [mapa[p] for p in firma.tparams]
    if not revisar_restricciones(az, n, firma.tparams, targs, nombre):
        return E.invalido(n)
    return E.Op(E.VALOR, T.sustituir(firma, dict(zip(firma.tparams, targs))), nodo=n, objeto=f.objeto)


def inferir(az: N.Analizador, n: Nodo, firma: T.Firma, args: list[Nodo], nombre: str,
            parciales: list[T.Tipo] | None) -> T.Firma | None:
    """Infiere los argumentos de tipo de una llamada a un genérico y revisa la llamada.

    Primero con los argumentos que tienen tipo y las restricciones (`S ~[]E`
    da E a partir de S), después con los tipos por defecto de las constantes
    sin tipo, y al final con las funciones genéricas que se pasan sin
    instanciar (`slices.SortFunc(s, cmp.Compare)`).
    """
    ops, puntos = E.ops_argumentos(az, args, firma, solo_funciones=True)
    if any(o.modo == E.INVALIDO for o in ops):
        return None
    # Los tipos escritos no cambian: f[any](1) recibe un any aunque el argumento sea int.
    fijos: dict = dict(zip(firma.tparams, parciales or []))
    libres = [p for p in firma.tparams if p not in fijos]
    mapa = dict(fijos)
    params = _params_para(firma, len(ops), puntos)
    if params is None:
        E.argumentos(az, n, firma, args, nombre, ops, puntos)
        return None
    params = [T.sustituir(p, fijos) for p in params]
    sin_tipo, genericas = [], []
    for i, (o, p) in enumerate(zip(ops, params)):
        if o.modo == E.NOVALOR or isinstance(o.tipo, T.Tupla):
            E.exigir_valor(az, o, N.R_LLAM, nodo=n)
            return None
        if T.sin_tipo(o.tipo):
            sin_tipo.append((o, p))
            continue
        if isinstance(o.tipo, T.Firma) and o.tipo.tparams:
            genericas.append((i, o, p))
            continue
        if not _unificar(p, o.tipo, mapa, libres):
            reportar(az, N.R_GEN, n, f"No se pueden inferir los tipos de '{nombre}': el argumento "
                                     f"'{E.texto_expr(o.nodo)}' es de tipo '{T.mostrar(o.tipo)}' y no encaja con '{p}'.",
                     "Revisa los tipos de los argumentos o escribe los tipos: f[int](...).",
                     texto=nombre.split("(")[0])
            return None
    _por_restricciones(firma.tparams, mapa)
    # Las constantes sin tipo de un mismo parámetro dan el tipo por defecto de la "mayor"
    # (int < rune < float < complex): g(1, 2.5) infiere float64 (spec §Type inference).
    mayores: dict = {}
    for o, p in sin_tipo:
        if isinstance(p, T.ParamTipo) and p in libres and p not in mapa and o.tipo is not T.SIN_TIPO_NIL:
            actual = mayores.get(p)
            rango = T.RANGO_SIN_TIPO.get(o.tipo, -1)
            if actual is None or rango > T.RANGO_SIN_TIPO.get(actual, -1):
                mayores[p] = o.tipo
    for p, t in mayores.items():
        mapa[p] = T.por_defecto(t)
    _por_restricciones(firma.tparams, mapa)
    for i, o, p in genericas:
        # La función genérica toma sus tipos del parámetro, con lo que ya se sabe de los demás.
        esperado = T.sustituir(p, mapa).subyacente()
        instancia = inferir_de_tipo(o.tipo, esperado, o.targs) if isinstance(esperado, T.Firma) else None
        if instancia is not None and _unificar(p, instancia, mapa, libres):
            ops[i] = E.Op(o.modo, instancia, nodo=o.nodo)
    _por_restricciones(firma.tparams, mapa)
    faltan = [p.nombre for p in firma.tparams if p not in mapa]
    if faltan:
        reportar(az, N.R_GEN, n, f"No se puede inferir {', '.join(faltan)} en la llamada a '{nombre}'.",
                 f"Escribe los tipos entre corchetes: {nombre.split('(')[0]}[{', '.join(p.nombre for p in firma.tparams)}](...).",
                 texto=nombre.split("(")[0])
        return None
    mapa.update(fijos)
    targs = [mapa[p] for p in firma.tparams]
    if not revisar_restricciones(az, n, firma.tparams, targs, nombre):
        return None
    instancia = T.sustituir(firma, dict(zip(firma.tparams, targs)))
    E.argumentos(az, n, instancia, args, nombre, ops, puntos)
    return instancia


def inferir_de_tipo(generica: T.Firma, destino: T.Firma, parciales: list[T.Tipo] | None = None) -> T.Firma | None:
    """Instancia una función genérica a partir del tipo de función al que se asigna (var f func(int) int = g).

    None si no encaja, si falta algún tipo o si uno no cumple su restricción.
    """
    fijos: dict = dict(zip(generica.tparams, parciales or []))
    mapa = dict(fijos)
    patron = T.sustituir(T.Firma(generica.params, generica.resultados, generica.variadica), fijos)
    if not _unificar(patron, destino, mapa, [p for p in generica.tparams if p not in fijos]):
        return None
    _por_restricciones(generica.tparams, mapa)
    mapa.update(fijos)
    if any(p not in mapa for p in generica.tparams):
        return None
    for p in generica.tparams:
        restriccion = T.sustituir(p.restriccion, mapa).subyacente()
        if isinstance(restriccion, T.Interfaz) \
                and T.falta_para_implementar(mapa[p], restriccion, _firma_de_metodo) is not None:
            return None
    return T.sustituir(generica, mapa)


def _params_para(firma: T.Firma, cantidad: int, puntos: bool) -> list[T.Tipo] | None:
    """El tipo de parámetro que corresponde a cada argumento, o None si la cantidad no cuadra."""
    tipos = [p.tipo for p in firma.params]
    if firma.variadica and not puntos:
        if cantidad < len(tipos) - 1:
            return None
        elem = tipos[-1].elem if isinstance(tipos[-1], T.Slice) else T.INVALIDO
        return tipos[:-1] + [elem] * (cantidad - len(tipos) + 1)
    return tipos if cantidad == len(tipos) else None


def _preferido(previo: T.Tipo, y: T.Tipo) -> T.Tipo | None:
    """El tipo que se queda un parámetro que ya valía `previo` y recibe `y`, o None si no encajan.

    Unificación inexacta (spec §Type unification): el tipo con nombre gana a
    su subyacente, y un canal con dirección, al bidireccional.
    """
    if T.identicos(previo, y):
        return previo
    ps, ys = previo.subyacente(), y.subyacente()
    canales = (isinstance(ps, T.Canal) and isinstance(ys, T.Canal) and T.identicos(ps.elem, ys.elem)
               and T.Canal.AMBOS in (ps.direccion, ys.direccion))
    nombrados = T.es_nombrado(previo), T.es_nombrado(y)
    if all(nombrados) or not (canales or T.identicos(ps, ys)):
        return None
    if any(nombrados):
        return previo if nombrados[0] else y
    return y if ps.direccion == T.Canal.AMBOS else previo


# Un genérico que se nombra dentro de sí mismo (type F[T any] func(func(F[T]))) no termina de desplegarse.
_MAX_UNIFICAR = 60


def _unificar(x: T.Tipo, y: T.Tipo, mapa: dict, tparams: list[T.ParamTipo], profundidad: int = 0) -> bool:
    """Hace coincidir el patrón `x` (con parámetros de tipo) con el tipo `y`, llenando `mapa`."""
    if profundidad > _MAX_UNIFICAR:
        return False
    if isinstance(x, T.ParamTipo) and x in tparams:
        if x in mapa:
            preferido = _preferido(mapa[x], y)
            if preferido is None:
                return False
            mapa[x] = preferido
            return True
        mapa[x] = y
        return True
    if isinstance(x, T.ParamTipo):
        return T.identicos(x, y)  # un parámetro de la función que llama: es un tipo cualquiera
    if profundidad == 0 and isinstance(x.subyacente(), T.Interfaz):
        # Un parámetro I[T] recibe cualquier tipo con los métodos de I: sus firmas dan T.
        return _unificar_metodos(x.subyacente(), y, mapa, tparams, profundidad)
    if not T.contiene_param(x):
        return True  # lo revisa la asignabilidad después
    if isinstance(x, T.Nombrado):
        if isinstance(y, T.Nombrado) and x.base() is y.base():
            return all(_unificar(a, b, mapa, tparams, profundidad + 1) for a, b in zip(x.targs, y.targs))
        if isinstance(y, T.Nombrado):
            return False
        # Unificación inexacta: un genérico con nombre contra un tipo sin nombre usa su subyacente.
        return _unificar(x.subyacente(), y, mapa, tparams, profundidad + 1)
    if isinstance(y, T.ParamTipo):
        y = T.nucleo(y)
        if y is None:
            return False
    if isinstance(y, T.Nombrado):
        y = y.subyacente()
    if isinstance(x, T.Puntero) and isinstance(y, T.Puntero):
        return _unificar(x.base, y.base, mapa, tparams, profundidad + 1)
    if isinstance(x, T.Slice) and isinstance(y, T.Slice):
        return _unificar(x.elem, y.elem, mapa, tparams, profundidad + 1)
    if isinstance(x, T.Arreglo) and isinstance(y, T.Arreglo):
        return _unificar(x.elem, y.elem, mapa, tparams, profundidad + 1)
    if isinstance(x, T.Map) and isinstance(y, T.Map):
        return _unificar(x.clave, y.clave, mapa, tparams, profundidad + 1) and _unificar(x.valor, y.valor, mapa, tparams, profundidad + 1)
    if isinstance(x, T.Canal) and isinstance(y, T.Canal):
        return _unificar(x.elem, y.elem, mapa, tparams, profundidad + 1)
    if isinstance(x, T.Firma) and isinstance(y, T.Firma):
        if len(x.params) != len(y.params) or len(x.resultados) != len(y.resultados):
            return False
        return all(_unificar(a.tipo, b.tipo, mapa, tparams, profundidad + 1) for a, b in zip(x.params + x.resultados,
                                                                           y.params + y.resultados))
    if isinstance(x, T.Struct) and isinstance(y, T.Struct) and len(x.campos) == len(y.campos):
        return all(_unificar(a.tipo, b.tipo, mapa, tparams, profundidad + 1) for a, b in zip(x.campos, y.campos))
    return False


def _unificar_metodos(interfaz: T.Interfaz, y: T.Tipo, mapa: dict, tparams: list[T.ParamTipo],
                      profundidad: int = 0) -> bool:
    """Unifica cada método de `interfaz` con el del mismo nombre de `y`; si falta uno, lo dice la asignabilidad."""
    for nombre, firma in interfaz.metodos_todos().items():
        m = T.buscar_miembro(y, nombre, _firma_de_metodo)
        if m is not None and m.clase == "metodo" and isinstance(m.tipo, T.Firma) \
                and not _unificar(firma, m.tipo, mapa, tparams, profundidad + 1):
            return False
    return True


def _comun(terminos: list[T.Termino] | None) -> T.Tipo | None:
    """Tipo con el que unificar una restricción: su único término, o el canal que resume a varios (chan T | <-chan T)."""
    if not terminos:
        return None
    if len(terminos) == 1:
        return terminos[0].tipo.subyacente() if terminos[0].tilde else terminos[0].tipo
    subs = [t.tipo.subyacente() for t in terminos]
    if all(isinstance(s, T.Canal) and T.identicos(s.elem, subs[0].elem) for s in subs):
        return subs[0]
    return None


def _por_restricciones(tparams: list[T.ParamTipo], mapa: dict) -> None:
    """Inferencia por restricciones (spec §Type inference), en los dos sentidos.

    Si P ya se conoce y su restricción es ~[]E o tiene un método M(E), se
    deduce E; si la restricción es un solo tipo sin ~, ese tipo es P.
    """
    cambio = True
    while cambio:
        cambio = False
        for p in tparams:
            interfaz = p.interfaz()
            terminos = interfaz.terminos()
            unico = terminos[0] if terminos and len(terminos) == 1 else None
            antes = len(mapa)
            if p in mapa:
                comun = _comun(terminos)
                if comun is not None and T.nucleo(mapa[p]) is not None:
                    _unificar(comun, T.nucleo(mapa[p]) if len(terminos) > 1 or unico.tilde else mapa[p], mapa, tparams)
                if interfaz.metodos_todos():
                    _unificar_metodos(interfaz, mapa[p], mapa, tparams)
            elif unico is not None and not unico.tilde \
                    and all(q in mapa for q in tparams if _menciona(unico.tipo, q)):
                mapa[p] = T.sustituir(unico.tipo, mapa)
            cambio = cambio or len(mapa) != antes


def _menciona(t: T.Tipo, p: T.ParamTipo) -> bool:
    """True si el tipo `t` usa el parámetro `p`."""
    if t is p:
        return True
    if isinstance(t, T.Nombrado):
        return any(_menciona(a, p) for a in t.targs)
    if isinstance(t, T.Puntero):
        return _menciona(t.base, p)
    if isinstance(t, (T.Slice, T.Arreglo, T.Canal)):
        return _menciona(t.elem, p)
    if isinstance(t, T.Map):
        return _menciona(t.clave, p) or _menciona(t.valor, p)
    if isinstance(t, T.Firma):
        return any(_menciona(v.tipo, p) for v in t.params + t.resultados)
    if isinstance(t, T.Struct):
        return any(_menciona(c.tipo, p) for c in t.campos)
    if isinstance(t, T.Interfaz):
        return any(_menciona(f, p) for f in t.metodos.values())
    return False
