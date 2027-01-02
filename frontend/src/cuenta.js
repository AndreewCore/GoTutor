/** Entrar y salir de la cuenta de Google, y qué almacén corresponde a cada sesión. */
import * as almacenFirestore from './datos/almacen-firestore.js';
import * as almacenLocal from './datos/almacen-local.js';
import * as G from './datos/guardados.js';
import * as local from './datos/local.js';
import {porPasar, pasar} from './datos/migracion.js';
import {fijarUsuario, usuarioActual} from './auth.js';
import {renderBar} from './barra.js';
import {persistDraft, st} from './estado.js';
import {closeModal, openModal, toast} from './interfaz.js';
import {
  cerrarSesionGoogle, conectar, confirmarIdentidad, datosDeCuenta, eliminarUsuario, firebaseConfigurado, iniciarSesionGoogle, observarSesion
} from './nube/firebase.js';
import {esCancelacion, mensajeNube} from './nube/errores.js';
import {route} from './router.js';
import {descargar, esc, nuevoId, plural} from './util.js';

// Recuerda que aquí hubo una sesión, para no descargar Firebase a quien nunca la inició.
const SESION_KEY = 'gotutor.sesion';
const ESPERA_INICIO = 8000;

let observando = null;
let turno = Promise.resolve();

/** Ajusta el perfil y los guardados a la sesión `u` (null: invitado). */
async function aplicar(u) {
  local.set(SESION_KEY, !!u);
  if ((u ? u.uid : null) === usuarioActual().uid) return;
  fijarUsuario(u);
  // Un diálogo abierto hablaba de los programas de la sesión anterior.
  closeModal();
  await (u ? G.usarAlmacen(almacenFirestore, u.uid) : G.usarAlmacen(almacenLocal));
  // En Documentación, route() solo se desplaza y no redibuja la barra.
  renderBar();
  route();
}

/** Aplica los cambios de sesión de uno en uno: cargar la lista toma tiempo y podrían cruzarse. */
function cambiarSesion(u) {
  turno = turno.then(() => aplicar(u)).catch(err => console.error(err));
  return turno;
}

/** Empieza a seguir la sesión, una sola vez. */
function observar() {
  observando ??= observarSesion(cambiarSesion).catch(err => { observando = null; throw err; });
  return observando;
}

/** Descarga Firebase al abrir el menú, para que el clic en "Iniciar sesión" abra la ventana sin demora. */
export const precalentar = () => { if (firebaseConfigurado()) conectar().catch(() => {}); };

/** Recupera la sesión de una visita anterior. Sin conexión, la página abre como invitado. */
export async function recuperarSesion() {
  if (!firebaseConfigurado() || !local.get(SESION_KEY, false)) return;
  const limite = new Promise((_, no) => setTimeout(() => no(new Error('Firebase tardó demasiado')), ESPERA_INICIO));
  try {
    await Promise.race([observar().then(() => turno), limite]);
  } catch (err) {
    console.error(err);
    toast('No se pudo recuperar tu sesión. Revisa tu conexión y recarga la página.');
  }
}

/** Inicia sesión con Google y ofrece pasar a la cuenta los programas de este navegador. */
export async function entrar() {
  try {
    // Ambas esperas ya están resueltas si el menú precargó Firebase.
    const entrada = iniciarSesionGoogle();
    await cambiarSesion(await entrada);
    await observar();
    toast(`Hola, ${usuarioActual().name}`);
  } catch (err) {
    if (!esCancelacion(err)) toast(mensajeNube(err), 'Sesión');
    return;
  }
  if ((await porPasar()).length) ofrecerPaso();
}

/** Cierra la sesión; si hay cambios que no llegaron a la cuenta, primero pregunta. */
export async function salir() {
  // Después de salir, una escritura pendiente ya no tendría permiso.
  if (await G.sincronizado()) return cerrar();
  openModal({
    title:'Hay cambios sin guardar',
    body:'<p>Algunos cambios todavía no llegan a tu cuenta. Si cierras la sesión ahora, se perderán.</p>',
    actions:[
      {label:'Cerrar sesión y perderlos', cls:'danger', run:() => { closeModal(); cerrar(); }},
      {label:'Seguir aquí', cls:'primary', submit:true, run:closeModal}
    ]
  });
}

/** Cierra la sesión y vuelve a los guardados de este navegador. */
async function cerrar() {
  try {
    await cerrarSesionGoogle();
    await cambiarSesion(null);
  } catch (err) {
    toast(mensajeNube(err), 'Sesión');
  }
}

/** Pregunta si se pasan a la cuenta los programas del modo invitado. */
export async function ofrecerPaso() {
  const n = (await porPasar()).length;
  const {uid} = usuarioActual();
  if (!n) { toast('No hay programas de este navegador por pasar'); return; }
  openModal({
    title:'Pasar tus programas a tu cuenta',
    body:`<p>En este navegador hay ${plural(n, 'programa guardado', 'programas guardados')} sin cuenta. Si ${n === 1 ? 'lo pasas, lo verás' : 'los pasas, los verás'} en cualquier dispositivo y ${n === 1 ? 'dejará' : 'dejarán'} de estar en el modo invitado.</p>
      <p>Si no ${n === 1 ? 'es tuyo, déjalo' : 'son tuyos, déjalos'} aquí. Puedes hacerlo después desde el menú de tu perfil.</p>`,
    actions:[
      {label:'Ahora no', cls:'ghost', run:closeModal},
      {label:n === 1 ? 'Pasar programa' : `Pasar ${n} programas`, cls:'primary', submit:true, run:() => { closeModal(); pasarProgramas(uid); }}
    ]
  });
}

