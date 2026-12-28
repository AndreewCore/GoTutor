"""Declaraciones: imports, const, var, type, funciones y métodos (spec §Declarations and scope)."""

from __future__ import annotations

import copy

from ..modelos import Nodo, Simbolo
from . import expresiones as E
from . import nucleo as N
from . import tipos as T
from .nucleo import Objeto, reportar

_DECLARACIONES = ("VarDecl", "ConstDecl", "ValueSpec", "TypeSpec", "StructDecl", "TypeAlias")


# ---------------------------------------------------------------------------
# Programa
# ---------------------------------------------------------------------------

def programa(az: N.Analizador, ast: Nodo) -> None:
    """Revisa un archivo completo: registra, resuelve, recorre los cuerpos y cierra."""
    from . import sentencias as S
    paquete = next((h.dato for h in ast.hijos if h.tipo == "PackageClause"), "main")
    for h in ast.hijos:
        if h.tipo == "ImportDecl":
            importar(az, h)
    pendientes = registrar(az, [h for h in ast.hijos if h.tipo not in ("PackageClause", "ImportDecl")])
    # Primero los tipos definidos: un alias que los nombra (type F = func(T)) se resuelve
    # mejor desde ellos, porque el tipo con nombre ya existe aunque no esté completo.
    for obj in sorted(pendientes, key=lambda o: not (o.clase == "tipo" and isinstance(o.tipo, T.Nombrado))):
        N.resolver_objeto(az, obj)
    for obj, n in az.tipos_declarados:
        _revisar_tipo_declarado(az, obj, n)
    _revisar_diferidas(az)
    for h in ast.hijos:
        if h.tipo in ("FuncDecl", "MethodDecl"):
            S.cuerpo_declarado(az, h)
    _revisar_diferidas(az)
    if not az.silencioso:
        if paquete == "_":
            reportar(az, N.R_VACIO, next(h for h in ast.hijos if h.tipo == "PackageClause"),
                     "El nombre del paquete no puede ser '_'.", "Usa un nombre: package main.", texto="_")
        _ciclos_de_inicializacion(az, pendientes)
        _revisar_main_e_init(az, ast, paquete)
        sin_usar(az)


def _revisar_diferidas(az: N.Analizador) -> None:
    """Corre lo que esperaba a que los tipos estuvieran resueltos (N.luego)."""
    while az.diferidas:
        pendientes, az.diferidas = az.diferidas, []
        for revision in pendientes:
            revision()


def _ciclos_de_inicializacion(az: N.Analizador, objetos: list[Objeto]) -> None:
    """Una variable global que depende de sí misma a través de funciones (spec §Package initialization).

    `var x = f()` con `func f() int { return x }`. Los ciclos solo entre
    variables ya se reportaron al resolverlas.
    """
    reportados: set[int] = set()
    for obj in objetos:
        if obj.clase != "var" or T.invalido(obj.tipo) or id(obj) in reportados:
            continue
        # Recorrido con el camino, para nombrar la función por la que vuelve.
        pila, vistos = [(o, [o]) for o in reversed(obj.referencias)], set()
        while pila:
            actual, camino = pila.pop()
            if actual is obj:
                reportados.update(id(o) for o in camino)
                pasos = " → ".join([obj.nombre, *(o.nombre for o in camino)])
                reportar(az, N.R_INIC, obj.nodo, f"Ciclo de inicialización: el valor de '{obj.nombre}' depende de sí "
                                                 f"mismo ({pasos}).",
                         "Rompe el ciclo: asigna la variable dentro de init() o de main().", texto=obj.nombre)
                break
            if id(actual) not in vistos:
                vistos.add(id(actual))
                pila += [(o, camino + [o]) for o in reversed(actual.referencias)]


