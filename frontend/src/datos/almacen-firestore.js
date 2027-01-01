/**
 * Almacén de programas en Cloud Firestore, uno por usuario de Google.
 * Misma interfaz que almacen-local.js.
 *
 * Estructura: usuarios/{uid}/guardados/{id} = {name, files:[{name, code}], notes, created, updated}
 * Quién puede leer y escribir, y qué campos se aceptan, está en /firestore.rules.
 */
import {conectar} from '../nube/firebase.js';

/** Devuelve los programas del usuario `uid`. */
export async function listar(uid) {
  const {db, F} = await conectar();
  const docs = await F.getDocs(F.collection(db, 'usuarios', uid, 'guardados'));
  return docs.docs.map(d => ({...d.data(), id:d.id}));
}

/** Crea o reemplaza un programa del usuario `uid`. */
export async function guardar({id, name, files, notes, created, updated}, uid) {
  const {db, F} = await conectar();
  await F.setDoc(F.doc(db, 'usuarios', uid, 'guardados', id), {
    name, files:files.map(f => ({name:f.name, code:f.code})), notes:notes || '', created, updated
  });
}

/** Elimina un programa del usuario `uid`. */
export async function eliminar(id, uid) {
  const {db, F} = await conectar();
  await F.deleteDoc(F.doc(db, 'usuarios', uid, 'guardados', id));
}
