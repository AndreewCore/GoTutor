/** Lo común de las pruebas contra los emuladores: cargar los módulos del frontend y entrar con una cuenta. */
import {fileURLToPath} from 'node:url';
import {createServer} from 'vite';

Object.assign(process.env, {
  VITE_FIREBASE_API_KEY:'demo', VITE_FIREBASE_AUTH_DOMAIN:'demo-gotutor.firebaseapp.com',
  VITE_FIREBASE_PROJECT_ID:'demo-gotutor', VITE_FIREBASE_APP_ID:'demo', VITE_FIREBASE_EMULADOR:'1'
});

/** Servidor de Vite que carga los módulos de src/ tal como los recibe el navegador. */
export const montar = () => createServer({
  root:fileURLToPath(new URL('../..', import.meta.url)), appType:'custom', logLevel:'error',
  server:{middlewareMode:true, ws:false}, optimizeDeps:{noDiscovery:true},
  // La versión de Firebase para Node no incluye la ventana de Google: se carga la del navegador.
  ssr:{noExternal:[/firebase/], resolve:{conditions:['browser', 'module', 'import', 'default']}}
});

/** Entra como un usuario de Google inventado (el emulador acepta tokens sin firma) y da su uid. */
export async function entrarCon({auth, A}, sub) {
  const token = JSON.stringify({sub, email:`${sub}@example.com`, email_verified:true});
  return (await A.signInWithCredential(auth, A.GoogleAuthProvider.credential(token))).user.uid;
}

/** Nombre completo de la raíz de los documentos. */
export const RAIZ = 'projects/demo-gotutor/databases/(default)/documents';

/** Llama a la API REST del emulador de Firestore con un token, sujeto a las reglas. `ruta` es un documento o `:método`. */
export const comoDueno = (ruta, token, opciones = {}) => fetch(`http://127.0.0.1:8080/v1/${RAIZ}${ruta.startsWith(':') ? '' : '/'}${ruta}`, {
  ...opciones, headers:{Authorization:`Bearer ${token}`, 'Content-Type':'application/json'}
});

/** Lo mismo como administrador, sin pasar por las reglas. */
export const comoAdmin = (ruta, opciones) => comoDueno(ruta, 'owner', opciones);
