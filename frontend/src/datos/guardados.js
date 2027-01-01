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
 * sucios:      id -> número de su último cambio sin confirmar, pendiente o fallido.
 * fallidos:    de los anteriores, los que ya se intentaron guardar sin éxito.
 * eliminados:  ids que se quitaron aquí; una lectura en curso no debe revivirlos.
 */
const nuevaSesion = (almacen, uid) => ({
  almacen, uid, lista:[], error:null, confirmados:new Map(), sucios:new Map(), fallidos:new Set(), eliminados:new Set()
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
  const s = sesion;
  cola = cola.then(async () => {
    if (s !== sesion) return;
    const leidos = (await aTiempo(s.almacen.listar(s.uid))).filter(p => !s.eliminados.has(p.id));
    // Un programa con cambios sin confirmar se queda como está, junto con su base: así
    // el guardado nota si lo mismo cambió, o se eliminó, en otro dispositivo.
    const mios = s.lista.filter(p => s.sucios.has(p.id));
    const ajenos = leidos.filter(p => !s.sucios.has(p.id));
    const bases = mios.filter(p => s.confirmados.has(p.id)).map(p => [p.id, s.confirmados.get(p.id)]);
    s.confirmados = new Map([...ajenos.map(p => [p.id, structuredClone(p)]), ...bases]);
    s.lista = [...ajenos, ...mios];
    s.error = null;
  }).catch(err => {
    console.error(err);
    s.error = mensajeNube(err);
  });
  return cola;
}

/** Mensaje del último fallo al cargar, o null. Distingue "no hay programas" de "no se pudieron leer". */
export const errorDeCarga = () => sesion.error;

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

/**
 * Espera las operaciones pendientes, hasta `ms` milisegundos. Da true si todo lo
 * que hay en memoria quedó guardado.
 */
export async function sincronizado(ms = 5000) {
  const s = sesion;
  await Promise.race([cola, new Promise(r => setTimeout(r, ms))]);
  return s === sesion && !hayPendientes();
}

/** Indica si hay cambios que solo están en memoria, en camino o porque fallaron. */
export const hayPendientes = () => enCola > 0 || sesion.sucios.size > 0;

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
  const cambio = (sesion.sucios.get(id) || 0) + 1;
  sesion.sucios.set(id, cambio);
  return escribir(id, async s => {
    const prog = structuredClone(s.lista.find(p => p.id === id));
    if (!prog) return; // se eliminó aquí mientras esperaba
    const base = s.confirmados.get(id);
    if (!base) await s.almacen.guardar(prog, s.uid);
    else {
      const cambios = diferencias(prog, base);
      if (Object.keys(cambios).length) await s.almacen.actualizar(id, cambios, base, s.uid);
    }
    s.confirmados.set(id, prog);
    if (s.sucios.get(id) === cambio) s.sucios.delete(id);
  });
}

/** Agrega un programa nuevo. La promesa dice si quedó guardado. */
export function crear(prog) {
  sesion.lista = [...sesion.lista, prog];
  return persistir(prog.id);
}

/** Aplica `cambios` a un programa existente y lo persiste. La promesa dice si quedó guardado. */
export async function actualizar(id, cambios) {
  if (!buscar(id)) return false;
  sesion.lista = sesion.lista.map(p => p.id === id ? {...p, ...cambios} : p);
  return persistir(id);
}

/** Elimina un programa. La promesa dice si quedó eliminado; si no, vuelve a aparecer al recargar. */
export async function eliminar(id) {
  const s = sesion;
  s.lista = s.lista.filter(p => p.id !== id);
  s.sucios.delete(id);
  s.eliminados.add(id);
  const ok = await escribir(id, async () => {
    await s.almacen.eliminar(id, s.uid);
    s.confirmados.delete(id);
  });
  if (!ok) { s.eliminados.delete(id); s.fallidos.delete(id); }
  return ok;
}
