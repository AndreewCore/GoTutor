"""Fase 2 — Análisis sintáctico de Go con PLY (ply.yacc).

La API solo llama a `analizar_sintactico(codigo)`.

Contrato (ver modelos.py):
    analizar_sintactico(codigo: str) -> tuple[Nodo | None, list[ErrorAnalisis]]

El árbol que se devuelve es el que se dibuja en la interfaz y el que recibe
el semántico (semantico/): siempre objetos `Nodo`, no tuplas.

La gramática sigue la especificación de Go (https://go.dev/ref/spec): archivo
e importaciones, declaraciones (const, var, type, func y métodos, con
genéricos), tipos, expresiones y todas las sentencias. Las construcciones del
documento del proyecto (Tabla 11) producen el mismo árbol que antes, así el
semántico no cambia para ellas; las nuevas usan nodos con los nombres de
go/ast (FuncLit, SliceExpr, TypeAssertExpr, SendStmt, SelectStmt...).

Organización
------------
Por secciones de la especificación: archivo e importaciones, declaraciones,
funciones y métodos, parámetros de tipo, tipos, expresiones, literales
compuestos, sentencias, control de flujo y, al final, los errores, la
precedencia y el envoltorio del lexer.

Para ver los conflictos de la gramática, desde backend/:
    GOTUTOR_DEBUG_YACC=1 python probar_sintactico.py ../algoritmos/algoritmo1.go
deja analizador/parser.out (ignorado por git) con los estados.

Cómo se resuelven las ambigüedades de Go en una gramática LALR(1)
----------------------------------------------------------------
  - La '{' de if/for/switch: en `if x == T{} {` la primera llave podría abrir
    el cuerpo o un literal. Go decide que abre el cuerpo (spec §Composite
    literals: hay que escribir `(T{})`). Como hacía el compilador de Go cuando
    usaba yacc (go.y, token LBODY), el envoltorio del lexer entrega como
    LLAVE_CUERPO la '{' que aparece en la cabecera fuera de paréntesis y
    corchetes; los cuerpos la exigen y el literal `T{...}` solo acepta
    LLAVE_IZQ. Los literales cuyo tipo no es un nombre (`[]int{1}`,
    `map[K]V{}`), los tipos struct/interface y las funciones literales
    aceptan las dos, porque ahí no hay ambigüedad. Cuando el parser entra al
    cuerpo, `fin_cabecera` le avisa al envoltorio que la cabecera terminó.
  - Parámetros: en `(a, b int)` no se sabe si `a` es un nombre o un tipo
    hasta ver `int`. Como go.y, se lee una lista de elementos y
    `_agrupar_parametros` los agrupa y rechaza mezclar nombrados y sin nombre.
  - El lado izquierdo de `:=`, los tipos de los literales `T{...}`, la
    sentencia de expresión, `go`/`defer` y los case de select se leen como
    expresiones o sentencias simples y se validan al reducir.
  - `type T[P *C] ...` contra el arreglo `type A [N * M]int`: lo que empieza
    como expresión se lee como tal (tparams_decl); con una coma (`[P *C,]`,
    `[P *C, Q any]`) se convierte en parámetros de tipo y sin ella es un
    arreglo, como en Go. `[S []E]` y `[P [2]int]` son parámetros de tipo.
  - Tras un nombre en una lista de parámetros o de campos, `[` abre un slice
    o arreglo (`a [N]int`) o los argumentos de un genérico sin nombre
    (`Lista[int]`); se decide al cerrar el corchete (nombre_y_corchetes).
  - Tipos como operandos: `int`, `true`, `nil`... son identificadores
    predeclarados (token ID), así se pueden redeclarar; como operando son un
    Ident (`float64(x)` es una llamada, igual que en go/ast). Los tipos
    compuestos se convierten con `[]byte(s)` o `chan T(x)`; donde Go acepta
    un tipo como argumento también va `*[]int` (`new(*[]int)`, `(*[4]byte)(p)`).

Se compara con la biblioteca estándar de Go: acepta todos sus archivos
salvo net/netgo_netcgo.go, una expresión suelta que el compilador también
rechaza.
"""

import os
import sys
from bisect import bisect_left
from functools import cache, wraps

import ply.yacc as yacc

from .lexico import construir_lexer, tokens as _tokens_lexico
from .punto_y_coma import es_automatico
from .modelos import ErrorAnalisis, Nodo, columna
from .reglas import (
    R_ASIGS, R_CANAL, R_CONST, R_CORTA, R_CTRL, R_EFECTO, R_GEN,
    R_GO_DEFER, R_INCOMP, R_LIT, R_METODOS, R_ORDEN, R_PARAMS, R_PUNTOYCOMA,
    R_SUPERIOR, R_TIPOS,
)

# LLAVE_CUERPO no sale del lexer: la crea el envoltorio (_LexerConMemoria).
tokens = [*_tokens_lexico, "LLAVE_CUERPO"]

# Los errores de la ejecución actual. analizar_sintactico los reinicia; es
# seguro ser global porque servicio.py atiende un análisis a la vez.
_errores: list[ErrorAnalisis] = []

# Las guardas `x.(type)` todavía sin un switch que las use; las que queden al
# final están fuera de un type switch.
_guardas: list[Nodo] = []

# Los nodos creados en la reducción en curso, a los que falta ubicar (ver _ubicar).
_nuevos: list[Nodo] = []

# Sin esto PLY toma como símbolo inicial la primera regla del archivo.
start = "programa"


# ===========================================================================
# Utilidades para armar el árbol y reportar
# ===========================================================================

def _nodo(tipo: str, dato: str = "", linea: int = 0, hijos=(), error=None,
          rango: tuple[int, int] | None = None) -> Nodo:
    """Crea un nodo del árbol; `rango` son los índices de su primer y último token.

    Sin `rango`, el nodo que devuelve la regla cubre la regla entera, y uno
    auxiliar (Lhs, Params, Fun...) cubre lo que cubran sus hijos.
    """
    n = Nodo(tipo, dato, linea, list(hijos), error)
    if rango is not None:
        n.desde, n.hasta = rango
    _nuevos.append(n)
    return n


def _unir(*rangos) -> tuple[int, int] | None:
    """El rango que abarca a los dados; los None no cuentan."""
    con_texto = [r for r in rangos if r is not None]
    if not con_texto:
        return None
    return min(r[0] for r in con_texto), max(r[1] for r in con_texto)


def _rango_nodo(n: Nodo) -> tuple[int, int] | None:
    """Rango de tokens de un nodo ya ubicado, o None si no tiene texto."""
    return None if n.desde is None else (n.desde, n.hasta)


def _rango_simbolo(s) -> tuple[int, int] | None:
    """Rango de un símbolo de PLY: un token, un no terminal ya reducido o `error`."""
    if hasattr(s, "rango"):
        return s.rango
    # Tras una recuperación, `error` guarda en su valor el token que falló.
    i = getattr(s.value if s.type == "error" else s, "indice", None)
    return None if i is None else (i, i)


def _rango(p, i: int, j: int | None = None) -> tuple[int, int] | None:
    """Rango que cubren los símbolos `i` a `j` (o solo `i`) de la regla actual."""
    return _unir(*(_rango_simbolo(s) for s in p.slice[i:(j or i) + 1]))


def _ubicar(regla):
    """Envuelve una función p_... para ubicar los nodos que crea.

    Se hace aquí y no en cada regla porque PLY ya sabe qué símbolos abarca la
    reducción; las reglas solo dan `rango` cuando un nodo cubre menos que eso.
    """
    @wraps(regla)
    def con_rango(p):
        _nuevos.clear()
        regla(p)
        total = _rango(p, 1, len(p) - 1) if len(p) > 1 else None
        p.slice[0].rango = total
        if not _nuevos:
            return
        salida = p[0] if isinstance(p[0], list) else [p[0]]
        devueltos = {id(x) for x in salida}
        # Los hijos se crean antes que el padre, así que ya están ubicados.
        for n in _nuevos:
            propio = _rango_nodo(n) or (total if id(n) in devueltos else None)
            rango = _unir(propio, *map(_rango_nodo, n.hijos))
            if rango is not None:
                n.desde, n.hasta = rango
                n.columna = _memoria.columna_en(n.linea, *rango)
    return con_rango


def _error(linea: int, col: int, regla: str, mensaje: str, sugerencia: str) -> None:
    """Registra un error sintáctico en `_errores`."""
    _errores.append(ErrorAnalisis(fase="syn", linea=linea, columna=col,
                                  mensaje=mensaje, sugerencia=sugerencia, regla=regla))


def _error_en(p, i: int, regla: str, mensaje: str, sugerencia: str) -> None:
    """Registra un error en la posición del símbolo `i` de la regla actual."""
    _error(p.lineno(i), columna(_memoria.lexer.lexdata, p.lexpos(i)), regla, mensaje, sugerencia)


def _texto(t: Nodo) -> str:
    """Texto de un nodo de tipo: `int`, `[]float64`, `map[string]int`..."""
    if t.tipo == "MapType":
        return f"map[{_texto(t.hijos[0])}]{_texto(t.hijos[1])}"
    return t.dato


def _texto_expr(e: Nodo) -> str:
    """Texto corto de una expresión para nombrar tipos (`[N]int`, `Lista[int]`)."""
    if e.tipo in ("BasicLit", "Ident"):
        return e.dato
    if e.tipo == "SelectorExpr" and not e.hijos:
        return e.dato
    if e.tipo in ("Type", "MapType"):
        return _texto(e)
    return "…"


def _tipo(texto: str, linea: int, hijos=(), clase: str = "nombre",
          rango: tuple[int, int] | None = None) -> Nodo:
    """Nodo Type con el texto completo del tipo.

    `clase` (nombre, generico, arreglo, slice, puntero, func, chan, struct,
    interfaz, union, tilde o variadico) le dice al semántico cómo leer los
    hijos sin interpretar el texto; no se dibuja en el árbol.
    """
    t = _nodo("Type", texto, linea, hijos, rango=rango)
    t.clase = clase
    return t


def _sin_nulos(nodos) -> list[Nodo]:
    """Aplana listas de sentencias: quita los None (';' vacíos) y expande listas."""
    salida = []
    for n in nodos:
        if n is None:
            continue
        if isinstance(n, list):
            salida.extend(_sin_nulos(n))
        else:
            salida.append(n)
    return salida


def p_empty(p):
    """empty :"""
    p[0] = None


def p_coma_opc(p):
    """coma_opc : COMA
                | empty"""
    # Con la inserción de ';', una lista de varias líneas necesita coma tras
    # el último elemento para que el salto no cierre la instrucción.
    p[0] = p[1]


# ===========================================================================
# Archivo e importaciones (spec §Source file organization, §Import declarations)
# ===========================================================================

def p_programa(p):
    """programa : PACKAGE ID PUNTO_COMA importaciones declaraciones"""
    p[0] = _nodo("Program", "", p.lineno(1),
                [_nodo("PackageClause", p[2], p.lineno(1), rango=_rango(p, 1, 2)), *p[4], *p[5]])


def p_importaciones(p):
    """importaciones : importaciones IMPORT spec_import PUNTO_COMA
                     | importaciones IMPORT PAREN_IZQ specs_import PAREN_DER PUNTO_COMA
                     | empty"""
    if len(p) == 2:
        p[0] = []
    elif len(p) == 5:
        _incluir(p, 2, p[3])
        p[0] = p[1] + [p[3]]
    else:
        p[0] = p[1] + p[4]


def _abarcar(n: Nodo, rango: tuple[int, int] | None) -> Nodo:
    """Extiende el rango de `n` para que cubra también `rango` y lo devuelve."""
    n.desde, n.hasta = _unir(rango, _rango_nodo(n))
    n.columna = _memoria.columna_en(n.linea, n.desde, n.hasta)
    return n


def _incluir(p, i: int, n: Nodo) -> None:
    """Extiende `n` para que también cubra el símbolo `i` (la palabra import o type)."""
    _abarcar(n, _rango(p, i))


