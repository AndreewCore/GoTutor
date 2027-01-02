/**
 * Progreso del curso de la cuenta con sesión, leído una vez y guardado en memoria.
 *
 * Es solo una copia para mostrarlo: lo escribe el servidor, que es quien califica.
 */
import {usuarioActual} from '../auth.js';
import * as almacen from './almacen-firestore.js';

// Otro dispositivo pudo avanzar, pero cada lectura gasta cuota.
const VIGENCIA = 5 * 60 * 1000;

/** @type {{uid: string|null, leido: number, fallo: boolean, retos: object, casos: object}} */
let actual = {uid:null, leido:0, fallo:false, retos:{}, casos:{}};

/** Progreso de la sesión actual: {retos, casos, fallo}. Vacío para un invitado. */
export function progreso() {
  const {uid} = usuarioActual();
  return uid && actual.uid === uid ? actual : {retos:{}, casos:{}, fallo:false};
}

/** Dice si hay que leerlo de la nube. Un invitado no tiene. */
export function faltaProgreso() {
  const {uid} = usuarioActual();
  return !!uid && (actual.uid !== uid || Date.now() - actual.leido > VIGENCIA);
}

// Lectura en curso: {uid, promesa}. Cambiar de vista mientras tanto no debe empezar otra.
let leyendo = null;

/** Lo lee de la nube. Si no se puede, conserva lo que había y lo indica en `fallo`. */
export function cargarProgreso() {
  const {uid} = usuarioActual();
  if (!uid) return Promise.resolve();
  if (leyendo?.uid !== uid) {
    const esta = {uid, promesa:leer(uid).finally(() => { if (leyendo === esta) leyendo = null; })};
    leyendo = esta;
  }
  return leyendo.promesa;
}

/** Hace la lectura de la cuenta `uid`. */
async function leer(uid) {
  const previo = progreso();
  const leido = await almacen.leerProgreso(uid).catch(err => { console.error(err); return null; });
  // La sesión pudo cambiar mientras se leía.
  if (usuarioActual().uid !== uid) return;
  // Lo anotado durante la lectura puede no venir en ella.
  const {retos, casos} = progreso();
  actual = {
    uid, leido:Date.now(), fallo:!leido,
    retos:{...previo.retos, ...retos, ...leido?.retos}, casos:{...previo.casos, ...casos, ...leido?.casos}
  };
}

/** Obliga a leerlo de nuevo la próxima vez. */
export const olvidarProgreso = () => { actual.leido = 0; };

/** Refleja lo que el servidor acaba de guardar en la cuenta `uid`; `campo` es 'retos' o 'casos'. */
export function anotar(uid, campo, id) {
  if (!uid || usuarioActual().uid !== uid) return;
  // Sin haber leído el resto, `leido: 0` hace que se lea al entrar al curso.
  if (actual.uid !== uid) actual = {uid, leido:0, fallo:false, retos:{}, casos:{}};
  actual[campo][id] ??= new Date().toISOString();
}
