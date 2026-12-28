/**
 * Contenido de la vista Documentación: cada sección de la especificación de Go,
 * con citas textuales y lo que GoTutor comprueba de ella.
 *
 * - `cita`: texto literal en inglés; `de` indica otra sección si no es la propia.
 * - `bien` / `mal`: programa que Go acepta / rechaza (ver `programa`).
 * - `fase` y `error`: dónde y con qué mensaje rechaza GoTutor el ejemplo `mal`.
 * - `fase` de la sección: "lex", "syn", "sem" o "ej" (solo ocurre al ejecutar).
 * - `limite`: lo que GoTutor todavía no comprueba.
 *
 * backend/tests/test_especificacion.py compara todo esto con el documento
 * oficial, con el analizador y con go build.
 */

export const ESPEC = {
  url:'https://go.dev/ref/spec',
  version:'go1.27',
  fecha:'26 de mayo de 2026'
};

/** Programa completo de un ejemplo: agrega package y func main si no los trae. */
export function programa(punto, clase) {
  const codigo = punto[clase];
  const inicio = punto.completo ? '' : 'package main\n\n';
  return `${inicio}${codigo}${/^func main\(/m.test(codigo) ? '' : '\n\nfunc main() {}'}\n`;
}

export const CAPITULOS = [
  {titulo:"Código fuente y elementos léxicos", secciones:[
    {id:"Notation", titulo:"Notación", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"The syntax is specified using a variant of Extended Backus-Naur Form (EBNF):",
          nota:"Las producciones EBNF de la especificación se tradujeron a reglas BNF de PLY: cada función p_… lleva la suya en el docstring. Las repeticiones { } pasan a reglas recursivas y las opciones [ ] a alternativas."}
      ]},
    {id:"Source_code_representation", titulo:"Representación del código fuente", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"Source code is Unicode text encoded in UTF-8.",
          nota:"El lexer trabaja con caracteres Unicode; un byte que no sea UTF-8 válido es un error.",
          bien:"var año = \"café\""},
        {cita:"Implementation restriction: For compatibility with other tools, a compiler may disallow the NUL character (U+0000) in the source text.",
          nota:"GoTutor adopta la misma restricción que el compilador oficial: rechaza el carácter NUL y admite la marca BOM solo al inicio del archivo."}
      ]},
    {id:"Characters", titulo:"Caracteres", fase:"lex", donde:["lexico.py"],
      limite:"Las letras dependen de la versión de Unicode de Python (14 en Python 3.11, 16 en 3.14). Go 1.27 usa Unicode 17, así que alguna letra muy reciente se rechaza.",
      puntos:[
        {cita:"Go treats all characters in any of the Letter categories Lu, Ll, Lt, Lm, or Lo as Unicode letters, and those in the Number category Nd as Unicode digits.",
          nota:"Las categorías se consultan en las tablas Unicode de Python (unicodedata), así que ñ, π o 世 son letras y ٣ es un dígito.",
          bien:"var π, 世界 = 3.14, \"mundo\"",
          mal:"var precio€ = 1",
          fase:"lex",
          error:"Carácter no reconocido: '€'."}
      ]},
    {id:"Letters_and_digits", titulo:"Letras y dígitos", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"The underscore character _ (U+005F) is considered a lowercase letter.",
          nota:"Un identificador puede empezar con _ y, por contar como minúscula, no se exporta.",
          bien:"var _interno = 1"}
      ]},
    {id:"Lexical_elements", titulo:"Elementos léxicos", fase:"lex", donde:["lexico.py"],
      puntos:[
        {nota:"Este capítulo agrupa comentarios, tokens, punto y coma, identificadores, palabras clave, operadores y literales; cada uno se detalla abajo."}
      ]},
    {id:"Comments", titulo:"Comentarios", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"General comments start with the character sequence /* and stop with the first subsequent character sequence */.",
          nota:"No se anidan: el primer */ cierra. Si el archivo termina antes, el comentario quedó abierto.",
          bien:"/* uno */ var x = 1 // dos",
          mal:"/* sin cerrar",
          fase:"lex",
          error:"Comentario de varias líneas sin cerrar."},
        {cita:"A general comment containing no newlines acts like a space. Any other comment acts like a newline.",
          nota:"Un comentario de varias líneas puede provocar la inserción de un ';', igual que un salto de línea.",
          mal:"var x = 1 /*\n*/ + 2",
          fase:"syn",
          error:"Token inesperado: '+'."}
      ]},
    {id:"Tokens", titulo:"Tokens", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"There are four classes: identifiers, keywords, operators and punctuation, and literals.",
          nota:"Son las cuatro familias de la tabla de tokens de GoTutor."},
        {cita:"While breaking the input into tokens, the next token is the longest sequence of characters that form a valid token.",
          nota:"Regla del lexema más largo: a<<=1 usa el token <<= y no << seguido de =.",
          bien:"func main() { a := 1; a <<= 1; _ = a &^ 2 }"}
      ]},
    {id:"Semicolons", titulo:"Punto y coma", fase:"lex", donde:["punto_y_coma.py"],
      puntos:[
        {cita:"When the input is broken into tokens, a semicolon is automatically inserted into the token stream immediately after a line's final token if that token is",
          nota:"Se inserta tras un identificador, un literal, break, continue, fallthrough, return, ++, --, ), ] o }. Por eso la llave que sigue a func main() va en la misma línea: el ) final insertaría un ';'.",
          bien:"func main() {\n\tx := 1\n\tx++\n}",
          mal:"func main()\n{\n}",
          fase:"syn",
          error:"Token inesperado: '{'."},
        {cita:"To allow complex statements to occupy a single line, a semicolon may be omitted before a closing \")\" or \"}\".",
          nota:"Lo resuelve la gramática: el último ';' de un bloque es opcional.",
          bien:"func main() { x := 1; _ = x }"}
      ]},
    {id:"Identifiers", titulo:"Identificadores", fase:"lex", donde:["lexico.py"],
      limite:"En 2x, la especificación separa el número 2 y el identificador x, y el error es sintáctico. GoTutor lo reporta en el léxico como número mal formado, un mensaje más claro; el programa se rechaza igual.",
      puntos:[
        {cita:"An identifier is a sequence of one or more letters and digits. The first character in an identifier must be a letter.",
          nota:"Un número pegado a letras, como 2x, no forma un identificador.",
          bien:"var x9, ThisVariableIsExported, αβ int",
          mal:"var 2x int",
          fase:"lex",
          error:"Número mal formado: '2x'."}
      ]},
    {id:"Keywords", titulo:"Palabras clave", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"The following keywords are reserved and may not be used as identifiers.",
          nota:"Las 25 palabras clave tienen su propio token, y la gramática no las admite donde va un nombre.",
          mal:"var func = 1",
          fase:"syn",
          error:"Token inesperado: 'func'."}
      ]},
    {id:"Operators_and_punctuation", titulo:"Operadores y puntuación", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"The following character sequences represent operators (including assignment operators) and punctuation [Go 1.18]:",
          nota:"Están los 48 símbolos, incluido ~ de las restricciones. Cualquier otro carácter suelto (?, #, $, @) es un error léxico.",
          mal:"func main() { x := true ? 1 : 2 }",
          fase:"lex",
          error:"Carácter no reconocido: '?'."}
      ]},
    {id:"Integer_literals", titulo:"Literales enteros", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"An optional prefix sets a non-decimal base: 0b or 0B for binary, 0, 0o, or 0O for octal, and 0x or 0X for hexadecimal [Go 1.13].",
          nota:"Se comprueba que cada dígito pertenezca a la base.",
          bien:"const a, b, c, d = 0b101, 017, 0o17, 0xBadFace",
          mal:"const a = 0b102",
          fase:"lex",
          error:"Número mal formado: '0b102'."},
        {cita:"For readability, an underscore character _ may appear after a base prefix or between successive digits",
          nota:"No puede ir al final, ni aparecer dos veces seguidas.",
          bien:"const n = 1_000_000",
          mal:"const n = 42_",
          fase:"lex",
          error:"Número mal formado: '42_'."}
      ]},
    {id:"Floating-point_literals", titulo:"Literales de punto flotante", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"A decimal floating-point literal consists of an integer part (decimal digits), a decimal point, a fractional part (decimal digits), and an exponent part (e or E followed by an optional sign and decimal digits).",
          nota:"Se admiten .5, 1. y 1e9; al exponente no le pueden faltar los dígitos.",
          bien:"const a, b, c = .25, 72.40, 1.e+0",
          mal:"const a = 1e+",
          fase:"lex",
          error:"Número mal formado: '1e'."},
        {cita:"A hexadecimal floating-point literal consists of a 0x or 0X prefix, an integer part (hexadecimal digits), a radix point, a fractional part (hexadecimal digits), and an exponent part (p or P followed by an optional sign and decimal digits).",
          nota:"En hexadecimal el exponente p es obligatorio.",
          bien:"const a = 0x1p-2",
          mal:"const a = 0x1.5e-2",
          fase:"lex",
          error:"Número mal formado: '0x1.5e'."}
      ]},
    {id:"Imaginary_literals", titulo:"Literales imaginarios", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"An imaginary literal represents the imaginary part of a complex constant. It consists of an integer or floating-point literal followed by the lowercase letter i.",
          nota:"Forma un solo token IMAGINARIO con cualquier base.",
          bien:"const a, b = 2.71828i, 0x10i"}
      ]},
    {id:"Rune_literals", titulo:"Literales de runa", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"Within the quotes, any character may appear except newline and unescaped single quote.",
          nota:"Entre comillas simples cabe un solo carácter o una secuencia de escape.",
          bien:"const a, b, c = 'ä', '\\n', '\\u12e4'",
          mal:"const a = 'aa'",
          fase:"lex",
          error:"Una runa lleva un solo carácter: 'aa'."},
        {cita:"An unrecognized character following a backslash in a rune literal is illegal.",
          nota:"También se revisan los valores: '\\400' pasa de 255 y '\\uDFFF' es medio par sustituto.",
          mal:"const a = '\\k'",
          fase:"lex",
          error:"Secuencia de escape desconocida: '\\k'."}
      ]},
    {id:"String_literals", titulo:"Literales de texto", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"Raw string literals are character sequences between back quotes, as in `foo`.",
          nota:"Pueden ocupar varias líneas y no interpretan escapes.",
          bien:"const s = `línea 1\nlínea \\n 2`"},
        {cita:"Interpreted string literals are character sequences between double quotes, as in \"bar\". Within the quotes, any character may appear except newline and unescaped double quote.",
          nota:"Un salto de línea antes de la comilla de cierre deja el texto sin cerrar.",
          bien:"const s = \"\\u65e5本\\U00008a9e\"",
          mal:"const s = \"hola",
          fase:"lex",
          error:"Cadena de texto sin cerrar."}
      ]}
  ]},
  {titulo:"Constantes y variables", secciones:[
    {id:"Constants", titulo:"Constantes", fase:"sem", donde:["constantes.py"],
      limite:"El límite para exponentes de punto flotante y textos constantes (un millón de caracteres) es menor que el del compilador oficial.",
      puntos:[
        {cita:"Numeric constants represent exact values of arbitrary precision and do not overflow.",
          nota:"Se calculan con enteros y fracciones exactas de Python. Solo se redondean al darles un tipo de punto flotante.",
          bien:"const grande = 1 << 100\nconst chico = grande >> 98"},
        {cita:"It is an error if the constant value cannot be represented as a value of the respective type.",
          nota:"El valor se conoce al analizar, así que el desborde se detecta sin ejecutar.",
          mal:"var b byte = 256",
          fase:"sem",
          error:"[Representación de constantes] La constante 256 no cabe en el tipo 'byte' (desborda)."},
        {cita:"Implementation restriction: Although numeric constants have arbitrary precision in the language, a compiler may implement them using an internal representation with limited precision.",
          nota:"GoTutor usa 512 bits para enteros, como el compilador oficial.",
          mal:"const x = 1 << 600",
          fase:"sem",
          error:"[Operaciones permitidas] Desplazamiento inválido: el resultado no cabe en una constante (más de 512 bits)."}
      ]},
    {id:"Variables", titulo:"Variables", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"A variable is a storage location for holding a value. The set of permissible values is determined by the variable's type.",
          nota:"Cada variable entra en la tabla de símbolos con su tipo estático; de él dependen las comprobaciones de asignación.",
          mal:"var n int = \"uno\"",
          fase:"sem",
          error:"[Asignación de tipo] No se puede asignar un valor de tipo 'string' a la variable 'n' de tipo 'int'."}
      ]}
  ]},
  {titulo:"Tipos", secciones:[
    {id:"Types", titulo:"Tipos", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A type determines a set of values together with operations and methods specific to those values.",
          nota:"Los tipos son objetos propios (Basico, Arreglo, Struct, Firma…) y no textos, para comparar su estructura.",
          mal:"var x = 1\nvar y x",
          fase:"sem",
          error:"[Identificadores] 'x' no es un tipo."}
      ]},
    {id:"Boolean_types", titulo:"Tipo booleano", fase:"sem", donde:["universo.py"],
      puntos:[
        {cita:"A boolean type represents the set of Boolean truth values denoted by the predeclared constants true and false. The predeclared boolean type is bool; it is a named type.",
          nota:"No hay conversión entre números y bool.",
          bien:"var ok bool = true",
          mal:"var ok bool = 1",
          fase:"sem",
          error:"[Asignación de tipo] No se puede asignar un valor de tipo 'int' a la variable 'ok' de tipo 'bool'."}
      ]},
    {id:"Numeric_types", titulo:"Tipos numéricos", fase:"sem", donde:["universo.py"],
      puntos:[
        {cita:"Explicit conversions are required when different numeric types are mixed in an expression or assignment.",
          nota:"int e int32 son tipos distintos aunque midan lo mismo; solo byte/uint8 y rune/int32 son alias.",
          bien:"var a int32 = 1\nvar b = int(a) + 1",
          mal:"var a int32 = 1\nvar b int = a",
          fase:"sem",
          error:"[Conversión] No existe conversión implícita del tipo 'int32' al tipo 'int'."}
      ]},
    {id:"String_types", titulo:"Tipo string", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Strings are immutable: once created, it is impossible to change the contents of a string.",
          nota:"s[i] se puede leer, pero no asignar.",
          mal:"func main() {\n\ts := \"hola\"\n\ts[0] = 'H'\n}",
          fase:"sem",
          error:"[Asignaciones] No se puede asignar a 's[…]'."}
      ]},
    {id:"Array_types", titulo:"Arreglos", fase:"sem", donde:["nucleo.py"],
      limite:"No se detectan los ciclos que pasan por len(T{}) o unsafe.Sizeof dentro de la longitud.",
      puntos:[
        {cita:"The length is part of the array's type; it must evaluate to a non-negative constant representable by a value of type int.",
          nota:"[3]int y [4]int son tipos distintos, y una variable no sirve de longitud.",
          bien:"const n = 3\nvar a [n * 2]int",
          mal:"var n = 3\nvar a [n]int",
          fase:"sem",
          error:"[Declaraciones de tipo] La longitud de un arreglo tiene que ser una constante entera, y 'n' no lo es."},
        {cita:"An array type T may not have an element of type T, or of a type containing T as a component, directly or indirectly, if those containing types are only array or struct types.",
          nota:"Un tipo así tendría tamaño infinito.",
          mal:"type T [10]T",
          fase:"sem",
          error:"[Declaraciones de tipo] El tipo 'T' se contiene a sí mismo: ocuparía memoria infinita."}
      ]},
    {id:"Slice_types", titulo:"Slices", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A slice is a descriptor for a contiguous segment of an underlying array and provides access to a numbered sequence of elements from that array.",
          nota:"Se modela con su tipo de elemento; la longitud no forma parte del tipo, por lo que no se comprueba al analizar.",
          bien:"var s []int = make([]int, 2, 10)",
          mal:"var s []int = [3]int{1, 2, 3}",
          fase:"sem",
          error:"[Asignación de tipo] No se puede asignar un valor de tipo '[3]int' a la variable 's' de tipo '[]int'."}
      ]},
    {id:"Struct_types", titulo:"Structs", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"Within a struct, non-blank field names must be unique.",
          nota:"Un campo embebido cuenta con el nombre de su tipo.",
          mal:"type T struct {\n\tx int\n\tx string\n}",
          fase:"sem",
          error:"[Declaraciones de tipo] El campo 'x' está repetido en el struct."},
        {cita:"An embedded field must be specified as a type name T or as a pointer to a non-interface type name *T, and T itself may not be a pointer type or type parameter.",
          nota:"Sus campos y métodos se promueven al struct que lo contiene.",
          bien:"type Base struct{ id int }\ntype Usuario struct{ Base }\nvar n = Usuario{}.id",
          mal:"type P *int\ntype T struct{ P }",
          fase:"sem",
          error:"[Declaraciones de tipo] Un campo embebido no puede ser de tipo 'P', que es un puntero."},
        {cita:"If S contains an embedded field T, the method sets of S and *S both include promoted methods with receiver T. The method set of *S also includes promoted methods with receiver *T.",
          nota:"Un método con receptor puntero no llega al conjunto de métodos de S por valor.",
          mal:"type A int\nfunc (*A) M() {}\ntype S struct{ A }\nvar _ interface{ M() } = S{}",
          fase:"sem",
          error:"[Interfaces] 'S' no implementa la interfaz 'interface{M()}': el método M tiene receptor puntero (*S): usa &valor."},
        {cita:"A struct type T may not contain a field of type T, or of a type containing T as a component, directly or indirectly, if those containing types are only array or struct types.",
          nota:"Con un puntero (*T) sí se puede.",
          bien:"type Nodo struct{ sig *Nodo }",
          mal:"type Nodo struct{ sig Nodo }",
          fase:"sem",
          error:"[Declaraciones de tipo] El tipo 'Nodo' se contiene a sí mismo: ocuparía memoria infinita."}
      ]},
    {id:"Pointer_types", titulo:"Punteros", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A pointer type denotes the set of all pointers to variables of a given type, called the base type of the pointer.",
          nota:"*int y *string son tipos distintos.",
          bien:"var x int\nvar p *int = &x",
          mal:"var x int\nvar p *string = &x",
          fase:"sem",
          error:"[Asignación de tipo] No se puede asignar un valor de tipo '*int' a la variable 'p' de tipo '*string'."}
      ]},
    {id:"Function_types", titulo:"Tipos función", fase:"syn", donde:["sintactico.py", "nucleo.py"],
      puntos:[
        {cita:"Within a list of parameters or results, the names (IdentifierList) must either all be present or all be absent.",
          nota:"Lo comprueba el sintáctico al cerrar la lista.",
          bien:"func f(a, b int, c string) {}",
          mal:"func f(a int, string) {}",
          fase:"syn",
          error:"Al parámetro 'string' le falta el tipo."},
        {cita:"The final incoming parameter in a function signature may have a type prefixed with ....",
          nota:"Solo el último: una función variádica no puede tener más parámetros después.",
          bien:"func f(a int, resto ...string) {}",
          mal:"func f(resto ...string, a int) {}",
          fase:"syn",
          error:"Solo el último parámetro puede ser variádico (...T)."}
      ]},
    {id:"Interface_types", titulo:"Interfaces", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"An interface type defines a type set. A variable of interface type can store a value of any type that is in the type set of the interface.",
          nota:"El conjunto de tipos se calcula con los métodos y las uniones de la interfaz.",
          bien:"var x interface{} = 1"}
      ]},
    {id:"Basic_interfaces", titulo:"Interfaces básicas", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"The name of each explicitly specified method must be unique and not blank.",
          nota:"Dos métodos con el mismo nombre son un error aunque su firma sea igual.",
          mal:"type I interface {\n\tM()\n\tM()\n}",
          fase:"sem",
          error:"[Declaraciones de tipo] El método 'M' está repetido en la interfaz."}
      ]},
    {id:"Embedded_interfaces", titulo:"Interfaces embebidas", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"When embedding interfaces, methods with the same names must have identical signatures.",
          nota:"Se comparan las firmas de todas las interfaces embebidas.",
          bien:"type A interface{ M() }\ntype B interface{ A; M() }",
          mal:"type A interface{ M() }\ntype B interface{ A; M() int }",
          fase:"sem",
          error:"[Declaraciones de tipo] El método 'M' llega dos veces a la interfaz con firmas distintas: func() int y func()."}
      ]},
    {id:"General_interfaces", titulo:"Interfaces generales", fase:"sem", donde:["nucleo.py"],
      limite:"No se avisa cuando una restricción tiene un conjunto de tipos vacío.",
      puntos:[
        {cita:"In a term of the form ~T, the underlying type of T must be itself, and T cannot be an interface.",
          nota:"~MiEntero no describe ningún tipo.",
          bien:"type Entero interface{ ~int | ~int64 }",
          mal:"type MiEntero int\ntype C interface{ ~MiEntero }",
          fase:"sem",
          error:"[Genéricos] En '~MiEntero' el tipo tiene que ser su propio subyacente."},
        {cita:"The type T in a term of the form T or ~T cannot be a type parameter, and the type sets of all non-interface terms must be pairwise disjoint",
          nota:"int | ~int repite int.",
          mal:"type C interface{ int | ~int }",
          fase:"sem",
          error:"[Genéricos] Los términos 'int' y '~int' de la unión se solapan."},
        {cita:"Interfaces that are not basic may only be used as type constraints, or as elements of other interfaces used as constraints.",
          nota:"No sirven como tipo de una variable, parámetro o campo.",
          mal:"type Entero interface{ ~int }\nvar x Entero",
          fase:"sem",
          error:"[Genéricos] 'Entero' solo puede usarse como restricción de un parámetro de tipo."},
        {cita:"An interface type T may not embed a type element that is, contains, or embeds T, directly or indirectly.",
          nota:"Se busca el ciclo al resolver las declaraciones.",
          mal:"type I interface{ I }",
          fase:"sem",
          error:"[Declaraciones de tipo] El tipo 'I' se contiene a sí mismo: ocuparía memoria infinita."}
      ]},
    {id:"Implementing_an_interface", titulo:"Implementar una interfaz", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A type T implements an interface I if",
          nota:"No hay palabra implements: basta con tener los métodos con la misma firma. El mensaje dice qué método falta o cuál difiere.",
          bien:"type T struct{}\nfunc (T) String() string { return \"\" }\nvar s interface{ String() string } = T{}",
          mal:"type T struct{}\nvar s interface{ String() string } = T{}",
          fase:"sem",
          error:"[Interfaces] 'T' no implementa la interfaz 'interface{String() string}': le falta el método String."}
      ]},
    {id:"Map_types", titulo:"Maps", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"The comparison operators == and != must be fully defined for operands of the key type; thus the key type must not be a function, map, or slice.",
          nota:"También se rechazan los structs y arreglos que contienen alguno de ellos, y un parámetro de tipo cuya restricción admita alguno que no se compara (any, por ejemplo).",
          bien:"var m map[string]int",
          mal:"var m map[[]int]string",
          fase:"sem",
          error:"[Declaraciones de tipo] La clave de un map tiene que ser comparable con ==, y '[]int' no lo es."}
      ]},
    {id:"Channel_types", titulo:"Canales", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"If a direction is given, the channel is directional, otherwise it is bidirectional.",
          nota:"La dirección es parte del tipo: por <-chan no se envía y por chan<- no se recibe.",
          bien:"func f(c chan int) { var r <-chan int = c; <-r }",
          mal:"func f(c <-chan int) { c <- 1 }",
          fase:"sem",
          error:"[Canales] No se puede enviar por 'c': es un canal solo para recibir (<-chan int)."},
        {cita:"The <- operator associates with the leftmost chan possible:",
          nota:"chan<- chan int es un canal de envío de canales, no un canal de recepción de canales.",
          bien:"func f(c chan<- chan int, d chan int) { c <- d }"}
      ]},
    {id:"Properties_of_types_and_values", titulo:"Propiedades de tipos y valores", fase:"sem", donde:["tipos.py"],
      puntos:[
        {nota:"El capítulo define las relaciones que usa todo el semántico: tipo subyacente, identidad, asignabilidad, representabilidad y conjunto de métodos."}
      ]},
    {id:"Representation_of_values", titulo:"Representación de los valores", fase:"ej", donde:[],
      puntos:[
        {cita:"Values of predeclared types (see below for the interfaces any and error), arrays, and structs are self-contained",
          nota:"Describe qué se copia al asignar. Es comportamiento en memoria: GoTutor no ejecuta el programa."}
      ]},
    {id:"Underlying_types", titulo:"Tipos subyacentes", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"Each type T has an underlying type: If T is one of the predeclared boolean, numeric, or string types, or a type literal, the corresponding underlying type is T itself.",
          nota:"Se sigue la cadena de declaraciones hasta un tipo literal o predeclarado; las operaciones dependen de él.",
          bien:"type Metros float64\nvar d = Metros(2) * 1.5"}
      ]},
    {id:"Type_identity", titulo:"Identidad de tipos", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A named type is always different from any other type. Otherwise, two types are identical if their underlying type literals are structurally equivalent",
          nota:"Los structs comparan nombres, tipos y etiquetas; las funciones, sus parámetros y resultados sin importar los nombres.",
          bien:"var f func(a int) = func(b int) {}",
          mal:"type A int\ntype B int\nvar a A\nvar b B = a",
          fase:"sem",
          error:"[Conversión] No existe conversión implícita del tipo 'A' al tipo 'B'."}
      ]},
    {id:"Assignability", titulo:"Asignabilidad", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"V and T have identical underlying types but are not type parameters and at least one of V or T is not a named type.",
          nota:"Un []int se asigna a type Lista []int sin conversión.",
          bien:"type Lista []int\nvar l Lista = []int{1}"},
        {cita:"x is the predeclared identifier nil and T is a pointer, function, slice, map, channel, or interface type, but not a type parameter.",
          nota:"nil no vale para números, textos, structs ni arreglos.",
          mal:"var s string = nil",
          fase:"sem",
          error:"[Asignación de tipo] No se puede asignar un valor de tipo 'nil' a la variable 's' de tipo 'string'."}
      ]},
    {id:"Representability", titulo:"Representabilidad", fase:"sem", donde:["constantes.py"],
      puntos:[
        {cita:"A constant x is representable by a value of type T, where T is not a type parameter, if one of the following conditions applies:",
          nota:"Un entero debe caber en el rango del tipo; un flotante se redondea a la precisión de float32 o float64, y solo falla si desborda.",
          bien:"var f float32 = 0.1\nvar i int = 5.0",
          mal:"var u uint = -1",
          fase:"sem",
          error:"[Representación de constantes] La constante -1 no cabe en el tipo 'uint' (desborda)."}
      ]},
    {id:"Method_sets", titulo:"Conjuntos de métodos", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"The method set of a pointer to a defined type T (where T is neither a pointer nor an interface) is the set of all methods declared with receiver *T or T.",
          nota:"El conjunto de T por valor solo incluye los de receptor T.",
          bien:"type T int\nfunc (*T) M() {}\nvar i interface{ M() } = new(T)",
          mal:"type T int\nfunc (*T) M() {}\nvar i interface{ M() } = T(0)",
          fase:"sem",
          error:"[Interfaces] 'T' no implementa la interfaz 'interface{M()}': el método M tiene receptor puntero (*T): usa &valor."}
      ]}
  ]},
  {titulo:"Bloques, declaraciones y ámbito", secciones:[
    {id:"Blocks", titulo:"Bloques", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"Each \"if\", \"for\", and \"switch\" statement is considered to be in its own implicit block.",
          nota:"Cada bloque, explícito o implícito, abre un ámbito en la tabla de símbolos.",
          mal:"func main() {\n\tif x := 1; x > 0 {\n\t}\n\t_ = x\n}",
          fase:"sem",
          error:"[Identificadores] El identificador 'x' no ha sido declarado en este ámbito."}
      ]},
    {id:"Declarations_and_scope", titulo:"Declaraciones y ámbito", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"Every identifier in a program must be declared. No identifier may be declared twice in the same block, and no identifier may be declared in both the file and package block.",
          nota:"En un bloque interno sí se puede volver a usar el nombre: oculta al de afuera.",
          bien:"var x = 1\nfunc main() { x := \"otra\"; _ = x }",
          mal:"var x = 1\nvar x = 2",
          fase:"sem",
          error:"[Redeclaración] 'x' ya está declarado en este bloque en la línea 3."},
        {cita:"The scope of a constant or variable identifier declared inside a function begins at the end of the ConstSpec or VarSpec (ShortVarDecl for short variable declarations) and ends at the end of the innermost containing block.",
          nota:"Dentro de una función, el nombre no existe antes de su declaración.",
          mal:"func main() {\n\t_ = y\n\ty := 1\n\t_ = y\n}",
          fase:"sem",
          error:"[Identificadores] El identificador 'y' no ha sido declarado en este ámbito."}
      ]},
    {id:"Label_scopes", titulo:"Ámbito de las etiquetas", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"It is illegal to define a label that is never used. In contrast to other identifiers, labels are not block scoped and do not conflict with identifiers that are not labels.",
          nota:"Las etiquetas van en una tabla aparte, una por función.",
          mal:"func main() {\nL:\n\tfor {\n\t}\n}",
          fase:"sem",
          error:"[Etiquetas] La etiqueta 'L' se define pero no se usa."}
      ]},
    {id:"Blank_identifier", titulo:"Identificador vacío", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"It serves as an anonymous placeholder instead of a regular (non-blank) identifier and has special meaning in declarations, as an operand, and in assignment statements.",
          nota:"Descarta valores; no se declara en la tabla de símbolos ni se puede leer.",
          bien:"var _, x = 1, 2",
          mal:"var x = _",
          fase:"sem",
          error:"[Identificador vacío] El identificador vacío '_' no es un valor: no se puede leer."}
      ]},
    {id:"Predeclared_identifiers", titulo:"Identificadores predeclarados", fase:"sem", donde:["universo.py"],
      puntos:[
        {cita:"The following identifiers are implicitly declared in the universe block [Go 1.18] [Go 1.21]:",
          nota:"Son nombres comunes, no palabras clave: se pueden volver a declarar.",
          bien:"func main() { len := 3; _ = len + 1 }"}
      ]},
    {id:"Exported_identifiers", titulo:"Identificadores exportados", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"the first character of the identifier's name is a Unicode uppercase letter (Unicode character category Lu); and",
          nota:"Desde otro paquete solo se accede a los nombres que empiezan con mayúscula.",
          mal:"import \"strings\"\nvar x = strings.toUpper(\"a\")",
          fase:"sem",
          error:"[Paquetes] 'toUpper' no está exportado por el paquete 'strings' (empieza con minúscula)."}
      ]},
    {id:"Uniqueness_of_identifiers", titulo:"Unicidad de identificadores", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"Two identifiers are different if they are spelled differently, or if they appear in different packages and are not exported.",
          nota:"total y Total son nombres distintos.",
          bien:"var total, Total = 1, 2"}
      ]},
    {id:"Constant_declarations", titulo:"Declaraciones de constantes", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"The number of identifiers must be equal to the number of expressions, and the nth identifier on the left is bound to the value of the nth expression on the right.",
          nota:"Y cada expresión tiene que ser constante.",
          bien:"const a, b = 1, \"dos\"",
          mal:"const a, b = 1",
          fase:"sem",
          error:"[Constantes] Se declaran 2 constantes con 1 valores: faltan valores."},
        {cita:"Within a parenthesized const declaration list the expression list may be omitted from any but the first ConstSpec.",
          nota:"La lista omitida repite la expresión y el tipo anteriores.",
          mal:"const (\n\ta\n\tb = 1\n)",
          fase:"syn",
          error:"La constante 'a' no tiene valor: una constante se declara con '='."}
      ]},
    {id:"Iota", titulo:"Iota", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"Its value is the index of the respective ConstSpec in that constant declaration, starting at zero.",
          nota:"Fuera de una declaración const, iota no está definido.",
          bien:"const (\n\tKB = 1 << (10 * (iota + 1))\n\tMB\n)",
          mal:"var x = iota",
          fase:"sem",
          error:"[Constantes] 'iota' solo existe dentro de una declaración const."}
      ]},
    {id:"Type_declarations", titulo:"Declaraciones de tipos", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"Type declarations come in two forms: alias declarations and type definitions.",
          nota:"Se distinguen por el signo =.",
          bien:"type A = int\ntype B int\nvar x int = A(1)"}
      ]},
    {id:"Alias_declarations", titulo:"Alias", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"Within the scope of the identifier, it serves as an alias for the given type.",
          nota:"El alias y el tipo original son el mismo tipo.",
          bien:"type Texto = string\nvar s string = Texto(\"a\")"},
        {cita:"In an alias declaration the given type cannot be a type parameter declared in the same declaration.",
          nota:"Un alias genérico debe envolver al parámetro en otro tipo.",
          bien:"type Lista[P any] = []P",
          mal:"type A[P any] = P",
          fase:"sem",
          error:"[Declaraciones de tipo] El alias 'A' no puede ser su propio parámetro de tipo ('P')."}
      ]},
    {id:"Type_definitions", titulo:"Definiciones de tipo", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"The new type is called a defined type. It is different from any other type, including the type it is created from.",
          nota:"Hace falta una conversión explícita para pasar de uno a otro.",
          bien:"type Celsius float64\nvar c = Celsius(float64(20))",
          mal:"type Celsius float64\nvar f float64 = Celsius(20)",
          fase:"sem",
          error:"[Conversión] No existe conversión implícita del tipo 'Celsius' al tipo 'float64'."},
        {cita:"Generic types must be instantiated when they are used.",
          nota:"No existe el valor de un tipo Lista sin su argumento.",
          bien:"type Lista[T any] []T\nvar l Lista[int]",
          mal:"type Lista[T any] []T\nvar l Lista",
          fase:"sem",
          error:"[Genéricos] El tipo genérico 'Lista' necesita sus argumentos de tipo."}
      ]},
    {id:"Type_parameter_declarations", titulo:"Parámetros de tipo", fase:"sem", donde:["sintactico.py", "nucleo.py"],
      puntos:[
        {cita:"The type parameter list looks like an ordinary function parameter list except that the type parameter names must all be present and the list is enclosed in square brackets rather than parentheses [Go 1.18, Go 1.27].",
          nota:"Los nombres tampoco se pueden repetir.",
          bien:"func f[K comparable, V any](m map[K]V) {}",
          mal:"func f[T, T any](a T) {}",
          fase:"sem",
          error:"[Redeclaración] 'T' ya está declarado en este bloque en la línea 3."},
        {cita:"In these rare cases, the type parameter list is indistinguishable from an expression and the type declaration is parsed as an array type declaration. To resolve the ambiguity, embed the constraint in an interface or use a trailing comma:",
          nota:"type T[P *C] … se lee como un arreglo; con la coma final son parámetros de tipo.",
          bien:"type C int\ntype T[P *C,] struct{}"}
      ]},
    {id:"Type_constraints", titulo:"Restricciones de tipo", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"A type constraint is an interface that defines the set of permissible type arguments for the respective type parameter and controls the operations supported by values of that type parameter [Go 1.18].",
          nota:"Dentro de la función solo se permite lo que admiten todos los tipos de la restricción.",
          bien:"func suma[T ~int | ~float64](a, b T) T { return a + b }",
          mal:"func suma[T any](a, b T) T { return a + b }",
          fase:"sem",
          error:"[Operaciones permitidas] Operación '+' inválida entre operandos de tipo 'T' y 'T'."},
        {cita:"The comparable interface and interfaces that (directly or indirectly) embed comparable may only be used as type constraints.",
          nota:"No hay variables de tipo comparable.",
          mal:"var x comparable",
          fase:"sem",
          error:"[Genéricos] 'comparable' solo puede usarse como restricción de un parámetro de tipo."}
      ]},
    {id:"Satisfying_a_type_constraint", titulo:"Satisfacer una restricción", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A type argument T satisfies a type constraint C if T is an element of the type set defined by C; in other words, if T implements C.",
          nota:"Se comprueba en cada instanciación, explícita o inferida.",
          bien:"func f[T ~int | ~string](x T) {}\nfunc main() { f(\"a\") }",
          mal:"func f[T ~int | ~string](x T) {}\nfunc main() { f(1.5) }",
          fase:"sem",
          error:"[Genéricos] 'float64' no cumple la restricción '~int | ~string' del parámetro T de 'f': float64 no está en ~int | ~string."},
        {cita:"As an exception, a strictly comparable type constraint may also be satisfied by a comparable (not necessarily strictly comparable) type argument [Go 1.20].",
          nota:"Por eso any satisface comparable.",
          bien:"func f[T comparable]() {}\nfunc main() { f[any]() }"}
      ]},
    {id:"Variable_declarations", titulo:"Declaraciones de variables", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"If a list of expressions is given, the variables are initialized with the expressions following the rules for assignment statements.",
          nota:"Se comparan las cantidades y, si hay tipo, cada valor debe ser asignable.",
          bien:"var a, b float64 = 1, 2",
          mal:"var a, b int = 1",
          fase:"sem",
          error:"[Asignaciones] Se declaran 2 nombres pero '1' da 1 valor(es)."},
        {cita:"The predeclared identifier nil cannot be used to initialize a variable with no explicit type.",
          nota:"nil no tiene un tipo por defecto.",
          mal:"var x = nil",
          fase:"sem",
          error:"[Asignación de tipo] No se puede deducir el tipo de 'x' a partir de nil."},
        {cita:"Implementation restriction: A compiler may make it illegal to declare a variable inside a function body if the variable is never used.",
          nota:"GoTutor la aplica, como el compilador oficial. Asignarle un valor no cuenta como usarla.",
          mal:"func main() {\n\tx := 1\n\tx = 2\n}",
          fase:"sem",
          error:"[Declaraciones sin usar] La variable 'x' se declara pero nunca se usa."}
      ]},
    {id:"Short_variable_declarations", titulo:"Declaraciones cortas", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"at least one of the non-blank variables is new.",
          nota:"Las demás se reasignan con su tipo original.",
          bien:"func main() {\n\ta, b := 1, 2\n\tb, c := 3, 4\n\t_, _, _ = a, b, c\n}",
          mal:"func main() {\n\ta := 1\n\ta := 2\n\t_ = a\n}",
          fase:"sem",
          error:"[Declaración corta] No hay variables nuevas a la izquierda de ':=': todas ya existen en este bloque."},
        {cita:"Short variable declarations may appear only inside functions.",
          nota:"Fuera de una función, el sintáctico espera var.",
          mal:"x := 1",
          fase:"syn",
          error:"Fuera de una función solo puede haber declaraciones, y aquí empieza una instrucción con 'x'."}
      ]},
    {id:"Function_declarations", titulo:"Declaraciones de funciones", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"If the function's signature declares result parameters, the function body's statement list must end in a terminating statement.",
          nota:"Un if sin else, por ejemplo, no garantiza que se llegue a un return.",
          mal:"func f(x int) int {\n\tif x > 0 {\n\t\treturn 1\n\t}\n}",
          fase:"sem",
          error:"[Sentencias terminantes] A la función 'f' le falta un return al final: devuelve int y puede terminar sin devolver nada."},
        {cita:"A function declaration without type parameters may omit the body. Such a declaration provides the signature for a function implemented outside Go, such as an assembly routine.",
          nota:"GoTutor la acepta, como dice la especificación; go build además exige encontrar esa implementación. Una función genérica siempre necesita cuerpo.",
          mal:"func f[T any](x T) T",
          fase:"sem",
          error:"[Llamadas a funciones] A la función 'f' le falta el cuerpo."}
      ]},
    {id:"Method_declarations", titulo:"Declaraciones de métodos", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"That parameter section must declare a single non-variadic parameter, the receiver. Its type must be a defined type T or a pointer to a defined type T",
          nota:"El tipo base tiene que estar definido en el mismo paquete y no ser puntero ni interfaz.",
          bien:"type P struct{ x int }\nfunc (p *P) Mover(d int) { p.x += d }",
          mal:"func (n int) Doble() int { return n * 2 }",
          fase:"sem",
          error:"[Métodos] No se pueden declarar métodos en 'int': el receptor tiene que ser un tipo definido en este paquete."},
        {cita:"If the base type is a struct type, the non-blank method and field names must be distinct.",
          nota:"Un campo y un método no pueden compartir nombre.",
          mal:"type T struct{ x int }\nfunc (T) x() {}",
          fase:"sem",
          error:"[Métodos] El tipo 'T' tiene un campo y un método llamados 'x'."},
        {cita:"If the method declaration specifies type parameters (possibly in addition to type parameters declared by the receiver specification), the method name denotes a generic method [Go 1.27].",
          nota:"Un método puede tener parámetros de tipo propios.",
          bien:"type Caja[T any] struct{ v T }\nfunc (c Caja[T]) Con[U any](u U) (T, U) { return c.v, u }\nfunc main() { _, _ = Caja[int]{}.Con(\"a\") }"}
      ]}
  ]},
  {titulo:"Expresiones", secciones:[
    {id:"Expressions", titulo:"Expresiones", fase:"syn", donde:["sintactico.py", "expresiones.py"],
      puntos:[
        {cita:"An expression specifies the computation of a value by applying operators and functions to operands.",
          nota:"El sintáctico arma el árbol y el semántico calcula, de abajo hacia arriba, el tipo y el modo (constante, variable, valor) de cada nodo."}
      ]},
    {id:"Operands", titulo:"Operandos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"The blank identifier may appear as an operand only on the left-hand side of an assignment statement.",
          nota:"Leer _ no tiene sentido: no guarda nada.",
          mal:"func main() {\n\t_ = _\n}",
          fase:"sem",
          error:"[Identificador vacío] El identificador vacío '_' no es un valor: no se puede leer."}
      ]},
    {id:"Qualified_identifiers", titulo:"Identificadores calificados", fase:"sem", donde:["expresiones.py", "paquetes.py"],
      limite:"De un paquete sin resumen (o de terceros) no se comprueban los nombres.",
      puntos:[
        {cita:"A qualified identifier accesses an identifier in a different package, which must be imported. The identifier must be exported and declared in the package block of that package.",
          nota:"GoTutor trae un resumen de los paquetes más usados de la biblioteca estándar, así que también revisa tipos y argumentos de sus funciones.",
          bien:"import \"math\"\nvar r = math.Sqrt(2)",
          mal:"import \"math\"\nvar r = math.RaizCuadrada(2)",
          fase:"sem",
          error:"[Paquetes] El paquete 'math' no tiene 'RaizCuadrada'."}
      ]},
    {id:"Composite_literals", titulo:"Literales compuestos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"It is an error to specify multiple elements with the same field selector or constant key value.",
          nota:"Vale para campos, índices y claves constantes de un map.",
          mal:"var m = map[string]int{\"a\": 1, \"a\": 2}",
          fase:"sem",
          error:"[Literales compuestos] La clave \"a\" aparece dos veces en el literal del map."},
        {cita:"For struct literals without keys, the element list must contain an element for each struct field in the order in which the fields are declared.",
          nota:"Con claves se pueden omitir campos; sin claves van todos.",
          bien:"type P struct{ x, y int }\nvar p = P{y: 2}",
          mal:"type P struct{ x, y int }\nvar p = P{1}",
          fase:"sem",
          error:"[Literales compuestos] El literal de 'P' tiene 1 valor(es) para 2 campo(s)."},
        {cita:"Each key must be a valid field selector [Go 1.27] for a (possibly promoted) field of the struct; the key selects that field.",
          nota:"Desde Go 1.27 la clave puede nombrar un campo promovido de un struct embebido.",
          bien:"type Base struct{ id int }\ntype Usuario struct{ Base; nombre string }\nvar u = Usuario{id: 7, nombre: \"Ana\"}"},
        {cita:"A parsing ambiguity arises when a composite literal using the TypeName form of the LiteralType appears as an operand between the keyword and the opening brace of the block of an \"if\", \"for\", or \"switch\" statement",
          nota:"La gramática tiene una variante de expresión sin literales con llaves para esas cabeceras. Con paréntesis se acepta.",
          bien:"type P struct{ x int }\nfunc main() { if (P{1}) == (P{1}) { } }",
          mal:"type P struct{ x int }\nfunc main() { if P{1} == P{1} { } }",
          fase:"syn",
          error:"Esta expresión sola no hace nada: su valor no se guarda ni se usa."}
      ]},
    {id:"Function_literals", titulo:"Funciones anónimas", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Function literals are closures: they may refer to variables declared in a surrounding function.",
          nota:"El cuerpo se revisa en un ámbito hijo del de la función que lo contiene.",
          bien:"func main() {\n\tn := 0\n\tsumar := func() { n++ }\n\tsumar()\n}"},
        {cita:"Function literals cannot declare type parameters.",
          nota:"La gramática no admite corchetes después de func.",
          mal:"var f = func[T any](x T) {}",
          fase:"syn",
          error:"Token inesperado: '['."}
      ]},
    {id:"Primary_expressions", titulo:"Expresiones primarias", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"Primary expressions are the operands for unary and binary expressions.",
          nota:"Selectores, índices, slices, aserciones y llamadas se encadenan de izquierda a derecha.",
          bien:"type T struct{ f []func(int) int }\nfunc g(t T) int { return t.f[0](1) }"}
      ]},
    {id:"Selectors", titulo:"Selectores", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"For a value x of type T or *T where T is not a pointer or interface type, x.f denotes the field or method at the shallowest depth in T where there is such an f. If there is not exactly one f with shallowest depth, the selector expression is illegal.",
          nota:"Se busca nivel por nivel en los campos embebidos; dos f a la misma profundidad son ambiguos.",
          bien:"type A struct{ x int }\ntype B struct{ A; y int }\nvar v = B{}.x",
          mal:"type A struct{ x int }\ntype B struct{ x int }\ntype C struct { A; B }\nvar v = C{}.x",
          fase:"sem",
          error:"[Selectores] 'x' es ambiguo en 'C': hay más de un campo o método con ese nombre en los tipos embebidos."}
      ]},
    {id:"Method_expressions", titulo:"Expresiones de método", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"If M is in the method set of type T, T.M is a function that is callable as a regular function with the same arguments as M prefixed by an additional argument that is the receiver of the method.",
          nota:"Un método con receptor puntero se escribe (*T).M.",
          bien:"type T int\nfunc (t T) Mas(n int) int { return int(t) + n }\nvar f func(T, int) int = T.Mas",
          mal:"type T int\nfunc (t *T) Inc() {}\nvar f = T.Inc",
          fase:"sem",
          error:"[Métodos] El método 'Inc' tiene receptor puntero: escribe (*T).Inc."}
      ]},
    {id:"Method_values", titulo:"Valores de método", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"If the expression x has static type T and M is in the method set of type T, x.M is called a method value.",
          nota:"El valor es una función sin el receptor en su firma.",
          bien:"type T int\nfunc (t T) Mas(n int) int { return int(t) + n }\nvar f func(int) int = T(1).Mas"}
      ]},
    {id:"Index_expressions", titulo:"Indexación", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"the index x must be an untyped constant, or its type must be an integer or a type parameter whose type set contains only integer types",
          nota:"Un 1.0 sin tipo vale; un float64, no.",
          mal:"func f(s []int, i float64) int { return s[i] }",
          fase:"sem",
          error:"[Índices] El índice tiene que ser un entero, y es de tipo 'float64'."},
        {cita:"a constant index must be in range",
          nota:"En arreglos y textos constantes se conoce la longitud; en un slice, el índice fuera de rango se descubre al ejecutar.",
          mal:"var a [3]int\nvar x = a[3]",
          fase:"sem",
          error:"[Índices] El índice 3 está fuera de rango: la longitud es 3."}
      ]},
    {id:"Slice_expressions", titulo:"Expresiones de slice", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"A constant index must be non-negative and representable by a value of type int",
          nota:"Con índices constantes también se exige que estén en orden.",
          bien:"var s = \"hola\"[1:3]",
          mal:"var s = \"hola\"[3:1]",
          fase:"sem",
          error:"[Índices] Los índices del rebanado están invertidos: tiene que cumplirse lo <= hi <= max."},
        {cita:"For an array, pointer to array, or slice a (but not a string), the primary expression",
          nota:"La forma completa a[i:j:k] no existe para textos.",
          mal:"func f(s string) string { return s[0:1:2] }",
          fase:"sem",
          error:"[Índices] Un string no admite el rebanado de 3 índices (s[a:b:c])."}
      ]},
    {id:"Type_assertions", titulo:"Aserciones de tipo", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"In this case, T must implement the (interface) type of x; otherwise the type assertion is invalid since it is not possible for x to store a value of type T.",
          nota:"Y x tiene que ser de tipo interfaz.",
          bien:"var x any = 1\nvar n, ok = x.(int)",
          mal:"var x = 1\nvar n = x.(int)",
          fase:"sem",
          error:"[Interfaces] 'x' no es una interfaz (es 'int'): la aserción de tipo solo se aplica a interfaces."}
      ]},
    {id:"Calls", titulo:"Llamadas", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Except for one special case, arguments must be single-valued expressions assignable to the parameter types of F and are evaluated before the function is called.",
          nota:"Se comprueban la cantidad y el tipo de cada argumento.",
          mal:"func f(a int, b string) {}\nfunc main() { f(1) }",
          fase:"sem",
          error:"[Llamadas a funciones] La función 'f' espera 2 argumento(s) (int, string), pero recibió 1."},
        {cita:"As a special case, if the return values of a function or method g are equal in number and individually assignable to the parameters of another function or method f, then the call f(g(parameters_of_g)) will invoke f after passing the return values of g to the parameters of f in order.",
          nota:"g() tiene que ser el único argumento.",
          bien:"func g() (int, string) { return 1, \"\" }\nfunc f(a int, b string) {}\nfunc main() { f(g()) }"}
      ]},
    {id:"Passing_arguments_to_..._parameters", titulo:"Argumentos variádicos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"If the final argument is assignable to a slice type []T and is followed by ..., it is passed unchanged as the value for a ...T parameter.",
          nota:"No se puede mezclar un slice con valores sueltos para el mismo parámetro.",
          bien:"func f(xs ...int) {}\nfunc main() { f(); f(1, 2); f([]int{3}...) }",
          mal:"func f(xs ...int) {}\nfunc main() { f([]int{3}) }",
          fase:"sem",
          error:"[Llamadas a funciones] El argumento 1 de 'f' es de tipo '[]int', pero el parámetro espera 'int'."}
      ]},
    {id:"Instantiations", titulo:"Instanciación", fase:"sem", donde:["genericos.py"],
      limite:"No se detectan los ciclos infinitos de instanciación (f[T] que llama a f[*T]).",
      puntos:[
        {cita:"After substitution, each type argument must satisfy the constraint (instantiated, if necessary) of the corresponding type parameter. Otherwise instantiation fails.",
          nota:"También se cuenta cuántos argumentos de tipo se dieron.",
          bien:"func Id[T any](x T) T { return x }\nvar f = Id[int]",
          mal:"func Suma[T ~int](a, b T) T { return a + b }\nvar f = Suma[string]",
          fase:"sem",
          error:"[Genéricos] 'string' no cumple la restricción '~int' del parámetro T de 'Suma': string no está en ~int."}
      ]},
    {id:"Type_inference", titulo:"Inferencia de tipos", fase:"sem", donde:["genericos.py"],
      limite:"Falta la inferencia cruzada entre varias funciones genéricas que se pasan como argumentos de una misma llamada.",
      puntos:[
        {cita:"Type inference succeeds if it can infer the missing type arguments and instantiation succeeds with the inferred type arguments. Otherwise, type inference fails and the program is invalid.",
          nota:"Primero se usan los argumentos con tipo y las restricciones, y después los tipos por defecto de las constantes.",
          bien:"func Map[T, U any](s []T, f func(T) U) []U { return nil }\nvar xs []string = Map([]int{1}, func(n int) string { return \"\" })",
          mal:"func Nuevo[T any]() T { var x T; return x }\nfunc main() { Nuevo() }",
          fase:"sem",
          error:"[Genéricos] No se puede inferir T en la llamada a 'Nuevo'."}
      ]},
    {id:"Type_unification", titulo:"Unificación de tipos", fase:"sem", donde:["genericos.py"],
      puntos:[
        {cita:"Unification uses a combination of exact and loose unification depending on whether two types have to be identical, assignment-compatible, or only structurally equal.",
          nota:"_unificar recorre los dos tipos a la vez y llena un mapa de parámetro a tipo.",
          bien:"type Lista []int\nfunc Primero[S ~[]E, E any](s S) E { return s[0] }\nvar n int = Primero(Lista{1})",
          mal:"func Par[T any](a, b T) {}\nfunc main() { Par(1, \"a\") }",
          fase:"sem",
          error:"[Llamadas a funciones] El argumento 2 de 'Par' es de tipo 'string', pero el parámetro espera 'int'."}
      ]},
    {id:"Operators", titulo:"Operadores", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"For other binary operators, the operand types must be identical unless the operation involves shifts or untyped constants.",
          nota:"No hay conversiones implícitas entre variables numéricas.",
          mal:"func f(a int, b float64) float64 { return a + b }",
          fase:"sem",
          error:"[Conversión] No existe conversión implícita entre 'int' y 'float64': la operación '+' mezcla un operando de tipo 'int' con uno de tipo 'float64'."}
      ]},
    {id:"Operator_precedence", titulo:"Precedencia de operadores", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"There are five precedence levels for binary operators. Multiplication operators bind strongest, followed by addition operators, comparison operators, && (logical AND), and finally || (logical OR)",
          nota:"Es la tabla precedence de PLY; los unarios van por encima de todos.",
          bien:"var ok = 1 + 2*3 == 7 && !false || false"}
      ]},
    {id:"Arithmetic_operators", titulo:"Operadores aritméticos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"The four standard arithmetic operators (+, -, *, /) apply to integer, floating-point, and complex types; + also applies to strings. The bitwise logical and shift operators apply to integers only.",
          nota:"Tampoco % vale para flotantes.",
          mal:"func f(a, b float64) float64 { return a % b }",
          fase:"sem",
          error:"[Operaciones permitidas] Operación '%' inválida entre operandos de tipo 'float64' y 'float64'."}
      ]},
    {id:"Integer_operators", titulo:"Operadores enteros", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"If the divisor is a constant, it must not be zero.",
          nota:"Si el divisor es una variable, el error aparece al ejecutar.",
          mal:"func f(x int) int { return x / 0 }",
          fase:"sem",
          error:"[Operaciones permitidas] División entre cero: 'x / 0'."}
      ]},
    {id:"Integer_overflow", titulo:"Desbordamiento de enteros", fase:"ej", donde:[],
      puntos:[
        {cita:"Overflow does not cause a run-time panic.",
          nota:"Entre variables, el resultado da la vuelta al ejecutar y no es un error. Entre constantes sí lo es, y GoTutor lo reporta.",
          bien:"func f(x uint8) uint8 { return x + 255 }",
          mal:"const x int8 = 127 + 1",
          fase:"sem",
          error:"[Representación de constantes] La constante 128 no cabe en el tipo 'int8' (desborda)."}
      ]},
    {id:"Floating_point_operators", titulo:"Operadores de punto flotante", fase:"ej", donde:[],
      puntos:[
        {cita:"An implementation may combine multiple floating-point operations into a single fused operation, possibly across statements, and produce a result that differs from the value obtained by executing and rounding the instructions individually.",
          nota:"Describe el resultado numérico al ejecutar. GoTutor solo comprueba que los operandos sean válidos."}
      ]},
    {id:"String_concatenation", titulo:"Concatenación de textos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Strings can be concatenated using the + operator or the += assignment operator:",
          nota:"Los dos lados tienen que ser texto; un número se convierte antes, por ejemplo con strconv.Itoa.",
          bien:"var s = \"a\" + \"b\"",
          mal:"var s = \"edad: \" + 20",
          fase:"sem",
          error:"[Operaciones permitidas] Operación '+' inválida entre operandos de tipo 'string' y 'int' (tipos incompatibles)."}
      ]},
    {id:"Comparison_operators", titulo:"Operadores de comparación", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"In any comparison, the first operand must be assignable to the type of the second operand, or vice versa.",
          nota:"El resultado es un booleano sin tipo.",
          mal:"var ok = 1 == \"1\"",
          fase:"sem",
          error:"[Operaciones permitidas] Comparación '==' inválida entre 'int' y 'string'."},
        {cita:"Slice, map, and function types are not comparable. However, as a special case, a slice, map, or function value may be compared to the predeclared identifier nil.",
          nota:"Un struct con un campo de esos tipos tampoco se compara.",
          bien:"func f(s []int) bool { return s == nil }",
          mal:"func f(a, b []int) bool { return a == b }",
          fase:"sem",
          error:"[Operaciones permitidas] Los valores de tipo '[]int' no se comparan con '=='; solo se pueden comparar contra nil."}
      ]},
    {id:"Logical_operators", titulo:"Operadores lógicos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Logical operators apply to boolean values and yield a result of the same type as the operands.",
          nota:"Un entero no hace de condición, como en C.",
          mal:"func f(n int) bool { return n && true }",
          fase:"sem",
          error:"[Operaciones permitidas] Operación lógica '&&' inválida entre 'int' y 'bool'."}
      ]},
    {id:"Address_operators", titulo:"Operadores de dirección", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"The operand must be addressable, that is, either a variable, pointer indirection, or slice indexing operation; or a field selector of an addressable struct operand; or an array indexing operation of an addressable array.",
          nota:"También vale & delante de un literal compuesto.",
          bien:"type P struct{ x int }\nvar p = &P{1}",
          mal:"var p = &1",
          fase:"sem",
          error:"[Operaciones permitidas] No se puede tomar la dirección de '1' con '&'."},
        {cita:"For an operand x of pointer type *T, the pointer indirection *x denotes the variable of type T pointed to by x.",
          nota:"Solo se desreferencian punteros.",
          mal:"func f(x int) int { return *x }",
          fase:"sem",
          error:"[Operaciones permitidas] '*' solo se aplica a punteros, y 'x' es de tipo 'int'."}
      ]},
    {id:"Receive_operator", titulo:"Operador de recepción", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"The channel direction must permit receive operations, and the type of the receive operation is the element type of the channel.",
          nota:"Con dos variables, la segunda dice si el valor se envió de verdad (true) o es el valor cero de un canal cerrado y vacío (false).",
          bien:"func f(c <-chan int) (int, bool) { v, ok := <-c; return v, ok }",
          mal:"func f(c chan<- int) int { return <-c }",
          fase:"sem",
          error:"[Canales] No se puede recibir de 'c': es un canal solo para enviar (chan<- int)."}
      ]},
    {id:"Conversions", titulo:"Conversiones", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"A constant value x can be converted to type T if x is representable by a value of T.",
          nota:"int(2.0) es válido. int(2.5) no compila porque la constante no es entera; una variable float64 sí se convierte y pierde los decimales al ejecutar.",
          bien:"var n = int(2.0)",
          mal:"var n = int(2.5)",
          fase:"sem",
          error:"[Conversión] La constante 2.5 no es entera: no se convierte a 'int' sin perder los decimales."},
        {cita:"A non-constant value x can be converted to type T in any of these cases:",
          nota:"Se recorren los casos de la lista: asignable, mismo tipo subyacente, números entre sí, complejos entre sí, textos, y slice a arreglo.",
          bien:"type Edad int\nfunc f(e Edad) float64 { return float64(e) }",
          mal:"func f(b bool) int { return int(b) }",
          fase:"sem",
          error:"[Conversión] No se puede convertir un valor de tipo 'bool' al tipo 'int'."}
      ]},
    {id:"Conversions_to_and_from_a_string_type", titulo:"Conversiones con string", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {de:"Conversions",
          cita:"x is a string and T is a slice of bytes or runes.",
          nota:"Y al revés. Un número no se convierte a su texto con string(n).",
          bien:"var b, r, s = []byte(\"hola\"), []rune(\"año\"), string([]byte{104})",
          mal:"func f(x float64) string { return string(x) }",
          fase:"sem",
          error:"[Conversión] No se puede convertir un valor de tipo 'float64' al tipo 'string'."}
      ]},
    {id:"Conversions_from_slice_to_array_or_array_pointer", titulo:"De slice a arreglo", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Converting a slice to an array yields an array containing the elements of the underlying array of the slice.",
          nota:"Los elementos deben ser del mismo tipo. Si el slice es más corto que el arreglo, el error aparece al ejecutar.",
          bien:"func f(s []byte) [4]byte { return [4]byte(s) }",
          mal:"func f(s []byte) [4]int { return [4]int(s) }",
          fase:"sem",
          error:"[Conversión] No se puede convertir un valor de tipo '[]byte' al tipo '[4]int'."}
      ]},
    {id:"Constant_expressions", titulo:"Expresiones constantes", fase:"sem", donde:["constantes.py"],
      puntos:[
        {cita:"The divisor of a constant division or remainder operation must not be zero:",
          nota:"Se evalúan al analizar, así que el error se ve antes de ejecutar.",
          mal:"const x = 3.14 / 0.0",
          fase:"sem",
          error:"[Operaciones permitidas] División entre cero: '3.14 / 0.0'."},
        {cita:"The values of typed constants must always be accurately representable by values of the constant type.",
          nota:"uint(-1) o Duracion(1) << 70 se rechazan.",
          bien:"const Huge = 1 << 100\nconst Four int8 = Huge >> 98",
          mal:"const x = int8(100) * 2",
          fase:"sem",
          error:"[Representación de constantes] La constante 200 no cabe en el tipo 'int8' (desborda)."}
      ]},
    {id:"Order_of_evaluation", titulo:"Orden de evaluación", fase:"ej", donde:[],
      puntos:[
        {cita:"all function calls, method calls, receive operations, and binary logical operations are evaluated in lexical left-to-right order.",
          nota:"Es comportamiento al ejecutar. Lo que sí se analiza es la dependencia entre variables globales (Inicialización de paquetes)."}
      ]}
  ]},
  {titulo:"Sentencias", secciones:[
    {id:"Statements", titulo:"Sentencias", fase:"syn", donde:["sintactico.py", "sentencias.py"],
      puntos:[
        {cita:"Statements control execution.",
          nota:"Cada tipo de sentencia tiene su producción en la gramática y su función en el semántico."}
      ]},
    {id:"Terminating_statements", titulo:"Sentencias terminantes", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"A \"for\" statement in which:",
          nota:"Un for sin condición, sin range y sin un break que salga de él es terminante: no necesita un return después.",
          bien:"func f() int {\n\tfor {\n\t}\n}",
          mal:"func f() int {\n\tfor {\n\t\tbreak\n\t}\n}",
          fase:"sem",
          error:"[Sentencias terminantes] A la función 'f' le falta un return al final: devuelve int y puede terminar sin devolver nada."}
      ]},
    {id:"Empty_statements", titulo:"Sentencia vacía", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"The empty statement does nothing.",
          nota:"Un ';' de más dentro de un bloque es válido.",
          bien:"func main() { ;; }"}
      ]},
    {id:"Labeled_statements", titulo:"Etiquetas", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"A labeled statement may be the target of a goto, break or continue statement.",
          nota:"No puede haber dos etiquetas iguales en la misma función.",
          mal:"func main() {\nL:\nL:\n\tgoto L\n}",
          fase:"sem",
          error:"[Etiquetas] La etiqueta 'L' ya está definida en la línea 4."}
      ]},
    {id:"Expression_statements", titulo:"Sentencias de expresión", fase:"sem", donde:["sintactico.py", "sentencias.py"],
      puntos:[
        {cita:"With the exception of specific built-in functions, function and method calls and receive operations can appear in statement context. Such statements may be parenthesized.",
          nota:"Una suma o una comparación sueltas no hacen nada.",
          mal:"func main() {\n\t1 + 2\n}",
          fase:"syn",
          error:"Esta expresión sola no hace nada: su valor no se guarda ni se usa."},
        {cita:"The following built-in functions are not permitted in statement context:",
          nota:"append, cap, complex, imag, len, make, max, min, new, real y varias de unsafe: su resultado se tiene que usar.",
          mal:"func f(s []int) { append(s, 1) }",
          fase:"sem",
          error:"[Funciones integradas] El resultado de append(…) no se usa: llamarla sola no tiene efecto."}
      ]},
    {id:"Send_statements", titulo:"Envío a un canal", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"The channel expression must be of channel type, the channel direction must permit send operations, and the type of the value to be sent must be assignable to the channel's element type.",
          nota:"Son tres comprobaciones, con un mensaje cada una.",
          bien:"func f(c chan int) { c <- 1 }",
          mal:"func f(c chan int) { c <- \"uno\" }",
          fase:"sem",
          error:"[Canales] Se envía un valor de tipo 'string' por un canal de 'int'."}
      ]},
    {id:"IncDec_statements", titulo:"Incremento y decremento", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"As with an assignment, the operand must be addressable or a map index expression.",
          nota:"Son sentencias, no expresiones: y = x++ es un error sintáctico.",
          bien:"func f(m map[string]int) { m[\"a\"]++ }",
          mal:"func main() {\n\tx := 1\n\ty := x++\n}",
          fase:"syn",
          error:"Token inesperado: '++'."}
      ]},
    {id:"Assignment_statements", titulo:"Asignaciones", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"Each left-hand side operand must be addressable, a map index expression, or (for = assignments only) the blank identifier.",
          nota:"Una constante, el resultado de una función o un campo dentro de un map no son destinos.",
          mal:"const n = 1\nfunc main() { n = 2 }",
          fase:"sem",
          error:"[Constantes] No se puede cambiar el valor de la constante 'n'."},
        {cita:"In assignments, each value must be assignable to the type of the operand to which it is assigned",
          nota:"El mensaje dice los dos tipos.",
          mal:"func f(x int) { x = \"dos\" }",
          fase:"sem",
          error:"[Asignación de tipo] No se puede asignar un valor de tipo 'string' a la variable 'x' de tipo 'int'."},
        {cita:"In assignment operations, both the left- and right-hand expression lists must contain exactly one single-valued expression, and the left-hand expression must not be the blank identifier.",
          nota:"La gramática solo admite una expresión a cada lado de +=.",
          mal:"func f(a, b int) { a, b += 1, 2 }",
          fase:"syn",
          error:"La asignación '+=' admite un solo valor a cada lado."}
      ]},
    {id:"If_statements", titulo:"If", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"\"If\" statements specify the conditional execution of two branches according to the value of a boolean expression.",
          nota:"La condición tiene que ser bool.",
          bien:"func f(m map[string]int) { if v, ok := m[\"a\"]; ok { _ = v } }",
          mal:"func f(x int) { if x { } }",
          fase:"sem",
          error:"[Estructuras de control] La condición de la estructura 'if' debe ser de tipo 'bool', pero se recibió 'int'."}
      ]},
    {id:"Switch_statements", titulo:"Switch", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"There are two forms: expression switches and type switches.",
          nota:"Se distinguen en la gramática por la guarda x.(type). Solo puede haber un default.",
          mal:"func f(x int) {\n\tswitch x {\n\tdefault:\n\tdefault:\n\t}\n}",
          fase:"sem",
          error:"[Estructuras de control] El switch tiene más de un 'default'."}
      ]},
    {id:"Expression_switches", titulo:"Switch de expresión", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"For each (possibly converted) case expression x and the value t of the switch expression, x == t must be a valid comparison.",
          nota:"Sin expresión, cada case tiene que ser booleano.",
          bien:"func f(x int) { switch { case x > 0: case x < 0: } }",
          mal:"func f(x int) { switch x { case \"a\": } }",
          fase:"sem",
          error:"[Operaciones permitidas] El valor del 'case' es de tipo 'string', pero la expresión del 'switch' es 'int'."},
        {cita:"Implementation restriction: A compiler may disallow multiple case expressions evaluating to the same constant.",
          nota:"GoTutor la aplica, como el compilador oficial.",
          mal:"func f(x int) { switch x { case 1: case 2, 1: } }",
          fase:"sem",
          error:"[Estructuras de control] El valor 1 aparece en dos case del switch (el otro en la línea 3)."}
      ]},
    {id:"Type_switches", titulo:"Switch de tipos", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"In clauses with a case listing exactly one type, the variable has that type; otherwise, the variable has the type of the expression in the TypeSwitchGuard.",
          nota:"La variable se declara en cada cláusula con el tipo que le toca.",
          bien:"func f(x any) int { switch v := x.(type) { case int: return v + 1; default: return 0 } }",
          mal:"func f(x any) int { switch v := x.(type) { case int, string: return v }; return 0 }",
          fase:"sem",
          error:"[Retorno de funciones] Tipo de retorno inválido en la función 'f'; se esperaba 'int' pero se retornó 'any'."},
        {cita:"The \"fallthrough\" statement is not permitted in a type switch.",
          nota:"Pasar al siguiente case dejaría la variable con un tipo equivocado.",
          mal:"func f(x any) { switch x.(type) { case int: fallthrough; case string: } }",
          fase:"sem",
          error:"[Estructuras de control] 'fallthrough' no se permite en un switch de tipos."}
      ]},
    {id:"For_statements", titulo:"For", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"There are three forms: The iteration may be controlled by a single condition, a \"for\" clause, or a \"range\" clause.",
          nota:"Las tres están en la gramática; las llaves del cuerpo son obligatorias.",
          mal:"func main() { for i := 0; i < 3; i++ }",
          fase:"syn",
          error:"Token inesperado: '}'."}
      ]},
    {id:"For_condition", titulo:"For con condición", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"If the condition is absent, it is equivalent to the boolean value true.",
          nota:"Si está, tiene que ser booleana.",
          bien:"func f(n int) { for n > 0 { n-- } }",
          mal:"func f(n int) { for n { n-- } }",
          fase:"sem",
          error:"[Estructuras de control] La condición de la estructura 'for' debe ser de tipo 'bool', pero se recibió 'int'."}
      ]},
    {id:"For_clause", titulo:"For con cláusula", fase:"syn", donde:["sintactico.py", "sentencias.py"],
      puntos:[
        {cita:"The init statement may be a short variable declaration, but the post statement must not.",
          nota:"La variable de la primera parte vive solo dentro del for.",
          bien:"func main() { for i := 0; i < 3; i++ { } }",
          mal:"func main() { for i := 0; i < 3; j := 1 { } }",
          fase:"syn",
          error:"El paso de un for no puede declarar variables con ':='."}
      ]},
    {id:"For_range", titulo:"For con range", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"The expression on the right in the \"range\" clause is called the range expression, which may be an array, pointer to an array, slice, string, map, channel permitting receive operations, an integer, or a function with specific signature (see below).",
          nota:"De esa expresión salen el tipo y la cantidad de variables.",
          bien:"func f(m map[string]int) { for k, v := range m { _, _ = k, v } }\nfunc g() { for i := range 10 { _ = i } }",
          mal:"func f(x float64) { for range x { } }",
          fase:"sem",
          error:"[Estructuras de control] No se puede recorrer con range un valor de tipo 'float64'."}
      ]},
    {id:"Go_statements", titulo:"Sentencia go", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"The expression must be a function or method call; it cannot be parenthesized.",
          nota:"go f, sin paréntesis de llamada, es un error común.",
          bien:"func f() {}\nfunc main() { go f() }",
          mal:"func f() {}\nfunc main() { go f }",
          fase:"syn",
          error:"Después de 'go' va una llamada a función."}
      ]},
    {id:"Select_statements", titulo:"Select", fase:"syn", donde:["sintactico.py", "sentencias.py"],
      puntos:[
        {cita:"The RecvExpr must be a (possibly parenthesized) receive operation. There can be at most one default case and it may appear anywhere in the list of cases.",
          nota:"Cada case es un envío o una recepción.",
          bien:"func f(a, b chan int) { select { case v := <-a: _ = v; case b <- 1: default: } }",
          mal:"func f(a chan int) { select { case a: } }",
          fase:"syn",
          error:"Cada 'case' de un select envía (ch <- v) o recibe (<-ch) por un canal."}
      ]},
    {id:"Return_statements", titulo:"Return", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"In a function without a result type, a \"return\" statement must not specify any result values.",
          nota:"El sintáctico lo admite; el semántico conoce la firma de la función.",
          mal:"func f() { return 1 }",
          fase:"sem",
          error:"[Retorno de funciones] La función 'f' no tiene tipo de retorno; el return no debe llevar valores."},
        {cita:"Each expression must be single-valued and assignable to the corresponding element of the function's result type.",
          nota:"Se comparan la cantidad y los tipos.",
          mal:"func f() (int, string) { return 1 }",
          fase:"sem",
          error:"[Retorno de funciones] Tipo de retorno inválido en la función 'f'; se esperaba '(int, string)' pero se retornó 'int'."},
        {cita:"The expression list may be empty if the function's result type specifies names for its result parameters.",
          nota:"Es el return desnudo; se rechaza si otra variable oculta al resultado.",
          bien:"func f() (n int, err error) { n = 1; return }"}
      ]},
    {id:"Break_statements", titulo:"Break", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"If there is a label, it must be that of an enclosing \"for\", \"switch\", or \"select\" statement, and that is the one whose execution terminates.",
          nota:"Sin etiqueta, tiene que estar dentro de una de esas sentencias.",
          mal:"func main() { break }",
          fase:"sem",
          error:"[Estructuras de control] 'break' fuera de un for, switch o select."}
      ]},
    {id:"Continue_statements", titulo:"Continue", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"The \"for\" loop must be within the same function.",
          nota:"Un switch no basta, ni un for de la función que contiene a una función anónima.",
          bien:"func main() { for { switch { default: continue } } }",
          mal:"func main() { for { func() { continue }() } }",
          fase:"sem",
          error:"[Estructuras de control] 'continue' fuera de un for."}
      ]},
    {id:"Goto_statements", titulo:"Goto", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"Executing the \"goto\" statement must not cause any variables to come into scope that were not already in scope at the point of the goto.",
          nota:"Tampoco se puede saltar hacia dentro de un bloque.",
          mal:"func main() {\n\tgoto L\n\tv := 3\n\t_ = v\nL:\n}",
          fase:"sem",
          error:"[Etiquetas] 'goto L' salta por encima de la declaración de 'v'."}
      ]},
    {id:"Fallthrough_statements", titulo:"Fallthrough", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"It may be used only as the final non-empty statement in such a clause.",
          nota:"Y no en el último case.",
          bien:"func f(x int) { switch x { case 1: fallthrough; case 2: } }",
          mal:"func f(x int) { switch x { case 1: fallthrough } }",
          fase:"sem",
          error:"[Estructuras de control] 'fallthrough' no puede ir en el último case del switch."}
      ]},
    {id:"Defer_statements", titulo:"Defer", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"Calls of built-in functions are restricted as for expression statements.",
          nota:"defer len(s) descarta un resultado que solo sirve si se usa.",
          bien:"func f(c chan int) { defer close(c) }",
          mal:"func f(s []int) { defer len(s) }",
          fase:"sem",
          error:"[Funciones integradas] 'defer len(…)' descarta el resultado de len."}
      ]}
  ]},
  {titulo:"Funciones integradas", secciones:[
    {id:"Built-in_functions", titulo:"Funciones integradas", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"The built-in functions do not have standard Go types, so they can only appear in call expressions; they cannot be used as function values.",
          nota:"Cada una tiene su propia comprobación de argumentos.",
          mal:"var f = len",
          fase:"sem",
          error:"[Funciones integradas] La función integrada 'len' tiene que llamarse."}
      ]},
    {id:"Appending_and_copying_slices", titulo:"append y copy", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"As a special case, append also accepts a slice whose type is assignable to type []byte with a second argument of string type followed by ....",
          nota:"Los valores que se agregan tienen que ser asignables al tipo del elemento.",
          bien:"func f(b []byte) []byte { return append(b, \"hola\"...) }",
          mal:"func f(s []int) []int { return append(s, \"a\") }",
          fase:"sem",
          error:"[Llamadas a funciones] El argumento 2 de 'append' es de tipo 'string', pero el parámetro espera 'int'."}
      ]},
    {id:"Clear", titulo:"clear", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"The built-in function clear takes an argument of map, slice, or type parameter type, and deletes or zeroes out all elements [Go 1.21].",
          nota:"Un arreglo no vale; hay que pasar un slice de él.",
          bien:"func f(m map[string]int) { clear(m) }",
          mal:"func f(s string) { clear(s) }",
          fase:"sem",
          error:"[Funciones integradas] clear se aplica a maps y slices, no a 'string'."}
      ]},
    {id:"Close", titulo:"close", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"It is an error if ch is a receive-only channel.",
          nota:"Depende de la dirección del tipo: se cierra un chan T o un chan<- T.",
          bien:"func f(c chan<- int) { close(c) }",
          mal:"func f(c <-chan int) { close(c) }",
          fase:"sem",
          error:"[Canales] No se puede cerrar 'c': es un canal solo para recibir."}
      ]},
    {id:"Complex_numbers", titulo:"Números complejos", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"For complex, the two arguments must be of the same floating-point type and the return type is the complex type with the corresponding floating-point constituents",
          nota:"Con constantes, el resultado también es constante.",
          bien:"const c = complex(1, 2)\nconst r = real(c)",
          mal:"func f(a float32, b float64) complex128 { return complex(a, b) }",
          fase:"sem",
          error:"[Funciones integradas] complex recibe dos flotantes del mismo tipo, y recibe 'float32' y 'float64'."}
      ]},
    {id:"Deletion_of_map_elements", titulo:"delete", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"The value k must be assignable to the key type of m.",
          nota:"Se llama con el map y la clave.",
          bien:"func f(m map[string]int) { delete(m, \"a\") }",
          mal:"func f(m map[string]int) { delete(m, 1) }",
          fase:"sem",
          error:"[Llamadas a funciones] El argumento 2 de 'delete' es de tipo 'int', pero el parámetro espera 'string'."}
      ]},
    {id:"Length_and_capacity", titulo:"len y cap", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"The expression len(s) is constant if s is a string constant.",
          nota:"También len de un arreglo, si la expresión no llama funciones ni recibe de un canal.",
          bien:"const n = len(\"hola\")\nvar a [n]int",
          mal:"func f(m map[string]int) int { return cap(m) }",
          fase:"sem",
          error:"[Funciones integradas] cap no se aplica a un valor de tipo 'map[string]int'."}
      ]},
    {id:"Making_slices_maps_and_channels", titulo:"make", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"If both n and m are provided and are constant, then n must be no larger than m.",
          nota:"Un slice exige al menos la longitud.",
          bien:"var s, m, c = make([]int, 2, 5), make(map[string]int), make(chan int, 1)",
          mal:"var s = make([]int, 5, 2)",
          fase:"sem",
          error:"[Funciones integradas] En make la longitud (5) no puede ser mayor que la capacidad (2)."}
      ]},
    {id:"Min_and_max", titulo:"min y max", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"There must be at least one argument [Go 1.21].",
          nota:"Con constantes, el resultado es constante; los tipos se combinan como en una suma.",
          bien:"const m = max(1, 2.5, 'a')",
          mal:"var m = min(1, \"a\")",
          fase:"sem",
          error:"[Funciones integradas] min recibe valores del mismo tipo, y mezcla 'int' con 'string'."}
      ]},
    {id:"Allocation", titulo:"new", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"It accepts a single argument, which may be either a type or an expression.",
          nota:"new(123) crea un *int que apunta a 123.",
          bien:"var p, q *int = new(int), new(123)",
          mal:"var p = new(nil)",
          fase:"sem",
          error:"[Funciones integradas] new(nil) no tiene sentido: nil no tiene tipo."}
      ]},
    {id:"Handling_panics", titulo:"panic y recover", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"Two built-in functions, panic and recover, assist in reporting and handling run-time panics and program-defined error conditions.",
          nota:"Se revisan los argumentos, y panic cuenta como sentencia terminante. Capturar el error ocurre al ejecutar.",
          bien:"func f() int { defer func() { _ = recover() }(); panic(\"no\") }",
          mal:"func main() { panic() }",
          fase:"sem",
          error:"[Funciones integradas] 'panic' recibe 1 argumento(s), y se le pasaron 0."}
      ]},
    {id:"Bootstrapping", titulo:"print y println", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"Current implementations provide several built-in functions useful during bootstrapping.",
          nota:"Se aceptan, pero no devuelven valor. Para mostrar datos conviene fmt.Println.",
          bien:"func main() { println(\"hola\", 1) }",
          mal:"var x = println(\"hola\")",
          fase:"sem",
          error:"[Asignación de tipo] 'println(…)' no devuelve ningún valor para 'x'."}
      ]}
  ]},
  {titulo:"Paquetes", secciones:[
    {id:"Packages", titulo:"Paquetes", fase:"sem", donde:["paquetes.py"],
      limite:"Un paquete repartido en varios archivos no se analiza como conjunto: los nombres de los otros archivos salen como no declarados.",
      puntos:[
        {cita:"Go programs are constructed by linking together packages.",
          nota:"GoTutor analiza un archivo por vez."}
      ]},
    {id:"Source_file_organization", titulo:"Organización del archivo", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"Each source file consists of a package clause defining the package to which it belongs, followed by a possibly empty set of import declarations that declare packages whose contents it wishes to use, followed by a possibly empty set of declarations of functions, types, variables, and constants.",
          nota:"El orden está fijado en la regla inicial de la gramática.",
          mal:"var x = 1\nimport \"fmt\"",
          fase:"syn",
          error:"Token inesperado: 'import'."}
      ]},
    {id:"Package_clause", titulo:"Cláusula package", fase:"syn", donde:["sintactico.py", "declaraciones.py"],
      puntos:[
        {cita:"The PackageName must not be the blank identifier.",
          nota:"Tampoco puede faltar: es lo primero del archivo.",
          mal:"package _",
          completo:true,
          fase:"sem",
          error:"[Identificador vacío] El nombre del paquete no puede ser '_'."}
      ]},
    {id:"Import_declarations", titulo:"Imports", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"It is illegal for a package to import itself, directly or indirectly, or to directly import a package without referring to any of its exported identifiers.",
          nota:"Con _ se importa solo por sus efectos y no hace falta usarlo.",
          bien:"import _ \"embed\"",
          mal:"import \"fmt\"",
          fase:"sem",
          error:"[Declaraciones sin usar] El paquete 'fmt' se importa pero no se usa."},
        {cita:"The PackageName is used in qualified identifiers to access exported identifiers of the package within the importing source file.",
          nota:"Se admiten el alias y el punto.",
          bien:"import f \"fmt\"\nimport . \"strings\"\nfunc main() { f.Println(ToUpper(\"a\")) }"}
      ]},
    {id:"An_example_package", titulo:"Un paquete de ejemplo", fase:"sem", donde:[],
      puntos:[
        {cita:"Here is a complete Go package that implements a concurrent prime sieve.",
          nota:"La criba de primos de la especificación pasa las tres fases; las pruebas la leen del documento oficial."}
      ]}
  ]},
  {titulo:"Inicialización y ejecución", secciones:[
    {id:"Program_initialization_and_execution", titulo:"Inicialización y ejecución", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {nota:"El capítulo mezcla reglas que se comprueban al analizar (ciclos, main, init) con comportamiento al ejecutar."}
      ]},
    {id:"The_zero_value", titulo:"Valor cero", fase:"ej", donde:[],
      puntos:[
        {cita:"Each element of such a variable or value is set to the zero value for its type: false for booleans, 0 for numeric types, \"\" for strings, and nil for pointers, functions, interfaces, slices, channels, and maps.",
          nota:"Ocurre al ejecutar. Para el análisis significa que una variable declarada sin valor ya se puede leer.",
          bien:"var n int\nvar m = n + 1"}
      ]},
    {id:"Package_initialization", titulo:"Inicialización de paquetes", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"If any variables are still uninitialized when this process ends, those variables are part of one or more initialization cycles, and the program is not valid.",
          nota:"Se siguen las referencias entre variables, también a través de funciones y métodos.",
          bien:"var a = b + 1\nvar b = 2",
          mal:"var x = f()\nfunc f() int { return x }",
          fase:"sem",
          error:"[Inicialización] Ciclo de inicialización: el valor de 'x' depende de sí mismo (x → f → x)."},
        {cita:"the init identifier can be used only to declare init functions, yet the identifier itself is not declared.",
          nota:"Puede haber varias init, pero no se pueden llamar.",
          mal:"func init() {}\nfunc main() { init() }",
          fase:"sem",
          error:"[Identificadores] El identificador 'init' no ha sido declarado en este ámbito."}
      ]},
    {id:"Program_initialization", titulo:"Inicialización del programa", fase:"ej", donde:[],
      puntos:[
        {cita:"If a package has imports, the imported packages are initialized before initializing the package itself.",
          nota:"Es el orden al ejecutar entre paquetes."}
      ]},
    {id:"Program_execution", titulo:"Ejecución del programa", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"The main package must have package name main and declare a function main that takes no arguments and returns no value.",
          nota:"Es la primera comprobación que suele fallar en un programa nuevo.",
          mal:"func main() int { return 0 }",
          fase:"sem",
          error:"[Funciones main e init] func main no recibe parámetros ni devuelve resultados."}
      ]},
    {id:"Errors", titulo:"Errores", fase:"sem", donde:["universo.py"],
      puntos:[
        {cita:"It is the conventional interface for representing an error condition, with the nil value representing no error.",
          nota:"error está en el ámbito universo como interfaz con el método Error() string.",
          bien:"type MiError struct{}\nfunc (MiError) Error() string { return \"falló\" }\nvar err error = MiError{}",
          mal:"type MiError struct{}\nvar err error = MiError{}",
          fase:"sem",
          error:"[Interfaces] 'MiError' no implementa la interfaz 'error': le falta el método Error."}
      ]},
    {id:"Run_time_panics", titulo:"Pánicos en ejecución", fase:"ej", donde:[],
      puntos:[
        {cita:"Execution errors such as attempting to index an array out of bounds trigger a run-time panic",
          nota:"Dependen de los valores al ejecutar. GoTutor solo adelanta los que involucran constantes, como dividir para 0."}
      ]}
  ]},
  {titulo:"Consideraciones del sistema", secciones:[
    {id:"System_considerations", titulo:"Consideraciones del sistema", fase:"sem", donde:["paquetes.py"],
      puntos:[
        {nota:"Agrupa el paquete unsafe y los tamaños garantizados."}
      ]},
    {id:"Package_unsafe", titulo:"Paquete unsafe", fase:"sem", donde:["paquetes.py"],
      limite:"No se calcula el tamaño de los tipos: un Sizeof usado como longitud de arreglo se acepta sin conocer su valor.",
      puntos:[
        {cita:"The functions Alignof and Sizeof take an expression x of any type and return the alignment or size, respectively, of a hypothetical variable v as if v were declared via var v = x.",
          nota:"Se revisan las llamadas y sus tipos.",
          bien:"import \"unsafe\"\nvar n uintptr = unsafe.Sizeof(int64(0))"}
      ]},
    {id:"Size_and_alignment_guarantees", titulo:"Tamaño y alineación", fase:"ej", donde:[],
      puntos:[
        {cita:"For the numeric types, the following sizes are guaranteed:",
          nota:"Es la disposición en memoria. Del tamaño solo se usa el rango de cada tipo, para saber qué constantes caben."}
      ]}
  ]}
];

/** Sección con el identificador oficial `id` (el ancla de go.dev/ref/spec). */
export const buscarSeccion = id => CAPITULOS.flatMap(c => c.secciones).find(s => s.id === id);