def p_specs_import(p):
    """specs_import : lista_specs_import
                    | lista_specs_import PUNTO_COMA
                    | empty"""
    p[0] = p[1] or []


def p_lista_specs_import(p):
    """lista_specs_import : spec_import
                          | lista_specs_import PUNTO_COMA spec_import"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_spec_import(p):
    """spec_import : CADENA
                   | ID CADENA
                   | PUNTO CADENA"""
    if len(p) == 2:
        p[0] = _nodo("ImportDecl", p[1], p.lineno(1))
    else:
        # Alias, '.' (importa los nombres sin prefijo) o '_' (solo sus efectos).
        p[0] = _nodo("ImportDecl", p[2], p.lineno(1),
                     [_nodo("Name", p[1], p.lineno(1), rango=_rango(p, 1))])


def p_declaraciones(p):
    """declaraciones : declaraciones declaracion_sup PUNTO_COMA
                     | empty"""
    p[0] = [] if len(p) == 2 else p[1] + _sin_nulos([p[2]])


def p_declaracion_sup(p):
    """declaracion_sup : declaracion
                       | decl_funcion
                       | decl_metodo"""
    # Fuera de una función solo hay declaraciones; las sentencias van dentro
    # de un bloque (p_error explica el caso).
    p[0] = p[1]


def p_declaracion_sup_error(p):
    """declaracion_sup : error"""
    p[0] = _nodo_error(p)


def p_declaracion(p):
    """declaracion : decl_const
                   | decl_var
                   | decl_type"""
    p[0] = p[1]


# ===========================================================================
# Constantes y variables (spec §Constant declarations, §Variable declarations)
# ===========================================================================

def p_decl_const(p):
    """decl_const : CONST spec_const
                  | CONST PAREN_IZQ specs_const PAREN_DER"""
    specs = [p[2]] if len(p) == 3 else p[3]
    linea = p.lineno(1) if len(p) == 3 else None
    # Solo dentro de un grupo una constante puede repetir la expresión de la
    # anterior (iota); la primera, y una suelta, necesitan su valor.
    if specs and specs[0]["valores"] is None and specs[0]["tipo"] is None:
        nombre = specs[0]["nombres"][0][0]
        _error(specs[0]["nombres"][0][1], specs[0]["columna"],
               R_CONST, f"La constante '{nombre}' no tiene valor: una constante se declara con '='.",
               f"Escribe 'const {nombre} = <valor>'; si el valor cambia, usa 'var'.")
    for s in specs:
        if s["valores"] is None and s["tipo"] is not None:
            nombre = s["nombres"][0][0]
            _error(s["nombres"][0][1], s["columna"],
                   R_CONST, f"La constante '{nombre}' tiene tipo pero no valor.",
                   f"Escribe 'const {nombre} {_texto(s['tipo'])} = <valor>'.")
    # Cada spec de un grupo conoce su posición (iota) y, si no tiene valores,
    # repite el tipo y las expresiones de la última que sí los tenía.
    nodos, anterior = [], None
    for iota, s in enumerate(specs):
        if s["valores"] is not None:
            anterior = s
        for posicion, n in enumerate(_armar_spec("const", s, linea, _rango(p, 1))):
            n.iota = iota
            if s["valores"] is None and anterior is not None:
                # El nombre en la posición i repite la expresión i de la anterior.
                n.implicito = (anterior["tipo"], anterior["valores"], posicion)
            nodos.append(n)
    p[0] = nodos


def p_specs_const(p):
    """specs_const : lista_specs_const
                   | lista_specs_const PUNTO_COMA
                   | empty"""
    p[0] = p[1] or []


def p_lista_specs_const(p):
    """lista_specs_const : spec_const
                         | lista_specs_const PUNTO_COMA spec_const"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_spec_const(p):
    """spec_const : lista_ids
                  | lista_ids tipo ASIGNA lista_expr
                  | lista_ids ASIGNA lista_expr
                  | lista_ids tipo"""
    tipo = p[2] if len(p) in (3, 5) else None
    valores = p[len(p) - 1] if len(p) in (4, 5) else None
    p[0] = {"nombres": p[1], "tipo": tipo, "valores": valores,
            "columna": columna(_memoria.lexer.lexdata, p.lexpos(1)), "rango": _rango(p, 1, len(p) - 1)}


def p_decl_var(p):
    """decl_var : VAR spec_var
                | VAR PAREN_IZQ specs_var PAREN_DER"""
    specs = [p[2]] if len(p) == 3 else p[3]
    linea = p.lineno(1) if len(p) == 3 else None
    p[0] = [n for s in specs for n in _armar_spec("var", s, linea, _rango(p, 1))]


def p_specs_var(p):
    """specs_var : lista_specs_var
                 | lista_specs_var PUNTO_COMA
                 | empty"""
    p[0] = p[1] or []


def p_lista_specs_var(p):
    """lista_specs_var : spec_var
                       | lista_specs_var PUNTO_COMA spec_var"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_spec_var(p):
    """spec_var : lista_ids tipo
                | lista_ids tipo ASIGNA lista_expr
                | lista_ids ASIGNA lista_expr"""
    tipo = p[2] if p.slice[2].type == "tipo" else None
    valores = p[len(p) - 1] if p.slice[len(p) - 2].type == "ASIGNA" else None
    p[0] = {"nombres": p[1], "tipo": tipo, "valores": valores,
            "columna": columna(_memoria.lexer.lexdata, p.lexpos(1)), "rango": _rango(p, 1, len(p) - 1)}


def p_lista_ids(p):
    """lista_ids : ID
                 | lista_ids COMA ID"""
    if len(p) == 2:
        p[0] = [(p[1], p.lineno(1), _rango(p, 1))]
    else:
        p[0] = p[1] + [(p[3], p.lineno(3), _rango(p, 3))]


def _armar_spec(clase: str, spec: dict, linea_decl: int | None, palabra: tuple[int, int]) -> list[Nodo]:
    """Convierte una especificación de var/const en nodos para el semántico.

    Con un valor por nombre (o sin valores) sale un VarDecl/ConstDecl por
    nombre, el mismo nodo de la Tabla 11. Si no coinciden (`var a, b = f()`)
    sale un ValueSpec con todos los nombres y valores. `palabra` es el rango
    de `var`/`const`, que forma parte del nodo cuando la declaración es una sola.
    """
    nombres, tipo, valores = spec["nombres"], spec["tipo"], spec["valores"]
    tipo_nodo = "VarDecl" if clase == "var" else "ConstDecl"
    # Fuera de un grupo, un solo nombre conserva la línea de `var`/`const`, como antes.
    linea = (lambda l: linea_decl) if linea_decl and len(nombres) == 1 else (lambda l: l)
    # Con varios nombres, cada nodo va desde su nombre hasta su valor.
    una_sola = linea_decl and len(nombres) == 1
    declarados = [(n, l, _unir(palabra, r) if una_sola else r) for n, l, r in nombres]
    if valores is None:
        return [_nodo(tipo_nodo, n, linea(l), [tipo] if tipo else [], rango=r) for n, l, r in declarados]
    if len(valores) == len(nombres):
        return [_nodo(tipo_nodo, n, linea(l), [tipo, v] if tipo else [v], rango=r)
                for (n, l, r), v in zip(declarados, valores)]
    hijos = [_nodo("Names", "", nombres[0][1], [_nodo("Ident", n, l, rango=r) for n, l, r in nombres])]
    if tipo:
        hijos.append(tipo)
    hijos.append(_nodo("Values", "", valores[0].linea, valores))
    rango = _unir(palabra, spec["rango"]) if linea_decl else spec["rango"]
    return [_nodo("ValueSpec", clase, nombres[0][1], hijos, rango=rango)]


# ===========================================================================
# Declaraciones de tipo (spec §Type declarations)
# ===========================================================================

def p_decl_type(p):
    """decl_type : TYPE spec_type
                 | TYPE PAREN_IZQ specs_type PAREN_DER"""
    if len(p) == 3:
        _incluir(p, 1, p[2])
        p[0] = [p[2]]
    else:
        p[0] = p[3]


def p_specs_type(p):
    """specs_type : lista_specs_type
                  | lista_specs_type PUNTO_COMA
                  | empty"""
    p[0] = p[1] or []


def p_lista_specs_type(p):
    """lista_specs_type : spec_type
                        | lista_specs_type PUNTO_COMA spec_type"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_spec_type(p):
    """spec_type : ID tipo
                 | ID tparams_decl tipo"""
    tparams = p[2] if len(p) == 4 else []
    tipo = p[len(p) - 1]
    if len(p) == 3 and getattr(tipo, "largo", None) is not None:
        # `type T[P ([]int)] struct{}` se leyó como un arreglo de largo P([]int).
        tparams = _largo_a_tparams(tipo.largo)
        tipo = tipo.hijos[0] if tparams else tipo
    if tipo.tipo == "Type" and tipo.dato.startswith("struct{") and getattr(tipo, "es_struct", False):
        # Mismo nodo que el avance 2: el struct con sus campos como hijos.
        p[0] = _nodo("StructDecl", p[1], p.lineno(1), [*tparams, *tipo.hijos])
    else:
        p[0] = _nodo("TypeSpec", p[1], p.lineno(1), [*tparams, tipo])


def p_spec_type_alias(p):
    """spec_type : ID ASIGNA tipo
                 | ID tparams_decl ASIGNA tipo
                 | ID CORCHETE_IZQ expresion CORCHETE_DER ASIGNA tipo"""
    # Un alias también puede ser genérico (type A[P any] = Lista[P]).
    tparams = p[2] if len(p) == 5 else []
    if len(p) == 7:
        tparams = _largo_a_tparams(p[3])
        if not tparams:
            _error_en(p, 5, R_ORDEN, "Token inesperado: '='.",
                      "Un alias genérico lleva parámetros con su restricción: type A[P any] = []P.")
    p[0] = _nodo("TypeAlias", p[1], p.lineno(1), [*tparams, p[len(p) - 1]])


# ===========================================================================
# Parámetros de tipo y restricciones (spec §Type parameter declarations)
# ===========================================================================

def p_tparams(p):
    """tparams : grupo_tparam
               | tparams COMA grupo_tparam"""
    p[0] = p[1] if len(p) == 2 else p[1] + p[3]


def p_grupo_tparam(p):
    """grupo_tparam : nombres_tparam restriccion"""
    p[0] = [_nodo("TypeParam", n, l, [p[2]], rango=r) for n, l, r in p[1]]


def p_nombres_tparam(p):
    """nombres_tparam : ID
                      | nombres_tparam COMA ID"""
    p[0] = ([(p[1], p.lineno(1), _rango(p, 1))] if len(p) == 2
            else p[1] + [(p[3], p.lineno(3), _rango(p, 3))])


def p_tparams_decl(p):
    """tparams_decl : CORCHETE_IZQ tparams_tipo coma_opc CORCHETE_DER
                    | CORCHETE_IZQ expresion COMA CORCHETE_DER
                    | CORCHETE_IZQ expresion COMA tparams coma_opc CORCHETE_DER
                    | CORCHETE_IZQ tparam_mixto coma_opc CORCHETE_DER
                    | CORCHETE_IZQ tparam_mixto COMA tparams coma_opc CORCHETE_DER"""
    # Los parámetros de `type T[...]`. Lo que empieza como una expresión
    # (`[P *C, ...]`, `[K, V any]`) se lee como tal y se convierte: con un
    # solo parámetro y sin coma, `[P *C]` es un arreglo, como en Go.
    if p.slice[2].type == "tparams_tipo":
        p[0] = p[2]
        return
    if p.slice[2].type == "tparam_mixto":
        p[0] = p[2] + (p[4] if len(p) == 7 else [])
        return
    nombre, restriccion = _expr_a_tparam(p[2])
    resto = p[4] if len(p) == 7 else []
    if nombre is None:
        _error_en(p, 1, R_GEN, "Los parámetros de tipo se escriben 'nombre restricción': [T any].",
                  "Revisa el primer parámetro entre los corchetes.")
        nombre = "_"
    if restriccion is None:
        # `[K, V any]`: K toma la restricción del grupo siguiente.
        if not resto:
            _error_en(p, 1, R_GEN, f"Al parámetro de tipo '{nombre}' le falta la restricción.",
                      f"Escribe la restricción después del nombre: [{nombre} any].")
            restriccion = _tipo("any", p.lineno(1))
        else:
            restriccion = resto[0].hijos[0]
    p[0] = [_nodo("TypeParam", nombre, p[2].linea, [restriccion], rango=_rango(p, 2)), *resto]