/** Pasa los programas a la cuenta `uid`, la que vio la pregunta, y muestra el resultado. */
async function pasarProgramas(uid) {
  if (!uid || uid !== usuarioActual().uid) { toast('La sesión cambió: no se pasó ningún programa'); return; }
  toast('Pasando programas…');
  let mensaje;
  try {
    const r = await pasar(uid);
    const d = st.draft;
    if (!d.savedUid && r.ids.has(d.savedId)) {
      d.savedId = r.ids.get(d.savedId);
      d.savedUid = uid;
      persistDraft();
    }
    mensaje = r.fallidos
      ? `${plural(r.fallidos, 'programa sigue', 'programas siguen')} en este navegador: ${mensajeNube(r.error)}`
      : plural(r.pasados, 'programa pasado a tu cuenta', 'programas pasados a tu cuenta');
  } catch (err) {
    mensaje = mensajeNube(err);
  }
  await recargar();
  toast(mensaje);
}

/** Vuelve a leer los guardados de la sesión actual y redibuja la vista. */
export async function recargar() {
  await G.sincronizado();
  await G.cargar();
  route();
}

/** Descarga un JSON con los datos de la cuenta, sus programas y su progreso, leídos de la nube. */
export async function descargarDatos() {
  const {uid} = usuarioActual();
  try {
    const completo = await G.sincronizado();
    const [cuenta, programas, curso] = await Promise.all([datosDeCuenta(), almacenFirestore.listar(uid), almacenFirestore.leerProgreso(uid)]);
    // La sesión pudo cambiar durante la lectura, y la descarga quedaría a la vista de otra persona.
    if (usuarioActual().uid !== uid) { toast('La sesión cambió: no se descargó nada'); return; }
    const fecha = new Date().toISOString();
    descargar(`gotutor-datos-${fecha.slice(0, 10)}.json`, JSON.stringify({exportado:fecha, cuenta, programas, curso}, null, 2), 'application/json');
    if (!completo) toast('La descarga no incluye los cambios que aún no se guardan en tu cuenta');
  } catch (err) {
    toast(mensajeNube(err));
  }
}

/** Explica qué se borra y pide confirmación para eliminar la cuenta. */
export function ofrecerEliminar() {
  const {uid} = usuarioActual();
  openModal({
    title:'Eliminar tu cuenta',
    body:`<p>Se borrarán de la nube todos tus programas, con sus notas, tu progreso en el curso y tu cuenta de GoTutor. No se puede deshacer. Tu cuenta de Google no cambia.</p>
      <p>Google te pedirá confirmar que eres tú. El borrador de Análisis libre se queda en este navegador.</p>`,
    actions:[
      {label:'Cancelar', cls:'ghost', run:closeModal},
      {label:'Descargar mis datos', run:descargarDatos},
      {label:'Eliminar cuenta', cls:'danger', submit:true, run:() => { closeModal(); eliminarCuenta(uid); }}
    ]
  });
}

/** Elimina los programas y el progreso, y después la cuenta `uid`: al revés, ya no habría permiso para borrarlos. */
async function eliminarCuenta(uid) {
  if (uid !== usuarioActual().uid) return;
  const operacion = nuevoId();
  let empezo = false;
  try {
    const usuario = await confirmarIdentidad();
    toast('Eliminando tu cuenta…');
    try {
      await almacenFirestore.cerrarCuenta(uid, operacion);
      empezo = true;
      await almacenFirestore.eliminarTodo(uid, operacion);
      await eliminarUsuario(usuario);
    } catch (err) {
      await almacenFirestore.reabrirCuenta(uid, operacion).catch(console.error);
      throw err;
    }
  } catch (err) {
    if (esCancelacion(err)) return;
    await recargar();
    if (empezo) avisarIncompleta(uid, err);
    else toast(mensajeNube(err), 'Sesión');
    return;
  }
  await cambiarSesion(null);
  const d = st.draft;
  if (d.savedUid === uid) {
    Object.assign(d, {savedId:null, savedUid:null, savedFiles:null, dirty:true});
    persistDraft();
  }
  route();
  toast('Tu cuenta se eliminó');
}

/** La eliminación se cortó a la mitad: dice qué pudo perderse y deja reintentar. */
function avisarIncompleta(uid, err) {
  openModal({
    title:'Tu cuenta no se eliminó del todo',
    body:`<p>${esc(mensajeNube(err))}</p><p>Tu progreso en el curso y algunos de tus programas, o todos, ya pudieron borrarse. En Guardados están los que quedan. Reintenta para terminar.</p>`,
    actions:[
      {label:'Dejarlo así', cls:'ghost', run:closeModal},
      {label:'Reintentar', cls:'danger', submit:true, run:() => { closeModal(); eliminarCuenta(uid); }}
    ]
  });
}
