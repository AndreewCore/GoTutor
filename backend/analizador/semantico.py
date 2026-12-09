"""Fase 3 — Análisis semántico: recorre el AST, llena la tabla de símbolos y
aplica las reglas semánticas de la Tabla 11 del documento del proyecto.

La API llama a `analizar_semantico(ast, codigo)` solo si las fases léxica y
sintáctica terminaron sin errores. Mientras lance NotImplementedError, la
interfaz muestra "Función no implementada" en esta fase.

Contrato (ver modelos.py):
    analizar_semantico(ast: Nodo, codigo: str)
        -> tuple[list[Simbolo], list[ErrorAnalisis]]

Organización
------------
`visitar(az, nodo)` llama a la función `sem_<tipo del nodo>` (p. ej.
`sem_VarDecl`) y devuelve el tipo de la expresión (Tabla 9), o None si es una
sentencia. Un nodo sin función `sem_` se ignora. El archivo va por secciones:
recorrido y declaraciones, tipos y control, tabla de símbolos y operaciones,
y las validaciones agregadas después de la sustentación.

Tipo `error` (Tabla 9): lo que no se modela tiene ese tipo, y las reglas no
se aplican a una expresión de tipo `error`. Así no hay mensajes en cascada ni
errores falsos por lo que está fuera del alcance.

Validaciones agregadas después de la sustentación (v0.3.1)
---------------------------------------------------------
Están en la última sección del archivo; las reglas de la Tabla 11 no cambian.
  - Llamadas a funciones: cantidad y tipo de los argumentos contra la firma.
  - Asignación compuesta (`+=`, `-=`) con las reglas de `+` y `-`, e
    incremento (`x++`) solo sobre números.
  - Constantes: no se les asigna ni se incrementan.
  - Variables locales y paquetes importados que nunca se usan.
  - Funciones usadas antes de su declaración: permitido, como en Go.
  - Constantes enteras sin tipo: `var x float64 = 0` y `x * 2` con x float64
    son válidos, como en Go.

Gramática completa de Go
------------------------
El sintáctico acepta toda la especificación. La última sección registra los
nombres que declaran las formas nuevas (`a, b := f()`, var y const
agrupados, resultados con nombre, type switch, select) y `visitar` recorre
los hijos de los nodos sin función `sem_` para contar sus usos. Los
operadores de bits siguen Operaciones permitidas (solo int). Las funciones
integradas, `nil`, `iota`, los nombres de tipos y lo que trae un
`import . "x"` existen con tipo `error`.

No considerado
--------------
  - Tipos fuera de la Tabla 9 (int64, rune, *T, chan T, func, interfaces,
    genéricos): toman el tipo `error`. También las runas y los imaginarios.
  - Conversión explícita `float64(x)` / `int(x)`: se acepta, pero tiene tipo
    `error` y no se valida. La regla de Conversión solo detecta el
    int→float64 implícito.
  - Structs, campos y métodos: `ana.edad` y `ana.Nombre()` tienen tipo `error`.
  - Llamadas a paquetes (`fmt.Println`): tipo `error`, no se revisan.
  - Variables sin usar: `x += 1` y `x++` cuentan como uso de x (Go no las
    cuenta), y las variables globales sin usar no se reportan (Go tampoco).
"""

from __future__ import annotations

import re

from .modelos import ErrorAnalisis, Nodo, Simbolo, columna


# ===========================================================================
# Recorrido, declaraciones, funciones y llamadas
# ===========================================================================
# Reglas (Tabla 11): Retorno de funciones, Asignación de tipo.
# Base: estado del análisis, visitar, reportar y el punto de entrada.
# Nodos (avance 2): VarDecl, FuncDecl, MethodDecl, ReturnStmt, CallExpr,
#   IndexExpr, SelectorExpr, MapLit.

class Analizador:
    """Estado del recorrido que comparten todas las funciones (`az`)."""

    def __init__(self, codigo: str):
        """Prepara el estado para analizar `codigo`."""
        self.codigo = codigo
        # reportar() busca la columna en la línea del error; se parte una sola vez.
        self.lineas = codigo.split("\n")
        self.errores: list[ErrorAnalisis] = []
        # (nombre, tipos de retorno) de la función que se está recorriendo:
        # Retorno de funciones compara cada `return` con esa firma.
        self.funcion: tuple[str, list[str]] | None = None
        # Tipos de retorno de cada función declarada, para el tipo de una llamada.
        self.firmas: dict[str, list[str]] = {}
        # Tipos de los parámetros de cada función, para revisar los argumentos.
        self.parametros: dict[str, list[str]] = {}
        # FuncDecl ya declarados antes del recorrido (se pueden llamar antes de su declaración).
        self.predeclaradas: set[int] = set()
        # Variables y paquetes con el nodo que los declara: al final se reportan los que no se usaron.
        self.declaraciones: list[tuple[Simbolo, Nodo]] = []
        # Nombres de tipos declarados (type, parámetros de tipo) y cuáles son
        # structs: los structs son los únicos tipos con nombre que se modelan.
        self.tipos: set[str] = set()
        self.structs: set[str] = set()
        # Si la función actual tiene resultados con nombre (`return` solo es válido).
        self.resultados_nombrados = False
        # `import . "math"` trae nombres sin prefijo que no se conocen.
        self.importa_con_punto = False
        # Tabla de símbolos.
        self.ambito = Ambito("global")
        self.simbolos: list[Simbolo] = []


def analizar_semantico(ast: Nodo, codigo: str) -> tuple[list[Simbolo], list[ErrorAnalisis]]:
    """Revisa el significado del programa y devuelve la tabla de símbolos y los errores."""
    az = Analizador(codigo)
    _registrar_tipos(az, ast)
    for hijo in ast.hijos:
        if hijo.tipo == "FuncDecl":
            declarar_funcion(az, hijo)
    for hijo in ast.hijos:
        visitar(az, hijo)
    sin_usar(az)
    # Los de "sin usar" se reportan al final del recorrido; se ordenan para leerlos en orden del código.
    az.errores.sort(key=lambda e: (e.linea, e.columna))
    return az.simbolos, az.errores


def visitar(az: Analizador, nodo: Nodo) -> str | None:
    """Llama a `sem_<nodo.tipo>(az, nodo)` y devuelve lo que devuelva; ERROR si no existe."""
    # Despacho por nombre: cada nodo nuevo solo necesita su función sem_, sin
    # tocar esta (igual que PLY junta las funciones p_).
    funcion = globals().get(f"sem_{nodo.tipo}")
    if funcion:
        return funcion(az, nodo)
    # Sin función, el nodo no se modela (StructDecl, SendStmt, SliceExpr...):
    # se recorren sus hijos para contar los usos y revisar los nombres, y
    # ERROR hace que las reglas no lo revisen.
    for hijo in nodo.hijos:
        visitar(az, hijo)
    return ERROR