def _tiene_tipo_claro(e: Nodo) -> bool:
    """True si la expresión solo puede ser un tipo (`([]int)`, `*(func())`), con la misma regla que el parser de Go."""
    if e.tipo in ("Type", "MapType"):
        return True
    return e.tipo in ("ParenExpr", "UnaryExpr", "BinaryExpr") and any(_tiene_tipo_claro(h) for h in e.hijos)


def _largo_a_tparams(e: Nodo) -> list[Nodo]:
    """El parámetro de tipo que se leyó como largo de un arreglo, o [] si es de verdad un largo.

    `[P ([]int)]` y `[P *(func()) | string]` no necesitan la coma final porque
    dentro hay algo que solo puede ser un tipo; `[P (C)]` es la llamada P(C).
    """
    partes = [e]
    while partes[-1].tipo == "BinaryExpr" and partes[-1].dato == "|":
        partes.append(partes[-1].hijos[0])
    primera = partes[-1]
    claro = any(_tiene_tipo_claro(x.hijos[1]) for x in partes[:-1]) or any(
        _tiene_tipo_claro(h) for h in primera.hijos if primera.tipo in ("CallExpr", "BinaryExpr"))
    nombre, restriccion = _expr_a_tparam(e) if claro else (None, None)
    return ([_nodo("TypeParam", nombre, e.linea, [restriccion], rango=_rango_nodo(e))]
            if nombre and restriccion else [])


def p_tparam_mixto(p):
    """tparam_mixto : expresion POR tipo_arg resto_union
                    | expresion O_BITS termino_solo_tipo resto_union
       termino_solo_tipo : TILDE tipo
                         | tipo_arg
       resto_union : resto_union O_BITS termino
                   | empty"""
    # `[P *struct{}]`, `[P *int | ~string]`: empieza como una expresión, pero
    # lo que sigue solo puede ser un tipo, así que es un parámetro de tipo.
    regla = p.slice[0].type
    if regla == "termino_solo_tipo":
        p[0] = p[1] if len(p) == 2 else _tipo("~" + _texto(p[2]), p.lineno(1), [p[2]], "tilde")
        return
    if regla == "resto_union":
        p[0] = [] if len(p) == 2 else p[1] + [p[3]]
        return
    if p.slice[2].type == "POR":
        nombre = p[1].dato if p[1].tipo == "Ident" else None
        restriccion = _tipo("*" + _texto(p[3]), p.lineno(2), [p[3]], "puntero", _rango(p, 2, 3))
    else:
        nombre, izq = _expr_a_tparam(p[1])
        restriccion = izq and _tipo(f"{_texto(izq)} | {_texto(p[3])}", p.lineno(2), [izq, p[3]], "union")
    if nombre is None or restriccion is None:
        _error_en(p, 2, R_GEN, "Los parámetros de tipo se escriben 'nombre restricción': [T any].",
                  "Revisa el primer parámetro entre los corchetes.")
        nombre, restriccion = "_", _tipo("any", p.lineno(2))
    for termino in p[4]:
        restriccion = _tipo(f"{_texto(restriccion)} | {_texto(termino)}", p.lineno(2), [restriccion, termino], "union")
    p[0] = [_nodo("TypeParam", nombre, p[1].linea, [restriccion])]


def _expr_a_tparam(e: Nodo) -> tuple[str | None, Nodo | None]:
    """Separa `P *C | D` (leído como expresión) en el nombre P y su restricción.

    Devuelve (nombre, None) para un nombre solo y (None, None) si la
    expresión no tiene la forma de un parámetro de tipo.
    """
    if e.tipo == "Ident":
        return e.dato, None
    if e.tipo == "CallExpr" and e.dato and "." not in e.dato and len(e.hijos) == 1 and e.hijos[0].tipo != "Ellipsis":
        # `[P (int),]` se leyó como la llamada P(int).
        tipo = _expr_a_tipo(e.hijos[0])
        # Los paréntesis son del tipo, no de una llamada.
        return (e.dato, _abarcar(tipo, (e.desde + 1, e.hasta))) if tipo is not None else (None, None)
    if e.tipo == "BinaryExpr" and e.dato == "*" and e.hijos[0].tipo == "Ident":
        base = _expr_a_tipo(e.hijos[1])
        if base is not None:
            return e.hijos[0].dato, _tipo("*" + _texto(base), e.linea, [base], "puntero", _tras(e.hijos[0], e))
    if e.tipo == "BinaryExpr" and e.dato == "|":
        nombre, izq = _expr_a_tparam(e.hijos[0])
        der = _expr_a_tipo(e.hijos[1])
        if nombre and izq is not None and der is not None:
            return nombre, _tipo(f"{_texto(izq)} | {_texto(der)}", e.linea, [izq, der], "union")
    return None, None


def _tras(izq: Nodo, e: Nodo) -> tuple[int, int]:
    """Rango de lo que sigue a `izq` dentro de la binaria `e`: en `P *C`, el tipo `*C`."""
    return izq.hasta + 1, e.hasta


def p_tparams_tipo(p):
    """tparams_tipo : ID restriccion_tipo
                    | tparams_tipo COMA grupo_tparam"""
    # Variante de `tparams` para `type T[...]` cuya restricción no puede
    # empezar como una expresión; los demás casos van por tparams_decl.
    if p.slice[1].type == "tparams_tipo":
        p[0] = p[1] + p[3]
    else:
        p[0] = [_nodo("TypeParam", p[1], p.lineno(1), [p[2]])]


def p_restriccion(p):
    """restriccion : termino
                   | restriccion O_BITS termino
       restriccion_tipo : termino_tipo
                        | restriccion_tipo O_BITS termino"""
    if len(p) == 2:
        p[0] = p[1]
    else:
        p[0] = _tipo(f"{_texto(p[1])} | {_texto(p[3])}", p.lineno(2), [p[1], p[3]], "union")


def p_termino(p):
    """termino : tipo
               | TILDE tipo
       termino_tipo : tipo_sin_ambiguedad
                    | slice_t
                    | arreglo_t
                    | TILDE tipo"""
    # ~T: cualquier tipo cuyo tipo subyacente sea T.
    p[0] = p[1] if len(p) == 2 else _tipo("~" + _texto(p[2]), p.lineno(1), [p[2]], "tilde")


# ===========================================================================
# Funciones y métodos (spec §Function declarations, §Method declarations)
# ===========================================================================

def p_decl_funcion(p):
    """decl_funcion : FUNC ID firma cuerpo_funcion
                    | FUNC ID CORCHETE_IZQ tparams coma_opc CORCHETE_DER firma cuerpo_funcion"""
    tparams = p[4] if len(p) == 9 else []
    firma, cuerpo = p[len(p) - 2], p[len(p) - 1]
    p[0] = _nodo("FuncDecl", p[2], p.lineno(1), [*tparams, *_hijos_firma(firma), *cuerpo])


def p_decl_metodo(p):
    """decl_metodo : FUNC parametros ID firma cuerpo_funcion
                   | FUNC parametros ID CORCHETE_IZQ tparams coma_opc CORCHETE_DER firma cuerpo_funcion"""
    # Desde Go 1.27 un método también puede tener parámetros de tipo propios.
    tparams = p[5] if len(p) == 10 else []
    receptores = p[2]["params"]
    if len(receptores) != 1:
        _error_en(p, 2, R_METODOS, "Un método tiene exactamente un receptor entre paréntesis.",
                  "Escribe el receptor así: func (p Persona) Nombre() { ... }")
    if receptores:
        r = receptores[0]
        receptor = _nodo("Receiver", r.dato, r.linea, r.hijos, rango=_rango_nodo(r))
    else:
        receptor = _nodo("Receiver", "", p.lineno(1), rango=_rango(p, 2))
    firma, cuerpo = p[len(p) - 2], p[len(p) - 1]
    p[0] = _nodo("MethodDecl", p[3], p.lineno(1), [receptor, *tparams, *_hijos_firma(firma), *cuerpo])


def p_cuerpo_funcion(p):
    """cuerpo_funcion : bloque
                      | empty"""
    # Sin cuerpo es una función implementada fuera de Go (spec §Function declarations).
    p[0] = [p[1]] if p[1] is not None else []


def p_firma(p):
    """firma : parametros %prec SIN_CONTINUAR
             | parametros resultado"""
    p[0] = {"params": p[1]["params"], "rango": p[1]["rango"], "resultado": p[2] if len(p) == 3 else None}


def p_resultado(p):
    """resultado : tipo_sin_paren
                 | parametros"""
    if isinstance(p[1], dict):
        p[0] = {"lista": p[1]["params"], "linea": p[1]["linea"], "rango": p[1]["rango"]}
    else:
        p[0] = {"tipo": p[1], "linea": p.lineno(1)}


def _hijos_firma(firma: dict) -> list[Nodo]:
    """Parámetros y resultados como los espera el semántico.

    Con un resultado sin paréntesis: Param sueltos y Results([tipo]); con
    resultados entre paréntesis: Params y Results con un hijo por resultado
    (Type, o Param si tienen nombre). Es la forma de los tres tipos de
    función del avance 2.
    """
    params, res = firma["params"], firma["resultado"]
    if res is None:
        return list(params)
    if "tipo" in res:
        return [*params, _nodo("Results", "", res["linea"], [res["tipo"]])]
    for r in res["lista"]:
        if getattr(r.hijos[0], "variadico", False):
            _error(r.linea, 1, R_PARAMS, "Un resultado no puede ser variádico (...T).",
                   "Devuelve un slice: func f() []int.")
    lista = [r if r.dato else r.hijos[0] for r in res["lista"]]
    return [_nodo("Params", "", params[0].linea if params else res["linea"], params, rango=firma["rango"]),
            _nodo("Results", "", res["linea"], lista, rango=res["rango"])]


def p_parametros(p):
    """parametros : PAREN_IZQ PAREN_DER
                  | PAREN_IZQ lista_param coma_opc PAREN_DER"""
    elementos = p[2] if len(p) == 5 else []
    p[0] = {"params": _agrupar_parametros(elementos), "linea": p.lineno(1), "rango": _rango(p, 1, len(p) - 1)}


