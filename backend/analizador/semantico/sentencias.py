"""Sentencias (spec §Statements): asignaciones, control de flujo, etiquetas y cuerpos de funciones."""

from __future__ import annotations

from ..modelos import Nodo
from . import constantes as C
from . import declaraciones as D
from . import expresiones as E
from . import nucleo as N
from . import tipos as T
from .nucleo import Objeto, reportar

# Integradas que pueden ir solas como sentencia (o tras go y defer): no devuelven nada útil.
_INTEGRADAS_SENTENCIA = ("clear", "close", "copy", "delete", "panic", "print", "println", "recover")


# ---------------------------------------------------------------------------
# Cuerpos de funciones
# ---------------------------------------------------------------------------

def cuerpo_declarado(az: N.Analizador, n: Nodo) -> None:
    """Revisa el cuerpo de una FuncDecl o MethodDecl ya registrada."""
    obj = getattr(n, "objeto", None)
    if obj is None:
        return
    N.resolver_objeto(az, obj)
    firma = obj.tipo
    if not isinstance(firma, T.Firma):
        firma = T.Firma([], [])
    if not any(h.tipo == "Block" for h in n.hijos):
        # Sin cuerpo es una función escrita fuera de Go, que no puede ser genérica (spec §Function declarations).
        if firma.tparams or (n.tipo == "FuncDecl" and n.dato in ("main", "init")):
            reportar(az, N.R_LLAM, n, f"A la función '{n.dato}' le falta el cuerpo.",
                     "Escribe el cuerpo entre llaves después de la firma.", texto=n.dato)
        return
    receptor = None
    if n.tipo == "MethodDecl":
        r = n.hijos[0]
        nombrado = getattr(obj, "nombrado", None)
        tipo_r = T.INVALIDO
        if nombrado is not None:
            tipo_r = T.instanciar(nombrado, list(obj.tparams_receptor)) if obj.tparams_receptor else nombrado
            if obj.receptor_puntero:
                tipo_r = T.Puntero(tipo_r)
        receptor = (r.dato, tipo_r, r)
    az.dueno = obj  # las variables y funciones que menciona, para los ciclos de inicialización
    cuerpo_funcion(az, n, firma, n.dato, receptor=receptor,
                   tparams=list(getattr(obj, "tparams_receptor", [])) + list(getattr(n, "tparams_firma", [])))
    az.dueno = None


def cuerpo_funcion(az: N.Analizador, n: Nodo, firma: T.Firma, nombre: str, literal: bool = False,
                   receptor=None, tparams=None) -> None:
    """Revisa el cuerpo de una función con sus parámetros declarados en su ámbito.

    El cuerpo comparte el ámbito con los parámetros, como en Go. Al final se
    revisa que una función con resultados termine en una sentencia terminante.
    """
    cuerpo = next((h for h in n.hijos if h.tipo == "Block"), None)
    if cuerpo is None:
        return
    guardado = (az.funcion, az.saltos, az.etiquetas)
    N.abrir(az, nombre, funcion=True)
    for p in tparams or getattr(n, "tparams_firma", []):
        az.ambito.objetos[p.nombre] = Objeto(p.nombre, "tipo", p)
    if receptor is not None and receptor[0] not in ("", "_"):
        _parametro(az, receptor[0], receptor[1], receptor[2])
    nodos_params = [p for h in n.hijos for p in (h.hijos if h.tipo == "Params" else [h]) if p.tipo == "Param"]
    for p_nodo, v in zip(nodos_params, firma.params):
        _parametro(az, v.nombre, v.tipo, p_nodo)
    nombrados = []
    resultados = next((h for h in n.hijos if h.tipo == "Results"), None)
    if resultados is not None:
        for r_nodo, v in zip(resultados.hijos, firma.resultados):
            if r_nodo.tipo == "Param" and v.nombre:
                obj = _parametro(az, v.nombre, v.tipo, r_nodo)
                if obj is not None:
                    nombrados.append(obj)
    az.funcion = N.Funcion(nombre, firma, nombrados)
    az.saltos = []
    az.etiquetas = _recolectar_etiquetas(az, cuerpo)
    lista(az, cuerpo.hijos)
    if firma.resultados and not termina(cuerpo.hijos):
        # Go lo señala en la llave que cierra la función, donde falta el return.
        cierre = Nodo("Block", "}", getattr(cuerpo, "linea_fin", n.linea))
        reportar(az, N.R_TERM, cierre, f"A la función '{nombre}' le falta un return al final: devuelve "
                                  f"{firma.texto_resultados().strip()} y puede terminar sin devolver nada.",
                 "Agrega un return con el valor al final de la función (también después de un if "
                 "sin else o de un for con condición).", texto="}")
    _revisar_gotos(az, cuerpo)
    N.cerrar(az)
    az.funcion, az.saltos, az.etiquetas = guardado


def _parametro(az: N.Analizador, nombre: str, tipo: T.Tipo, nodo: Nodo) -> Objeto | None:
    """Declara un parámetro (o el receptor, o un resultado con nombre) en el ámbito de la función."""
    if not nombre or nombre == "_" or nombre in az.ambito.objetos:
        return None
    obj = Objeto(nombre, "var", tipo, nodo.linea, nodo)
    obj.es_parametro = True
    return N.declarar(az, obj, nodo, categoria="Parámetro")


def _es_fallthrough(s: Nodo | None) -> bool:
    """fallthrough, quizá con una etiqueta delante (`L: fallthrough`)."""
    while s is not None and s.tipo == "LabeledStmt":
        s = s.hijos[0] if s.hijos else None
    return s is not None and s.tipo == "BranchStmt" and s.dato == "fallthrough"


def lista(az: N.Analizador, sentencias: list[Nodo], fallthrough_final: bool = False) -> None:
    """Revisa una lista de sentencias en el ámbito actual."""
    reales = [s for s in sentencias if s is not None and s.tipo != "Empty"]
    for s in sentencias:
        if s is None:
            continue
        if fallthrough_final and reales and s is reales[-1] and _es_fallthrough(s):
            continue
        sentencia(az, s)


def sentencia(az: N.Analizador, s: Nodo, etiqueta: str | None = None) -> None:
    """Revisa una sentencia según su clase."""
    t = s.tipo
    if t in ("VarDecl", "ConstDecl", "ValueSpec", "TypeSpec", "StructDecl", "TypeAlias"):
        D.declaracion_local(az, s)
    elif t == "Block":
        N.abrir(az, "bloque")
        lista(az, s.hijos)
        N.cerrar(az)
    elif t == "ShortVarDecl":
        corta(az, s)
    elif t == "AssignStmt":
        asignacion(az, s)
    elif t == "IncDecStmt":
        _incdec(az, s)
    elif t == "SendStmt":
        _enviar(az, s)
    elif t in ("GoStmt", "DeferStmt"):
        _go_defer(az, s)
    elif t == "ReturnStmt":
        _return(az, s)
    elif t == "BranchStmt":
        _salto(az, s)
    elif t == "LabeledStmt":
        if s.hijos and s.hijos[0] is not None:
            sentencia(az, s.hijos[0], etiqueta=s.dato)
    elif t == "IfStmt":
        _if(az, s)
    elif t == "SwitchStmt":
        _switch(az, s, etiqueta)
    elif t == "TypeSwitchStmt":
        _type_switch(az, s, etiqueta)
    elif t == "SelectStmt":
        _select(az, s, etiqueta)
    elif t == "ForStmt":
        _for(az, s, etiqueta)
    elif t in ("Empty", "Error"):
        return
    else:
        _expresion_suelta(az, s)


