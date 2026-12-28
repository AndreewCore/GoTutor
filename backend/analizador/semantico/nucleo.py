"""Estado del análisis: reglas, objetos, ámbitos, tipos escritos y declaraciones.

El recorrido va en tres pasos, como el de go/types:
  1. Se registran los imports y todas las declaraciones de nivel superior
     (así una función o un tipo se usan antes de su declaración).
  2. Cada declaración se resuelve al pedirla (perezosa) o en orden.
  3. Se revisan los cuerpos de las funciones y, al final, lo que solo se
     sabe con todo el programa visto: variables sin usar, func main, tipos
     recursivos.
"""

from __future__ import annotations

from ..modelos import ErrorAnalisis, Nodo, Simbolo, columna
from . import constantes as C
from . import tipos as T

# ---------------------------------------------------------------------------
# Reglas: el prefijo [Regla] de cada mensaje
# ---------------------------------------------------------------------------
# Las seis de la Tabla 11:
R_ID = "Identificadores"
R_OP = "Operaciones permitidas"
R_CONV = "Conversión"
R_CTRL = "Estructuras de control"
R_RET = "Retorno de funciones"
R_ASIG = "Asignación de tipo"
# Agregadas después de la sustentación (v0.3.1):
R_LLAM = "Llamadas a funciones"
R_CONST = "Constantes"
R_USO = "Declaraciones sin usar"
# Agregadas al seguir toda la especificación:
R_REDECL = "Redeclaración"
R_CORTA = "Declaración corta"
R_ASIGS = "Asignaciones"
R_TERM = "Sentencias terminantes"
R_ETIQ = "Etiquetas"
R_VACIO = "Identificador vacío"
R_MAIN = "Funciones main e init"
R_REPR = "Representación de constantes"
R_TIPOS = "Declaraciones de tipo"
R_METODOS = "Métodos"
R_SEL = "Selectores"
R_IND = "Índices"
R_LIT = "Literales compuestos"
R_INTEG = "Funciones integradas"
R_PAQ = "Paquetes"
R_INTERF = "Interfaces"
R_GEN = "Genéricos"
R_CANAL = "Canales"
R_INIC = "Inicialización"


class Objeto:
    """Lo que nombra un identificador: variable, constante, tipo, función, paquete, integrada o etiqueta.

    Las declaraciones de nivel superior empiezan `pendiente` y se resuelven
    la primera vez que se usan (`resolver`), lo que permite usarlas antes
    de su declaración y detectar ciclos (`resolviendo`).
    """

    def __init__(self, nombre: str, clase: str, tipo: T.Tipo | None = None, linea: int = 0,
                 nodo: Nodo | None = None):
        """Objeto `nombre` de la clase dada ("var", "const", "tipo", "func", "paquete", "integrada", "nil", "etiqueta")."""
        self.nombre = nombre
        self.clase = clase
        self.tipo = tipo
        self.linea = linea
        self.nodo = nodo
        self.valor = None
        self.simbolo: Simbolo | None = None
        self.estado = "listo"
        self.resolver = None
        self.paquete = None
        self.es_parametro = False
        self.es_global = False
        self.receptor_puntero = False
        self.tparams_receptor: list[T.ParamTipo] = []
        self.exportado = nombre[:1].isupper()
        self.supuesto = False  # se declaró solo para no repetir "no ha sido declarado"
        self.referencias: list[Objeto] = []

    def usar(self) -> None:
        """Cuenta un uso (lo que lee la tabla de símbolos y la regla de sin usar)."""
        if self.simbolo is not None:
            self.simbolo.usos += 1


class Ambito:
    """Un bloque de la tabla de símbolos: universo, global, función o bloque."""

    def __init__(self, nombre: str, padre: Ambito | None = None, funcion: bool = False):
        """Crea el ámbito dentro de `padre`; `funcion` marca el de una función (parámetros y cuerpo)."""
        self.nombre = nombre
        self.padre = padre
        self.objetos: dict[str, Objeto] = {}
        self.funcion = funcion
        # "global" y "main" se muestran solos; lo anidado se encadena: "main › if".
        if padre is None or padre.ruta in ("universo", "global"):
            self.ruta = nombre
        else:
            self.ruta = f"{padre.ruta} › {nombre}"


class Funcion:
    """La función que se está revisando: su firma y sus resultados con nombre."""

    def __init__(self, nombre: str, firma: T.Firma, nombrados: list[Objeto]):
        """Contexto para los return de la función `nombre`."""
        self.nombre = nombre
        self.firma = firma
        self.nombrados = nombrados


