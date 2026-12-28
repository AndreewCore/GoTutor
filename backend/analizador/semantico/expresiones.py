"""Expresiones (spec §Expressions): cada una da un operando con su modo, tipo y, si es constante, su valor."""

from __future__ import annotations

import sys

from ..modelos import Nodo
from . import constantes as C
from . import nucleo as N
from . import tipos as T
from .nucleo import reportar

# Modos de un operando (como en go/types).
INVALIDO = "invalido"   # ya se reportó un error o no se conoce: no se revisa más
NOVALOR = "novalor"     # llamada a una función sin resultados
VALOR = "valor"
VARIABLE = "variable"   # direccionable: se le puede asignar y tomar &
MAPINDEX = "mapindex"   # m[k]: asignable, no direccionable, admite v, ok
CONST = "const"
TIPO = "tipo"
INTEGRADA = "integrada"
PAQUETE = "paquete"
COMMAOK = "commaok"     # x.(T) o <-ch: admite v, ok


class Op:
    """Operando: el resultado de revisar una expresión."""

    __slots__ = ("modo", "tipo", "valor", "nodo", "objeto", "targs", "desplazado", "pendientes")

    def __init__(self, modo: str, tipo: T.Tipo | None = None, valor=None, nodo: Nodo | None = None,
                 objeto=None):
        """Operando con su modo, tipo y valor constante."""
        self.modo = modo
        self.tipo = tipo if tipo is not None else T.INVALIDO
        self.valor = valor
        self.nodo = nodo
        self.objeto = objeto
        self.targs = None
        # `1 << n` con n variable: la constante de la izquierda toma el tipo del contexto,
        # que tiene que ser entero (spec §Operators).
        self.desplazado = False
        # Constantes de esa expresión que tienen que caber en el tipo que dé el contexto
        # (el 256 de `var x uint8 = 256 << n`).
        self.pendientes = ()


def _desplazado(n: Nodo, tipo: T.Tipo, *operandos: Op) -> Op:
    """Resultado no constante y sin tipo de operar con un `1 << n`; junta las constantes pendientes."""
    resultado = Op(VALOR, tipo, nodo=n)
    resultado.desplazado = True
    valores = []
    for o in operandos:
        valores += [o.valor] if o.modo == CONST else o.pendientes
    reales = [v.real if isinstance(v, C.Complejo) and v.imag == 0 else v for v in valores]
    # Bastan los extremos y uno que no sea entero: si esos caben, caben todos.
    enteros = [v for v in reales if not isinstance(v, C.Complejo) and v.denominator == 1]
    otros = [v for v in reales if isinstance(v, C.Complejo) or v.denominator != 1]
    resultado.pendientes = tuple(([min(enteros), max(enteros)] if enteros else []) + otros[:1])
    return resultado


def _pendiente_no_cabe(op: Op, t: T.Tipo) -> str | None:
    """Motivo por el que una constante pendiente de `op` no cabe en `t`; la deja en op.valor para el mensaje."""
    sub = t.subyacente()
    if op.modo == CONST or isinstance(t, T.ParamTipo) or not isinstance(sub, T.Basico):
        return None
    for v in op.pendientes:
        _, motivo = C.representar(v, sub)
        if motivo:
            op.valor = v
            return motivo
    return None


def pendientes_caben(az: N.Analizador, op: Op, t: T.Tipo, nodo: Nodo) -> bool:
    """Revisa, y reporta si no, que las constantes de un `1 << n` sin tipo quepan en `t`."""
    motivo = _pendiente_no_cabe(op, t)
    if motivo is None:
        return True
    if motivo == "desborda":
        reportar(az, N.R_REPR, nodo, f"La constante {C.texto(op.valor)} no cabe en el tipo '{t}' (desborda).",
                 N._rango_sugerencia(t.subyacente()))
    else:
        reportar(az, N.R_CONV, nodo, f"La constante {C.texto(op.valor)} no es entera: no cabe en '{t}' "
                                     "sin perder los decimales.", "Usa un valor entero.")
    return False


def invalido(n: Nodo | None = None) -> Op:
    """Operando inválido (el error ya se reportó)."""
    return Op(INVALIDO, T.INVALIDO, nodo=n)


def texto_expr(n: Nodo | None) -> str:
    """Texto aproximado de una expresión para los mensajes: x, f(…), a[i], p.campo."""
    if n is None:
        return ""
    if n.tipo in ("Ident", "BasicLit"):
        return n.dato
    if n.tipo == "SelectorExpr":
        return n.dato if not n.hijos else texto_expr(n.hijos[0]) + n.dato
    if n.tipo == "CallExpr":
        return (n.dato or texto_expr(n.hijos[0].hijos[0])) + "(…)"
    if n.tipo == "IndexExpr":
        return (n.dato or texto_expr(n.hijos[0])) + "[…]"
    if n.tipo == "ParenExpr":
        return "(" + texto_expr(n.hijos[0]) + ")"
    if n.tipo == "UnaryExpr":
        return n.dato + texto_expr(n.hijos[0])
    if n.tipo == "BinaryExpr":
        return f"{texto_expr(n.hijos[0])} {n.dato} {texto_expr(n.hijos[1])}"
    if n.tipo in ("Type", "CompositeLit", "ArrayLit"):
        return n.dato + ("{…}" if n.tipo != "Type" else "")
    if n.tipo == "MapLit":
        return "map{…}"
    if n.tipo == "Fun":
        return texto_expr(n.hijos[0])
    if n.tipo == "FuncLit":
        return "func(…){…}"
    return n.dato or n.tipo


# ---------------------------------------------------------------------------
# Despacho
# ---------------------------------------------------------------------------

def evaluar(az: N.Analizador, n: Nodo, pista: T.Tipo | None = None, varios: int = 0) -> Op:
    """Revisa la expresión `n` y devuelve su operando (puede ser un tipo, un paquete o varios valores).

    `pista` es el tipo esperado (para los literales `{...}` sin tipo).
    """
    if n is None:
        return invalido()
    funcion = _EXPRESIONES.get(n.tipo)
    if funcion is None:
        if n.tipo in ("Type", "MapType"):
            return Op(TIPO, N.tipo_de(az, n), nodo=n)
        return invalido(n)
    op = funcion(az, n, pista)
    op.nodo = op.nodo or n
    return op


def valor(az: N.Analizador, n: Nodo, pista: T.Tipo | None = None) -> Op:
    """Como `evaluar`, pero exige un valor: un tipo, un paquete o una integrada sin llamar son errores."""
    return como_valor(az, evaluar(az, n, pista), n, pista)


def como_valor(az: N.Analizador, op: Op, n: Nodo, pista: T.Tipo | None = None) -> Op:
    """Exige que un operando ya evaluado sea un valor (lo que hace `valor` sin volver a evaluar)."""
    if op.modo == TIPO:
        if not T.invalido(op.tipo):
            reportar(az, N.R_ID, n, f"'{texto_expr(n)}' es un tipo, no un valor.",
                     f"Para crear un valor usa {texto_expr(n)}{{...}} o una conversión {texto_expr(n)}(x).",
                     texto=texto_expr(n))
        return invalido(n)
    if op.modo == PAQUETE:
        reportar(az, N.R_PAQ, n, f"El paquete '{texto_expr(n)}' no es un valor: usa uno de sus nombres.",
                 f"Escribe {texto_expr(n)}.Nombre.", texto=texto_expr(n))
        return invalido(n)
    if op.modo == INTEGRADA:
        reportar(az, N.R_INTEG, n, f"La función integrada '{texto_expr(n)}' tiene que llamarse.",
                 f"Escribe {texto_expr(n)}(...).", texto=texto_expr(n))
        return invalido(n)
    if op.modo == COMMAOK:
        op.modo = VALOR
    if op.modo == VALOR and isinstance(op.tipo, T.Firma) and op.tipo.tparams \
            and not (pista is not None and isinstance(T.nucleo(pista), T.Firma)):
        reportar(az, N.R_GEN, n, f"La función genérica '{texto_expr(n)}' no se puede usar sin instanciarla.",
                 f"Llámala, o indica sus tipos: {texto_expr(n)}[int].", texto=texto_expr(n))
        return invalido(n)
    return op


def exigir_valor(az: N.Analizador, op: Op, regla: str, que: str = "", nodo: Nodo | None = None,
                 regla_varios: str | None = None) -> bool:
    """Exige un solo valor: reporta una llamada sin resultados o con varios. Devuelve si sirve.

    `regla_varios` es la regla para varios valores, si no es `regla` (en x := f() es Asignaciones).
    """
    if op.modo == INVALIDO:
        return False
    n = nodo or op.nodo
    if op.modo == NOVALOR:
        destino = f" para '{que}'" if que else ""
        reportar(az, regla, n, f"'{texto_expr(op.nodo)}' no devuelve ningún valor{destino}.",
                 "La función no tiene tipo de retorno: llámala sola, como una sentencia.",
                 texto=texto_expr(op.nodo).split("(")[0])
        return False
    if isinstance(op.tipo, T.Tupla):
        reportar(az, regla_varios or regla, n, f"'{texto_expr(op.nodo)}' devuelve {len(op.tipo.tipos)} valores {op.tipo} "
                               "donde se espera uno solo.",
                 "Guarda los resultados en varias variables: a, b := f().",
                 texto=texto_expr(op.nodo).split("(")[0])
        return False
    return True


def valores_multiples(az: N.Analizador, op: Op, cantidad: int) -> list[T.Tipo] | None:
    """Tipos de los `cantidad` valores de una llamada de varios resultados o de una forma `v, ok`."""
    if op.modo == INVALIDO:
        return None
    if isinstance(op.tipo, T.Tupla) and len(op.tipo.tipos) == cantidad:
        return list(op.tipo.tipos)
    if cantidad == 2 and op.modo in (COMMAOK, MAPINDEX):
        return [op.tipo, T.SIN_TIPO_BOOL]
    return None


# ---------------------------------------------------------------------------
# Asignabilidad (spec §Assignability) y conversiones implícitas
# ---------------------------------------------------------------------------

def asignable(az: N.Analizador, op: Op, destino: T.Tipo) -> tuple[Op | None, str | None]:
    """¿Se puede guardar `op` en una variable de tipo `destino`?

    Devuelve (operando convertido, None) o (None, motivo): "conversion"
    (dos numéricos distintos), "trunca", "desborda", "tipo" o
    "interfaz:<explicación>".
    """
    v = op.tipo
    if T.invalido(v) or T.invalido(destino):
        return op, None
    if T.sin_tipo(v):
        return convertir_sin_tipo(op, destino)
    if T.identicos(v, destino):
        return op, None
    vs, ds = v.subyacente(), destino.subyacente()
    if isinstance(v, T.Firma) and v.tparams and isinstance(T.nucleo(destino), T.Firma):
        from . import genericos
        instancia = genericos.inferir_de_tipo(v, T.nucleo(destino), op.targs)
        if instancia is None:
            return None, "tipo"
        return asignable(az, Op(op.modo, instancia, nodo=op.nodo), destino)
    # Un tipo sin nombre se asigna a un parámetro de tipo (o al revés) si vale para todo su conjunto.
    if isinstance(destino, T.ParamTipo) and not T.es_nombrado(v):
        terminos = destino.interfaz().terminos()
        if terminos and all(T.identicos(vs, t.tipo.subyacente()) for t in terminos):
            return Op(VALOR if op.modo == CONST else op.modo, destino, nodo=op.nodo), None
    if isinstance(v, T.ParamTipo) and not T.es_nombrado(destino) and not isinstance(ds, T.Interfaz):
        terminos = v.interfaz().terminos()
        if terminos and all(T.identicos(ds, t.tipo.subyacente()) for t in terminos):
            return Op(VALOR if op.modo == CONST else op.modo, destino, nodo=op.nodo), None
    if (T.identicos(vs, ds) and not isinstance(v, T.ParamTipo) and not isinstance(destino, T.ParamTipo)
            and (not T.es_nombrado(v) or not T.es_nombrado(destino))):
        return Op(op.modo, destino, op.valor, op.nodo), None
    if (isinstance(vs, T.Canal) and isinstance(ds, T.Canal) and vs.direccion == T.Canal.AMBOS
            and T.identicos(vs.elem, ds.elem) and (not T.es_nombrado(v) or not T.es_nombrado(destino))):
        return Op(VALOR if op.modo == CONST else op.modo, destino, nodo=op.nodo), None
    if T.es_interfaz(destino):
        falta = T.falta_para_implementar(v, ds, _firma_de_metodo)
        if falta is None:
            return Op(VALOR if op.modo == CONST else op.modo, destino, nodo=op.nodo), None
        return None, "interfaz:" + falta
    if T.es_numerico(v) and T.es_numerico(destino) and not isinstance(v, T.ParamTipo):
        return None, "conversion"
    return None, "tipo"


