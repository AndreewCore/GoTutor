/** Vistas del curso: la lista de módulos y cada módulo. */
import {usuarioActual} from '../auth.js';
import {MASCOT} from '../componentes.js';
import {buscarCaso} from '../datos/catalogo.js';
import {buscarModulo, cargarCurso, curso} from '../datos/curso.js';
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
  if (!curso().guarda) return aviso('<b>Tu progreso no se guardará.</b> Este servidor no tiene conexión con la nube.');
  if (usuarioActual().invitado) {
    return aviso('<b>Practicas como invitado.</b> Para guardar lo que apruebes necesitas una cuenta.',
      '<button class="btn sm" data-act="login">Iniciar sesión con Google</button>');
  }
  if (progreso().fallo) return aviso('<b>No se pudo leer tu progreso.</b> Lo que apruebes se guardará igual.', '<button class="btn sm" data-act="curso-reintentar">Reintentar</button>');
  return '';
}

/**
 * Barra de avance dividida en secciones, cada una `[hechos, total]`.
 * La cifra exacta solo se anuncia a los lectores de pantalla: a la vista basta la barra.
 */
function avance(nombre, secciones) {
  const suma = i => secciones.reduce((n, s) => n + s[i], 0), n = suma(0), total = suma(1);
  return `<div class="cu-avance"><span aria-hidden="true">${nombre}</span><div class="cu-barra" role="progressbar" aria-label="${nombre}" aria-valuemin="0" aria-valuemax="${total}" aria-valuenow="${n}" aria-valuetext="${n} de ${total}">${secciones.map(([v, max]) => `<progress max="${max}" value="${v}" aria-hidden="true"></progress>`).join('')}</div></div>`;
}

/** Una sección por elemento, con los `n` primeros llenos. */
const unoAUno = (n, total) => Array.from({length:total}, (_, i) => [i < n ? 1 : 0, 1]);

/** Cuántos ids están en un mapa del progreso. */
const hechos = (ids, mapa) => ids.filter(id => mapa[id]).length;

/* ---------- Lista de módulos ---------- */

function tarjeta(m, i) {
  const p = progreso(), total = m.retos.length, n = hechos(m.retos.map(r => r.id), p.retos);
  const datos = conProgreso() ? `<div class="cu-avances">${avance('Retos', unoAUno(n, total))}${avance('Casos', unoAUno(hechos(m.casos, p.casos), m.casos.length))}</div>` : '';
  return `<li class="card cu-modulo"><div class="card-h"><span class="pill ${n === total ? 'ok' : 'muted'}">Módulo ${i + 1}</span><h2><a href="#curso/${m.id}">${esc(m.titulo)}</a></h2></div>${datos}</li>`;
}

function lista() {
  const {modulos} = curso(), p = progreso();
  const sigue = modulos.findIndex(m => m.retos.some(r => !p.retos[r.id]));
  const guarda = conProgreso();
  return `<div class="page curso">
    <div class="intro">${MASCOT}<div><h1>Curso de Go</h1><p>${modulos.length} módulos cortos, cada uno con un ejemplo y retos.</p></div>
      <aside class="card blank start"><h2>${guarda ? 'Mi progreso' : 'Empieza aquí'}</h2>
        ${guarda ? avance('Retos', modulos.map(m => [hechos(m.retos.map(r => r.id), p.retos), m.retos.length])) + avance('Casos', modulos.map(m => [hechos(m.casos, p.casos), m.casos.length])) : ''}
        ${sigue < 0 ? '<p><b>Aprobaste todos los retos.</b></p>' : `<a class="btn primary sm" href="#curso/${modulos[sigue].id}">${guarda && Object.keys(p.retos).length ? 'Seguir' : 'Empezar'} módulo ${sigue + 1}</a>`}</aside>
    </div>
    ${avisoProgreso()}
    <ol class="grid cu-modulos">${modulos.map(tarjeta).join('')}</ol>
    ${guarda ? '<p class="cu-pie"><b>Casos:</b> programas del catálogo que analizaste tal cual. Verlos no demuestra que los aprendiste; para eso están los retos.</p>' : ''}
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
    <p>Analízalos para ver cómo se detecta cada error.</p>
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