def p_lista_param(p):
    """lista_param : param
                   | lista_param COMA param"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_param(p):
    """param : tipo
             | ID tipo_sin_corchete
             | ID PUNTOS_SUSPENSIVOS tipo
             | PUNTOS_SUSPENSIVOS tipo"""
    col = columna(_memoria.lexer.lexdata, p.lexpos(1))
    rango = _rango(p, 1)
    if len(p) == 2:
        p[0] = (None, p[1], p.lineno(1), col, rango)
    elif len(p) == 3 and p.slice[1].type == "ID":
        p[0] = (p[1], p[2], p.lineno(1), col, rango)
    elif len(p) == 3:
        p[0] = (None, _variadico(p[2], p.lineno(1), _rango(p, 1, 2)), p.lineno(1), col, rango)
    else:
        p[0] = (p[1], _variadico(p[3], p.lineno(2), _rango(p, 2, 3)), p.lineno(1), col, rango)


def p_param_corchete(p):
    """param : ID nombre_y_corchetes"""
    # `a []int`, `a [N]int` o el tipo genérico sin nombre `Lista[int]`.
    nombre, tipo = p[2]
    col = columna(_memoria.lexer.lexdata, p.lexpos(1))
    p[0] = (p[1] if nombre else None, tipo if nombre else _generico(p[1], tipo, p.lineno(1), _rango(p, 1, 2)),
            p.lineno(1), col, _rango(p, 1))


def p_nombre_y_corchetes(p):
    """nombre_y_corchetes : CORCHETE_IZQ CORCHETE_DER tipo
                          | CORCHETE_IZQ lista_indice coma_opc CORCHETE_DER tipo
                          | CORCHETE_IZQ lista_indice coma_opc CORCHETE_DER"""
    # Tras un nombre, '[' abre el tipo de ese nombre (slice o arreglo) o los
    # argumentos de un tipo genérico. Como go/parser, se decide al cerrar el
    # corchete: si sigue un tipo, el nombre era un nombre. Devuelve
    # (True, tipo) o (False, argumentos de tipo).
    linea = p.lineno(1)
    if len(p) == 4:
        t = _tipo("[]" + _texto(p[3]), linea, clase="slice", rango=_rango(p, 1, 3))
        t.elemento = p[3]
        p[0] = (True, t)
    elif len(p) == 6:
        if len(p[2]) != 1 or p[3] is not None:
            _error_en(p, 1, R_TIPOS, "La longitud de un arreglo es una sola expresión: [N]T.",
                      "Quita las comas entre los corchetes.")
        t = _tipo(f"[{_texto_expr(p[2][0])}]{_texto(p[5])}", linea, [p[5]], "arreglo",
                  _rango(p, 1, 5))
        t.largo = p[2][0]
        p[0] = (True, t)
    else:
        p[0] = (False, p[2])


def _expr_a_tipo(e: Nodo) -> Nodo | None:
    """Convierte una expresión leída donde iba un tipo (`int`, `*C`, `A | B`).

    Los argumentos de un genérico y las restricciones ambiguas se leen como
    expresiones; devuelve el nodo Type equivalente o None si no es un tipo.
    """
    if e.tipo in ("Type", "MapType"):
        return e
    if e.tipo == "Ident":
        t = _tipo(e.dato, e.linea, rango=_rango_nodo(e))
        t.es_nombre = True
        return t
    if e.tipo == "SelectorExpr" and not e.hijos:
        return _tipo(e.dato, e.linea, rango=_rango_nodo(e))
    if e.tipo == "ParenExpr":
        t = _expr_a_tipo(e.hijos[0])
        return t and _abarcar(t, _rango_nodo(e))
    if e.tipo == "UnaryExpr" and e.dato == "*":
        base = _expr_a_tipo(e.hijos[0])
        return _tipo("*" + _texto(base), e.linea, [base], "puntero", _rango_nodo(e)) if base else None
    if e.tipo == "BinaryExpr" and e.dato == "|":
        izq, der = _expr_a_tipo(e.hijos[0]), _expr_a_tipo(e.hijos[1])
        if izq and der:
            return _tipo(f"{_texto(izq)} | {_texto(der)}", e.linea, [izq, der], "union")
        return None
    if e.tipo == "IndexExpr":
        base = _nodo("Ident", e.dato, e.linea) if e.dato else e.hijos[0]
        args = e.hijos if e.dato else e.hijos[1:]
        if base.tipo in ("Ident", "SelectorExpr") and not base.hijos:
            return _generico(base.dato, args, e.linea, _rango_nodo(e))
    return None


def _generico(nombre: str, args: list[Nodo], linea: int, rango: tuple[int, int]) -> Nodo:
    """Type de un genérico instanciado (`Lista[int]`) a partir de sus argumentos."""
    tipos = []
    for a in args:
        t = _expr_a_tipo(a)
        if t is None:
            _error(a.linea, 1, R_GEN, f"'{_texto_expr(a)}' no es un tipo: entre los corchetes de "
                               f"'{nombre}[...]' van tipos.",
                   "Escribe tipos como argumentos: Lista[int], Par[string, bool].")
            t = _tipo(_texto_expr(a), a.linea, rango=_rango_nodo(a))
        tipos.append(t)
    return _tipo(f"{nombre}[{', '.join(_texto(t) for t in tipos)}]", linea, tipos, "generico", rango)


def _variadico(tipo: Nodo, linea: int, rango: tuple[int, int]) -> Nodo:
    """Tipo de un parámetro variádico `...T`."""
    t = _tipo("..." + _texto(tipo), linea, [tipo], "variadico", rango)
    t.variadico = True
    return t


def _agrupar_parametros(elementos: list) -> list[Nodo]:
    """Convierte los elementos leídos en un Param por nombre.

    `(a, b int)` llega como [a, b int]: `a` se leyó como tipo y es un nombre
    que toma el tipo del siguiente elemento con nombre. Sin ningún nombre, todos
    son tipos (`func(int, string)`). Mezclar las dos formas es un error.
    """
    if not any(nombre for nombre, *_ in elementos):
        params = [_nodo("Param", "", l, [t], rango=r) for _, t, l, _, r in elementos]
    else:
        params, pendientes = [], []
        for nombre, tipo, linea, col, rango in elementos:
            if nombre is None:
                if getattr(tipo, "es_nombre", False):
                    pendientes.append((tipo.dato, linea, col, rango))
                else:
                    _error(linea, col, R_PARAMS, f"Falta el nombre del parámetro de tipo '{_texto(tipo)}': "
                                       "si un parámetro tiene nombre, todos lo necesitan.",
                           "Ponle nombre a cada parámetro (a int, b string) o quítaselo a todos.")
                continue
            params += [_nodo("Param", n, l, [tipo], rango=r) for n, l, _, r in pendientes]
            pendientes = []
            params.append(_nodo("Param", nombre, linea, [tipo], rango=rango))
        for n, l, c, _ in pendientes:
            _error(l, c, R_PARAMS, f"Al parámetro '{n}' le falta el tipo.",
                   f"Escribe el tipo después del nombre: {n} int.")
    for param in params[:-1]:
        if getattr(param.hijos[0], "variadico", False):
            _error(param.linea, 1, R_PARAMS, "Solo el último parámetro puede ser variádico (...T).",
                   "Mueve el parámetro con '...' al final de la lista.")
    return params


# ===========================================================================
# Tipos (spec §Types)
# ===========================================================================

def p_tipo(p):
    """tipo : tipo_sin_paren
            | PAREN_IZQ tipo PAREN_DER"""
    if len(p) == 2:
        p[0] = p[1]
    else:
        p[0] = _entre_parentesis(p)
        p[0].es_nombre = False  # `(x)` es un tipo: no puede nombrar un parámetro


def _entre_parentesis(p) -> Nodo:
    """El tipo de `( tipo )`, que pasa a cubrir también los paréntesis."""
    return _abarcar(p[2], _rango(p, 1, 3))


def p_tipo_sin_paren(p):
    """tipo_sin_paren : nombre_tipo
                      | tipo_generico
                      | tipo_literal
       tipo_sin_corchete : nombre_tipo
                         | tipo_generico
                         | map_t
                         | struct_t
                         | tipo_interfaz
                         | tipo_func
                         | tipo_chan
                         | tipo_puntero
                         | PAREN_IZQ tipo PAREN_DER
       tipo_sin_ambiguedad : nombre_tipo
                           | tipo_generico
                           | map_t
                           | struct_t
                           | tipo_interfaz
                           | tipo_func
                           | tipo_chan"""
    p[0] = p[1] if len(p) == 2 else _entre_parentesis(p)


def p_nombre_tipo(p):
    """nombre_tipo : ID %prec SIN_CONTINUAR"""
    p[0] = _tipo(p[1], p.lineno(1))
    # Un nombre suelto en una lista de parámetros puede ser el nombre de uno.
    p[0].es_nombre = True


def p_nombre_tipo_calificado(p):
    """nombre_tipo : ID PUNTO ID"""
    p[0] = _tipo(f"{p[1]}.{p[3]}", p.lineno(1))


def p_tipo_generico(p):
    """tipo_generico : nombre_tipo CORCHETE_IZQ lista_tipos coma_opc CORCHETE_DER"""
    p[0] = _tipo(f"{_texto(p[1])}[{', '.join(_texto(t) for t in p[3])}]", p.lineno(1), p[3], "generico")


def p_lista_tipos(p):
    """lista_tipos : tipo
                   | lista_tipos COMA tipo"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_tipo_literal(p):
    """tipo_literal : tipo_compuesto
                    | tipo_interfaz
                    | tipo_func
                    | tipo_chan
                    | tipo_puntero
       tipo_compuesto : arreglo_t
                      | slice_t
                      | map_t
                      | struct_t"""
    p[0] = p[1]


def p_arreglo_t(p):
    """arreglo_t : CORCHETE_IZQ expresion CORCHETE_DER tipo"""
    p[0] = _tipo(f"[{_texto_expr(p[2])}]{_texto(p[4])}", p.lineno(1), [p[4]], "arreglo")
    p[0].largo = p[2]


def p_slice_t(p):
    """slice_t : CORCHETE_IZQ CORCHETE_DER tipo"""
    # Sin hijos, como en el avance 2: el texto ya dice el tipo del elemento.
    p[0] = _tipo("[]" + _texto(p[3]), p.lineno(1), clase="slice")
    p[0].elemento = p[3]


def p_map_t(p):
    """map_t : MAP CORCHETE_IZQ tipo CORCHETE_DER tipo"""
    p[0] = _nodo("MapType", "map", p.lineno(1), [p[3], p[5]])


def p_tipo_puntero(p):
    """tipo_puntero : POR tipo"""
    p[0] = _tipo("*" + _texto(p[2]), p.lineno(1), [p[2]], "puntero")


def p_tipo_func(p):
    """tipo_func : FUNC firma"""
    p[0] = _tipo("func" + _texto_firma(p[2]), p.lineno(1), clase="func")
    # Sin hijos, como antes; el semántico lee la firma con la forma de FuncDecl.
    p[0].firma = _hijos_firma(p[2])


def _texto_firma(firma: dict) -> str:
    """Texto de una firma: `(int, string) bool`."""
    params = ", ".join(_texto(par.hijos[0]) for par in firma["params"])
    res = firma["resultado"]
    if res is None:
        return f"({params})"
    if "tipo" in res:
        return f"({params}) {_texto(res['tipo'])}"
    return f"({params}) ({', '.join(_texto(r.hijos[0]) for r in res['lista'])})"


def p_tipo_chan(p):
    """tipo_chan : CHAN tipo_elemento_chan
                 | CHAN FLECHA tipo
                 | FLECHA CHAN tipo"""
    # `chan <-chan int` es chan<- (chan int): '<-' va con el chan de la
    # izquierda (spec §Channel types). Por eso el elemento de un `chan` sin
    # flecha no puede empezar con '<-' salvo entre paréntesis.
    if len(p) == 3:
        texto = "chan " + _texto(p[2])
    elif p.slice[1].type == "CHAN":
        texto = "chan<- " + _texto(p[3])
    else:
        texto = "<-chan " + _texto(p[3])
    p[0] = _tipo(texto, p.lineno(1), [p[len(p) - 1]], "chan")


def p_tipo_elemento_chan(p):
    """tipo_elemento_chan : nombre_tipo
                          | tipo_generico
                          | tipo_compuesto
                          | tipo_interfaz
                          | tipo_func
                          | tipo_puntero
                          | tipo_chan_con_chan
                          | PAREN_IZQ tipo PAREN_DER
       tipo_chan_con_chan : CHAN tipo_elemento_chan
                          | CHAN FLECHA tipo"""
    if p.slice[0].type == "tipo_chan_con_chan":
        p_tipo_chan(p)
    else:
        p[0] = p[1] if len(p) == 2 else _entre_parentesis(p)


def p_llave(p):
    """llave : LLAVE_IZQ
             | LLAVE_CUERPO"""
    # Donde no hay ambigüedad con el cuerpo de un if/for/switch (ver encabezado).
    p[0] = p[1]


def p_struct_t(p):
    """struct_t : STRUCT llave campos LLAVE_DER"""
    texto = "struct{" + "; ".join(f"{c.dato} {_texto(c.hijos[0])}".strip() for c in p[3]) + "}"
    p[0] = _tipo(texto, p.lineno(1), p[3], "struct")
    p[0].es_struct = True


def p_campos(p):
    """campos : lista_campos
              | lista_campos PUNTO_COMA
              | empty"""
    p[0] = p[1] or []