class Analizador:
    """Estado compartido por todo el recorrido (`az`)."""

    def __init__(self, codigo: str, silencioso: bool = False, paquete: str = ""):
        """Prepara el análisis de `codigo`; `silencioso` no reporta (resúmenes de paquetes)."""
        from . import universo
        self.codigo = codigo
        self.lineas = codigo.split("\n")
        self.errores: list[ErrorAnalisis] = []
        self.simbolos: list[Simbolo] = []
        self.silencioso = silencioso
        self.paquete = paquete  # nombre para mostrar los tipos de un resumen (time.Duration)
        self.universo = universo.ambito()
        self.global_ = Ambito("global", self.universo)
        self.ambito = self.global_
        self.funcion: Funcion | None = None
        # Variables locales, imports y etiquetas que se revisan al final por si no se usaron.
        self.por_usar: list[tuple[Objeto, Nodo]] = []
        # Tipos declarados, para buscar los que se contienen a sí mismos.
        self.tipos_declarados: list[tuple[Nombrado, Nodo]] = []
        self.importa_con_punto = False
        # Un `import . "fmt"` y los nombres que trajo, para saber si se usó alguno.
        self.importados_con_punto: list[tuple[Nodo, list[Objeto]]] = []
        self.iota: int | None = None
        # Bytes que aún pueden ocupar los strings constantes (ver E._reservar_texto).
        self.memoria_textos = 64 * 1024 * 1024
        # Pila de for/switch/select abiertos para break y continue: (clase, etiqueta).
        self.saltos: list[tuple[str, str | None]] = []
        self.etiquetas: dict[str, Objeto] | None = None
        # Revisiones que necesitan todos los tipos ya resueltos (ver `luego`).
        self.diferidas: list = []
        # Variable o función que se está revisando: sus referencias a otras se guardan en
        # `referencias` para buscar ciclos de inicialización.
        self.dueno: Objeto | None = None
        # Declaraciones de nivel superior que se están resolviendo, de afuera hacia adentro.
        self.resolviendo: list[Objeto] = []
        # Errores ya reportados (regla, línea, mensaje) para no repetirlos.
        self._vistos: set = set()


Nombrado = T.Nombrado


# ---------------------------------------------------------------------------
# Reportar
# ---------------------------------------------------------------------------

def reportar(az: Analizador, regla: str, nodo: Nodo, mensaje: str, sugerencia: str = "",
             texto: str | None = None) -> None:
    """Agrega un error "[<regla>] mensaje" en la línea de `nodo` y lo marca en el árbol.

    Los nodos solo guardan la línea: la columna es la de `texto` (por
    defecto `nodo.dato`) dentro de esa línea.
    """
    if az.silencioso or nodo is None:
        return
    clave = (regla, nodo.linea, mensaje)
    if clave in az._vistos:
        return
    az._vistos.add(clave)
    nodo.error = "sem"
    az.errores.append(ErrorAnalisis("sem", nodo.linea, _columna_de(az, nodo.linea, texto or nodo.dato),
                                    f"[{regla}] {mensaje}", sugerencia))


def _columna_de(az: Analizador, linea: int, texto: str) -> int:
    """Columna de la primera aparición de `texto` en `linea`, o 1 si no aparece."""
    if not 1 <= linea <= len(az.lineas):
        return 1
    inicio = sum(len(l) + 1 for l in az.lineas[:linea - 1])
    posicion = az.lineas[linea - 1].find(texto) if texto else -1
    return columna(az.codigo, inicio + max(posicion, 0))


# ---------------------------------------------------------------------------
# Ámbitos y tabla de símbolos
# ---------------------------------------------------------------------------

def abrir(az: Analizador, nombre: str, funcion: bool = False) -> None:
    """Entra a un ámbito nuevo dentro del actual."""
    az.ambito = Ambito(nombre, az.ambito, funcion)


def cerrar(az: Analizador) -> None:
    """Vuelve al ámbito padre."""
    if az.ambito.padre is not None:
        az.ambito = az.ambito.padre


_CATEGORIAS = {"var": "Variable", "const": "Constante", "tipo": "Tipo", "func": "Función",
               "paquete": "Paquete", "etiqueta": "Etiqueta"}


def declarar(az: Analizador, obj: Objeto, nodo: Nodo | None = None, categoria: str | None = None,
             en_tabla: bool = True, revisar_uso: bool = False) -> Objeto:
    """Agrega `obj` al ámbito actual (o al global si es de nivel superior) y a la tabla de símbolos.

    Un nombre repetido en el mismo bloque es Redeclaración. `_` no se
    declara. Con `revisar_uso`, al final se reporta si nunca se usó.
    """
    if obj.nombre == "_":
        return obj
    ambito = az.ambito
    olvidar_supuesto(az, obj.nombre)
    previo = ambito.objetos.get(obj.nombre)
    if previo is not None and nodo is not None:
        donde = f" en la línea {previo.linea}" if previo.linea else ""
        reportar(az, R_REDECL, nodo,
                 f"'{obj.nombre}' ya está declarado en este bloque{donde}.",
                 f"Usa otro nombre o, si es el mismo valor, asígnalo con '=' en vez de declararlo de nuevo.",
                 texto=obj.nombre)
        return obj
    ambito.objetos[obj.nombre] = obj
    obj.es_global = ambito is az.global_
    if en_tabla and not az.silencioso:
        obj.simbolo = Simbolo(nombre=obj.nombre, tipo=texto_simbolo(obj),
                              categoria=categoria or _CATEGORIAS.get(obj.clase, obj.clase),
                              ambito=ambito.ruta, linea=obj.linea)
        az.simbolos.append(obj.simbolo)
    if revisar_uso and nodo is not None:
        az.por_usar.append((obj, nodo))
    return obj


