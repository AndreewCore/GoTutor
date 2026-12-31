/** Convierte el árbol en SVG: lo usan la vista interactiva y el archivo que se exporta. */
import {ALTO, NIVEL, etiqueta} from './modelo.js';

/** Escapa texto para XML; los caracteres que XML no admite se cambian por �. */
const xml = s => s.toWellFormed()
  .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/g, '\ufffd')
  .replace(/[&<>"]/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;'}[c]));

const r1 = x => Math.round(x * 10) / 10;

/** Caja con el tipo y el dato de un nodo; `atributos` y `extra` son de la vista interactiva. */
export function nodoSVG(n, p, {clase = '', atributos = '', extra = ''} = {}) {
  const {tipo, dato} = etiqueta(n);
  return `<g class="an ${n.token === null ? 'nodo' : 'tok'}${n.error ? ' bad' : ''} ${clase}" transform="translate(${r1(p.x)} ${p.y})" ${atributos}>
    <rect x="${r1(-p.w / 2)}" y="0" width="${r1(p.w)}" height="${ALTO}" rx="${n.token === null ? 10 : 4}"/>
    <text class="t" y="${dato ? 17 : 25}">${xml(tipo)}</text>${dato ? `<text class="d" y="33">${xml(dato)}</text>` : ''}${extra}</g>`;
}

/** Líneas de un nodo a sus hijos: un tronco, una barra y una bajada por hijo. */
export function ramasSVG(p, hijos, clase = '') {
  const medio = p.y + ALTO + (NIVEL - ALTO) / 2;
  const xs = hijos.map(h => h.x);
  const bajadas = hijos.map(h => `M${r1(h.x)} ${medio}V${h.y}`).join('');
  return `<path class="rama ${clase}" d="M${r1(p.x)} ${p.y + ALTO}V${medio}M${r1(Math.min(p.x, ...xs))} ${medio}H${r1(Math.max(p.x, ...xs))}${bajadas}"/>`;
}

/**
 * SVG independiente con todo el árbol distribuido. `color(nombre)` da el valor
 * de un token de estilos.css: el archivo se abre fuera de la página, sin sus variables.
 */
export function svgCompleto(modelo, {orden, pos, ancho, alto}, titulo, color) {
  const m = 24, w = Math.ceil(ancho + 2 * m), h = Math.ceil(alto + 2 * m);
  const trozos = [];
  for (const id of orden) {
    const n = modelo.nodos[id];
    // Con una rama plegada, los hijos no tienen posición.
    if (n.hijos.length && pos.has(n.hijos[0])) {
      // Por partes: Math.min(...xs) con miles de hijos desbordaría la pila.
      for (let i = 0; i < n.hijos.length; i += 1000) trozos.push(ramasSVG(pos.get(id), n.hijos.slice(i, i + 1000).map(x => pos.get(x))));
    }
  }
  for (const id of orden) trozos.push(nodoSVG(modelo.nodos[id], pos.get(id)));
  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${-m} ${-m} ${w} ${h}">
<title>${xml(titulo)}</title>
<style>
text{font:12px "JetBrains Mono",ui-monospace,Menlo,Consolas,monospace;text-anchor:middle}
.fondo{fill:${color('surface')}}
.rama{fill:none;stroke:${color('field')};stroke-width:1.5}
.an rect{fill:${color('surface')};stroke:${color('field')};stroke-width:1.5}
.an .t{fill:${color('sx-kw')};font-weight:600}
.an .d{fill:${color('sx-str')}}
.tok rect{fill:${color('surface-2')}}
.tok .t{fill:${color('muted')};font-weight:400}
.tok .d{fill:${color('ink')};font-weight:600}
.bad rect{fill:${color('err-soft')};stroke:${color('err')}}
.bad .t,.bad .d{fill:${color('err')}}
</style>
<rect class="fondo" x="${-m}" y="${-m}" width="${w}" height="${h}"/>
${trozos.join('\n')}
</svg>
`;
}
