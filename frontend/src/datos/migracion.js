/** Paso de los programas del modo invitado a la cuenta de Google. */
import * as almacenFirestore from './almacen-firestore.js';
import * as almacenLocal from './almacen-local.js';
import {errorDeConflicto} from './conflicto.js';
import {semilla} from './semilla.js';
import {nuevoId} from '../util.js';

/** Lo que el alumno escribió, para comparar con la muestra original. */
const contenido = p => JSON.stringify([p.name, p.notes || '', p.files.map(f => [f.name, f.code])]);

/** Programas de este navegador que vale la pena pasar: se omiten las muestras sin cambios. */
export async function porPasar() {
  const muestras = new Map(semilla().map(s => [s.id, contenido(s)]));
  return (await almacenLocal.listar()).filter(p => muestras.get(p.id) !== contenido(p));
}

/**
 * Pasa los programas locales a la cuenta `uid`. Cada uno se borra del navegador
 * solo después de quedar en la nube. Devuelve {pasados, fallidos, error, ids}, con
 * el id que recibió en la cuenta cada programa pasado.
 */
export async function pasar(uid) {
  const programas = await porPasar();
  const r = {pasados:0, fallidos:0, error:null, ids:new Map()};
  for (const p of programas) {
    // Las muestras tienen el mismo id en todos los navegadores: sin uno nuevo se pisarían entre sí.
    const id = nuevoId();
    try {
      await almacenFirestore.guardar({...p, id, name:p.name.slice(0, 80)}, uid);
      // Otra pestaña pudo editarlo durante la subida: esa versión todavía no está en la nube.
      const actual = (await almacenLocal.listar()).find(x => x.id === p.id);
      if (actual && contenido(actual) !== contenido(p)) throw errorDeConflicto();
      await almacenLocal.eliminar(p.id);
      r.ids.set(p.id, id);
      r.pasados++;
    } catch (err) {
      r.fallidos++;
      r.error = err;
    }
  }
  return r;
}