def olvidar_supuesto(az: Analizador, nombre: str) -> None:
    """Quita un nombre que solo se supuso al usarlo antes de su declaración, para declararlo de verdad."""
    previo = az.ambito.objetos.get(nombre)
    if previo is not None and previo.supuesto:
        del az.ambito.objetos[nombre]


def texto_simbolo(obj: Objeto) -> str:
    """Tipo que muestra la tabla de símbolos: una constante sin tipo, con su tipo por defecto."""
    if obj.clase == "paquete":
        return "paquete"
    if obj.clase == "etiqueta":
        return "etiqueta"
    if obj.tipo is None:
        return "…"
    if obj.clase == "tipo" and isinstance(obj.tipo, T.Nombrado):
        return str(obj.tipo._sub) if obj.tipo._sub is not None else "…"
    return T.mostrar(obj.tipo) if obj.tipo is not T.INVALIDO else "error"


def actualizar_simbolo(obj: Objeto) -> None:
    """Pone en la tabla el tipo de un objeto resuelto después de declararlo."""
    if obj.simbolo is not None:
        obj.simbolo.tipo = texto_simbolo(obj)


def buscar(az: Analizador, nombre: str) -> Objeto | None:
    """Busca `nombre` del ámbito actual hacia el universo, sin contar un uso ni reportar."""
    actual = az.ambito
    while actual is not None:
        obj = actual.objetos.get(nombre)
        if obj is not None:
            return obj
        actual = actual.padre
    return None


def identificador(az: Analizador, nombre: str, nodo: Nodo, usar: bool = True) -> Objeto | None:
    """Regla Identificadores: resuelve `nombre`; si no existe lo reporta y devuelve None.

    Con `usar` cuenta un uso. Una declaración de nivel superior pendiente se
    resuelve aquí.
    """
    obj = buscar(az, nombre)
    if obj is None:
        if az.importa_con_punto:
            return None  # puede venir de un paquete importado con '.' que no se conoce
        reportar(az, R_ID, nodo, f"El identificador '{nombre}' no ha sido declarado en este ámbito.",
                 f"Declara '{nombre}' con 'var {nombre} <tipo>' o '{nombre} := <valor>' antes de usarlo.",
                 texto=nombre)
        if not az.silencioso:
            az.simbolos.append(Simbolo(nombre=nombre, tipo="error", categoria="Sin declarar",
                                       ambito=az.ambito.ruta, linea=nodo.linea, error=True))
            # Se declara para no repetir el error en cada uso.
            supuesto = Objeto(nombre, "var", T.INVALIDO, nodo.linea)
            supuesto.supuesto = True
            az.ambito.objetos.setdefault(nombre, supuesto)
        return None
    referir(az, obj)
    resolver_objeto(az, obj, nodo)
    if usar:
        obj.usar()
    return obj


def referir(az: Analizador, obj: Objeto | None) -> None:
    """Anota que la declaración en curso menciona a `obj` (spec §Package initialization)."""
    if az.dueno is not None and obj is not None and obj.clase in ("var", "func") \
            and (obj.es_global or obj.clase == "func") and obj not in az.dueno.referencias:
        az.dueno.referencias.append(obj)


def luego(az: Analizador, revision) -> None:
    """Deja `revision()` para cuando todos los tipos estén resueltos.

    `type T map[T]int` o `[M Mapa[K], K comparable]` se leen antes de conocer
    el tipo o la restricción que hay que revisar.
    """
    if not az.silencioso:
        az.diferidas.append(revision)


