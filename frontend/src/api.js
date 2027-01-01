/** Cliente de la API Flask (backend/app.py). */
import {usuarioActual} from './auth.js';
import {tokenDeSesion} from './nube/firebase.js';

/** Envía el código, con el token de la sesión si la hay. */
function enviar(codigo, archivo, token) {
  return fetch('/api/analizar', {
    method:'POST',
    headers:{'Content-Type':'application/json', ...(token && {Authorization:`Bearer ${token}`})},
    body:JSON.stringify({codigo, archivo})
  });
}

/**
 * Envía un archivo al analizador y devuelve el resultado de las tres fases.
 * Forma de la respuesta: ver "Contrato de la API" en el README.
 */
export async function analizar(codigo, archivo) {
  let res;
  try {
    res = await enviar(codigo, archivo, usuarioActual().invitado ? null : await tokenDeSesion());
    if (res.status === 401) {
      // El token pudo vencer justo en el camino. Sin uno nuevo se deja el 401: repetir
      // sin token pasaría por invitado y ocultaría que la sesión ya no sirve.
      const nuevo = await tokenDeSesion(true);
      if (nuevo) res = await enviar(codigo, archivo, nuevo);
    }
  } catch {
    throw new Error('No se pudo conectar con el analizador. ¿Está corriendo el servidor Flask?');
  }
  // El servidor web puede cortar un archivo enorme antes de Flask, y entonces no hay JSON.
  if (res.status === 413) throw new Error('El archivo es demasiado grande para analizarlo.');
  // Un 502/504 del proxy de Vite llega sin JSON cuando Flask está apagado.
  const data = await res.json().catch(() => null);
  if (!res.ok || !data) {
    throw new Error(data?.error || 'No se pudo conectar con el analizador. ¿Está corriendo el servidor Flask?');
  }
  return data;
}