def _expresion_suelta(az: N.Analizador, s: Nodo) -> None:
    """Una llamada o una recepción como sentencia; su valor se descarta."""
    op = E.evaluar(az, s)
    nucleo = s
    while nucleo.tipo == "ParenExpr" and nucleo.hijos:
        nucleo = nucleo.hijos[0]
    if nucleo.tipo != "CallExpr" or op.modo == E.INVALIDO:
        return
    fun_nodo, _ = E._partes_llamada(nucleo)
    integrada = _integrada_llamada(az, fun_nodo)
    if integrada and integrada not in _INTEGRADAS_SENTENCIA:
        reportar(az, N.R_INTEG, s, f"El resultado de {integrada}(…) no se usa: llamarla sola no tiene efecto.",
                 f"Guarda el resultado: x := {integrada}(…)" + (" (append devuelve el slice nuevo: s = append(s, v))."
                                                                if integrada == "append" else "."),
                 texto=integrada)
    elif op.modo in (E.VALOR, E.CONST) and _es_conversion(az, fun_nodo):
        reportar(az, N.R_CONV, s, f"La conversión {E.texto_expr(nucleo)} no se usa.",
                 "Guarda el valor convertido en una variable.")


def _integrada_llamada(az: N.Analizador, fun_nodo: Nodo) -> str | None:
    """Nombre de la función integrada que se llama, o None."""
    while fun_nodo.tipo == "ParenExpr" and fun_nodo.hijos:
        fun_nodo = fun_nodo.hijos[0]
    if fun_nodo.tipo != "Ident":
        return None
    obj = N.buscar(az, fun_nodo.dato)
    return obj.nombre if obj is not None and obj.clase == "integrada" else None


def _es_conversion(az: N.Analizador, fun_nodo: Nodo) -> bool:
    """True si lo que se "llama" es un tipo."""
    if fun_nodo.tipo == "Ident":
        obj = N.buscar(az, fun_nodo.dato)
        return obj is not None and obj.clase == "tipo"
    return fun_nodo.tipo in ("Type", "MapType")


# ---------------------------------------------------------------------------
# Asignaciones
# ---------------------------------------------------------------------------

def _lados(s: Nodo) -> tuple[list[Nodo], list[Nodo]]:
    """(destinos, valores) de una asignación o declaración corta."""
    izq, der = s.hijos
    destinos = izq.hijos if izq.tipo in ("Lhs", "Names") else [izq]
    valores = der.hijos if der.tipo in ("Rhs", "Values") else [der]
    return destinos, valores


def destino(az: N.Analizador, d: Nodo, s: Nodo) -> E.Op | None:
    """Revisa un destino de asignación; None si es `_` (descarta cualquier valor).

    Un nombre a la izquierda de '=' no cuenta como uso (Go reporta la
    variable que solo se asigna); un campo o un elemento sí.
    """
    while d.tipo == "ParenExpr" and d.hijos:
        d = d.hijos[0]
    if d.tipo == "Ident":
        if d.dato == "_":
            return None
        obj = N.identificador(az, d.dato, d, usar=False)
        if obj is None:
            return E.invalido(d)
        if obj.clase == "const":
            _constante(az, s, obj.nombre)
            return E.invalido(d)
        if obj.clase != "var":
            reportar(az, N.R_ASIGS, s, f"No se puede asignar a '{d.dato}': no es una variable.",
                     "Solo se asigna a variables, campos, elementos y *punteros.", texto=d.dato)
            return E.invalido(d)
        return E.Op(E.VARIABLE, obj.tipo, nodo=d, objeto=obj)
    op = E.evaluar(az, d)
    if op.modo == E.INVALIDO:
        return op
    if op.modo not in (E.VARIABLE, E.MAPINDEX):
        if op.modo == E.CONST and op.objeto is not None:
            _constante(az, s, op.objeto.nombre)
        else:
            reportar(az, N.R_ASIGS, s, f"No se puede asignar a '{E.texto_expr(d)}'.",
                     _por_que_no_asignable(az, d), texto=E.texto_expr(d).split("[")[0].split("(")[0])
        return E.invalido(d)
    return op


def _por_que_no_asignable(az: N.Analizador, d: Nodo) -> str:
    """Sugerencia según por qué el destino no se puede asignar."""
    if d.tipo == "IndexExpr":
        base = E.Nodo("Ident", d.dato, d.linea) if d.dato else d.hijos[0]
        op = E.evaluar(az, base) if base.tipo == "Ident" else None
        if op is not None and T.es_string(op.tipo):
            return "Los strings no se modifican: arma uno nuevo, o conviértelo a []byte o []rune."
    if d.tipo == "SelectorExpr":
        return ("Un campo de un valor guardado en un map no se puede cambiar en su lugar: copia el valor, "
                "cámbialo y vuelve a guardarlo (o guarda punteros en el map).")
    return "Solo se asigna a variables, campos, elementos de arreglos, slices o maps, y a *punteros."


def _constante(az: N.Analizador, s: Nodo, nombre: str) -> None:
    """Regla Constantes: no se cambia el valor de una constante."""
    reportar(az, N.R_CONST, s, f"No se puede cambiar el valor de la constante '{nombre}'.",
             f"Si el valor debe cambiar, declara '{nombre}' con 'var' en vez de 'const'.", texto=nombre)


def asignacion(az: N.Analizador, s: Nodo) -> None:
    """`a, b = x, y` y `x op= v`."""
    destinos, valores = _lados(s)
    if s.dato != "=":
        _compuesta(az, s, destinos[0], valores[0])
        return
    if len(destinos) == len(valores):
        ops = [E.valor(az, v, _pista_destino(az, d)) for d, v in zip(destinos, valores)]
        for d, op, v in zip(destinos, ops, valores):
            _guardar(az, s, d, op, v)
        return
    if len(valores) == 1:
        op = E.evaluar(az, valores[0], varios=len(destinos))
        tipos = E.valores_multiples(az, op, len(destinos))
        if tipos is not None:
            for d, t in zip(destinos, tipos):
                _guardar(az, s, d, E.Op(E.VALOR, t, nodo=valores[0]), valores[0])
            return
        if op.modo != E.INVALIDO:
            _cantidad(az, s, len(destinos), op, valores[0])
        for d in destinos:
            destino(az, d, s)
        return
    for v in valores:
        E.evaluar(az, v)
    for d in destinos:
        destino(az, d, s)
    reportar(az, N.R_ASIGS, s, f"Se asignan {len(valores)} valores a {len(destinos)} destinos.",
             "Escribe la misma cantidad de valores que de variables a cada lado del '='.", texto="=")


def _pista_destino(az: N.Analizador, d: Nodo) -> T.Tipo | None:
    """Tipo de una variable destino, sin contar un uso: guía literales sin tipo y funciones genéricas."""
    while d.tipo == "ParenExpr" and d.hijos:
        d = d.hijos[0]
    if d.tipo != "Ident":
        return None
    obj = N.buscar(az, d.dato)
    return obj.tipo if obj is not None and obj.clase == "var" and obj.tipo is not None else None