def _firma_de_metodo(obj, receptor):
    """Firma de un método declarado, resuelta y vista desde el receptor."""
    from .declaraciones import firma_metodo
    return firma_metodo(obj, receptor)


def convertir_sin_tipo(op: Op, destino: T.Tipo) -> tuple[Op | None, str | None]:
    """Da a una constante sin tipo (o nil, o un bool de comparación) el tipo `destino`."""
    v = op.tipo
    if v is T.SIN_TIPO_NIL:
        return (Op(VALOR, destino, nodo=op.nodo), None) if T.admite_nil(destino) else (None, "tipo")
    if op.desplazado and op.modo != CONST:
        final = T.por_defecto(v) if T.es_interfaz(destino) else destino
        if not T.es_entero(final):
            return None, "desplazamiento"
        motivo = _pendiente_no_cabe(op, final)
        if motivo:
            return None, motivo
    if isinstance(destino, T.ParamTipo):
        terminos = destino.interfaz().terminos()
        if not terminos:
            return None, "tipo"
        for t in terminos:
            _, motivo = convertir_sin_tipo(op, t.tipo)
            if motivo:
                return None, motivo
        return Op(op.modo, destino, op.valor, op.nodo), None
    ds = destino.subyacente()
    if isinstance(ds, T.Interfaz):
        if op.modo == CONST and T.es_numerico(v):
            # En una interfaz la constante toma su tipo por defecto, y tiene que caber en él.
            _, motivo = C.representar(op.valor, T.por_defecto(v))
            if motivo:
                return None, motivo
        if ds.vacia() or not ds.metodos_todos():
            defecto = T.por_defecto(v)
            if ds.terminos() is not None:
                return convertir_sin_tipo(op, defecto) if any(
                    T._en_termino(defecto, x) for x in ds.terminos()) else (None, "tipo")
            return Op(op.modo if op.modo != CONST else VALOR, defecto, op.valor, op.nodo), None
        falta = T.falta_para_implementar(T.por_defecto(v), ds, _firma_de_metodo)
        return (Op(VALOR, destino, nodo=op.nodo), None) if falta is None else (None, "interfaz:" + falta)
    if not isinstance(ds, T.Basico) or ds is T.INVALIDO:
        return None, "tipo"
    if op.modo != CONST:
        # bool sin tipo de una comparación, o un desplazamiento sin tipo (1<<n toma el tipo del contexto).
        if v.clase == ds.clase or (v.clase in ("int", "float", "complex") and ds.clase in ("int", "float", "complex")):
            return Op(VALOR if op.modo == CONST else op.modo, destino, nodo=op.nodo), None
        return None, "tipo"
    if v.clase in ("bool", "string") or ds.clase in ("bool", "string"):
        if v.clase != ds.clase:
            return None, "tipo"
        return Op(CONST, destino, op.valor, op.nodo), None
    convertido, motivo = C.representar(op.valor, ds)
    if motivo:
        return None, motivo
    return Op(CONST, destino, convertido, op.nodo), None


def asignar(az: N.Analizador, op: Op, destino: T.Tipo, nodo: Nodo, contexto: str, nombre: str = "",
            valor_nodo: Nodo | None = None, posicion: int = 0) -> Op | None:
    """Revisa que `op` se pueda guardar en `destino` y reporta con la regla de su contexto.

    contexto: "var", "const", "=" (variables), "argumento", "elemento",
    "clave", "campo", "envio", "retorno" o "case". Devuelve el operando
    convertido, o None si no se pudo.
    """
    if op.modo == INVALIDO or T.invalido(destino):
        return None
    convertido, motivo = asignable(az, op, destino)
    if motivo is None:
        return convertido
    if motivo in ("desborda", "trunca") and T.es_interfaz(destino):
        destino = T.por_defecto(op.tipo)
    recibido, esperado = T.mostrar(op.tipo), str(destino)
    texto = nombre or texto_expr(valor_nodo or op.nodo)
    if motivo == "conversion":
        _reportar_conversion(az, nodo, contexto, nombre, recibido, esperado, posicion, valor_nodo or op.nodo)
    elif motivo == "trunca":
        regla = N.R_CONV
        reportar(az, regla, nodo, f"La constante {C.texto(op.valor)} no es entera: no cabe en '{esperado}' "
                                  "sin perder los decimales.",
                 f"Usa un valor entero o declara {('a ' + repr(nombre)) if nombre else 'el destino'} como float64.",
                 texto=_texto_contexto(contexto, nombre, valor_nodo or op.nodo))
    elif motivo == "desplazamiento":
        _error_desplazamiento_contexto(az, nodo, op, destino)
    elif motivo == "desborda":
        reportar(az, N.R_REPR, nodo, f"La constante {C.texto(op.valor)} no cabe en el tipo '{esperado}' (desborda).",
                 N._rango_sugerencia(destino.subyacente()) if isinstance(destino.subyacente(), T.Basico)
                 else "Usa un valor más chico.",
                 texto=_texto_contexto(contexto, nombre, valor_nodo or op.nodo))
    elif motivo.startswith("interfaz:"):
        reportar(az, N.R_INTERF, nodo, f"'{recibido}' no implementa la interfaz '{esperado}': {motivo[9:]}.",
                 f"Agrega a '{recibido}' los métodos de '{esperado}' con la misma firma.",
                 texto=_texto_contexto(contexto, nombre, valor_nodo or op.nodo))
    else:
        _reportar_tipo(az, nodo, contexto, nombre, recibido, esperado, posicion, valor_nodo or op.nodo)
    return None


def desplazamiento_por_defecto(az: N.Analizador, op: Op, nodo: Nodo) -> bool:
    """Un `1.0 << n` sin contexto toma su tipo por defecto: tiene que ser entero y caber. Devuelve si sirve."""
    if not op.desplazado or op.modo == CONST or not T.sin_tipo(op.tipo):
        return True
    if not T.es_entero(T.por_defecto(op.tipo)):
        _error_desplazamiento_contexto(az, nodo, op, T.por_defecto(op.tipo))
        return False
    return pendientes_caben(az, op, T.por_defecto(op.tipo), nodo)


def _error_desplazamiento_contexto(az, nodo, op: Op, destino: T.Tipo) -> None:
    """`1 << n` usado donde se espera un no entero: la constante se volvería float y no se desplaza."""
    final = T.por_defecto(op.tipo) if T.es_interfaz(destino) else destino
    reportar(az, N.R_OP, nodo, f"Desplazamiento inválido: '{texto_expr(op.nodo)}' tomaría el tipo '{final}', "
                               "y solo se desplazan enteros.",
             "Convierte la constante a un entero antes de desplazar: int(1) << n, o usa un destino entero.")


def _texto_contexto(contexto: str, nombre: str, valor_nodo: Nodo | None) -> str:
    """Texto que se señala en la línea según el contexto: la variable o el valor."""
    if contexto in ("var", "const", "=") and nombre:
        return nombre
    return texto_expr(valor_nodo).split("(")[0]


def _reportar_conversion(az, nodo, contexto, nombre, recibido, esperado, posicion, valor_nodo):
    """Regla Conversión: dos tipos numéricos distintos sin conversión explícita."""
    if contexto == "argumento":
        mensaje = (f"El argumento {posicion} de '{nombre}' es de tipo '{recibido}', "
                   f"pero el parámetro espera '{esperado}'.")
        texto = f"{nombre}("
    else:
        mensaje = f"No existe conversión implícita del tipo '{recibido}' al tipo '{esperado}'."
        texto = _texto_contexto(contexto, nombre, valor_nodo)
    if esperado == "float64" and recibido == "int":
        sugerencia = ("Usa un valor de tipo float64: escribe el literal con decimales "
                      "(5.0 en vez de 5), una variable declarada como float64 o la conversión float64(x).")
    elif esperado == "int" and recibido == "float64":
        sugerencia = ("Un int no puede guardar decimales: usa un valor entero, declara la variable "
                      "como float64 o convierte con int(x) (descarta los decimales).")
    else:
        sugerencia = f"Go no convierte números automáticamente: convierte con {esperado}(x)."
    reportar(az, N.R_CONV, nodo, mensaje, sugerencia, texto=texto)


def _reportar_tipo(az, nodo, contexto, nombre, recibido, esperado, posicion, valor_nodo):
    """El valor no es del tipo del destino: el mensaje y la regla dependen del contexto."""
    if contexto in ("var", "=", "const"):
        que = "la constante" if contexto == "const" else "la variable"
        reportar(az, N.R_ASIG, nodo,
                 f"No se puede asignar un valor de tipo '{recibido}' a {que} '{nombre}' de tipo '{esperado}'.",
                 f"Asigna un valor de tipo '{esperado}' o declara '{nombre}' con otro tipo.", texto=nombre or None)
    elif contexto == "argumento":
        reportar(az, N.R_LLAM, nodo, f"El argumento {posicion} de '{nombre}' es de tipo '{recibido}', "
                                     f"pero el parámetro espera '{esperado}'.",
                 f"Pasa un valor de tipo '{esperado}' en esa posición.", texto=f"{nombre}(")
    elif contexto == "envio":
        reportar(az, N.R_CANAL, nodo, f"Se envía un valor de tipo '{recibido}' por un canal de '{esperado}'.",
                 f"Envía un valor de tipo '{esperado}'.", texto="<-")
    elif contexto == "case":
        reportar(az, N.R_OP, nodo, f"El valor del 'case' es de tipo '{recibido}', pero la expresión del "
                                   f"'switch' es '{esperado}'.",
                 f"Usa un valor de tipo '{esperado}' en este caso.")
    elif contexto == "campo":
        reportar(az, N.R_ASIG, nodo, f"El campo '{nombre}' es de tipo '{esperado}' y recibe un valor de tipo '{recibido}'.",
                 f"Asigna al campo un valor de tipo '{esperado}'.", texto=nombre or None)
    elif contexto == "clave":
        reportar(az, N.R_ASIG, nodo, f"La clave es de tipo '{recibido}', pero el map usa claves '{esperado}'.",
                 f"Usa claves de tipo '{esperado}'.", texto=texto_expr(valor_nodo))
    else:  # elemento de un literal
        reportar(az, N.R_ASIG, nodo, f"No se puede guardar un valor de tipo '{recibido}' en una colección de '{esperado}'.",
                 f"Todos los elementos tienen que ser de tipo '{esperado}'.", texto=texto_expr(valor_nodo))


# ---------------------------------------------------------------------------
# Nombres y literales
# ---------------------------------------------------------------------------

def _ident(az: N.Analizador, n: Nodo, pista) -> Op:
    """Un nombre: variable, constante, tipo, función, paquete, integrada o nil."""
    if n.dato == "_":
        reportar(az, N.R_VACIO, n, "El identificador vacío '_' no es un valor: no se puede leer.",
                 "'_' solo va a la izquierda de una asignación, para descartar un valor.", texto="_")
        return invalido(n)
    obj = N.identificador(az, n.dato, n)
    if obj is None:
        return invalido(n)
    return _op_de_objeto(az, obj, n)


