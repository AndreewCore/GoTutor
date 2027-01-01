/**
 * Almacén de programas guardados en este navegador (modo invitado).
 *
 * Implementa la misma interfaz que almacen-firestore.js; guardados.js elige uno.
 * Todas las funciones son async para que ambos almacenes sean intercambiables.
 */
import {comprobar} from './conflicto.js';
import * as local from './local.js';
import {semilla} from './semilla.js';
import {nuevoId} from '../util.js';

const KEY = 'gotutor.saved';

/** Convierte datos del formato de un solo archivo ({code}) al de varios ({files}). */
const toFiles = o => o.files ? o : (({code, ...rest}) => ({...rest, files:[{name:'main.go', code}]}))(o);

/** Lee la lista completa; la primera vez la llena con los programas de muestra. */
function leer() {
  const v = local.get(KEY, null);
  return Array.isArray(v) ? v.map(toFiles) : semilla();
}

/** Devuelve todos los programas guardados. */
export async function listar() {
  const lista = leer();
  local.set(KEY, lista);
  return lista;
}

/** Crea o reemplaza un programa por su id. */
export async function guardar(prog) {
  const lista = leer();
  const i = lista.findIndex(s => s.id === prog.id);
  if (i >= 0) lista[i] = prog; else lista.push(prog);
  local.set(KEY, lista);
}

/**
 * Devuelve el programa `id` con su `idNube`: el que tendrá en la cuenta al pasarlo.
 * La primera vez lo elige y lo anota. No es async a propósito: entre leer y
 * escribir no puede colarse otra llamada, y dos pasos a la vez usan el mismo.
 */
export function conIdNube(id) {
  const lista = leer();
  const prog = lista.find(s => s.id === id);
  if (prog && !prog.idNube) {
    prog.idNube = nuevoId();
    local.set(KEY, lista);
  }
  return prog;
}

/** Cambia solo los campos de `cambios`; falla si en otra pestaña ya no valen lo que en `base`. */
export async function actualizar(id, cambios, base) {
  const lista = leer();
  const prog = lista.find(s => s.id === id);
  comprobar(prog, base, cambios);
  Object.assign(prog, cambios);
  local.set(KEY, lista);
}

/** Elimina un programa por id. */
export async function eliminar(id) {
  local.set(KEY, leer().filter(s => s.id !== id));
}
