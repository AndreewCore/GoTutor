/**
 * Conexión con Firebase (Auth con Google + Firestore).
 *
 * El SDK se descarga solo cuando hace falta: quien usa el modo invitado no lo
 * carga ni se conecta a Firebase. Con VITE_FIREBASE_EMULADOR=1, y solo en
 * desarrollo, se usan los emuladores locales de firebase.json.
 */

const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID
};

let conexion = null;

/** Indica si hay credenciales en el entorno (si no, se usa el modo invitado). */
export const firebaseConfigurado = () => Object.values(config).every(Boolean);

/** Descarga el SDK y abre la app de Firebase. */
async function abrir() {
  const [{initializeApp}, A, F] = await Promise.all([
    import('firebase/app'), import('firebase/auth'), import('firebase/firestore/lite')
  ]);
  const app = initializeApp(config);
  const auth = A.initializeAuth(app, {
    persistence:[A.indexedDBLocalPersistence, A.browserLocalPersistence],
    // Aquí y no en signInWithPopup: Safari bloquea la ventana si esto se carga después del clic.
    popupRedirectResolver:A.browserPopupRedirectResolver
  });
  auth.languageCode = 'es';
  const db = F.getFirestore(app);
  if (import.meta.env.DEV && import.meta.env.VITE_FIREBASE_EMULADOR === '1') {
    A.connectAuthEmulator(auth, 'http://127.0.0.1:9099', {disableWarnings:true});
    F.connectFirestoreEmulator(db, '127.0.0.1', 8080);
  }
  return {auth, db, A, F};
}

/**
 * Devuelve {auth, db, A, F}: las dos conexiones y los módulos del SDK (A de
 * Auth, F de Firestore). La primera llamada los descarga; si falla, se puede reintentar.
 */
export function conectar() {
  if (!firebaseConfigurado()) return Promise.reject(new Error('Falta configurar Firebase en .env.local'));
  conexion ??= abrir().catch(err => {
    console.error(err);
    conexion = null;
    throw new Error('No se pudo cargar el inicio de sesión. Revisa tu conexión y recarga la página.');
  });
  return conexion;
}

/** Abre la ventana de Google y devuelve el usuario de Firebase. */
export async function iniciarSesionGoogle() {
  const {auth, A} = await conectar();
  const proveedor = new A.GoogleAuthProvider();
  // En un equipo compartido no se debe entrar directo con la última cuenta usada.
  proveedor.setCustomParameters({prompt:'select_account'});
  return (await A.signInWithPopup(auth, proveedor)).user;
}

/** Cierra la sesión de Firebase. */
export async function cerrarSesionGoogle() {
  const {auth, A} = await conectar();
  await A.signOut(auth);
}

/** Lo que Firebase guarda de la cuenta actual, para que el usuario pueda descargarlo. */
export async function datosDeCuenta() {
  const u = (await conectar()).auth.currentUser;
  return {
    uid:u.uid, nombre:u.displayName, correo:u.email, foto:u.photoURL,
    creada:u.metadata.creationTime, ultimoIngreso:u.metadata.lastSignInTime
  };
}

/** Vuelve a pedir la cuenta de Google, que Firebase exige antes de eliminarla. Devuelve su usuario. */
export async function confirmarIdentidad() {
  const {auth, A} = await conectar();
  return (await A.reauthenticateWithPopup(auth.currentUser, new A.GoogleAuthProvider())).user;
}

/**
 * Elimina la cuenta `usuario` y cierra la sesión. Sus programas se borran aparte y
 * antes. No se usa la sesión actual: otra pestaña pudo entrar con otra cuenta.
 */
export async function eliminarUsuario(usuario) {
  const {A} = await conectar();
  await A.deleteUser(usuario);
}

/**
 * Token que identifica a la sesión ante el servidor, o null si no hay sesión o no
 * se pudo obtener. El SDK lo renueva al vencer; `renovar` pide uno nuevo ya.
 */
export async function tokenDeSesion(renovar = false) {
  try {
    const {auth} = await conectar();
    return await (auth.currentUser?.getIdToken(renovar) ?? null);
  } catch (err) {
    console.error(err);
    return null;
  }
}

/**
 * Llama a `cb(usuario | null)` con la sesión recuperada y cada vez que cambia,
 * también desde otra pestaña. Termina cuando ya se sabe si había una sesión.
 */
export async function observarSesion(cb) {
  const {auth, A} = await conectar();
  A.onAuthStateChanged(auth, cb);
  await auth.authStateReady();
}
