/** Convierte el árbol en SVG: lo usan la vista interactiva y el archivo que se exporta. */
import {ALTO, HUECO, etiqueta} from './modelo.js';

/** Escapa texto para XML; los caracteres que XML no admite se cambian por �. */
const xml = s => s.toWellFormed()
  .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/g, '\ufffd')
  .replace(/[&<>"]/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;'}[c]));

const r1 = x => Math.round(x * 10) / 10;

/**
 * Caja de un nodo o de un token. Con `tipoX`, el token lleva su tipo en esa columna.
 * `atributos` y `extra` son de la vista interactiva.
 */
export function nodoSVG(n, p, {abierto = false, tipoX = null, clase = '', atributos = '', extra = ''} = {}) {
  const {tipo, dato} = etiqueta(n, abierto), hoja = n.lexema !== undefined;
  // Las hojas son más bajas: sus filas van pegadas.
  const alto = hoja ? ALTO - 2 : ALTO;
  return `<g class="an ${hoja ? 'tok' : 'nodo'}${n.error ? ' bad' : ''} ${clase}" transform="translate(${r1(p.x)} ${r1(p.y)})" ${atributos}>
    <rect x="0" y="${-alto / 2}" width="${r1(p.w)}" height="${alto}" rx="${hoja ? 4 : 9}"/>
    <text x="${hoja ? 7 : 8}" y="4.5">${xml(tipo)}${dato ? `<tspan class="d" dx="7.8">${xml(dato)}</tspan>` : ''}</text>${
    hoja && tipoX !== null ? `<text class="tipo" x="${r1(tipoX - p.x)}" y="4.5">${xml(n.tipoToken)}</text>` : ''}${extra}</g>`;
}

/** Líneas de un nodo a sus hijos: una salida, un tronco vertical y una rama por hijo. */
export function ramasSVG(p, hijos, clase = '') {
  const sale = r1(p.x + p.w), tronco = r1(p.x + p.w + HUECO - 6);
  const ys = hijos.map(h => h.y);
  const ramas = hijos.map(h => `M${tronco} ${r1(h.y)}H${r1(h.x)}`).join('');
  return `<path class="rama ${clase}" d="M${sale} ${r1(p.y)}H${tronco}M${tronco} ${r1(Math.min(p.y, ...ys))}V${r1(Math.max(p.y, ...ys))}${ramas}"/>`;
}

/**
 * SVG independiente con todo el árbol distribuido. `color(nombre)` da el valor
 * de un token de estilos.css: el archivo se abre fuera de la página, sin sus variables.
 */
export function svgCompleto(modelo, {orden, pos, hijos, anchoTipos, alto, tipoX}, titulo, color) {
  const m = 24, w = Math.ceil(anchoTipos + 2 * m), h = Math.ceil(alto + 2 * m);
  const trozos = [];
  for (const id of orden) {
    const suyos = hijos.get(id) || [];
    // Por partes: Math.min(...ys) con miles de hijos desbordaría la pila.
    for (let i = 0; i < suyos.length; i += 1000) trozos.push(ramasSVG(pos.get(id), suyos.slice(i, i + 1000).map(x => pos.get(x))));
  }
  for (const id of orden) trozos.push(nodoSVG(modelo.nodos[id], pos.get(id), {abierto:hijos.has(id), tipoX}));
  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="${-m} ${-m} ${w} ${h}">
<title>${xml(titulo)}</title>
<style>
text{font:600 13px "JetBrains Mono",ui-monospace,Menlo,Consolas,monospace;fill:${color('sx-kw')}}
.fondo{fill:${color('surface')}}
.rama{fill:none;stroke:${color('field')};stroke-width:1.5}
.an rect{fill:${color('surface-2')};stroke:${color('field')};stroke-width:1.5}
.an .d{fill:${color('sx-str')}}
.tok rect{fill:${color('surface')}}
.tok text{fill:${color('ink')}}
.an .tipo{fill:${color('muted')};font-weight:400}
.bad rect{fill:${color('err-soft')};stroke:${color('err')}}
.bad text,.bad .d{fill:${color('err')}}
</style>
<rect class="fondo" x="${-m}" y="${-m}" width="${w}" height="${h}"/>
${trozos.join('\n')}
</svg>
`;
}
