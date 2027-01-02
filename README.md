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
│   │   ├── semantico/        análisis semántico + tabla de símbolos (un módulo por tema)
│   │   │   └── paquetes/     resúmenes de la biblioteca estándar (fmt, strings, strconv...)
│   │   └── modelos.py        contrato de datos con la interfaz (no cambiar campos)
│   ├── herramientas/stubs/   genera los resúmenes de paquetes con go/types
│   ├── servicio.py           ejecuta las 3 fases en orden y arma el JSON
│   ├── bitacora.py           escribe los logs de cada fase en logs/
│   ├── trabajador.py         proceso hijo: analiza un programa con límites y termina
│   ├── aislamiento.py        lanza ese proceso y reparte los cupos
│   ├── tasa.py               límite de peticiones por IP y por cuenta
│   ├── progreso.py           guarda en Firestore los retos aprobados
│   ├── identidad.py          reconoce la cuenta por su token de Firebase
│   ├── curso/                módulos y retos del curso, y quién aprueba
│   ├── app.py                API Flask (análisis y curso)
│   ├── probar_lexico.py      corre solo el léxico sobre un .go y deja su log
│   ├── probar_sintactico.py  corre el sintáctico sobre un .go y deja su log
│   ├── probar_semantico.py   corre el semántico sobre un .go y deja su log
│   ├── logs/                 logs generados en cada análisis
│   └── tests/                pruebas de la integración
└── frontend/                 Vite + JavaScript sin framework (pnpm)
    └── src/
        ├── vistas/           Curso, Reto, Ejemplos, Análisis libre, Guardados, Cuaderno, Documentación, Privacidad
        ├── datos/            ejemplos, reglas de la especificación, textos del tutor y guardados
        ├── estilos.css       paletas clara y oscura, y estilos de toda la interfaz
        ├── nube/             conexión con Firebase: inicio de sesión con Google
        ├── cuenta.js         entrar, salir y qué almacén usa cada sesión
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

`python app.py` usa Waitress, un servidor de producción, sin modo de depuración.
Un cambio en el analizador se ve en el siguiente análisis, porque cada uno corre
en un proceso nuevo; un cambio en `app.py` sí pide reiniciar.