def resolver_objeto(az: Analizador, obj: Objeto, nodo: Nodo | None = None) -> None:
    """Resuelve una declaración de nivel superior la primera vez que se usa."""
    if obj.estado == "pendiente":
        obj.estado = "resolviendo"
        # Se resuelve en el ámbito global, sin la función ni los saltos de quien la pidió.
        guardado = (az.ambito, az.funcion, az.iota, az.saltos, az.etiquetas, az.dueno)
        az.ambito, az.funcion, az.iota, az.saltos, az.etiquetas = az.global_, None, None, [], None
        az.dueno = obj if obj.clase == "var" else None
        az.resolviendo.append(obj)
        try:
            obj.resolver()
        finally:
            az.resolviendo.pop()
            az.ambito, az.funcion, az.iota, az.saltos, az.etiquetas, az.dueno = guardado
        obj.estado = "listo"
        actualizar_simbolo(obj)
    elif obj.estado == "resolviendo" and obj.clase in ("const", "var"):
        # Se señala la declaración del objeto del ciclo, como Go, no el lugar donde se cierra.
        reportar(az, R_INIC, obj.nodo or nodo,
                 f"Ciclo de inicialización: el valor de '{obj.nombre}' depende de sí mismo.",
                 "Rompe el ciclo: una constante o variable no puede usarse en su propio valor.",
                 texto=obj.nombre)
        obj.tipo = T.INVALIDO
        obj.estado = "listo"


# ---------------------------------------------------------------------------
# Tipos escritos en el código (nodos Type y MapType)
# ---------------------------------------------------------------------------

def tipo_de(az: Analizador, n: Nodo, restriccion: bool = False) -> T.Tipo:
    """Tipo que denota el nodo `n` (Type, MapType o una expresión que nombra un tipo).

    Con `restriccion`, se permiten uniones y ~T (dentro de [T ...]).
    """
    from . import expresiones as E
    if n is None:
        return T.INVALIDO
    if n.tipo == "MapType":
        clave, valor = tipo_de(az, n.hijos[0]), tipo_de(az, n.hijos[1])
        if T.invalido(clave) or T.invalido(valor):
            return T.INVALIDO
        luego(az, lambda: _revisar_clave(az, n, clave))
        _elemento_usable(az, clave, n)
        _elemento_usable(az, valor, n)
        return T.Map(clave, valor)
    if n.tipo != "Type":
        op = E.evaluar(az, n)
        if op.modo == E.TIPO:
            return E.instanciado(az, op.tipo, n)
        if op.modo != E.INVALIDO:
            reportar(az, R_ID, n, f"'{E.texto_expr(n)}' no es un tipo.", "Escribe un tipo: int, []string, Persona...")
        return T.INVALIDO
    clase = getattr(n, "clase", "nombre")
    if clase == "nombre":
        return _tipo_nombrado(az, n, n.dato)
    if clase == "generico":
        base = _tipo_nombrado(az, n, n.dato.split("[")[0], generico=True)
        return instanciar_tipo(az, n, base, [tipo_de(az, h) for h in n.hijos])
    # Un tipo compuesto de uno inválido también es inválido: así no se arrastran errores (*inválido).
    if clase == "slice":
        elem = _elemento_usable(az, tipo_de(az, n.elemento), n)
        return T.Slice(elem) if not T.invalido(elem) else T.INVALIDO
    if clase == "arreglo":
        largo, elem = largo_arreglo(az, n.largo), _elemento_usable(az, tipo_de(az, n.hijos[0]), n)
        return T.Arreglo(largo, elem) if not T.invalido(elem) else T.INVALIDO
    if clase == "puntero":
        base = _elemento_usable(az, tipo_de(az, n.hijos[0]), n)
        return T.Puntero(base) if not T.invalido(base) else T.INVALIDO
    if clase == "func":
        return firma_de(az, n.firma, n)
    if clase == "chan":
        direccion = (T.Canal.ENVIO if n.dato.startswith("chan<-") else
                     T.Canal.RECEPCION if n.dato.startswith("<-") else T.Canal.AMBOS)
        elem = _elemento_usable(az, tipo_de(az, n.hijos[0]), n)
        return T.Canal(elem, direccion) if not T.invalido(elem) else T.INVALIDO
    if clase == "struct":
        return struct_de(az, n.hijos, n)
    if clase == "interfaz":
        return interfaz_de(az, n)
    if clase in ("union", "tilde"):
        terminos = terminos_de(az, n)
        if not restriccion:
            reportar(az, R_GEN, n, f"'{n.dato}' solo puede usarse como restricción de un parámetro de tipo.",
                     "Escríbelo entre los corchetes de un genérico: func f[T ~int | ~float64]().")
            return T.INVALIDO
        i = T.Interfaz(uniones=[terminos])
        i.implicita = True
        return i
    if clase == "variadico":
        return T.Slice(tipo_de(az, n.hijos[0]))
    return T.INVALIDO


def _revisar_clave(az: Analizador, n: Nodo, clave: T.Tipo) -> None:
    """La clave de un map es comparable; un parámetro de tipo lo es si lo dice su restricción (spec §Map types)."""
    if T.invalido(clave.subyacente()) or T.comparable(clave):
        return
    sugerencia = ("Usa como clave un tipo básico, un puntero, un struct o un arreglo de comparables; "
                  "no un slice, un map ni una función.")
    if isinstance(clave, T.ParamTipo):
        sugerencia = f"Restringe el parámetro de tipo: [{clave} comparable]."
    reportar(az, R_TIPOS, n, f"La clave de un map tiene que ser comparable con ==, y '{clave}' no lo es.",
             sugerencia, texto="map")


