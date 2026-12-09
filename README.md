# GoTutor

Tutor web para aprender cómo un compilador analiza Go: el alumno escribe código
y ve, fase por fase, los tokens, el árbol sintáctico, la tabla de símbolos y
los errores, con explicaciones de cada fase.

Proyecto de Lenguajes de Programación (ESPOL), grupo 3. Las normas de trabajo
del grupo están en [CONTRIBUTING.md](CONTRIBUTING.md).

> **Versión de la sustentación: `v0.3.1`.** Es la versión que el grupo presentó
> en la sustentación: los avances 1, 2 y 3 (léxico, sintáctico y semántico).
> Se conserva intacta en la etiqueta
> [`v0.3.1`](https://github.com/LosGogos-G3/GoTutor/releases/tag/v0.3.1) del repo
> del grupo, [LosGogos-G3/GoTutor](https://github.com/LosGogos-G3/GoTutor).
> El desarrollo posterior continúa de forma personal en
> [AndreewCore/GoTutor](https://github.com/AndreewCore/GoTutor).

```
GoTutor/
├── algoritmos/               algoritmoN.go (válido) y sus versiones con errores de cada fase
│                             (_errorM léxico, _errorsynM sintáctico, _errorsemM semántico)
├── backend/                  Python 3.11+ · Flask · PLY
│   ├── analizador/
│   │   ├── lexico.py         análisis léxico (ply.lex)
│   │   ├── sintactico.py     análisis sintáctico + AST (ply.yacc)
│   │   ├── semantico.py      análisis semántico + tabla de símbolos
│   │   └── modelos.py        contrato de datos con la interfaz (no cambiar campos)
│   ├── servicio.py           ejecuta las 3 fases en orden y arma el JSON
│   ├── bitacora.py           escribe los logs de cada fase en logs/
│   ├── app.py                API Flask (POST /api/analizar)
│   ├── probar_lexico.py      corre solo el léxico sobre un .go y deja su log
│   ├── probar_sintactico.py  corre el sintáctico sobre un .go y deja su log
│   ├── probar_semantico.py   corre el semántico sobre un .go y deja su log
│   ├── logs/                 logs generados en cada análisis
│   └── tests/                pruebas de la integración
└── frontend/                 Vite + JavaScript sin framework (pnpm)
    └── src/
        ├── vistas/           Ejemplos, Análisis libre, Guardados, Cuaderno
        ├── datos/            ejemplos, textos del tutor y almacenamiento de guardados
        ├── nube/firebase.js  esqueleto de login con Google (pendiente)
        └── …
```

## Cómo correrlo

Se necesitan dos terminales.

**Backend** (puerto 8000):

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

**Frontend** (puerto 5173, redirige `/api` al backend):

```bash
cd frontend
pnpm install
pnpm dev
```

Abre http://localhost:5173.

Para tener todo en un solo proceso (por ejemplo, en la presentación), ejecuta
`pnpm build` en `frontend/` y luego `python app.py`. Flask sirve el build en
http://localhost:8000.

Pruebas: `cd backend && python -m unittest -v`.

- `test_lexico.py`, `test_punto_y_coma.py`: cada apartado de «Lexical elements»
  de la especificación de Go y la inserción automática de `;`. Los rangos
  (dígitos por base, valores de los escapes, categorías Unicode) se prueban con
  análisis de valores límite robusto.
- `test_sintactico.py`: cada producción de la gramática por sección de la
  especificación, con análisis de valores límite robusto donde hay cantidades
  (elementos de una lista, índices de un rebanado, partes de un for,
  anidamiento, niveles de precedencia vecinos), la forma del AST y los
  mensajes de error. Si `gofmt` está instalado, compara con el parser oficial
  de Go (`tests/datos/toda_la_sintaxis.go`).
- `test_semantico.py`: las seis reglas de la Tabla 11, las validaciones
  posteriores, los tipos de los literales y la tabla de símbolos.
- `test_integracion.py`: las tres fases reales sobre `algoritmos/`. Los
  válidos pasan todo y cada archivo de errores falla en su fase y línea.
- `test_api.py`, `test_contrato.py`, `test_concurrencia.py`, `test_bitacora.py`:
  API (con valores límite de tamaño), JSON que lee la interfaz, candado entre
  peticiones y logs.
- `test_probar.py`: los scripts `probar_*.py` escriben solo el log de su fase
  y devuelven 1 si una fase anterior tiene errores.
- `test_ejemplos.py`: cada ejemplo de la vista Ejemplos debe fallar en la fase
  y línea que declara (necesita Node para leer `ejemplos.js`).

Lo esperado es `OK (expected failures=6)`. Esas seis pruebas de
`test_semantico.py` documentan diferencias conocidas con Go: si una empieza a
pasar, unittest la reporta como *unexpected success* y hay que quitarle la marca.

## Avance 1: analizador léxico

**Estado: completo.** El analizador léxico (`backend/analizador/lexico.py`,
con PLY) reconoce el subconjunto de Go del proyecto.

| Integrante | Usuario | Reglas léxicas | Algoritmos de prueba |
|---|---|---|---|
| Paúl Rodríguez | `AndreewCore` | Delimitadores, Comentarios | `algoritmo1.go`, `algoritmo1_error1.go`, `algoritmo1_error2.go` |
| Danilo García | `Danilogb18` | Variables, Tipos de datos | `algoritmo2.go`, `algoritmo2_error1.go`, `algoritmo2_error2.go` |
| Samuel Echeverría | `SamuelEcheverria` | Operadores, Palabras reservadas | `algoritmo3.go`, `algoritmo3_error1.go`, `algoritmo3_error2.go` |

Cada integrante aporta un programa válido con la mayoría de tokens del
subconjunto y dos versiones con errores léxicos. Los logs de esas pruebas están
en `backend/logs/`. Para reproducir uno:

```bash
cd backend
python probar_lexico.py ../algoritmos/algoritmo3_error1.go -u SamuelEcheverria
```

## Avance 2: analizador sintáctico

El analizador sintáctico (`backend/analizador/sintactico.py`, con `ply.yacc`)
construye el árbol que se dibuja en la interfaz y reporta cada error de
sintaxis con línea, columna, un mensaje en español y una sugerencia. Tras un
error sigue analizando, así que un programa puede mostrar varios errores.

Las reglas salen de la Tabla 11 del documento del proyecto más un reparto
extra del avance 2 (detalle en [CONTRIBUTING.md](CONTRIBUTING.md)):

| Integrante | Usuario | Reglas sintácticas | Algoritmos de prueba |
|---|---|---|---|
| Paúl Rodríguez | `AndreewCore` | Variable con tipo (y sin tipo), for condicional e infinito, map, funciones con retorno, `fmt` (impresión y lectura), acceso por índice, structs y métodos | `algoritmo1.go`, `algoritmo1_errorsyn1.go`, `algoritmo1_errorsyn2.go` |
| Danilo García | `Danilogb18` | Asignación (simple y compuesta), slice, for range, funciones con múltiple retorno, expresiones booleanas, `:=`, for clásico, `x++` / `x--` | `algoritmo2.go`, `algoritmo2_errorsyn1.go`, `algoritmo2_errorsyn2.go` |
| Samuel Echeverría | `SamuelEcheverria` | Constante, arreglo, if / else, funciones sin retorno, expresiones aritméticas, `switch` | `algoritmo3.go`, `algoritmo3_errorsyn1.go`, `algoritmo3_errorsyn2.go` |

Cada integrante aporta su programa válido, que pasa el sintáctico sin errores,
y dos versiones con errores de sintaxis. Cada archivo con errores lista en su
encabezado los errores esperados y su línea. Los logs están en `backend/logs/`
(`sintactico-<usuario>-<fecha>-<hora>.txt`). Para reproducir uno:

```bash
cd backend
python probar_sintactico.py ../algoritmos/algoritmo1_errorsyn1.go -u AndreewCore
```

### Después de la sustentación

La gramática sigue ahora toda la especificación de Go: importaciones
agrupadas y con alias, declaraciones agrupadas y con varios nombres, `iota`,
tipos definidos y alias, genéricos con restricciones (`~int | ~float64`),
punteros, funciones literales, canales, interfaces, parámetros agrupados y
variádicos, resultados con nombre, conversiones (`float64(x)`), rebanado,
aserciones de tipo, asignación múltiple y a índices o campos, `if`/`switch`
con sentencia inicial, `case` con varios valores, type switch, `select`,
etiquetas, `goto`, `go`, `defer` y las formas de `for` con partes opcionales.
Las construcciones del avance 2 conservan su árbol, así que el semántico no
cambia para ellas.

También rechaza lo que el compilador de Go rechaza al leer el programa: una
constante sin valor, una expresión sola como sentencia (`x + 1`), `.(type)`
fuera de un switch, `:=` con algo que no es un nombre, sentencias fuera de una
función o funciones declaradas dentro de otra. El encabezado de
`sintactico.py` explica cómo se resuelven las ambigüedades de Go en una
gramática LALR(1) (la gramática no tiene conflictos sin resolver). Se probó
con la biblioteca estándar de Go: acepta todos sus archivos salvo uno que el
compilador también rechaza.

## Avance 3: analizador semántico

**Estado: completo.** El analizador semántico (`backend/analizador/semantico.py`)
recorre el árbol del sintáctico, llena la tabla de símbolos con sus ámbitos
(global, función, `if`, `for`…) y aplica las seis reglas semánticas de la
Tabla 11 del documento. Solo corre si el léxico y el sintáctico terminaron sin
errores. Cada error dice la regla que lo detectó, por ejemplo
`[Asignación de tipo] No se puede asignar un valor de tipo 'int' a la variable 'curso' de tipo 'string'.`,
con línea, columna y una sugerencia, y el nodo del árbol queda marcado en rojo.

| Integrante | Usuario | Reglas semánticas | Algoritmos de prueba |
|---|---|---|---|
| Paúl Rodríguez | `AndreewCore` | Retorno de funciones, Asignación de tipo | `algoritmo1.go`, `algoritmo1_errorsem1.go`, `algoritmo1_errorsem2.go` |
| Danilo García | `Danilogb18` | Conversión, Estructuras de control | `algoritmo2.go`, `algoritmo2_errorsem1.go`, `algoritmo2_errorsem2.go` |
| Samuel Echeverría | `SamuelEcheverria` | Identificadores, Operaciones permitidas | `algoritmo3.go`, `algoritmo3_errorsem1.go`, `algoritmo3_errorsem2.go` |

Qué revisa cada regla:

- **Identificadores**: toda variable, constante o función que se usa está
  declarada en el ámbito actual o en uno que lo contiene.
- **Operaciones permitidas**: los operandos son de un tipo válido para el
  operador (`+` suma números del mismo tipo o concatena `string`, `%` solo con
  `int`, `&&` y `||` solo con `bool`), y el valor de cada `case` tiene el tipo
  del `switch`.
- **Conversión**: Go no convierte `int` a `float64` (ni al revés) de forma
  implícita, ni en una operación ni al asignar.
- **Estructuras de control**: la condición de un `if` o un `for` es `bool`.
- **Asignación de tipo**: el valor que se asigna tiene el mismo tipo que la
  variable.
- **Retorno de funciones**: cada `return` devuelve la cantidad y los tipos de
  la firma, y una función sin tipo de retorno no devuelve valores.

El programa válido de cada integrante pasa el semántico sin errores, y cada
versión con errores tiene uno o más errores de una de sus reglas. Los logs
están en `backend/logs/` (`semantico-<usuario>-<fecha>-<hora>.txt`), con la
tabla de símbolos y los errores. Para reproducir uno:

```bash
cd backend
python probar_semantico.py ../algoritmos/algoritmo2_errorsem2.go -u Danilogb18
```

Lo que no se considera está listado al inicio de `semantico.py`. Entre otras
cosas, no se revisan los structs y sus métodos ni las llamadas a paquetes
(`fmt.Println`). Para no dar errores en cascada, una expresión que tuvo un
error o que usa algo no considerado tiene el tipo `error`, y las reglas no se
aplican sobre ella.

### Después de la sustentación

Validaciones agregadas sobre `v0.3.1` (último bloque de `semantico.py`,
pruebas en `backend/tests/test_semantico.py`):

- **Llamadas a funciones**: la cantidad y el tipo de los argumentos coinciden
  con los parámetros. Una función se puede llamar antes de su declaración,
  como en Go.
- **Asignación compuesta e incremento**: `x += v` y `x -= v` siguen las reglas
  de `+` y `-`, y `x++` / `x--` solo se aplican a números.
- **Constantes**: no se les asigna un valor nuevo ni se incrementan.
- **Declaraciones sin usar**: variables locales y paquetes importados que
  nunca se usan, que Go no compila.
- **Constantes enteras sin tipo**: `var x float64 = 0` y `x * 2` con `x`
  float64 son válidos, como en Go. La regla de Conversión sigue reportando un
  valor que ya es `int` (una variable o una llamada).
- **Gramática completa**: las formas nuevas del sintáctico declaran sus nombres
  (`a, b := f()`, `var (...)`, resultados con nombre, `if x := f(); ...`,
  type switch, `select`) y las funciones integradas (`len`, `append`, `make`),
  `nil` e `iota` existen, así que no hay errores falsos. Los operadores de bits
  (`|`, `&`, `^`, `&^`, `<<`, `>>`) siguen la regla de Operaciones permitidas
  (solo enteros). Los tipos fuera de la Tabla 9 (`int64`, `*T`, `chan T`,
  genéricos) tienen el tipo `error` y no se revisan.

## Logs

Cada análisis escribe en `backend/logs/` un archivo por cada fase que se ejecutó:

```
lexico-<usuarioGit>-<dd-mm-aaaa>-<HHhMM>.txt
sintactico-<usuarioGit>-<dd-mm-aaaa>-<HHhMM>.txt
semantico-<usuarioGit>-<dd-mm-aaaa>-<HHhMM>.txt
```

Si hay varios análisis en el mismo minuto, se agregan al final del mismo
archivo, separados por una línea de `=`, en vez de sobrescribirlo.

El usuario se toma de `git config user.name` (sin tildes ni espacios). Para
usar otro nombre: `GOTUTOR_USUARIO_GIT=MiUsuario python app.py`, o
`-u MiUsuario` en `probar_lexico.py`, `probar_sintactico.py` o
`probar_semantico.py`.

## Contrato de la API

`POST /api/analizar` con `{"codigo": "...", "archivo": "main.go"}`. Responde:

```jsonc
{
  "archivo": "main.go",
  "fases": {
    "lex": {"estado": "ok", "errores": []},
    "syn": {"estado": "error", "errores": [
      {"fase": "syn", "linea": 9, "columna": 2,
       "mensaje": "Se esperaba ')' antes de '}'.", "sugerencia": "…"}
    ]},
    "sem": {"estado": "pendiente", "errores": []}
  },
  "tokens":   [{"tipo": "PACKAGE", "valor": "package", "linea": 1, "columna": 1}],
  "ast":      {"tipo": "Program", "dato": "", "linea": 1, "hijos": [], "error": null},
  "simbolos": null,
  "logs":     ["logs/lexico-AndreewCore-02-11-2026-14h05.txt"]
}
```

Los estados posibles son `ok`, `error`, `pendiente` (una fase anterior falló),
`no_impl` y `fallo` (excepción de Python).

## Inicio de sesión y nube (pendiente)

Por ahora todos usan el perfil **Invitado**, y los programas guardados y las
notas viven en el `localStorage` del navegador. La estructura para Firebase ya
existe, pero no está conectada:

- `frontend/src/nube/firebase.js`: login con Google (Firebase Auth).
- `frontend/src/datos/almacen-firestore.js`: guardados por usuario en
  `usuarios/{uid}/guardados/{id}`. Trae las reglas de seguridad previstas.
- `frontend/src/datos/guardados.js`: las vistas solo hablan con este módulo;
  para cambiar a la nube basta con `usarAlmacen(almacenFirestore, uid)`.

Para conectarlo: `pnpm add firebase`, crear el proyecto en Firebase (plan Spark,
gratis), activar Google en Authentication y Cloud Firestore, copiar
`frontend/.env.example` a `frontend/.env.local` con la config, e implementar
las funciones marcadas como pendientes.

## Integración continua

GitHub Actions (`.github/workflows/ci.yml`) corre las pruebas del backend en
Python 3.11 y 3.14, y `pnpm build` del frontend, en cada PR y en cada push a
`dev`, `staging` y `main`. Los PR hacia ramas de fase como `feature/lexico`
no la corren. También falla si las pruebas dejan archivos sueltos
en el repo (logs, `parsetab.py`).
