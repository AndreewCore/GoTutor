/**
 * Contenido de la vista Documentación: cada sección de la especificación de Go,
 * con citas textuales y lo que GoTutor comprueba de ella.
 *
 * - `cita`: texto literal en inglés; `de` indica otra sección si no es la propia.
 * - `bien`: programa que Go acepta (ver `programa`).
 * - `caso`: id en el catálogo de un programa que Go rechaza (ver catalogo.js).
 * - `fase` de la sección: "lex", "syn", "sem" o "ej" (solo ocurre al ejecutar).
 * - `limite`: lo que GoTutor todavía no comprueba.
 *
 * backend/tests/test_especificacion.py y test_catalogo.py comparan todo esto con el documento
 * oficial, con el analizador y con go build.
 */

export const ESPEC = {
  url:'https://go.dev/ref/spec',
  version:'go1.27',
  fecha:'26 de mayo de 2026'
};

/** Programa completo del ejemplo `bien` de un punto: agrega package y func main si no los trae. */
export function programa({bien}) {
  return `package main\n\n${bien}${/^func main\(/m.test(bien) ? '' : '\n\nfunc main() {}'}\n`;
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
          caso:"characters-1"}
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
          caso:"comments-1"},
        {cita:"A general comment containing no newlines acts like a space. Any other comment acts like a newline.",
          nota:"Un comentario de varias líneas puede provocar la inserción de un ';', igual que un salto de línea.",
          caso:"comments-2"}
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
          caso:"semicolons-1"},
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
          caso:"identifiers-1"}
      ]},
    {id:"Keywords", titulo:"Palabras clave", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"The following keywords are reserved and may not be used as identifiers.",
          nota:"Las 25 palabras clave tienen su propio token, y la gramática no las admite donde va un nombre.",
          caso:"keywords-1"}
      ]},
    {id:"Operators_and_punctuation", titulo:"Operadores y puntuación", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"The following character sequences represent operators (including assignment operators) and punctuation [Go 1.18]:",
          nota:"Están los 48 símbolos, incluido ~ de las restricciones. Cualquier otro carácter suelto (?, #, $, @) es un error léxico.",
          caso:"operators-and-punctuation-1"}
      ]},
    {id:"Integer_literals", titulo:"Literales enteros", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"An optional prefix sets a non-decimal base: 0b or 0B for binary, 0, 0o, or 0O for octal, and 0x or 0X for hexadecimal [Go 1.13].",
          nota:"Se comprueba que cada dígito pertenezca a la base.",
          bien:"const a, b, c, d = 0b101, 017, 0o17, 0xBadFace",
          caso:"integer-literals-1"},
        {cita:"For readability, an underscore character _ may appear after a base prefix or between successive digits",
          nota:"No puede ir al final, ni aparecer dos veces seguidas.",
          bien:"const n = 1_000_000",
          caso:"integer-literals-2"}
      ]},
    {id:"Floating-point_literals", titulo:"Literales de punto flotante", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"A decimal floating-point literal consists of an integer part (decimal digits), a decimal point, a fractional part (decimal digits), and an exponent part (e or E followed by an optional sign and decimal digits).",
          nota:"Se admiten .5, 1. y 1e9; al exponente no le pueden faltar los dígitos.",
          bien:"const a, b, c = .25, 72.40, 1.e+0",
          caso:"floating-point-literals-1"},
        {cita:"A hexadecimal floating-point literal consists of a 0x or 0X prefix, an integer part (hexadecimal digits), a radix point, a fractional part (hexadecimal digits), and an exponent part (p or P followed by an optional sign and decimal digits).",
          nota:"En hexadecimal el exponente p es obligatorio.",
          bien:"const a = 0x1p-2",
          caso:"floating-point-literals-2"}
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
          caso:"rune-literals-1"},
        {cita:"An unrecognized character following a backslash in a rune literal is illegal.",
          nota:"También se revisan los valores: '\\400' pasa de 255 y '\\uDFFF' es medio par sustituto.",
          caso:"rune-literals-2"}
      ]},
    {id:"String_literals", titulo:"Literales de texto", fase:"lex", donde:["lexico.py"],
      puntos:[
        {cita:"Raw string literals are character sequences between back quotes, as in `foo`.",
          nota:"Pueden ocupar varias líneas y no interpretan escapes.",
          bien:"const s = `línea 1\nlínea \\n 2`"},
        {cita:"Interpreted string literals are character sequences between double quotes, as in \"bar\". Within the quotes, any character may appear except newline and unescaped double quote.",
          nota:"Un salto de línea antes de la comilla de cierre deja el texto sin cerrar.",
          bien:"const s = \"\\u65e5本\\U00008a9e\"",
          caso:"string-literals-1"}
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
          caso:"constants-1"},
        {cita:"Implementation restriction: Although numeric constants have arbitrary precision in the language, a compiler may implement them using an internal representation with limited precision.",
          nota:"GoTutor usa 512 bits para enteros, como el compilador oficial.",
          caso:"constants-2"}
      ]},
    {id:"Variables", titulo:"Variables", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"A variable is a storage location for holding a value. The set of permissible values is determined by the variable's type.",
          nota:"Cada variable entra en la tabla de símbolos con su tipo estático; de él dependen las comprobaciones de asignación.",
          caso:"variables-1"}
      ]}
  ]},
  {titulo:"Tipos", secciones:[
    {id:"Types", titulo:"Tipos", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A type determines a set of values together with operations and methods specific to those values.",
          nota:"Los tipos son objetos propios (Basico, Arreglo, Struct, Firma…) y no textos, para comparar su estructura.",
          caso:"types-1"}
      ]},
    {id:"Boolean_types", titulo:"Tipo booleano", fase:"sem", donde:["universo.py"],
      puntos:[
        {cita:"A boolean type represents the set of Boolean truth values denoted by the predeclared constants true and false. The predeclared boolean type is bool; it is a named type.",
          nota:"No hay conversión entre números y bool.",
          bien:"var ok bool = true",
          caso:"boolean-types-1"}
      ]},
    {id:"Numeric_types", titulo:"Tipos numéricos", fase:"sem", donde:["universo.py"],
      puntos:[
        {cita:"Explicit conversions are required when different numeric types are mixed in an expression or assignment.",
          nota:"int e int32 son tipos distintos aunque midan lo mismo; solo byte/uint8 y rune/int32 son alias.",
          bien:"var a int32 = 1\nvar b = int(a) + 1",
          caso:"numeric-types-1"}
      ]},
    {id:"String_types", titulo:"Tipo string", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Strings are immutable: once created, it is impossible to change the contents of a string.",
          nota:"s[i] se puede leer, pero no asignar.",
          caso:"string-types-1"}
      ]},
    {id:"Array_types", titulo:"Arreglos", fase:"sem", donde:["nucleo.py"],
      limite:"No se detectan los ciclos que pasan por len(T{}) o unsafe.Sizeof dentro de la longitud.",
      puntos:[
        {cita:"The length is part of the array's type; it must evaluate to a non-negative constant representable by a value of type int.",
          nota:"[3]int y [4]int son tipos distintos, y una variable no sirve de longitud.",
          bien:"const n = 3\nvar a [n * 2]int",
          caso:"array-types-1"},
        {cita:"An array type T may not have an element of type T, or of a type containing T as a component, directly or indirectly, if those containing types are only array or struct types.",
          nota:"Un tipo así tendría tamaño infinito.",
          caso:"array-types-2"}
      ]},
    {id:"Slice_types", titulo:"Slices", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A slice is a descriptor for a contiguous segment of an underlying array and provides access to a numbered sequence of elements from that array.",
          nota:"Se modela con su tipo de elemento; la longitud no forma parte del tipo, por lo que no se comprueba al analizar.",
          bien:"var s []int = make([]int, 2, 10)",
          caso:"slice-types-1"}
      ]},
    {id:"Struct_types", titulo:"Structs", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"Within a struct, non-blank field names must be unique.",
          nota:"Un campo embebido cuenta con el nombre de su tipo.",
          caso:"struct-types-1"},
        {cita:"An embedded field must be specified as a type name T or as a pointer to a non-interface type name *T, and T itself may not be a pointer type or type parameter.",
          nota:"Sus campos y métodos se promueven al struct que lo contiene.",
          bien:"type Base struct{ id int }\ntype Usuario struct{ Base }\nvar n = Usuario{}.id",
          caso:"struct-types-2"},
        {cita:"If S contains an embedded field T, the method sets of S and *S both include promoted methods with receiver T. The method set of *S also includes promoted methods with receiver *T.",
          nota:"Un método con receptor puntero no llega al conjunto de métodos de S por valor.",
          caso:"struct-types-3"},
        {cita:"A struct type T may not contain a field of type T, or of a type containing T as a component, directly or indirectly, if those containing types are only array or struct types.",
          nota:"Con un puntero (*T) sí se puede.",
          bien:"type Nodo struct{ sig *Nodo }",
          caso:"struct-types-4"}
      ]},
    {id:"Pointer_types", titulo:"Punteros", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A pointer type denotes the set of all pointers to variables of a given type, called the base type of the pointer.",
          nota:"*int y *string son tipos distintos.",
          bien:"var x int\nvar p *int = &x",
          caso:"pointer-types-1"}
      ]},
    {id:"Function_types", titulo:"Tipos función", fase:"syn", donde:["sintactico.py", "nucleo.py"],
      puntos:[
        {cita:"Within a list of parameters or results, the names (IdentifierList) must either all be present or all be absent.",
          nota:"Lo comprueba el sintáctico al cerrar la lista.",
          bien:"func f(a, b int, c string) {}",
          caso:"function-types-1"},
        {cita:"The final incoming parameter in a function signature may have a type prefixed with ....",
          nota:"Solo el último: una función variádica no puede tener más parámetros después.",
          bien:"func f(a int, resto ...string) {}",
          caso:"function-types-2"}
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
          caso:"basic-interfaces-1"}
      ]},
    {id:"Embedded_interfaces", titulo:"Interfaces embebidas", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"When embedding interfaces, methods with the same names must have identical signatures.",
          nota:"Se comparan las firmas de todas las interfaces embebidas.",
          bien:"type A interface{ M() }\ntype B interface{ A; M() }",
          caso:"embedded-interfaces-1"}
      ]},
    {id:"General_interfaces", titulo:"Interfaces generales", fase:"sem", donde:["nucleo.py"],
      limite:"No se avisa cuando una restricción tiene un conjunto de tipos vacío.",
      puntos:[
        {cita:"In a term of the form ~T, the underlying type of T must be itself, and T cannot be an interface.",
          nota:"~MiEntero no describe ningún tipo.",
          bien:"type Entero interface{ ~int | ~int64 }",
          caso:"general-interfaces-1"},
        {cita:"The type T in a term of the form T or ~T cannot be a type parameter, and the type sets of all non-interface terms must be pairwise disjoint",
          nota:"int | ~int repite int.",
          caso:"general-interfaces-2"},
        {cita:"Interfaces that are not basic may only be used as type constraints, or as elements of other interfaces used as constraints.",
          nota:"No sirven como tipo de una variable, parámetro o campo.",
          caso:"general-interfaces-3"},
        {cita:"An interface type T may not embed a type element that is, contains, or embeds T, directly or indirectly.",
          nota:"Se busca el ciclo al resolver las declaraciones.",
          caso:"general-interfaces-4"}
      ]},
    {id:"Implementing_an_interface", titulo:"Implementar una interfaz", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A type T implements an interface I if",
          nota:"No hay palabra implements: basta con tener los métodos con la misma firma. El mensaje dice qué método falta o cuál difiere.",
          bien:"type T struct{}\nfunc (T) String() string { return \"\" }\nvar s interface{ String() string } = T{}",
          caso:"implementing-an-interface-1"}
      ]},
    {id:"Map_types", titulo:"Maps", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"The comparison operators == and != must be fully defined for operands of the key type; thus the key type must not be a function, map, or slice.",
          nota:"También se rechazan los structs y arreglos que contienen alguno de ellos, y un parámetro de tipo cuya restricción admita alguno que no se compara (any, por ejemplo).",
          bien:"var m map[string]int",
          caso:"map-types-1"}
      ]},
    {id:"Channel_types", titulo:"Canales", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"If a direction is given, the channel is directional, otherwise it is bidirectional.",
          nota:"La dirección es parte del tipo: por <-chan no se envía y por chan<- no se recibe.",
          bien:"func f(c chan int) { var r <-chan int = c; <-r }",
          caso:"channel-types-1"},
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
          caso:"type-identity-1"}
      ]},
    {id:"Assignability", titulo:"Asignabilidad", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"V and T have identical underlying types but are not type parameters and at least one of V or T is not a named type.",
          nota:"Un []int se asigna a type Lista []int sin conversión.",
          bien:"type Lista []int\nvar l Lista = []int{1}"},
        {cita:"x is the predeclared identifier nil and T is a pointer, function, slice, map, channel, or interface type, but not a type parameter.",
          nota:"nil no vale para números, textos, structs ni arreglos.",
          caso:"assignability-1"}
      ]},
    {id:"Representability", titulo:"Representabilidad", fase:"sem", donde:["constantes.py"],
      puntos:[
        {cita:"A constant x is representable by a value of type T, where T is not a type parameter, if one of the following conditions applies:",
          nota:"Un entero debe caber en el rango del tipo; un flotante se redondea a la precisión de float32 o float64, y solo falla si desborda.",
          bien:"var f float32 = 0.1\nvar i int = 5.0",
          caso:"representability-1"}
      ]},
    {id:"Method_sets", titulo:"Conjuntos de métodos", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"The method set of a pointer to a defined type T (where T is neither a pointer nor an interface) is the set of all methods declared with receiver *T or T.",
          nota:"El conjunto de T por valor solo incluye los de receptor T.",
          bien:"type T int\nfunc (*T) M() {}\nvar i interface{ M() } = new(T)",
          caso:"method-sets-1"}
      ]}
  ]},
  {titulo:"Bloques, declaraciones y ámbito", secciones:[
    {id:"Blocks", titulo:"Bloques", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"Each \"if\", \"for\", and \"switch\" statement is considered to be in its own implicit block.",
          nota:"Cada bloque, explícito o implícito, abre un ámbito en la tabla de símbolos.",
          caso:"blocks-1"}
      ]},
    {id:"Declarations_and_scope", titulo:"Declaraciones y ámbito", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"Every identifier in a program must be declared. No identifier may be declared twice in the same block, and no identifier may be declared in both the file and package block.",
          nota:"En un bloque interno sí se puede volver a usar el nombre: oculta al de afuera.",
          bien:"var x = 1\nfunc main() { x := \"otra\"; _ = x }",
          caso:"declarations-and-scope-1"},
        {cita:"The scope of a constant or variable identifier declared inside a function begins at the end of the ConstSpec or VarSpec (ShortVarDecl for short variable declarations) and ends at the end of the innermost containing block.",
          nota:"Dentro de una función, el nombre no existe antes de su declaración.",
          caso:"declarations-and-scope-2"}
      ]},
    {id:"Label_scopes", titulo:"Ámbito de las etiquetas", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"It is illegal to define a label that is never used. In contrast to other identifiers, labels are not block scoped and do not conflict with identifiers that are not labels.",
          nota:"Las etiquetas van en una tabla aparte, una por función.",
          caso:"label-scopes-1"}
      ]},
    {id:"Blank_identifier", titulo:"Identificador vacío", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"It serves as an anonymous placeholder instead of a regular (non-blank) identifier and has special meaning in declarations, as an operand, and in assignment statements.",
          nota:"Descarta valores; no se declara en la tabla de símbolos ni se puede leer.",
          bien:"var _, x = 1, 2",
          caso:"blank-identifier-1"}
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
          caso:"exported-identifiers-1"}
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
          caso:"constant-declarations-1"},
        {cita:"Within a parenthesized const declaration list the expression list may be omitted from any but the first ConstSpec.",
          nota:"La lista omitida repite la expresión y el tipo anteriores.",
          caso:"constant-declarations-2"}
      ]},
    {id:"Iota", titulo:"Iota", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"Its value is the index of the respective ConstSpec in that constant declaration, starting at zero.",
          nota:"Fuera de una declaración const, iota no está definido.",
          bien:"const (\n\tKB = 1 << (10 * (iota + 1))\n\tMB\n)",
          caso:"iota-1"}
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
          caso:"alias-declarations-1"}
      ]},
    {id:"Type_definitions", titulo:"Definiciones de tipo", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"The new type is called a defined type. It is different from any other type, including the type it is created from.",
          nota:"Hace falta una conversión explícita para pasar de uno a otro.",
          bien:"type Celsius float64\nvar c = Celsius(float64(20))",
          caso:"type-definitions-1"},
        {cita:"Generic types must be instantiated when they are used.",
          nota:"No existe el valor de un tipo Lista sin su argumento.",
          bien:"type Lista[T any] []T\nvar l Lista[int]",
          caso:"type-definitions-2"}
      ]},
    {id:"Type_parameter_declarations", titulo:"Parámetros de tipo", fase:"sem", donde:["sintactico.py", "nucleo.py"],
      puntos:[
        {cita:"The type parameter list looks like an ordinary function parameter list except that the type parameter names must all be present and the list is enclosed in square brackets rather than parentheses [Go 1.18, Go 1.27].",
          nota:"Los nombres tampoco se pueden repetir.",
          bien:"func f[K comparable, V any](m map[K]V) {}",
          caso:"type-parameter-declarations-1"},
        {cita:"In these rare cases, the type parameter list is indistinguishable from an expression and the type declaration is parsed as an array type declaration. To resolve the ambiguity, embed the constraint in an interface or use a trailing comma:",
          nota:"type T[P *C] … se lee como un arreglo; con la coma final son parámetros de tipo.",
          bien:"type C int\ntype T[P *C,] struct{}"}
      ]},
    {id:"Type_constraints", titulo:"Restricciones de tipo", fase:"sem", donde:["nucleo.py"],
      puntos:[
        {cita:"A type constraint is an interface that defines the set of permissible type arguments for the respective type parameter and controls the operations supported by values of that type parameter [Go 1.18].",
          nota:"Dentro de la función solo se permite lo que admiten todos los tipos de la restricción.",
          bien:"func suma[T ~int | ~float64](a, b T) T { return a + b }",
          caso:"type-constraints-1"},
        {cita:"The comparable interface and interfaces that (directly or indirectly) embed comparable may only be used as type constraints.",
          nota:"No hay variables de tipo comparable.",
          caso:"type-constraints-2"}
      ]},
    {id:"Satisfying_a_type_constraint", titulo:"Satisfacer una restricción", fase:"sem", donde:["tipos.py"],
      puntos:[
        {cita:"A type argument T satisfies a type constraint C if T is an element of the type set defined by C; in other words, if T implements C.",
          nota:"Se comprueba en cada instanciación, explícita o inferida.",
          bien:"func f[T ~int | ~string](x T) {}\nfunc main() { f(\"a\") }",
          caso:"satisfying-a-type-constraint-1"},
        {cita:"As an exception, a strictly comparable type constraint may also be satisfied by a comparable (not necessarily strictly comparable) type argument [Go 1.20].",
          nota:"Por eso any satisface comparable.",
          bien:"func f[T comparable]() {}\nfunc main() { f[any]() }"}
      ]},
    {id:"Variable_declarations", titulo:"Declaraciones de variables", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"If a list of expressions is given, the variables are initialized with the expressions following the rules for assignment statements.",
          nota:"Se comparan las cantidades y, si hay tipo, cada valor debe ser asignable.",
          bien:"var a, b float64 = 1, 2",
          caso:"variable-declarations-1"},
        {cita:"The predeclared identifier nil cannot be used to initialize a variable with no explicit type.",
          nota:"nil no tiene un tipo por defecto.",
          caso:"variable-declarations-2"},
        {cita:"Implementation restriction: A compiler may make it illegal to declare a variable inside a function body if the variable is never used.",
          nota:"GoTutor la aplica, como el compilador oficial. Asignarle un valor no cuenta como usarla.",
          caso:"variable-declarations-3"}
      ]},
    {id:"Short_variable_declarations", titulo:"Declaraciones cortas", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"at least one of the non-blank variables is new.",
          nota:"Las demás se reasignan con su tipo original.",
          bien:"func main() {\n\ta, b := 1, 2\n\tb, c := 3, 4\n\t_, _, _ = a, b, c\n}",
          caso:"short-variable-declarations-1"},
        {cita:"Short variable declarations may appear only inside functions.",
          nota:"Fuera de una función, el sintáctico espera var.",
          caso:"short-variable-declarations-2"}
      ]},
    {id:"Function_declarations", titulo:"Declaraciones de funciones", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"If the function's signature declares result parameters, the function body's statement list must end in a terminating statement.",
          nota:"Un if sin else, por ejemplo, no garantiza que se llegue a un return.",
          caso:"function-declarations-1"},
        {cita:"A function declaration without type parameters may omit the body. Such a declaration provides the signature for a function implemented outside Go, such as an assembly routine.",
          nota:"GoTutor la acepta, como dice la especificación; go build además exige encontrar esa implementación. Una función genérica siempre necesita cuerpo.",
          caso:"function-declarations-2"}
      ]},
    {id:"Method_declarations", titulo:"Declaraciones de métodos", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"That parameter section must declare a single non-variadic parameter, the receiver. Its type must be a defined type T or a pointer to a defined type T",
          nota:"El tipo base tiene que estar definido en el mismo paquete y no ser puntero ni interfaz.",
          bien:"type P struct{ x int }\nfunc (p *P) Mover(d int) { p.x += d }",
          caso:"method-declarations-1"},
        {cita:"If the base type is a struct type, the non-blank method and field names must be distinct.",
          nota:"Un campo y un método no pueden compartir nombre.",
          caso:"method-declarations-2"},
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
          caso:"operands-1"}
      ]},
    {id:"Qualified_identifiers", titulo:"Identificadores calificados", fase:"sem", donde:["expresiones.py", "paquetes.py"],
      limite:"De un paquete sin resumen (o de terceros) no se comprueban los nombres.",
      puntos:[
        {cita:"A qualified identifier accesses an identifier in a different package, which must be imported. The identifier must be exported and declared in the package block of that package.",
          nota:"GoTutor trae un resumen de los paquetes más usados de la biblioteca estándar, así que también revisa tipos y argumentos de sus funciones.",
          bien:"import \"math\"\nvar r = math.Sqrt(2)",
          caso:"qualified-identifiers-1"}
      ]},
    {id:"Composite_literals", titulo:"Literales compuestos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"It is an error to specify multiple elements with the same field selector or constant key value.",
          nota:"Vale para campos, índices y claves constantes de un map.",
          caso:"composite-literals-1"},
        {cita:"For struct literals without keys, the element list must contain an element for each struct field in the order in which the fields are declared.",
          nota:"Con claves se pueden omitir campos; sin claves van todos.",
          bien:"type P struct{ x, y int }\nvar p = P{y: 2}",
          caso:"composite-literals-2"},
        {cita:"Each key must be a valid field selector [Go 1.27] for a (possibly promoted) field of the struct; the key selects that field.",
          nota:"Desde Go 1.27 la clave puede nombrar un campo promovido de un struct embebido.",
          bien:"type Base struct{ id int }\ntype Usuario struct{ Base; nombre string }\nvar u = Usuario{id: 7, nombre: \"Ana\"}"},
        {cita:"A parsing ambiguity arises when a composite literal using the TypeName form of the LiteralType appears as an operand between the keyword and the opening brace of the block of an \"if\", \"for\", or \"switch\" statement",
          nota:"La gramática tiene una variante de expresión sin literales con llaves para esas cabeceras. Con paréntesis se acepta.",
          bien:"type P struct{ x int }\nfunc main() { if (P{1}) == (P{1}) { } }",
          caso:"composite-literals-3"}
      ]},
    {id:"Function_literals", titulo:"Funciones anónimas", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Function literals are closures: they may refer to variables declared in a surrounding function.",
          nota:"El cuerpo se revisa en un ámbito hijo del de la función que lo contiene.",
          bien:"func main() {\n\tn := 0\n\tsumar := func() { n++ }\n\tsumar()\n}"},
        {cita:"Function literals cannot declare type parameters.",
          nota:"La gramática no admite corchetes después de func.",
          caso:"function-literals-1"}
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
          caso:"selectors-1"}
      ]},
    {id:"Method_expressions", titulo:"Expresiones de método", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"If M is in the method set of type T, T.M is a function that is callable as a regular function with the same arguments as M prefixed by an additional argument that is the receiver of the method.",
          nota:"Un método con receptor puntero se escribe (*T).M.",
          bien:"type T int\nfunc (t T) Mas(n int) int { return int(t) + n }\nvar f func(T, int) int = T.Mas",
          caso:"method-expressions-1"}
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
          caso:"index-expressions-1"},
        {cita:"a constant index must be in range",
          nota:"En arreglos y textos constantes se conoce la longitud; en un slice, el índice fuera de rango se descubre al ejecutar.",
          caso:"index-expressions-2"}
      ]},
    {id:"Slice_expressions", titulo:"Expresiones de slice", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"A constant index must be non-negative and representable by a value of type int",
          nota:"Con índices constantes también se exige que estén en orden.",
          bien:"var s = \"hola\"[1:3]",
          caso:"slice-expressions-1"},
        {cita:"For an array, pointer to array, or slice a (but not a string), the primary expression",
          nota:"La forma completa a[i:j:k] no existe para textos.",
          caso:"slice-expressions-2"}
      ]},
    {id:"Type_assertions", titulo:"Aserciones de tipo", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"In this case, T must implement the (interface) type of x; otherwise the type assertion is invalid since it is not possible for x to store a value of type T.",
          nota:"Y x tiene que ser de tipo interfaz.",
          bien:"var x any = 1\nvar n, ok = x.(int)",
          caso:"type-assertions-1"}
      ]},
    {id:"Calls", titulo:"Llamadas", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Except for one special case, arguments must be single-valued expressions assignable to the parameter types of F and are evaluated before the function is called.",
          nota:"Se comprueban la cantidad y el tipo de cada argumento.",
          caso:"calls-1"},
        {cita:"As a special case, if the return values of a function or method g are equal in number and individually assignable to the parameters of another function or method f, then the call f(g(parameters_of_g)) will invoke f after passing the return values of g to the parameters of f in order.",
          nota:"g() tiene que ser el único argumento.",
          bien:"func g() (int, string) { return 1, \"\" }\nfunc f(a int, b string) {}\nfunc main() { f(g()) }"}
      ]},
    {id:"Passing_arguments_to_..._parameters", titulo:"Argumentos variádicos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"If the final argument is assignable to a slice type []T and is followed by ..., it is passed unchanged as the value for a ...T parameter.",
          nota:"No se puede mezclar un slice con valores sueltos para el mismo parámetro.",
          bien:"func f(xs ...int) {}\nfunc main() { f(); f(1, 2); f([]int{3}...) }",
          caso:"passing-arguments-to-parameters-1"}
      ]},
    {id:"Instantiations", titulo:"Instanciación", fase:"sem", donde:["genericos.py"],
      limite:"No se detectan los ciclos infinitos de instanciación (f[T] que llama a f[*T]).",
      puntos:[
        {cita:"After substitution, each type argument must satisfy the constraint (instantiated, if necessary) of the corresponding type parameter. Otherwise instantiation fails.",
          nota:"También se cuenta cuántos argumentos de tipo se dieron.",
          bien:"func Id[T any](x T) T { return x }\nvar f = Id[int]",
          caso:"instantiations-1"}
      ]},
    {id:"Type_inference", titulo:"Inferencia de tipos", fase:"sem", donde:["genericos.py"],
      limite:"Falta la inferencia cruzada entre varias funciones genéricas que se pasan como argumentos de una misma llamada.",
      puntos:[
        {cita:"Type inference succeeds if it can infer the missing type arguments and instantiation succeeds with the inferred type arguments. Otherwise, type inference fails and the program is invalid.",
          nota:"Primero se usan los argumentos con tipo y las restricciones, y después los tipos por defecto de las constantes.",
          bien:"func Map[T, U any](s []T, f func(T) U) []U { return nil }\nvar xs []string = Map([]int{1}, func(n int) string { return \"\" })",
          caso:"type-inference-1"}
      ]},
    {id:"Type_unification", titulo:"Unificación de tipos", fase:"sem", donde:["genericos.py"],
      puntos:[
        {cita:"Unification uses a combination of exact and loose unification depending on whether two types have to be identical, assignment-compatible, or only structurally equal.",
          nota:"_unificar recorre los dos tipos a la vez y llena un mapa de parámetro a tipo.",
          bien:"type Lista []int\nfunc Primero[S ~[]E, E any](s S) E { return s[0] }\nvar n int = Primero(Lista{1})",
          caso:"type-unification-1"}
      ]},
    {id:"Operators", titulo:"Operadores", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"For other binary operators, the operand types must be identical unless the operation involves shifts or untyped constants.",
          nota:"No hay conversiones implícitas entre variables numéricas.",
          caso:"operators-1"}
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
          caso:"arithmetic-operators-1"}
      ]},
    {id:"Integer_operators", titulo:"Operadores enteros", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"If the divisor is a constant, it must not be zero.",
          nota:"Si el divisor es una variable, el error aparece al ejecutar.",
          caso:"integer-operators-1"}
      ]},
    {id:"Integer_overflow", titulo:"Desbordamiento de enteros", fase:"ej", donde:[],
      puntos:[
        {cita:"Overflow does not cause a run-time panic.",
          nota:"Entre variables, el resultado da la vuelta al ejecutar y no es un error. Entre constantes sí lo es, y GoTutor lo reporta.",
          bien:"func f(x uint8) uint8 { return x + 255 }",
          caso:"integer-overflow-1"}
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
          caso:"string-concatenation-1"}
      ]},
    {id:"Comparison_operators", titulo:"Operadores de comparación", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"In any comparison, the first operand must be assignable to the type of the second operand, or vice versa.",
          nota:"El resultado es un booleano sin tipo.",
          caso:"comparison-operators-1"},
        {cita:"Slice, map, and function types are not comparable. However, as a special case, a slice, map, or function value may be compared to the predeclared identifier nil.",
          nota:"Un struct con un campo de esos tipos tampoco se compara.",
          bien:"func f(s []int) bool { return s == nil }",
          caso:"comparison-operators-2"}
      ]},
    {id:"Logical_operators", titulo:"Operadores lógicos", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Logical operators apply to boolean values and yield a result of the same type as the operands.",
          nota:"Un entero no hace de condición, como en C.",
          caso:"logical-operators-1"}
      ]},
    {id:"Address_operators", titulo:"Operadores de dirección", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"The operand must be addressable, that is, either a variable, pointer indirection, or slice indexing operation; or a field selector of an addressable struct operand; or an array indexing operation of an addressable array.",
          nota:"También vale & delante de un literal compuesto.",
          bien:"type P struct{ x int }\nvar p = &P{1}",
          caso:"address-operators-1"},
        {cita:"For an operand x of pointer type *T, the pointer indirection *x denotes the variable of type T pointed to by x.",
          nota:"Solo se desreferencian punteros.",
          caso:"address-operators-2"}
      ]},
    {id:"Receive_operator", titulo:"Operador de recepción", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"The channel direction must permit receive operations, and the type of the receive operation is the element type of the channel.",
          nota:"Con dos variables, la segunda dice si el valor se envió de verdad (true) o es el valor cero de un canal cerrado y vacío (false).",
          bien:"func f(c <-chan int) (int, bool) { v, ok := <-c; return v, ok }",
          caso:"receive-operator-1"}
      ]},
    {id:"Conversions", titulo:"Conversiones", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"A constant value x can be converted to type T if x is representable by a value of T.",
          nota:"int(2.0) es válido. int(2.5) no compila porque la constante no es entera; una variable float64 sí se convierte y pierde los decimales al ejecutar.",
          bien:"var n = int(2.0)",
          caso:"conversions-1"},
        {cita:"A non-constant value x can be converted to type T in any of these cases:",
          nota:"Se recorren los casos de la lista: asignable, mismo tipo subyacente, números entre sí, complejos entre sí, textos, y slice a arreglo.",
          bien:"type Edad int\nfunc f(e Edad) float64 { return float64(e) }",
          caso:"conversions-2"}
      ]},
    {id:"Conversions_to_and_from_a_string_type", titulo:"Conversiones con string", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {de:"Conversions",
          cita:"x is a string and T is a slice of bytes or runes.",
          nota:"Y al revés. Un número no se convierte a su texto con string(n).",
          bien:"var b, r, s = []byte(\"hola\"), []rune(\"año\"), string([]byte{104})",
          caso:"conversions-to-and-from-a-string-type-1"}
      ]},
    {id:"Conversions_from_slice_to_array_or_array_pointer", titulo:"De slice a arreglo", fase:"sem", donde:["expresiones.py"],
      puntos:[
        {cita:"Converting a slice to an array yields an array containing the elements of the underlying array of the slice.",
          nota:"Los elementos deben ser del mismo tipo. Si el slice es más corto que el arreglo, el error aparece al ejecutar.",
          bien:"func f(s []byte) [4]byte { return [4]byte(s) }",
          caso:"conversions-from-slice-to-array-or-array-pointer-1"}
      ]},
    {id:"Constant_expressions", titulo:"Expresiones constantes", fase:"sem", donde:["constantes.py"],
      puntos:[
        {cita:"The divisor of a constant division or remainder operation must not be zero:",
          nota:"Se evalúan al analizar, así que el error se ve antes de ejecutar.",
          caso:"constant-expressions-1"},
        {cita:"The values of typed constants must always be accurately representable by values of the constant type.",
          nota:"uint(-1) o Duracion(1) << 70 se rechazan.",
          bien:"const Huge = 1 << 100\nconst Four int8 = Huge >> 98",
          caso:"constant-expressions-2"}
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
          caso:"terminating-statements-1"}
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
          caso:"labeled-statements-1"}
      ]},
    {id:"Expression_statements", titulo:"Sentencias de expresión", fase:"sem", donde:["sintactico.py", "sentencias.py"],
      puntos:[
        {cita:"With the exception of specific built-in functions, function and method calls and receive operations can appear in statement context. Such statements may be parenthesized.",
          nota:"Una suma o una comparación sueltas no hacen nada.",
          caso:"expression-statements-1"},
        {cita:"The following built-in functions are not permitted in statement context:",
          nota:"append, cap, complex, imag, len, make, max, min, new, real y varias de unsafe: su resultado se tiene que usar.",
          caso:"expression-statements-2"}
      ]},
    {id:"Send_statements", titulo:"Envío a un canal", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"The channel expression must be of channel type, the channel direction must permit send operations, and the type of the value to be sent must be assignable to the channel's element type.",
          nota:"Son tres comprobaciones, con un mensaje cada una.",
          bien:"func f(c chan int) { c <- 1 }",
          caso:"send-statements-1"}
      ]},
    {id:"IncDec_statements", titulo:"Incremento y decremento", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"As with an assignment, the operand must be addressable or a map index expression.",
          nota:"Son sentencias, no expresiones: y = x++ es un error sintáctico.",
          bien:"func f(m map[string]int) { m[\"a\"]++ }",
          caso:"incdec-statements-1"}
      ]},
    {id:"Assignment_statements", titulo:"Asignaciones", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"Each left-hand side operand must be addressable, a map index expression, or (for = assignments only) the blank identifier.",
          nota:"Una constante, el resultado de una función o un campo dentro de un map no son destinos.",
          caso:"assignment-statements-1"},
        {cita:"In assignments, each value must be assignable to the type of the operand to which it is assigned",
          nota:"El mensaje dice los dos tipos.",
          caso:"assignment-statements-2"},
        {cita:"In assignment operations, both the left- and right-hand expression lists must contain exactly one single-valued expression, and the left-hand expression must not be the blank identifier.",
          nota:"La gramática solo admite una expresión a cada lado de +=.",
          caso:"assignment-statements-3"}
      ]},
    {id:"If_statements", titulo:"If", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"\"If\" statements specify the conditional execution of two branches according to the value of a boolean expression.",
          nota:"La condición tiene que ser bool.",
          bien:"func f(m map[string]int) { if v, ok := m[\"a\"]; ok { _ = v } }",
          caso:"if-statements-1"}
      ]},
    {id:"Switch_statements", titulo:"Switch", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"There are two forms: expression switches and type switches.",
          nota:"Se distinguen en la gramática por la guarda x.(type). Solo puede haber un default.",
          caso:"switch-statements-1"}
      ]},
    {id:"Expression_switches", titulo:"Switch de expresión", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"For each (possibly converted) case expression x and the value t of the switch expression, x == t must be a valid comparison.",
          nota:"Sin expresión, cada case tiene que ser booleano.",
          bien:"func f(x int) { switch { case x > 0: case x < 0: } }",
          caso:"expression-switches-1"},
        {cita:"Implementation restriction: A compiler may disallow multiple case expressions evaluating to the same constant.",
          nota:"GoTutor la aplica, como el compilador oficial.",
          caso:"expression-switches-2"}
      ]},
    {id:"Type_switches", titulo:"Switch de tipos", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"In clauses with a case listing exactly one type, the variable has that type; otherwise, the variable has the type of the expression in the TypeSwitchGuard.",
          nota:"La variable se declara en cada cláusula con el tipo que le toca.",
          bien:"func f(x any) int { switch v := x.(type) { case int: return v + 1; default: return 0 } }",
          caso:"type-switches-1"},
        {cita:"The \"fallthrough\" statement is not permitted in a type switch.",
          nota:"Pasar al siguiente case dejaría la variable con un tipo equivocado.",
          caso:"type-switches-2"}
      ]},
    {id:"For_statements", titulo:"For", fase:"syn", donde:["sintactico.py"],
      puntos:[
        {cita:"There are three forms: The iteration may be controlled by a single condition, a \"for\" clause, or a \"range\" clause.",
          nota:"Las tres están en la gramática; las llaves del cuerpo son obligatorias.",
          caso:"for-statements-1"}
      ]},
    {id:"For_condition", titulo:"For con condición", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"If the condition is absent, it is equivalent to the boolean value true.",
          nota:"Si está, tiene que ser booleana.",
          bien:"func f(n int) { for n > 0 { n-- } }",
          caso:"for-condition-1"}
      ]},
    {id:"For_clause", titulo:"For con cláusula", fase:"syn", donde:["sintactico.py", "sentencias.py"],
      puntos:[
        {cita:"The init statement may be a short variable declaration, but the post statement must not.",
          nota:"La variable de la primera parte vive solo dentro del for.",
          bien:"func main() { for i := 0; i < 3; i++ { } }",
          caso:"for-clause-1"}
      ]},
    {id:"For_range", titulo:"For con range", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"The expression on the right in the \"range\" clause is called the range expression, which may be an array, pointer to an array, slice, string, map, channel permitting receive operations, an integer, or a function with specific signature (see below).",
          nota:"De esa expresión salen el tipo y la cantidad de variables.",
          bien:"func f(m map[string]int) { for k, v := range m { _, _ = k, v } }\nfunc g() { for i := range 10 { _ = i } }",
          caso:"for-range-1"}
      ]},
    {id:"Go_statements", titulo:"Sentencia go", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"The expression must be a function or method call; it cannot be parenthesized.",
          nota:"go f, sin paréntesis de llamada, es un error común.",
          bien:"func f() {}\nfunc main() { go f() }",
          caso:"go-statements-1"}
      ]},
    {id:"Select_statements", titulo:"Select", fase:"syn", donde:["sintactico.py", "sentencias.py"],
      puntos:[
        {cita:"The RecvExpr must be a (possibly parenthesized) receive operation. There can be at most one default case and it may appear anywhere in the list of cases.",
          nota:"Cada case es un envío o una recepción.",
          bien:"func f(a, b chan int) { select { case v := <-a: _ = v; case b <- 1: default: } }",
          caso:"select-statements-1"}
      ]},
    {id:"Return_statements", titulo:"Return", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"In a function without a result type, a \"return\" statement must not specify any result values.",
          nota:"El sintáctico lo admite; el semántico conoce la firma de la función.",
          caso:"return-statements-1"},
        {cita:"Each expression must be single-valued and assignable to the corresponding element of the function's result type.",
          nota:"Se comparan la cantidad y los tipos.",
          caso:"return-statements-2"},
        {cita:"The expression list may be empty if the function's result type specifies names for its result parameters.",
          nota:"Es el return desnudo; se rechaza si otra variable oculta al resultado.",
          bien:"func f() (n int, err error) { n = 1; return }"}
      ]},
    {id:"Break_statements", titulo:"Break", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"If there is a label, it must be that of an enclosing \"for\", \"switch\", or \"select\" statement, and that is the one whose execution terminates.",
          nota:"Sin etiqueta, tiene que estar dentro de una de esas sentencias.",
          caso:"break-statements-1"}
      ]},
    {id:"Continue_statements", titulo:"Continue", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"The \"for\" loop must be within the same function.",
          nota:"Un switch no basta, ni un for de la función que contiene a una función anónima.",
          bien:"func main() { for { switch { default: continue } } }",
          caso:"continue-statements-1"}
      ]},
    {id:"Goto_statements", titulo:"Goto", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"Executing the \"goto\" statement must not cause any variables to come into scope that were not already in scope at the point of the goto.",
          nota:"Tampoco se puede saltar hacia dentro de un bloque.",
          caso:"goto-statements-1"}
      ]},
    {id:"Fallthrough_statements", titulo:"Fallthrough", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"It may be used only as the final non-empty statement in such a clause.",
          nota:"Y no en el último case.",
          bien:"func f(x int) { switch x { case 1: fallthrough; case 2: } }",
          caso:"fallthrough-statements-1"}
      ]},
    {id:"Defer_statements", titulo:"Defer", fase:"sem", donde:["sentencias.py"],
      puntos:[
        {cita:"Calls of built-in functions are restricted as for expression statements.",
          nota:"defer len(s) descarta un resultado que solo sirve si se usa.",
          bien:"func f(c chan int) { defer close(c) }",
          caso:"defer-statements-1"}
      ]}
  ]},
  {titulo:"Funciones integradas", secciones:[
    {id:"Built-in_functions", titulo:"Funciones integradas", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"The built-in functions do not have standard Go types, so they can only appear in call expressions; they cannot be used as function values.",
          nota:"Cada una tiene su propia comprobación de argumentos.",
          caso:"built-in-functions-1"}
      ]},
    {id:"Appending_and_copying_slices", titulo:"append y copy", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"As a special case, append also accepts a slice whose type is assignable to type []byte with a second argument of string type followed by ....",
          nota:"Los valores que se agregan tienen que ser asignables al tipo del elemento.",
          bien:"func f(b []byte) []byte { return append(b, \"hola\"...) }",
          caso:"appending-and-copying-slices-1"}
      ]},
    {id:"Clear", titulo:"clear", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"The built-in function clear takes an argument of map, slice, or type parameter type, and deletes or zeroes out all elements [Go 1.21].",
          nota:"Un arreglo no vale; hay que pasar un slice de él.",
          bien:"func f(m map[string]int) { clear(m) }",
          caso:"clear-1"}
      ]},
    {id:"Close", titulo:"close", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"It is an error if ch is a receive-only channel.",
          nota:"Depende de la dirección del tipo: se cierra un chan T o un chan<- T.",
          bien:"func f(c chan<- int) { close(c) }",
          caso:"close-1"}
      ]},
    {id:"Complex_numbers", titulo:"Números complejos", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"For complex, the two arguments must be of the same floating-point type and the return type is the complex type with the corresponding floating-point constituents",
          nota:"Con constantes, el resultado también es constante.",
          bien:"const c = complex(1, 2)\nconst r = real(c)",
          caso:"complex-numbers-1"}
      ]},
    {id:"Deletion_of_map_elements", titulo:"delete", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"The value k must be assignable to the key type of m.",
          nota:"Se llama con el map y la clave.",
          bien:"func f(m map[string]int) { delete(m, \"a\") }",
          caso:"deletion-of-map-elements-1"}
      ]},
    {id:"Length_and_capacity", titulo:"len y cap", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"The expression len(s) is constant if s is a string constant.",
          nota:"También len de un arreglo, si la expresión no llama funciones ni recibe de un canal.",
          bien:"const n = len(\"hola\")\nvar a [n]int",
          caso:"length-and-capacity-1"}
      ]},
    {id:"Making_slices_maps_and_channels", titulo:"make", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"If both n and m are provided and are constant, then n must be no larger than m.",
          nota:"Un slice exige al menos la longitud.",
          bien:"var s, m, c = make([]int, 2, 5), make(map[string]int), make(chan int, 1)",
          caso:"making-slices-maps-and-channels-1"}
      ]},
    {id:"Min_and_max", titulo:"min y max", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"There must be at least one argument [Go 1.21].",
          nota:"Con constantes, el resultado es constante; los tipos se combinan como en una suma.",
          bien:"const m = max(1, 2.5, 'a')",
          caso:"min-and-max-1"}
      ]},
    {id:"Allocation", titulo:"new", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"It accepts a single argument, which may be either a type or an expression.",
          nota:"new(123) crea un *int que apunta a 123.",
          bien:"var p, q *int = new(int), new(123)",
          caso:"allocation-1"}
      ]},
    {id:"Handling_panics", titulo:"panic y recover", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"Two built-in functions, panic and recover, assist in reporting and handling run-time panics and program-defined error conditions.",
          nota:"Se revisan los argumentos, y panic cuenta como sentencia terminante. Capturar el error ocurre al ejecutar.",
          bien:"func f() int { defer func() { _ = recover() }(); panic(\"no\") }",
          caso:"handling-panics-1"}
      ]},
    {id:"Bootstrapping", titulo:"print y println", fase:"sem", donde:["integradas.py"],
      puntos:[
        {cita:"Current implementations provide several built-in functions useful during bootstrapping.",
          nota:"Se aceptan, pero no devuelven valor. Para mostrar datos conviene fmt.Println.",
          bien:"func main() { println(\"hola\", 1) }",
          caso:"bootstrapping-1"}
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
          caso:"source-file-organization-1"}
      ]},
    {id:"Package_clause", titulo:"Cláusula package", fase:"syn", donde:["sintactico.py", "declaraciones.py"],
      puntos:[
        {cita:"The PackageName must not be the blank identifier.",
          nota:"Tampoco puede faltar: es lo primero del archivo.",
          caso:"package-clause-1"}
      ]},
    {id:"Import_declarations", titulo:"Imports", fase:"sem", donde:["declaraciones.py"],
      puntos:[
        {cita:"It is illegal for a package to import itself, directly or indirectly, or to directly import a package without referring to any of its exported identifiers.",
          nota:"Con _ se importa solo por sus efectos y no hace falta usarlo.",
          bien:"import _ \"embed\"",
          caso:"import-declarations-1"},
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
          caso:"package-initialization-1"},
        {cita:"the init identifier can be used only to declare init functions, yet the identifier itself is not declared.",
          nota:"Puede haber varias init, pero no se pueden llamar.",
          caso:"package-initialization-2"}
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
          caso:"program-execution-1"}
      ]},
    {id:"Errors", titulo:"Errores", fase:"sem", donde:["universo.py"],
      puntos:[
        {cita:"It is the conventional interface for representing an error condition, with the nil value representing no error.",
          nota:"error está en el ámbito universo como interfaz con el método Error() string.",
          bien:"type MiError struct{}\nfunc (MiError) Error() string { return \"falló\" }\nvar err error = MiError{}",
          caso:"errors-1"}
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
