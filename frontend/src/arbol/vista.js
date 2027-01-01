/**
 * Árbol interactivo de la fase sintáctica: SVG de izquierda a derecha con zoom y ramas plegables,
 * cajas anidadas, lista accesible, enlace con el código y construcción paso a paso.
 *
 * Solo hay un árbol en pantalla a la vez, así que el estado es del módulo.
 */
import * as local from '../datos/local.js';
import {categoriasPorPosicion} from '../resaltado.js';
import {ui} from '../estado.js';
import {$, esc} from '../util.js';
import {nodoSVG, ramasSVG, svgCompleto} from './dibujo.js';
import {apagar, iluminar, revelar, revelarIluminado} from './enlace.js';
import {ALTO, FILA, abiertosIniciales, ancestros, cajasIniciales, construccion, crearModelo, distribuir, hijosVisibles, acortar, ocupaVariasLineas, recortar, recorrer, textoDe, tokenEn} from './modelo.js';

const CLAVE_MODO = 'gotutor.arbol.modo';
const CLAVE_TOKENS = 'gotutor.arbol.tokens';
const ZOOM_MIN = .25, ZOOM_MAX = 2.5;
const MARGEN = 12;
// Más niveles de cajas dejarían el código sin ancho; los demás se abren a mano.
const CAJAS = {max:300, niveles:12};

const ICONO = {
  ampliar:'M9 3H3v6M15 3h6v6M9 21H3v-6M15 21h6v-6',
  anterior:'M15 5l-7 7 7 7',
  siguiente:'M9 5l7 7-7 7'
};

// Selección, ramas abiertas y encuadre de cada resultado: se conservan al cambiar de fase.
const estados = new WeakMap();

/** Lo que hay en pantalla: {e, code, archivo, raiz, lienzo, camara, ...} o null sin árbol. */
let v = null;

const limitar = (x, a, b) => Math.min(Math.max(x, a), b);
const botonHTML = (accion, texto, extra = '') => `<button type="button" class="btn sm" data-ar="${accion}" ${extra}>${texto}</button>`;
const iconoHTML = k => `<svg class="ico" viewBox="0 0 24 24" aria-hidden="true"><path d="${ICONO[k]}"/></svg>`;
const nodo = id => v.e.modelo.nodos[id];
/** Nombre de un nodo para la explicación y el lector de pantalla. */
const nombre = n => `${n.tipo}${n.dato ? ` ${recortar(n.dato, 40)}` : ''}`;

