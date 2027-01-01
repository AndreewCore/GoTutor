/** Mensajes para el alumno a partir de los códigos de error de Firebase. */

const MENSAJES = {
  'auth/popup-blocked':'El navegador bloqueó la ventana de Google. Permite las ventanas emergentes e inténtalo de nuevo.',
  'auth/network-request-failed':'No hay conexión con Google. Revisa tu internet e inténtalo de nuevo.',
  'auth/unauthorized-domain':'Esta dirección no está autorizada para iniciar sesión con Google.',
  'auth/user-disabled':'Esta cuenta está deshabilitada.',
  'auth/user-mismatch':'Elegiste otra cuenta de Google. Usa la misma con la que entraste.',
  'permission-denied':'Tu cuenta no tiene permiso, o el programa es demasiado grande.',
  'unauthenticated':'Tu sesión venció. Vuelve a iniciar sesión.',
  'invalid-argument':'El programa es demasiado grande para guardarlo en tu cuenta.',
  'resource-exhausted':'Se alcanzó el límite de uso de la nube. Inténtalo más tarde.',
  'unavailable':'No hay conexión con la nube. Revisa tu internet.'
};

/** El usuario cerró la ventana de Google: no es un fallo que haya que avisar. */
export const esCancelacion = err => ['auth/popup-closed-by-user', 'auth/cancelled-popup-request', 'auth/user-cancelled'].includes(err.code);

/** Texto para mostrar; los errores propios, sin código, ya vienen redactados. */
export function mensajeNube(err) {
  if (!err.code) return err.message;
  return MENSAJES[err.code] || `La nube respondió con un error (${err.code}).`;
}