def reportar(az: Analizador, regla: str, nodo: Nodo, mensaje: str, sugerencia: str = "",
             texto: str | None = None) -> None:
    """Agrega un ErrorAnalisis("sem", ...) con el mensaje "[<regla>] ..." y marca `nodo.error = "sem"`.

    Los nodos solo guardan la línea: la columna es la de `texto` (por defecto
    `nodo.dato`) dentro de esa línea, calculada con `columna()` de modelos.py.
    """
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


def texto_tipo(nodo: Nodo) -> str:
    """Texto de un nodo Type ("int", "[]float64") o MapType ("map[string]int", hijos [clave, valor])."""
    # MapType guarda solo "map" en `dato`: el texto completo se arma con sus hijos.
    if nodo.tipo == "MapType":
        return f"map[{texto_tipo(nodo.hijos[0])}]{texto_tipo(nodo.hijos[1])}"
    return nodo.dato


def nombre_tipo(nodo: Nodo, az: Analizador) -> str:
    """Tipo de la Tabla 9 que representa el nodo, o ERROR si no se modela (int64, *T, chan T...)."""
    return modelo(az, texto_tipo(nodo))


def modelo(az: Analizador, tipo: str) -> str:
    """Devuelve `tipo` si es de la Tabla 9 (básicos, slices, arreglos, maps o un struct); si no, ERROR.

    Así un tipo fuera del alcance no dispara las reglas con mensajes falsos.
    """
    if tipo in ("int", "float64", "string", "bool") or tipo in az.structs:
        return tipo
    if tipo.startswith("[]"):
        return tipo if modelo(az, tipo[2:]) != ERROR else ERROR
    if _es_arreglo(tipo):
        return tipo if modelo(az, tipo_elemento(tipo)) != ERROR else ERROR
    partes = _partes_map(tipo)
    if partes and all(modelo(az, t) != ERROR for t in partes):
        return tipo
    return ERROR


def _registrar_tipos(az: Analizador, nodo: Nodo) -> None:
    """Guarda los nombres de tipos declarados en todo el programa (structs aparte)."""
    if nodo.tipo in ("StructDecl", "TypeSpec", "TypeAlias", "TypeParam"):
        az.tipos.add(nodo.dato)
        if nodo.tipo == "StructDecl" and not any(h.tipo == "TypeParam" for h in nodo.hijos):
            az.structs.add(nodo.dato)
    for hijo in nodo.hijos:
        _registrar_tipos(az, hijo)


def asignar(az: Analizador, nodo: Nodo, nombre: str, esperado: str, recibido: str,
            valor: Nodo | None = None) -> None:
    """Revisa que `recibido` se pueda guardar en `nombre` de tipo `esperado`.

    Se salta si alguno es ERROR. Primero `conversion` (para que int→float64
    dé un solo mensaje, el de Conversión) y, si no reportó, Asignación de tipo.
    Con `valor`, una constante entera sin tipo se acepta en un float64.
    """
    # Un ERROR ya se reportó o no se modela: revisarlo daría un mensaje en cascada.
    if ERROR in (esperado, recibido):
        return
    if valor is not None:
        recibido = adaptar(az, valor, recibido, esperado)
    if conversion(az, nodo, esperado, recibido):
        return
    # Regla semántica (Tabla 11) — Asignación de tipo: el tipo del valor debe
    # coincidir exactamente con el de la variable.
    if esperado != recibido:
        reportar(az, "Asignación de tipo", nodo,
                 f"No se puede asignar un valor de tipo '{recibido}' a la variable "
                 f"'{nombre}' de tipo '{esperado}'.",
                 f"Asigna un valor de tipo '{esperado}' o declara '{nombre}' con otro tipo.",
                 texto=nombre)


def sem_VarDecl(az: Analizador, n: Nodo) -> None:
    """`var x T`, `var x T = v` o `var x = v`; dato = nombre, hijos [tipo], [tipo, valor] o [valor].

    El tipo es un nodo Type o MapType. Con tipo y valor, llama a `asignar`.
    """
    tiene_tipo = n.hijos[0].tipo in ("Type", "MapType")
    esperado = nombre_tipo(n.hijos[0], az) if tiene_tipo else None
    valor = n.hijos[-1] if not tiene_tipo or len(n.hijos) == 2 else None
    # El valor se revisa antes de declarar: en `var x = x` la x de la derecha es la de afuera.
    recibido = visitar(az, valor) if valor else None
    if esperado and recibido:
        asignar(az, n, n.dato, esperado, recibido, valor)
    # Sin tipo, Go lo deduce del valor.
    declarar(az, n.dato, esperado or recibido, "Variable", n.linea, n)


def _parametros(n: Nodo) -> list[Nodo]:
    """Los Param de una función o método, estén sueltos o dentro de un nodo Params."""
    return [p for h in n.hijos for p in (h.hijos if h.tipo == "Params" else [h]) if p.tipo == "Param"]


def _resultados(az: Analizador, n: Nodo) -> list[str]:
    """Los tipos de retorno (hijo Results); [] si la función no devuelve nada.

    Un resultado con nombre llega como Param([tipo]).
    """
    return [nombre_tipo(t.hijos[0] if t.tipo == "Param" else t, az) for t in _hijos_results(n)]


def _hijos_results(n: Nodo) -> list[Nodo]:
    """Hijos del nodo Results de una función, o [] si no tiene."""
    return next((h.hijos for h in n.hijos if h.tipo == "Results"), [])


def _recorrer_funcion(az: Analizador, n: Nodo, resultados: list[str]) -> None:
    """Revisa el cuerpo de una función o método en su ámbito, con sus parámetros declarados."""
    anterior = az.funcion, az.resultados_nombrados
    az.funcion = (n.dato, resultados)
    nombrados = [r for r in _hijos_results(n) if r.tipo == "Param" and r.dato]
    az.resultados_nombrados = bool(nombrados)
    abrir(az, n.dato)
    for h in n.hijos:
        if h.tipo == "Receiver" and h.dato not in ("", "_"):
            declarar(az, h.dato, nombre_tipo(h.hijos[0], az), "Parámetro", h.linea)
    # Los resultados con nombre son variables locales que empiezan en su valor cero.
    for p in [*_parametros(n), *nombrados]:
        if p.dato not in ("", "_"):
            declarar(az, p.dato, nombre_tipo(p.hijos[0], az), "Parámetro", p.linea)
    # El cuerpo comparte el ámbito con los parámetros, como en Go. Una
    # función sin cuerpo (implementada fuera de Go) no tiene Block.
    if n.hijos and n.hijos[-1].tipo == "Block":
        for sentencia in n.hijos[-1].hijos:
            visitar(az, sentencia)
    cerrar(az)
    # Se restaura por las funciones literales, que tienen su propia firma.
    az.funcion, az.resultados_nombrados = anterior


def sem_FuncDecl(az: Analizador, n: Nodo) -> None:
    """Declara la función y revisa su cuerpo con sus parámetros en un ámbito nuevo.

    dato = nombre. hijos: los Param (sueltos o dentro de un nodo Params), un
    Results opcional con los tipos de retorno y el Block del cuerpo al final.
    """
    # Las de nivel superior ya se declararon antes del recorrido; las anidadas
    # se declaran aquí, antes del cuerpo, para que puedan llamarse a sí mismas.
    if id(n) not in az.predeclaradas:
        declarar_funcion(az, n)
    _recorrer_funcion(az, n, _resultados(az, n))