def _op_de_objeto(az: N.Analizador, obj, n: Nodo) -> Op:
    """Operando que denota un objeto ya resuelto."""
    if obj.clase == "var":
        return Op(VARIABLE, obj.tipo, nodo=n, objeto=obj) if not T.invalido(obj.tipo) else invalido(n)
    if obj.clase == "const":
        if obj.nombre == "iota" and obj.tipo is T.SIN_TIPO_INT and obj.valor is None and not obj.simbolo:
            if az.iota is None:
                reportar(az, N.R_CONST, n, "'iota' solo existe dentro de una declaración const.",
                         "Usa iota en un grupo const ( A = iota; B; C ).", texto="iota")
                return invalido(n)
            return Op(CONST, T.SIN_TIPO_INT, az.iota, n)
        if T.invalido(obj.tipo) or obj.valor is None:
            return invalido(n)
        return Op(CONST, obj.tipo, obj.valor, n, obj)
    if obj.clase == "tipo":
        if getattr(obj, "alias_tparams", None) and obj.tipo is not None:
            return Op(TIPO, N.AliasGenerico(obj.nombre, obj.alias_tparams, obj.tipo), nodo=n, objeto=obj)
        return Op(TIPO, obj.tipo or T.INVALIDO, nodo=n, objeto=obj)
    if obj.clase == "func":
        if obj.tipo is None:
            return invalido(n)
        return Op(VALOR, obj.tipo, nodo=n, objeto=obj)
    if obj.clase == "paquete":
        return Op(PAQUETE, nodo=n, objeto=obj)
    if obj.clase == "integrada":
        return Op(INTEGRADA, nodo=n, objeto=obj)
    if obj.clase == "nil":
        return Op(VALOR, T.SIN_TIPO_NIL, nodo=n)
    return invalido(n)


def _literal(az: N.Analizador, n: Nodo, pista) -> Op:
    """Literal básico: constante sin tipo con su valor exacto."""
    try:
        tipo, v = C.valor_literal(n.dato)
        if isinstance(v, str):
            _reservar_texto(az, v)
    except C.ErrorConstante as e:
        reportar(az, N.R_REPR, n, f"Literal inválido: {e}.", "Usa un valor más chico.")
        return invalido(n)
    return Op(CONST, tipo, v, n)


def _reservar_texto(az: N.Analizador, resultado: str, *operandos: Op) -> None:
    """Descuenta `resultado` de la memoria para strings constantes del análisis; lanza ErrorConstante si no queda.

    El límite por string no basta: miles de constantes cortas de escribir pueden guardar uno
    grande cada una. Los operandos intermedios de a + b + c se devuelven, porque no se conservan.
    """
    az.memoria_textos -= sys.getsizeof(resultado)
    for o in operandos:
        if o.nodo is not None and o.nodo.tipo in ("BinaryExpr", "BasicLit"):
            az.memoria_textos += sys.getsizeof(o.valor)
    if az.memoria_textos < 0:
        raise C.ErrorConstante("el texto no cabe en el límite del analizador (demasiados strings constantes)")


def _paren(az: N.Analizador, n: Nodo, pista) -> Op:
    """(x): el mismo operando."""
    return evaluar(az, n.hijos[0], pista) if n.hijos else invalido(n)


# ---------------------------------------------------------------------------
# Operadores (spec §Operators)
# ---------------------------------------------------------------------------

_ARITMETICOS = ("+", "-", "*", "/", "%", "&", "|", "^", "&^")
_COMPARACION = ("==", "!=", "<", "<=", ">", ">=")


def _binaria(az: N.Analizador, n: Nodo, pista) -> Op:
    """a op b: los operandos se igualan de tipo y se revisa que el operador se aplique a él."""
    op = n.dato
    x = valor(az, n.hijos[0])
    y = valor(az, n.hijos[1])
    if x.modo == INVALIDO or y.modo == INVALIDO:
        return invalido(n)
    for o in (x, y):
        if not exigir_valor(az, o, N.R_OP, nodo=n):
            return invalido(n)
    if op in ("<<", ">>"):
        return _desplazamiento(az, n, x, y, pista)
    return operar(az, n, op, x, y)


def operar(az: N.Analizador, n: Nodo, op: str, x: Op, y: Op) -> Op:
    """Aplica `op` a dos operandos ya revisados; lo usan `a op b` y `x op= v`."""
    if T.invalido(x.tipo) or T.invalido(y.tipo):
        return invalido(n)
    x, y = _igualar(az, n, op, x, y)
    if x is None:
        return invalido(n)
    if not T.identicos(x.tipo, y.tipo) and op in _COMPARACION and x.tipo is not T.SIN_TIPO_NIL \
            and y.tipo is not T.SIN_TIPO_NIL and not T.es_interfaz(x.tipo) and not T.es_interfaz(y.tipo):
        # En una comparación basta que un operando sea asignable al tipo del otro.
        if asignable(az, x, y.tipo)[1] is None:
            x = Op(x.modo, y.tipo, x.valor, x.nodo)
        elif asignable(az, y, x.tipo)[1] is None:
            y = Op(y.modo, x.tipo, y.valor, y.nodo)
    if not T.identicos(x.tipo, y.tipo):
        if op in _COMPARACION and (x.tipo is T.SIN_TIPO_NIL or y.tipo is T.SIN_TIPO_NIL):
            otro = y if x.tipo is T.SIN_TIPO_NIL else x
            if T.admite_nil(otro.tipo) and op not in ("==", "!="):
                reportar(az, N.R_OP, n, f"'{op}' no se aplica a nil: con nil solo se usa == o !=.",
                         "Compara con == nil o != nil.")
                return invalido(n)
            if T.admite_nil(otro.tipo):
                return Op(VALOR, T.SIN_TIPO_BOOL, nodo=n)
        if op in ("==", "!=") and (T.es_interfaz(x.tipo) or T.es_interfaz(y.tipo)):
            iface, otro = (x, y) if T.es_interfaz(x.tipo) else (y, x)
            if asignable(az, otro, iface.tipo)[1] is None:
                if not T.comparable(otro.tipo):
                    reportar(az, N.R_OP, n, f"No se puede comparar una interfaz con un valor de tipo "
                                            f"'{T.mostrar(otro.tipo)}': ese tipo no se compara con ==.",
                             "Los slices, maps y funciones solo se comparan con nil.")
                    return invalido(n)
                return Op(VALOR, T.SIN_TIPO_BOOL, nodo=n)
        _error_tipos(az, n, op, x.tipo, y.tipo)
        return invalido(n)
    t = x.tipo
    if op in ("&&", "||"):
        if not T.es_bool(t):
            _error_logico(az, n, op, x.tipo, y.tipo)
            return invalido(n)
        if x.modo == CONST and y.modo == CONST:
            return Op(CONST, t, C.binaria(op, x.valor, y.valor, False), n)
        return Op(VALOR, t, nodo=n)
    if op in _COMPARACION:
        if (x.desplazado or y.desplazado) and T.sin_tipo(t) and not T.es_entero(T.por_defecto(t)):
            # 1<<s == 1.0: los dos lados toman el tipo por defecto float64, que no se desplaza.
            _error_desplazamiento_contexto(az, n, x if x.desplazado else y, T.por_defecto(t))
            return invalido(n)
        if (x.desplazado or y.desplazado) and T.sin_tipo(t) \
                and not pendientes_caben(az, _desplazado(n, t, x, y), T.por_defecto(t), n):
            return invalido(n)
        return _comparar(az, n, op, x, y)
    if not _operador_admite(op, t):
        _error_operador(az, n, op, x.tipo, y.tipo)
        return invalido(n)
    if op in ("/", "%") and y.modo == CONST and C._es_cero(y.valor) and (T.es_entero(t) or x.modo == CONST):
        reportar(az, N.R_OP, n, f"División entre cero: '{texto_expr(n)}'.",
                 "Revisa el divisor: dividir entre 0 no tiene resultado.")
        return invalido(n)
    if (x.desplazado or y.desplazado) and T.sin_tipo(t) and not (x.modo == CONST and y.modo == CONST):
        return _desplazado(n, t, x, y)
    if x.modo == CONST and y.modo == CONST:
        try:
            v = C.binaria(op, x.valor, y.valor, T.es_entero(t) or t in (T.SIN_TIPO_INT, T.SIN_TIPO_RUNE))
            if isinstance(v, str):
                _reservar_texto(az, v, x, y)
        except C.ErrorConstante as e:
            regla = N.R_REPR if "no cabe" in str(e) else N.R_OP
            reportar(az, regla, n, f"Operación inválida entre constantes: {e}.", "Revisa los valores.")
            return invalido(n)
        if not T.sin_tipo(t):
            v = N.valor_constante(v, t, az, n, texto=n.dato)
            if v is None:
                return invalido(n)
        return Op(CONST, t, v, n)
    return Op(VALOR, t, nodo=n)


def _igualar(az: N.Analizador, n: Nodo, op: str, x: Op, y: Op):
    """Convierte la constante sin tipo de un lado al tipo del otro (spec §Operators)."""
    if T.sin_tipo(x.tipo) and not T.sin_tipo(y.tipo):
        nx = _convertir_operando(az, n, op, x, y.tipo, y.tipo)
        return (nx, y) if nx is not None else (None, None)
    if T.sin_tipo(y.tipo) and not T.sin_tipo(x.tipo):
        ny = _convertir_operando(az, n, op, y, x.tipo, x.tipo)
        return (x, ny) if ny is not None else (None, None)
    if T.sin_tipo(x.tipo) and T.sin_tipo(y.tipo):
        if x.tipo is T.SIN_TIPO_NIL or y.tipo is T.SIN_TIPO_NIL:
            return x, y
        rx, ry = T.RANGO_SIN_TIPO.get(x.tipo), T.RANGO_SIN_TIPO.get(y.tipo)
        if rx is not None and ry is not None:
            mayor = x.tipo if rx >= ry else y.tipo
            if x.desplazado or y.desplazado:
                # (1<<s) + 4.0 sigue sin tipo: el contexto decide si termina siendo entero.
                resultado = (Op(x.modo, mayor, x.valor, x.nodo), Op(y.modo, mayor, y.valor, y.nodo))
                for o, original in zip(resultado, (x, y)):
                    o.desplazado, o.pendientes = True, original.pendientes
                return resultado
            return Op(x.modo, mayor, x.valor, x.nodo), Op(y.modo, mayor, y.valor, y.nodo)
    return x, y


def _convertir_operando(az, n, op, o: Op, destino: T.Tipo, otro: T.Tipo) -> Op | None:
    """Convierte un operando sin tipo para operar con uno de tipo `destino`."""
    if o.tipo is T.SIN_TIPO_NIL:
        return o
    a_interfaz = T.es_interfaz(destino) and op in _COMPARACION
    if a_interfaz:
        destino = T.por_defecto(o.tipo)
    convertido, motivo = convertir_sin_tipo(o, destino)
    if a_interfaz and motivo is None:
        return Op(o.modo if o.modo != CONST else VALOR, destino, o.valor, o.nodo)
    if motivo is None:
        return convertido
    if motivo == "desplazamiento":
        _error_desplazamiento_contexto(az, n, o, destino)
        return None
    if motivo == "trunca":
        reportar(az, N.R_CONV, n, f"La constante {C.texto(o.valor)} no es entera: no se puede operar con un "
                                  f"'{destino}' sin perder los decimales.",
                 f"Usa operandos del mismo tipo: convierte con float64(x) o usa un entero.")
    elif motivo == "desborda":
        reportar(az, N.R_REPR, n, f"La constante {C.texto(o.valor)} no cabe en el tipo '{destino}' (desborda).",
                 "Usa un valor más chico o un tipo con más rango.")
    else:
        _error_tipos(az, n, op, o.tipo if o.nodo is n.hijos[0] else otro,
                     otro if o.nodo is n.hijos[0] else o.tipo)
    return None


def _operador_admite(op: str, t: T.Tipo) -> bool:
    """¿El operador aritmético o de bits se aplica a operandos de tipo `t`?"""
    if op == "+":
        return T.es_clase(t, "int", "float", "complex", "string")
    if op in ("-", "*", "/"):
        return T.es_numerico(t)
    return T.es_entero(t)