def _cantidad(az, s, destinos: int, op: E.Op, v: Nodo) -> None:
    """Cantidad de valores de una sola expresión distinta de la de destinos."""
    recibidos = len(op.tipo.tipos) if isinstance(op.tipo, T.Tupla) else (0 if op.modo == E.NOVALOR else 1)
    reportar(az, N.R_ASIGS, s, f"Se asignan {destinos} variables pero '{E.texto_expr(v)}' da {recibidos} valor(es).",
             "Usa tantas variables como valores devuelve la expresión.", texto=E.texto_expr(v).split("(")[0])


def _guardar(az: N.Analizador, s: Nodo, d: Nodo, op: E.Op, v: Nodo) -> None:
    """Guarda el valor `op` en el destino `d`."""
    dest = destino(az, d, s)
    if op.modo == E.INVALIDO:
        return
    nombre = E.texto_expr(d)
    if not E.exigir_valor(az, op, N.R_ASIG, nombre, s, regla_varios=N.R_ASIGS):
        return
    if dest is None:
        E.desplazamiento_por_defecto(az, op, s)
        if op.tipo is T.SIN_TIPO_NIL:
            reportar(az, N.R_ASIG, s, "No se puede asignar nil a '_': nil no tiene tipo.",
                     "Asigna un valor con tipo, o quita la sentencia.", texto="_")
        return
    if dest.modo == E.INVALIDO:
        return
    E.asignar(az, op, dest.tipo, s, "=", nombre, v)


def _compuesta(az: N.Analizador, s: Nodo, d: Nodo, v: Nodo) -> None:
    """`x op= v` es `x = x op v`: valen las reglas del operador (cuenta como uso de x)."""
    if d.tipo == "Ident":
        obj = N.identificador(az, d.dato, d) if d.dato != "_" else None
        if d.dato == "_":
            reportar(az, N.R_VACIO, s, f"'_' no tiene valor: no se puede usar en '{s.dato}'.",
                     "Usa una variable.", texto="_")
            E.evaluar(az, v)
            return
        if obj is None:
            E.evaluar(az, v)
            return
        if obj.clase == "const":
            _constante(az, s, obj.nombre)
            E.evaluar(az, v)
            return
        x = E.Op(E.VARIABLE, obj.tipo, nodo=d, objeto=obj) if obj.clase == "var" else E.invalido(d)
        if obj.clase != "var":
            reportar(az, N.R_ASIGS, s, f"No se puede asignar a '{d.dato}': no es una variable.",
                     "Solo se asigna a variables.", texto=d.dato)
    else:
        x = destino(az, d, s)
    y = E.valor(az, v, x.tipo if x is not None and x.modo != E.INVALIDO else None)
    if x is None or x.modo == E.INVALIDO or y.modo == E.INVALIDO:
        return
    if not E.exigir_valor(az, y, N.R_OP, nodo=s):
        return
    op = s.dato[:-1]
    if op in ("<<", ">>"):
        nodo = Nodo("BinaryExpr", op, s.linea, [d, v])
        resultado = E._desplazamiento(az, nodo, E.Op(E.VALOR, x.tipo, nodo=d), y, x.tipo)
    else:
        resultado = E.operar(az, s, op, E.Op(E.VALOR, x.tipo, nodo=d), y)
    if resultado.modo != E.INVALIDO:
        E.asignar(az, resultado, x.tipo, s, "=", E.texto_expr(d), v)


def corta(az: N.Analizador, s: Nodo) -> None:
    """`a, b := x, y`: declara al menos una variable nueva; las que ya existen en el bloque se asignan."""
    destinos, valores = _lados(s)
    vistos = set()
    for d in destinos:
        if d.dato != "_" and d.dato in vistos:
            reportar(az, N.R_CORTA, s, f"'{d.dato}' aparece dos veces a la izquierda de ':='.",
                     "Cada variable se nombra una sola vez.", texto=d.dato)
        vistos.add(d.dato)
    # Los valores se revisan antes de declarar: en `x := x + 1` la x de la derecha es la de afuera.
    tipos = _tipos_de_valores(az, s, destinos, valores)
    for d in destinos:
        N.olvidar_supuesto(az, d.dato)
    nuevas = [d for d in destinos if d.dato != "_" and d.dato not in az.ambito.objetos]
    if not nuevas:
        reportar(az, N.R_CORTA, s, "No hay variables nuevas a la izquierda de ':=': todas ya existen en este bloque.",
                 "Para cambiar su valor usa '=' en vez de ':='.", texto=destinos[0].dato)
    for d, (op, v) in zip(destinos, tipos):
        if d.dato == "_":
            continue
        existente = az.ambito.objetos.get(d.dato)
        if existente is not None:
            if existente.clase != "var":
                reportar(az, N.R_ASIGS, s, f"No se puede asignar a '{d.dato}': no es una variable.",
                         "Usa otro nombre.", texto=d.dato)
            elif op is not None and op.modo != E.INVALIDO:
                E.asignar(az, op, existente.tipo, s, "=", d.dato, v)
            continue
        tipo = T.INVALIDO
        if op is not None and op.modo != E.INVALIDO:
            tipo = _tipo_nuevo(az, s, d.dato, op, v)
        N.declarar(az, Objeto(d.dato, "var", tipo, d.linea, d), d, revisar_uso=True)


def _tipos_de_valores(az, s, destinos, valores) -> list[tuple[E.Op | None, Nodo | None]]:
    """Operando (y nodo) que corresponde a cada destino de una declaración corta o un range."""
    if len(valores) == len(destinos):
        salida = []
        for v in valores:
            op = E.valor(az, v)
            salida.append((op if E.exigir_valor(az, op, N.R_ASIG, nodo=s, regla_varios=N.R_ASIGS) else None, v))
        return salida
    if len(valores) == 1:
        op = E.evaluar(az, valores[0], varios=len(destinos))
        tipos = E.valores_multiples(az, op, len(destinos))
        if tipos is not None:
            return [(E.Op(E.VALOR, t, nodo=valores[0]), valores[0]) for t in tipos]
        if op.modo != E.INVALIDO:
            _cantidad(az, s, len(destinos), op, valores[0])
        return [(None, None)] * len(destinos)
    for v in valores:
        E.evaluar(az, v)
    reportar(az, N.R_ASIGS, s, f"Se declaran {len(destinos)} variables con {len(valores)} valores.",
             "Escribe un valor por cada variable.", texto=destinos[0].dato)
    return [(None, None)] * len(destinos)


def _tipo_nuevo(az: N.Analizador, s: Nodo, nombre: str, op: E.Op, v: Nodo | None) -> T.Tipo:
    """Tipo de una variable nueva: el de su valor (el tipo por defecto si es una constante sin tipo)."""
    if not E.desplazamiento_por_defecto(az, op, s):
        return T.INVALIDO
    if op.tipo is T.SIN_TIPO_NIL:
        reportar(az, N.R_ASIG, s, f"No se puede deducir el tipo de '{nombre}' a partir de nil.",
                 f"Declara la variable con su tipo: var {nombre} []int (su valor inicial ya es nil).", texto=nombre)
        return T.INVALIDO
    defecto = T.por_defecto(op.tipo)
    if op.modo == E.CONST and T.sin_tipo(op.tipo):
        E.asignar(az, op, defecto, s, "=", nombre, v)
    return defecto