def declarar_funcion(az: Analizador, n: Nodo) -> None:
    """Agrega la FuncDecl `n` a la tabla con su firma, y guarda sus parámetros y retornos."""
    resultados = _resultados(az, n)
    parametros = [nombre_tipo(p.hijos[0], az) for p in _parametros(n)]
    # La tabla muestra la firma tal como se escribió, aunque algún tipo no se modele.
    escritos = [texto_tipo(p.hijos[0]) for p in _parametros(n)]
    firma = f"func({', '.join(escritos)})"
    if resultados:
        firma += " " + tupla([texto_tipo(t.hijos[0] if t.tipo == "Param" else t)
                              for t in _hijos_results(n)])
    declarar(az, n.dato, firma, "Función", n.linea)
    az.firmas[n.dato] = resultados
    az.parametros[n.dato] = parametros
    az.predeclaradas.add(id(n))


def sem_MethodDecl(az: Analizador, n: Nodo) -> None:
    """Como FuncDecl, con hijos [Receiver, Param..., Results?, Block]; Receiver(dato = nombre, [Type])."""
    # El método no va a la tabla: `ana.Mostrar()` no se revisa (structs no considerados).
    _recorrer_funcion(az, n, _resultados(az, n))


def sem_FuncLit(az: Analizador, n: Nodo) -> str:
    """Función literal `func(x int) int { ... }`: su cuerpo se revisa con su propia firma.

    Hijos como FuncDecl. Devuelve ERROR: los tipos función no se modelan.
    """
    _recorrer_funcion(az, n, _resultados(az, n))
    return ERROR


def sem_ReturnStmt(az: Analizador, n: Nodo) -> None:
    """`return v1, v2`; hijos = valores. Regla Retorno de funciones."""
    recibidos = [visitar(az, h) for h in n.hijos]
    if az.funcion is None or ERROR in recibidos:
        return
    # Con resultados con nombre, `return` solo devuelve sus valores actuales.
    if not recibidos and az.resultados_nombrados:
        return
    nombre, esperados = az.funcion
    if len(recibidos) == len(esperados):
        recibidos = [adaptar(az, h, r, e) for h, r, e in zip(n.hijos, recibidos, esperados)]
    # `return g()` con g de varios retornos llega como una sola tupla "(T1, T2)".
    if recibidos == esperados or (len(recibidos) == 1 and recibidos[0] == tupla(esperados)):
        return
    # Regla semántica (Tabla 11) — Retorno de funciones: el return debe coincidir
    # con la firma; en una función sin tipo de retorno no lleva valores.
    if not esperados:
        mensaje = f"La función '{nombre}' no tiene tipo de retorno; el return no debe llevar valores."
        sugerencia = "Quita los valores del return o agrega el tipo de retorno a la firma."
    else:
        mensaje = (f"Tipo de retorno inválido en la función '{nombre}'; se esperaba "
                   f"'{tupla(esperados)}' pero se retornó '{tupla(recibidos)}'.")
        sugerencia = f"Devuelve un valor de tipo '{tupla(esperados)}' o cambia la firma de '{nombre}'."
    reportar(az, "Retorno de funciones", n, mensaje, sugerencia, texto="return")


def sem_CallExpr(az: Analizador, n: Nodo) -> str:
    """`f(args)` o `pkg.f(args)`; dato = "f" o "x.f", hijos = argumentos.

    Devuelve el tipo de retorno de f: T, una tupla "(T1, T2)" o SIN_VALOR.
    Con prefijo (fmt.Println, ana.Mostrar) devuelve ERROR.
    """
    argumentos = [visitar(az, argumento) for argumento in n.hijos]
    if not n.dato:
        # Lo llamado no es un nombre (`f()()`, `(*T)(p)`): el hijo Fun ya se visitó.
        return ERROR
    if "." in n.dato:
        identificador(az, n.dato.split(".")[0], n)
        return ERROR
    if identificador(az, n.dato, n) is None or n.dato not in az.firmas:
        return ERROR
    argumentos_llamada(az, n, argumentos)
    return tupla(az.firmas[n.dato])


def sem_IndexExpr(az: Analizador, n: Nodo) -> str:
    """`c[i]`; dato = nombre de la colección, hijos [índice]. Devuelve el tipo del elemento.

    Si la colección no es un nombre (`a[i][j]`, `f()[0]`) dato queda vacío e
    hijos = [colección, índices...].
    """
    if not n.dato:
        tipo = visitar(az, n.hijos[0])
        for indice in n.hijos[1:]:
            visitar(az, indice)
        return tipo_elemento(tipo) if len(n.hijos) == 2 else ERROR
    coleccion = identificador(az, n.dato, n)
    visitar(az, n.hijos[0])
    return tipo_elemento(coleccion.tipo) if coleccion else ERROR


def sem_SelectorExpr(az: Analizador, n: Nodo) -> str:
    """`x.campo`; dato = "x.campo". Revisa que x exista; devuelve ERROR (structs no considerados).

    Si la base no es un nombre (`a.b.c`, `f().x`) va como hijo y dato = ".campo".
    """
    if n.hijos:
        visitar(az, n.hijos[0])
        return ERROR
    identificador(az, n.dato.split(".")[0], n)
    return ERROR


def sem_MapLit(az: Analizador, n: Nodo) -> str:
    """`map[K]V{k: v}`; hijos [tipo K, tipo V, KeyValue([k, v])...]. Devuelve "map[K]V"."""
    for elemento in n.hijos[2:]:
        visitar(az, elemento)
    return modelo(az, f"map[{texto_tipo(n.hijos[0])}]{texto_tipo(n.hijos[1])}")



# ===========================================================================
# Tipos, asignaciones y estructuras de control
# ===========================================================================
# Reglas (Tabla 11): Conversión, Estructuras de control.
# Base: los tipos de la Tabla 9.
# Nodos (avance 2): AssignStmt, ShortVarDecl, IncDecStmt, ForStmt,
#   CompositeLit, UnaryExpr, BasicLit.


ERROR = "error"
SIN_VALOR = "sin valor"  # llamada a una función sin retorno

NUMERICOS = ("int", "float64")


# --- Base: tipos de la Tabla 9 

def tipo_literal(lexema: str) -> str:
    """Tipo de un literal según su lexema: "int", "float64", "string" o "bool"."""
    # El lexer deja el lexema tal cual (ENTERO y DECIMAL no se convierten a
    # número), así que basta mirar su forma: comillas, true/false, un punto o
    # un exponente (e en decimal, p en hexadecimal; la e de 0x1e es un dígito).
    if lexema.startswith(('"', "`")):
        return "string"
    # Runas e imaginarios no están en la Tabla 9.
    if lexema.startswith("'") or lexema.endswith("i"):
        return ERROR
    if lexema in ("true", "false"):
        return "bool"
    hexadecimal = lexema[:2] in ("0x", "0X")
    if "." in lexema or re.search("[pP]" if hexadecimal else "[eE]", lexema):
        return "float64"
    return "int"


