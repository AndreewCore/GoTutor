/** Vistas del curso: la lista de módulos y cada módulo. */
import {usuarioActual} from '../auth.js';
import {MASCOT} from '../componentes.js';
import {buscarCaso} from '../datos/catalogo.js';
import {buscarModulo, cargarCurso, curso, retos} from '../datos/curso.js';
import {cargarProgreso, faltaProgreso, olvidarProgreso, progreso} from '../datos/progreso.js';
import {ui} from '../estado.js';
import {codeView} from '../resaltado.js';
import {$, esc} from '../util.js';

const FASES = {lex:['info', 'Léxico'], syn:['warn', 'Sintáctico'], sem:['ok', 'Semántico']};

/** Texto del curso a HTML: admite `código` y **negrita**. */
export const texto = s => esc(s).replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>');

/** Etiqueta de color de una fase. */
export const pillFase = fase => `<span class="pill ${FASES[fase][0]}">${FASES[fase][1]}</span>`;

/** Dice si hay un progreso que mostrar: el de una cuenta, en un servidor que lo guarda. */
const conProgreso = () => curso().guarda && !usuarioActual().invitado;

/** Etiqueta de un reto según si la cuenta ya lo aprobó; vacía si no hay cuenta. */
export function pillReto(id) {
  if (!conProgreso()) return '';
  return progreso().retos[id] ? '<span class="pill ok"><i></i>Aprobado</span>' : '<span class="pill muted">Pendiente</span>';
}

/* ---------- Carga ---------- */

let fallo = null;

/** Dice si ya se puede dibujar el curso. */
const listo = () => curso() && !faltaProgreso();

/** Descarga lo que falte y llama a `redibujar`. */
async function cargar(redibujar) {
  fallo = null;
  try {
    await Promise.all([cargarCurso(), faltaProgreso() && cargarProgreso()]);
  } catch (err) {
    fallo = err.message;
  }
  redibujar();
}

/**
 * HTML de una vista del curso cuando su contenido ya está; si no, un aviso de carga.
 * bindCurso() termina la carga.
 */
export function conCurso(html) {
  if (listo()) return html();
  if (fallo) return `<div class="page"><div class="ni"><b>No se pudo abrir el curso</b><p>${esc(fallo)}</p><button class="btn primary sm" data-act="curso-reintentar">Reintentar</button></div></div>`;
  return '<p class="page" role="status">Cargando el curso…</p>';
}

/** Si falta algo, lo descarga y vuelve a dibujar con `redibujar`, salvo que ya se esté en otra vista. */
export function bindCurso(redibujar) {
  if (listo() || fallo) { fallo = null; return; }
  const {view, param} = ui;
  cargar(() => { if (ui.view === view && ui.param === param) redibujar(); });
}

/* ---------- Avisos ---------- */

/** Aviso sobre dónde queda el progreso, cuando no se guarda o no se pudo leer. */
export function avisoProgreso() {
  const aviso = (html, boton = '') => `<div class="cu-aviso"><p>${html}</p>${boton}</div>`;
  if (!curso().guarda) return aviso('<b>Tu progreso no se guardará.</b> Este servidor no tiene conexión con la nube. Puedes practicar y comprobar tus soluciones igual.');
  if (usuarioActual().invitado) {
    return aviso('<b>Practicas como invitado.</b> Comprueba tus soluciones cuanto quieras; para guardar lo que apruebes necesitas una cuenta.',
      '<button class="btn sm" data-act="login">Iniciar sesión con Google</button>');
  }
  if (progreso().fallo) return aviso('<b>No se pudo leer tu progreso.</b> Lo que apruebes se guardará igual.', '<button class="btn sm" data-act="curso-reintentar">Reintentar</button>');
  return '';
}

/** Barra de avance con su texto. */
const avance = (hechos, total, que) => `<div class="cu-avance"><progress max="${total}" value="${hechos}" aria-label="${que}"></progress><span>${hechos} de ${total} ${que}</span></div>`;

/** Cuántos ids están en un mapa del progreso. */
const hechos = (ids, mapa) => ids.filter(id => mapa[id]).length;

/* ---------- Lista de módulos ---------- */

function tarjeta(m, i) {
  const p = progreso(), total = m.retos.length, n = hechos(m.retos.map(r => r.id), p.retos);
  const datos = conProgreso() ? avance(n, total, 'retos') + avance(hechos(m.casos, p.casos), m.casos.length, 'casos vistos')
    : `<p class="cu-avance">${total} retos, ${m.casos.length} casos</p>`;
  return `<li class="card cu-modulo"><div class="card-h"><span class="pill ${n === total ? 'ok' : 'muted'}">Módulo ${i + 1}</span><h2><a href="#curso/${m.id}">${esc(m.titulo)}</a></h2></div>
    <div class="cu-avances">${datos}</div></li>`;
}

