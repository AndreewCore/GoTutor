/** Ilumina en el código y en la tabla de tokens lo que abarca un nodo del árbol. */
import {$} from '../util.js';
import {comparar, finDeToken} from './modelo.js';

// Lo iluminado con cada clase, para apagarlo sin recorrer toda la página.
const iluminados = new Map();

/** Quita una clase de todo lo que la recibió con `iluminar`. */
export function apagar(clase) {
  (iluminados.get(clase) || []).forEach(el => el.classList.remove(clase));
  iluminados.set(clase, []);
}

/** Pone `clase` en las piezas de código y las filas de los tokens `desde` a `hasta`. */
export function iluminar(clase, tokens, desde, hasta) {
  apagar(clase);
  if (desde === null) return;
  const lista = iluminados.get(clase);
  const ini = tokens[desde], fin = finDeToken(tokens[hasta]);
  const capa = $('#view .ed .hlayer');
  for (let l = ini.linea; capa && l <= fin.linea; l++) {
    // El coloreado parte el código a su manera: se compara por posición y no por token.
    for (const el of capa.children[l - 1]?.querySelectorAll('.tk') || []) {
      const [linea, columna] = el.dataset.pos.split(':').map(Number);
      const p = {linea, columna};
      if (comparar(p, ini) >= 0 && comparar(p, fin) < 0) lista.push(el);
    }
  }
  const tabla = $('#view .tokens');
  for (let t = desde; tabla && t <= hasta; t++) if (tabla.rows[t]) lista.push(tabla.rows[t]);
  lista.forEach(el => el.classList.add(clase));
}

/** Desplaza solo el contenedor con scroll de `el`; scrollIntoView movería también la página. */
export function revelar(el, caja) {
  if (!el || !caja) return;
  const c = caja.getBoundingClientRect(), r = el.getBoundingClientRect();
  if (r.top < c.top || r.bottom > c.bottom) caja.scrollTop += r.top - c.top - (caja.clientHeight - r.height) / 2;
}

/** Desplaza el código y la tabla hasta lo que tenga `clase`. */
export function revelarIluminado(clase) {
  const lista = iluminados.get(clase) || [];
  const tk = lista.find(el => el.matches('.tk')), fila = lista.find(el => el.matches('tr'));
  revelar(tk?.closest('.ln'), tk?.closest('.ed-scroll'));
  revelar(fila, fila?.closest('.pb'));
}