def _elemento_usable(az: Analizador, t: T.Tipo, n: Nodo) -> T.Tipo:
    """Revisa, con los tipos ya resueltos, que `t` no sea una interfaz que solo sirve de restricción."""
    if not T.invalido(t):
        luego(az, lambda: tipo_usable(az, t, n))
    return t


def _tipo_nombrado(az: Analizador, n: Nodo, texto: str, generico: bool = False) -> T.Tipo:
    """Resuelve `T` o `pkg.T` a un tipo; reporta si no existe o no es un tipo."""
    from . import expresiones as E
    if "." in texto:
        paquete, nombre = texto.split(".", 1)
        obj_paq = identificador(az, paquete, n)
        if obj_paq is None or obj_paq.clase != "paquete":
            if obj_paq is not None:
                reportar(az, R_ID, n, f"'{paquete}' no es un paquete importado.", f"Importa el paquete con import \"{paquete}\".")
            return T.INVALIDO
        obj = E.miembro_paquete(az, obj_paq, nombre, n)
        if obj is None:
            return T.INVALIDO
    else:
        obj = identificador(az, texto, n)
        if obj is None:
            return T.INVALIDO
    if obj.clase != "tipo":
        reportar(az, R_ID, n, f"'{texto}' no es un tipo.",
                 f"'{texto}' es {'una variable' if obj.clase == 'var' else 'un valor'}; escribe un tipo.", texto=texto)
        return T.INVALIDO
    tipo = obj.tipo
    if tipo is None:
        # Un alias que se nombra a sí mismo mientras se resuelve (spec §Alias declarations).
        # Si en medio hay un tipo definido (type a = func(c); type c struct{ a }) el ciclo es válido.
        desde = az.resolviendo.index(obj) if obj in az.resolviendo else 0
        if all(isinstance(o.nodo, Nodo) and o.nodo.tipo == "TypeAlias" for o in az.resolviendo[desde:]):
            reportar(az, R_TIPOS, obj.nodo or n, f"El alias '{texto}' se define a partir de sí mismo.",
                     f"Declara un tipo nuevo, sin '=': type {texto} ...", texto=texto)
        return T.INVALIDO
    alias_tparams = getattr(obj, "alias_tparams", None)
    if alias_tparams:
        if not generico:
            reportar(az, R_GEN, n, f"El tipo genérico '{texto}' necesita sus argumentos de tipo.",
                     f"Escribe los tipos entre corchetes: {texto}[int].", texto=texto)
            return T.INVALIDO
        return AliasGenerico(texto, alias_tparams, tipo)
    if isinstance(tipo, T.Nombrado) and tipo.tparams and not generico:
        reportar(az, R_GEN, n, f"El tipo genérico '{texto}' necesita sus argumentos de tipo.",
                 f"Escribe los tipos entre corchetes: {texto}[int].", texto=texto)
        return T.INVALIDO
    return tipo


def instanciar_tipo(az: Analizador, n: Nodo, base: T.Tipo, targs: list[T.Tipo]) -> T.Tipo:
    """`Lista[int]`: revisa la cantidad de argumentos y las restricciones, y crea la instancia."""
    from . import genericos
    if T.invalido(base) or any(T.invalido(a) for a in targs):
        return T.INVALIDO
    if isinstance(base, AliasGenerico):
        if len(targs) != len(base.tparams):
            reportar(az, R_GEN, n, f"'{base.nombre}' espera {len(base.tparams)} argumento(s) de tipo y recibió {len(targs)}.",
                     "Escribe un tipo por cada parámetro.")
            return T.INVALIDO
        luego(az, lambda: genericos.revisar_restricciones(az, n, base.tparams, targs, base.nombre))
        return T.sustituir(base.tipo, dict(zip(base.tparams, targs)))
    if not isinstance(base, T.Nombrado) or not base.tparams:
        reportar(az, R_GEN, n, f"'{base}' no es un tipo genérico: no lleva argumentos entre corchetes.",
                 f"Quita los corchetes: usa '{base}' solo.")
        return T.INVALIDO
    if len(targs) != len(base.tparams):
        reportar(az, R_GEN, n, f"'{base}' espera {len(base.tparams)} argumento(s) de tipo y recibió {len(targs)}.",
                 f"Escribe un tipo por cada parámetro: {base.nombre}[{', '.join(p.nombre for p in base.tparams)}].")
        return T.INVALIDO
    luego(az, lambda: genericos.revisar_restricciones(az, n, base.tparams, targs, str(base)))
    return T.instanciar(base, targs)