def _comparar(az: N.Analizador, n: Nodo, op: str, x: Op, y: Op) -> Op:
    """== != < <= > >= entre operandos del mismo tipo; el resultado es un bool sin tipo."""
    t = x.tipo
    if op in ("==", "!="):
        if isinstance(t, T.ParamTipo) and not T.comparable(t):
            reportar(az, N.R_OP, n, f"Los valores del parámetro de tipo '{t}' no se comparan con '{op}': su "
                                    f"restricción admite tipos que no son comparables.",
                     f"Restringe el parámetro: [{t} comparable].")
            return invalido(n)
        if not T.comparable(t):
            reportar(az, N.R_OP, n, f"Los valores de tipo '{T.mostrar(t)}' no se comparan con '{op}'; "
                                    "solo se pueden comparar contra nil.",
                     "Los slices, maps y funciones solo se comparan con nil; compara sus elementos "
                     "uno por uno (o usa slices.Equal).")
            return invalido(n)
    elif not T.ordenado(t):
        if not N.R_CONV or not _mezcla_numerica(x.tipo, y.tipo):
            reportar(az, N.R_OP, n, f"No se pueden comparar valores de tipo '{T.mostrar(x.tipo)}' y "
                                    f"'{T.mostrar(y.tipo)}' con '{op}'.",
                     "Compara valores del mismo tipo (int, float64 o string).")
        return invalido(n)
    if x.modo == CONST and y.modo == CONST:
        try:
            return Op(CONST, T.SIN_TIPO_BOOL, C.comparar(op, x.valor, y.valor), n)
        except C.ErrorConstante as e:
            reportar(az, N.R_REPR, n, f"Comparación inválida entre constantes: {e}.", "Usa valores más chicos.")
            return invalido(n)
    return Op(VALOR, T.SIN_TIPO_BOOL, nodo=n)


def _mezcla_numerica(a: T.Tipo, b: T.Tipo) -> bool:
    """Dos tipos numéricos distintos (int y float64): es la regla Conversión."""
    return (T.es_numerico(a) and T.es_numerico(b) and not T.identicos(a, b)
            and not isinstance(a, T.ParamTipo) and not isinstance(b, T.ParamTipo))


def _error_tipos(az: N.Analizador, n: Nodo, op: str, a: T.Tipo, b: T.Tipo) -> None:
    """Operandos de tipos distintos: Conversión si son dos números, si no Operaciones permitidas."""
    izq, der = T.mostrar(a), T.mostrar(b)
    if _mezcla_numerica(T.por_defecto(a), T.por_defecto(b)):
        reportar(az, N.R_CONV, n,
                 f"No existe conversión implícita entre '{izq}' y '{der}': la operación '{op}' mezcla "
                 f"un operando de tipo '{izq}' con uno de tipo '{der}'.",
                 "Go no convierte números automáticamente: usa operandos del mismo tipo (por ejemplo, "
                 "escribe 2.0 en vez de 2 si el otro operando es float64) o convierte con float64(x).")
    elif op in ("&&", "||"):
        _error_logico(az, n, op, a, b)
    elif op in ("==", "!="):
        reportar(az, N.R_OP, n, f"Comparación '{op}' inválida entre '{izq}' y '{der}'.",
                 "Ambos lados de la comparación deben ser del mismo tipo.")
    elif op in _COMPARACION:
        reportar(az, N.R_OP, n, f"No se pueden comparar valores de tipo '{izq}' y '{der}' con '{op}'.",
                 "Compara valores del mismo tipo (int, float64 o string).")
    else:
        _error_operador(az, n, op, a, b)


def _error_logico(az: N.Analizador, n: Nodo, op: str, a: T.Tipo, b: T.Tipo) -> None:
    """&& y || solo entre bool."""
    reportar(az, N.R_OP, n, f"Operación lógica '{op}' inválida entre '{T.mostrar(a)}' y '{T.mostrar(b)}'.",
             "Los operadores lógicos '&&' y '||' solo aceptan operandos de tipo 'bool'.")


def _error_operador(az: N.Analizador, n: Nodo, op: str, a: T.Tipo, b: T.Tipo) -> None:
    """El operador no se aplica a ese tipo (o los operandos no coinciden)."""
    izq, der = T.mostrar(a), T.mostrar(b)
    if op == "+":
        sugerencia = "El operador '+' solo suma números del mismo tipo o concatena dos 'string'."
    elif op == "%":
        sugerencia = "El operador módulo '%' solo se aplica entre números enteros."
    elif op in ("&", "|", "^", "&^"):
        sugerencia = f"El operador '{op}' solo se aplica entre números enteros."
    else:
        sugerencia = f"El operador '{op}' solo puede aplicarse entre números del mismo tipo."
    incompatibles = " (tipos incompatibles)" if izq != der else ""
    reportar(az, N.R_OP, n, f"Operación '{op}' inválida entre operandos de tipo '{izq}' y '{der}'{incompatibles}.",
             sugerencia)


def _desplazamiento(az: N.Analizador, n: Nodo, x: Op, y: Op, pista) -> Op:
    """x << y y x >> y: y es un entero no negativo; x es un entero (o una constante entera)."""
    if y.modo == CONST and T.sin_tipo(y.tipo):
        convertido, motivo = C.representar(y.valor, T.SIN_TIPO_INT)
        if motivo or convertido < 0:
            reportar(az, N.R_OP, n, f"La cantidad a desplazar tiene que ser un entero no negativo, y es {C.texto(y.valor)}.",
                     "Usa un entero mayor o igual a 0.")
            return invalido(n)
        if x.modo != CONST and C.representar(convertido, T.UINT)[1]:
            reportar(az, N.R_REPR, n, f"La cantidad a desplazar, {C.texto(convertido)}, no cabe en el tipo 'uint' (desborda).",
                     "Usa una cantidad más chica.")
            return invalido(n)
        y = Op(CONST, T.SIN_TIPO_INT, convertido, y.nodo)
    elif y.desplazado and T.sin_tipo(y.tipo):
        # 1 << (1. << s): la cantidad sin tipo se vuelve un uint
        if not pendientes_caben(az, y, T.UINT, n):
            return invalido(n)
    elif not T.es_entero(y.tipo):
        reportar(az, N.R_OP, n, f"La cantidad a desplazar tiene que ser un entero, y es de tipo '{T.mostrar(y.tipo)}'.",
                 "Usa un número entero a la derecha de << o >>.")
        return invalido(n)
    elif y.modo == CONST and y.valor < 0:
        reportar(az, N.R_OP, n, f"No se puede desplazar una cantidad negativa ({C.texto(y.valor)}).",
                 "Usa un entero mayor o igual a 0.")
        return invalido(n)
    if x.modo == CONST and T.sin_tipo(x.tipo):
        convertido, motivo = C.representar(x.valor, T.SIN_TIPO_INT)
        if motivo:
            _error_desplazar(az, n, x.tipo)
            return invalido(n)
        clase = x.tipo if x.tipo in (T.SIN_TIPO_INT, T.SIN_TIPO_RUNE) else T.SIN_TIPO_INT
        if y.modo != CONST:
            # La constante conserva su clase (1.0 << n es un float): el contexto decide si vale.
            return _desplazado(n, x.tipo, x)
        if y.modo == CONST:
            try:
                return Op(CONST, clase, C.binaria(n.dato, convertido, y.valor, True), n)
            except C.ErrorConstante as e:
                reportar(az, N.R_OP, n, f"Desplazamiento inválido: {e}.", "Usa una cantidad más chica.")
                return invalido(n)
        # `1 << n` con n variable: un entero sin tipo que toma el tipo del contexto (spec §Operators).
        return Op(VALOR, clase, nodo=n)
    if x.desplazado and T.sin_tipo(x.tipo):
        return _desplazado(n, x.tipo, x)
    if not T.es_entero(x.tipo):
        _error_desplazar(az, n, x.tipo)
        return invalido(n)
    if x.modo == CONST and y.modo == CONST:
        try:
            v = C.binaria(n.dato, x.valor, y.valor, True)
        except C.ErrorConstante as e:
            reportar(az, N.R_OP, n, f"Desplazamiento inválido: {e}.", "Usa una cantidad más chica.")
            return invalido(n)
        v = N.valor_constante(v, x.tipo, az, n, texto=n.dato)
        return Op(CONST, x.tipo, v, n) if v is not None else invalido(n)
    return Op(VALOR, x.tipo, nodo=n)


def _error_desplazar(az, n, t) -> None:
    """Solo se desplazan enteros."""
    reportar(az, N.R_OP, n, f"Operación '{n.dato}' inválida sobre un valor de tipo '{T.mostrar(t)}'.",
             f"El operador '{n.dato}' solo se aplica a números enteros.")


def _unaria(az: N.Analizador, n: Nodo, pista) -> Op:
    """+x, -x, !x, ^x, &x, *x y <-ch."""
    op = n.dato
    if op == "&":
        return _direccion(az, n, pista)
    if op == "*":
        x = evaluar(az, n.hijos[0])
        if x.modo == TIPO:
            if T.invalido(instanciado(az, x.tipo, n)):
                return invalido(n)
            return Op(TIPO, T.Puntero(N._elemento_usable(az, x.tipo, n)), nodo=n)
        x = valor(az, n.hijos[0]) if x.modo in (PAQUETE, INTEGRADA, COMMAOK) else x
        if x.modo == INVALIDO or not exigir_valor(az, x, N.R_OP, nodo=n):
            return invalido(n)
        if x.tipo is T.SIN_TIPO_NIL:
            reportar(az, N.R_OP, n, "No se puede desreferenciar nil.", "Usa un puntero que apunte a algo.")
            return invalido(n)
        sub = T.nucleo(x.tipo)
        if not isinstance(sub, T.Puntero):
            reportar(az, N.R_OP, n, f"'*' solo se aplica a punteros, y '{texto_expr(n.hijos[0])}' es de tipo "
                                    f"'{T.mostrar(x.tipo)}'.",
                     "Para obtener un puntero usa &x; '*p' lee el valor al que apunta p.")
            return invalido(n)
        return Op(VARIABLE, sub.base, nodo=n)
    x = valor(az, n.hijos[0], pista)
    if x.modo == INVALIDO or not exigir_valor(az, x, N.R_OP, nodo=n):
        return invalido(n)
    if op == "<-":
        return recibir(az, n, x)
    if op == "!":
        if not T.es_bool(x.tipo):
            reportar(az, N.R_OP, n, f"El operador '!' solo se aplica a valores 'bool', y se recibió '{T.mostrar(x.tipo)}'.",
                     "Para negar una condición usa una comparación: !(x > 0) o x == 0.")
            return invalido(n)
    elif op in ("-", "+"):
        if not T.es_numerico(x.tipo):
            reportar(az, N.R_OP, n, f"El operador '{op}' solo se aplica a números, y se recibió '{T.mostrar(x.tipo)}'.",
                     "Usa un valor numérico (int, float64...).")
            return invalido(n)
    elif op == "^":
        if not T.es_entero(x.tipo):
            reportar(az, N.R_OP, n, f"El operador '^' solo se aplica a enteros, y se recibió '{T.mostrar(x.tipo)}'.",
                     "Usa un valor entero.")
            return invalido(n)
    if x.modo == CONST:
        v = C.unaria(op, x.valor, x.tipo)
        if not T.sin_tipo(x.tipo):
            v = N.valor_constante(v, x.tipo, az, n, texto=op)
            if v is None:
                return invalido(n)
        return Op(CONST, x.tipo, v, n)
    if x.desplazado and T.sin_tipo(x.tipo):
        return _desplazado(n, x.tipo, x)
    return Op(VALOR, x.tipo, nodo=n)