/** Estado guardado de un resultado; el modelo se calcula una sola vez. */
function estadoDe(data) {
  if (!estados.has(data)) {
    const modelo = crearModelo(data.ast, data.tokens);
    // `abiertos` se decide al dibujar, con el tamaño del panel; `tocado` avisa de que el alumno ya movió el árbol.
    estados.set(data, {modelo, abiertos:null, cajas:null, todos:local.get(CLAVE_TOKENS, '') === 'todos', tocado:false, sel:null, activo:0, encuadre:null, pasos:null, pendiente:false});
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
  v = {e:estadoDe(data), code, archivo, raiz:$('#view [data-arbol]')};
  if (v.raiz) {
    v.raiz.addEventListener('click', alPulsar);
    v.raiz.addEventListener('input', ev => { if (ev.target.matches('.paso')) irAPaso(+ev.target.value); });
    // En la lista y en las cajas, la selección sigue al foco igual que en el dibujo.
    v.raiz.addEventListener('focusin', ev => { if (ev.target.matches('summary, .leaf, .ar-cajas .nm, .ar-cajas .tx')) elegir(+ev.target.closest('[data-n]').dataset.n, 'teclado'); });
    armar();
  }
  repintarEnlace();
}

/** Suelta lo que sigue vivo fuera del HTML del árbol; el router lo llama al cambiar de vista. */
export function desmontarArbol() {
  if (!v) return;
  cerrarMenu();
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

/** Vista elegida: svg, cajas o lista. */
function modo() {
  const m = local.get(CLAVE_MODO, 'svg');
  return m === 'lista' || m === 'cajas' ? m : 'svg';
}

/** Dibuja los controles y el árbol (en dibujo, cajas o lista) dentro de su panel. */
function armar() {
  cerrarMenu();
  v.observador?.disconnect();
  v.arrastro = false;
  const {e} = v, {pasos} = e;
  const cual = pasos ? 'svg' : modo();
  const opcion = (m, texto) => botonHTML(m, texto, `aria-pressed="${cual === m}"`);
  const conmutador = `<div class="conmutador" role="group" aria-label="Forma de ver el árbol">
    ${opcion('svg', 'Dibujo')}${opcion('cajas', 'Cajas')}${opcion('lista', 'Lista')}</div>`;
  const mas = `<div class="ar-mas">${botonHTML('menu', 'Más', 'aria-expanded="false"')}</div>`;
  v.lienzo = v.camara = v.cajas = null;
  v.colores = categoriasPorPosicion(v.code);
  // En el Cuaderno cada panel ya usa todo el ancho de la página.
  const ampliar = $('.l2-body') ? botonHTML('ampliar', iconoHTML('ampliar'), `aria-pressed="${ui.arbolAmplio}" aria-label="Ampliar el árbol" title="Ampliar el árbol"`) : '';
  if (cual === 'cajas') {
    v.raiz.innerHTML = `<div class="ar-barra">${conmutador}<span class="hueco"></span>${ampliar}${mas}</div>
      <div class="ar-marco"><div class="ar-cajas" role="group" aria-label="Árbol sintáctico en cajas anidadas"></div><div class="ar-pie"><p class="ar-info"></p></div></div>`;
    v.cajas = $('.ar-cajas', v.raiz);
    e.cajas ??= cajasIniciales(e.modelo, {...CAJAS, todos:e.todos});
    destapar(e.activo);
    dibujarCajas();
    informar();
    marcarCajas(true);
    return;
  }
  if (cual === 'lista') {
    v.raiz.innerHTML = `<div class="ar-barra">${conmutador}<span class="hueco"></span>${ampliar}</div><div class="ast">${listaHTML()}</div><p class="ar-info"></p>`;
    marcarLista();
    informar();
    return;
  }
  const zoom = `<div class="ar-zoom">${botonHTML('menos', '−', 'aria-label="Alejar"')}${botonHTML('mas', '+', 'aria-label="Acercar"')}${botonHTML('ajustar', 'Ajustar')}</div>`;
  const barra = pasos
    ? `${botonHTML('anterior', iconoHTML('anterior'), 'aria-label="Paso anterior"')}${botonHTML('siguiente', iconoHTML('siguiente'), 'aria-label="Paso siguiente"')}
       <input type="range" class="paso" min="0" max="${pasos.orden.length - 1}" value="${pasos.i}" aria-label="Paso de la construcción">${botonHTML('terminar', 'Terminar')}`
    : `${conmutador}${botonHTML('construir', '<span class="largo">Construir paso a paso</span><span class="corto" aria-hidden="true">Pasos</span>', 'aria-label="Construir paso a paso"')}<span class="hueco"></span>${ampliar}${mas}`;
  v.raiz.innerHTML = `<div class="ar-barra">${barra}</div>
    <div class="ar-marco"><svg class="ar-lienzo" role="tree" tabindex="0" aria-orientation="vertical" aria-label="Árbol sintáctico. Flechas para moverte, Intro para plegar o abrir."><g class="ar-camara"></g></svg>
      <div class="ar-pie"><p class="ar-info"></p>${zoom}</div></div>`;
  v.lienzo = $('.ar-lienzo', v.raiz);
  v.camara = $('.ar-camara', v.raiz);
  v.pie = $('.ar-pie', v.raiz);
  v.zona = null;
  conectarLienzo();
  informar();
  if (!e.abiertos) abrirInicial();
  if (!pasos) destapar(e.activo);
  redistribuir();
  if (e.encuadre) encuadrar(e.encuadre); else encuadrarInicio();
  if (pasos) seguirPaso();
  // Lo elegido en la tabla o en la lista aún no se ha mostrado en el dibujo.
  else if (e.pendiente) mostrarNodo(e.activo);
  e.pendiente = false;
  dibujar();
  v.observador = new ResizeObserver(alCambiarTamano);
  v.observador.observe(v.lienzo);
}

/** Adapta el árbol al nuevo tamaño del panel; si el alumno aún no lo movió, lo vuelve a abrir a medida. */
function alCambiarTamano() {
  const {e} = v, {w, h} = tamano();
  // El observador avisa también al empezar, con el tamaño que ya se usó.
  if (v.medido?.w === w && v.medido.h === h) return;
  v.medido = {w, h};
  medirPie();
  if (e.tocado || e.pasos) return encuadrar(e.encuadre);
  abrirInicial();
  destapar(e.activo);
  redistribuir();
  encuadrarInicio();
  mostrarNodo(e.activo);
  dibujar();
}

/** Abre las ramas que caben en el panel con la letra a tamaño normal. */
function abrirInicial() {
  const {w, h} = v.medido = tamano();
  const filas = Math.max(8, Math.floor((h - MARGEN - v.altoPie) / FILA));
  v.e.abiertos = abiertosIniciales(v.e.modelo, {ancho:w - 2 * MARGEN, filas, todos:v.e.todos});
}

/** Ramas abiertas de la vista actual: en cajas cabe más código, así que lleva las suyas. */
const ramas = () => v.cajas ? v.e.cajas : v.e.abiertos;

/** Deja a la vista un nodo: abre las ramas que lo esconden. Devuelve si algo cambió. */
function destapar(id) {
  const {e} = v;
  const abiertos = ramas();
  const tapan = ancestros(e.modelo, id).filter(a => !abiertos.has(a));
  tapan.forEach(a => abiertos.add(a));
  const oculto = nodo(id).auto && !e.todos;
  if (oculto) e.todos = true;
  return tapan.length > 0 || oculto;
}

/** Recalcula las posiciones tras plegar, abrir o entrar en la construcción. */
function redistribuir() {
  const {modelo, abiertos, pasos, todos} = v.e;
  v.dis = pasos ? distribuir(modelo, () => true, pasos.raiz, todos) : distribuir(modelo, id => abiertos.has(id), 0, todos);
  v.zona = null;
}

/* ---------- Encuadre: desplazamiento y zoom ---------- */

const tamano = () => ({w:v.lienzo.clientWidth || 1, h:v.lienzo.clientHeight || 1});

/** Mide la franja de la explicación y el zoom: va encima del dibujo y ningún nodo debe quedar debajo. */
const medirPie = () => { v.altoPie = v.pie.offsetHeight + 12; };

/** Aplica un encuadre sin dejar que el árbol salga de la vista; devuelve si algo se movió. */
function encuadrar({x, y, k}) {
  const {w, h} = tamano(), antes = v.e.encuadre, {ancho, anchoTipos, alto} = v.dis;
  const entra = a => a * k + 2 * MARGEN <= w + 1;
  // Si lo único que no cabe es la columna de tipos, se quita antes que cortarla.
  const tipos = entra(anchoTipos) || !entra(ancho);
  const dentro = (p, lado, contenido, fin) => {
    const otro = lado - fin - contenido * k;
    return limitar(p, Math.min(MARGEN, otro), MARGEN);
  };
  const e = {x:dentro(x, w, tipos ? anchoTipos : ancho, MARGEN), y:dentro(y, h, alto, v.altoPie), k};
  v.e.encuadre = e;
  v.camara.setAttribute('transform', `translate(${e.x} ${e.y}) scale(${k})`);
  // Se dibuja solo la zona visible y un borde: así un árbol enorme se mueve sin trabarse.
  const z = v.zona;
  if (!z || z.k !== k || v.tipos !== tipos || -e.x / k < z.x0 || (w - e.x) / k > z.x1 || -e.y / k < z.y0 || (h - e.y) / k > z.y1) {
    v.tipos = tipos;
    dibujar();
  }
  return !antes || Math.abs(antes.x - e.x) > .5 || Math.abs(antes.y - e.y) > .5 || antes.k !== k;
}

/** Acerca o aleja dejando quieto el punto (px, py) del lienzo. */
function acercar(factor, px, py) {
  const {w, h} = tamano(), {x, y, k} = v.e.encuadre;
  const cx = px ?? w / 2, cy = py ?? h / 2;
  v.e.tocado = true;
  const nuevo = limitar(k * factor, ZOOM_MIN, ZOOM_MAX);
  encuadrar({x:cx - (cx - x) * nuevo / k, y:cy - (cy - y) * nuevo / k, k:nuevo});
}

/** Encaja el árbol entero, o lo que quepa con el zoom mínimo. */
function ajustar() {
  const {w, h} = tamano();
  v.e.tocado = true;
  const k = Math.min((w - 2 * MARGEN) / v.dis.ancho, (h - MARGEN - v.altoPie) / v.dis.alto);
  encuadrar({x:MARGEN, y:MARGEN, k:limitar(k, ZOOM_MIN, 1)});
}

/** Primer encuadre: desde el inicio del código y con la letra a tamaño normal. */
const encuadrarInicio = () => encuadrar({x:MARGEN, y:MARGEN, k:1});

/** Mueve el árbol lo justo para que un nodo se vea completo. */
function mostrarNodo(id) {
  const p = v.dis.pos.get(id);
  if (!p) return;
  const {w, h} = tamano(), {x, y, k} = v.e.encuadre, alto = h - v.altoPie;
  const izq = x + p.x * k, der = izq + p.w * k, cy = y + p.y * k, medio = ALTO / 2 * k;
  let dx = 0;
  if (izq < MARGEN || der - izq > w - 2 * MARGEN) dx = MARGEN - izq;
  else if (der > w - MARGEN) dx = w - MARGEN - der;
  const dy = cy - medio < 4 || cy + medio > alto ? alto / 2 - cy : 0;
  if (dx || dy) encuadrar({x:x + dx, y:y + dy, k});
}

/* ---------- Dibujo ---------- */

/** Dibuja los nodos de la zona visible, con la selección y el paso actual. */
function dibujar() {
  if (!v.e.encuadre) return;
  const {modelo, pasos, sel, activo} = v.e, {pos, orden, hijos} = v.dis;
  const {w, h} = tamano(), {x, y, k} = v.e.encuadre;
  const bw = w / k / 2, bh = h / k / 2;
  const z = v.zona = {k, x0:-x / k - bw, x1:(w - x) / k + bw, y0:-y / k - bh, y1:(h - y) / k + bh};
  const nacido = id => !pasos || pasos.nace.get(id) <= pasos.i;
  const actual = pasos ? pasos.orden[pasos.i] : sel;
  const camino = new Set(actual === null ? [] : [actual, ...ancestros(modelo, actual)]);
  // Con la raíz elegida todo está dentro: marcarlo entero no diría nada.
  const dentro = id => {
    if (!actual) return false;
    for (let p = modelo.nodos[id].padre; p !== null; p = modelo.nodos[p].padre) if (p === actual) return true;
    return false;
  };

  const ramas = [], marcadas = [], cajas = [];
  for (const id of orden) {
    if (!nacido(id)) continue;
    const p = pos.get(id), suyos = hijos.get(id);
    if (suyos) {
      if (p.y1 >= z.y0 && p.y0 <= z.y1 && p.x <= z.x1) {
        // Los extremos van siempre, para que el tronco llegue de punta a punta.
        const cerca = suyos.filter(c => { const {y} = pos.get(c); return y === p.y0 || y === p.y1 || (y > z.y0 && y < z.y1); });
        const marca = id === actual ? actual !== 0 : dentro(id);
        ramas.push(ramasSVG(p, cerca.map(c => pos.get(c)), marca ? 'dentro' : ''));
        const sigue = camino.has(id) && suyos.find(c => camino.has(c));
        if (sigue) marcadas.push(ramasSVG(p, [pos.get(sigue)], 'camino'));
      }
    }
    // El nodo activo se dibuja siempre: aria-activedescendant tiene que apuntar a algo.
    const fin = v.tipos && modelo.nodos[id].lexema !== undefined ? v.dis.anchoTipos : p.x + p.w;
    if (id !== activo && (p.y + ALTO < z.y0 || p.y - ALTO > z.y1 || p.x > z.x1 || fin < z.x0)) continue;
    cajas.push(cajaSVG(modelo.nodos[id], p, {actual, activo, clase:id === actual ? 'sel' : camino.has(id) ? 'camino' : dentro(id) ? 'dentro' : ''}));
  }
  v.camara.innerHTML = ramas.join('') + marcadas.join('') + cajas.join('');
  if (pos.has(activo) && nacido(activo)) v.lienzo.setAttribute('aria-activedescendant', `ar-${activo}`);
  else v.lienzo.removeAttribute('aria-activedescendant');
}

/** Un nodo del dibujo, con sus atributos de accesibilidad y el botón de plegar. */
function cajaSVG(n, p, {actual, activo, clase}) {
  const {pasos} = v.e, {hijos, tipoX} = v.dis;
  const abierto = hijos.has(n.id), conHijos = n.hijos.length > 0;
  const hermanos = n.padre === null || n.id === pasos?.raiz ? [n.id] : hijos.get(n.padre);
  const color = n.lexema === undefined ? '' : ` k-${v.colores.get(`${n.linea}:${n.columna}`) || 'op'}`;
  // Dentro de role="tree" no puede haber botones: con teclado se pliega con Intro.
  const plegar = conHijos && !pasos
    ? `<g class="plegar" data-plegar="${n.id}"><rect x="${p.w - 13}" y="-${ALTO / 2}" width="26" height="${ALTO}"/><circle cx="${p.w}" r="7"/><path d="M${p.w - 3.5} 0h7${abierto ? '' : `M${p.w} -3.5v7`}"/></g>` : '';
  const titulo = n.token === null ? nombre(n) : `Token ${nombre(n)}`;
  const atributos = `id="ar-${n.id}" data-n="${n.id}" role="treeitem" aria-level="${n.nivel + 1}" aria-setsize="${hermanos.length}" aria-posinset="${hermanos.indexOf(n.id) + 1}" aria-selected="${n.id === actual}" ${conHijos ? `aria-expanded="${abierto}"` : ''} aria-label="${esc(`${titulo}, línea ${n.linea}${n.error ? ', con error' : ''}`)}"`;
  return nodoSVG(n, p, {abierto, tipoX:v.tipos ? tipoX : null, clase:`${clase}${n.id === activo ? ' activo' : ''}${color}`, atributos, extra:plegar});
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

/* ---------- Cajas anidadas ---------- */

/** Dibuja cada nodo como una caja alrededor de su código. */
function dibujarCajas() {
  const {modelo, cajas, todos} = v.e, {nodos, tokens} = modelo;
  const item = (id, enFila) => {
    const n = nodos[id], bad = n.error ? ' bad' : '';
    if (n.lexema !== undefined) {
      const color = v.colores.get(`${n.linea}:${n.columna}`) || 'op';
      return `<button type="button" class="tx k-${color}${bad}" id="ar-${id}" data-n="${id}" title="${esc(n.tipoToken)}">${esc(acortar(n.lexema, 40))}</button>`;
    }
    const abierta = cajas.has(id), hijos = abierta ? hijosVisibles(modelo, id, todos) : [];
    // Lo que cabe en una línea de código se lee en una línea de cajas.
    const varias = ocupaVariasLineas(n, tokens);
    const plegar = n.hijos.length
      ? `<button type="button" class="pl" data-plegar="${id}" aria-expanded="${abierta}" aria-label="Abrir ${esc(nombre(n))}">${abierta ? '−' : '+'}</button>` : '';
    return `<div class="caja${enFila ? ' fila' : ''}${bad}" id="ar-${id}" data-n="${id}"><div class="cab"><button type="button" class="nm">${esc(n.tipo)}${n.dato && !hijos.length ? ` <span class="nd">${esc(recortar(n.dato, 40))}</span>` : ''}</button>${plegar}</div>${hijos.map(h => item(h, !varias)).join('')}</div>`;
  };
  v.cajas.innerHTML = item(0, false);
}

/** Marca en las cajas el nodo elegido y su camino a la raíz; con `mostrar`, desplaza hasta él. */
function marcarCajas(mostrar) {
  v.cajas.querySelectorAll('.sel, .camino').forEach(el => el.classList.remove('sel', 'camino'));
  const {sel, modelo} = v.e;
  if (sel === null) return;
  const el = $(`#ar-${sel}`, v.cajas);
  el.classList.add('sel');
  ancestros(modelo, sel).forEach(a => $(`#ar-${a}`, v.cajas).classList.add('camino'));
  if (mostrar) mostrarCaja($('.nm', el) || el);
}

/** Desplaza las cajas en ambos ejes para que `el` no quede fuera ni detrás de la explicación. */
function mostrarCaja(el) {
  const c = v.cajas.getBoundingClientRect(), r = el.getBoundingClientRect();
  const abajo = Math.min(c.bottom, $('.ar-pie', v.raiz).getBoundingClientRect().top) - 4;
  if (r.top < c.top || r.bottom > abajo) v.cajas.scrollTop += (r.top + r.bottom - c.top - abajo) / 2;
  if (r.left < c.left || r.right > c.right) v.cajas.scrollLeft += r.left - c.left - MARGEN;
}

/** Cambia qué cajas se ven, sin perder la selección ni el foco. */
function cambiarCajas(cambio) {
  const {e} = v;
  cambio();
  const visible = id => ancestros(e.modelo, id).every(a => e.cajas.has(a)) && (e.todos || !nodo(id).auto);
  // Si lo elegido quedó dentro de una caja plegada, pasa a la que lo contiene.
  let id = e.sel;
  while (id !== null && !visible(id)) id = nodo(id).padre;
  dibujarCajas();
  // Si la selección sigue a la vista o en otra rama, el alumno se queda donde está mirando.
  if (id !== e.sel) elegir(id, 'lista'); else marcarCajas(false);
}

/* ---------- Selección ---------- */

/**
 * Elige un nodo e ilumina juntos el nodo, sus tokens y su código. `origen`
 * (dibujo, lista, teclado o codigo) evita mover lo que el alumno está mirando.
 */
function elegir(id, origen) {
  const {e} = v;
  e.sel = e.activo = id;
  informar(origen);
  if (v.lienzo) {
    if (destapar(id)) redistribuir();
    // La explicación pudo crecer y tapar el nodo que se acaba de tocar.
    mostrarNodo(id);
    dibujar();
  } else {
    e.pendiente = true;
    if (v.cajas) {
      if (destapar(id)) dibujarCajas();
      marcarCajas(true);
    } else if (v.raiz) marcarLista();
  }
  repintarEnlace();
  if (origen !== 'codigo') revelarIluminado('sel');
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
  v?.raiz?.querySelectorAll('.hl').forEach(n => n.classList.remove('hl'));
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
  caja.setAttribute('aria-live', origen === 'teclado' ? 'off' : 'polite');
  // Reescribir lo mismo haría que el lector de pantalla lo repita.
  const decir = html => {
    if (caja.dataset.html !== html) { caja.innerHTML = html; caja.dataset.html = html; }
    if (v.lienzo) medirPie();
  };
  const id = pasos ? pasos.orden[pasos.i] : sel;
  if (id === null) {
    decir('');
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
    const forma = n.token === null ? ` y forma <b>${esc(n.tipo)}</b>` : '';
    decir(`El token ${codigo} es <b>${esc(t.tipo)}</b>${forma}. Hacia la raíz: ${esc(camino.length > 4 ? `${camino.slice(0, 3).join(', ')}… ${camino.at(-1)}` : camino.join(', ') || 'es la raíz')}.`);
  }
}

/* ---------- Plegar ---------- */

/** Ejecuta un cambio de ramas dejando quieto en pantalla el nodo `ancla`. */
function plegando(ancla, cambio) {
  const {e} = v, antes = v.dis.pos.get(ancla), {x, y, k} = e.encuadre;
  e.tocado = true;
  cambio();
  redistribuir();
  // Si el nodo activo quedó dentro de una rama plegada, pasa a su ancestro visible.
  // Lo mismo si era un ';' automático que se acaba de ocultar.
  while (!v.dis.pos.has(e.activo)) e.activo = nodo(e.activo).padre;
  const ahora = v.dis.pos.get(ancla) || antes;
  encuadrar({x:x + (antes.x - ahora.x) * k, y:y + (antes.y - ahora.y) * k, k});
  dibujar();
}

/** Abre o cierra una rama. */
function alternar(id) {
  const abiertos = ramas();
  if (!nodo(id).hijos.length) return;
  if (v.cajas) {
    cambiarCajas(() => { if (!abiertos.delete(id)) abiertos.add(id); });
    const boton = $(`[data-plegar="${id}"]`, v.cajas);
    boton.focus({preventScroll:true});
    mostrarCaja(boton);
    return;
  }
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
  e.tocado = true;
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

/** Va al paso `i`, sin pasarse del primero ni del último. */
function irAPaso(i) {
  const {pasos} = v.e;
  pasos.i = limitar(i, 0, pasos.orden.length - 1);
  informar();
  seguirPaso();
  dibujar();
  repintarEnlace();
  revelarIluminado('sel');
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
    if (accion !== 'menu' && v.menu) { cerrarMenu(); $('[data-ar="menu"]', v.raiz).focus(); }
    ({
      menu:() => v.menu ? cerrarMenu() : abrirMenu(), ampliar, tokens:alternarTokens,
      svg:() => cambiarModo('svg'), cajas:() => cambiarModo('cajas'), lista:() => cambiarModo('lista'),
      mas:() => acercar(1.3), menos:() => acercar(1 / 1.3), ajustar,
      abrir:abrirTodo,
      resumir:() => { if (v.cajas) return cambiarCajas(() => { e.cajas = cajasIniciales(e.modelo, {...CAJAS, todos:e.todos}); }); plegando(0, abrirInicial); encuadrarInicio(); e.tocado = false; },
      construir, exportar, terminar,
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

/* ---------- Menú y ancho ---------- */

/** Abre el menú con las acciones menos usadas. */
function abrirMenu() {
  const boton = $('[data-ar="menu"]', v.raiz);
  const item = (accion, texto, extra = '') => `<li><button type="button" data-ar="${accion}" ${extra}>${texto}</button></li>`;
  boton.insertAdjacentHTML('afterend', `<ul class="ar-menu">
    ${item('abrir', 'Abrir todo')}${item('resumir', 'Resumir')}
    ${item('tokens', `Mostrar los <code>;</code> automáticos<span class="ck">${v.e.todos ? '✓' : ''}</span>`, `aria-pressed="${v.e.todos}"`)}
    ${v.cajas ? '' : item('exportar', 'Exportar SVG')}</ul>`);
  boton.setAttribute('aria-expanded', 'true');
  v.menu = new AbortController();
  const {signal} = v.menu;
  document.addEventListener('pointerdown', ev => { if (!ev.target.closest('.ar-mas')) cerrarMenu(); }, {signal});
  v.raiz.addEventListener('focusout', ev => { if (ev.relatedTarget && !ev.relatedTarget.closest('.ar-mas')) cerrarMenu(); }, {signal});
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape') { cerrarMenu(); boton.focus(); } }, {signal});
  $('.ar-menu button', v.raiz).focus();
}

/** Cierra el menú, si está abierto. */
function cerrarMenu() {
  if (!v?.menu) return;
  v.menu.abort();
  v.menu = null;
  $('.ar-menu', v.raiz)?.remove();
  $('[data-ar="menu"]', v.raiz)?.setAttribute('aria-expanded', 'false');
}

/** Abre todas las ramas de la vista actual. */
function abrirTodo() {
  const {e} = v, todas = new Set(recorrer(e.modelo, 0).filter(id => nodo(id).hijos.length));
  if (v.cajas) cambiarCajas(() => { e.cajas = todas; });
  else plegando(0, () => { e.abiertos = todas; });
}

/** Muestra u oculta los ';' que inserta el lexer, y recuerda la elección. */
function alternarTokens() {
  const {e} = v;
  local.set(CLAVE_TOKENS, e.todos ? '' : 'todos');
  if (v.cajas) return cambiarCajas(() => { e.todos = !e.todos; });
  plegando(0, () => { e.todos = !e.todos; });
  // Un ';' que se oculta no puede seguir elegido.
  if (e.sel !== null && nodo(e.sel).auto && !e.todos) elegir(nodo(e.sel).padre, 'dibujo');
}

/** Da al árbol todo el ancho de Análisis libre, o lo devuelve a su columna. */
function ampliar() {
  ui.arbolAmplio = !ui.arbolAmplio;
  $('.l2-body').classList.toggle('amplio', ui.arbolAmplio);
  $('[data-ar="ampliar"]', v.raiz).setAttribute('aria-pressed', ui.arbolAmplio);
}

/** Cambia entre dibujo, cajas y lista, y recuerda la elección. */
function cambiarModo(m) {
  local.set(CLAVE_MODO, m);
  armar();
  $(`[data-ar="${m}"]`, v.raiz).focus();
}

/** Flechas según la posición en el dibujo: izquierda al padre, derecha al hijo, y arriba y abajo los hermanos. */
function alTeclear(ev) {
  if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
  const {e} = v, n = nodo(e.activo);
  const lado = d => {
    // Sin más hermanos, se pasa a la rama vecina para poder recorrerlo todo.
    for (let m = n; m.padre !== null; m = nodo(m.padre)) {
      const hijos = v.dis.hijos.get(m.padre), h = hijos[hijos.indexOf(m.id) + d];
      if (h !== undefined) return h;
    }
    return null;
  };
  const ir = id => { if (id !== null && id !== undefined) elegir(id, 'teclado'); };
  const teclas = {'+':() => acercar(1.3), '=':() => acercar(1.3), '-':() => acercar(1 / 1.3), '0':ajustar};
  if (e.pasos) {
    Object.assign(teclas, {
      ArrowRight:() => irAPaso(e.pasos.i + 1), ArrowLeft:() => irAPaso(e.pasos.i - 1),
      Home:() => irAPaso(0), End:() => irAPaso(e.pasos.orden.length - 1), Escape:terminar
    });
  } else {
    Object.assign(teclas, {
      ArrowLeft:() => ir(n.padre),
      ArrowRight:() => { if (!n.hijos.length) return; if (v.dis.hijos.has(n.id)) ir(v.dis.hijos.get(n.id)[0]); else alternar(n.id); },
      ArrowDown:() => ir(lado(1)), ArrowUp:() => ir(lado(-1)),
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
      v.arrastro = v.e.tocado = true;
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
    v.e.tocado = true;
    // Ctrl + rueda es también el pellizco del panel táctil.
    if (ev.ctrlKey || ev.metaKey) { ev.preventDefault(); acercar(Math.exp(-ev.deltaY * paso / 300), p.x, p.y); return; }
    const {x, y, k} = v.e.encuadre;
    const [dx, dy] = ev.shiftKey && !ev.deltaX ? [ev.deltaY, 0] : [ev.deltaX, ev.deltaY];
    // En el borde del árbol, la rueda vuelve a mover la página.
    if (encuadrar({x:x - dx * paso, y:y - dy * paso, k})) ev.preventDefault();
  }, {passive:false});
}
