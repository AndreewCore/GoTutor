/**
 * Árbol interactivo de la fase sintáctica: SVG con zoom y ramas plegables,
 * lista accesible, enlace con el código y construcción paso a paso.
 *
 * Solo hay un árbol en pantalla a la vez, así que el estado es del módulo.
 */
import * as local from '../datos/local.js';
import {categoriasPorPosicion} from '../resaltado.js';
import {$, esc} from '../util.js';
import {nodoSVG, ramasSVG, svgCompleto} from './dibujo.js';
import {apagar, iluminar, revelar, revelarIluminado} from './enlace.js';
import {ALTO, NIVEL, abiertosIniciales, ancestros, construccion, crearModelo, distribuir, recortar, recorrer, textoDe, tokenEn} from './modelo.js';

const CLAVE_MODO = 'gotutor.arbol.modo';
const ZOOM_MIN = .25, ZOOM_MAX = 2.5;
const MARGEN = 20;
// Alto que ocupan los botones de zoom, encima del dibujo: un nodo no debe quedar debajo.
const PIE = 56;

// Selección, ramas abiertas y encuadre de cada resultado: se conservan al cambiar de fase.
const estados = new WeakMap();

/** Lo que hay en pantalla: {e, code, archivo, raiz, lienzo, camara, ...} o null sin árbol. */
let v = null;

const limitar = (x, a, b) => Math.min(Math.max(x, a), b);
const botonHTML = (accion, texto, extra = '') => `<button type="button" class="btn sm" data-ar="${accion}" ${extra}>${texto}</button>`;
const nodo = id => v.e.modelo.nodos[id];
const nombre = n => `${n.tipo}${n.dato ? ` ${recortar(n.dato, 40)}` : ''}`;

/** Estado guardado de un resultado; el modelo se calcula una sola vez. */
function estadoDe(data) {
  if (!estados.has(data)) {
    const modelo = crearModelo(data.ast, data.tokens);
    estados.set(data, {modelo, abiertos:abiertosIniciales(modelo), sel:null, activo:0, encuadre:null, pasos:null, pendiente:false});
  }
  return estados.get(data);
}

/* ---------- Montaje ---------- */

/**
 * Conecta el árbol con el resultado que se acaba de dibujar. Se llama tras cada
 * redibujado de la vista; sin árbol, solo apaga lo que estuviera iluminado.
 */
export function montarArbol(data, code, archivo = 'main.go') {
  desmontarArbol();
  if (!data?.ast || !data.tokens) return;
  v = {e:estadoDe(data), code, archivo, raiz:$('#view [data-arbol]'), timer:null};
  if (v.raiz) {
    v.raiz.addEventListener('click', alPulsar);
    v.raiz.addEventListener('input', ev => { if (ev.target.matches('.paso')) irAPaso(+ev.target.value); });
    // En la lista, la selección sigue al foco igual que en el dibujo.
    v.raiz.addEventListener('focusin', ev => { if (ev.target.matches('summary, .leaf')) elegir(+ev.target.dataset.n, 'teclado'); });
    armar();
  }
  repintarEnlace();
}

/** Suelta lo que sigue vivo fuera del HTML del árbol; el router lo llama al cambiar de vista. */
export function desmontarArbol() {
  if (!v) return;
  detener();
  v.observador?.disconnect();
  apagar('sel');
  apagar('hl');
  v = null;
}

/** Vuelve a iluminar la selección; el editor redibuja su texto y la pierde. */
export function repintarEnlace() {
  if (!v) return;
  const id = v.e.pasos ? v.e.pasos.orden[v.e.pasos.i] : v.e.sel;
  if (id === null) return apagar('sel');
  iluminar('sel', v.e.modelo.tokens, nodo(id).desde, nodo(id).hasta);
}

const modo = () => local.get(CLAVE_MODO, 'svg') === 'lista' ? 'lista' : 'svg';