def tupla(tipos: list[str]) -> str:
    """Tipo de lo que devuelve una función: T, "(T1, T2)" o SIN_VALOR si no devuelve nada."""
    # Un solo tipo no lleva paréntesis: `func f() int` devuelve "int", que se compara directo con el tipo de una variable.
    if not tipos:
        return SIN_VALOR
    if len(tipos) == 1:
        return tipos[0]
    return "(" + ", ".join(tipos) + ")"


def _partes_map(tipo: str) -> tuple[str, str] | None:
    """Separa "map[K]V" en (K, V); None si `tipo` no es un map.
    Se busca el ']' que cierra la clave contando corchetes, porque la clave o el valor pueden tener corchetes propios: "map[string][]int" -> ("string", "[]int").
    """
    if not tipo.startswith("map["):
        return None
    nivel = 0
    for i in range(3, len(tipo)):
        if tipo[i] == "[":
            nivel += 1
        elif tipo[i] == "]":
            nivel -= 1
            if nivel == 0:
                return tipo[4:i], tipo[i + 1:]
    return None


def _es_arreglo(tipo: str) -> bool:
    """True para "[N]T" (arreglo con tamaño); "[]T" es slice."""
    cierre = tipo.find("]")
    return tipo.startswith("[") and cierre > 1 and tipo[1:cierre].isdigit()


def tipo_elemento(tipo: str) -> str:
    """Tipo de `c[i]` o del valor en `range c`: T en "[]T" y "[N]T", V en "map[K]V"; si no, ERROR."""
    if tipo.startswith("[]"):
        return tipo[2:]
    if _es_arreglo(tipo):
        return tipo[tipo.find("]") + 1:]
    partes = _partes_map(tipo)
    return partes[1] if partes else ERROR


def tipo_clave(tipo: str) -> str:
    """Tipo de la clave en `range c`: "int" en arreglos y slices, K en "map[K]V"; si no, ERROR."""
    if tipo.startswith("[]") or _es_arreglo(tipo):
        return "int"  # la posición
    partes = _partes_map(tipo)
    return partes[0] if partes else ERROR


# --- Regla Conversión 

def conversion(az: Analizador, nodo: Nodo, esperado: str, recibido: str) -> bool:
    """Regla Conversión: int y float64 mezclados sin conversión explícita.

    La llaman `asignar` (`esperado` es el tipo de la variable) y las operaciones
    aritméticas (los dos operandos). Devuelve True si reportó, para que no se
    reporte además Asignación u Operaciones.
    """
    # Solo se dispara con la pareja int/float64. Con cualquier otro par (int y string, por ejemplo) devuelve False y decide la regla de quien llamó: Asignación de tipo u Operaciones permitidas. Si uno es ERROR, el error ya se reportó antes y no se repite.
    if {esperado, recibido} != set(NUMERICOS):
        return False

    # La sugerencia no propone `float64(x)`: la conversión explícita se acepta pero no se valida (tiene tipo error), así que un error dentro de ella pasaría sin aviso; usar operandos del mismo tipo sí lo revisa todo.
    if nodo.tipo == "BinaryExpr":
        mensaje = (f"No existe conversión implícita entre 'int' y 'float64': la operación "
                   f"'{nodo.dato}' mezcla un operando de tipo '{esperado}' con uno de tipo '{recibido}'.")
        sugerencia = ("Go no convierte números automáticamente: usa operandos del mismo tipo "
                      "(por ejemplo, escribe 2.0 en vez de 2 si el otro operando es float64).")
    else:
        mensaje = f"No existe conversión implícita del tipo '{recibido}' al tipo '{esperado}'."
        if esperado == "float64":
            sugerencia = ("Usa un valor de tipo float64: escribe el literal con decimales "
                          "(5.0 en vez de 5) o una variable declarada como float64.")
        else:
            sugerencia = ("Un int no puede guardar decimales: usa un valor entero "
                          "o declara la variable como float64.")
    reportar(az, "Conversión", nodo, mensaje, sugerencia)
    return True


# --- Regla Estructuras de control 

def condicion(az: Analizador, nodo: Nodo, estructura: str) -> None:
    """Regla Estructuras de control: visita la condición de un if o for y exige que sea bool."""
    tipo = visitar(az, nodo)
    # ERROR: la condición ya tuvo un error (p. ej. variable sin declarar) o usa algo no considerado; reportarla otra vez sería un mensaje en cascada.
    if tipo in ("bool", ERROR, None):
        return
    # Go no trata los números como verdadero/falso como C o Python, la sugerencia muestra la comparación que el usuario probablemente quería.
    if tipo in NUMERICOS:
        sugerencia = "Compara el valor para obtener un bool, por ejemplo: x != 0 o x > 0."
    elif tipo == "string":
        sugerencia = 'Compara el texto para obtener un bool, por ejemplo: s != "".'
    else:
        sugerencia = "Usa una comparación (==, <, >...) o una variable de tipo bool."
    reportar(az, "Estructuras de control", nodo,
             f"La condición de la estructura '{estructura}' debe ser de tipo 'bool', "
             f"pero se recibió '{tipo}'.", sugerencia)


# --- Nodos: asignaciones, for y literales

def sem_AssignStmt(az: Analizador, n: Nodo) -> None:
    """`x = v` o `x += v`; dato = operador, hijos [Ident, valor]. Con "=", llama a `asignar`.

    Con varios valores o un destino que no es un nombre (`a, b = b, a`,
    `m[k] = v`) los hijos son Lhs y Rhs: solo se revisan los nombres.
    """
    ident, valor = n.hijos
    if ident.tipo != "Ident":
        destinos = ident.hijos if ident.tipo == "Lhs" else [ident]
        for v in valor.hijos if valor.tipo == "Rhs" else [valor]:
            visitar(az, v)
        for destino in destinos:
            if destino.tipo != "Ident":
                visitar(az, destino)
                continue
            simbolo = identificador(az, destino.dato, destino, usar=n.dato != "=")
            if simbolo is not None:
                es_constante(az, n, simbolo)
        return
    recibido = visitar(az, valor)
    simbolo = identificador(az, ident.dato, ident, usar=n.dato != "=")
    if simbolo is None or es_constante(az, n, simbolo):
        return
    if n.dato == "=":
        asignar(az, n, ident.dato, simbolo.tipo, recibido, valor)
    elif ERROR not in (simbolo.tipo, recibido):
        # `x += v` es `x = x + v`: valen las reglas de `+` (o `-`) entre x y v.
        operar(az, n, n.dato[:-1], simbolo.tipo, adaptar(az, valor, recibido, simbolo.tipo))