def _incdec(az: N.Analizador, s: Nodo) -> None:
    """x++ y x--: x es un número que se puede asignar (cuenta como uso)."""
    d = s.hijos[0]
    if d.tipo == "Ident":
        obj = N.identificador(az, d.dato, d) if d.dato != "_" else None
        if obj is None:
            if d.dato == "_":
                reportar(az, N.R_VACIO, s, f"'_' no tiene valor: no se le puede aplicar '{s.dato}'.",
                         "Usa una variable.", texto="_")
            return
        if obj.clase == "const":
            _constante(az, s, obj.nombre)
            return
        if obj.clase != "var":
            reportar(az, N.R_ASIGS, s, f"No se puede aplicar '{s.dato}' a '{d.dato}': no es una variable.",
                     "'++' y '--' se aplican a variables numéricas.", texto=d.dato)
            return
        x = E.Op(E.VARIABLE, obj.tipo, nodo=d)
    else:
        x = destino(az, d, s)
        if x is None or x.modo == E.INVALIDO:
            return
    if T.invalido(x.tipo):
        return
    if not T.es_numerico(x.tipo):
        reportar(az, N.R_OP, s, f"No se puede aplicar '{s.dato}' a '{E.texto_expr(d)}', que es de tipo '{T.mostrar(x.tipo)}'.",
                 "Los operadores '++' y '--' solo se aplican a variables numéricas (int, float64...).",
                 texto=E.texto_expr(d))


def _enviar(az: N.Analizador, s: Nodo) -> None:
    """ch <- v: ch puede enviar y v es del tipo de sus elementos."""
    ch = E.valor(az, s.hijos[0])
    if ch.modo == E.INVALIDO or not E.exigir_valor(az, ch, N.R_CANAL, nodo=s):
        E.evaluar(az, s.hijos[1])
        return
    canal = T.nucleo(ch.tipo)
    if not isinstance(canal, T.Canal):
        E.evaluar(az, s.hijos[1])
        reportar(az, N.R_CANAL, s, f"'<-' envía por un canal, y '{E.texto_expr(s.hijos[0])}' es de tipo '{T.mostrar(ch.tipo)}'.",
                 "Envía por un canal: ch <- v, con ch := make(chan int).", texto="<-")
        return
    if canal.direccion == T.Canal.RECEPCION:
        reportar(az, N.R_CANAL, s, f"No se puede enviar por '{E.texto_expr(s.hijos[0])}': es un canal solo para recibir ({canal}).",
                 "Envía por un canal 'chan T' o 'chan<- T'.", texto="<-")
    v = E.valor(az, s.hijos[1], canal.elem)
    if E.exigir_valor(az, v, N.R_CANAL, nodo=s):
        E.asignar(az, v, canal.elem, s, "envio", valor_nodo=s.hijos[1])


def _go_defer(az: N.Analizador, s: Nodo) -> None:
    """go f() y defer f(): una llamada a función (no una conversión ni ciertas integradas)."""
    llamada = s.hijos[0]
    palabra = "go" if s.tipo == "GoStmt" else "defer"
    nucleo = llamada
    while nucleo.tipo == "ParenExpr" and nucleo.hijos:
        nucleo = nucleo.hijos[0]
    if nucleo.tipo != "CallExpr":
        E.evaluar(az, llamada)
        return
    fun_nodo, _ = E._partes_llamada(nucleo)
    integrada = _integrada_llamada(az, fun_nodo)
    if integrada and integrada not in _INTEGRADAS_SENTENCIA:
        reportar(az, N.R_INTEG, s, f"'{palabra} {integrada}(…)' descarta el resultado de {integrada}.",
                 f"Solo se usa {palabra} con funciones cuyo resultado no hace falta.", texto=palabra)
    elif _es_conversion(az, fun_nodo):
        reportar(az, N.R_CONV, s, f"'{palabra}' necesita una llamada a función, no una conversión.",
                 f"Escribe {palabra} f(...).", texto=palabra)
    E.evaluar(az, llamada)


# ---------------------------------------------------------------------------
# return
# ---------------------------------------------------------------------------

def _return(az: N.Analizador, s: Nodo) -> None:
    """Regla Retorno de funciones: los valores coinciden en cantidad y tipo con la firma."""
    f = az.funcion
    if f is None:
        for v in s.hijos:
            E.evaluar(az, v)
        return
    esperados = [r.tipo for r in f.firma.resultados]
    if not s.hijos:
        if not esperados:
            return
        if f.firma.resultados[0].nombre:
            for obj in f.nombrados:
                actual = N.buscar(az, obj.nombre)
                if actual is not obj:
                    reportar(az, N.R_RET, s, f"El resultado '{obj.nombre}' está oculto por otra variable con el mismo "
                                             "nombre: el return sin valores no puede devolverlo.",
                             f"Escribe el valor en el return (return {obj.nombre}) o cambia el nombre de la variable de adentro.",
                             texto="return")
            return
        _mal_retorno(az, s, f, esperados, [])
        return
    if len(s.hijos) == 1 and len(esperados) > 1:
        op = E.evaluar(az, s.hijos[0])
        tipos = E.valores_multiples(az, op, len(esperados))
        if tipos is not None:
            ops = [E.Op(E.VALOR, t, nodo=s.hijos[0]) for t in tipos]
        elif op.modo == E.INVALIDO:
            return
        else:
            _mal_retorno(az, s, f, esperados, [op.tipo] if op.modo != E.NOVALOR else [])
            return
    else:
        ops = [E.valor(az, v, esperados[i] if i < len(esperados) else None) for i, v in enumerate(s.hijos)]
    if any(o.modo == E.INVALIDO for o in ops):
        return
    if not esperados:
        reportar(az, N.R_RET, s, f"La función '{f.nombre}' no tiene tipo de retorno; el return no debe llevar valores.",
                 "Quita los valores del return o agrega el tipo de retorno a la firma.", texto="return")
        return
    if any(o.modo == E.NOVALOR or isinstance(o.tipo, T.Tupla) for o in ops) or len(ops) != len(esperados):
        _mal_retorno(az, s, f, esperados, [o.tipo for o in ops])
        return
    for o, e in zip(ops, esperados):
        convertido, motivo = E.asignable(az, o, e)
        if motivo in ("trunca", "desborda") or (motivo and motivo.startswith("interfaz:")):
            E.asignar(az, o, e, s, "retorno", valor_nodo=o.nodo)
            return
        if motivo:
            _mal_retorno(az, s, f, esperados, [x.tipo for x in ops])
            return


def _mal_retorno(az, s, f, esperados, recibidos) -> None:
    """El return no coincide con la firma."""
    esperado = _tupla(esperados)
    recibido = _tupla(recibidos) if recibidos else "nada"
    reportar(az, N.R_RET, s, f"Tipo de retorno inválido en la función '{f.nombre}'; se esperaba "
                             f"'{esperado}' pero se retornó '{recibido}'.",
             f"Devuelve un valor de tipo '{esperado}' o cambia la firma de '{f.nombre}'.", texto="return")


def _tupla(tipos: list[T.Tipo]) -> str:
    """T o (T1, T2), mostrando las constantes con su tipo por defecto."""
    textos = [T.mostrar(t) if not isinstance(t, T.Tupla) else str(t) for t in tipos]
    return textos[0] if len(textos) == 1 else "(" + ", ".join(textos) + ")"


# ---------------------------------------------------------------------------
# break, continue, goto, fallthrough y etiquetas
# ---------------------------------------------------------------------------