Pruebas: `cd backend && python -m unittest -v`, y `cd frontend && pnpm test` para el
modelo del [árbol interactivo](#árbol-interactivo). Las cuentas se prueban con
`pnpm test:nube` ([detalles](#cuentas-y-nube)).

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
  posteriores, un caso por cada regla de la especificación, los tipos de los
  literales y la tabla de símbolos. Cada fragmento da el mismo veredicto que
  `go build`.
- `test_integracion.py`: las tres fases reales sobre `algoritmos/`. Los
  válidos pasan todo y cada archivo de errores falla en su fase y línea.
- `test_api.py`, `test_contrato.py`, `test_bitacora.py`: API (con valores límite
  de tamaño y cabeceras de seguridad), JSON que lee la interfaz y logs.
- `test_aislamiento.py`, `test_tasa.py`: los límites del proceso hijo, los cupos,
  el límite por IP y una batería de entradas hostiles que pasa por la API real.
- `test_identidad.py`: tokens de sesión firmados con una clave de prueba: vencidos,
  alterados, de otro proyecto o sin firma.
- `test_progreso.py`: qué se escribe en la nube, con un Firestore falso: cuentas que se
  eliminan, conflictos, fallos y claves mal puestas.
- `test_imports.py`: falla si el analizador importa un módulo fuera de la lista
  permitida o usa `eval`, `exec` o un proceso.
- `test_probar.py`: los scripts `probar_*.py` escriben solo el log de su fase
  y devuelven 1 si una fase anterior tiene errores.
- `test_catalogo.py`: cada caso del [catálogo](#catálogo-de-casos) falla con la
  regla, la línea y el mensaje que declara, su corrección no tiene errores y
  toda regla tiene al menos un caso. Con Go 1.27 instalado, el compilador tiene
  que rechazar cada caso y aceptar cada corrección.
- `test_curso.py`: la solución de cada [reto](#curso) aprueba; no aprueban el código
  inicial, un programa vacío, borrar lo que falla ni ningún programa público.
- `test_especificacion.py`: la vista Documentación. Sus ejemplos se analizan de
  verdad; con Go 1.27 instalado, también se comprueba que cada cita esté tal
  cual en la especificación y que el compilador acepte los ejemplos válidos.
- `test_ejemplos.py`: cada ejemplo de la vista Ejemplos debe fallar en la fase
  y línea que declara (necesita Node para leer `ejemplos.js`).

Lo esperado es `OK`.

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

**Estado: completo.** El analizador semántico (`backend/analizador/semantico/`)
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

En la versión de la sustentación quedaban fuera los structs, los métodos y las
llamadas a paquetes; desde entonces el semántico sigue toda la especificación
(ver abajo). Para no dar errores en cascada, una expresión que ya tuvo un
error no se vuelve a revisar.

### Después de la sustentación

El semántico se reescribió para seguir toda la especificación de Go, con la
organización de `go/types`: `backend/analizador/semantico/` tiene un módulo
por tema (tipos, constantes, declaraciones, expresiones, sentencias, funciones
integradas, genéricos y paquetes), y su encabezado explica el recorrido. Las
seis reglas de la Tabla 11 conservan sus mensajes; las demás validaciones usan
una regla por tema:

- **Llamadas a funciones**: cantidad y tipo de los argumentos, funciones
  variádicas (`f(xs...)`) y llamadas que pasan varios resultados (`f(g())`).
- **Constantes**: no se les asigna, sus valores son constantes y `iota` solo
  existe en un `const`.
- **Declaraciones sin usar**: variables locales, imports y la variable de un
  type switch que nunca se usan.
- **Redeclaración**: un nombre repetido en el mismo bloque, en una firma o en
  el nivel superior.
- **Declaración corta**: `:=` declara al menos una variable nueva y no repite
  nombres.
- **Asignaciones**: igual cantidad de valores y destinos (`a, b := f()`), y el
  destino se puede asignar (no un `string[i]` ni un campo de un valor en un map).
- **Sentencias terminantes**: una función con resultados termina en `return`,
  `panic`, un `for` sin condición o un `if`/`switch` que cubren todos los casos;
  se señala en la llave que la cierra.
- **Etiquetas**: definidas, usadas, de un `for`/`switch`/`select` que contiene
  el `break` o `continue`, y `goto` sin saltar dentro de un bloque ni por encima
  de una declaración.
- **Identificador vacío**: `_` no se lee como valor.
- **Funciones main e init**: el paquete `main` declara `func main()`, y `main` e
  `init` no tienen parámetros ni resultados.
- **Representación de constantes**: una constante cabe en su tipo
  (`var b byte = 300`), con aritmética exacta como el compilador.
- **Declaraciones de tipo**: campos repetidos, tipos que se contienen a sí
  mismos, claves de map comparables y longitudes de arreglo constantes.
- **Métodos**: el receptor es un tipo de este paquete, sin métodos repetidos ni
  métodos que choquen con un campo, y el receptor puntero se puede direccionar.
- **Selectores**, **Índices** y **Literales compuestos**: campos y métodos que
  existen (también promovidos por campos embebidos), índices enteros dentro de
  rango, y literales con los campos, claves y cantidad de elementos correctos.
- **Funciones integradas**: `len`, `cap`, `append`, `make`, `new`, `copy`,
  `delete`, `clear`, `close`, `min`, `max`, `complex`, `real`, `imag`, `panic`,
  `recover` y `print`, con sus tipos; y el resultado de `append` no se descarta.
- **Paquetes**: nombres exportados que existen en el paquete e imports
  repetidos. Los paquetes conocidos (`fmt`, `strings`, `strconv`, `math`,
  `errors`, `os`, `sort`, `unicode`, `unicode/utf8`, `time`, `math/rand`,
  `bufio`, `io`, `bytes`, `sync`, `slices`, `maps`, `iter`) se leen de
  resúmenes generados con `go/types`
  (`go run herramientas/stubs/main.go analizador/semantico/paquetes fmt ...`);
  de otro paquete no se revisa lo que se usa.
- **Interfaces**: un tipo implementa la interfaz a la que se asigna, y una
  aserción `x.(T)` se aplica a una interfaz y puede cumplirse.
- **Genéricos**: argumentos de tipo que cumplen la restricción, inferencia en
  las llamadas e interfaces con uniones (`~int | ~float64`) solo como restricción.
- **Canales**: envío y recepción según la dirección del canal (`chan<-`, `<-chan`).
- **Inicialización**: una constante o variable de nivel superior no depende de
  sí misma, tampoco a través de funciones o métodos.

Además, el tipo de cada expresión es el de Go: `int64`, `rune`, punteros,
structs, maps, funciones y genéricos se revisan como `int` y `float64`, y las
constantes sin tipo siguen sus reglas (`var x float64 = 1` es válido,
`var i int = 1e3` también).

Se comparó con las pruebas del propio compilador (Go 1.27.5):

- De los 1557 programas de un archivo de `/usr/lib/go/test` marcados `run` o
  `compile`, solo uno válido se rechaza por error: usa exponentes que pasan el
  límite de las constantes de GoTutor. A otros 34 se les pide `func main`, que
  esas pruebas omiten a propósito.
- De los 2670 errores marcados en los programas de prueba de `go/types`, detecta
  1936 en la misma línea (se cuentan también los de `unsafe`, de paquetes de
  varios archivos y los que están dentro de comentarios).

### Documentación de las reglas

La vista **Documentación** (`#documentacion`) recorre las 144 secciones de la
[especificación de Go](https://go.dev/ref/spec) (versión go1.27). Cada una tiene
citas textuales con enlace al original, lo que comprueba GoTutor, el módulo que
lo hace y ejemplos que se pueden abrir en Análisis libre. Las secciones que solo
describen la ejecución se marcan como tales, y las que no se cumplen del todo
dicen su límite. El contenido está en `frontend/src/datos/especificacion.js`; los
ejemplos con error se citan por su id del catálogo.

### Catálogo de casos

`frontend/src/datos/catalogo.json` es la única fuente de programas con error: la
usan la documentación, la vista Ejemplos y las pruebas. Cada caso trae:

| Campo | Contenido |
|-------|-----------|
| `id` | Identificador fijo; no se cambia ni se reutiliza |
| `seccion` | Sección de la especificación de Go (el ancla de go.dev/ref/spec) |
| `fase`, `regla`, `linea` | El error que enseña |
| `mensaje` | Texto exacto que muestra GoTutor |
| `codigo` | Programa completo que falla |
| `corregido` | El mismo programa sin errores |

Las reglas de cada fase están en `backend/analizador/reglas.py`. La API envía ese
nombre en el campo `regla` de cada error, así que se puede saber qué se detectó
sin leer el mensaje. Una regla nueva necesita al menos un caso en el catálogo.

## Curso

`backend/curso/` tiene los módulos, con explicación, ejemplo y retos. Hay dos tipos
de reto:

- **Corregir:** el programa llega con errores y tiene que quedar sin ninguno.
- **Provocar:** el programa es válido y hay que causar un error concreto, y solo ese.

Califica el servidor, con el mismo análisis aislado de siempre: nunca ejecuta el
código. Compara la fase y la regla de los errores, no sus mensajes, y busca en los
tokens lo que el reto pide conservar (`pide`), en la función que corresponde. El error
provocado, además, tiene que estar donde dice el reto (`error`). Por eso
no aprueba un programa vacío, ni borrar o comentar la línea que falla. Tampoco se
aprueba copiando un programa del catálogo o de la documentación.

- `modulos/`: un archivo por módulo. Cada reto cita el caso del catálogo en el que se
  basa, y de él salen la fase y la regla.
- `calificador.py`: decide si un resultado del analizador aprueba un reto.

En la interfaz, `#curso` muestra los módulos, `#curso/<módulo>` su explicación, sus retos y
sus casos, y `#reto/<id>` el editor. Lo que se escribe en un reto y las pistas vistas se
quedan en el navegador.

### Progreso

Solo el servidor marca un reto como aprobado. Cuando un intento con sesión aprueba,
`backend/progreso.py` lo anota en `usuarios/{uid}/curso/progreso`, con la fecha de
Firestore; también los casos vistos. El navegador lee ese documento, pero las reglas le prohíben escribirlo.

- **Casos vistos.** Un caso del catálogo cuenta como visto cuando alguien con sesión analiza
  su programa tal cual (el botón «Analizar» de Documentación o del curso) y el análisis
  termina; lo anota `/api/analizar`. Cambiarlo, o abrir la corrección, no cuenta. Sirve para
  la mención «Catálogo completo» del certificado, y demuestra que se recorrió el catálogo, no
  que se aprendió: para eso están los retos.
- **Permiso.** El servidor usa una cuenta de servicio con cuatro permisos:
  `datastore.databases.get` y `datastore.entities.get`, `.create` y `.update`. No puede
  borrar ni listar. Su clave JSON va en `GOTUTOR_FIREBASE_CREDENCIAL` y nunca en el
  repositorio. Al publicar en Vercel conviene cambiarla por su federación de identidades,
  que no usa claves: solo cambia `_credencial()`.
- **Sin clave**, los retos se califican igual y la respuesta avisa que no se guardaron.
- **Cuentas eliminadas.** Un token vale hasta una hora después de eliminar la cuenta. Por
  eso cada escritura comprueba, en la misma transacción, la marca de eliminación. El
  navegador no puede borrarla: si la eliminación falla, la cuenta se reabre para guardar
  programas, pero el progreso vuelve a guardarse dos horas después.
- **Cuota.** Aprobar un reto o ver un caso cuesta 2 lecturas y 1 escritura; repetirlo, solo
  las lecturas, y un intento fallido o analizar código propio, nada. Una cuenta que termina
  todo hace unas 200 escrituras en total.

### Pistas

`POST /api/curso/retos/<id>/ayuda` da la pista que sigue: hay tres, cada una más directa, y
después la solución, solo si ya hubo un intento propio. El servidor no guarda ese avance:
va en un **pase** firmado que el navegador devuelve en cada petición (`curso/ayuda.py`).
La firma sale de la clave de servicio; sin ella, los pases valen hasta reiniciar.

Las soluciones no se envían al navegador con el curso, pero el repositorio es público:
quien las busque en GitHub las encuentra.

## Aislamiento

GoTutor nunca compila ni ejecuta el programa del alumno: lo lee como texto. Lo
que hay que evitar es que una entrada agote el servidor.

- **Proceso desechable.** Cada análisis corre en un proceso hijo nuevo, sin las
  variables de entorno del servidor. En Linux tiene 5 s de CPU, 512 MB de memoria
  y no puede crear procesos ni escribir datos en archivos; el servidor lo termina a los
  10 s. En Windows solo se aplica ese último límite.
- **Topes.** 100 000 caracteres, 20 000 tokens, 1000 niveles de anidamiento, 100
  errores mostrados por fase y 4 MB de respuesta.
- **Turnos.** 4 análisis a la vez, 2 por cuenta
  (o por IP, sin sesión), con una cola corta. 60 por minuto y por IP, y otros 60 por
  cuenta aunque cambie de IP. Estos números se llevan en la memoria de cada proceso del servidor: con varias instancias hace
  falta además un límite global en la plataforma.
- **Cabeceras.** Content-Security-Policy sin código en línea, entre otras. Las pone
  Flask: si otro servidor entrega el frontend, debe repetirlas.

| Variable | Para qué | Por defecto |
|---|---|---|
| `GOTUTOR_LOGS` | `1` escribe los logs de abajo | `1` con `python app.py`; apagado con `app:app` |
| `GOTUTOR_PROXIES` | Cuántos proxies de confianza hay delante, para leer la IP real | `0` |
| `GOTUTOR_ANALISIS_POR_MINUTO` | Límite por IP | `60` |
| `GOTUTOR_ANALISIS_POR_CUENTA` | Límite por cuenta, además del de IP | `60` |
| `GOTUTOR_FIREBASE_PROYECTO` | Id del proyecto de Firebase; permite el [inicio de sesión](#cuentas-y-nube) en las cabeceras y verifica los tokens | vacío |
| `GOTUTOR_FIREBASE_CREDENCIAL` | Secreto: clave JSON de la cuenta de servicio que guarda el [progreso](#progreso) | vacío: no se guarda |

## Árbol interactivo

La fase sintáctica dibuja el árbol de izquierda a derecha: la raíz a la izquierda y los
tokens en una columna, uno por fila y en el orden del código. Un nodo que abarca un
solo token (un nombre, un literal) se dibuja como ese token.

- **Al abrir.** La letra sale a tamaño normal y se abren las ramas que caben en el
  panel; el resto queda plegado. El botón al borde de cada nodo abre su rama.
- **Enlace.** Al elegir un nodo se marcan su código, sus tokens y el camino a la raíz;
  si abarca varias líneas, el código se marca en el margen. Al poner el cursor en el
  código (o tocarlo, en el Cuaderno) se elige su token en el árbol. La elección se
  conserva al cambiar de fase.
- **Moverse.** Arrastrar, pellizcar o la rueda; Ctrl + rueda acerca.
- **Construir paso a paso.** Arma el árbol de las hojas a la raíz: cada nodo aparece
  cuando ya están sus hijos. Es el orden de un parser ascendente, simplificado para
  enseñar. Con un nodo elegido construye solo esa rama.
- **Cajas.** Cada nodo encierra el código que abarca; lo que va en una línea se lee en
  una línea. En `var a, b = 1, 2` cada declaración reúne lo suyo, así que ahí los tokens
  no siguen el orden del código.
- **Ampliar.** El árbol ocupa todo el ancho de Análisis libre. También se puede ocultar
  la explicación de la fase.
- **Lista.** El mismo árbol como lista desplegable, sin las hojas de puntuación. La
  elección entre dibujo, cajas y lista se recuerda.
- **Más.** Abrir todo, resumir, mostrar los `;` que Go agrega solo (ocultos al empezar)
  y, desde el dibujo, exportar a SVG el árbol como se ve, con los colores del tema.

| Tecla | En el dibujo | Durante la construcción |
|---|---|---|
| ← / → | Al padre / al primer hijo (abre la rama) | Paso anterior / siguiente |
| ↑ / ↓ | A la rama vecina | |
| Inicio / Fin | A la raíz / al último nodo visible | Primer / último paso |
| Intro o espacio | Pliega o abre la rama | |
| + / - / 0 | Acerca / aleja / ajusta | Igual |
| Esc | | Termina |

El código está en `frontend/src/arbol/`: `modelo.js` (funciones puras, con pruebas),
`dibujo.js` (el SVG), `enlace.js` (iluminar el código) y `vista.js` (la interacción).
Solo se dibuja la zona visible, así que un programa de 20 000 tokens se mueve sin
trabarse.

## Tema claro y oscuro

El selector de la barra ofrece **Automático** (sigue al sistema), **Claro** y
**Oscuro**, y recuerda la elección en el navegador. `frontend/public/tema.js` lo
aplica antes de dibujar la página, para que no haya destello.

Los colores se escriben solo en los dos bloques de tokens de
`frontend/src/estilos.css`. `backend/tests/test_tema.py` comprueba que no haya
colores fijos en otro sitio y que cada combinación cumpla contraste AA: 4.5:1 en
textos y 3:1 en bordes de campos y foco. Una combinación nueva se agrega ahí.

## Logs

Los logs son para el uso local: guardan el código analizado, así que en la web
quedan apagados (ver `GOTUTOR_LOGS`).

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
       "mensaje": "Token inesperado: '}'.", "sugerencia": "…",
       "regla": "Orden de los tokens"}
    ]},
    "sem": {"estado": "pendiente", "errores": []}
  },
  "tokens":   [{"tipo": "PACKAGE", "valor": "package", "linea": 1, "columna": 1}],
  "ast":      {"tipo": "Program", "dato": "", "linea": 1, "columna": 1,
               "desde": 0, "hasta": 2, "hijos": [], "error": null},
  "simbolos": null,
  "logs":     ["logs/lexico-AndreewCore-02-11-2026-14h05.txt"]
}
```

En cada nodo del árbol, `desde` y `hasta` son los índices en `tokens` del primer y
el último token que abarca, y `columna` es la del primero de ellos que está en
`linea`. Un nodo sin texto (la condición que falta en `for ;; {`) los trae en
`null`, con columna 0. El rango de un hijo siempre cabe en el de su padre.

Los estados posibles son `ok`, `error`, `pendiente` (una fase anterior falló),
`no_impl` y `fallo` (excepción de Python). Pasar los tokens o el anidamiento
máximos es un `error` normal de su fase.

Si no hay resultado, responde `{"error": "mensaje para el alumno"}` con uno de
estos códigos: 400 (petición mal formada), 401 (token de sesión vencido o alterado), 413 (código demasiado grande), 422 (el
análisis pasó el tiempo, la memoria o el tamaño de respuesta), 429 (demasiadas
peticiones) o 503 (sin cupo). Los dos últimos traen `Retry-After`.

`GET /api/curso` devuelve los módulos y los retos, sin soluciones.
`POST /api/curso/retos/<id>` con `{"codigo": "...", "pase": "..."}` califica un intento y responde
`{"aprobado": false, "motivos": ["…"], "fases": {…}, "progreso": null, "pase": "…"}`, con las fases de
arriba. Da los mismos errores que el análisis, y 404 si el reto no existe. Si aprueba,
`progreso` dice qué pasó al guardarlo: `guardado`, `invitado`, `no_disponible` (el servidor
no tiene clave), `eliminada` (la cuenta) o `fallo`; y llega `solucion` en lugar de `pase`.

`POST /api/curso/retos/<id>/ayuda` con `{"pase": "..."}` responde
`{"tipo": "pista", "numero": 1, "texto": "…", "pase": "…"}` o, al final,
`{"tipo": "solucion", "texto": "…", "pase": "…"}`. Da 409 si falta un intento para ver la solución.

## Cuentas y nube

Sin configurar nada, todos usan el perfil **Invitado**: los programas y las notas
viven en el `localStorage` del navegador y Firebase ni siquiera se descarga. Con
Firebase configurado, el menú del perfil permite entrar con Google y los
programas quedan en la cuenta.

- `frontend/src/nube/firebase.js`: carga el SDK y abre la ventana de Google.
- `frontend/src/cuenta.js`: entrar, salir y recuperar la sesión, también si cambia
  en otra pestaña.
- `frontend/src/datos/almacen-firestore.js`: programas de cada cuenta en
  `usuarios/{uid}/guardados/{id}`. Las vistas solo hablan con `datos/guardados.js`.
- `frontend/src/datos/migracion.js`: pasa los programas del modo invitado a la
  cuenta. Cada uno se quita del navegador solo cuando ya está en la nube.
- `firestore.rules`: cada cuenta lee y escribe solo lo suyo, con los campos y
  tamaños esperados. Lo que no aparece allí está prohibido.

El borrador de Análisis libre siempre se queda en el navegador.

Desde el menú del perfil se pueden descargar los datos en un JSON y eliminar la
cuenta. Firebase exige volver a confirmar la identidad; después se borran los
programas y, al final, la cuenta, porque sin ella ya no habría permiso para lo
primero. Mientras tanto, la marca `usuarios/{uid}/estado/eliminacion` hace que las
reglas rechacen lo que guarde otra pestaña o dispositivo. El [aviso de privacidad](frontend/src/vistas/privacidad.js) está en
`#privacidad`: si cambia qué se guarda o adónde se envía, hay que actualizarlo.

Con sesión, cada análisis lleva el token de Firebase en `Authorization: Bearer`.
`backend/identidad.py` comprueba su firma con las claves públicas de Google, sin usar la
clave de servicio, que solo hace falta para guardar el [progreso](#progreso). Un token vale hasta que vence, una
hora como máximo, aunque la sesión se cierre o la cuenta se elimine antes.

### Probar sin un proyecto de Firebase

Los emuladores necesitan Java 25 o posterior. Copia `frontend/.env.example` a
`frontend/.env.local`, pon `VITE_FIREBASE_EMULADOR=1`, `demo-gotutor` como
`VITE_FIREBASE_PROJECT_ID` y cualquier texto en las otras tres. Luego, en
`frontend/`, `pnpm emuladores` en una terminal y `pnpm dev` en otra. Para que Flask
también verifique la sesión, arráncalo con
`GOTUTOR_FIREBASE_PROYECTO=demo-gotutor FIREBASE_AUTH_EMULATOR_HOST=127.0.0.1:9099 FIRESTORE_EMULATOR_HOST=127.0.0.1:8080`.
Con la segunda variable acepta tokens sin firma, y con la tercera guarda el progreso en el
emulador: por eso solo arranca si el proyecto empieza con `demo-`.

`pnpm test:nube` levanta los emuladores y comprueba las reglas, el almacén, el
paso de programas y el progreso del curso con el SDK real y Flask, que necesita las
dependencias de `backend/`. No puede correr a la vez que `pnpm emuladores`.

### Conectar un proyecto real

1. Crea el proyecto en la [consola de Firebase](https://console.firebase.google.com)
   (el plan Spark es gratis) y registra una app web.
2. En Authentication activa Google y agrega el dominio del sitio a los autorizados.
3. Crea la base de Cloud Firestore en modo de producción y publica las reglas desde
   la raíz del repo: `pnpm dlx firebase-tools deploy --only firestore:rules --project <id>`.
4. Copia la config web a `frontend/.env.local` y compila. Estos valores son
   públicos: lo que protege los datos son las reglas.
5. Arranca el servidor con `GOTUTOR_FIREBASE_PROYECTO=<id>`, para que las cabeceras
   permitan el inicio de sesión. Solo admite el dominio `<id>.firebaseapp.com` como
   `VITE_FIREBASE_AUTH_DOMAIN`.
6. Para guardar el progreso del curso, crea una cuenta de servicio con los permisos de
   [Progreso](#progreso) y pon su clave JSON en `GOTUTOR_FIREBASE_CREDENCIAL`.

## Integración continua

GitHub Actions (`.github/workflows/ci.yml`) corre las pruebas del backend en
Python 3.11 y 3.14, y `pnpm test`, `pnpm test:nube` y `pnpm build` del frontend, en cada PR y en cada push a
`dev`, `staging` y `main`. Los PR hacia ramas de fase como `feature/lexico`
no la corren. También falla si las pruebas dejan archivos sueltos
en el repo (logs, `parsetab.py`).