def _direccion(az: N.Analizador, n: Nodo, pista) -> Op:
    """&x: x tiene que ser direccionable (variable, campo, elemento) o un literal compuesto."""
    destino = n.hijos[0]
    while destino.tipo == "ParenExpr" and destino.hijos:
        destino = destino.hijos[0]
    base_pista = pista.subyacente().base if pista is not None and isinstance(pista.subyacente(), T.Puntero) else None
    x = evaluar(az, destino, base_pista)
    if x.modo == INVALIDO:
        return invalido(n)
    if destino.tipo in ("CompositeLit", "ArrayLit", "MapLit") and x.modo == VALOR:
        return Op(VALOR, T.Puntero(x.tipo), nodo=n)
    if x.modo != VARIABLE:
        reportar(az, N.R_OP, n, f"No se puede tomar la dirección de '{texto_expr(destino)}' con '&'.",
                 "'&' solo se aplica a variables, campos, elementos de arreglos o slices y literales "
                 "compuestos; guarda primero el valor en una variable.")
        return invalido(n)
    return Op(VALOR, T.Puntero(x.tipo), nodo=n)


def recibir(az: N.Analizador, n: Nodo, x: Op) -> Op:
    """<-ch: ch es un canal que puede recibir; da el elemento (y admite v, ok)."""
    canal = T.nucleo(x.tipo)
    if not isinstance(canal, T.Canal):
        reportar(az, N.R_CANAL, n, f"'<-' recibe de un canal, y '{texto_expr(n.hijos[0])}' es de tipo '{T.mostrar(x.tipo)}'.",
                 "Recibe de un canal: v := <-ch, con ch := make(chan int).")
        return invalido(n)
    if canal.direccion == T.Canal.ENVIO:
        reportar(az, N.R_CANAL, n, f"No se puede recibir de '{texto_expr(n.hijos[0])}': es un canal solo para enviar ({canal}).",
                 "Recibe de un canal 'chan T' o '<-chan T'.")
        return invalido(n)
    return Op(COMMAOK, canal.elem, nodo=n)


# ---------------------------------------------------------------------------
# Selectores (spec §Selectors, §Method expressions)
# ---------------------------------------------------------------------------

def _partes_selector(n: Nodo) -> tuple[Nodo, str]:
    """(base, nombre) de `x.f`; la base puede venir en `dato` (Ident) o como hijo."""
    if n.hijos:
        return n.hijos[0], n.dato[1:]
    base, nombre = n.dato.rsplit(".", 1)
    return Nodo("Ident", base, n.linea), nombre


def _selector(az: N.Analizador, n: Nodo, pista) -> Op:
    """x.f: miembro de un paquete, campo o método de un valor, o expresión de método T.M."""
    base_nodo, nombre = _partes_selector(n)
    base = evaluar(az, base_nodo)
    return seleccionar(az, n, base, base_nodo, nombre)


def seleccionar(az: N.Analizador, n: Nodo, base: Op, base_nodo: Nodo, nombre: str) -> Op:
    """Revisa el selector `.nombre` sobre el operando `base`."""
    if base.modo == INVALIDO:
        return invalido(n)
    if base.modo == PAQUETE:
        obj = miembro_paquete(az, base.objeto, nombre, n)
        return _op_de_objeto(az, obj, n) if obj is not None else invalido(n)
    if base.modo == INTEGRADA:
        return valor(az, base_nodo)
    if base.modo == TIPO:
        return _expresion_metodo(az, n, base.tipo, nombre)
    if not exigir_valor(az, base, N.R_SEL, nodo=n):
        return invalido(n)
    t = base.tipo
    if T.invalido(t):
        return invalido(n)
    if base.tipo is T.SIN_TIPO_NIL:
        reportar(az, N.R_SEL, n, f"nil no tiene campos ni métodos ('{nombre}').", "Usa un valor de verdad.")
        return invalido(n)
    if isinstance(t.subyacente(), T.Puntero) and isinstance(t.subyacente().base.subyacente(), T.Puntero):
        reportar(az, N.R_SEL, n, f"'{texto_expr(base_nodo)}' es un puntero a puntero ({t}): no tiene el campo '{nombre}'.",
                 "Desreferencia primero: (*p).campo.", texto=nombre)
        return invalido(n)
    m = T.buscar_miembro(t, nombre, _firma_de_metodo)
    if m is None:
        if not incompleto(t):
            _sin_miembro(az, n, t, nombre)
        return invalido(n)
    if m.ambiguo:
        reportar(az, N.R_SEL, n, f"'{nombre}' es ambiguo en '{t}': hay más de un campo o método con ese nombre "
                                 "en los tipos embebidos.",
                 "Elige uno nombrando el campo embebido: x.Embebido." + nombre, texto=nombre)
        return invalido(n)
    _revisar_exportado(az, n, t, nombre)
    if m.clase == "campo":
        modo = VARIABLE if (base.modo == VARIABLE or m.indirecto) else VALOR
        return Op(modo, m.tipo, nodo=n)
    if m.tipo is None:
        return invalido(n)
    N.referir(az, m.objeto)
    if m.receptor_puntero and not m.indirecto and base.modo != VARIABLE and not isinstance(t.subyacente(), T.Puntero):
        reportar(az, N.R_METODOS, n, f"El método '{nombre}' tiene receptor puntero y '{texto_expr(base_nodo)}' "
                                     "no es una variable: no se le puede tomar la dirección.",
                 "Guarda el valor en una variable y llama al método sobre ella, o usa &T{...}.", texto=nombre)
        return invalido(n)
    return Op(VALOR, m.tipo, nodo=n)


def incompleto(t: T.Tipo, profundidad: int = 0) -> bool:
    """True si el tipo embebe algo desconocido (de un paquete sin resumen): puede tener más miembros."""
    if profundidad > 8:
        return False
    if isinstance(t, T.Puntero):
        t = t.base
    sub = t.subyacente()
    if isinstance(sub, T.Puntero):
        sub = sub.base.subyacente()
    if isinstance(sub, T.Struct):
        return any(c.embebido and (T.invalido(c.tipo) or incompleto(c.tipo, profundidad + 1)) for c in sub.campos)
    if isinstance(sub, T.Interfaz):
        return any(T.invalido(e) or incompleto(e, profundidad + 1) for e in sub.embebidos)
    return False


def _sin_miembro(az, n, t, nombre) -> None:
    """El tipo no tiene ese campo ni método (Selectores)."""
    if isinstance(t, T.Puntero) and isinstance(t.base.subyacente(), T.Interfaz):
        reportar(az, N.R_SEL, n, f"'{T.mostrar(t)}' es un puntero a una interfaz: no tiene el método '{nombre}'.",
                 "Usa la interfaz directamente (sin *): una interfaz ya puede guardar punteros.", texto=nombre)
        return
    sub = t.subyacente()
    if isinstance(sub, T.Puntero):
        sub = sub.base.subyacente()
    if isinstance(sub, T.Struct):
        campos = ", ".join(c.nombre for c in sub.campos if c.nombre != "_")
        pista = f"Sus campos son: {campos}." if campos else "El struct no tiene campos."
        if any(c.nombre.lower() == nombre.lower() for c in sub.campos):
            pista += " Revisa las mayúsculas: Go las distingue."
    else:
        pista = "Revisa el nombre o declara el método para ese tipo."
    reportar(az, N.R_SEL, n, f"El tipo '{T.mostrar(t)}' no tiene el campo o método '{nombre}'.", pista, texto=nombre)


def _revisar_exportado(az, n, t, nombre) -> None:
    """Un campo o método no exportado de un tipo de otro paquete no se puede usar."""
    base = t.base if isinstance(t, T.Puntero) else t
    if isinstance(base, T.Nombrado) and base.paquete and not nombre[:1].isupper():
        reportar(az, N.R_PAQ, n, f"'{nombre}' no está exportado por el paquete '{base.paquete}' (empieza con minúscula).",
                 "Solo se pueden usar los nombres que empiezan con mayúscula de otro paquete.", texto=nombre)


def _expresion_metodo(az, n, t: T.Tipo, nombre: str) -> Op:
    """T.M o (*T).M: la función del método con el receptor como primer parámetro."""
    if T.invalido(instanciado(az, t.base if isinstance(t, T.Puntero) else t, n)):
        return invalido(n)
    m = T.buscar_miembro(t, nombre, _firma_de_metodo)
    if m is None or m.clase != "metodo" or m.tipo is None:
        reportar(az, N.R_SEL, n, f"El tipo '{t}' no tiene el método '{nombre}'.",
                 "Revisa el nombre del método.", texto=nombre)
        return invalido(n)
    N.referir(az, m.objeto)
    if m.receptor_puntero and not m.indirecto and not isinstance(t, T.Puntero):
        reportar(az, N.R_METODOS, n, f"El método '{nombre}' tiene receptor puntero: escribe (*{t}).{nombre}.",
                 "Usa la expresión con el puntero.", texto=nombre)
        return invalido(n)
    firma = m.tipo
    return Op(VALOR, T.Firma([T.Var("", t)] + firma.params, firma.resultados, firma.variadica, firma.tparams), nodo=n)


def miembro_paquete(az: N.Analizador, obj_paquete, nombre: str, n: Nodo):
    """Objeto `nombre` del paquete importado, o None (reporta si no existe o no está exportado)."""
    if not nombre[:1].isupper():
        reportar(az, N.R_PAQ, n, f"'{nombre}' no está exportado por el paquete '{obj_paquete.nombre}' "
                                 "(empieza con minúscula).",
                 f"De otro paquete solo se usan los nombres con mayúscula: {obj_paquete.nombre}.{nombre[:1].upper() + nombre[1:]}.",
                 texto=nombre)
        return None
    paquete = obj_paquete.paquete
    if paquete is None:
        return None
    obj = paquete.ambito.objetos.get(nombre)
    if obj is None:
        reportar(az, N.R_PAQ, n, f"El paquete '{obj_paquete.nombre}' no tiene '{nombre}'.",
                 f"Revisa el nombre en la documentación: go doc {getattr(obj_paquete, 'ruta', obj_paquete.nombre)}.",
                 texto=nombre)
        return None
    N.resolver_objeto(paquete.az, obj)
    return obj


# ---------------------------------------------------------------------------
# Índices y rebanados (spec §Index expressions, §Slice expressions)
# ---------------------------------------------------------------------------

def _partes_indice(n: Nodo) -> tuple[Nodo, list[Nodo]]:
    """(colección, índices) de un IndexExpr."""
    if n.dato:
        return Nodo("Ident", n.dato, n.linea), n.hijos
    return n.hijos[0], n.hijos[1:]


def _indice(az: N.Analizador, n: Nodo, pista) -> Op:
    """a[i], m[k] o la instanciación de un genérico (Lista[int], f[int])."""
    from . import genericos
    base_nodo, indices = _partes_indice(n)
    base = evaluar(az, base_nodo)
    if base.modo == INVALIDO:
        for i in indices:
            evaluar(az, i)
        return invalido(n)
    if base.modo == TIPO:
        return Op(TIPO, N.instanciar_tipo(az, n, base.tipo, [N.tipo_de(az, i) for i in indices]), nodo=n)
    if base.modo == VALOR and isinstance(base.tipo, T.Firma) and base.tipo.tparams:
        return genericos.instanciar_funcion(az, n, base, [N.tipo_de(az, i) for i in indices])
    base = valor(az, base_nodo) if base.modo in (PAQUETE, INTEGRADA) else base
    if base.modo == INVALIDO or not exigir_valor(az, base, N.R_IND, nodo=n):
        return invalido(n)
    if len(indices) != 1:
        reportar(az, N.R_IND, n, f"'{texto_expr(base_nodo)}' lleva un solo índice entre corchetes.",
                 "Para varias dimensiones encadena los índices: a[i][j].")
        return invalido(n)
    return indexar(az, n, base, base_nodo, indices[0])


