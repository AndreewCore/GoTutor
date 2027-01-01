/**
 * Perfil del usuario. Sin sesión, todos usan el perfil invitado y sus programas
 * viven solo en este navegador. Entrar y salir está en cuenta.js.
 */

export const INVITADO = {
  uid:null, name:'Invitado', initials:'IN', email:'', course:'Lenguajes de Programación', group:'', invitado:true
};

let usuario = INVITADO;

/** Perfil actual (invitado o cuenta de Google). */
export const usuarioActual = () => usuario;

/** Iniciales para el avatar a partir del nombre completo. */
const iniciales = nombre => nombre.split(/\s+/).filter(Boolean).slice(0, 2).map(p => p[0].toUpperCase()).join('') || '?';

/** Cambia el perfil actual: el de un usuario de Firebase, o el invitado si es null. */
export function fijarUsuario(u) {
  const nombre = u && (u.displayName || u.email || 'Mi cuenta');
  usuario = u ? {
    uid:u.uid, name:nombre, initials:iniciales(nombre),
    email:u.email || '', course:'Lenguajes de Programación', group:'', invitado:false
  } : INVITADO;
}