def p_lista_campos(p):
    """lista_campos : campo
                    | lista_campos PUNTO_COMA campo"""
    p[0] = p[1] if len(p) == 2 else p[1] + p[3]


def p_campo(p):
    """campo : ID tipo_sin_corchete tag
             | ID COMA lista_ids tipo tag"""
    nombres = [(p[1], p.lineno(1), _rango(p, 1))] + (p[3] if len(p) == 6 else [])
    tipo, tag = p[len(p) - 2], p[len(p) - 1]
    p[0] = [_nodo("Field", n, l, [tipo, *tag], rango=r) for n, l, r in nombres]


def p_campo_corchete(p):
    """campo : ID nombre_y_corchetes tag"""
    # `a [N]int` o el campo embebido genérico `Lista[int]` (ver nombre_y_corchetes).
    nombre, tipo = p[2]
    if nombre:
        p[0] = [_nodo("Field", p[1], p.lineno(1), [tipo, *p[3]])]
    else:
        p[0] = [_nodo("Field", p[1], p.lineno(1),
                      [_generico(p[1], tipo, p.lineno(1), _rango(p, 1, 2)), *p[3]])]
        p[0][0].embebido = True


def p_campo_embebido(p):
    """campo : nombre_tipo tag
             | tipo_generico tag
             | POR nombre_tipo tag
             | POR tipo_generico tag"""
    # El nombre de un campo embebido es el de su tipo.
    tipo = p[1] if len(p) == 3 else _tipo("*" + _texto(p[2]), p.lineno(1), [p[2]], "puntero", _rango(p, 1, 2))
    nombre = _texto(p[len(p) - 2]).split("[")[0].split(".")[-1]
    p[0] = [_nodo("Field", nombre, p.lineno(1), [tipo, *p[len(p) - 1]])]
    # `A A` (campo A de tipo A) y `A` (embebido) quedan iguales en el árbol: esta marca los distingue.
    p[0][0].embebido = True


def p_tag(p):
    """tag : CADENA
           | empty"""
    p[0] = [_nodo("Tag", p[1], p.lineno(1))] if p[1] is not None else []


def p_tipo_interfaz(p):
    """tipo_interfaz : INTERFACE llave elementos_interfaz LLAVE_DER"""
    texto = "interface{" + "; ".join(_texto(e) for e in p[3]) + "}"
    p[0] = _tipo(texto, p.lineno(1), p[3], "interfaz")


def p_elementos_interfaz(p):
    """elementos_interfaz : lista_elementos_interfaz
                          | lista_elementos_interfaz PUNTO_COMA
                          | empty"""
    p[0] = p[1] or []


def p_lista_elementos_interfaz(p):
    """lista_elementos_interfaz : elemento_interfaz
                                | lista_elementos_interfaz PUNTO_COMA elemento_interfaz"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_elemento_interfaz(p):
    """elemento_interfaz : ID firma
                         | restriccion"""
    if len(p) == 3:
        p[0] = _nodo("Method", p[1] + _texto_firma(p[2]), p.lineno(1), _hijos_firma(p[2]))
    else:
        p[0] = p[1]


# ===========================================================================
# Expresiones (spec §Expressions, §Operators)
# ===========================================================================

def p_expresion(p):
    """expresion : unaria"""
    p[0] = p[1]


def p_expresion_binaria(p):
    """expresion : expresion OR expresion
                 | expresion AND expresion
                 | expresion IGUAL expresion
                 | expresion DISTINTO expresion
                 | expresion MENOR expresion
                 | expresion MENOR_IGUAL expresion
                 | expresion MAYOR expresion
                 | expresion MAYOR_IGUAL expresion
                 | expresion MAS expresion
                 | expresion MENOS expresion
                 | expresion O_BITS expresion
                 | expresion XOR expresion
                 | expresion POR expresion
                 | expresion DIVIDIDO expresion
                 | expresion MODULO expresion
                 | expresion DESPL_IZQ expresion
                 | expresion DESPL_DER expresion
                 | expresion AMPERSAND expresion
                 | expresion Y_NO expresion"""
    # La tabla `precedence` del final ordena los cinco niveles.
    p[0] = _nodo("BinaryExpr", p[2], p.lineno(2), [p[1], p[3]])


def p_unaria(p):
    """unaria : primaria
              | MAS unaria
              | MENOS unaria
              | NOT unaria
              | XOR unaria
              | POR unaria
              | AMPERSAND unaria
              | FLECHA unaria"""
    # Los unarios están por encima de todos los binarios: una regla aparte
    # evita depender de %prec.
    p[0] = p[1] if len(p) == 2 else _nodo("UnaryExpr", p[1], p.lineno(1), [p[2]])


def p_primaria(p):
    """primaria : operando
                | conversion"""
    p[0] = p[1]


def p_operando_literal(p):
    """operando : ENTERO
                | DECIMAL
                | IMAGINARIO
                | RUNA
                | CADENA"""
    p[0] = _nodo("BasicLit", p[1], p.lineno(1))


def p_operando_nombre(p):
    """operando : ID %prec SIN_CONTINUAR"""
    # El %prec resuelve `type T[S []E]`: tras `[S` un '[' abre la restricción
    # del parámetro S, no un índice (que no sería una longitud constante).
    # true, false, int, float64... son identificadores predeclarados: como
    # operando son un Ident, así `float64(x)` es una llamada (como en go/ast).
    p[0] = _nodo("Ident", p[1], p.lineno(1))


def p_operando_paren(p):
    """operando : PAREN_IZQ expresion PAREN_DER
                | PAREN_IZQ tipo_arg PAREN_DER"""
    p[0] = _nodo("ParenExpr", "()", p.lineno(1), [p[2]])


def p_operando_compuesto(p):
    """operando : literal_compuesto
                | func_literal"""
    p[0] = p[1]


def p_conversion(p):
    """conversion : tipo_conversion PAREN_IZQ expresion coma_opc PAREN_DER
       tipo_conversion : tipo_compuesto
                       | tipo_interfaz
                       | tipo_func
                       | tipo_chan"""
    # `func()(x)` lee (x) como resultados; con un resultado escrito, `func() int(x)`
    # ya no es ambiguo (spec §Conversions).
    if len(p) == 2:
        p[0] = p[1]
    else:
        p[0] = _nodo("CallExpr", "", p.lineno(1), [_nodo("Fun", "", p.lineno(1), [p[1]]), p[3]])


def p_tipo_arg(p):
    """tipo_arg : tipo_compuesto
                | tipo_interfaz
                | tipo_func
                | tipo_chan
                | puntero_arg"""
    # Un tipo que no empieza con un nombre, donde Go acepta tipos además de
    # expresiones: make([]int, 3), new(func()), ([]int)(x), f[[]int].
    p[0] = p[1]


def p_puntero_arg(p):
    """puntero_arg : POR tipo_arg"""
    # *[]int, **struct{}...: un puntero a un tipo que no es un nombre. `*T`
    # con T un nombre se lee como la expresión `*T`, como hace go/parser.
    p[0] = _tipo("*" + _texto(p[2]), p.lineno(1), [p[2]], "puntero")


def p_selector(p):
    """primaria : primaria PUNTO ID"""
    if p[1].tipo == "Ident":
        # Forma del avance 2: `e.nombre` en un solo nodo.
        p[0] = _nodo("SelectorExpr", f"{p[1].dato}.{p[3]}", p[1].linea)
    else:
        p[0] = _nodo("SelectorExpr", "." + p[3], p.lineno(2), [p[1]])


def p_expresion_metodo_literal(p):
    """primaria : struct_t PUNTO ID
                | tipo_interfaz PUNTO ID"""
    # interface{ M() }.M: el receptor de una expresión de método puede ser un tipo literal.
    p[0] = _nodo("SelectorExpr", "." + p[3], p.lineno(2), [p[1]])


def p_asercion_tipo(p):
    """primaria : primaria PUNTO PAREN_IZQ tipo PAREN_DER"""
    p[0] = _nodo("TypeAssertExpr", f".({_texto(p[4])})", p.lineno(2), [p[1], p[4]])


def p_guarda_type_switch(p):
    """primaria : primaria PUNTO PAREN_IZQ TYPE PAREN_DER"""
    p[0] = _nodo("TypeAssertExpr", ".(type)", p.lineno(2), [p[1]])
    p[0].columna_guarda = columna(_memoria.lexer.lexdata, p.lexpos(2))
    _guardas.append(p[0])


def p_indice(p):
    """primaria : primaria CORCHETE_IZQ lista_indice coma_opc CORCHETE_DER"""
    # Varios índices solo tienen sentido al instanciar un genérico: Par[string, int].
    if p[1].tipo == "Ident" and len(p[3]) == 1:
        p[0] = _nodo("IndexExpr", p[1].dato, p[1].linea, p[3])
    else:
        p[0] = _nodo("IndexExpr", "", p.lineno(2), [p[1], *p[3]])


def p_lista_indice(p):
    """lista_indice : elemento_indice
                    | lista_indice COMA elemento_indice
       elemento_indice : expresion
                       | tipo_arg"""
    if p.slice[0].type == "elemento_indice":
        p[0] = p[1]
    else:
        p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_rebanado(p):
    """primaria : primaria CORCHETE_IZQ expresion_opc DOS_PUNTOS expresion_opc CORCHETE_DER
                | primaria CORCHETE_IZQ expresion_opc DOS_PUNTOS expresion DOS_PUNTOS expresion CORCHETE_DER"""
    # a[lo:hi] y a[lo:hi:max]; en la forma de tres índices, hi y max son obligatorios.
    partes = [p[3], p[5]] if len(p) == 7 else [p[3], p[5], p[7]]
    linea = p.lineno(2)
    hijos = [p[1], *[x if x is not None else _nodo("Empty", "", linea) for x in partes]]
    p[0] = _nodo("SliceExpr", "[:]" if len(p) == 7 else "[::]", linea, hijos)


def p_expresion_opc(p):
    """expresion_opc : expresion
                     | empty"""
    p[0] = p[1]


def p_llamada(p):
    """primaria : primaria PAREN_IZQ argumentos PAREN_DER"""
    p[0] = _llamada(p[1], p[3], p.lineno(2))


def _llamada(fun: Nodo, args: list[Nodo], linea: int) -> Nodo:
    """CallExpr con el nombre de la función en `dato` (`f`, `fmt.Println`), como en el avance 2.

    Si lo llamado no es un nombre (`f()()`, `a.b.c()`, `(*T)(p)`), va como
    primer hijo dentro de un nodo Fun y `dato` queda vacío.
    """
    if fun.tipo == "Ident" or (fun.tipo == "SelectorExpr" and not fun.hijos):
        return _nodo("CallExpr", fun.dato, fun.linea, args)
    return _nodo("CallExpr", "", linea, [_nodo("Fun", "", fun.linea, [fun]), *args])


def p_argumentos(p):
    """argumentos : lista_args coma_opc
                  | lista_args PUNTOS_SUSPENSIVOS coma_opc
                  | empty"""
    if p[1] is None:
        p[0] = []
    elif len(p) == 4:
        # f(xs...): el último argumento se pasa como la lista variádica.
        ultimo = p[1][-1]
        p[0] = p[1][:-1] + [_nodo("Ellipsis", "...", ultimo.linea, [ultimo],
                                rango=_unir(_rango_nodo(ultimo), _rango(p, 2)))]
    else:
        p[0] = p[1]


def p_lista_args(p):
    """lista_args : arg
                  | lista_args COMA arg
       arg : expresion
           | tipo_arg"""
    if p.slice[0].type == "arg":
        p[0] = p[1]
    else:
        p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_lista_expr(p):
    """lista_expr : expresion
                  | lista_expr COMA expresion"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_func_literal(p):
    """func_literal : FUNC firma llave lista_sentencias LLAVE_DER"""
    cuerpo = _nodo("Block", "", p.lineno(3), _sin_nulos(p[4]), rango=_rango(p, 3, 5))
    cuerpo.linea_fin = p.lineno(5)
    p[0] = _nodo("FuncLit", "func", p.lineno(1), [*_hijos_firma(p[2]), cuerpo])


