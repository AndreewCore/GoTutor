/** Detección de cambios hechos en otra pestaña o dispositivo. */

/** Error para cuando lo guardado ya no es lo que esta página leyó. */
export const errorDeConflicto = () => Object.assign(
  new Error('Este programa cambió en otra pestaña o dispositivo. Copia tu texto y recarga la página.'), {conflicto:true});

/** JSON con las claves ordenadas: Firestore no conserva el orden de los campos de cada archivo. */
const canonico = v => JSON.stringify(v, (_, x) =>
  x && typeof x === 'object' && !Array.isArray(x) ? Object.fromEntries(Object.entries(x).sort(([a], [b]) => a < b ? -1 : 1)) : x);

/** Campos de `nuevo` que no coinciden con los de `base`. */
export const diferencias = (nuevo, base) => Object.fromEntries(
  Object.entries(nuevo).filter(([campo, valor]) => canonico(valor) !== canonico(base[campo])));

/** Indica si dos listas de archivos tienen los mismos nombres y el mismo código. */
export const mismosArchivos = (a, b) => canonico(a) === canonico(b);

/**
 * Lanza el error si alguno de los campos que se van a cambiar ya no vale lo que
 * valía en `base`. Otros campos pueden haber cambiado: no se pisan. La fecha no cuenta.
 */
export function comprobar(actual, base, cambios) {
  const campos = Object.keys(cambios).filter(c => c !== 'updated');
  if (!actual || campos.some(c => canonico(actual[c]) !== canonico(base[c]))) throw errorDeConflicto();
}