def indexar(az: N.Analizador, n: Nodo, base: Op, base_nodo: Nodo, indice_nodo: Nodo) -> Op:
    """Tipo de `base[indice]` según la colección."""
    t = base.tipo
    sub = T.nucleo(t)
    if sub is None and isinstance(t, T.ParamTipo):
        elementos = [_elemento_indexable(x.tipo.subyacente()) for x in t.interfaz().terminos() or []]
        if elementos and all(e is not None for e in elementos) \
                and all(T.identicos(e, elementos[0]) for e in elementos):
            indice_entero(az, n, indice_nodo, None)
            subs = [x.tipo.subyacente() for x in t.interfaz().terminos()]
            # Direccionable si lo es con cada tipo: slices y punteros siempre, arreglos si x es variable.
            direccionable = all(isinstance(x, (T.Slice, T.Puntero)) or (isinstance(x, T.Arreglo) and base.modo == VARIABLE)
                                for x in subs)
            return Op(VARIABLE if direccionable else VALOR, elementos[0], nodo=n)
    if sub is None:
        reportar(az, N.R_IND, n, f"No se puede indexar un valor de tipo '{t}': sus tipos no tienen un índice común.",
                 "Restringe el parámetro de tipo a una sola clase de colección.")
        return invalido(n)
    if isinstance(sub, T.Map):
        k = valor(az, indice_nodo, sub.clave)
        if k.modo != INVALIDO and exigir_valor(az, k, N.R_IND, nodo=n):
            asignar(az, k, sub.clave, n, "clave", valor_nodo=indice_nodo)
        return Op(MAPINDEX, sub.valor, nodo=n)
    largo, elem, modo = None, None, VALOR
    if isinstance(sub, T.Basico) and sub.clase == "string":
        elem = T.BYTE
        if base.modo == CONST:
            largo = C.largo_string(base.valor)
    elif isinstance(sub, T.Arreglo):
        elem, largo = sub.elem, sub.largo
        modo = VARIABLE if base.modo == VARIABLE else VALOR
    elif isinstance(sub, T.Puntero) and isinstance(sub.base.subyacente(), T.Arreglo):
        arr = sub.base.subyacente()
        elem, largo, modo = arr.elem, arr.largo, VARIABLE
    elif isinstance(sub, T.Slice):
        elem, modo = sub.elem, VARIABLE
    else:
        evaluar(az, indice_nodo)
        reportar(az, N.R_IND, n, f"No se puede indexar '{texto_expr(base_nodo)}', que es de tipo '{T.mostrar(t)}'.",
                 "Solo se indexan arreglos, slices, strings y maps.", texto=texto_expr(base_nodo))
        return invalido(n)
    indice_entero(az, n, indice_nodo, largo)
    # Aun con un string constante, s[i] es un byte no constante (spec §Index expressions).
    return Op(modo, elem, nodo=n)


def _elemento_indexable(sub: T.Tipo) -> T.Tipo | None:
    """Tipo del elemento de un string, arreglo, puntero a arreglo o slice; None si no se indexa así."""
    if isinstance(sub, T.Basico) and sub.clase == "string":
        return T.BYTE
    if isinstance(sub, T.Puntero) and isinstance(sub.base.subyacente(), T.Arreglo):
        return sub.base.subyacente().elem
    if isinstance(sub, (T.Arreglo, T.Slice)):
        return sub.elem
    return None


def indice_entero(az: N.Analizador, n: Nodo, indice_nodo: Nodo, largo: int | None, maximo_incluido: bool = False):
    """Revisa que un índice sea entero, no negativo y, si es constante, menor que `largo`.

    Devuelve el valor constante del índice, -1 si no es constante o None si es inválido.
    """
    i = valor(az, indice_nodo)
    if i.modo == INVALIDO or not exigir_valor(az, i, N.R_IND, nodo=n):
        return None
    if i.modo == CONST and T.sin_tipo(i.tipo):
        v, motivo = C.representar(i.valor, T.INT)
        if motivo:
            reportar(az, N.R_IND, n, f"El índice tiene que ser un entero, y es {C.texto(i.valor)}.",
                     "Usa un entero: a[0], a[i].", texto=texto_expr(indice_nodo))
            return None
        i = Op(CONST, T.INT, v, i.nodo)
    elif i.desplazado and T.sin_tipo(i.tipo):
        # a[1. << s]: en un índice el desplazamiento sin tipo es un int
        return -1 if pendientes_caben(az, i, T.INT, n) else None
    elif not T.es_entero(i.tipo):
        reportar(az, N.R_IND, n, f"El índice tiene que ser un entero, y es de tipo '{T.mostrar(i.tipo)}'.",
                 "Usa un entero como índice; para buscar por otra clave usa un map.", texto=texto_expr(indice_nodo))
        return None
    if i.modo == CONST:
        if i.valor < 0:
            reportar(az, N.R_IND, n, f"El índice {i.valor} es negativo.", "Los índices empiezan en 0.",
                     texto=texto_expr(indice_nodo))
            return None
        if largo is not None and (i.valor > largo if maximo_incluido else i.valor >= largo):
            reportar(az, N.R_IND, n, f"El índice {i.valor} está fuera de rango: la longitud es {largo}.",
                     f"Usa un índice entre 0 y {largo - 1}." if largo else "La colección está vacía.",
                     texto=texto_expr(indice_nodo))
            return None
        return int(i.valor)
    return -1


def _es_bytes_o_string(sub: T.Tipo) -> bool:
    """string o []byte."""
    from .integradas import _bytes_o_string
    return _bytes_o_string(sub)


def _rebanado(az: N.Analizador, n: Nodo, pista) -> Op:
    """a[lo:hi] y a[lo:hi:max] sobre strings, arreglos, punteros a arreglo y slices."""
    base_nodo, partes = n.hijos[0], n.hijos[1:]
    base = valor(az, base_nodo)
    if base.modo == INVALIDO or not exigir_valor(az, base, N.R_IND, nodo=n):
        for p in partes:
            if p.tipo != "Empty":
                evaluar(az, p)
        return invalido(n)
    sub = T.nucleo(base.tipo)
    largo, resultado = None, None
    if isinstance(sub, T.Basico) and sub.clase == "string":
        if len(partes) == 3:
            reportar(az, N.R_IND, n, "Un string no admite el rebanado de 3 índices (s[a:b:c]).",
                     "Usa s[a:b].")
            return invalido(n)
        resultado = T.STRING if base.tipo is T.SIN_TIPO_STRING else base.tipo
        if base.modo == CONST:
            largo = C.largo_string(base.valor)
    elif sub is None and T.todos_cumplen(base.tipo, _es_bytes_o_string) and len(partes) == 2:
        resultado = base.tipo  # un parámetro ~[]byte | ~string se rebana como un string
    elif isinstance(sub, T.Arreglo):
        if base.modo != VARIABLE:
            reportar(az, N.R_IND, n, f"No se puede rebanar '{texto_expr(base_nodo)}': un arreglo tiene que ser "
                                     "una variable para rebanarlo.",
                     "Guarda el arreglo en una variable primero.")
            return invalido(n)
        largo, resultado = sub.largo, T.Slice(sub.elem)
    elif isinstance(sub, T.Puntero) and isinstance(sub.base.subyacente(), T.Arreglo):
        arr = sub.base.subyacente()
        largo, resultado = arr.largo, T.Slice(arr.elem)
    elif isinstance(sub, T.Slice):
        resultado = base.tipo
    else:
        reportar(az, N.R_IND, n, f"No se puede rebanar un valor de tipo '{T.mostrar(base.tipo)}'.",
                 "Solo se rebanan strings, arreglos y slices.")
        return invalido(n)
    valores = []
    for p in partes:
        if p.tipo == "Empty":
            valores.append(None)
            continue
        valores.append(indice_entero(az, n, p, largo, maximo_incluido=True))
    constantes = [v for v in valores if isinstance(v, int) and v >= 0]
    if constantes != sorted(constantes):
        reportar(az, N.R_IND, n, "Los índices del rebanado están invertidos: tiene que cumplirse lo <= hi <= max.",
                 "Ordena los índices de menor a mayor.")
        return invalido(n)
    return Op(VALOR, resultado, nodo=n)


# ---------------------------------------------------------------------------
# Aserciones de tipo (spec §Type assertions)
# ---------------------------------------------------------------------------

def _asercion(az: N.Analizador, n: Nodo, pista) -> Op:
    """x.(T): x es una interfaz y T la implementa (o es otra interfaz)."""
    x = valor(az, n.hijos[0])
    if len(n.hijos) < 2:
        return invalido(n)
    t = N.tipo_usable(az, N.tipo_de(az, n.hijos[1]), n)
    if x.modo == INVALIDO or T.invalido(t):
        return invalido(n)
    if not revisar_asercion(az, n, x, t):
        return invalido(n)
    return Op(COMMAOK, t, nodo=n)


def revisar_asercion(az: N.Analizador, n: Nodo, x: Op, t: T.Tipo, en_switch: bool = False) -> bool:
    """x.(T) solo sobre interfaces, y T tiene que poder estar en ella."""
    if not T.es_interfaz(x.tipo):
        reportar(az, N.R_INTERF, n, f"'{texto_expr(x.nodo)}' no es una interfaz (es '{T.mostrar(x.tipo)}'): "
                                    "la aserción de tipo solo se aplica a interfaces.",
                 "Si ya conoces el tipo, no hace falta la aserción; para convertir usa T(x).")
        return False
    if T.es_interfaz(t) or T.contiene_param(t):
        return True
    falta = T.falta_para_implementar(t, x.tipo.subyacente(), _firma_de_metodo)
    if falta is not None:
        reportar(az, N.R_INTERF, n, f"Aserción imposible: '{t}' no implementa '{x.tipo}' ({falta}), así que "
                                    f"'{texto_expr(x.nodo)}' nunca puede contener un '{t}'.",
                 "Revisa el tipo de la aserción o agrégale los métodos que faltan.")
        return False
    return True


# ---------------------------------------------------------------------------
# Llamadas y conversiones (spec §Calls, §Conversions)
# ---------------------------------------------------------------------------

def _partes_llamada(n: Nodo) -> tuple[Nodo, list[Nodo]]:
    """(función llamada, argumentos) de un CallExpr."""
    if n.dato:
        if "." in n.dato:
            return Nodo("SelectorExpr", n.dato, n.linea), n.hijos
        return Nodo("Ident", n.dato, n.linea), n.hijos
    return n.hijos[0].hijos[0], n.hijos[1:]


def _llamada(az: N.Analizador, n: Nodo, pista) -> Op:
    """f(args): conversión, función integrada, función o método."""
    from . import genericos, integradas
    fun_nodo, args = _partes_llamada(n)
    f = evaluar(az, fun_nodo)
    nombre = texto_expr(fun_nodo)
    if f.modo == TIPO:
        n.efecto = "conversión"
        return conversion(az, n, f.tipo, args, nombre)
    if f.modo == INTEGRADA:
        resultado = integradas.llamar(az, n, f.objeto.nombre, args, pista)
        n.efecto = "constante" if resultado.modo == CONST else "llamada"
        return resultado
    if f.modo == PAQUETE:
        f = valor(az, fun_nodo)
    if f.modo == INVALIDO or T.invalido(f.tipo):
        _visitar_argumentos(az, args)
        return invalido(n)
    if f.modo == NOVALOR or isinstance(f.tipo, T.Tupla):
        exigir_valor(az, f, N.R_LLAM, nodo=n)
        _visitar_argumentos(az, args)
        return invalido(n)
    firma = T.nucleo(f.tipo)
    if not isinstance(firma, T.Firma):
        reportar(az, N.R_LLAM, n, f"'{nombre}' no es una función: es de tipo '{T.mostrar(f.tipo)}'.",
                 "Solo se llaman funciones y métodos; quita los paréntesis si querías el valor.",
                 texto=nombre.split("(")[0])
        _visitar_argumentos(az, args)
        return invalido(n)
    if firma.tparams:
        firma = genericos.inferir(az, n, firma, args, nombre, f.targs)
        if firma is None:
            return invalido(n)
    else:
        argumentos(az, n, firma, args, nombre)
    if not firma.resultados:
        return Op(NOVALOR, nodo=n)
    if len(firma.resultados) == 1:
        return Op(VALOR, firma.resultados[0].tipo, nodo=n)
    return Op(VALOR, T.Tupla([r.tipo for r in firma.resultados]), nodo=n)