def _salto(az: N.Analizador, s: Nodo) -> None:
    """break y continue dentro de lo que corresponde; goto a una etiqueta de la función."""
    etiqueta = s.hijos[0].dato if s.hijos else None
    if etiqueta is not None:
        obj = (az.etiquetas or {}).get(etiqueta)
        if obj is None:
            reportar(az, N.R_ETIQ, s, f"La etiqueta '{etiqueta}' no está definida en esta función.",
                     f"Define la etiqueta antes de una sentencia: {etiqueta}: for ...", texto=etiqueta)
            return
        obj.usar()
    if s.dato == "fallthrough":
        reportar(az, N.R_CTRL, s, "'fallthrough' solo puede ir al final de un case de un switch, y no en el último.",
                 "Muévelo al final del case; en un switch de tipos no se permite.", texto="fallthrough")
        return
    if s.dato == "goto":
        return
    if etiqueta is not None:
        destino = next((c for c, e in reversed(az.saltos) if e == etiqueta), None)
        if destino is None:
            reportar(az, N.R_ETIQ, s, f"'{s.dato} {etiqueta}': la etiqueta no es de un for, switch o select que "
                                      "contenga esta sentencia.",
                     f"{s.dato} con etiqueta solo salta a un for{'' if s.dato == 'continue' else ', switch o select'} que la rodea.",
                     texto=etiqueta)
        elif s.dato == "continue" and destino != "for":
            reportar(az, N.R_ETIQ, s, f"'continue {etiqueta}': la etiqueta no es de un for.",
                     "continue solo salta a la siguiente vuelta de un for.", texto=etiqueta)
        return
    if s.dato == "break" and not az.saltos:
        reportar(az, N.R_CTRL, s, "'break' fuera de un for, switch o select.",
                 "break termina un for, switch o select; para salir de una función usa return.", texto="break")
    elif s.dato == "continue" and not any(c == "for" for c, _ in az.saltos):
        reportar(az, N.R_CTRL, s, "'continue' fuera de un for.",
                 "continue pasa a la siguiente vuelta de un for.", texto="continue")


def _recolectar_etiquetas(az: N.Analizador, cuerpo: Nodo) -> dict[str, Objeto]:
    """Declara las etiquetas de la función (sin entrar a funciones literales); repetidas son error."""
    etiquetas: dict[str, Objeto] = {}

    def recorrer(n: Nodo):
        """Busca LabeledStmt en el árbol de sentencias."""
        if n is None or n.tipo == "FuncLit":
            return
        if n.tipo == "LabeledStmt":
            if n.dato in etiquetas:
                reportar(az, N.R_ETIQ, n, f"La etiqueta '{n.dato}' ya está definida en la línea {etiquetas[n.dato].linea}.",
                         "Cada etiqueta de una función necesita un nombre distinto.", texto=n.dato)
            elif n.dato != "_":
                obj = Objeto(n.dato, "etiqueta", None, n.linea, n)
                etiquetas[n.dato] = obj
                if not az.silencioso:
                    from ..modelos import Simbolo
                    obj.simbolo = Simbolo(nombre=n.dato, tipo="etiqueta", categoria="Etiqueta",
                                          ambito=az.ambito.ruta, linea=n.linea)
                    az.simbolos.append(obj.simbolo)
                    az.por_usar.append((obj, n))
        for h in n.hijos:
            recorrer(h)
    for s in cuerpo.hijos:
        recorrer(s)
    return etiquetas


def _revisar_gotos(az: N.Analizador, cuerpo: Nodo) -> None:
    """goto no salta dentro de un bloque ni por encima de una declaración de variable (spec §Goto statements)."""
    etiquetas: dict[str, tuple[list, int]] = {}
    gotos: list[tuple[Nodo, list]] = []

    def recorrer(sentencias: list[Nodo], cadena: list):
        """Recorre una lista de sentencias; `cadena` son los (lista, posición) de los bloques que la contienen."""
        for i, s in enumerate(sentencias):
            if s is None:
                continue
            aqui = cadena + [(id(sentencias), i, sentencias)]
            _explorar(s, aqui)

    def _explorar(s: Nodo, aqui: list):
        """Registra etiquetas y gotos y baja a los bloques internos."""
        if s.tipo == "LabeledStmt":
            etiquetas[s.dato] = aqui
            if s.hijos and s.hijos[0] is not None:
                _explorar(s.hijos[0], aqui)
            return
        if s.tipo == "BranchStmt" and s.dato == "goto" and s.hijos:
            gotos.append((s, aqui))
            return
        if s.tipo == "FuncLit":
            return
        if s.tipo == "Block":
            recorrer(s.hijos, aqui)
            return
        for h in s.hijos:
            if h is None:
                continue
            if h.tipo == "Block":
                recorrer(h.hijos, aqui)
            elif h.tipo in ("CaseClause", "CommClause"):
                cuerpo_clausula = h.hijos[1:] if h.dato == "case" else h.hijos
                recorrer(cuerpo_clausula, aqui)
            elif h.tipo in ("IfStmt",):
                _explorar(h, aqui)

    recorrer(cuerpo.hijos, [])
    for s, cadena in gotos:
        nombre = s.hijos[0].dato
        destino = etiquetas.get(nombre)
        if destino is None:
            continue
        bloque_destino = destino[-1][0]
        en_cadena = [c for c in cadena if c[0] == bloque_destino]
        if not en_cadena:
            reportar(az, N.R_ETIQ, s, f"'goto {nombre}' salta dentro de un bloque.",
                     "goto solo salta a etiquetas del mismo bloque o de uno que lo contiene.", texto=nombre)
            continue
        desde, hasta, sentencias = en_cadena[0][1], destino[-1][1], destino[-1][2]
        if hasta > desde:
            for intermedia in sentencias[desde + 1:hasta]:
                declarada = _declara_variable(intermedia)
                if declarada:
                    reportar(az, N.R_ETIQ, s, f"'goto {nombre}' salta por encima de la declaración de '{declarada}'.",
                             "Mueve la declaración antes del goto o la etiqueta antes de la declaración.",
                             texto=nombre)
                    break


def _declara_variable(s: Nodo) -> str | None:
    """Nombre de la variable que declara la sentencia (var o :=), o None."""
    if s is None:
        return None
    if s.tipo == "VarDecl":
        return s.dato
    if s.tipo == "ValueSpec" and s.dato == "var":
        return s.hijos[0].hijos[0].dato
    if s.tipo == "ShortVarDecl":
        izq = s.hijos[0]
        return (izq.hijos[0] if izq.tipo == "Names" else izq).dato
    return None


# ---------------------------------------------------------------------------
# if, switch, select y for
# ---------------------------------------------------------------------------

def condicion(az: N.Analizador, nodo: Nodo, estructura: str) -> None:
    """Regla Estructuras de control: la condición de un if o for es de tipo bool."""
    op = E.valor(az, nodo)
    if op.modo == E.INVALIDO:
        return
    if not E.exigir_valor(az, op, N.R_CTRL, nodo=nodo):
        return
    if T.es_bool(op.tipo):
        return
    tipo = T.mostrar(op.tipo)
    if T.es_numerico(op.tipo):
        sugerencia = "Compara el valor para obtener un bool, por ejemplo: x != 0 o x > 0."
    elif T.es_string(op.tipo):
        sugerencia = 'Compara el texto para obtener un bool, por ejemplo: s != "".'
    else:
        sugerencia = "Usa una comparación (==, <, >...) o una variable de tipo bool."
    reportar(az, N.R_CTRL, nodo, f"La condición de la estructura '{estructura}' debe ser de tipo 'bool', "
                                 f"pero se recibió '{tipo}'.", sugerencia)