class AliasGenerico(T.Tipo):
    """`type A[P any] = ...`: solo existe para instanciarlo con A[int] (spec §Alias declarations)."""

    def __init__(self, nombre: str, tparams: list[T.ParamTipo], tipo: T.Tipo):
        """Alias `nombre` con sus parámetros y el tipo de la derecha."""
        self.nombre = nombre
        self.tparams = tparams
        self.tipo = tipo

    def subyacente(self) -> T.Tipo:
        """Sin instanciar no tiene subyacente útil."""
        return T.INVALIDO

    def __str__(self) -> str:
        """El nombre del alias."""
        return self.nombre


def largo_arreglo(az: Analizador, n: Nodo | None) -> int | None:
    """Longitud de un arreglo: una constante entera no negativa (spec §Array types)."""
    from . import expresiones as E
    if n is None:
        return None
    op = E.valor(az, n)
    if op.modo == E.INVALIDO:
        return None
    entero = op.modo == E.CONST and (T.es_entero(op.tipo) or (
        T.sin_tipo(op.tipo) and C.representar(op.valor, T.SIN_TIPO_INT)[1] is None))
    if not entero:
        reportar(az, R_TIPOS, n, f"La longitud de un arreglo tiene que ser una constante entera, y '{E.texto_expr(n)}' no lo es.",
                 "Usa un número o una constante: [5]int, [N]int con const N = 5. Para un tamaño variable usa un slice.",
                 texto=E.texto_expr(n))
        return None
    largo = int(C.representar(op.valor, T.SIN_TIPO_INT)[0])
    if largo < 0:
        reportar(az, R_TIPOS, n, f"La longitud de un arreglo no puede ser negativa ({largo}).",
                 "Usa 0 o un número positivo.", texto=E.texto_expr(n))
        return None
    return largo


def firma_de(az: Analizador, hijos: list[Nodo], nodo: Nodo, tparams: list[T.ParamTipo] | None = None,
             declarar_en: bool = False) -> T.Firma:
    """Firma a partir de los hijos de una función (Param, Params, Results), como los arma el sintáctico.

    Revisa que los nombres de parámetros y resultados no se repitan.
    """
    params, resultados, variadica = [], [], False
    for h in hijos:
        if h.tipo == "Param":
            params.append(h)
        elif h.tipo == "Params":
            params.extend(p for p in h.hijos if p.tipo == "Param")
    res_nodo = next((h for h in hijos if h.tipo == "Results"), None)
    vistos: dict[str, int] = {}
    lista_params = []
    for p in params:
        t_nodo = p.hijos[0]
        if getattr(t_nodo, "variadico", False):
            variadica = True
        tipo = _elemento_usable(az, tipo_de(az, t_nodo), p)
        _nombre_repetido(az, p, vistos)
        lista_params.append(T.Var(p.dato, tipo))
    if res_nodo is not None:
        for r in res_nodo.hijos:
            if r.tipo == "Param":
                _nombre_repetido(az, r, vistos)
                resultados.append(T.Var(r.dato, _elemento_usable(az, tipo_de(az, r.hijos[0]), r)))
            else:
                resultados.append(T.Var("", _elemento_usable(az, tipo_de(az, r), r)))
    return T.Firma(lista_params, resultados, variadica, tparams)


def _nombre_repetido(az: Analizador, p: Nodo, vistos: dict[str, int]) -> None:
    """Redeclaración de un parámetro o resultado con el mismo nombre que otro de la firma."""
    if not p.dato or p.dato == "_":
        return
    if p.dato in vistos:
        reportar(az, R_REDECL, p, f"El parámetro '{p.dato}' está repetido en la firma.",
                 "Cada parámetro y resultado necesita un nombre distinto.", texto=p.dato)
    vistos[p.dato] = p.linea


def struct_de(az: Analizador, campos: list[Nodo], nodo: Nodo) -> T.Struct:
    """Struct con sus campos; un nombre de campo repetido es un error (spec §Struct types)."""
    lista, vistos = [], {}
    for c in campos:
        if c.tipo != "Field":
            continue
        t_nodo = c.hijos[0]
        tipo = _elemento_usable(az, tipo_de(az, t_nodo), c)
        embebido = _es_embebido(c, t_nodo)
        if embebido:
            base = tipo.base if isinstance(tipo, T.Puntero) else tipo
            if isinstance(tipo, T.Puntero) and (isinstance(base.subyacente(), (T.Puntero, T.Interfaz))):
                reportar(az, R_TIPOS, c, f"Un campo embebido no puede ser un puntero a '{base}'.",
                         "Embebe el tipo directamente o como puntero a un struct.", texto=c.dato)
            if not isinstance(tipo, T.Puntero):
                luego(az, lambda c=c, tipo=tipo: _embebido_puntero(az, c, tipo))
            if isinstance(base, T.ParamTipo):
                reportar(az, R_TIPOS, c, f"Un campo embebido no puede ser un parámetro de tipo ('{base}').",
                         "Dale un nombre al campo: valor T.", texto=c.dato)
        if c.dato != "_" and c.dato in vistos:
            reportar(az, R_TIPOS, c, f"El campo '{c.dato}' está repetido en el struct.",
                     "Cada campo necesita un nombre distinto (un campo embebido se llama como su tipo).", texto=c.dato)
            continue  # sin el repetido, usar el campo no da además un error de ambigüedad
        vistos[c.dato] = c.linea
        tag = next((h.dato for h in c.hijos if h.tipo == "Tag"), "")
        lista.append(T.Campo(c.dato, tipo, embebido, c.linea, C.valor_literal(tag)[1] if tag else ""))
    return T.Struct(lista)