def sem_ShortVarDecl(az: Analizador, n: Nodo) -> None:
    """`x := v`; hijos [Ident, valor]. Declara x con el tipo del valor (visitado antes de declarar).

    Con varios nombres los hijos son Names y Values (`a, b := f()`).
    """
    if n.hijos[0].tipo == "Names":
        declarar_varios(az, n, n.hijos[0].hijos, None, n.hijos[1].hijos, ":=")
        return
    ident, valor = n.hijos
    # Se visita antes de declarar para que `x := x + 1` busque la x de afuera y no la nueva, que todavía no existe (igual que en Go).
    tipo = visitar(az, valor)
    # `:=` es la única forma de declarar sin escribir el tipo: el tipo de x es
    # el del valor. Si el valor es ERROR, x queda con tipo ERROR y las reglas
    # no se aplican a sus usos (sin errores en cascada).
    declarar(az, ident.dato, tipo or ERROR, "Variable", n.linea, ident)


def sem_IncDecStmt(az: Analizador, n: Nodo) -> None:
    """`x++` / `x--`; hijos [Ident]. Revisa que x exista, no sea constante y sea un número."""
    ident = n.hijos[0]
    if ident.tipo != "Ident":
        visitar(az, ident)  # `a[i]++`, `p.x++`: no se modela
        return
    # x++ lee x para sumarle 1, así que cuenta como uso.
    simbolo = identificador(az, ident.dato, ident)
    if simbolo is None or es_constante(az, n, simbolo):
        return
    if simbolo.tipo not in (*NUMERICOS, ERROR):
        reportar(az, "Operaciones permitidas", n,
                 f"No se puede aplicar '{n.dato}' a '{ident.dato}', que es de tipo '{simbolo.tipo}'.",
                 "Los operadores '++' y '--' solo se aplican a variables de tipo 'int' o 'float64'.",
                 texto=ident.dato)


def sem_ForStmt(az: Analizador, n: Nodo) -> None:
    """Las cuatro formas de for, en un ámbito propio. Según dato:

    "condicional" [cond, Block], "infinito" [Block],
    "clásico" [ShortVarDecl, cond, post, Block],
    "range" [Ident clave, Ident valor, Ident colección, Block] (clave "_" no se declara).
    """
    abrir(az, "for")
    if n.dato == "condicional":
        cond, cuerpo = n.hijos
        condicion(az, cond, "for")
    elif n.dato == "clásico":
        inicio, cond, paso, cuerpo = n.hijos
        visitar(az, inicio)  # declara i antes de usarla en la condición
        condicion(az, cond, "for")
        visitar(az, paso)
    elif n.dato.startswith("range"):
        # "range" declara las variables (:=); "range =" asigna a unas que ya existen.
        clave, valor, coleccion, cuerpo = n.hijos
        tipo = visitar(az, coleccion)
        # Arreglos y slices dan (posición int, elemento); maps, (clave, valor);
        # un int da 0..n-1. Otro tipo queda en ERROR, no está en el alcance.
        clave_tipo = "int" if tipo == "int" else tipo_clave(tipo)
        valor_tipo = ERROR if tipo == "int" else tipo_elemento(tipo)
        for var, tipo_var in ((clave, clave_tipo), (valor, valor_tipo)):
            if var.tipo != "Ident":
                visitar(az, var)  # Empty o, con '=', un destino como m[k]
            elif n.dato == "range =":
                identificador(az, var.dato, var, usar=False)
            elif var.dato != "_":  # el identificador vacío descarta el valor
                declarar(az, var.dato, tipo_var, "Variable", var.linea, var)
    else:  # "infinito"
        cuerpo = n.hijos[0]
    visitar(az, cuerpo)
    cerrar(az)


def sem_CompositeLit(az: Analizador, n: Nodo) -> str:
    """Slice `[]T{...}` (dato "[]T", hijos = valores) o struct `P{campo: v}` (dato "P", hijos KeyValue).

    En un struct, la clave es un campo, no una variable: solo se visita el valor.
    Devuelve dato.
    """
    if n.dato.startswith("[]"):
        elemento = modelo(az, tipo_elemento(n.dato))
        for valor in n.hijos:
            # Cada valor se guarda en un elemento de tipo T: un 8 dentro de []float64 es el mismo int→float64 implícito que en `var x float64 = 8`.
            conversion(az, valor, elemento, adaptar(az, valor, visitar(az, valor), elemento))
        return modelo(az, n.dato)
    for elemento in n.hijos:
        # En `P{campo: v}` la clave es un campo, no una variable; `P{1, 2}` no tiene claves.
        visitar(az, elemento.hijos[1] if elemento.tipo == "KeyValue" else elemento)
    return ERROR  # structs no considerados, sus usos no se revisan


def sem_UnaryExpr(az: Analizador, n: Nodo) -> str:
    """`!x` (bool), `-x` (tipo de x) o `&x` (ERROR: punteros no considerados); hijos [x]."""
    tipo = visitar(az, n.hijos[0])  # también cuenta el uso de x en `&x`
    # Punteros (&x, *p) y canales (<-ch) no se modelan.
    if n.dato in ("&", "*", "<-") or tipo == ERROR:
        return ERROR
    return "bool" if n.dato == "!" else tipo


def sem_BasicLit(az: Analizador, n: Nodo) -> str:
    """Literal; dato = lexema tal como se escribió."""
    return tipo_literal(n.dato)




# ===========================================================================
# Tabla de símbolos, identificadores y operaciones
# ===========================================================================
# Reglas (Tabla 11): Identificadores, Operaciones permitidas.
# Base: la tabla de símbolos con ámbitos (Tabla 10).
# Nodos (avance 2): ImportDecl, Ident, ParenExpr, ConstDecl, ArrayLit,
#   IfStmt, SwitchStmt, Block, BinaryExpr.

class Ambito:
    """Un nivel de la tabla de símbolos: global, función o bloque."""

    def __init__(self, nombre: str, padre: Ambito | None = None):
        """Crea el ámbito dentro de `padre`."""
        self.nombre = nombre
        self.padre = padre
        self.simbolos: dict[str, Simbolo] = {}
        # Si el padre es None o es "global", la ruta es el nombre directo (ej. "global", "main").
        # Si estamos dentro de una función o bloque anidado, se encadena (ej. "main › if").
        if padre is None or padre.ruta == "global":
            self.ruta = nombre
        else:
            self.ruta = f"{padre.ruta} › {nombre}"


def abrir(az: Analizador, nombre: str) -> None:
    """Entra a un ámbito nuevo dentro del actual."""
    az.ambito = Ambito(nombre, az.ambito)


def cerrar(az: Analizador) -> None:
    """Vuelve al ámbito padre."""
    if az.ambito.padre is not None:
        az.ambito = az.ambito.padre


def declarar(az: Analizador, nombre: str, tipo: str, categoria: str, linea: int,
             nodo: Nodo | None = None) -> Simbolo:
    """Agrega `nombre` al ámbito actual y a `az.simbolos`, la tabla que muestra la interfaz.

    categoria: "Variable", "Constante", "Parámetro", "Función" o "Paquete".
    Con `nodo`, el símbolo se revisa al final por si nunca se usó.
    """
    sim = Simbolo(
        nombre=nombre,
        tipo=tipo,
        categoria=categoria,
        ambito=az.ambito.ruta,
        linea=linea,
    )
    az.ambito.simbolos[nombre] = sim
    az.simbolos.append(sim)
    if nodo is not None:
        az.declaraciones.append((sim, nodo))
    return sim


