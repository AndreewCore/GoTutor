"""Nombres de las reglas: el campo `regla` de cada error.

Cada regla es un tema, así que el mismo nombre puede aparecer en dos fases
("Constantes": el parser pide el valor y el semántico revisa cuál es). La
pareja (fase, regla) identifica qué se detectó sin depender del mensaje: la usa
el catálogo de casos y la usarán los retos.
"""

# ---------------------------------------------------------------------------
# Semántico (también encabezan el mensaje: "[Regla] ...")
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

# ---------------------------------------------------------------------------
# Léxico
# ---------------------------------------------------------------------------
R_CARACTER = "Caracteres"
R_COMENT = "Comentarios"
R_NUMERO = "Literales numéricos"
R_RUNA = "Runas"
R_CADENA = "Cadenas"

# ---------------------------------------------------------------------------
# Sintáctico (además de varias de arriba)
# ---------------------------------------------------------------------------
R_ORDEN = "Orden de los tokens"
R_INCOMP = "Instrucción incompleta"
R_PUNTOYCOMA = "Punto y coma"
R_SUPERIOR = "Nivel superior"
R_PARAMS = "Parámetros y resultados"
R_EFECTO = "Expresiones sin efecto"
R_GO_DEFER = "Sentencias go y defer"

# ---------------------------------------------------------------------------
# De GoTutor, no de Go: no tienen casos en el catálogo
# ---------------------------------------------------------------------------
R_LIMITE = "Límites del análisis"
R_INTERNO = "Error interno"

# Reglas que puede reportar cada fase por un error del programa.
REGLAS = {
    "lex": (R_CARACTER, R_COMENT, R_NUMERO, R_RUNA, R_CADENA),
    "syn": (R_ORDEN, R_INCOMP, R_PUNTOYCOMA, R_SUPERIOR, R_PARAMS, R_EFECTO, R_GO_DEFER,
            R_CONST, R_TIPOS, R_GEN, R_METODOS, R_LIT, R_ASIGS, R_CORTA, R_CTRL, R_CANAL),
    "sem": (R_ID, R_OP, R_CONV, R_CTRL, R_RET, R_ASIG, R_LLAM, R_CONST, R_USO, R_REDECL,
            R_CORTA, R_ASIGS, R_TERM, R_ETIQ, R_VACIO, R_MAIN, R_REPR, R_TIPOS, R_METODOS,
            R_SEL, R_IND, R_LIT, R_INTEG, R_PAQ, R_INTERF, R_GEN, R_CANAL, R_INIC),
}