/** Dibuja los controles y el árbol (o la lista) dentro de su panel. */
function armar() {
  detener();
  v.observador?.disconnect();
  v.arrastro = false;
  const {pasos} = v.e;
  const lista = modo() === 'lista';
  const conmutador = `<div class="conmutador" role="group" aria-label="Forma de ver el árbol">
    ${botonHTML('svg', 'Dibujo', `aria-pressed="${!lista}"`)}${botonHTML('lista', 'Lista', `aria-pressed="${lista}"`)}</div>`;
  if (lista) {
    v.lienzo = v.camara = null;
    v.raiz.innerHTML = `<div class="ar-barra">${conmutador}</div><p class="ar-info"></p><div class="ast">${listaHTML()}</div>`;
    marcarLista();
    informar();
    return;
  }
  const zoom = `<div class="ar-zoom">${botonHTML('menos', '−', 'aria-label="Alejar"')}${botonHTML('mas', '+', 'aria-label="Acercar"')}${botonHTML('ajustar', 'Ajustar')}</div>`;
  const barra = pasos
    ? `${botonHTML('anterior', 'Anterior')}${botonHTML('reproducir', 'Reproducir')}${botonHTML('siguiente', 'Siguiente')}${botonHTML('terminar', 'Terminar')}
       <input type="range" class="paso" min="0" max="${pasos.orden.length - 1}" value="${pasos.i}" aria-label="Paso de la construcción">`
    : `${conmutador}${botonHTML('abrir', 'Abrir todo')}${botonHTML('resumir', 'Resumir')}${botonHTML('construir', 'Construir paso a paso')}${botonHTML('exportar', 'Exportar SVG')}`;
  v.raiz.innerHTML = `<div class="ar-barra">${barra}</div><p class="ar-info"></p>
    <div class="ar-marco"><svg class="ar-lienzo" role="tree" tabindex="0" aria-orientation="horizontal" aria-label="Árbol sintáctico. Flechas para moverte, Intro para plegar o abrir."><g class="ar-camara"></g></svg>${zoom}</div>`;
  v.lienzo = $('.ar-lienzo', v.raiz);
  v.camara = $('.ar-camara', v.raiz);
  v.colores = categoriasPorPosicion(v.code);
  conectarLienzo();
  if (!pasos) destapar(v.e.activo);
  redistribuir();
  v.zona = null;
  if (v.e.encuadre) encuadrar(v.e.encuadre); else encuadrarInicio();
  if (pasos) seguirPaso();
  // Lo elegido en la tabla o en la lista aún no se ha mostrado en el dibujo.
  else if (v.e.pendiente) mostrarNodo(v.e.activo);
  v.e.pendiente = false;
  dibujar();
  informar();
  v.observador = new ResizeObserver(() => { if (v?.lienzo) encuadrar(v.e.encuadre); });
  v.observador.observe(v.lienzo);
}

/** Abre las ramas que esconden un nodo; devuelve si hubo que abrir alguna. */
function destapar(id) {
  const {modelo, abiertos} = v.e;
  const tapan = ancestros(modelo, id).filter(a => !abiertos.has(a));
  tapan.forEach(a => abiertos.add(a));
  return tapan.length > 0;
}

/** Recalcula las posiciones tras plegar, abrir o entrar en la construcción. */
function redistribuir() {
  const {modelo, abiertos, pasos} = v.e;
  v.dis = pasos ? distribuir(modelo, () => true, pasos.raiz) : distribuir(modelo, id => abiertos.has(id));
}

/* ---------- Encuadre: desplazamiento y zoom ---------- */

const tamano = () => ({w:v.lienzo.clientWidth || 1, h:v.lienzo.clientHeight || 1});