# ===========================================================================
# Literales compuestos (spec §Composite literals)
# ===========================================================================

def p_literal_compuesto(p):
    """literal_compuesto : tipo_compuesto llave cuerpo_literal LLAVE_DER"""
    p[0] = _literal(p[1], p[3])


def p_literal_arreglo_implicito(p):
    """literal_compuesto : CORCHETE_IZQ PUNTOS_SUSPENSIVOS CORCHETE_DER tipo llave cuerpo_literal LLAVE_DER"""
    # [...]T{...}: el tamaño es la cantidad de elementos.
    p[0] = _nodo("ArrayLit", f"[...]{_texto(p[4])}", p.lineno(1), [p[4], *p[6]])
    p[0].tipo_lit = None


def p_literal_con_nombre(p):
    """primaria : primaria LLAVE_IZQ cuerpo_literal LLAVE_DER"""
    # Persona{...}, pkg.T{...} o Lista[int]{...}: se lee la expresión y se
    # revisa que sea un nombre de tipo.
    base = p[1]
    if base.tipo == "IndexExpr" and base.dato:
        texto = f"{base.dato}[{', '.join(_texto_expr(h) for h in base.hijos)}]"
    elif base.tipo == "IndexExpr" and base.hijos[0].tipo in ("Ident", "SelectorExpr") and not base.hijos[0].hijos:
        texto = f"{base.hijos[0].dato}[{', '.join(_texto_expr(h) for h in base.hijos[1:])}]"
    elif base.tipo == "Ident" or (base.tipo == "SelectorExpr" and not base.hijos):
        texto = base.dato
    else:
        texto = ""
        _error_en(p, 2, R_LIT, "Antes de '{' tiene que ir el tipo del literal (Persona{...}, []int{...}).",
                  "Revisa la expresión antes de '{'; si es el cuerpo de un bloque, falta un salto de línea o un ';'.")
    p[0] = _nodo("CompositeLit", texto, base.linea, p[3])
    # La expresión del tipo (Persona, pkg.T, Lista[int]) para el semántico.
    p[0].base = base


def _literal(tipo: Nodo, elementos: list[Nodo]) -> Nodo:
    """Nodo del literal según su tipo, con la forma del avance 2.

    []T → CompositeLit("[]T", valores); [N]T → ArrayLit("[N]T", [T, valores]);
    map[K]V → MapLit([K, V, KeyValue...]); struct{...} → CompositeLit.
    """
    if tipo.tipo == "MapType":
        nodo = _nodo("MapLit", "", tipo.linea, [*tipo.hijos, *elementos])
    elif tipo.dato.startswith("[]"):
        nodo = _nodo("CompositeLit", tipo.dato, tipo.linea, elementos)
    elif tipo.dato.startswith("["):
        nodo = _nodo("ArrayLit", tipo.dato, tipo.linea, [tipo.hijos[0], *elementos])
    else:
        nodo = _nodo("CompositeLit", tipo.dato, tipo.linea, elementos)
    # El nodo del tipo completo, que el texto de `dato` no trae (struct en línea, longitud).
    nodo.tipo_lit = tipo
    return nodo


def p_cuerpo_literal(p):
    """cuerpo_literal : lista_elementos coma_opc
                      | empty"""
    p[0] = p[1] or []


def p_lista_elementos(p):
    """lista_elementos : elemento
                       | lista_elementos COMA elemento"""
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_elemento(p):
    """elemento : valor_elemento
                | valor_elemento DOS_PUNTOS valor_elemento"""
    p[0] = p[1] if len(p) == 2 else _nodo("KeyValue", ":", p.lineno(2), [p[1], p[3]])


def p_valor_elemento(p):
    """valor_elemento : expresion
                      | LLAVE_IZQ cuerpo_literal LLAVE_DER"""
    # {...} sin tipo: dentro de [][]int{{1}, {2}} el tipo se deduce del de afuera.
    p[0] = p[1] if len(p) == 2 else _nodo("CompositeLit", "", p.lineno(1), p[2])


# ===========================================================================
# Sentencias (spec §Statements)
# ===========================================================================

def p_bloque(p):
    """bloque : LLAVE_IZQ lista_sentencias LLAVE_DER"""
    p[0] = _nodo("Block", "", p.lineno(1), _sin_nulos(p[2]))
    p[0].linea_fin = p.lineno(3)  # para señalar la '}' (por ejemplo, el return que falta al final)


def p_lista_sentencias(p):
    """lista_sentencias : sentencia_o_vacia
                        | lista_sentencias PUNTO_COMA sentencia_o_vacia"""
    # Go separa las sentencias con ';' (escrito o insertado al final de la
    # línea); la última no lo necesita antes de '}' y uno de más es una
    # sentencia vacía. Si falta, p_error lo explica.
    p[0] = [p[1]] if len(p) == 2 else p[1] + [p[3]]


def p_sentencia_o_vacia(p):
    """sentencia_o_vacia : sentencia
                         | empty"""
    p[0] = p[1]


def p_sentencia(p):
    """sentencia : declaracion
                 | bloque
                 | sentencia_if
                 | sentencia_switch
                 | sentencia_select
                 | sentencia_for"""
    p[0] = p[1]


def p_sentencia_simple_suelta(p):
    """sentencia : sentencia_simple"""
    _validar_sentencia_simple(p, 1)
    p[0] = p[1]


_ultimo_token_error = None


def _nodo_error(p) -> Nodo:
    """Nodo que deja la recuperación de errores; p_error ya registró el mensaje."""
    global _ultimo_token_error
    token = _memoria.actual if _memoria else None
    # Si se recupera dos veces en el mismo token, se lo trata como ';' para
    # avanzar y no repetir el error.
    if token is not None and token is _ultimo_token_error:
        token.type = "PUNTO_COMA"
    _ultimo_token_error = token
    return _nodo("Error", "", p.lineno(1), error="syn")


def p_sentencia_error(p):
    """sentencia : error"""
    p[0] = _nodo_error(p)


def p_sentencia_simple(p):
    """sentencia_simple : expresion"""
    p[0] = p[1]


def p_envio(p):
    """sentencia_simple : expresion FLECHA expresion"""
    p[0] = _nodo("SendStmt", "<-", p.lineno(2), [p[1], p[3]])


def p_incremento(p):
    """sentencia_simple : expresion INCREMENTO
                        | expresion DECREMENTO"""
    # En Go son sentencias, no expresiones: no existe `y = x++`.
    p[0] = _nodo("IncDecStmt", p[2], p[1].linea, [p[1]])


def p_asignacion(p):
    """sentencia_simple : lista_expr op_asignacion lista_expr"""
    izq, op, der = p[1], p[2], p[3]
    if op != "=" and (len(izq) > 1 or len(der) > 1):
        _error_en(p, 2, R_ASIGS, f"La asignación '{op}' admite un solo valor a cada lado.",
                  f"Escribe una asignación por variable: x {op} 1.")
    if len(izq) == 1 and len(der) == 1 and izq[0].tipo == "Ident":
        # Forma del avance 2: [Ident, valor].
        p[0] = _nodo("AssignStmt", op, izq[0].linea, [izq[0], der[0]])
    else:
        p[0] = _nodo("AssignStmt", op, izq[0].linea, [_nodo("Lhs", "", izq[0].linea, izq),
                                                     _nodo("Rhs", "", der[0].linea, der)])


def p_op_asignacion(p):
    """op_asignacion : ASIGNA
                     | MAS_ASIGNA
                     | MENOS_ASIGNA
                     | POR_ASIGNA
                     | DIV_ASIGNA
                     | MOD_ASIGNA
                     | Y_ASIGNA
                     | O_ASIGNA
                     | XOR_ASIGNA
                     | DESPL_IZQ_ASIGNA
                     | DESPL_DER_ASIGNA
                     | Y_NO_ASIGNA"""
    p[0] = p[1]


def p_declaracion_corta(p):
    """sentencia_simple : lista_expr ASIGNA_CORTA lista_expr"""
    p[0] = _declaracion_corta(p, p[1], p[3])


def _declaracion_corta(p, izq: list[Nodo], der: list[Nodo]) -> Nodo:
    """ShortVarDecl; a la izquierda de ':=' solo van nombres."""
    for e in izq:
        if e.tipo != "Ident":
            _error_en(p, 2, R_CORTA, "A la izquierda de ':=' solo van nombres de variables nuevas.",
                      "Para guardar en un índice o un campo usa '=': m[k] = v.")
            break
    if len(izq) == 1 and len(der) == 1:
        return _nodo("ShortVarDecl", ":=", izq[0].linea, [izq[0], der[0]])
    return _nodo("ShortVarDecl", ":=", izq[0].linea, [_nodo("Names", "", izq[0].linea, izq),
                                                     _nodo("Values", "", der[0].linea, der)])


def _validar_sentencia_simple(p, i: int) -> None:
    """Una expresión sola como sentencia tiene que ser una llamada o una recepción.

    Go la rechaza porque su valor se pierde (`x + 1` no hace nada).
    """
    nodo = p[i]
    while nodo is not None and nodo.tipo == "ParenExpr":
        nodo = nodo.hijos[0]
    if nodo is None or nodo.tipo in ("CallExpr", "SendStmt", "IncDecStmt", "AssignStmt",
                                     "ShortVarDecl", "Error"):
        return
    if nodo.tipo == "UnaryExpr" and nodo.dato == "<-":
        return
    _error_en(p, i, R_EFECTO, "Esta expresión sola no hace nada: su valor no se guarda ni se usa.",
              "Guarda el valor en una variable (x := ...), úsalo en otra instrucción "
              "o, si querías llamar a una función, agrega los paréntesis: f().")


def p_sentencia_etiquetada(p):
    """sentencia : ID DOS_PUNTOS sentencia_o_vacia"""
    hijos = [p[3]] if p[3] is not None and not isinstance(p[3], list) else _sin_nulos([p[3]])
    p[0] = _nodo("LabeledStmt", p[1], p.lineno(1), hijos)


def p_go_defer(p):
    """sentencia : GO expresion
                 | DEFER expresion"""
    if p[2].tipo != "CallExpr":
        _error_en(p, 2, R_GO_DEFER, f"Después de '{p[1]}' va una llamada a función.",
                  f"Escribe la llamada completa: {p[1]} f(x).")
    p[0] = _nodo("GoStmt" if p[1] == "go" else "DeferStmt", p[1], p.lineno(1), [p[2]])


def p_return(p):
    """sentencia : RETURN
                 | RETURN lista_expr"""
    # Que la cantidad coincida con la firma lo revisa el semántico. Tras
    # `return` sin valor, el salto de línea inserta ';', así que la línea
    # siguiente nunca se toma como su valor.
    p[0] = _nodo("ReturnStmt", "", p.lineno(1), p[2] if len(p) == 3 else [])


def p_salto(p):
    """sentencia : BREAK
                 | CONTINUE
                 | FALLTHROUGH
                 | BREAK ID
                 | CONTINUE ID
                 | GOTO ID"""
    hijos = [_nodo("Label", p[2], p.lineno(2), rango=_rango(p, 2))] if len(p) == 3 else []
    p[0] = _nodo("BranchStmt", p[1], p.lineno(1), hijos)


# ===========================================================================
# Control de flujo: if, switch, select y for (spec §If, §Switch, §Select, §For)
# ===========================================================================

def p_cuerpo(p):
    """cuerpo : LLAVE_CUERPO fin_cabecera lista_sentencias LLAVE_DER"""
    p[0] = _nodo("Block", "", p.lineno(1), _sin_nulos(p[3]))


def p_fin_cabecera(p):
    """fin_cabecera : empty"""
    # El parser entró al cuerpo: desde aquí una '{' vuelve a ser LLAVE_IZQ.
    _memoria.fin_cabecera()


def p_simple_opc(p):
    """simple_opc : sentencia_simple
                  | empty"""
    p[0] = p[1]


