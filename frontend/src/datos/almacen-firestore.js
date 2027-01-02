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

/** Progreso del curso de la cuenta `uid`. Lo escribe el servidor; aquí solo se lee y se borra. */
const progreso = (F, db, uid) => F.doc(db, 'usuarios', uid, 'curso', 'progreso');

/** Progreso de la cuenta `uid`: {retos, casos}, cada uno {id: fecha ISO}. Vacíos si aún no hay nada. */
export async function leerProgreso(uid) {
  const {db, F} = await conectar();
  const {retos = {}, casos = {}} = (await F.getDoc(progreso(F, db, uid))).data() || {};
  const conFechas = mapa => Object.fromEntries(Object.entries(mapa).map(([id, fecha]) => [id, fecha.toDate().toISOString()]));
  return {retos:conFechas(retos), casos:conFechas(casos)};
}

/** Elimina un programa del usuario `uid`. */
export async function eliminar(id, uid) {
  const {db, F} = await conectar();
  await F.deleteDoc(F.doc(db, 'usuarios', uid, 'guardados', id));
}

/** Marca que hace que las reglas rechacen programas nuevos mientras se elimina la cuenta. */
const marca = (F, db, uid) => F.doc(db, 'usuarios', uid, 'estado', 'eliminacion');

/** Espera una escritura de la marca; si se rechaza, la operación es de otro dispositivo. */
const conMarca = escritura => escritura.catch(err => {
  if (!['permission-denied', 'not-found'].includes(err.code)) throw err;
  throw new Error('Tu cuenta ya se está eliminando desde otra pestaña o dispositivo. Espera unos minutos.');
});

/**
 * Deja de aceptar programas en la cuenta, antes de eliminarla: otra pestaña puede
 * tener escrituras pendientes, y su sesión dura hasta una hora. `operacion`
 * identifica a quien la cierra; falla si la está eliminando otro dispositivo.
 */
export async function cerrarCuenta(uid, operacion) {
  const {db, F} = await conectar();
  await conMarca(F.setDoc(marca(F, db, uid), {desde:F.serverTimestamp(), por:operacion, nueva:true}));
}

/**
 * Vuelve a aceptar programas, si fue `operacion` la que cerró la cuenta y no se pudo
 * eliminar. El servidor tarda dos horas más en volver a guardar progreso (firestore.rules).
 */
export async function reabrirCuenta(uid, operacion) {
  const {db, F} = await conectar();
  const ref = marca(F, db, uid);
  await F.runTransaction(db, async t => {
    if ((await t.get(ref)).data()?.por === operacion) t.update(ref, {desde:F.serverTimestamp(), nueva:false, reabierta:true});
  });
}

/**
 * Elimina el progreso y todos los programas de la cuenta `uid`, que `operacion` cerró antes. Al
 * terminar, la marca está recién renovada: falta eliminar el usuario.
 */
export async function eliminarTodo(uid, operacion) {
  const {db, F} = await conectar();
  const programas = F.query(F.collection(db, 'usuarios', uid, 'guardados'), F.limit(MAX_LOTE - 2));
  // Hasta leer vacío, porque un lote tiene un máximo.
  for (;;) {
    const {docs} = await F.getDocs(programas);
    const lote = F.writeBatch(db);
    // En el mismo lote, que es todo o nada: si esta pestaña estuvo suspendida y perdió
    // la marca, no borra nada. Las reglas no dejan tomarla de nuevo con `nueva:false`.
    lote.update(marca(F, db, uid), {desde:F.serverTimestamp(), por:operacion, nueva:false, reabierta:false});
    lote.delete(progreso(F, db, uid));
    docs.forEach(d => lote.delete(d.ref));
    await conMarca(lote.commit());
    if (!docs.length) return;
  }
}