def importar(az: N.Analizador, n: Nodo) -> None:
    """`import "fmt"`, con alias, '_' o '.'; carga el resumen del paquete si se conoce."""
    from . import paquetes
    ruta = n.dato.strip('"`')
    paquete = paquetes.cargar(ruta)
    nombre = paquete.nombre if paquete else ruta.rsplit("/", 1)[-1]
    if n.hijos:
        nombre = n.hijos[0].dato
    if nombre == "_":
        return
    if nombre == ".":
        if paquete is None:
            az.importa_con_punto = True
            return
        # Copias propias de este análisis: el resumen del paquete se comparte y aquí se cuentan los usos.
        copias = []
        for obj in paquete.ambito.objetos.values():
            if obj.exportado and obj.nombre in az.global_.objetos:
                reportar(az, N.R_REDECL, n, f"'{obj.nombre}' de '{ruta}' choca con otro import: ese nombre ya está "
                                            "declarado.",
                         "Importa uno de los dos paquetes sin el punto.", texto=ruta)
                break  # con un nombre basta: dos paquetes parecidos comparten decenas
        for obj in paquete.ambito.objetos.values():
            if obj.exportado and obj.nombre not in az.global_.objetos:
                propio = copy.copy(obj)
                propio.simbolo = Simbolo(nombre=obj.nombre, tipo="", categoria="", ambito="", linea=n.linea)
                az.global_.objetos[obj.nombre] = propio
                copias.append(propio)
        az.importados_con_punto.append((n, copias))
        return
    obj = Objeto(nombre, "paquete", None, n.linea, n)
    obj.paquete = paquete
    obj.ruta = ruta
    previo = az.global_.objetos.get(nombre)
    if previo is not None and previo.clase == "paquete":
        reportar(az, N.R_PAQ, n, f"El paquete '{nombre}' ya está importado (línea {previo.linea}).",
                 "Quita el import repetido.", texto=nombre)
        return
    N.declarar(az, obj, n, revisar_uso=True)


def registrar(az: N.Analizador, decls: list[Nodo]) -> list[Objeto]:
    """Declara en el ámbito global todo lo de nivel superior sin resolverlo todavía.

    Devuelve los objetos en el orden del código para resolverlos después.
    """
    objetos: list[Objeto] = []
    metodos: list[Nodo] = []
    for n in decls:
        if n.tipo == "MethodDecl":
            metodos.append(n)
        elif n.tipo == "FuncDecl":
            objetos += _registrar_funcion(az, n)
        elif n.tipo in ("TypeSpec", "StructDecl", "TypeAlias"):
            objetos.append(_registrar_tipo(az, n))
        elif n.tipo in ("VarDecl", "ConstDecl", "ValueSpec"):
            objetos += _registrar_valor(az, n)
    for n in metodos:
        obj = _registrar_metodo(az, n)
        if obj is not None:
            objetos.append(obj)
    return objetos


def _pendiente(obj: Objeto, resolver) -> Objeto:
    """Marca `obj` para resolverlo la primera vez que se use."""
    obj.estado = "pendiente"
    obj.resolver = resolver
    return obj


# ---------------------------------------------------------------------------
# Constantes y variables
# ---------------------------------------------------------------------------

def _registrar_valor(az: N.Analizador, n: Nodo) -> list[Objeto]:
    """Registra las constantes o variables de un VarDecl, ConstDecl o ValueSpec de nivel superior."""
    clase = "const" if n.tipo == "ConstDecl" or (n.tipo == "ValueSpec" and n.dato == "const") else "var"
    nombres = _nombres(n)
    objetos = []
    for nombre, linea, nodo_nombre in nombres:
        obj = Objeto(nombre, clase, None, linea, n)
        _revisar_nombre_reservado(az, nombre, nodo_nombre)
        N.declarar(az, obj, nodo_nombre)
        objetos.append(obj)
    if not objetos:
        objetos = [Objeto("_", clase, None, n.linea, n)]

    def resolver():
        """Resuelve todos los nombres de la declaración a la vez (comparten valores)."""
        for o in objetos:
            o.estado = "resolviendo"
        if clase == "const":
            _resolver_const(az, n, nombres, objetos)
        else:
            _resolver_var(az, n, nombres, objetos)
        for o in objetos:
            o.estado = "listo"
            o.referencias = az.dueno.referencias if az.dueno is not None else []
            N.actualizar_simbolo(o)
    for o in objetos:
        _pendiente(o, resolver)
    return objetos


def _nombres(n: Nodo) -> list[tuple[str, int, Nodo]]:
    """(nombre, línea, nodo) de cada nombre que declara un VarDecl, ConstDecl o ValueSpec."""
    if n.tipo == "ValueSpec":
        return [(i.dato, i.linea, i) for i in n.hijos[0].hijos]
    return [(n.dato, n.linea, n)]


def _partes(n: Nodo) -> tuple[Nodo | None, list[Nodo]]:
    """(nodo del tipo o None, valores) de una declaración de valor."""
    if n.tipo == "ValueSpec":
        tipo = next((h for h in n.hijos if h.tipo in ("Type", "MapType")), None)
        valores = next((h.hijos for h in n.hijos if h.tipo == "Values"), [])
        return tipo, valores
    tipo = n.hijos[0] if n.hijos and n.hijos[0].tipo in ("Type", "MapType") else None
    valores = [h for h in n.hijos if h is not tipo]
    return tipo, valores