def _embebido_puntero(az: Analizador, campo: Nodo, tipo: T.Tipo) -> None:
    """`type P *int; struct{ P }`: el tipo de un campo embebido no puede ser un puntero con nombre."""
    if isinstance(tipo.subyacente(), T.Puntero):
        reportar(az, R_TIPOS, campo, f"Un campo embebido no puede ser de tipo '{tipo}', que es un puntero.",
                 "Dale un nombre al campo o embebe el tipo al que apunta.", texto=campo.dato)


def _es_embebido(campo: Nodo, t_nodo: Nodo) -> bool:
    """Un campo es embebido si el sintáctico lo marcó así (`A` sin nombre, y no `A A`)."""
    return getattr(campo, "embebido", False)


def interfaz_de(az: Analizador, n: Nodo) -> T.Interfaz:
    """Interfaz con sus métodos, interfaces embebidas y uniones (spec §Interface types)."""
    metodos: dict[str, T.Firma] = {}
    embebidos, uniones = [], []
    for e in n.hijos:
        if e.tipo == "Method":
            nombre = e.dato.split("(")[0]
            if nombre in metodos:
                reportar(az, R_TIPOS, e, f"El método '{nombre}' está repetido en la interfaz.",
                         "Declara cada método una sola vez.", texto=nombre)
            metodos[nombre] = firma_de(az, e.hijos, e)
        elif getattr(e, "clase", "nombre") in ("union", "tilde"):
            uniones.append(terminos_de(az, e))
            luego(az, lambda e=e, u=uniones[-1]: _revisar_union(az, e, u))
        else:
            t = tipo_de(az, e)
            if isinstance(t, T.ParamTipo):
                _revisar_union(az, e, [T.Termino(False, t)])
                continue
            sub = t.subyacente() if not T.invalido(t) else T.INVALIDO
            # Un tipo que todavía se está resolviendo (subyacente inválido) se trata como interfaz embebida.
            if sub is not T.INVALIDO and not isinstance(sub, T.Interfaz):
                uniones.append([T.Termino(False, t)])
            else:
                embebidos.append(t)
    interfaz = T.Interfaz(metodos, embebidos, uniones)
    luego(az, lambda: _metodos_en_conflicto(az, n, interfaz))
    return interfaz


def _metodos_en_conflicto(az: Analizador, n: Nodo, interfaz: T.Interfaz) -> None:
    """Un método que llega por dos interfaces embebidas tiene la misma firma en todas (spec §Embedded interfaces)."""
    vistos = dict(interfaz.metodos)
    for e in interfaz.embebidos:
        sub = e.subyacente()
        for nombre, firma in (sub.metodos_todos() if isinstance(sub, T.Interfaz) else {}).items():
            if nombre in vistos and not T.identicos(vistos[nombre], firma):
                reportar(az, R_TIPOS, n, f"El método '{nombre}' llega dos veces a la interfaz con firmas distintas: "
                                         f"{vistos[nombre]} y {firma}.", "Cambia el nombre de uno de los métodos.",
                         texto=str(e))
            vistos.setdefault(nombre, firma)


def _revisar_union(az: Analizador, n: Nodo, terminos: list[T.Termino]) -> None:
    """Términos que admite una unión (spec §General interfaces): ni parámetros de tipo, ni interfaces con
    métodos o `comparable`, ni tipos que se solapan (int | ~int)."""
    for i, t in enumerate(terminos):
        if isinstance(t.tipo, T.ParamTipo):
            reportar(az, R_GEN, n, f"El parámetro de tipo '{t.tipo}' no puede ser un término de una restricción.",
                     "Usa un tipo concreto o una interfaz.", texto=str(t.tipo))
            continue
        sub = t.tipo.subyacente()
        if isinstance(sub, T.Interfaz):
            if t.tilde:
                reportar(az, R_GEN, n, f"'~{t.tipo}' no es válido: '~' no se aplica a una interfaz.", "Quita el '~'.")
            elif len(terminos) > 1 and (sub.metodos_todos() or sub.comparable()):
                reportar(az, R_GEN, n, f"'{t.tipo}' no puede ir en una unión: tiene métodos o es comparable.",
                         "Pon la interfaz en su propia línea dentro de interface{ ... }.")
            continue
        for previo in terminos[:i]:
            if not isinstance(previo.tipo.subyacente(), T.Interfaz) and (
                    T._en_termino(t.tipo, previo) or T._en_termino(previo.tipo, t)):
                reportar(az, R_GEN, n, f"Los términos '{previo}' y '{t}' de la unión se solapan.",
                         "Deja solo el más general.")
                break