/** Aplica un encuadre sin dejar que el árbol salga de la vista; devuelve si algo se movió. */
function encuadrar({x, y, k}) {
  const {w, h} = tamano(), antes = v.e.encuadre;
  const dentro = (p, lado, contenido, fin) => {
    const otro = lado - fin - contenido * k;
    return limitar(p, Math.min(MARGEN, otro), Math.max(MARGEN, otro));
  };
  const e = {x:dentro(x, w, v.dis.ancho, MARGEN), y:dentro(y, h, v.dis.alto, PIE), k};
  v.e.encuadre = e;
  v.camara.setAttribute('transform', `translate(${e.x} ${e.y}) scale(${k})`);
  // Se dibuja solo la zona visible y un borde: así un árbol enorme se mueve sin trabarse.
  const z = v.zona;
  if (!z || z.k !== k || -e.x / k < z.x0 || (w - e.x) / k > z.x1 || -e.y / k < z.y0 || (h - e.y) / k > z.y1) dibujar();
  return !antes || Math.abs(antes.x - e.x) > .5 || Math.abs(antes.y - e.y) > .5 || antes.k !== k;
}

/** Acerca o aleja dejando quieto el punto (px, py) del lienzo. */
function acercar(factor, px, py) {
  const {w, h} = tamano(), {x, y, k} = v.e.encuadre;
  const cx = px ?? w / 2, cy = py ?? h / 2;
  const nuevo = limitar(k * factor, ZOOM_MIN, ZOOM_MAX);
  encuadrar({x:cx - (cx - x) * nuevo / k, y:cy - (cy - y) * nuevo / k, k:nuevo});
}

/** Encaja el árbol entero, o lo que quepa con el zoom mínimo. */
function ajustar() {
  const {w, h} = tamano();
  const k = limitar(Math.min((w - 2 * MARGEN) / v.dis.ancho, (h - MARGEN - PIE) / v.dis.alto), ZOOM_MIN, 1);
  encuadrar({x:(w - v.dis.ancho * k) / 2, y:MARGEN, k});
}

/** Primer encuadre: entero si se puede leer; si no, la raíz arriba al centro. */
function encuadrarInicio() {
  const {w, h} = tamano();
  const k = Math.min(1, (w - 2 * MARGEN) / v.dis.ancho, (h - MARGEN - PIE) / v.dis.alto);
  if (k >= .7) return ajustar();
  encuadrar({x:w / 2 - v.dis.pos.get(v.dis.orden[0]).x * .85, y:MARGEN, k:.85});
}

/** Mueve el árbol lo justo para que un nodo se vea completo. */
function mostrarNodo(id) {
  const p = v.dis.pos.get(id);
  if (!p) return;
  const {w, h} = tamano(), {x, y, k} = v.e.encuadre;
  const m = MARGEN + 8;
  const izq = x + (p.x - p.w / 2) * k, der = x + (p.x + p.w / 2) * k, arr = y + p.y * k, aba = y + (p.y + ALTO) * k;
  const dx = izq < m || der > w - m ? w / 2 - (izq + der) / 2 : 0;
  const dy = arr < m || aba > h - PIE ? (h - PIE) / 2 - (arr + aba) / 2 : 0;
  if (dx || dy) encuadrar({x:x + dx, y:y + dy, k});
}

/* ---------- Dibujo ---------- */