def buscar(az: Analizador, nombre: str) -> Simbolo | None:
    """Busca `nombre` del ámbito actual hacia el global; None si no está declarado."""
    actual: Ambito | None = az.ambito
    while actual is not None:
        if nombre in actual.simbolos:
            return actual.simbolos[nombre]
        actual = actual.padre
    return None


def identificador(az: Analizador, nombre: str, nodo: Nodo, usar: bool = True) -> Simbolo | None:
    """Regla Identificadores: busca `nombre` y, si no está declarado, lo reporta.

    Con `usar` suma 1 a `usos` (asignarle a x no cuenta como leerla).
    """
    if nombre == "_":
        return None

    sim = buscar(az, nombre)
    if sim is None and (nombre in PREDECLARADOS or nombre in az.tipos or az.importa_con_punto):
        # Funciones integradas, nil, iota, nombres de tipos (conversiones como
        # float64(x) o Edad(3)) y lo que trae un import con punto: existen,
        # pero no se modelan.
        return Simbolo(nombre=nombre, tipo=ERROR, categoria="Predeclarado",
                       ambito="universo", linea=nodo.linea)
    if sim is None:
        reportar(
            az,
            "Identificadores",
            nodo,
            f"El identificador '{nombre}' no ha sido declarado en este ámbito.",
            f"Declara '{nombre}' con 'var {nombre} <tipo>' o '{nombre} := <valor>' antes de usarlo.",
            texto=nombre,
        )
        az.simbolos.append(
            Simbolo(
                nombre=nombre,
                tipo=ERROR,
                categoria="Sin declarar",
                ambito=az.ambito.ruta,
                linea=nodo.linea,
                error=True,
            )
        )
        return None

    if usar:
        sim.usos += 1
    return sim


def sem_ImportDecl(az: Analizador, n: Nodo) -> None:
    """`import "fmt"`; dato = '"fmt"'. Declara el paquete para que `fmt.Println` no dé error."""
    nombre_paquete = n.dato.strip('"`')
    if "/" in nombre_paquete:
        nombre_paquete = nombre_paquete.rsplit("/", 1)[-1]
    if n.hijos:
        # `import f "fmt"` se usa como f; con '_' o '.' no queda un nombre que usar.
        nombre_paquete = n.hijos[0].dato
        az.importa_con_punto = az.importa_con_punto or nombre_paquete == "."
        if nombre_paquete in ("_", "."):
            return
    declarar(az, nombre_paquete, "paquete", "Paquete", n.linea, n)


def sem_Ident(az: Analizador, n: Nodo) -> str:
    """Uso de una variable; dato = nombre. Devuelve su tipo, o ERROR si no está declarada."""
    if n.dato in ("true", "false") and buscar(az, n.dato) is None:
        # Constantes predeclaradas de tipo bool, salvo que el programa las redeclare.
        return "bool"
    sim = identificador(az, n.dato, n, usar=True)
    if sim is None:
        return ERROR
    return sim.tipo


def sem_ParenExpr(az: Analizador, n: Nodo) -> str:
    """`(x)`; hijos [x]. Devuelve el tipo de x."""
    if not n.hijos:
        return ERROR
    return visitar(az, n.hijos[0])


def sem_ConstDecl(az: Analizador, n: Nodo) -> None:
    """`const X = v`; dato = nombre, hijos [valor], [tipo, valor], [tipo] o [].

    Sin valor (dentro de un grupo repite la expresión anterior, como con
    iota) toma su tipo o ERROR.
    """
    tipo_nodo = n.hijos[0] if n.hijos and n.hijos[0].tipo in ("Type", "MapType") else None
    valor = n.hijos[-1] if n.hijos and n.hijos[-1] is not tipo_nodo else None
    recibido = visitar(az, valor) if valor else ERROR
    esperado = nombre_tipo(tipo_nodo, az) if tipo_nodo else None
    if esperado and valor is not None:
        asignar(az, n, n.dato, esperado, recibido, valor)
    declarar(az, n.dato, esperado or recibido, "Constante", n.linea)


def sem_ArrayLit(az: Analizador, n: Nodo) -> str:
    """`[N]T{...}`; dato = "[N]T", hijos [Type, valores...]. Devuelve dato."""
    tipo_elem = nombre_tipo(n.hijos[0], az) if n.hijos else ERROR
    for elem in n.hijos[1:]:
        tipo_item = visitar(az, elem)
        if tipo_item != ERROR and tipo_elem != ERROR:
            asignar(az, elem, n.dato, tipo_elem, tipo_item, elem)
    return modelo(az, n.dato)


def sem_IfStmt(az: Analizador, n: Nodo) -> None:
    """`if c {} else ...`; hijos [cond, Block, (Block | IfStmt)?]. La condición va a `condicion`.

    Con sentencia inicial (`if x := f(); x > 0`) el primer hijo es Init, y lo
    que declara vive en el ámbito del if y sus ramas.
    """
    if n.hijos and n.hijos[0].tipo == "Init":
        abrir(az, "if")
        for sentencia in n.hijos[0].hijos:
            visitar(az, sentencia)
        _ramas_if(az, n.hijos[1:])
        cerrar(az)
    else:
        _ramas_if(az, n.hijos)


def _ramas_if(az: Analizador, hijos: list[Nodo]) -> None:
    """Revisa [cond, Block, else?] de un if."""
    if len(hijos) < 2:
        return

    condicion(az, hijos[0], "if")

    abrir(az, "if")
    for sentencia in hijos[1].hijos:
        visitar(az, sentencia)
    cerrar(az)

    if len(hijos) == 3:
        rama_else = hijos[2]
        if rama_else.tipo == "IfStmt":
            visitar(az, rama_else)
        else:
            abrir(az, "else")
            for sentencia in rama_else.hijos:
                visitar(az, sentencia)
            cerrar(az)


def sem_SwitchStmt(az: Analizador, n: Nodo) -> None:
    """`switch v {...}`; hijos [v, CaseClause...].

    CaseClause: dato "case" con hijos [valor, sentencias...] o "default" con
    hijos = sentencias. Cada caso es un ámbito.
    """
    if not n.hijos:
        return
    if n.hijos[0].tipo == "Init":
        # `switch x := f(); x {`: x vive en el ámbito del switch.
        abrir(az, "switch")
        for sentencia in n.hijos[0].hijos:
            visitar(az, sentencia)
        sem_SwitchStmt(az, Nodo(n.tipo, n.dato, n.linea, n.hijos[1:]))
        cerrar(az)
        return

    # Sin expresión (`switch {`) el primer hijo es Empty y da ERROR: los case no se comparan.
    tipo_switch = visitar(az, n.hijos[0])

    for clausula in n.hijos[1:]:
        if clausula.dato == "case":
            cabeza = clausula.hijos[0]
            # `case 1, 2:` llega como ExprList con cada valor.
            for valor in cabeza.hijos if cabeza.tipo == "ExprList" else [cabeza]:
                tipo_caso = adaptar(az, valor, visitar(az, valor), tipo_switch)
                if tipo_switch != ERROR and tipo_caso != ERROR and tipo_switch != tipo_caso:
                    reportar(
                        az,
                        "Operaciones permitidas",
                        valor,
                        f"El valor del 'case' es de tipo '{tipo_caso}', pero la expresión del 'switch' es '{tipo_switch}'.",
                        f"Usa un valor de tipo '{tipo_switch}' en este caso.",
                    )
            abrir(az, "case")
            for sentencia in clausula.hijos[1:]:
                visitar(az, sentencia)
            cerrar(az)
        else:
            abrir(az, "default")
            for sentencia in clausula.hijos:
                visitar(az, sentencia)
            cerrar(az)