def _revisar_nombre_reservado(az: N.Analizador, nombre: str, nodo: Nodo) -> None:
    """`init` solo puede declararse como función (`main` se revisa con todo el programa)."""
    if nombre == "init" and az.ambito is az.global_:
        reportar(az, N.R_MAIN, nodo, "'init' solo puede declararse como función: func init() { ... }.",
                 "Usa otro nombre para esta declaración.", texto="init")


def _resolver_const(az: N.Analizador, n: Nodo, nombres, objetos: list[Objeto]) -> None:
    """Calcula el valor y el tipo de cada constante de la declaración (con iota)."""
    tipo_nodo, valores = _partes(n)
    implicito = getattr(n, "implicito", None)
    if not valores and implicito is not None:
        tipo_nodo, previos, posicion = implicito
        valores = [previos[posicion]] if posicion < len(previos) else []
        if posicion >= len(previos) and previos:
            reportar(az, N.R_CONST, n, f"La constante '{n.dato}' no tiene una expresión que repetir.",
                     "En un grupo, una constante sin valor repite la expresión de la misma posición "
                     "de la anterior: escribe su valor.", texto=n.dato)
    tipo = N.tipo_de(az, tipo_nodo) if tipo_nodo is not None else None
    if tipo is not None and not T.invalido(tipo) and not isinstance(tipo.subyacente(), T.Basico):
        reportar(az, N.R_CONST, tipo_nodo, f"Una constante no puede ser de tipo '{tipo}'.",
                 "Las constantes son booleanos, números o strings; para otros tipos usa 'var'.")
        tipo = T.INVALIDO
    if valores and len(valores) != len(objetos) and n.tipo == "ValueSpec":
        falta = "faltan valores" if len(valores) < len(objetos) else "sobran valores"
        reportar(az, N.R_CONST, n, f"Se declaran {len(objetos)} constantes con {len(valores)} valores: {falta}.",
                 "Escribe un valor por cada constante.", texto=objetos[0].nombre)
    anterior = az.iota
    az.iota = getattr(n, "iota", 0)
    try:
        for i, obj in enumerate(objetos):
            if i >= len(valores):
                obj.tipo = tipo or T.INVALIDO
                continue
            op = E.valor(az, valores[i], pista=tipo)
            obj.tipo, obj.valor = _valor_de_constante(az, op, tipo, obj.nombre, valores[i], n)
    finally:
        az.iota = anterior


def _valor_de_constante(az, op, tipo, nombre, valor_nodo, n):
    """Tipo y valor de una constante a partir del operando de su expresión."""
    if op.modo == E.INVALIDO:
        return T.INVALIDO, None
    if op.modo != E.CONST:
        if op.modo != E.NOVALOR:
            reportar(az, N.R_CONST, n, f"El valor de la constante '{nombre}' no es constante: "
                                       f"'{E.texto_expr(valor_nodo)}' se calcula al ejecutar el programa.",
                     "Una constante solo admite literales, otras constantes y operaciones entre ellas; "
                     "si el valor se calcula al ejecutar, usa 'var'.", texto=nombre)
        else:
            E.exigir_valor(az, op, N.R_ASIG, nombre)
        return T.INVALIDO, None
    if tipo is None:
        return op.tipo, op.valor
    if T.invalido(tipo):
        return T.INVALIDO, None
    convertido = E.asignar(az, op, tipo, n, "const", nombre)
    return tipo, convertido.valor if convertido is not None else None


def _resolver_var(az: N.Analizador, n: Nodo, nombres, objetos: list[Objeto]) -> None:
    """Calcula el tipo de cada variable de la declaración y revisa sus valores."""
    tipo_nodo, valores = _partes(n)
    tipo = N.tipo_usable(az, N.tipo_de(az, tipo_nodo), tipo_nodo) if tipo_nodo is not None else None
    tipos = asignar_valores(az, n, [o.nombre for o in objetos], [tipo] * len(objetos) if tipo else None,
                            valores, "var")
    for obj, t in zip(objetos, tipos):
        obj.tipo = tipo if tipo is not None else t


