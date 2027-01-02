/** Cliente de la API Flask (backend/app.py). */
import {usuarioActual} from './auth.js';
import {anotar} from './datos/progreso.js';
import {tokenDeSesion} from './nube/firebase.js';

const SIN_SERVIDOR = 'No se pudo conectar con el analizador. ¿Está corriendo el servidor Flask?';

/** Envía una petición, con el token de la sesión si la hay. Sin `cuerpo`, es un GET. */
function enviar(ruta, cuerpo, token) {
  return fetch(ruta, {
    method:cuerpo ? 'POST' : 'GET',
    headers:{...(cuerpo && {'Content-Type':'application/json'}), ...(token && {Authorization:`Bearer ${token}`})},
    ...(cuerpo && {body:JSON.stringify(cuerpo)})
  });
}

/**
 * Hace una petición y devuelve {data, res}. Lanza un error con un mensaje para el
 * alumno y el código HTTP en `status`. Con `sesion`, va a nombre de la cuenta.
 */
async function pedir(ruta, cuerpo, {sesion = false} = {}) {
  let res;
  try {
    res = await enviar(ruta, cuerpo, sesion && !usuarioActual().invitado ? await tokenDeSesion() : null);
    if (sesion && res.status === 401) {
      // El token pudo vencer justo en el camino. Sin uno nuevo se deja el 401: repetir
      // sin token pasaría por invitado y ocultaría que la sesión ya no sirve.
      const nuevo = await tokenDeSesion(true);
      if (nuevo) res = await enviar(ruta, cuerpo, nuevo);
    }
  } catch {
    throw new Error(SIN_SERVIDOR);
  }
  // El servidor web puede cortar un archivo enorme antes de Flask, y entonces no hay JSON.
  if (res.status === 413) throw new Error('El archivo es demasiado grande para analizarlo.');
  // Un 502/504 del proxy de Vite llega sin JSON cuando Flask está apagado.
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) throw Object.assign(new Error(data?.error || SIN_SERVIDOR), {status:res.status});
  return {data, res};
}

/**
 * Envía un archivo al analizador y devuelve el resultado de las tres fases.
 * Forma de la respuesta: ver "Contrato de la API" en el README.
 */
export async function analizar(codigo, archivo) {
  const {uid} = usuarioActual();
  const {data, res} = await pedir('/api/analizar', {codigo, archivo}, {sesion:true});
  const caso = res.headers.get('X-GoTutor-Caso');
  if (caso) anotar(uid, 'casos', caso);
  return data;
}

/** Contenido del curso: {modulos, guarda}. */
export const pedirCurso = async () => (await pedir('/api/curso')).data;

/** Califica un intento. `progreso` en la respuesta dice si el servidor lo guardó en la cuenta. */
export async function calificar(reto, codigo, pase) {
  const {uid} = usuarioActual();
  const {data} = await pedir(`/api/curso/retos/${reto}`, {codigo, pase}, {sesion:true});
  if (data.progreso === 'guardado') anotar(uid, 'retos', reto);
  // Con sesión, «invitado» significa que no se pudo obtener el token.
  if (data.progreso === 'invitado' && uid) data.progreso = 'fallo';
  return data;
}

/** Pide la pista que sigue o, al final, la solución. */
export const pedirAyuda = async (reto, pase) => (await pedir(`/api/curso/retos/${reto}/ayuda`, {pase})).data;