def sem_Block(az: Analizador, n: Nodo) -> None:
    """`{ ... }`; hijos = sentencias, en un ámbito propio."""
    abrir(az, "bloque")
    for sentencia in n.hijos:
        visitar(az, sentencia)
    cerrar(az)


def sem_BinaryExpr(az: Analizador, n: Nodo) -> str:
    """`a op b`; dato = operador, hijos [a, b].

    Comparaciones y `&&`/`||` dan "bool" (Tabla 9). En + - * / % se aplica
    `conversion` y, si no reportó, la regla Operaciones permitidas.
    """
    izq = visitar(az, n.hijos[0])
    der = visitar(az, n.hijos[1])

    if izq == ERROR or der == ERROR:
        return ERROR

    # En `x * 2` con x float64, el 2 es una constante sin tipo y toma el tipo de x.
    izq = adaptar(az, n.hijos[0], izq, der)
    der = adaptar(az, n.hijos[1], der, izq)
    return operar(az, n, n.dato, izq, der)


def operar(az: Analizador, n: Nodo, op: str, izq: str, der: str) -> str:
    """Aplica las reglas de `op` entre operandos de tipo `izq` y `der`; devuelve el tipo del resultado o ERROR.

    La usan `a op b` y la asignación compuesta (`x += v` opera con '+').
    """

    # 1. Operadores lógicos: requieren bool en ambos lados y devuelven bool
    if op in ("&&", "||"):
        if izq != "bool" or der != "bool":
            reportar(
                az,
                "Operaciones permitidas",
                n,
                f"Operación lógica '{op}' inválida entre '{izq}' y '{der}'.",
                "Los operadores lógicos '&&' y '||' solo aceptan operandos de tipo 'bool'.",
            )
            return ERROR
        return "bool"

    # 2. Operadores relacionales: devuelven bool
    if op in ("==", "!=", "<", ">", "<=", ">="):
        if op in ("<", ">", "<=", ">="):
            if izq not in ("int", "float64", "string") or izq != der:
                if conversion(az, n, izq, der):
                    return ERROR
                reportar(
                    az,
                    "Operaciones permitidas",
                    n,
                    f"No se pueden comparar valores de tipo '{izq}' y '{der}' con '{op}'.",
                    "Compara valores del mismo tipo (int, float64 o string).",
                )
                return ERROR
        else:
            if izq != der:
                if conversion(az, n, izq, der):
                    return ERROR
                reportar(
                    az,
                    "Operaciones permitidas",
                    n,
                    f"Comparación '{op}' inválida entre '{izq}' y '{der}'.",
                    "Ambos lados de la comparación deben ser del mismo tipo.",
                )
                return ERROR
        return "bool"

    # 3. Operadores aritméticos (+, -, *, /, %)
    # Primero detectamos si es un intento de conversión implícita entre int y float64
    if conversion(az, n, izq, der):
        return ERROR

    if op == "+":
        if izq in ("int", "float64", "string") and izq == der:
            return izq
        reportar(
            az,
            "Operaciones permitidas",
            n,
            f"Operación '+' inválida entre operandos de tipo '{izq}' y '{der}' (tipos incompatibles).",
            "El operador '+' solo suma números del mismo tipo (int o float64) o concatena dos 'string'.",
        )
        return ERROR

    # 4. Operadores de bits y desplazamientos: solo entre enteros, dan int.
    if op in ("|", "^", "&", "&^", "<<", ">>"):
        if izq == "int" and der == "int":
            return "int"
        reportar(
            az,
            "Operaciones permitidas",
            n,
            f"Operación '{op}' inválida entre operandos de tipo '{izq}' y '{der}'.",
            f"El operador '{op}' solo se aplica entre números enteros ('int').",
        )
        return ERROR

    if op in ("-", "*", "/", "%"):
        if op == "%" and (izq != "int" or der != "int"):
            reportar(
                az,
                "Operaciones permitidas",
                n,
                f"Operación '%' inválida entre operandos de tipo '{izq}' y '{der}'.",
                "El operador módulo '%' solo se aplica entre números enteros ('int').",
            )
            return ERROR
        if izq in ("int", "float64") and izq == der:
            return izq
        reportar(
            az,
            "Operaciones permitidas",
            n,
            f"Operación '{op}' inválida entre operandos de tipo '{izq}' y '{der}' (tipos incompatibles).",
            f"El operador '{op}' solo puede aplicarse entre números del mismo tipo exacto ('int' o 'float64').",
        )
        return ERROR

    return ERROR


# ===========================================================================
# Validaciones posteriores a la sustentación
# ===========================================================================
# Lo que la Tabla 11 dejaba fuera: argumentos de llamadas, constantes
# inmutables, declaraciones sin usar y constantes enteras sin tipo.

def entera_sin_tipo(az: Analizador, nodo: Nodo) -> bool:
    """True si `nodo` es una constante entera sin tipo: `2`, `-2`, `(2 * N)` o una `const N = 2`."""
    if nodo.tipo == "BasicLit":
        return tipo_literal(nodo.dato) == "int"
    if nodo.tipo == "Ident":
        # buscar() y no identificador(): mirar el símbolo no es un uso.
        sim = buscar(az, nodo.dato)
        return sim is not None and sim.categoria == "Constante" and sim.tipo == "int"
    if nodo.tipo == "ParenExpr" or (nodo.tipo == "UnaryExpr" and nodo.dato in ("-", "+")):
        return bool(nodo.hijos) and entera_sin_tipo(az, nodo.hijos[0])
    if nodo.tipo == "BinaryExpr" and nodo.dato in ("+", "-", "*", "/", "%"):
        return all(entera_sin_tipo(az, h) for h in nodo.hijos)
    return False


def adaptar(az: Analizador, valor: Nodo, recibido: str, esperado: str) -> str:
    """Tipo que toma `valor` donde se espera `esperado`: float64 si es una constante entera sin tipo.

    En Go `var x float64 = 0` es válido; la regla Conversión solo debe saltar
    con valores que ya tienen tipo int (una variable, una llamada).
    """
    if recibido == "int" and esperado == "float64" and entera_sin_tipo(az, valor):
        return "float64"
    return recibido


def es_constante(az: Analizador, n: Nodo, simbolo: Simbolo) -> bool:
    """Regla Constantes: reporta y devuelve True si la sentencia `n` intenta cambiar una constante."""
    if simbolo.categoria != "Constante":
        return False
    reportar(az, "Constantes", n,
             f"No se puede cambiar el valor de la constante '{simbolo.nombre}'.",
             f"Si el valor debe cambiar, declara '{simbolo.nombre}' con 'var' en vez de 'const'.",
             texto=simbolo.nombre)
    return True


