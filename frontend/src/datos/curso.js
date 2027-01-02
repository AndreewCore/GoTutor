/** Contenido del curso, que viene del servidor sin soluciones, y el trabajo del alumno en cada reto. */
import {pedirCurso} from '../api.js';
import * as local from './local.js';

const TRABAJO_KEY = 'gotutor.retos';

let contenido = null;

/** {modulos, guarda}, o null si aún no se cargó. */
export const curso = () => contenido;

/** Descarga el contenido una sola vez. Lanza un error con un mensaje para el alumno. */
export async function cargarCurso() { contenido ??= await pedirCurso(); }

/** Módulo por id, o undefined. */
export const buscarModulo = id => contenido.modulos.find(m => m.id === id);

/** Todos los retos, en el orden del curso. */
export const retos = () => contenido.modulos.flatMap(m => m.retos);

/** Reto y módulo por el id del reto, o undefined. */
export function buscarReto(id) {
  const modulo = contenido.modulos.find(m => m.retos.some(r => r.id === id));
  return modulo && {modulo, reto:modulo.retos.find(r => r.id === id)};
}

/**
 * Lo que el alumno lleva en un reto: {codigo, pase, pistas, solucion}. Se queda en este
 * navegador. `pase` es el comprobante del servidor para pedir la ayuda que sigue.
 */
export function trabajoDe(reto) {
  return {codigo:reto.inicial, pase:null, pistas:[], solucion:null, ...local.get(TRABAJO_KEY, {})[reto.id]};
}

/** Guarda cambios en el trabajo de un reto. */
export function guardarTrabajo(id, cambios) {
  const todos = local.get(TRABAJO_KEY, {});
  local.set(TRABAJO_KEY, {...todos, [id]:{...todos[id], ...cambios}});
}