/** Dibuja los nodos de la zona visible, con la selección y el paso actual. */
function dibujar() {
  if (!v.e.encuadre) return;
  const {modelo, abiertos, pasos, sel, activo} = v.e, {pos, orden} = v.dis;
  const {w, h} = tamano(), {x, y, k} = v.e.encuadre;
  const bw = w / k / 2, bh = h / k / 2;
  const z = v.zona = {k, x0:-x / k - bw, x1:(w - x) / k + bw, y0:-y / k - bh, y1:(h - y) / k + bh};
  const nacido = id => !pasos || pasos.nace.get(id) <= pasos.i;
  const actual = pasos ? pasos.orden[pasos.i] : sel;
  const camino = new Set(actual === null ? [] : [actual, ...ancestros(modelo, actual)]);
  const abierto = id => pasos ? nacido(id) : abiertos.has(id);
  const dentro = id => {
    for (let p = id; p !== null; p = modelo.nodos[p].padre) if (p === actual) return true;
    return false;
  };

  const ramas = [], cajas = [];
  for (const id of orden) {
    const p = pos.get(id), n = modelo.nodos[id];
    // El nodo activo se dibuja siempre: aria-activedescendant tiene que apuntar a algo.
    if (!nacido(id) || (id !== activo && (p.y > z.y1 || p.y + NIVEL < z.y0))) continue;
    if (n.hijos.length && abierto(id)) {
      const primero = pos.get(n.hijos[0]), ultimo = pos.get(n.hijos.at(-1));
      if (Math.max(ultimo.x, p.x) >= z.x0 && Math.min(primero.x, p.x) <= z.x1) {
        // Los extremos van siempre, para que la barra llegue de punta a punta.
        const hijos = n.hijos.filter((c, i) => i === 0 || i === n.hijos.length - 1 || (pos.get(c).x > z.x0 && pos.get(c).x < z.x1));
        ramas.push(ramasSVG(p, hijos.map(c => pos.get(c))));
        const sigue = hijos.find(c => camino.has(c));
        if (sigue !== undefined && camino.has(id)) ramas.push(ramasSVG(p, [pos.get(sigue)], 'camino'));
      }
    }
    if (id !== activo && (p.x + p.w / 2 < z.x0 || p.x - p.w / 2 > z.x1)) continue;
    cajas.push(cajaSVG(n, p, {actual, activo, abierto:abierto(id), dentro:actual !== null && id !== actual && dentro(id)}));
  }
  v.camara.innerHTML = ramas.join('') + cajas.join('');
  if (v.dis.pos.has(activo) && nacido(activo)) v.lienzo.setAttribute('aria-activedescendant', `ar-${activo}`);
  else v.lienzo.removeAttribute('aria-activedescendant');
}

/** Un nodo del dibujo, con sus atributos de accesibilidad y el botón de plegar. */
function cajaSVG(n, p, {actual, activo, abierto, dentro}) {
  const {nodos} = v.e.modelo, {pasos} = v.e;
  const hermanos = n.padre === null || n.id === pasos?.raiz ? [n.id] : nodos[n.padre].hijos;
  const color = n.token === null ? '' : ` k-${v.colores.get(`${n.linea}:${n.columna}`) || 'op'}`;
  const clase = `${n.id === actual ? 'sel' : dentro ? 'en' : ''}${n.id === activo ? ' activo' : ''}${color}`;
  const conHijos = n.hijos.length > 0;
  // Dentro de role="tree" no puede haber botones: con teclado se pliega con Intro.
  const plegar = conHijos && !pasos
    ? `<g class="plegar" data-plegar="${n.id}"><rect x="-16" y="${ALTO - 3}" width="32" height="26"/><circle cy="${ALTO + 9}" r="9"/><text y="${ALTO + 13}">${abierto ? '−' : '+'}</text></g>` : '';
  const atributos = `id="ar-${n.id}" data-n="${n.id}" role="treeitem" aria-level="${n.nivel + 1}" aria-setsize="${hermanos.length}" aria-posinset="${hermanos.indexOf(n.id) + 1}" aria-selected="${n.id === actual}" ${conHijos ? `aria-expanded="${abierto}"` : ''} aria-label="${esc(`${n.token === null ? '' : 'Token '}${nombre(n)}, línea ${n.linea}${n.error ? ', con error' : ''}`)}"`;
  return nodoSVG(n, p, {clase, atributos, extra:plegar});
}

/* ---------- Lista ---------- */

/** El árbol como lista desplegable, sin las hojas de tokens. */
function listaHTML() {
  const {nodos} = v.e.modelo;
  const item = id => {
    const n = nodos[id], hijos = n.hijos.filter(h => nodos[h].token === null);
    const bad = n.error ? ' bad' : '';
    const texto = `<span class="nt">${esc(n.tipo)}</span>${n.dato ? `<span class="nd">${esc(n.dato)}</span>` : ''}<span class="nl">L${n.linea}</span>`;
    if (!hijos.length) return `<button type="button" class="leaf${bad}" data-n="${id}">${texto}</button>`;
    return `<details open class="${bad}"><summary data-n="${id}">${texto}</summary>${hijos.map(item).join('')}</details>`;
  };
  return item(0);
}