def argumentos_llamada(az: Analizador, n: Nodo, recibidos: list[str]) -> None:
    """Regla Llamadas a funciones: los argumentos de `f(...)` coinciden en cantidad y tipo con sus parámetros."""
    nombre = n.dato
    esperados = az.parametros[nombre]
    # ERROR en un parámetro: variádico o de un tipo fuera de la Tabla 9.
    if ERROR in recibidos or ERROR in esperados:
        return
    # `f(g())` con g de varios retornos pasa todos sus valores como argumentos.
    if len(recibidos) == 1 and len(esperados) > 1 and recibidos[0] == tupla(esperados):
        return
    if len(recibidos) != len(esperados):
        firma = ", ".join(esperados) or "sin parámetros"
        reportar(az, "Llamadas a funciones", n,
                 f"La función '{nombre}' espera {len(esperados)} argumento(s) ({firma}), "
                 f"pero recibió {len(recibidos)}.",
                 f"Pasa exactamente un valor por cada parámetro de '{nombre}'.")
        return
    for posicion, (arg, esperado, recibido) in enumerate(zip(n.hijos, esperados, recibidos), 1):
        recibido = adaptar(az, arg, recibido, esperado)
        if recibido == esperado:
            continue
        # Mismo criterio que `asignar`: la mezcla int/float64 es de la regla Conversión.
        regla = "Conversión" if {esperado, recibido} == set(NUMERICOS) else "Llamadas a funciones"
        # El argumento no guarda su columna; se señala el nombre de la función llamada.
        reportar(az, regla, arg,
                 f"El argumento {posicion} de '{nombre}' es de tipo '{recibido}', "
                 f"pero el parámetro espera '{esperado}'.",
                 f"Pasa un valor de tipo '{esperado}' en esa posición.", texto=f"{nombre}(")


def sin_usar(az: Analizador) -> None:
    """Regla Declaraciones sin usar: variables locales y paquetes importados que nunca se usan.

    Go no compila un programa con ellas. Las variables globales sin usar sí
    compilan, así que no se reportan.
    """
    for sim, nodo in az.declaraciones:
        if sim.usos > 0:
            continue
        if sim.categoria == "Paquete":
            reportar(az, "Declaraciones sin usar", nodo,
                     f"El paquete '{sim.nombre}' se importa pero no se usa.",
                     "Quita el import o usa el paquete.", texto=sim.nombre)
        elif sim.ambito != "global":
            reportar(az, "Declaraciones sin usar", nodo,
                     f"La variable '{sim.nombre}' se declara pero nunca se usa.",
                     f"Usa '{sim.nombre}' o quita su declaración; en un for range, "
                     "cambia la variable que no necesitas por '_'.", texto=sim.nombre)



# ===========================================================================
# Formas de la gramática completa de Go
# ===========================================================================
# El sintáctico acepta toda la especificación; aquí solo se registran los
# nombres que declaran las formas nuevas para no dar errores falsos de
# Identificadores. Lo que no se modela toma el tipo ERROR.

# Identificadores del bloque universo (spec §Predeclared identifiers) además
# de true y false, que tienen token propio.
PREDECLARADOS = frozenset({
    "any", "bool", "byte", "comparable", "complex64", "complex128", "error",
    "float32", "float64", "int", "int8", "int16", "int32", "int64", "rune",
    "string", "uint", "uint8", "uint16", "uint32", "uint64", "uintptr",
    "iota", "nil",
    "append", "cap", "clear", "close", "complex", "copy", "delete", "imag",
    "len", "make", "max", "min", "new", "panic", "print", "println", "real",
    "recover",
})


def declarar_varios(az: Analizador, n: Nodo, nombres: list[Nodo], tipo_nodo: Nodo | None,
                    valores: list[Nodo], clase: str) -> None:
    """Declara varios nombres a la vez: `a, b := f()`, `var a, b = 1, 2`, `const a, b = ...`.

    Cada nombre toma el tipo de su valor; con un solo valor de una función
    de varios resultados, el de cada resultado; si no se puede saber, ERROR.
    Con ':=' un nombre que ya existe en el mismo ámbito se reutiliza, como en Go.
    """
    tipos = [visitar(az, v) for v in valores]
    if len(valores) == 1 and len(nombres) > 1 and valores[0].tipo == "CallExpr" \
            and len(az.firmas.get(valores[0].dato, [])) == len(nombres):
        tipos = az.firmas[valores[0].dato]
    elif len(tipos) != len(nombres):
        tipos = [ERROR] * len(nombres)
    esperado = nombre_tipo(tipo_nodo, az) if tipo_nodo else None
    categoria = "Constante" if clase == "const" else "Variable"
    for ident, tipo in zip(nombres, tipos):
        if ident.dato == "_":
            continue
        if clase == ":=" and ident.dato in az.ambito.simbolos:
            identificador(az, ident.dato, ident, usar=False)
            continue
        if esperado and tipo:
            asignar(az, n, ident.dato, esperado, tipo)
        nodo = ident if categoria == "Variable" else None
        declarar(az, ident.dato, esperado or tipo or ERROR, categoria, ident.linea, nodo)


def sem_ValueSpec(az: Analizador, n: Nodo) -> None:
    """`var a, b = f()` o `const a, b = ...` con distinta cantidad de nombres y valores.

    dato = "var" o "const"; hijos [Names, tipo?, Values?].
    """
    tipo_nodo = next((h for h in n.hijos if h.tipo in ("Type", "MapType")), None)
    valores = next((h.hijos for h in n.hijos if h.tipo == "Values"), [])
    declarar_varios(az, n, n.hijos[0].hijos, tipo_nodo, valores, n.dato)


def sem_TypeSwitchStmt(az: Analizador, n: Nodo) -> None:
    """`switch v := x.(type) { case T: ... }`: v existe en cada case con tipo ERROR.

    hijos [Init?, TypeSwitchGuard(dato = v o ""), CaseClause...].
    """
    abrir(az, "switch")
    hijos = n.hijos
    if hijos[0].tipo == "Init":
        for sentencia in hijos[0].hijos:
            visitar(az, sentencia)
        hijos = hijos[1:]
    guarda, clausulas = hijos[0], hijos[1:]
    visitar(az, guarda.hijos[0])
    for clausula in clausulas:
        abrir(az, clausula.dato)
        if guarda.dato and guarda.dato != "_":
            declarar(az, guarda.dato, ERROR, "Variable", guarda.linea)
        # Los valores de un case son tipos: no se buscan como variables.
        for sentencia in clausula.hijos[1:] if clausula.dato == "case" else clausula.hijos:
            visitar(az, sentencia)
        cerrar(az)
    cerrar(az)


def sem_CommClause(az: Analizador, n: Nodo) -> None:
    """Un case de select; lo que declara (`case v := <-ch:`) vive solo en ese case."""
    abrir(az, n.dato)
    for hijo in n.hijos:
        visitar(az, hijo)
    cerrar(az)