def _if(az: N.Analizador, s: Nodo) -> None:
    """if [init;] cond {...} [else ...]; lo que declara init vive en el if y sus ramas."""
    if s.hijos and s.hijos[0].tipo == "Init":
        N.abrir(az, "if")
        for x in s.hijos[0].hijos:
            sentencia(az, x)
        _ramas_if(az, s.hijos[1:])
        N.cerrar(az)
    else:
        _ramas_if(az, s.hijos)


def _ramas_if(az: N.Analizador, hijos: list[Nodo]) -> None:
    """[cond, Block, else?]."""
    if len(hijos) < 2:
        return
    condicion(az, hijos[0], "if")
    N.abrir(az, "if")
    lista(az, hijos[1].hijos)
    N.cerrar(az)
    if len(hijos) == 3:
        if hijos[2].tipo == "IfStmt":
            _if(az, hijos[2])
        else:
            N.abrir(az, "else")
            lista(az, hijos[2].hijos)
            N.cerrar(az)


def _init(az: N.Analizador, hijos: list[Nodo], nombre: str) -> list[Nodo]:
    """Abre el ámbito y revisa la sentencia inicial de un switch; devuelve el resto de los hijos."""
    N.abrir(az, nombre)
    if hijos and hijos[0].tipo == "Init":
        for x in hijos[0].hijos:
            sentencia(az, x)
        return hijos[1:]
    return hijos


def _default_repetido(az: N.Analizador, clausulas: list[Nodo], que: str) -> None:
    """Un switch o select tiene como mucho un default."""
    defaults = [c for c in clausulas if c.dato == "default"]
    for c in defaults[1:]:
        reportar(az, N.R_CTRL, c, f"El {que} tiene más de un 'default'.", "Deja un solo default.", texto="default")


def _switch(az: N.Analizador, s: Nodo, etiqueta: str | None) -> None:
    """switch [init;] [tag] { case ...: }: cada valor se compara con el tag; sin repetir constantes."""
    hijos = _init(az, s.hijos, "switch")
    tag_nodo, clausulas = hijos[0], hijos[1:]
    if tag_nodo.tipo == "Empty":
        tag = E.Op(E.VALOR, T.BOOL, nodo=tag_nodo)
    else:
        tag = E.valor(az, tag_nodo)
        if tag.modo != E.INVALIDO and E.exigir_valor(az, tag, N.R_CTRL, nodo=tag_nodo):
            if not T.sin_tipo(tag.tipo) and not T.comparable(tag.tipo) and not T.admite_nil(tag.tipo):
                reportar(az, N.R_CTRL, tag_nodo, f"No se puede hacer switch sobre un valor de tipo '{tag.tipo}': "
                                                 "no se puede comparar con ==.",
                         "Haz el switch sobre un valor comparable (números, strings, punteros, structs comparables).")
                tag = E.invalido(tag_nodo)
            elif T.sin_tipo(tag.tipo):
                if tag.tipo is T.SIN_TIPO_NIL:
                    reportar(az, N.R_CTRL, tag_nodo, "No se puede hacer switch sobre nil.", "Usa una variable.")
                    tag = E.invalido(tag_nodo)
                else:
                    tipo = T.por_defecto(tag.tipo)
                    if tag.modo == E.CONST:
                        E.asignar(az, tag, tipo, tag_nodo, "=", E.texto_expr(tag_nodo), valor_nodo=tag_nodo)
                    tag = E.Op(E.VALOR, tipo, nodo=tag_nodo)
        else:
            tag = E.invalido(tag_nodo)
    _default_repetido(az, clausulas, "switch")
    vistos: dict = {}
    az.saltos.append(("switch", etiqueta))
    for i, clausula in enumerate(clausulas):
        cuerpo = clausula.hijos
        if clausula.dato == "case":
            cabeza = clausula.hijos[0]
            cuerpo = clausula.hijos[1:]
            for v in cabeza.hijos if cabeza.tipo == "ExprList" else [cabeza]:
                _valor_case(az, v, tag, vistos)
        N.abrir(az, clausula.dato)
        ultima = i == len(clausulas) - 1
        lista(az, cuerpo, fallthrough_final=True)  # el del último case se reporta abajo
        reales = [c for c in cuerpo if c is not None and c.tipo != "Empty"]
        if ultima and reales and _es_fallthrough(reales[-1]):
            reportar(az, N.R_CTRL, reales[-1], "'fallthrough' no puede ir en el último case del switch.",
                     "Quítalo: no hay un case siguiente al que pasar.", texto="fallthrough")
        N.cerrar(az)
    az.saltos.pop()
    N.cerrar(az)


def _valor_case(az: N.Analizador, v: Nodo, tag: E.Op, vistos: dict) -> None:
    """Un valor de case: comparable con el tag y, si es constante, no repetido."""
    op = E.valor(az, v, tag.tipo if tag.modo != E.INVALIDO else None)
    if op.modo == E.INVALIDO or tag.modo == E.INVALIDO:
        return
    if not E.exigir_valor(az, op, N.R_CTRL, nodo=v):
        return
    if op.tipo is not T.SIN_TIPO_NIL and not T.comparable(tag.tipo):
        reportar(az, N.R_CTRL, v, f"Un valor de tipo '{tag.tipo}' no es comparable: en el switch solo puede "
                                  "compararse con nil.",
                 "Haz el switch sobre un valor comparable con ==.")
        return
    if T.es_interfaz(tag.tipo) and not T.es_interfaz(op.tipo):
        if not T.sin_tipo(op.tipo) and not T.comparable(op.tipo):
            reportar(az, N.R_CTRL, v, f"No se puede comparar una interfaz con un valor de tipo '{op.tipo}': ese tipo "
                                      "no se compara con ==.",
                     "Usa un type switch (switch x.(type)) para distinguir tipos.")
            return
        convertido = E.asignar(az, op, tag.tipo, v, "case", valor_nodo=v)
        if convertido is not None and op.modo == E.CONST and not isinstance(op.valor, bool):
            # En una interfaz el tipo dinámico cuenta: float32(10) y float64(10) son distintos.
            dinamico = T.por_defecto(op.tipo)
            nombre = dinamico.canon if isinstance(dinamico, T.Basico) else str(dinamico)  # byte y uint8 son el mismo
            clave = (nombre, type(op.valor).__name__, op.valor)
            if clave in vistos:
                reportar(az, N.R_CTRL, v, f"El valor {C.texto(op.valor)} aparece en dos case del switch "
                                          f"(el otro en la línea {vistos[clave]}).",
                         "Cada valor puede aparecer en un solo case.")
            else:
                vistos[clave] = v.linea
        return
    # Como en ==, basta que uno de los dos lados sea asignable al tipo del otro.
    if not T.sin_tipo(op.tipo) and E.asignable(az, tag, op.tipo)[1] is None \
            and E.asignable(az, op, tag.tipo)[1] is not None:
        return
    convertido = E.asignar(az, op, tag.tipo, v, "case", valor_nodo=v)
    # Los bool repetidos se aceptan (switch { case a == b: ... case true: }), como en Go.
    if convertido is not None and convertido.modo == E.CONST and not isinstance(convertido.valor, bool):
        clave = (type(convertido.valor).__name__, convertido.valor)
        if clave in vistos:
            reportar(az, N.R_CTRL, v, f"El valor {C.texto(convertido.valor)} aparece en dos case del switch "
                                      f"(el otro en la línea {vistos[clave]}).",
                     "Cada valor puede aparecer en un solo case.")
        else:
            vistos[clave] = v.linea