/** Marca en la lista el nodo elegido, abriendo las ramas que lo tapan. */
function marcarLista() {
  v.raiz.querySelectorAll('.ast .sel').forEach(el => el.classList.remove('sel'));
  let id = v.e.sel;
  if (id === null) return;
  // La lista no tiene las hojas de tokens: se marca el nodo que las contiene.
  if (nodo(id).token !== null) id = nodo(id).padre;
  const el = $(`.ast [data-n="${id}"]`, v.raiz);
  el.classList.add('sel');
  for (let d = el.closest('details'); d; d = d.parentElement.closest('details')) {
    if (!el.matches('summary') || d !== el.parentElement) d.open = true;
  }
  revelar(el, el.closest('.pb'));
}

/* ---------- Selección ---------- */

/**
 * Elige un nodo e ilumina juntos el nodo, sus tokens y su código. `origen`
 * (dibujo, lista, teclado o codigo) evita mover lo que el alumno está mirando.
 */
function elegir(id, origen) {
  const {e} = v;
  e.sel = e.activo = id;
  if (v.lienzo) {
    if (destapar(id)) redistribuir();
    if (origen !== 'dibujo') mostrarNodo(id);
    dibujar();
  } else {
    e.pendiente = true;
    if (v.raiz) marcarLista();
  }
  repintarEnlace();
  if (origen !== 'codigo') revelarIluminado('sel');
  informar(origen);
}

/** Elige el token que está en esa posición del código, si hay alguno. */
export function elegirEnCodigo(linea, columna) {
  if (!v || v.e.pasos) return;
  const t = tokenEn(v.e.modelo.tokens, linea, columna);
  if (t !== null) elegirToken(t, 'codigo');
}

/** Elige el token número `t` de la tabla. */
export function elegirToken(t, origen = 'tabla') {
  if (!v || v.e.pasos) return;
  const id = v.e.modelo.deToken[t];
  if (id != null) elegir(id, origen);
}

/** Ilumina de paso el nodo o el código bajo el cursor. Devuelve si el elemento era del árbol o del código. */
export function previsualizar(el) {
  v?.camara?.querySelectorAll('.hl').forEach(n => n.classList.remove('hl'));
  apagar('hl');
  if (!v) return false;
  const caja = el.closest('[data-n]'), pieza = !caja && el.closest('.nb-code .tk');
  if (caja) {
    const n = nodo(+caja.dataset.n);
    iluminar('hl', v.e.modelo.tokens, n.desde, n.hasta);
    return true;
  }
  if (!pieza) return false;
  const [linea, columna] = pieza.dataset.pos.split(':').map(Number);
  const t = tokenEn(v.e.modelo.tokens, linea, columna);
  if (t === null) return true;
  iluminar('hl', v.e.modelo.tokens, t, t);
  $(`#ar-${v.e.modelo.deToken[t]}`)?.classList.add('hl');
  return true;
}

