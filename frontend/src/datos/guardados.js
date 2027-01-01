/**
 * Programas guardados del usuario.
 *
 * Las vistas leen una copia en memoria de forma síncrona y cada cambio se
 * escribe en el almacén (este navegador o Firestore) en segundo plano.
 */
import * as almacenLocal from './almacen-local.js';
import {toast} from '../interfaz.js';
import {mensajeNube} from '../nube/errores.js';

let almacen = almacenLocal;
let uid = null;
let lista = [];
let error = null;
// Una escritura a la vez: dos cambios seguidos de las mismas notas podrían llegar en desorden.
let cola = Promise.resolve();
let enCola = 0;

/** Cambia el almacén (local o Firestore) y recarga la lista. */
export async function usarAlmacen(nuevo, nuevoUid = null) {
  almacen = nuevo;
  uid = nuevoUid;
  lista = [];
  await cargar();
}

/** Carga los programas desde el almacén actual. Si falla, `errorDeCarga` dice por qué. */
export async function cargar() {
  const destino = almacen, cuenta = uid, antes = lista;
  let leidos = [], fallo = null;
  try {
    leidos = await destino.listar(cuenta);
  } catch (err) {
    console.error(err);
    fallo = mensajeNube(err);
  }
  // Mientras se leía cambió la sesión: esta respuesta es de otra cuenta.
  if (destino !== almacen || cuenta !== uid) return;
  // Lo que se creó durante la lectura puede no venir en ella.
  const nuevos = lista.filter(p => !antes.includes(p) && !leidos.some(l => l.id === p.id));
  lista = [...leidos, ...nuevos];
  error = fallo;
}

/** Mensaje del último fallo al cargar, o null. Distingue "no hay programas" de "no se pudieron leer". */
export const errorDeCarga = () => error;

/**
 * Pone una escritura en la cola, con el almacén y la cuenta de este momento.
 * Devuelve una promesa con true si se guardó; si falla, avisa y da false.
 */
function escribir(operacion) {
  const destino = almacen, cuenta = uid;
  enCola++;
  const hecha = cola.then(() => operacion(destino, cuenta)).then(() => true, err => {
    console.error(err);
    toast(`No se pudo sincronizar: ${mensajeNube(err)}`);
    return false;
  }).finally(() => { enCola--; });
  cola = hecha;
  return hecha;
}

/** Espera a que terminen las escrituras pendientes, hasta `ms` milisegundos. */
export const sincronizado = (ms = 5000) => Promise.race([cola, new Promise(r => setTimeout(r, ms))]);

/** Indica si quedan cambios sin confirmar. */
export const hayPendientes = () => enCola > 0;

/** Todos los programas (copia en memoria). */
export const todos = () => lista;

/** Busca un programa por id. */
export const buscar = id => lista.find(s => s.id === id);

/** Guarda una copia: el programa en memoria puede cambiar antes de que le toque el turno. */
function persistir(prog) {
  const copia = structuredClone(prog);
  return escribir((a, u) => a.guardar(copia, u));
}

/** Agrega un programa nuevo. La promesa dice si quedó guardado. */
export function crear(prog) {
  lista = [...lista, prog];
  return persistir(prog);
}

/** Aplica `cambios` a un programa existente y lo persiste. La promesa dice si quedó guardado. */
export async function actualizar(id, cambios) {
  const prog = buscar(id);
  if (!prog) return false;
  Object.assign(prog, cambios);
  return persistir(prog);
}

/** Elimina un programa. */
export function eliminar(id) {
  lista = lista.filter(s => s.id !== id);
  return escribir((a, u) => a.eliminar(id, u));
}