def asignar_valores(az: N.Analizador, n: Nodo, nombres: list[str], esperados: list[T.Tipo] | None,
                    valores: list[Nodo], contexto: str) -> list[T.Tipo]:
    """Revisa `valores` contra los nombres de una declaración y devuelve el tipo de cada uno.

    Sin tipos esperados, cada nombre toma el tipo (por defecto) de su valor.
    Un solo valor puede ser una llamada de varios resultados o una forma
    `v, ok` (map, aserción, recepción).
    """
    cantidad = len(nombres)
    if not valores:
        return [t for t in (esperados or [T.INVALIDO] * cantidad)]
    if len(valores) == cantidad:
        tipos = []
        for i, v in enumerate(valores):
            esperado = esperados[i] if esperados else None
            op = E.valor(az, v, pista=esperado)
            tipos.append(_tipo_de_valor(az, op, esperado, nombres[i], n, v, contexto))
        return tipos
    if len(valores) == 1:
        op = E.evaluar(az, valores[0], varios=cantidad)
        multiples = E.valores_multiples(az, op, cantidad)
        if multiples is not None:
            tipos = []
            for i, t in enumerate(multiples):
                esperado = esperados[i] if esperados else None
                sub = E.Op(E.VALOR, t, nodo=valores[0])
                tipos.append(_tipo_de_valor(az, sub, esperado, nombres[i], n, valores[0], contexto))
            return tipos
        if op.modo != E.INVALIDO:
            recibidos = len(op.tipo.tipos) if isinstance(op.tipo, T.Tupla) else 1
            reportar(az, N.R_ASIGS, n, f"Se declaran {cantidad} nombres pero '{E.texto_expr(valores[0])}' "
                                       f"da {recibidos} valor(es).",
                     "Usa tantos nombres como valores devuelve la expresión.", texto=nombres[0])
        return [t for t in (esperados or [T.INVALIDO] * cantidad)]
    for v in valores:
        E.evaluar(az, v)
    reportar(az, N.R_ASIGS, n, f"Se declaran {cantidad} nombres con {len(valores)} valores.",
             "Escribe un valor por cada nombre (o ninguno, si declaras el tipo).", texto=nombres[0])
    return [t for t in (esperados or [T.INVALIDO] * cantidad)]


def _tipo_de_valor(az, op, esperado, nombre, n, valor_nodo, contexto) -> T.Tipo:
    """Tipo que toma `nombre` con el valor `op`; con `esperado`, revisa que se pueda asignar."""
    if op.modo == E.INVALIDO:
        return esperado or T.INVALIDO
    if not E.exigir_valor(az, op, N.R_ASIG, nombre, n, regla_varios=N.R_ASIGS):
        return esperado or T.INVALIDO
    if esperado is not None:
        E.asignar(az, op, esperado, n, contexto, nombre, valor_nodo)
        return esperado
    if op.tipo is T.SIN_TIPO_NIL:
        reportar(az, N.R_ASIG, n, f"No se puede deducir el tipo de '{nombre}' a partir de nil.",
                 f"Declara el tipo: var {nombre} *T = nil, o var {nombre} []int.", texto=nombre)
        return T.INVALIDO
    if op.modo == E.CONST and op.tipo is T.SIN_TIPO_INT:
        E.asignar(az, op, T.INT, n, contexto, nombre, valor_nodo)
    if not E.desplazamiento_por_defecto(az, op, n):
        return T.INVALIDO
    return T.por_defecto(op.tipo)


def declaracion_local(az: N.Analizador, n: Nodo) -> None:
    """var, const o type dentro de una función: se resuelve en su lugar, en orden."""
    if n.tipo in ("TypeSpec", "StructDecl", "TypeAlias"):
        obj = _registrar_tipo(az, n)
        N.resolver_objeto(az, obj)
        for o, nodo in az.tipos_declarados[:]:
            if nodo is n:
                _revisar_tipo_declarado(az, o, nodo)
        return
    clase = "const" if n.tipo == "ConstDecl" or (n.tipo == "ValueSpec" and n.dato == "const") else "var"
    nombres = _nombres(n)
    objetos = [Objeto(nombre, clase, None, linea, n) for nombre, linea, _ in nombres]
    # Los valores se revisan antes de declarar: en `var x = x` la x de la derecha es la de afuera.
    if clase == "const":
        _resolver_const(az, n, nombres, objetos)
    else:
        _resolver_var(az, n, nombres, objetos)
    for obj, (_, _, nodo_nombre) in zip(objetos, nombres):
        N.declarar(az, obj, nodo_nombre, revisar_uso=clase == "var")