/** Explica en una línea la selección o el paso actual. */
function informar(origen) {
  const caja = v.raiz && $('.ar-info', v.raiz);
  if (!caja) return;
  const {modelo, sel, pasos} = v.e;
  // Con las flechas, el lector de pantalla ya anuncia el nodo activo.
  caja.setAttribute('aria-live', origen === 'teclado' || v.timer ? 'off' : 'polite');
  // Reescribir lo mismo haría que el lector de pantalla lo repita.
  const decir = html => { if (caja.dataset.html !== html) { caja.innerHTML = html; caja.dataset.html = html; } };
  const id = pasos ? pasos.orden[pasos.i] : sel;
  if (id === null) {
    decir('Toca un nodo o pon el cursor en el código para ver qué abarca.');
    return;
  }
  const n = nodo(id);
  const codigo = n.desde === null ? '' : `<code>${esc(recortar(textoDe(v.code, modelo.tokens, n.desde, n.hasta).trim() || 'fin de línea', 60))}</code>`;
  const titulo = `<b>${esc(nombre(n))}</b>`;
  if (pasos) {
    decir(`Paso ${pasos.i + 1} de ${pasos.orden.length}: ${n.hijos.length ? `${codigo} se agrupa en ${titulo}.` : `se lee ${codigo} y forma ${titulo}.`}`);
  } else if (n.desde === null) {
    decir(`${titulo}: una parte opcional que no está escrita en el código.`);
  } else if (n.hijos.length) {
    decir(`${titulo} abarca ${codigo}`);
  } else {
    const camino = ancestros(modelo, id).map(a => nodo(a).tipo);
    const t = modelo.tokens[n.desde];
    decir(`El token ${codigo} es <b>${esc(t.tipo)}</b>. Hacia la raíz: ${esc(camino.length > 4 ? `${camino.slice(0, 3).join(', ')}… ${camino.at(-1)}` : camino.join(', ') || 'es la raíz')}.`);
  }
}

/* ---------- Plegar ---------- */

/** Ejecuta un cambio de ramas dejando quieto en pantalla el nodo `ancla`. */
function plegando(ancla, cambio) {
  const {e} = v, antes = v.dis.pos.get(ancla), {x, y, k} = e.encuadre;
  cambio();
  redistribuir();
  // Si el nodo activo quedó dentro de una rama plegada, pasa a su ancestro visible.
  while (!v.dis.pos.has(e.activo)) e.activo = nodo(e.activo).padre;
  const ahora = v.dis.pos.get(ancla) || antes;
  encuadrar({x:x + (antes.x - ahora.x) * k, y:y + (antes.y - ahora.y) * k, k});
  dibujar();
}

/** Abre o cierra una rama. */
function alternar(id) {
  const {abiertos} = v.e;
  if (!nodo(id).hijos.length) return;
  plegando(id, () => { if (!abiertos.delete(id)) abiertos.add(id); });
}

/* ---------- Construcción paso a paso ---------- */

/** Empieza a construir la rama elegida o, sin una con hijos, el programa entero. */
function construir() {
  const {e} = v;
  const raiz = e.sel !== null && nodo(e.sel).hijos.length ? e.sel : 0;
  const {orden, nace} = construccion(e.modelo, raiz);
  e.pasos = {raiz, orden, nace, i:0, encuadre:e.encuadre};
  e.activo = orden[0];
  e.encuadre = null;
  apagar('hl');
  armar();
  repintarEnlace();
  $('[data-ar="siguiente"]', v.raiz).focus();
}

/** Pone al día el dibujo, los controles y el código con el paso actual. */
function seguirPaso() {
  const {pasos} = v.e;
  v.e.activo = pasos.orden[pasos.i];
  mostrarNodo(v.e.activo);
  $('.paso', v.raiz).value = pasos.i;
  $('.paso', v.raiz).setAttribute('aria-valuetext', `Paso ${pasos.i + 1} de ${pasos.orden.length}: ${nombre(nodo(v.e.activo))}`);
}

/** Va al paso `i`; se detiene al llegar al último. */
function irAPaso(i, reproduciendo = false) {
  const {pasos} = v.e;
  if (!reproduciendo) detener();
  pasos.i = limitar(i, 0, pasos.orden.length - 1);
  seguirPaso();
  dibujar();
  repintarEnlace();
  revelarIluminado('sel');
  if (pasos.i === pasos.orden.length - 1) detener();
  informar();
}