def p_sentencia_if(p):
    """sentencia_if : IF expresion cuerpo else_opc
                    | IF simple_opc PUNTO_COMA expresion cuerpo else_opc"""
    if len(p) == 5:
        hijos = [p[2], p[3]]
    else:
        hijos = [_inicio(p, 2), p[4], p[5]]
    p[0] = _nodo("IfStmt", "", p.lineno(1), hijos + ([p[len(p) - 1]] if p[len(p) - 1] else []))


def p_else_opc(p):
    """else_opc : ELSE sentencia_if
                | ELSE bloque
                | empty"""
    p[0] = p[2] if len(p) == 3 else None


def _inicio(p, i: int) -> Nodo:
    """Nodo Init con la sentencia inicial de un if/switch/for (o vacío)."""
    if p[i] is not None:
        _validar_sentencia_simple(p, i)
        return _nodo("Init", "", p[i].linea, [p[i]])
    return _nodo("Init", "", p.lineno(1))


def p_sentencia_switch(p):
    """sentencia_switch : SWITCH simple_opc cuerpo_switch
                        | SWITCH simple_opc PUNTO_COMA simple_opc cuerpo_switch"""
    inicio = _inicio(p, 2) if len(p) == 6 else None
    etiqueta = p[len(p) - 2]
    clausulas = p[len(p) - 1]
    linea = p.lineno(1)
    guarda = _guarda_type_switch(etiqueta)
    if guarda is not None:
        p[0] = _nodo("TypeSwitchStmt", "", linea, [*([inicio] if inicio else []), guarda, *clausulas])
        return
    if etiqueta is not None and etiqueta.tipo in ("SendStmt", "IncDecStmt", "AssignStmt", "ShortVarDecl"):
        _error_en(p, len(p) - 2, R_CTRL, "Después de 'switch' va una expresión, no una sentencia.",
                  "Si es la sentencia inicial, sepárala con ';': switch x := f(); x { ... }")
    tag = etiqueta if etiqueta is not None else _nodo("Empty", "", linea)
    p[0] = _nodo("SwitchStmt", "", linea, [*([inicio] if inicio else []), tag, *clausulas])


def _guarda_type_switch(nodo):
    """Si `nodo` es `x.(type)` o `v := x.(type)`, devuelve el nodo TypeSwitchGuard."""
    if nodo is None:
        return None
    if nodo.tipo == "TypeAssertExpr" and nodo.dato == ".(type)":
        _guardas.remove(nodo)
        return _nodo("TypeSwitchGuard", "", nodo.linea, [nodo.hijos[0]], rango=_rango_nodo(nodo))
    if (nodo.tipo == "ShortVarDecl" and nodo.hijos[0].tipo == "Ident"
            and nodo.hijos[1].tipo == "TypeAssertExpr" and nodo.hijos[1].dato == ".(type)"):
        _guardas.remove(nodo.hijos[1])
        return _nodo("TypeSwitchGuard", nodo.hijos[0].dato, nodo.linea, [nodo.hijos[1].hijos[0]],
                     rango=_rango_nodo(nodo))
    return None


def p_cuerpo_switch(p):
    """cuerpo_switch : LLAVE_CUERPO fin_cabecera clausulas LLAVE_DER"""
    p[0] = p[3]


def p_clausulas(p):
    """clausulas : clausulas clausula
                 | empty"""
    p[0] = [] if len(p) == 2 else _agregar_clausula(p[1], p[2])


def _agregar_clausula(anteriores: list[Nodo], nueva: Nodo) -> list[Nodo]:
    """Agrega un case/default; el ';' de la sentencia anterior solo se omite antes de '}' (spec §Semicolons)."""
    if anteriores and anteriores[-1].sin_separador:
        _error(nueva.linea, nueva.columna, R_PUNTOYCOMA, f"Falta un ';' o un salto de línea antes de '{nueva.dato}'.",
               f"Escribe '{nueva.dato}' en su propia línea.")
    return anteriores + [nueva]


def _marcar_clausula(p, sentencias: list) -> None:
    """Guarda si la última sentencia de la cláusula quedó sin ';'."""
    p[0].sin_separador = sentencias[-1] is not None


def p_clausula(p):
    """clausula : CASE lista_args DOS_PUNTOS lista_sentencias
                | DEFAULT DOS_PUNTOS lista_sentencias"""
    if p.slice[1].type == "CASE":
        valores = p[2]
        # Un valor: [valor, sentencias...] como en el avance 2; varios van en ExprList.
        cabeza = valores[0] if len(valores) == 1 else _nodo("ExprList", "", valores[0].linea, valores)
        p[0] = _nodo("CaseClause", "case", p.lineno(1), [cabeza, *_sin_nulos(p[4])])
    else:
        p[0] = _nodo("CaseClause", "default", p.lineno(1), _sin_nulos(p[3]))
    _marcar_clausula(p, p[len(p) - 1])


def p_sentencia_select(p):
    """sentencia_select : SELECT LLAVE_IZQ clausulas_comm LLAVE_DER"""
    p[0] = _nodo("SelectStmt", "", p.lineno(1), p[3])


def p_clausulas_comm(p):
    """clausulas_comm : clausulas_comm clausula_comm
                      | empty"""
    p[0] = [] if len(p) == 2 else _agregar_clausula(p[1], p[2])


def p_clausula_comm(p):
    """clausula_comm : CASE sentencia_simple DOS_PUNTOS lista_sentencias
                     | DEFAULT DOS_PUNTOS lista_sentencias"""
    if p.slice[1].type == "DEFAULT":
        p[0] = _nodo("CommClause", "default", p.lineno(1), _sin_nulos(p[3]))
        _marcar_clausula(p, p[3])
        return
    if not _es_comunicacion(p[2]):
        _error_en(p, 2, R_CANAL, "Cada 'case' de un select envía (ch <- v) o recibe (<-ch) por un canal.",
                  "Escribe el case como 'case v := <-ch:' o 'case ch <- v:'.")
    p[0] = _nodo("CommClause", "case", p.lineno(1), [p[2], *_sin_nulos(p[4])])
    _marcar_clausula(p, p[4])


def _es_comunicacion(nodo: Nodo) -> bool:
    """Indica si `nodo` es un envío o una recepción, lo único válido en un case de select."""
    def recibe(e):
        # La recepción puede ir entre paréntesis: case v := (<-ch):
        while e.tipo == "ParenExpr":
            e = e.hijos[0]
        return e.tipo == "UnaryExpr" and e.dato == "<-"
    if nodo.tipo == "SendStmt" or recibe(nodo):
        return True
    if nodo.tipo in ("AssignStmt", "ShortVarDecl") and (nodo.dato in ("=", ":=")):
        valores = nodo.hijos[1].hijos if nodo.hijos[1].tipo in ("Rhs", "Values") else [nodo.hijos[1]]
        # A la izquierda van el valor y, opcionalmente, si el canal sigue abierto.
        izquierda = nodo.hijos[0].hijos if nodo.hijos[0].tipo in ("Lhs", "Names") else [nodo.hijos[0]]
        return len(valores) == 1 and len(izquierda) <= 2 and recibe(valores[0])
    return False


def p_for_condicional(p):
    """sentencia_for : FOR expresion cuerpo"""
    p[0] = _nodo("ForStmt", "condicional", p.lineno(1), [p[2], p[3]])


def p_for_infinito(p):
    """sentencia_for : FOR cuerpo"""
    p[0] = _nodo("ForStmt", "infinito", p.lineno(1), [p[2]])


def p_for_clasico(p):
    """sentencia_for : FOR simple_opc PUNTO_COMA expresion_opc PUNTO_COMA simple_opc cuerpo"""
    # Hijos: inicialización, condición, paso y cuerpo; la parte que falta es Empty.
    linea = p.lineno(1)
    if p[2] is not None:
        _validar_sentencia_simple(p, 2)
    if p[6] is not None:
        _validar_sentencia_simple(p, 6)
        if p[6].tipo == "ShortVarDecl":
            _error_en(p, 6, R_CTRL, "El paso de un for no puede declarar variables con ':='.",
                      "Usa una asignación o un incremento: i++ o i += 2.")
    partes = [x if x is not None else _nodo("Empty", "", linea) for x in (p[2], p[4], p[6])]
    p[0] = _nodo("ForStmt", "clásico", linea, [*partes, p[7]])


def p_for_range(p):
    """sentencia_for : FOR lista_expr ASIGNA_CORTA RANGE expresion cuerpo
                     | FOR lista_expr ASIGNA RANGE expresion cuerpo
                     | FOR RANGE expresion cuerpo"""
    linea = p.lineno(1)
    if len(p) == 5:
        p[0] = _nodo("ForStmt", "range", linea,
                    [_nodo("Empty", "", linea), _nodo("Empty", "", linea), p[3], p[4]])
        return
    variables, corta = p[2], p[3] == ":="
    if len(variables) > 2:
        _error_en(p, 2, R_CTRL, "Un for range recibe como mucho dos variables (posición y valor).",
                  "Escribe for i, v := range coleccion { ... }")
    if corta and any(v.tipo != "Ident" for v in variables):
        _error_en(p, 2, R_CORTA, "A la izquierda de ':=' solo van nombres de variables nuevas.",
                  "Usa nombres simples: for i, v := range coleccion.")
    clave = variables[0]
    valor = variables[1] if len(variables) > 1 else _nodo("Empty", "", linea)
    # "range" declara las variables (:=); "range =" asigna a variables que ya existen.
    p[0] = _nodo("ForStmt", "range" if corta else "range =", linea, [clave, valor, p[5], p[6]])


# ===========================================================================
# Errores sintácticos
# ===========================================================================

# Tokens con los que puede empezar una sentencia: tras uno que cierra la
# instrucción en la misma línea, faltó el ';'.
_INICIAN_SENTENCIA = frozenset({
    "ID", "IF", "FOR", "SWITCH", "SELECT", "RETURN", "BREAK", "CONTINUE",
    "GOTO", "FALLTHROUGH", "GO", "DEFER", "VAR", "CONST", "TYPE",
})

# Los mismos que cierran una línea en punto_y_coma.py.
_CIERRAN_SENTENCIA = frozenset({
    "ID",
    "ENTERO", "DECIMAL", "IMAGINARIO", "RUNA", "CADENA",
    "BREAK", "CONTINUE", "FALLTHROUGH", "RETURN",
    "INCREMENTO", "DECREMENTO", "PAREN_DER", "CORCHETE_DER", "LLAVE_DER",
})

# Sentencias que solo pueden ir dentro de una función.
_SOLO_EN_FUNCIONES = _INICIAN_SENTENCIA - {"VAR", "CONST", "TYPE"}