# ---------------------------------------------------------------------------
# Tipos
# ---------------------------------------------------------------------------

def _registrar_tipo(az: N.Analizador, n: Nodo) -> Objeto:
    """Registra `type T ...`: el tipo con nombre existe desde ya; lo que define se resuelve después."""
    tparams_nodos = [h for h in n.hijos if h.tipo == "TypeParam"]
    resto = [h for h in n.hijos if h.tipo != "TypeParam"]
    if n.tipo == "TypeAlias":
        obj = Objeto(n.dato, "tipo", None, n.linea, n)

        def resolver_alias():
            """El alias es el mismo tipo que el de la derecha."""
            if tparams_nodos:
                N.abrir(az, n.dato)
                obj.alias_tparams = N.declarar_tparams(az, tparams_nodos)
                obj.tipo = N.tipo_de(az, resto[0])
                N.cerrar(az)
                if obj.tipo in obj.alias_tparams:
                    reportar(az, N.R_TIPOS, n, f"El alias '{n.dato}' no puede ser su propio parámetro de tipo ('{obj.tipo}').",
                             "Usa un tipo que contenga al parámetro: type A[P any] = []P.", texto=n.dato)
                    obj.tipo = T.INVALIDO
            else:
                obj.tipo = N.tipo_de(az, resto[0])
            if obj.tipo is None:
                obj.tipo = T.INVALIDO
        _revisar_nombre_reservado(az, n.dato, n)
        N.declarar(az, obj, n)
        return _pendiente(obj, resolver_alias)
    nombrado = T.Nombrado(n.dato, az.paquete)
    obj = Objeto(n.dato, "tipo", nombrado, n.linea, n)
    _revisar_nombre_reservado(az, n.dato, n)
    ambito_decl, iota_decl = az.ambito, az.iota  # un tipo local de una función en un const ve su iota

    def resolver():
        """Resuelve los parámetros de tipo y el tipo que define."""
        anterior = az.ambito
        az.ambito, az.iota = ambito_decl, iota_decl
        N.abrir(az, n.dato)
        nombrado.tparams = N.declarar_tparams(az, tparams_nodos, lambda ps: setattr(nombrado, "tparams", ps)) \
            if tparams_nodos else []
        if n.tipo == "StructDecl":
            sub = N.struct_de(az, resto, n)
        else:
            sub = N.tipo_de(az, resto[0]) if resto else T.INVALIDO
            if isinstance(sub, T.ParamTipo):
                reportar(az, N.R_TIPOS, n, f"Un tipo no puede definirse como un parámetro de tipo ('{sub}').",
                         "Define el tipo con un struct o un tipo concreto.", texto=n.dato)
                sub = T.INVALIDO
        N.cerrar(az)
        az.ambito = anterior
        nombrado.fijar(sub)
    nombrado.resolver = lambda: N.resolver_objeto(az, obj)
    N.declarar(az, obj, n)
    az.tipos_declarados.append((obj, n))
    return _pendiente(obj, resolver)


def _revisar_tipo_declarado(az: N.Analizador, obj: Objeto, n: Nodo) -> None:
    """Un tipo no se contiene a sí mismo y sus métodos no chocan con sus campos."""
    t = obj.tipo
    if not isinstance(t, T.Nombrado):
        return
    if _contiene(t._sub, t, 0):
        reportar(az, N.R_TIPOS, n, f"El tipo '{t.nombre}' se contiene a sí mismo: ocuparía memoria infinita.",
                 f"Usa un puntero para la referencia recursiva: *{t.nombre}, o un slice []{t.nombre}.",
                 texto=t.nombre)
        t.fijar(T.INVALIDO)
        return
    sub = t._sub
    if isinstance(sub, T.Struct):
        for nombre, metodo in t.metodos.items():
            if any(c.nombre == nombre for c in sub.campos):
                reportar(az, N.R_METODOS, metodo.nodo or n,
                         f"El tipo '{t.nombre}' tiene un campo y un método llamados '{nombre}'.",
                         "Cambia el nombre del método o del campo.", texto=nombre)