/** Reproduce los pasos solos; con muchos, más rápido. */
function reproducir() {
  const {pasos} = v.e;
  if (v.timer) return detener();
  const ultimo = pasos.i === pasos.orden.length - 1;
  v.timer = setInterval(() => irAPaso(pasos.i + 1, true), limitar(36000 / pasos.orden.length, 250, 900));
  $('[data-ar="reproducir"]', v.raiz).textContent = 'Pausar';
  if (ultimo) irAPaso(0, true);
}

/** Detiene la reproducción. */
function detener() {
  if (!v?.timer) return;
  clearInterval(v.timer);
  v.timer = null;
  const b = $('[data-ar="reproducir"]', v.raiz);
  if (b) b.textContent = 'Reproducir';
}

/** Vuelve al árbol normal con la rama construida elegida. */
function terminar() {
  const {e} = v, {raiz, encuadre} = e.pasos;
  e.pasos = null;
  e.encuadre = encuadre;
  // El último paso puede estar en una rama que el alumno tenía plegada.
  e.activo = raiz;
  armar();
  elegir(raiz, 'dibujo');
  mostrarNodo(raiz);
  $('[data-ar="construir"]', v.raiz).focus();
}

/* ---------- Exportar ---------- */

/** Descarga el árbol como se ve (con sus ramas plegadas), completo y con los colores del tema. */
function exportar() {
  const css = getComputedStyle(document.documentElement);
  const svg = svgCompleto(v.e.modelo, v.dis, `Árbol sintáctico de ${v.archivo}`, t => css.getPropertyValue(`--${t}`).trim());
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([svg], {type:'image/svg+xml'}));
  a.download = `arbol-${v.archivo.replace(/\.go$/i, '')}.svg`;
  a.click();
  // Firefox empieza la descarga después del clic: revocar ya la cancelaría.
  setTimeout(() => URL.revokeObjectURL(a.href), 10000);
}

/* ---------- Eventos ---------- */

/** Clic en los controles, en un nodo o en su botón de plegar. */
function alPulsar(ev) {
  const accion = ev.target.closest('[data-ar]')?.dataset.ar;
  const {e} = v;
  if (accion) {
    ({
      svg:() => cambiarModo('svg'), lista:() => cambiarModo('lista'),
      mas:() => acercar(1.3), menos:() => acercar(1 / 1.3), ajustar,
      abrir:() => plegando(0, () => { e.abiertos = new Set(recorrer(e.modelo, 0).filter(id => nodo(id).hijos.length)); }),
      resumir:() => { plegando(0, () => { e.abiertos = abiertosIniciales(e.modelo); }); encuadrarInicio(); },
      construir, exportar, terminar, reproducir,
      anterior:() => irAPaso(e.pasos.i - 1), siguiente:() => irAPaso(e.pasos.i + 1)
    })[accion]();
    return;
  }
  // Este clic es el final de un arrastre, no una elección.
  const arrastro = v.arrastro;
  v.arrastro = false;
  if (arrastro || e.pasos) return;
  const plegar = ev.target.closest('[data-plegar]');
  if (plegar) return alternar(+plegar.dataset.plegar);
  const caja = ev.target.closest('[data-n]');
  if (caja) elegir(+caja.dataset.n, v.lienzo ? 'dibujo' : 'lista');
}

/** Cambia entre dibujo y lista, y recuerda la elección. */
function cambiarModo(m) {
  local.set(CLAVE_MODO, m);
  armar();
  $(`[data-ar="${m}"]`, v.raiz).focus();
}