def _visitar_argumentos(az: N.Analizador, args: list[Nodo]) -> None:
    """Revisa los argumentos de una llamada que no se pudo resolver (para contar usos y errores)."""
    for a in args:
        evaluar(az, a.hijos[0] if a.tipo == "Ellipsis" else a)


def ops_argumentos(az: N.Analizador, args: list[Nodo], firma: T.Firma | None = None,
                   solo_funciones: bool = False) -> tuple[list[Op], bool]:
    """Operandos de los argumentos; un único argumento de varios valores se expande (f(g())).

    Cada uno se evalúa sabiendo el tipo de su parámetro; con `solo_funciones`,
    solo si es de función (al inferir, los demás tipos aún no se conocen).
    Devuelve (operandos, si el último lleva '...').
    """
    puntos = bool(args) and args[-1].tipo == "Ellipsis"
    nodos = [a.hijos[0] if a.tipo == "Ellipsis" else a for a in args]
    if len(nodos) == 1 and not puntos:
        pista = firma.params[0].tipo if firma and firma.params else None
        if firma and firma.variadica and len(firma.params) == 1 and isinstance(pista, T.Slice):
            pista = pista.elem
        if solo_funciones and pista is not None and not isinstance(pista.subyacente(), T.Firma):
            pista = None
        op = evaluar(az, nodos[0], pista)
        if op.modo != INVALIDO and isinstance(op.tipo, T.Tupla):
            return [Op(VALOR, t, nodo=nodos[0]) for t in op.tipo.tipos], False
        if op.modo == COMMAOK:
            op.modo = VALOR
        if op.modo in (TIPO, PAQUETE, INTEGRADA):
            op = valor(az, nodos[0])
        return [como_valor(az, op, nodos[0], pista) if solo_funciones else op], False
    ops = []
    for i, a in enumerate(nodos):
        pista = None
        if firma is not None and firma.params:
            pista = firma.params[min(i, len(firma.params) - 1)].tipo
            if firma.variadica and i >= len(firma.params) - 1 and isinstance(pista, T.Slice) and not puntos:
                pista = pista.elem
            if solo_funciones and not isinstance(pista.subyacente(), T.Firma):
                pista = None
        ops.append(valor(az, a, pista))
    return ops, puntos


def argumentos(az: N.Analizador, n: Nodo, firma: T.Firma, args: list[Nodo], nombre: str,
               ops: list[Op] | None = None, puntos: bool | None = None) -> None:
    """Regla Llamadas a funciones: cantidad y tipo de los argumentos contra los parámetros."""
    if ops is None:
        ops, puntos = ops_argumentos(az, args, firma)
    if any(o.modo == INVALIDO for o in ops):
        return
    for o in ops:
        if not exigir_valor(az, o, N.R_LLAM, nodo=n):
            return
    params = firma.params
    if puntos:
        if not firma.variadica:
            reportar(az, N.R_LLAM, n, f"'{nombre}' no es variádica: no se le puede pasar '{texto_expr(args[-1].hijos[0])}...'.",
                     "Quita los '...' o declara el último parámetro como ...T.", texto=nombre.split("(")[0])
            return
        if len(ops) != len(params):
            _cantidad(az, n, firma, len(ops), nombre)
            return
        for i, (o, p) in enumerate(zip(ops, params), 1):
            asignar(az, o, p.tipo, n, "argumento", nombre, o.nodo, i)
        return
    if firma.variadica:
        fijos = params[:-1]
        if len(ops) < len(fijos):
            _cantidad(az, n, firma, len(ops), nombre)
            return
        elem = params[-1].tipo.elem if isinstance(params[-1].tipo, T.Slice) else T.INVALIDO
        for i, o in enumerate(ops, 1):
            destino = fijos[i - 1].tipo if i <= len(fijos) else elem
            asignar(az, o, destino, n, "argumento", nombre, o.nodo, i)
        return
    if len(ops) != len(params):
        _cantidad(az, n, firma, len(ops), nombre)
        return
    for i, (o, p) in enumerate(zip(ops, params), 1):
        asignar(az, o, p.tipo, n, "argumento", nombre, o.nodo, i)


def _cantidad(az, n, firma: T.Firma, recibidos: int, nombre: str) -> None:
    """Cantidad de argumentos distinta de la de parámetros."""
    esperados = len(firma.params)
    lista = firma.texto_params()[1:-1] or "sin parámetros"
    cuantos = f"al menos {esperados - 1}" if firma.variadica else str(esperados)
    reportar(az, N.R_LLAM, n, f"La función '{nombre}' espera {cuantos} argumento(s) ({lista}), "
                              f"pero recibió {recibidos}.",
             f"Pasa exactamente un valor por cada parámetro de '{nombre}'.", texto=nombre.split("(")[0])


def conversion(az: N.Analizador, n: Nodo, t: T.Tipo, args: list[Nodo], nombre: str) -> Op:
    """T(x): conversión explícita (spec §Conversions)."""
    if T.invalido(t):
        _visitar_argumentos(az, args)
        return invalido(n)
    if len(args) != 1 or args[0].tipo == "Ellipsis":
        _visitar_argumentos(az, args)
        reportar(az, N.R_CONV, n, f"La conversión a '{t}' recibe exactamente un valor, y tiene {len(args)}.",
                 f"Escribe {nombre}(x) con un solo valor.", texto=nombre)
        return invalido(n)
    x = valor(az, args[0], t)
    if x.modo == INVALIDO or not exigir_valor(az, x, N.R_CONV, nodo=n):
        return invalido(n)
    return convertir(az, n, x, t)


def instanciado(az: N.Analizador, t: T.Tipo, n: Nodo) -> T.Tipo:
    """Exige que un tipo genérico lleve sus argumentos (`Lista[int]`, no `Lista`)."""
    if isinstance(t, T.Nombrado) and t.tparams and not t.targs:
        reportar(az, N.R_GEN, n, f"El tipo genérico '{t}' necesita sus argumentos de tipo.",
                 f"Escribe los tipos entre corchetes: {t}[int].", texto=str(t))
        return T.INVALIDO
    return t


def convertir(az: N.Analizador, n: Nodo, x: Op, t: T.Tipo) -> Op:
    """Revisa y aplica la conversión de `x` al tipo `t`."""
    if T.invalido(N.tipo_usable(az, instanciado(az, t, n), n)):
        return invalido(n)
    ts = t.subyacente()
    if isinstance(t, T.ParamTipo) and x.modo == CONST and T.es_numerico(x.tipo) and T.es_numerico(t):
        # La constante tiene que caber en cada tipo del conjunto (spec §Conversions).
        for termino in t.interfaz().terminos():
            if C.representar(x.valor, termino.tipo.subyacente())[1] == "desborda":
                reportar(az, N.R_REPR, n, f"La constante {C.texto(x.valor)} no cabe en '{termino.tipo}', uno de los tipos "
                                          f"de '{t}' (desborda).", "Usa un valor que quepa en todos.")
                return invalido(n)
    if x.desplazado and x.modo != CONST and T.sin_tipo(x.tipo) \
            and not T.es_entero(T.por_defecto(x.tipo) if T.es_interfaz(t) else t):
        _error_desplazamiento_contexto(az, n, x, t)  # float32(1 << s): la constante sería float32
        return invalido(n)
    if x.desplazado and T.sin_tipo(x.tipo) \
            and not pendientes_caben(az, x, T.por_defecto(x.tipo) if T.es_interfaz(t) else t, n):
        return invalido(n)
    if x.modo == CONST and isinstance(ts, T.Basico) and not isinstance(t, T.ParamTipo):
        if T.es_entero(x.tipo) and ts.clase == "string":
            return Op(CONST, t, C.runa_a_string(int(x.valor)), n)
        if x.tipo.subyacente().clase != "string" and ts.clase != "string" and ts.clase != "bool" \
                and x.tipo.subyacente().clase != "bool":
            v, motivo = C.representar(x.valor, ts)
            if motivo == "trunca" and ts.clase == "int" and not T.sin_tipo(x.tipo):
                motivo = None
            if motivo == "trunca":
                reportar(az, N.R_CONV, n, f"La constante {C.texto(x.valor)} no es entera: no se convierte a '{t}' "
                                          "sin perder los decimales.",
                         "Una constante se convierte solo si cabe exacta; usa una variable para truncar.")
                return invalido(n)
            if motivo == "desborda":
                reportar(az, N.R_REPR, n, f"La constante {C.texto(x.valor)} no cabe en el tipo '{t}' (desborda).",
                         N._rango_sugerencia(ts))
                return invalido(n)
            if motivo is None:
                return Op(CONST, t, v, n)
        if T.identicos(x.tipo.subyacente() if not T.sin_tipo(x.tipo) else T.por_defecto(x.tipo).subyacente(), ts) \
                or (x.tipo.subyacente().clase == ts.clase and ts.clase in ("string", "bool")):
            return Op(CONST, t, x.valor, n)
    if convertible(az, x, t):
        return Op(VALOR, t, nodo=n)
    reportar(az, N.R_CONV, n, f"No se puede convertir un valor de tipo '{T.mostrar(x.tipo)}' al tipo '{t}'.",
             "Las conversiones van entre números, entre string y []byte o []rune, de un entero a "
             "string, y entre tipos con el mismo tipo subyacente.")
    return invalido(n)


def convertible(az: N.Analizador, x: Op, t: T.Tipo) -> bool:
    """¿Se puede convertir x a t? (spec §Conversions)."""
    if asignable(az, x, t)[1] is None:
        return True
    v = T.por_defecto(x.tipo)
    vs, ts = v.subyacente(), t.subyacente()
    if isinstance(v, T.ParamTipo) or isinstance(t, T.ParamTipo):
        fuente = T.terminos_de(v) or []
        destino = T.terminos_de(t) or []
        return bool(fuente) and bool(destino) and all(
            convertible(az, Op(VALOR, a.tipo), b.tipo) for a in fuente for b in destino)
    if _ignorando_tags(vs, ts):
        return True
    if isinstance(vs, T.Puntero) and isinstance(ts, T.Puntero) \
            and _ignorando_tags(vs.base.subyacente(), ts.base.subyacente()):
        return True
    if T.es_numerico(v) and T.es_numerico(t):
        return (T.es_clase(v, "complex")) == (T.es_clase(t, "complex"))
    if T.es_string(t):
        if T.es_entero(v):
            return True
        if isinstance(vs, T.Slice) and isinstance(vs.elem.subyacente(), T.Basico) \
                and vs.elem.subyacente().canon in ("uint8", "int32"):
            return True
    if T.es_string(v) and isinstance(ts, T.Slice) and isinstance(ts.elem.subyacente(), T.Basico) \
            and ts.elem.subyacente().canon in ("uint8", "int32"):
        return True
    if isinstance(vs, T.Slice) and isinstance(ts, (T.Arreglo,)) and T.identicos(vs.elem, ts.elem):
        return True
    if isinstance(vs, T.Slice) and isinstance(ts, T.Puntero) and isinstance(ts.base.subyacente(), T.Arreglo) \
            and T.identicos(vs.elem, ts.base.subyacente().elem):
        return True
    return False


def _ignorando_tags(a: T.Tipo, b: T.Tipo) -> bool:
    """Subyacentes idénticos sin contar los tags de los structs."""
    return T.identicos(T.sin_tags(a), T.sin_tags(b))


# ---------------------------------------------------------------------------
# Literales compuestos (spec §Composite literals)
# ---------------------------------------------------------------------------