def _contiene(t: T.Tipo | None, buscado: T.Nombrado, profundidad: int, vistos: tuple = ()) -> bool:
    """True si `t` contiene a `buscado` por valor: en un campo, como elemento de un arreglo o embebido en una interfaz.

    Una instancia cuenta como su genérico (type A[P any] struct{ a A[*P] }).
    """
    if t is None or profundidad > 40:
        return False
    if isinstance(t, T.Nombrado):
        if t.base() is buscado:
            return True
        if any(t is v for v in vistos) or (t._sub is None and t.origen is None):
            return False
        if t.origen is not None and isinstance(t.origen._sub, T.Nombrado):
            return _contiene(t.origen._sub, buscado, profundidad + 1, (*vistos, t))  # type N[P any] M[P]
        t.subyacente()  # calcula el de una instancia
        return _contiene(t._sub, buscado, profundidad + 1, (*vistos, t))
    if isinstance(t, T.Struct):
        return any(_contiene(c.tipo, buscado, profundidad + 1, vistos) for c in t.campos)
    if isinstance(t, T.Arreglo):
        return _contiene(t.elem, buscado, profundidad + 1, vistos)
    if isinstance(t, T.Interfaz):
        partes = t.embebidos + [x.tipo for u in t.uniones for x in u]
        return any(_contiene(e, buscado, profundidad + 1, vistos) for e in partes)
    return False


# ---------------------------------------------------------------------------
# Funciones y métodos
# ---------------------------------------------------------------------------

def _registrar_funcion(az: N.Analizador, n: Nodo) -> list[Objeto]:
    """Registra `func f(...)`; init no se declara (no se puede nombrar) y puede repetirse."""
    obj = Objeto(n.dato, "func", None, n.linea, n)
    n.objeto = obj

    def resolver():
        """Resuelve la firma, con los parámetros de tipo en un ámbito propio."""
        obj.tipo = firma_funcion(az, n)
    _pendiente(obj, resolver)
    if n.dato == "init" or n.dato == "_":
        return [obj]
    N.declarar(az, obj, n)
    return [obj]


def firma_funcion(az: N.Analizador, n: Nodo, receptor_tparams: list[T.ParamTipo] | None = None) -> T.Firma:
    """Firma de un FuncDecl, MethodDecl o FuncLit (sin el receptor)."""
    tparams_nodos = [h for h in n.hijos if h.tipo == "TypeParam"]
    sig = [h for h in n.hijos if h.tipo in ("Param", "Params", "Results")]
    N.abrir(az, n.dato or "func")
    # Antes que los propios: la restricción de un método genérico puede nombrar los del receptor.
    for p in receptor_tparams or []:
        az.ambito.objetos[p.nombre] = Objeto(p.nombre, "tipo", p)
    tparams = N.declarar_tparams(az, tparams_nodos) if tparams_nodos else []
    firma = N.firma_de(az, sig, n, tparams)
    N.cerrar(az)
    n.tparams_firma = tparams
    return firma