/** Flechas según la posición en el dibujo: arriba al padre, abajo al hijo y a los lados los hermanos. */
function alTeclear(ev) {
  if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
  const {e} = v, n = nodo(e.activo);
  const lado = d => {
    // Sin más hermanos, se pasa a la rama vecina para poder recorrerlo todo.
    for (let m = n; m.padre !== null; m = nodo(m.padre)) {
      const {hijos} = nodo(m.padre), h = hijos[hijos.indexOf(m.id) + d];
      if (h !== undefined) return h;
    }
    return null;
  };
  const ir = id => { if (id !== null && id !== undefined) elegir(id, 'teclado'); };
  const teclas = {'+':() => acercar(1.3), '=':() => acercar(1.3), '-':() => acercar(1 / 1.3), '0':ajustar};
  if (e.pasos) {
    Object.assign(teclas, {
      ArrowRight:() => irAPaso(e.pasos.i + 1), ArrowLeft:() => irAPaso(e.pasos.i - 1),
      Home:() => irAPaso(0), End:() => irAPaso(e.pasos.orden.length - 1), ' ':reproducir, Escape:terminar
    });
  } else {
    Object.assign(teclas, {
      ArrowUp:() => ir(n.padre),
      ArrowDown:() => { if (!n.hijos.length) return; if (e.abiertos.has(n.id)) ir(n.hijos[0]); else alternar(n.id); },
      ArrowRight:() => ir(lado(1)), ArrowLeft:() => ir(lado(-1)),
      Home:() => ir(0), End:() => ir(v.dis.orden.at(-1)),
      Enter:() => alternar(n.id), ' ':() => alternar(n.id)
    });
  }
  if (!teclas[ev.key]) return;
  ev.preventDefault();
  ev.stopPropagation();
  teclas[ev.key]();
}

/** Arrastre, pellizco, rueda y teclado del dibujo. */
function conectarLienzo() {
  const {lienzo} = v, dedos = new Map();
  let inicio = null;
  const punto = ev => { const r = lienzo.getBoundingClientRect(); return {x:ev.clientX - r.left, y:ev.clientY - r.top}; };
  const centro = () => { const [a, b = a] = [...dedos.values()]; return {x:(a.x + b.x) / 2, y:(a.y + b.y) / 2, d:Math.hypot(a.x - b.x, a.y - b.y)}; };

  lienzo.addEventListener('keydown', alTeclear);
  lienzo.addEventListener('pointerdown', ev => {
    if (ev.button) return;
    dedos.set(ev.pointerId, punto(ev));
    if (dedos.size === 1) v.arrastro = false;
    inicio = centro();
  });
  lienzo.addEventListener('pointermove', ev => {
    if (!dedos.has(ev.pointerId)) return;
    dedos.set(ev.pointerId, punto(ev));
    const c = centro();
    if (!v.arrastro) {
      // Un toque siempre tiembla un poco: menos de 6 px sigue siendo un clic.
      if (dedos.size === 1 && Math.hypot(c.x - inicio.x, c.y - inicio.y) < 6) return;
      v.arrastro = true;
      lienzo.setPointerCapture(ev.pointerId);
    }
    const {x, y, k} = v.e.encuadre;
    encuadrar({x:x + c.x - inicio.x, y:y + c.y - inicio.y, k});
    if (dedos.size > 1 && inicio.d > 0) acercar(c.d / inicio.d, c.x, c.y);
    inicio = c;
  });
  const soltar = ev => { dedos.delete(ev.pointerId); if (dedos.size) inicio = centro(); };
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(t => lienzo.addEventListener(t, soltar));
  // Sin captura, soltar fuera del lienzo no avisa y el dedo quedaría contado.
  lienzo.addEventListener('pointerleave', ev => { if (!lienzo.hasPointerCapture(ev.pointerId)) soltar(ev); });
  lienzo.addEventListener('wheel', ev => {
    const paso = ev.deltaMode === 1 ? 16 : 1, p = punto(ev);
    // Ctrl + rueda es también el pellizco del panel táctil.
    if (ev.ctrlKey || ev.metaKey) { ev.preventDefault(); acercar(Math.exp(-ev.deltaY * paso / 300), p.x, p.y); return; }
    const {x, y, k} = v.e.encuadre;
    const [dx, dy] = ev.shiftKey && !ev.deltaX ? [ev.deltaY, 0] : [ev.deltaX, ev.deltaY];
    // En el borde del árbol, la rueda vuelve a mover la página.
    if (encuadrar({x:x - dx * paso, y:y - dy * paso, k})) ev.preventDefault();
  }, {passive:false});
}
