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
        if T.invalido(a):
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
        _por_nucleo(firma.tparams, mapa)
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

    Primero con los argumentos que tienen tipo, después con los tipos por
    defecto de las constantes sin tipo, y al final con las restricciones
    de tipo núcleo (`S ~[]E` da E a partir de S).
    """
    ops, puntos = E.ops_argumentos(az, args)
    if any(o.modo == E.INVALIDO for o in ops):
        return None
    mapa: dict = dict(zip(firma.tparams, parciales or []))
    params = _params_para(firma, len(ops), puntos)
    if params is None:
        E.argumentos(az, n, firma, args, nombre, ops, puntos)
        return None
    sin_tipo = []
    for o, p in zip(ops, params):
        if o.modo == E.NOVALOR or isinstance(o.tipo, T.Tupla):
            E.exigir_valor(az, o, N.R_LLAM, nodo=n)
            return None
        if T.sin_tipo(o.tipo):
            sin_tipo.append((o, p))
            continue
        if not _unificar(p, o.tipo, mapa, firma.tparams):
            reportar(az, N.R_GEN, n, f"No se pueden inferir los tipos de '{nombre}': el argumento "
                                     f"'{E.texto_expr(o.nodo)}' es de tipo '{T.mostrar(o.tipo)}' y no encaja con '{p}'.",
                     "Revisa los tipos de los argumentos o escribe los tipos: f[int](...).",
                     texto=nombre.split("(")[0])
            return None
    # Las constantes sin tipo de un mismo parámetro dan el tipo por defecto de la "mayor"
    # (int < rune < float < complex): g(1, 2.5) infiere float64 (spec §Type inference).
    mayores: dict = {}
    for o, p in sin_tipo:
        if isinstance(p, T.ParamTipo) and p in firma.tparams and p not in mapa and o.tipo is not T.SIN_TIPO_NIL:
            actual = mayores.get(p)
            rango = T.RANGO_SIN_TIPO.get(o.tipo, -1)
            if actual is None or rango > T.RANGO_SIN_TIPO.get(actual, -1):
                mayores[p] = o.tipo
    for p, t in mayores.items():
        mapa[p] = T.por_defecto(t)
    _por_nucleo(firma.tparams, mapa)
    faltan = [p.nombre for p in firma.tparams if p not in mapa]
    if faltan:
        reportar(az, N.R_GEN, n, f"No se puede inferir {', '.join(faltan)} en la llamada a '{nombre}'.",
                 f"Escribe los tipos entre corchetes: {nombre.split('(')[0]}[{', '.join(p.nombre for p in firma.tparams)}](...).",
                 texto=nombre.split("(")[0])
        return None
    targs = [mapa[p] for p in firma.tparams]
    if not revisar_restricciones(az, n, firma.tparams, targs, nombre):
        return None
    instancia = T.sustituir(firma, dict(zip(firma.tparams, targs)))
    E.argumentos(az, n, instancia, args, nombre, ops, puntos)
    return instancia


def inferir_de_tipo(generica: T.Firma, destino: T.Firma) -> T.Firma | None:
    """Instancia una función genérica a partir del tipo de función al que se asigna (var f func(int) int = g)."""
    mapa: dict = {}
    if not _unificar(T.Firma(generica.params, generica.resultados, generica.variadica), destino, mapa,
                     generica.tparams):
        return None
    if any(p not in mapa for p in generica.tparams):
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


def _unificar(x: T.Tipo, y: T.Tipo, mapa: dict, tparams: list[T.ParamTipo]) -> bool:
    """Hace coincidir el patrón `x` (con parámetros de tipo) con el tipo `y`, llenando `mapa`."""
    if isinstance(x, T.ParamTipo) and x in tparams:
        if x in mapa:
            previo = mapa[x]
            if T.identicos(previo, y):
                return True
            # Un tipo con nombre y su subyacente unifican de forma inexacta (se queda el con nombre).
            if T.identicos(previo.subyacente(), y.subyacente()):
                if T.es_nombrado(y) and not T.es_nombrado(previo):
                    mapa[x] = y
                return True
            return False
        mapa[x] = y
        return True
    if not T.contiene_param(x):
        return True  # lo revisa la asignabilidad después
    if isinstance(x, T.Nombrado):
        if isinstance(y, T.Nombrado) and x.base() is y.base():
            return all(_unificar(a, b, mapa, tparams) for a, b in zip(x.targs, y.targs))
        if isinstance(y, T.Nombrado):
            return False
        # Unificación inexacta: un genérico con nombre contra un tipo sin nombre usa su subyacente.
        return _unificar(x.subyacente(), y, mapa, tparams)
    if isinstance(y, T.ParamTipo):
        y = T.nucleo(y)
        if y is None:
            return False
    if isinstance(y, T.Nombrado):
        y = y.subyacente()
    if isinstance(x, T.Puntero) and isinstance(y, T.Puntero):
        return _unificar(x.base, y.base, mapa, tparams)
    if isinstance(x, T.Slice) and isinstance(y, T.Slice):
        return _unificar(x.elem, y.elem, mapa, tparams)
    if isinstance(x, T.Arreglo) and isinstance(y, T.Arreglo):
        return _unificar(x.elem, y.elem, mapa, tparams)
    if isinstance(x, T.Map) and isinstance(y, T.Map):
        return _unificar(x.clave, y.clave, mapa, tparams) and _unificar(x.valor, y.valor, mapa, tparams)
    if isinstance(x, T.Canal) and isinstance(y, T.Canal):
        return _unificar(x.elem, y.elem, mapa, tparams)
    if isinstance(x, T.Firma) and isinstance(y, T.Firma):
        if len(x.params) != len(y.params) or len(x.resultados) != len(y.resultados):
            return False
        return all(_unificar(a.tipo, b.tipo, mapa, tparams) for a, b in zip(x.params + x.resultados,
                                                                           y.params + y.resultados))
    if isinstance(x, T.Struct) and isinstance(y, T.Struct) and len(x.campos) == len(y.campos):
        return all(_unificar(a.tipo, b.tipo, mapa, tparams) for a, b in zip(x.campos, y.campos))
    return False


def _por_nucleo(tparams: list[T.ParamTipo], mapa: dict) -> None:
    """Inferencia por restricciones: si P ya se conoce y su restricción es ~[]E, se deduce E."""
    cambio = True
    while cambio:
        cambio = False
        for p in tparams:
            terminos = p.interfaz().terminos()
            if not terminos or len(terminos) != 1:
                continue
            patron = terminos[0].tipo
            if p in mapa:
                antes = len(mapa)
                objetivo = mapa[p].subyacente() if terminos[0].tilde else mapa[p]
                _unificar(patron if not terminos[0].tilde else patron.subyacente(), objetivo, mapa, tparams)
                cambio = cambio or len(mapa) != antes
            elif not terminos[0].tilde and all(q in mapa for q in tparams if _menciona(patron, q)):
                mapa[p] = T.sustituir(patron, mapa)
                cambio = True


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
    return False