def terminos_de(az: Analizador, n: Nodo) -> list[T.Termino]:
    """Términos de una unión `A | ~B`."""
    clase = getattr(n, "clase", "nombre")
    if clase == "union":
        return terminos_de(az, n.hijos[0]) + terminos_de(az, n.hijos[1])
    if clase == "tilde":
        t = tipo_de(az, n.hijos[0])
        if not T.invalido(t) and not T.identicos(t, t.subyacente()):
            reportar(az, R_GEN, n, f"En '~{t}' el tipo tiene que ser su propio subyacente.",
                     f"Usa ~{t.subyacente()} en vez de ~{t}.")
        return [T.Termino(True, t)]
    t = tipo_de(az, n, restriccion=True)
    if isinstance(t, T.Interfaz) and t.implicita:
        return t.uniones[0]
    return [T.Termino(False, t)]


def restriccion_de(az: Analizador, n: Nodo) -> T.Tipo:
    """Restricción de un parámetro de tipo: una interfaz, o una unión que se lee como interface{...}."""
    if getattr(n, "clase", "nombre") in ("union", "tilde"):
        i = T.Interfaz(uniones=[terminos_de(az, n)])
        i.implicita = True
        luego(az, lambda: _revisar_union(az, n, i.uniones[0]))
        return i
    t = tipo_de(az, n, restriccion=True)
    if isinstance(t, T.ParamTipo):
        reportar(az, R_GEN, n, f"El parámetro de tipo '{t}' no puede usarse como restricción.",
                 "Una restricción es una interfaz o una unión de tipos.", texto=str(t))
        return T.Interfaz()
    if T.invalido(t) or isinstance(t.subyacente(), T.Interfaz):
        return t
    # `[T int]` es interface{ int }.
    i = T.Interfaz(uniones=[[T.Termino(False, t)]])
    i.implicita = True
    return i


def declarar_tparams(az: Analizador, nodos: list[Nodo], al_crear=None) -> list[T.ParamTipo]:
    """Declara los parámetros de tipo en el ámbito actual y resuelve sus restricciones.

    `al_crear(params)` se llama antes de las restricciones, que pueden nombrar
    al mismo genérico (type T[U interface{ M() T[U] }] int).
    """
    params = []
    for tp in nodos:
        p = T.ParamTipo(tp.dato)
        obj = Objeto(tp.dato, "tipo", p, tp.linea, tp)
        declarar(az, obj, tp, categoria="Parámetro de tipo")
        params.append(p)
    if al_crear is not None:
        al_crear(params)
    for tp, p in zip(nodos, params):
        p.restriccion = restriccion_de(az, tp.hijos[0])
    return params


def tipo_usable(az: Analizador, t: T.Tipo, n: Nodo) -> T.Tipo:
    """Una interfaz con términos o comparable solo sirve como restricción (spec §Interface types)."""
    if not T.invalido(t) and not isinstance(t, T.ParamTipo):
        sub = t.subyacente()
        if isinstance(sub, T.Interfaz) and sub.es_restriccion():
            reportar(az, R_GEN, n, f"'{t}' solo puede usarse como restricción de un parámetro de tipo.",
                     "Para una variable usa una interfaz de métodos (o any); las uniones de tipos y "
                     "comparable van entre los corchetes de un genérico.")
            return T.INVALIDO
    return t


def valor_constante(op_valor, tipo: T.Tipo, az: Analizador, nodo: Nodo, texto: str = ""):
    """Revisa que una constante de tipo `tipo` quepa en él; reporta el desborde."""
    sub = tipo.subyacente()
    if not isinstance(sub, T.Basico) or sub.sin_tipo or op_valor is None:
        return op_valor
    v, motivo = C.representar(op_valor, sub)
    if motivo == "desborda":
        reportar(az, R_REPR, nodo, f"La constante {C.texto(op_valor)} no cabe en el tipo '{tipo}' (desborda).",
                 _rango_sugerencia(sub), texto=texto or None)
        return None
    return v if v is not None else op_valor


def _rango_sugerencia(t: T.Basico) -> str:
    """Sugerencia con el rango válido de un tipo numérico."""
    if t.clase == "int":
        menor, mayor = C.rango_entero(t)
        return f"El tipo '{t}' admite valores entre {menor} y {mayor}; usa un tipo más grande."
    return f"Usa un valor más chico o un tipo con más rango que '{t}'."