def _type_switch(az: N.Analizador, s: Nodo, etiqueta: str | None) -> None:
    """switch v := x.(type) { case T: }: x es una interfaz; v toma el tipo del case."""
    hijos = _init(az, s.hijos, "switch")
    guarda, clausulas = hijos[0], hijos[1:]
    x = E.valor(az, guarda.hijos[0])
    if x.modo != E.INVALIDO and not T.es_interfaz(x.tipo):
        reportar(az, N.R_INTERF, guarda, f"'{E.texto_expr(guarda.hijos[0])}' no es una interfaz (es '{T.mostrar(x.tipo)}'): "
                                         "el switch de tipos solo se aplica a interfaces.",
                 "Usa un switch normal, o guarda el valor en una variable de tipo interface{} / any.")
        x = E.invalido(guarda)
    _default_repetido(az, clausulas, "switch")
    simbolo = None
    usos_por_clausula = []
    az.saltos.append(("switch", etiqueta))
    vistos: dict = {}
    for clausula in clausulas:
        tipos: list[T.Tipo | None] = []
        cuerpo = clausula.hijos
        if clausula.dato == "case":
            cabeza = clausula.hijos[0]
            cuerpo = clausula.hijos[1:]
            for t_nodo in cabeza.hijos if cabeza.tipo == "ExprList" else [cabeza]:
                tipos.append(_tipo_case(az, t_nodo, x, vistos))
        N.abrir(az, clausula.dato)
        if guarda.dato and guarda.dato != "_":
            tipo_v = x.tipo
            if len(tipos) == 1 and tipos[0] is not None and tipos[0] is not T.SIN_TIPO_NIL:
                tipo_v = tipos[0]
            elif tipos and all(t is None for t in tipos):
                tipo_v = T.INVALIDO  # el case ya tiene un error: no se revisa lo que se haga con v
            obj = Objeto(guarda.dato, "var", tipo_v if not T.invalido(tipo_v) else T.INVALIDO, guarda.linea, guarda)
            if simbolo is None:
                N.declarar(az, obj, guarda)
                simbolo = obj.simbolo
            else:
                az.ambito.objetos[obj.nombre] = obj
                obj.simbolo = simbolo
            usos_por_clausula.append(obj)
        for c in cuerpo:
            if c is not None and c.tipo == "BranchStmt" and c.dato == "fallthrough":
                reportar(az, N.R_CTRL, c, "'fallthrough' no se permite en un switch de tipos.",
                         "Repite el código en el otro case o agrupa los tipos: case int, string:.",
                         texto="fallthrough")
        lista(az, [c for c in cuerpo if not (c is not None and c.tipo == "BranchStmt" and c.dato == "fallthrough")])
        N.cerrar(az)
    az.saltos.pop()
    if guarda.dato and guarda.dato != "_" and simbolo is not None and simbolo.usos == 0:
        reportar(az, N.R_USO, guarda, f"La variable '{guarda.dato}' se declara pero nunca se usa.",
                 f"Usa '{guarda.dato}' en algún case o escribe switch {E.texto_expr(guarda.hijos[0])}.(type) sin declararla.",
                 texto=guarda.dato)
    N.cerrar(az)


def _tipo_case(az: N.Analizador, t_nodo: Nodo, x: E.Op, vistos: dict) -> T.Tipo | None:
    """Un tipo en un case de un switch de tipos (o nil)."""
    interno = t_nodo
    while interno.tipo == "ParenExpr" and interno.hijos:
        interno = interno.hijos[0]
    if interno.tipo == "Ident" and interno.dato == "nil" and getattr(N.buscar(az, "nil"), "clase", "") == "nil":
        if "nil" in vistos:
            reportar(az, N.R_CTRL, t_nodo, "'nil' aparece en dos case del switch.",
                     "Cada tipo, y también nil, puede aparecer en un solo case.", texto="nil")
        vistos["nil"] = True
        return T.SIN_TIPO_NIL
    op = E.evaluar(az, t_nodo)
    if op.modo == E.INVALIDO:
        return None
    if op.modo != E.TIPO:
        reportar(az, N.R_CTRL, t_nodo, f"'{E.texto_expr(t_nodo)}' no es un tipo: en un switch de tipos cada case es un tipo.",
                 "Escribe tipos: case int, case string, case nil.")
        return None
    t = N.tipo_usable(az, E.instanciado(az, op.tipo, t_nodo), t_nodo)
    if x.modo != E.INVALIDO and not T.invalido(t):
        E.revisar_asercion(az, t_nodo, x, t, en_switch=True)
        if any(T.identicos(t, previo) for previo in vistos.get("tipos", [])):
            reportar(az, N.R_CTRL, t_nodo, f"El tipo '{t}' aparece en dos case del switch.",
                     "Cada tipo puede aparecer en un solo case.")
        vistos.setdefault("tipos", []).append(t)
    return t


def _select(az: N.Analizador, s: Nodo, etiqueta: str | None) -> None:
    """select { case <-ch: ... }: cada case envía o recibe por un canal."""
    _default_repetido(az, s.hijos, "select")
    az.saltos.append(("select", etiqueta))
    for clausula in s.hijos:
        N.abrir(az, clausula.dato)
        cuerpo = clausula.hijos
        if clausula.dato == "case" and clausula.hijos:
            sentencia(az, clausula.hijos[0])
            cuerpo = clausula.hijos[1:]
        lista(az, cuerpo)
        N.cerrar(az)
    az.saltos.pop()


def _for(az: N.Analizador, s: Nodo, etiqueta: str | None) -> None:
    """Las cuatro formas de for, en un ámbito propio."""
    N.abrir(az, "for")
    if s.dato == "condicional":
        cond, cuerpo = s.hijos
        condicion(az, cond, "for")
    elif s.dato == "clásico":
        inicio, cond, paso, cuerpo = s.hijos
        if inicio.tipo != "Empty":
            sentencia(az, inicio)
        if cond.tipo != "Empty":
            condicion(az, cond, "for")
        if paso.tipo != "Empty":
            sentencia(az, paso)
    elif s.dato.startswith("range"):
        clave, valor_n, coleccion, cuerpo = s.hijos
        _range(az, s, clave, valor_n, coleccion)
    else:
        cuerpo = s.hijos[0]
    az.saltos.append(("for", etiqueta))
    # El cuerpo es un bloque aparte del de la cabecera: `i := i` adentro declara otra i.
    N.abrir(az, "bloque")
    lista(az, cuerpo.hijos)
    N.cerrar(az)
    az.saltos.pop()
    N.cerrar(az)