def _registrar_metodo(az: N.Analizador, n: Nodo) -> Objeto | None:
    """Registra un método en su tipo receptor: tiene que ser un tipo definido de este paquete."""
    receptor = n.hijos[0]
    if not receptor.hijos:
        return None
    t_nodo = receptor.hijos[0]
    puntero = getattr(t_nodo, "clase", "") == "puntero"
    base_nodo = t_nodo.hijos[0] if puntero else t_nodo
    nombre_base = base_nodo.dato.split("[")[0]
    obj = Objeto(n.dato, "func", None, n.linea, n)
    obj.receptor_puntero = puntero
    n.objeto = obj
    tipo_obj = az.global_.objetos.get(nombre_base)
    if "." in nombre_base:
        paquete = az.global_.objetos.get(nombre_base.split(".")[0])
        if paquete is not None:
            paquete.usar()  # el error es el receptor de otro paquete, no un import sin usar
    if tipo_obj is not None and tipo_obj.clase == "tipo" and tipo_obj.tipo is None:
        # Un alias (type A = *T) como receptor: vale si nombra un tipo definido de este paquete.
        N.resolver_objeto(az, tipo_obj)
        destino = tipo_obj.tipo
        if isinstance(destino, T.Puntero) and isinstance(destino.base, T.Nombrado) and not puntero:
            puntero, destino = True, destino.base
            obj.receptor_puntero = True
        if isinstance(destino, T.Nombrado) and destino.targs:
            reportar(az, N.R_METODOS, receptor, f"No se pueden declarar métodos en '{destino}': es un tipo genérico ya "
                                                "instanciado.",
                     f"Declara el método en el genérico: func (x {destino.nombre}[T]) ...", texto=nombre_base)
            return _pendiente(obj, lambda: setattr(obj, "tipo", firma_funcion(az, n)))
        if isinstance(destino, T.Nombrado) and destino.paquete == az.paquete and not destino.targs:
            tipo_obj = next((o for o in az.global_.objetos.values()
                             if o.clase == "tipo" and o.tipo is destino), tipo_obj)
    if tipo_obj is None or tipo_obj.clase != "tipo" or not isinstance(tipo_obj.tipo, T.Nombrado):
        if tipo_obj is None and "." not in nombre_base and nombre_base not in az.universo.objetos:
            reportar(az, N.R_ID, receptor, f"El tipo receptor '{nombre_base}' no está declarado.",
                     f"Declara el tipo con 'type {nombre_base} ...' antes de agregarle métodos.", texto=nombre_base)
        else:
            reportar(az, N.R_METODOS, receptor,
                     f"No se pueden declarar métodos en '{nombre_base}': el receptor tiene que ser un tipo "
                     "definido en este paquete.",
                     f"Define un tipo propio (type Mi{nombre_base.capitalize()} {nombre_base}) y agrégale el método.",
                     texto=nombre_base)
        return _pendiente(obj, lambda: setattr(obj, "tipo", firma_funcion(az, n)))
    nombrado: T.Nombrado = tipo_obj.tipo
    obj.nombrado = nombrado
    for h in base_nodo.hijos if getattr(base_nodo, "clase", "") == "generico" else []:
        if not getattr(h, "es_nombre", False):
            reportar(az, N.R_GEN, receptor, f"Entre los corchetes del receptor van nombres, no el tipo '{h.dato}'.",
                     f"Escribe el receptor así: ({receptor.dato or 'x'} {nombre_base}[T]).", texto=h.dato)
    args_receptor = [h.dato for h in base_nodo.hijos] if getattr(base_nodo, "clase", "") == "generico" else []

    def resolver():
        """Firma del método, con los parámetros de tipo del receptor (`func (l *Lista[T])`)."""
        N.resolver_objeto(az, tipo_obj)
        sub = nombrado._sub
        if isinstance(sub, (T.Puntero, T.Interfaz)) or (sub is not None and isinstance(sub.subyacente(), (T.Puntero, T.Interfaz))):
            clase = "un puntero" if isinstance(sub.subyacente(), T.Puntero) else "una interfaz"
            reportar(az, N.R_METODOS, receptor,
                     f"No se pueden declarar métodos en '{nombre_base}' porque es {clase}.",
                     "Los métodos van en tipos struct o en tipos definidos sobre otros tipos.", texto=nombre_base)
        if len(args_receptor) != len(nombrado.tparams):
            if nombrado.tparams:
                reportar(az, N.R_GEN, receptor,
                         f"El receptor tiene que nombrar los {len(nombrado.tparams)} parámetro(s) de tipo de '{nombre_base}'.",
                         f"Escribe el receptor así: ({receptor.dato} *{nombre_base}[{', '.join(p.nombre for p in nombrado.tparams)}]).",
                         texto=nombre_base)
            else:
                reportar(az, N.R_GEN, receptor, f"'{nombre_base}' no es genérico: el receptor no lleva corchetes.",
                         f"Escribe el receptor como ({receptor.dato} {nombre_base}).", texto=nombre_base)
        tps = [T.ParamTipo(nombre if nombre != "_" else original.nombre)
               for nombre, original in zip(args_receptor, nombrado.tparams)]
        # Las restricciones nombran a los parámetros del tipo: se pasan a los del receptor.
        mapa = dict(zip(nombrado.tparams, tps))
        for p, original in zip(tps, nombrado.tparams):
            p.restriccion = T.sustituir(original.restriccion, mapa)
        obj.tparams_receptor = tps
        obj.tipo = firma_funcion(az, n, tps)
    if n.dato != "_":
        if n.dato in nombrado.metodos:
            previo = nombrado.metodos[n.dato]
            reportar(az, N.R_METODOS, n, f"El tipo '{nombre_base}' ya tiene un método '{n.dato}' (línea {previo.linea}).",
                     "Cada método de un tipo necesita un nombre distinto.", texto=n.dato)
        else:
            nombrado.metodos[n.dato] = obj
    if not az.silencioso:
        obj.simbolo = Simbolo(nombre=f"{nombre_base}.{n.dato}", tipo="…", categoria="Método",
                              ambito="global", linea=n.linea)
        az.simbolos.append(obj.simbolo)
    return _pendiente(obj, resolver)


