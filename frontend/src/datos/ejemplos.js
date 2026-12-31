/**
 * Programas de ejemplo de la vista Ejemplos.
 *
 * Los errores, el AST y la tabla de símbolos NO se guardan aquí: los calcula el
 * analizador real al abrir el ejemplo. El programa y el error que enseña están en
 * el catálogo de casos, con el mismo id.
 */
import {buscarCaso} from './catalogo.js';

export const STARTER = `package main

import "fmt"

func main() {
	// Escribe tu código aquí
	fmt.Println("Hola, GoTutor")
}
`;

export const LEVELS = [
  {id:'basico',     name:'Básico',     desc:'Errores que el lexer o el parser detectan a simple vista.'},
  {id:'intermedio', name:'Intermedio', desc:'Reglas de gramática y de tipos dentro de sentencias de control.'},
  {id:'avanzado',   name:'Avanzado',   desc:'Varios errores semánticos a la vez: tipos, ámbitos y funciones.'}
];

const TARJETAS = [
  {
    id:"suma", name:"Suma con errores de tipo", level:"avanzado",
    challenge:"Pasa las fases léxica y sintáctica, pero tiene 2 errores de significado en las líneas 19 y 20."
  },
  {
    id:"lexico", name:"Caracteres no válidos", level:"basico",
    challenge:"Dos fragmentos no se pueden convertir en tokens. El análisis se detiene en la primera fase."
  },
  {
    id:"sintaxis", name:"Paréntesis y punto y coma", level:"intermedio",
    challenge:"Todos los tokens son válidos, pero su orden no sigue la gramática de Go en las líneas 8 y 10."
  },
  {
    id:"llave", name:"Llave sin cerrar", level:"basico",
    challenge:"Un programa de 7 líneas al que le falta un solo carácter. El parser llega al final del archivo sin encontrarlo."
  },
  {
    id:"paridad", name:"Condición que no es bool", level:"intermedio",
    challenge:"El programa es válido hasta el análisis semántico. Una condición usa un tipo que Go no acepta en un if."
  },
  {
    id:"ambitos", name:"Ámbitos y múltiples retornos", level:"avanzado",
    challenge:"Dos errores semánticos distintos: una variable usada fuera de su ámbito y una asignación que recibe dos valores en lugar de uno."
  }
];

/** Cada tarjeta con el código, la fase y la línea de su caso. */
export const EXAMPLES = TARJETAS.map(t => {
  const {codigo, fase, linea} = buscarCaso(t.id);
  return {...t, code:codigo, fase, linea};
});

/** Busca un ejemplo por id. */
export const findExample = id => EXAMPLES.find(e => e.id === id);