def _range(az: N.Analizador, s: Nodo, clave: Nodo, valor_n: Nodo, coleccion: Nodo) -> None:
    """for k, v := range x: los tipos de k y v según lo que se recorre."""
    x = E.valor(az, coleccion)
    sin_tipo = False
    variables = [v for v in (clave, valor_n) if v.tipo != "Empty"]
    tipos: list[T.Tipo] = [T.INVALIDO, T.INVALIDO]
    maximo = 2
    if x.modo != E.INVALIDO and E.exigir_valor(az, x, N.R_CTRL, nodo=coleccion):
        resultado = tipos_range(x)
        if resultado is None:
            reportar(az, N.R_CTRL, coleccion, f"No se puede recorrer con range un valor de tipo '{T.mostrar(x.tipo)}'.",
                     "range recorre arreglos, slices, strings, maps, canales, enteros y funciones iteradoras.")
        elif resultado == "envio":
            reportar(az, N.R_CANAL, coleccion, f"No se puede recorrer con range '{E.texto_expr(coleccion)}': es un canal solo para enviar.",
                     "Recorre un canal que pueda recibir.")
        else:
            tipos, maximo = resultado
            sin_tipo = x.modo == E.CONST and x.tipo in (T.SIN_TIPO_INT, T.SIN_TIPO_RUNE)
    if len(variables) > maximo:
        reportar(az, N.R_CTRL, s, f"Este range da {maximo} valor(es) por vuelta, y se usan {len(variables)} variables.",
                 "Quita la variable que sobra.", texto="range")
        tipos = [tipos[0], T.INVALIDO]
    if s.dato == "range =":
        for v, t in zip((clave, valor_n), tipos):
            if v.tipo == "Empty":
                continue
            d = destino(az, v, s)
            if d is not None and d.modo != E.INVALIDO and not T.invalido(t):
                # `for i = range 3`: la constante sin tipo toma el tipo de la variable (spec §For range).
                contextual = v is clave and T.sin_tipo(x.tipo) and T.es_entero(d.tipo) \
                    and x.tipo is not T.SIN_TIPO_STRING
                op = E.Op(x.modo, x.tipo, x.valor, coleccion) if contextual else E.Op(E.VALOR, t, nodo=v)
                E.asignar(az, op, d.tipo, s, "=", E.texto_expr(v))
                sin_tipo = sin_tipo and not contextual
    if sin_tipo:
        # Sin una variable entera que le dé tipo, la constante toma el suyo por defecto y tiene que caber.
        E.asignar(az, x, T.por_defecto(x.tipo), s, "=", E.texto_expr(coleccion), valor_nodo=coleccion)
    if s.dato == "range =":
        return
    nombres = [v.dato for v in (clave, valor_n) if v.tipo == "Ident" and v.dato != "_"]
    if variables and all(v.tipo == "Ident" for v in variables) and not nombres:
        reportar(az, N.R_CORTA, s, "No hay variables nuevas a la izquierda de ':='.",
                 "Si no necesitas ninguna, escribe for range x.", texto="range")
    if len(nombres) != len(set(nombres)):
        reportar(az, N.R_CORTA, s, "La misma variable aparece dos veces en el range.", "Usa nombres distintos.",
                 texto="range")
    for v, t in zip((clave, valor_n), tipos):
        if v.tipo == "Ident" and v.dato != "_":
            N.declarar(az, Objeto(v.dato, "var", t, v.linea, v), v, revisar_uso=True)


def tipos_range(x: E.Op):
    """([tipo clave, tipo valor], cantidad máxima de variables) de un range, None si no se puede o "envio"."""
    t = x.tipo
    if T.sin_tipo(t) and t is not T.SIN_TIPO_STRING:
        if t is T.SIN_TIPO_RUNE:
            return [T.RUNE, T.INVALIDO], 1
        if t is T.SIN_TIPO_INT:
            return [T.INT, T.INVALIDO], 1
        return None
    sub = T.nucleo(t)
    if sub is None:
        return None
    if isinstance(sub, T.Basico):
        if sub.clase == "string":
            return [T.INT, T.RUNE], 2
        if sub.clase == "int":
            return [t, T.INVALIDO], 1
        return None
    if isinstance(sub, T.Arreglo):
        return [T.INT, sub.elem], 2
    if isinstance(sub, T.Puntero) and isinstance(sub.base.subyacente(), T.Arreglo):
        return [T.INT, sub.base.subyacente().elem], 2
    if isinstance(sub, T.Slice):
        return [T.INT, sub.elem], 2
    if isinstance(sub, T.Map):
        return [sub.clave, sub.valor], 2
    if isinstance(sub, T.Canal):
        if sub.direccion == T.Canal.ENVIO:
            return "envio"
        return [sub.elem, T.INVALIDO], 1
    if isinstance(sub, T.Firma) and len(sub.params) == 1 and not sub.resultados:
        yield_ = sub.params[0].tipo.subyacente()
        if isinstance(yield_, T.Firma) and len(yield_.resultados) == 1 and len(yield_.params) <= 2 \
                and T.identicos(yield_.resultados[0].tipo, T.BOOL) and not yield_.variadica:
            ps = [p.tipo for p in yield_.params] + [T.INVALIDO, T.INVALIDO]
            return ps[:2], len(yield_.params)
    return None


# ---------------------------------------------------------------------------
# Sentencias terminantes (spec §Terminating statements)
# ---------------------------------------------------------------------------

def termina(sentencias: list[Nodo]) -> bool:
    """True si la lista termina en una sentencia terminante (ignorando las vacías del final)."""
    reales = [s for s in sentencias if s is not None and s.tipo != "Empty"]
    return bool(reales) and _terminante(reales[-1], None)


def _terminante(s: Nodo, etiqueta: str | None) -> bool:
    """Una sentencia tras la cual la función no sigue: return, goto, panic, o un bloque que las cubre."""
    t = s.tipo
    if t == "ReturnStmt":
        return True
    if t == "BranchStmt" and s.dato == "goto":
        return True
    while s.tipo == "ParenExpr" and s.hijos:
        s = s.hijos[0]
    if s.tipo == "CallExpr":
        return getattr(s, "es_panic", False)  # lo marca integradas.llamar
    if t == "Block":
        return termina(s.hijos)
    if t == "LabeledStmt":
        return bool(s.hijos) and s.hijos[0] is not None and _terminante(s.hijos[0], s.dato)
    if t == "IfStmt":
        hijos = s.hijos[1:] if s.hijos and s.hijos[0].tipo == "Init" else s.hijos
        if len(hijos) < 3:
            return False
        return termina(hijos[1].hijos) and (_terminante(hijos[2], None) if hijos[2].tipo == "IfStmt"
                                             else termina(hijos[2].hijos))
    if t == "ForStmt":
        if s.dato not in ("infinito",) and not (s.dato == "clásico" and s.hijos[1].tipo == "Empty"):
            return False
        return not _tiene_break(s.hijos[-1], etiqueta, True)
    if t in ("SwitchStmt", "TypeSwitchStmt", "SelectStmt"):
        clausulas = [h for h in s.hijos if h.tipo in ("CaseClause", "CommClause")]
        if t != "SelectStmt" and not any(c.dato == "default" for c in clausulas):
            return False
        for c in clausulas:
            cuerpo = c.hijos[1:] if c.dato == "case" else c.hijos
            reales = [x for x in cuerpo if x is not None and x.tipo != "Empty"]
            if any(_tiene_break(x, etiqueta, True) for x in reales):
                return False
            if not reales:
                return False
            ultima = reales[-1]
            if ultima.tipo == "BranchStmt" and ultima.dato == "fallthrough":
                continue
            if not _terminante(ultima, None):
                return False
        return True
    return False


def _tiene_break(n: Nodo, etiqueta: str | None, nivel: bool) -> bool:
    """True si dentro de `n` hay un break que sale de la sentencia (sin etiqueta en este nivel, o con la suya)."""
    if n is None or n.tipo == "FuncLit":
        return False
    if n.tipo == "BranchStmt" and n.dato == "break":
        if not n.hijos:
            return nivel
        return etiqueta is not None and n.hijos[0].dato == etiqueta
    anidado = n.tipo in ("ForStmt", "SwitchStmt", "TypeSwitchStmt", "SelectStmt")
    return any(_tiene_break(h, etiqueta, nivel and not anidado) for h in n.hijos)