def _literal_compuesto(az: N.Analizador, n: Nodo, pista) -> Op:
    """T{...}: struct, arreglo, slice o map, con los elementos revisados contra su tipo."""
    t = _tipo_literal(az, n, pista)
    if t is None:
        return invalido(n)
    elementos = _elementos(n)
    if T.invalido(t):
        _visitar_elementos(az, elementos)
        return invalido(n)
    puntero = False
    base = t
    # Un elemento sin tipo en un literal de punteros es &T{...}: []*Punto{{1, 2}}.
    nucleo_t = T.nucleo(t)
    if n.tipo == "CompositeLit" and not n.dato and getattr(n, "base", None) is None \
            and getattr(n, "tipo_lit", None) is None and isinstance(nucleo_t, T.Puntero):
        base, puntero = nucleo_t.base, True
    sub = T.nucleo(base)
    if isinstance(sub, T.Struct):
        _literal_struct(az, n, base, sub, elementos)
    elif isinstance(sub, T.Arreglo):
        largo = _literal_secuencia(az, n, sub.elem, elementos, sub.largo)
        if n.tipo == "ArrayLit" and getattr(n, "tipo_lit", 0) is None:
            base = T.Arreglo(largo, sub.elem)
    elif isinstance(sub, T.Slice):
        _literal_secuencia(az, n, sub.elem, elementos, None)
    elif isinstance(sub, T.Map):
        _literal_map(az, n, sub, elementos)
    elif sub is T.INVALIDO:
        _visitar_elementos(az, elementos)  # un tipo recursivo inválido: ya se reportó
        return invalido(n)
    else:
        reportar(az, N.R_LIT, n, f"No se puede escribir un literal {{...}} del tipo '{base}'.",
                 "Los literales compuestos son de structs, arreglos, slices y maps.")
        _visitar_elementos(az, elementos)
        return invalido(n)
    return Op(VALOR, T.Puntero(base) if puntero else base, nodo=n)


def _visitar_elementos(az: N.Analizador, elementos: list[Nodo]) -> None:
    """Revisa los elementos de un literal de tipo desconocido; los literales internos sin tipo no se reportan."""
    for e in elementos:
        evaluar(az, e.hijos[1] if e.tipo == "KeyValue" else e, T.INVALIDO)


def _elementos(n: Nodo) -> list[Nodo]:
    """Los elementos de un literal según su forma en el árbol."""
    if n.tipo == "MapLit":
        return n.hijos[2:]
    if n.tipo == "ArrayLit":
        return n.hijos[1:]
    return n.hijos


def _tipo_literal(az: N.Analizador, n: Nodo, pista) -> T.Tipo | None:
    """Tipo de un literal: el escrito, o el de afuera si se omitió (`[][]int{{1}}`)."""
    if n.tipo == "MapLit":
        return N.tipo_de(az, Nodo("MapType", "map", n.linea, n.hijos[:2]))
    if n.tipo == "ArrayLit" and getattr(n, "tipo_lit", 0) is None:
        return T.Arreglo(None, N.tipo_de(az, n.hijos[0]))
    tipo_lit = getattr(n, "tipo_lit", None)
    if tipo_lit is not None:
        return N.tipo_de(az, tipo_lit)
    base = getattr(n, "base", None)
    if base is not None:
        op = evaluar(az, base)
        if op.modo == TIPO:
            return op.tipo
        if op.modo != INVALIDO:
            reportar(az, N.R_LIT, n, f"'{texto_expr(base)}' no es un tipo: antes de '{{' va el tipo del literal.",
                     "Escribe el tipo: Persona{...}, []int{...}.", texto=texto_expr(base))
        return T.INVALIDO
    if pista is None or T.invalido(pista):
        if pista is None:
            reportar(az, N.R_LIT, n, "Falta el tipo del literal {...}.",
                     "Solo dentro de otro literal se puede omitir el tipo: [][]int{{1}, {2}}.", texto="{")
        return T.INVALIDO
    return pista


def _literal_struct(az, n, t, sub: T.Struct, elementos: list[Nodo]) -> None:
    """Campos de un literal de struct: todos con nombre o todos en orden."""
    con_clave = [e for e in elementos if e.tipo == "KeyValue"]
    if con_clave and len(con_clave) != len(elementos):
        reportar(az, N.R_LIT, n, f"En el literal de '{t}' se mezclan campos con nombre y sin nombre.",
                 "Escribe todos los campos con nombre (Campo: valor) o todos en orden.")
        return
    externo = isinstance(t, T.Nombrado) and bool(t.paquete)
    if con_clave:
        vistos, promovidos = set(), []
        for e in con_clave:
            clave, v = e.hijos
            if clave.tipo != "Ident":
                reportar(az, N.R_LIT, e, f"En un literal de struct la clave es el nombre de un campo, no '{texto_expr(clave)}'.",
                         "Escribe Campo: valor.")
                evaluar(az, v)
                continue
            campo = next((c for c in sub.campos if c.nombre == clave.dato), None)
            if campo is None:
                # Desde Go 1.27 un literal puede nombrar campos promovidos de un struct embebido.
                m = T.buscar_miembro(base_literal(t), clave.dato, _firma_de_metodo)
                if m is not None and m.clase == "campo" and not m.ambiguo and not m.indirecto:
                    campo = m.objeto
                    promovidos.append((e, clave.dato, sub.campos[m.ruta[0]].nombre))
            if campo is None and incompleto(t):
                evaluar(az, v)
                continue
            if campo is None:
                evaluar(az, v)
                reportar(az, N.R_LIT, e, f"El struct '{t}' no tiene el campo '{clave.dato}'.",
                         "Sus campos son: " + (", ".join(c.nombre for c in sub.campos if c.nombre != "_") or "ninguno") + ".",
                         texto=clave.dato)
                continue
            if externo and not campo.nombre[:1].isupper():
                reportar(az, N.R_PAQ, e, f"El campo '{campo.nombre}' de '{t}' no está exportado.",
                         "De otro paquete solo se usan los campos con mayúscula.", texto=clave.dato)
            if clave.dato in vistos:
                reportar(az, N.R_LIT, e, f"El campo '{clave.dato}' aparece dos veces en el literal.",
                         "Escribe cada campo una sola vez.", texto=clave.dato)
            vistos.add(clave.dato)
            op = valor(az, v, campo.tipo)
            if exigir_valor(az, op, N.R_ASIG, clave.dato, e):
                asignar(az, op, campo.tipo, e, "campo", clave.dato, v)
        for e, nombre, embebido in promovidos:
            if embebido in vistos:
                reportar(az, N.R_LIT, e, f"El campo promovido '{nombre}' y el struct embebido '{embebido}' que lo contiene "
                                         "no pueden ir en el mismo literal.",
                         f"Da el valor dentro de {embebido}: ..., o solo los campos promovidos.", texto=nombre)
        return
    if not elementos:
        return
    if externo and any(c.nombre == "_" or not c.nombre[:1].isupper() for c in sub.campos):
        reportar(az, N.R_PAQ, n, f"'{t}' tiene campos no exportados: su literal se escribe con nombres de campo.",
                 "Usa Campo: valor con los campos exportados.")
        return
    if len(elementos) != len(sub.campos):
        reportar(az, N.R_LIT, n, f"El literal de '{t}' tiene {len(elementos)} valor(es) para {len(sub.campos)} campo(s).",
                 "Sin nombres de campo hay que dar un valor por cada campo, en orden; o usa Campo: valor.")
        for e in elementos:
            evaluar(az, e)
        return
    for e, campo in zip(elementos, sub.campos):
        op = valor(az, e, campo.tipo)
        if exigir_valor(az, op, N.R_ASIG, campo.nombre, e):
            asignar(az, op, campo.tipo, e, "campo", campo.nombre, e)


def base_literal(t: T.Tipo) -> T.Tipo:
    """El tipo del literal sin el puntero de `&T{...}`."""
    return t.base if isinstance(t, T.Puntero) else t


def _literal_secuencia(az, n, elem: T.Tipo, elementos: list[Nodo], largo: int | None) -> int:
    """Elementos de un arreglo o slice, con índices constantes opcionales; devuelve la longitud."""
    indice, maximo, vistos = 0, 0, set()
    for e in elementos:
        v = e
        if e.tipo == "KeyValue":
            clave, v = e.hijos
            k = valor(az, clave)
            if k.modo == CONST and T.es_clase(k.tipo, "int", "float", "complex") and (T.sin_tipo(k.tipo) or T.es_entero(k.tipo)):
                convertido, motivo = C.representar(k.valor, T.INT)
                if motivo or convertido < 0:
                    reportar(az, N.R_LIT, e, f"El índice {C.texto(k.valor)} no es un entero no negativo.",
                             "Usa índices enteros desde 0.")
                else:
                    indice = convertido
            elif k.modo != INVALIDO:
                reportar(az, N.R_LIT, e, f"El índice de un elemento tiene que ser una constante entera, y es '{texto_expr(clave)}'.",
                         "Usa índices constantes: []string{0: \"a\", 5: \"f\"}.")
        if indice in vistos:
            reportar(az, N.R_LIT, e, f"El índice {indice} aparece dos veces en el literal.",
                     "Cada posición se escribe una sola vez.")
        vistos.add(indice)
        if largo is not None and indice >= largo:
            reportar(az, N.R_LIT, e, f"El literal tiene más elementos que la longitud del arreglo ({largo}).",
                     f"Quita elementos o declara el arreglo más grande: [{indice + 1}]...")
            largo = None
        op = valor(az, v, elem)
        if exigir_valor(az, op, N.R_ASIG, nodo=e):
            asignar(az, op, elem, e, "elemento", valor_nodo=v)
        indice += 1
        maximo = max(maximo, indice)
    return maximo


def _literal_map(az, n, sub: T.Map, elementos: list[Nodo]) -> None:
    """Elementos de un map: todos con clave, sin claves constantes repetidas."""
    vistas = set()
    for e in elementos:
        if e.tipo != "KeyValue":
            reportar(az, N.R_LIT, e, "En un literal de map cada elemento lleva su clave: clave: valor.",
                     'Escribe map[string]int{"a": 1}.')
            evaluar(az, e)
            continue
        clave, v = e.hijos
        k = valor(az, clave, sub.clave)
        if exigir_valor(az, k, N.R_ASIG, nodo=e):
            convertido = asignar(az, k, sub.clave, e, "clave", valor_nodo=clave)
            if convertido is not None and k.modo == CONST:
                # Con claves interface{} el tipo dinámico cuenta: int(2) e int16(2) son claves distintas.
                dinamico = str(T.por_defecto(k.tipo)) if T.es_interfaz(sub.clave) else ""
                v_clave = convertido.valor if convertido.modo == CONST else k.valor
                marca = (dinamico, type(v_clave).__name__, v_clave)
                if marca in vistas:
                    reportar(az, N.R_LIT, e, f"La clave {C.texto(v_clave)} aparece dos veces en el literal del map.",
                             "Cada clave se escribe una sola vez.", texto=texto_expr(clave))
                vistas.add(marca)
        op = valor(az, v, sub.valor)
        if exigir_valor(az, op, N.R_ASIG, nodo=e):
            asignar(az, op, sub.valor, e, "elemento", valor_nodo=v)


# ---------------------------------------------------------------------------
# Funciones literales
# ---------------------------------------------------------------------------

def _funcion_literal(az: N.Analizador, n: Nodo, pista) -> Op:
    """func(...) {...}: su cuerpo se revisa con su propia firma; ve las variables de afuera."""
    from . import declaraciones as D
    from . import sentencias as S
    firma = D.firma_funcion(az, n)
    S.cuerpo_funcion(az, n, firma, "func", literal=True)
    return Op(VALOR, firma, nodo=n)


_EXPRESIONES = {
    "Ident": _ident,
    "BasicLit": _literal,
    "ParenExpr": _paren,
    "BinaryExpr": _binaria,
    "UnaryExpr": _unaria,
    "SelectorExpr": _selector,
    "IndexExpr": _indice,
    "SliceExpr": _rebanado,
    "TypeAssertExpr": _asercion,
    "CallExpr": _llamada,
    "CompositeLit": _literal_compuesto,
    "ArrayLit": _literal_compuesto,
    "MapLit": _literal_compuesto,
    "FuncLit": _funcion_literal,
}


def es_cero(v) -> bool:
    """True si la constante numérica vale cero."""
    return C._es_cero(v) if not isinstance(v, (str, bool)) else False

