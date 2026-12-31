/**
 * Catálogo de casos: la única fuente de programas con error de GoTutor.
 *
 * catalogo.json es una lista de casos; la usan Documentación, Ejemplos y las
 * pruebas del backend (tests/test_catalogo.py los analiza todos). Cada caso:
 *
 * - `id`: no se cambia ni se reutiliza; otros archivos lo citan.
 * - `seccion`: ancla de la especificación de Go que explica la regla.
 * - `fase`, `regla` y `linea`: el error que enseña. `regla` es un nombre de
 *   backend/analizador/reglas.py.
 * - `mensaje`: el texto exacto que muestra el analizador.
 * - `codigo` y `corregido`: programas completos; el segundo no tiene errores.
 */
import CASOS from './catalogo.json' with {type:'json'};

const porId = new Map(CASOS.map(c => [c.id, c]));

/** Caso por id. Lanza un error si no existe, para que una cita rota no pase inadvertida. */
export function buscarCaso(id) {
  const caso = porId.get(id);
  if (!caso) throw new Error(`No existe el caso '${id}' en el catálogo`);
  return caso;
}

/** Código sin el package ni el func main vacío, que en un ejemplo corto solo distraen. */
export const fragmento = codigo => codigo
  .replace(/^package main\n\n/, '').replace(/\n\nfunc main\(\) \{\}\n$/, '').replace(/\n$/, '');