def p_error(p):
    """Registra el error en `_errores` para que salga en la interfaz y en el log."""
    anterior = _memoria.anterior if _memoria else None
    if p is None:
        # Al llegar al final, el último token leído quedó en `actual`.
        ultimo = _memoria.actual if _memoria and _memoria.actual else anterior
        _error(ultimo.lineno if ultimo else 1, _fin_de(ultimo) if ultimo else 1,
               R_INCOMP, "Fin de archivo inesperado: el programa terminó antes de completar una instrucción.",
               "Revisa que cada '{' tenga su '}' y cada '(' su ')'.")
        return

    codigo = p.lexer.lexdata
    abierto = getattr(p, "abierto", None)
    if es_automatico(p) and anterior is not None:
        # El salto de línea insertó un ';' donde la instrucción seguía abierta
        # (`if x` sin '{', `fmt.Println("a"` sin ')').
        _error(p.lineno, columna(codigo, p.lexpos),
               R_INCOMP, f"La línea {p.lineno} quedó incompleta: termina después de "
               f"'{anterior.value}' y la instrucción no está completa.",
               "Completa la instrucción en esta línea (puede faltar un ')', una '{' "
               "o un valor). Si sigue en la línea siguiente, termina esta con un "
               "operador o una coma.")
        return

    if (anterior is not None and anterior.lineno == p.lineno
            and anterior.type in _CIERRAN_SENTENCIA and p.type in _INICIAN_SENTENCIA
            and abierto in (None, "LLAVE_IZQ")):
        # `x := 1 y := 2`: dos sentencias en la misma línea sin separarlas.
        _error(anterior.lineno, _fin_de(anterior),
               R_PUNTOYCOMA, f"Faltó ';' entre dos instrucciones de la línea {anterior.lineno}: "
               f"después de '{anterior.value}' empieza otra con '{p.value}'.",
               "Escribe cada instrucción en su propia línea o sepáralas con ';'.")
        # Se sigue como si el ';' estuviera, igual que el compilador de Go: la
        # recuperación de PLY sacaría del stack la '}' de un bloque ya cerrado
        # y la llave siguiente quedaría sin pareja.
        _memoria.devolver(p)
        _parser().errok()
        return _punto_y_coma_tras(anterior)

    if (anterior is not None and es_automatico(anterior) and getattr(anterior, "en_cabecera", False)):
        # `if x > 0` y la '{' en la línea siguiente: el salto insertó ';' y la
        # cabecera del if/for/switch quedó sin su llave.
        _error(anterior.lineno, columna(codigo, anterior.lexpos),
               R_INCOMP, f"La línea {anterior.lineno} quedó incompleta: falta la '{{' que abre el "
               "bloque del if, for o switch.",
               "Escribe la '{' al final de la misma línea, después de la condición: if x > 0 {")
        return

    if (abierto is None and p.type in _SOLO_EN_FUNCIONES
            and (anterior is None or anterior.type == "PUNTO_COMA")):
        _error(p.lineno, columna(codigo, p.lexpos),
               R_SUPERIOR, f"Fuera de una función solo puede haber declaraciones, y aquí empieza "
               f"una instrucción con '{p.value}'.",
               "Mueve la instrucción dentro de una función (por ejemplo, main) o "
               "declárala con var, const, type o func.")
        return

    if anterior is not None and anterior.type == "FUNC" and p.type == "ID" and abierto is not None:
        _error(p.lineno, columna(codigo, p.lexpos),
               R_SUPERIOR, f"Go no permite declarar la función '{p.value}' dentro de otra función.",
               f"Declárala fuera, en el nivel superior, o usa una función literal: "
               f"{p.value} := func() {{ ... }}.")
        return

    # Una línea que termina en ';', '{' o '}' ya está cerrada: ahí el problema
    # sí es el token nuevo.
    if (anterior is not None and anterior.lineno < p.lineno
            and anterior.type not in ("PUNTO_COMA", "LLAVE_IZQ", "LLAVE_CUERPO", "LLAVE_DER")):
        # El token es el primero de su línea: lo que falta está al final de
        # la línea anterior (p. ej. un ')' sin cerrar).
        _error(anterior.lineno, _fin_de(anterior),
               R_INCOMP, f"La línea {anterior.lineno} quedó incompleta: después de '{anterior.value}' "
               f"no se esperaba '{p.value}' (línea {p.lineno}).",
               "Revisa si falta cerrar un paréntesis ')' o completar la instrucción.")
        return

    _error(p.lineno, columna(codigo, p.lexpos), R_ORDEN, f"Token inesperado: '{p.value}'.",
           "Revisa el orden de la instrucción: puede faltar un operador, una coma, "
           "un ';' o una llave antes de este punto.")


def _punto_y_coma_tras(tok):
    """Token ';' justo después de `tok`, para seguir el análisis tras avisar que faltaba."""
    nuevo = yacc.YaccSymbol()
    nuevo.type, nuevo.value = "PUNTO_COMA", ";"
    nuevo.lineno, nuevo.lexpos = tok.lineno, tok.lexpos + len(str(tok.value))
    return nuevo


def _fin_de(tok) -> int:
    """Columna justo después del token `tok`, donde debería ir lo que falta."""
    # Los LexToken de PLY no guardan el código fuente; el lexer sí.
    return columna(_memoria.lexer.lexdata, tok.lexpos + len(str(tok.value)))


# ---------------------------------------------------------------------------
# Precedencia de los operadores binarios (spec §Operator precedence)
# ---------------------------------------------------------------------------
# De menor a mayor; todos asocian por la izquierda. Los unarios están en la
# regla `unaria`, por encima de todos.
precedence = (
    # Las dos primeras filas no son operadores: resuelven a favor del shift
    # los conflictos documentados en el encabezado (`func() (...)` toma el
    # paréntesis como resultados; `a []int` en parámetros y campos es nombre
    # + tipo). Las reglas que se reducen ahí llevan %prec SIN_CONTINUAR.
    ("nonassoc", "SIN_CONTINUAR"),
    ("nonassoc", "PAREN_IZQ", "CORCHETE_IZQ"),
    ("left", "OR"),
    ("left", "AND"),
    ("left", "IGUAL", "DISTINTO", "MENOR", "MAYOR", "MENOR_IGUAL", "MAYOR_IGUAL"),
    ("left", "MAS", "MENOS", "O_BITS", "XOR"),
    ("left", "POR", "DIVIDIDO", "MODULO", "DESPL_IZQ", "DESPL_DER", "AMPERSAND", "Y_NO"),
)


# ===========================================================================
# Envoltorio del lexer y punto de entrada
# ===========================================================================

_ABREN = ("PAREN_IZQ", "CORCHETE_IZQ", "LLAVE_IZQ")
_CIERRAN = ("PAREN_DER", "CORCHETE_DER", "LLAVE_DER")


class _LexerConMemoria:
    """Envuelve el lexer de PLY: recuerda tokens y marca la '{' de los cuerpos.

    p_error necesita el token anterior para ubicar el error donde está de
    verdad: cuando falta algo al final de una línea, el token inesperado es el
    primero de la línea siguiente. Además lleva las cabeceras de if/for/switch
    abiertas para entregar como LLAVE_CUERPO la '{' de su cuerpo.
    """

    def __init__(self, lexer):
        """Guarda el lexer real; la memoria empieza vacía."""
        self.lexer = lexer
        self.anterior = None
        self.actual = None
        # Paréntesis, corchetes y llaves abiertos, del más externo al más interno.
        self.pila: list[str] = []
        # Por cada cabecera abierta, la profundidad de `pila` donde empezó.
        self.cabeceras: list[int] = []
        self._ultima_cuerpo: int | None = None
        self._devuelto = None
        # Línea y columna de cada token leído; su índice es el de la tabla de tokens.
        self.lineas: list[int] = []
        self.columnas: list[int] = []
        self._pos = 0

    def __getattr__(self, nombre):
        """Delega el resto (lineno, lexpos...) al lexer real.

        PLY los lee al reducir una regla vacía con tracking=True.
        """
        return getattr(self.lexer, nombre)

    def input(self, codigo):
        """Pasa el código al lexer real."""
        self.lexer.input(codigo)

    def token(self):
        """Entrega el siguiente token al parser y recuerda el anterior."""
        if self._devuelto is not None:
            # Ya pasó por _seguir_anidamiento la primera vez.
            tok, self._devuelto = self._devuelto, None
        else:
            tok = self.lexer.token()
            if tok is not None:
                self._numerar(tok)
                self._seguir_anidamiento(tok)
        self.anterior, self.actual = self.actual, tok
        return tok

    def _numerar(self, tok) -> None:
        """Le da a `tok` su índice en la tabla de tokens y anota su posición."""
        # Se cuenta desde el token anterior: volver al inicio de la línea en
        # cada uno sería cuadrático en un programa escrito en una sola línea.
        tramo = self.lexer.lexdata[self._pos:tok.lexpos]
        avance = columna(tramo, len(tramo))
        if self.columnas and "\n" not in tramo:
            avance += self.columnas[-1] - 1
        tok.indice = len(self.columnas)
        self.lineas.append(tok.lineno)
        self.columnas.append(avance)
        self._pos = tok.lexpos

    def columna_en(self, linea: int, desde: int, hasta: int) -> int:
        """Columna del primer token de ese rango que está en `linea`."""
        i = bisect_left(self.lineas, linea, desde, hasta + 1)
        return self.columnas[i if i <= hasta else desde]

    def devolver(self, tok) -> None:
        """Guarda `tok` para entregarlo otra vez; p_error puso un ';' antes que él."""
        self._devuelto = tok
        self.actual = None

    def _seguir_anidamiento(self, tok) -> None:
        """Actualiza la pila de aperturas y convierte en LLAVE_CUERPO la '{' de un cuerpo."""
        # Lo que estaba abierto antes de este token: p_error lo usa para saber
        # si el error está en una lista de argumentos o entre sentencias.
        tok.abierto = self.pila[-1] if self.pila else None
        # Un ';' insertado dentro de una cabecera indica que faltó la '{' del cuerpo.
        tok.en_cabecera = bool(self.cabeceras) and self.cabeceras[-1] == len(self.pila)
        if tok.type in ("IF", "FOR", "SWITCH"):
            self.cabeceras.append(len(self.pila))
        elif tok.type in _ABREN:
            if tok.type == "LLAVE_IZQ" and self.cabeceras and self.cabeceras[-1] == len(self.pila):
                tok.type = "LLAVE_CUERPO"
                self._ultima_cuerpo = len(self.pila)
            self.pila.append(tok.type if tok.type != "LLAVE_CUERPO" else "LLAVE_IZQ")
        elif tok.type in _CIERRAN:
            if self.pila:
                self.pila.pop()
            # Una cabecera que quedó abierta por un error se cierra con su bloque.
            while self.cabeceras and self.cabeceras[-1] > len(self.pila):
                self.cabeceras.pop()

    def fin_cabecera(self) -> None:
        """El parser entró al cuerpo de la última LLAVE_CUERPO: su cabecera terminó."""
        base = self._ultima_cuerpo
        for i in range(len(self.cabeceras) - 1, -1, -1):
            if self.cabeceras[i] == base:
                del self.cabeceras[i]
                break


# El lexer de la ejecución actual, para que p_error vea el token anterior.
_memoria: _LexerConMemoria | None = None


def analizar_sintactico(codigo: str) -> tuple[Nodo | None, list[ErrorAnalisis]]:
    """Parsea `codigo` y devuelve el AST (o None si no se pudo) y los errores."""
    global _memoria, _ultimo_token_error
    _errores.clear()
    _guardas.clear()
    _ultimo_token_error = None
    _memoria = _LexerConMemoria(construir_lexer())
    ast = _parser().parse(codigo, lexer=_memoria, tracking=True)
    for guarda in _guardas:
        _error(guarda.linea, guarda.columna_guarda,
               R_CTRL, "'.(type)' solo puede ir en la cabecera de un switch de tipos.",
               "Para revisar un tipo concreto usa x.(T); para varios, switch v := x.(type) { ... }.")
    # Las validaciones al reducir y p_error se registran en distinto orden.
    return ast, sorted(_errores, key=lambda e: (e.linea, e.columna))


class _AvisosYacc(yacc.PlyLogger):
    """Logger de yacc que calla los avisos de tokens sin usar."""

    def warning(self, msg, *args, **kwargs):
        """Reenvía el aviso salvo que hable de tokens definidos y sin usar."""
        if msg.startswith(("Token %r defined, but not used", "There are %d unused tokens")):
            return
        super().warning(msg, *args, **kwargs)


@cache
def _parser():
    """Construye el parser una sola vez por proceso.

    Generar las tablas LALR de la gramática de Go tarda bastante más que
    parsear un programa, así que no conviene repetirlo en cada petición; el
    recargador de Flask reinicia el proceso cuando cambia este archivo.
    write_tables en False para que no aparezca parsetab.py en el repo; con
    GOTUTOR_DEBUG_YACC=1 se escribe parser.out (también ignorado por git).
    """
    depurar = os.environ.get("GOTUTOR_DEBUG_YACC") == "1"
    parser = yacc.yacc(module=sys.modules[__name__], write_tables=False, debug=depurar,
                       debugfile="parser.out", outputdir=os.path.dirname(__file__),
                       errorlog=_AvisosYacc(sys.stderr))
    # Después de construirlo: PLY revisa el archivo y la línea de cada p_...
    for produccion in parser.productions:
        if produccion.func:
            produccion.callable = _ubicar(produccion.callable)
    return parser
