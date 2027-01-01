/**
 * Almacén de programas en Cloud Firestore, uno por usuario de Google.
 * Misma interfaz que almacen-local.js.
 *
 * Estructura: usuarios/{uid}/guardados/{id} = {name, files:[{name, code}], notes, created, updated}
 * Quién puede leer y escribir, y qué campos se aceptan, está en /firestore.rules.
 */
import {comprobar, diferencias} from './conflicto.js';
import {conectar} from '../nube/firebase.js';

/** Escrituras que Firestore acepta en un lote. */
const MAX_LOTE = 500;

/** Devuelve los programas del usuario `uid`. */
export async function listar(uid) {
  const {db, F} = await conectar();
  const docs = await F.getDocs(F.collection(db, 'usuarios', uid, 'guardados'));
  return docs.docs.map(d => ({...d.data(), id:d.id}));
}

/** Solo los campos que aceptan las reglas; los programas locales pueden traer otros. */
const aDocumento = ({name, files, notes, created, updated}) => ({
  name, files:files.map(f => ({name:f.name, code:f.code})), notes:notes || '', created, updated
});

/** Crea o reemplaza un programa del usuario `uid`. */
export async function guardar(prog, uid) {
  const {db, F} = await conectar();
  await F.setDoc(F.doc(db, 'usuarios', uid, 'guardados', prog.id), aDocumento(prog));
}

/**
 * Crea un programa sin reemplazar nunca otro. Da false si el id ya lo usa uno con
 * distinto contenido; si es el mismo, un intento anterior ya lo había creado.
 */
export async function crear(prog, uid) {
  const {db, F} = await conectar();
  const ref = F.doc(db, 'usuarios', uid, 'guardados', prog.id), nuevo = aDocumento(prog);
  return F.runTransaction(db, async t => {
    const actual = (await t.get(ref)).data();
    if (actual) return !Object.keys(diferencias(nuevo, actual)).length;
    t.set(ref, nuevo);
    return true;
  });
}

/** Cambia solo los campos de `cambios`; falla si en otro dispositivo ya no valen lo que en `base`. */
export async function actualizar(id, cambios, base, uid) {
  const {db, F} = await conectar();
  const ref = F.doc(db, 'usuarios', uid, 'guardados', id);
  await F.runTransaction(db, async t => {
    comprobar((await t.get(ref)).data(), base, cambios);
    t.update(ref, cambios);
  });
}

/** Elimina un programa del usuario `uid`. */
export async function eliminar(id, uid) {
  const {db, F} = await conectar();
  await F.deleteDoc(F.doc(db, 'usuarios', uid, 'guardados', id));
}

/** Elimina todos los programas del usuario `uid`. */
export async function eliminarTodo(uid) {
  const {db, F} = await conectar();
  const programas = F.query(F.collection(db, 'usuarios', uid, 'guardados'), F.limit(MAX_LOTE));
  // Por lotes, y hasta leer vacío: otra pestaña pudo guardar algo mientras tanto.
  for (;;) {
    const {docs} = await F.getDocs(programas);
    if (!docs.length) return;
    const lote = F.writeBatch(db);
    docs.forEach(d => lote.delete(d.ref));
    await lote.commit();
  }
}
