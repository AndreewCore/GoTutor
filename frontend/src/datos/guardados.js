/**
 * Programas guardados del usuario.
 *
 * Las vistas leen una copia en memoria de forma síncrona y cada cambio se
 * escribe en el almacén (este navegador o Firestore) en segundo plano.
 */
import * as almacenLocal from './almacen-local.js';
import {diferencias} from './conflicto.js';
import {toast} from '../interfaz.js';
import {mensajeNube} from '../nube/errores.js';

const ESPERA_NUBE = 20000;

/**
 * Estado de una sesión. Cada operación conserva la suya: si mientras tanto se
 * cambia de cuenta, no toca los programas de la otra.
 *
 * confirmados: lo último que el almacén confirmó de cada programa.
 * fallidos:    programas cuyo último cambio no se pudo guardar; siguen en memoria.
 * lecturas:    lecturas en curso; cada una anota los cambios hechos mientras tanto.
 */
const nuevaSesion = (almacen, uid) => ({
  almacen, uid, lista:[], error:null, confirmados:new Map(), fallidos:new Set(), lecturas:new Set()
});

let sesion = nuevaSesion(almacenLocal, null);
// Una operación a la vez: dos cambios seguidos de las mismas notas podrían llegar en desorden.
let cola = Promise.resolve();
let enCola = 0;

/** Rechaza si `promesa` no termina a tiempo, para que una conexión colgada no bloquee la cola. */
function aTiempo(promesa) {
  let t;
  const limite = new Promise((_, no) => { t = setTimeout(() => no(new Error('La nube tardó demasiado en responder.')), ESPERA_NUBE); });
  return Promise.race([promesa, limite]).finally(() => clearTimeout(t));
}

/** Cambia el almacén (local o Firestore) y recarga la lista. */
export function usarAlmacen(almacen, uid = null) {
  sesion = nuevaSesion(almacen, uid);
  return cargar();
}

/** Carga los programas desde el almacén actual. Si falla, `errorDeCarga` dice por qué. */
export function cargar() {
  const s = sesion, rehacer = [];
  s.lecturas.add(rehacer);
  const leida = cola.then(async () => {
    if (s !== sesion) return;
    const leidos = await aTiempo(s.almacen.listar(s.uid));
    const mios = new Map(s.lista.filter(p => s.fallidos.has(p.id)).map(p => [p.id, p]));
    const antes = s.confirmados;
    s.confirmados = new Map(leidos.map(p => [p.id, structuredClone(p)]));
    // Lo que no se pudo guardar solo existe aquí. Conserva su base anterior para que
    // el reintento no confunda un cambio hecho en otro dispositivo con uno propio.
    for (const id of mios.keys()) antes.has(id) ? s.confirmados.set(id, antes.get(id)) : s.confirmados.delete(id);
    s.fallidos = new Set(mios.keys());
    const base = [...leidos.filter(p => !mios.has(p.id)), ...mios.values()];
    s.lista = rehacer.reduce((lista, cambio) => cambio(lista), base);
    s.error = null;
  }).catch(err => {
    console.error(err);
    s.error = mensajeNube(err);
  }).finally(() => s.lecturas.delete(rehacer));
  cola = leida;
  return leida;
}

/** Mensaje del último fallo al cargar, o null. Distingue "no hay programas" de "no se pudieron leer". */
export const errorDeCarga = () => sesion.error;

/** Cambia la copia en memoria. `cambio` recibe la lista y devuelve otra, sin alterar la anterior. */
function enMemoria(cambio) {
  sesion.lista = cambio(sesion.lista);
  sesion.lecturas.forEach(rehacer => rehacer.push(cambio));
}

/**
 * Pone una escritura del programa `id` en la cola de la sesión actual.
 * La promesa da true si se guardó; si falla, avisa y da false.
 */
function escribir(id, operacion) {
  const s = sesion;
  enCola++;
  const hecha = cola.then(() => aTiempo(operacion(s))).then(() => {
    s.fallidos.delete(id);
    return true;
  }, err => {
    console.error(err);
    s.fallidos.add(id);
    toast(`No se pudo sincronizar: ${mensajeNube(err)}`);
    return false;
  }).finally(() => { enCola--; });
  cola = hecha;
  return hecha;
}

/** Espera a que terminen las operaciones pendientes, hasta `ms` milisegundos. */
export const sincronizado = (ms = 5000) => Promise.race([cola, new Promise(r => setTimeout(r, ms))]);

/** Indica si quedan cambios sin confirmar. */
export const hayPendientes = () => enCola > 0;

/** Indica si el último cambio del programa `id` no se pudo guardar. */
export const falloAlGuardar = id => sesion.fallidos.has(id);

/** Cuenta a la que pertenecen los programas cargados; null en modo invitado. */
export const cuenta = () => sesion.uid;

/** Todos los programas (copia en memoria). */
export const todos = () => sesion.lista;

/** Busca un programa por id. */
export const buscar = id => sesion.lista.find(p => p.id === id);

/**
 * Guarda lo que el programa `id` tiene de distinto frente a lo confirmado. Así un
 * reintento incluye lo que falló antes, y no se pisa lo que cambió en otro dispositivo.
 */
function persistir(id) {
  return escribir(id, async s => {
    // Se lee al llegar el turno: una recarga pudo traer campos más nuevos.
    const prog = structuredClone(s.lista.find(p => p.id === id));
    if (!prog) return; // se eliminó mientras esperaba
    const base = s.confirmados.get(id);
    if (!base) await s.almacen.guardar(prog, s.uid);
    else {
      const cambios = diferencias(prog, base);
      if (Object.keys(cambios).length) await s.almacen.actualizar(id, cambios, base, s.uid);
    }
    s.confirmados.set(id, prog);
  });
}

/** Agrega un programa nuevo. La promesa dice si quedó guardado. */
export function crear(prog) {
  enMemoria(lista => [...lista, prog]);
  return persistir(prog.id);
}

/** Aplica `cambios` a un programa existente y lo persiste. La promesa dice si quedó guardado. */
export async function actualizar(id, cambios) {
  if (!buscar(id)) return false;
  enMemoria(lista => lista.map(p => p.id === id ? {...p, ...cambios} : p));
  return persistir(id);
}

/** Elimina un programa. La promesa dice si quedó eliminado. */
export function eliminar(id) {
  enMemoria(lista => lista.filter(p => p.id !== id));
  return escribir(id, async s => {
    await s.almacen.eliminar(id, s.uid);
    s.confirmados.delete(id);
  });
}