def firma_metodo(obj: Objeto, receptor: T.Nombrado) -> T.Firma | None:
    """Firma de un método visto desde una instancia (`Lista[int]`): sustituye los parámetros del receptor."""
    if obj.estado == "pendiente" and obj.resolver is not None:
        obj.estado = "resolviendo"
        obj.resolver()
        obj.estado = "listo"
        if obj.simbolo is not None:
            obj.simbolo.tipo = str(obj.tipo) if obj.tipo is not None else "…"
    firma = obj.tipo
    if not isinstance(firma, T.Firma):
        return None
    if receptor is not None and receptor.targs and obj.tparams_receptor:
        firma = T.sustituir(firma, dict(zip(obj.tparams_receptor, receptor.targs)))
    elif receptor is not None and receptor.origen is None and obj.tparams_receptor and receptor.tparams:
        firma = T.sustituir(firma, dict(zip(obj.tparams_receptor, receptor.tparams)))
    return firma


# ---------------------------------------------------------------------------
# Revisiones del programa completo
# ---------------------------------------------------------------------------

def _revisar_main_e_init(az: N.Analizador, ast: Nodo, paquete: str) -> None:
    """func main e init sin parámetros ni resultados; el paquete main declara func main."""
    hay_main = False
    for h in ast.hijos:
        if h.tipo != "FuncDecl" or h.dato not in ("main", "init"):
            if paquete == "main" and h.dato == "main" and h.tipo in _DECLARACIONES:
                reportar(az, N.R_MAIN, h, "En el paquete main, 'main' solo puede declararse como función.",
                         "Usa otro nombre para esta declaración.", texto="main")
            continue
        if h.dato == "main" and paquete != "main":
            continue
        hay_main = hay_main or h.dato == "main"
        firma = getattr(getattr(h, "objeto", None), "tipo", None)
        tparams = [x for x in h.hijos if x.tipo == "TypeParam"]
        if tparams:
            reportar(az, N.R_MAIN, h, f"func {h.dato} no puede tener parámetros de tipo.",
                     f"Escribe func {h.dato}() sin corchetes.", texto=h.dato)
        if isinstance(firma, T.Firma) and (firma.params or firma.resultados):
            reportar(az, N.R_MAIN, h, f"func {h.dato} no recibe parámetros ni devuelve resultados.",
                     f"Escribe func {h.dato}() {{ ... }}; los argumentos del programa están en os.Args.",
                     texto=h.dato)
        if not any(x.tipo == "Block" for x in h.hijos):
            reportar(az, N.R_MAIN, h, f"func {h.dato} necesita un cuerpo.", f"Escribe func {h.dato}() {{ ... }}.",
                     texto=h.dato)
    if paquete == "main" and not hay_main:
        clausula = next(h for h in ast.hijos if h.tipo == "PackageClause")
        reportar(az, N.R_MAIN, clausula, "El paquete main no declara func main: el programa no tiene por dónde empezar.",
                 "Agrega func main() { ... } con el código que se ejecuta al iniciar.", texto="main")


def sin_usar(az: N.Analizador) -> None:
    """Regla Declaraciones sin usar: variables locales, imports y etiquetas que nunca se usan."""
    for nodo, copias in az.importados_con_punto:
        if not any(obj.simbolo.usos for obj in copias):
            ruta = nodo.dato.strip('"`')
            reportar(az, N.R_USO, nodo, f"El paquete '{ruta}' se importa pero no se usa.",
                     "Quita el import o usa el paquete.", texto=ruta)
    for obj, nodo in az.por_usar:
        if obj.simbolo is None or obj.simbolo.usos > 0:
            continue
        if obj.clase == "paquete":
            reportar(az, N.R_USO, nodo, f"El paquete '{obj.nombre}' se importa pero no se usa.",
                     "Quita el import o usa el paquete.", texto=obj.nombre)
        elif obj.clase == "etiqueta":
            reportar(az, N.R_ETIQ, nodo, f"La etiqueta '{obj.nombre}' se define pero no se usa.",
                     "Quita la etiqueta o úsala con break, continue o goto.", texto=obj.nombre)
        elif not obj.es_global:
            reportar(az, N.R_USO, nodo, f"La variable '{obj.nombre}' se declara pero nunca se usa.",
                     f"Usa '{obj.nombre}' o quita su declaración; en un for range, "
                     "cambia la variable que no necesitas por '_'.", texto=obj.nombre)