function lista() {
  const {modulos} = curso(), p = progreso(), todos = retos(), casos = modulos.flatMap(m => m.casos);
  const sigue = todos.find(r => !p.retos[r.id]);
  const guarda = conProgreso();
  return `<div class="page curso">
    <div class="intro">${MASCOT}<div><h1>Curso de Go</h1><p>${modulos.length} módulos cortos. Cada uno explica una idea, la muestra en un programa y termina con retos que califica el analizador.</p></div>
      <aside class="card blank start"><h2>${guarda ? 'Mi progreso' : 'Empieza aquí'}</h2>
        ${guarda ? avance(hechos(todos.map(r => r.id), p.retos), todos.length, 'retos aprobados') + avance(hechos(casos, p.casos), casos.length, 'casos vistos') : '<p>Los módulos van en orden, pero puedes entrar a cualquiera.</p>'}
        ${sigue ? `<a class="btn primary sm" href="#reto/${sigue.id}">${guarda && Object.keys(p.retos).length ? 'Seguir con' : 'Primer reto:'} ${esc(sigue.titulo)}</a>` : '<p><b>Aprobaste todos los retos.</b></p>'}</aside>
    </div>
    ${avisoProgreso()}
    <ol class="grid cu-modulos">${modulos.map(tarjeta).join('')}</ol>
    <p class="cu-pie">Un <b>caso visto</b> es un programa del catálogo de errores que analizaste tal cual con tu cuenta. Muestra que recorriste el catálogo, no que lo aprendiste: para eso están los retos.</p>
  </div>`;
}

/* ---------- Un módulo ---------- */

/** Enlace a un reto del módulo. */
const filaReto = r => `<li><a class="cu-reto" href="#reto/${r.id}"><span><b>${esc(r.titulo)}</b><small>${r.tipo === 'corrige' ? 'Corrige el programa' : 'Provoca el error'}</small></span>${pillReto(r.id)}</a></li>`;

/** Un caso del catálogo, con el botón que lo analiza. */
function filaCaso(id) {
  const c = buscarCaso(id), visto = progreso().casos[id];
  return `<li>${pillFase(c.fase)}<span class="cu-msg">${esc(c.mensaje)}</span>${visto ? '<span class="pill ok"><i></i>Visto</span>' : ''}
    <button class="btn sm" data-act="open-doc" data-caso="${id}" aria-label="Analizar: ${esc(c.mensaje)}">Analizar</button></li>`;
}

function modulo(m) {
  const {modulos} = curso(), i = modulos.indexOf(m), antes = modulos[i - 1], despues = modulos[i + 1];
  return `<article class="page curso cu-uno">
    <p class="crumb"><a href="#curso">Curso</a> / Módulo ${i + 1}</p>
    <h1>${esc(m.titulo)}</h1>
    ${m.explicacion.map(p => `<p>${texto(p)}</p>`).join('')}
    <section class="panel cu-ejemplo"><div class="ph"><h2 class="pt">Ejemplo</h2><button class="btn sm" data-act="open-modulo" data-id="${m.id}">Abrir en Análisis libre</button></div>${codeView(m.ejemplo)}</section>
    <p>${texto(m.nota)}</p>
    <h2>Retos</h2>
    ${avisoProgreso()}
    <ul class="cu-retos">${m.retos.map(filaReto).join('')}</ul>
    <h2>Casos del catálogo</h2>
    <p>Programas cortos que rompen las reglas de este módulo. Analízalos para ver cómo se detecta cada error. Con tu cuenta quedan como vistos.</p>
    <ul class="cu-casos">${m.casos.map(filaCaso).join('')}</ul>
    <nav class="cu-nav" aria-label="Otros módulos">${antes ? `<a class="btn" href="#curso/${antes.id}">‹ ${esc(antes.titulo)}</a>` : '<span></span>'}${despues ? `<a class="btn" href="#curso/${despues.id}">${esc(despues.titulo)} ›</a>` : ''}</nav>
  </article>`;
}

/** HTML de la vista: un módulo, o la lista si no se pide uno que exista. */
export const viewCurso = id => conCurso(() => {
  const m = id && buscarModulo(id);
  return m ? modulo(m) : lista();
});

/** Vuelve a intentar la carga después de un fallo. */
export function reintentarCurso(redibujar) {
  olvidarProgreso();
  $('#view').innerHTML = '<p class="page" role="status">Cargando el curso…</p>';
  redibujar();
}
