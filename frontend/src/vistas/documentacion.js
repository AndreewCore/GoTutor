/** Vista Documentación: la especificación de Go anotada con lo que comprueba GoTutor. */
import {buscarCaso, fragmento} from '../datos/catalogo.js';
import {CAPITULOS, ESPEC} from '../datos/especificacion.js';
import {MASCOT} from '../componentes.js';
import {codeView} from '../resaltado.js';
import {$, esc, plural} from '../util.js';

const FASES = {
  lex:{nombre:'Léxico', clase:'info'},
  syn:{nombre:'Sintáctico', clase:'warn'},
  sem:{nombre:'Semántico', clase:'ok'},
  ej:{nombre:'Solo al ejecutar', clase:'muted'}
};

/** Etiqueta de color de una fase. */
const pill = fase => `<span class="pill ${FASES[fase].clase}">${FASES[fase].nombre}</span>`;

/** Enlace a una sección del documento oficial. */
const oficial = (id, texto) => `<a href="${ESPEC.url}#${id}" target="_blank" rel="noopener">${texto}</a>`;

/** Un ejemplo con su resultado y el botón que lo abre en Análisis libre. */
function ejemplo(mal, codigo, datos, error = '') {
  return `<figure class="doc-ej ${mal ? 'mal' : 'bien'}">
    <figcaption>${mal ? 'Se rechaza' : 'Se acepta'}<button class="btn sm" data-act="open-doc" ${datos}>Analizar</button></figcaption>
    <div class="snip">${codeView(codigo)}</div>
    ${error}
  </figure>`;
}

/** El ejemplo del catálogo que rompe la regla, con la fase y el mensaje que da GoTutor. */
function ejemploMal(id) {
  const c = buscarCaso(id);
  return ejemplo(true, fragmento(c.codigo), `data-caso="${id}"`, `<p class="doc-err">${pill(c.fase)} ${esc(c.mensaje)}</p>`);
}

/** Una regla: la cita oficial, la explicación y sus ejemplos. */
function punto(seccion, p, i) {
  const ejemplos = (p.bien ? ejemplo(false, p.bien, `data-id="${seccion.id}" data-i="${i}"`) : '') + (p.caso ? ejemploMal(p.caso) : '');
  const cita = p.cita ? `<blockquote lang="en" cite="${ESPEC.url}#${p.de || seccion.id}"><p>${esc(p.cita)}</p>${p.de ? `<footer>${oficial(p.de, p.de.replaceAll('_', ' '))}</footer>` : ''}</blockquote>` : '';
  return `<div class="doc-punto${cita ? '' : ' sin-cita'}">${cita}<p class="doc-nota">${esc(p.nota)}</p>${ejemplos ? `<div class="doc-ejs">${ejemplos}</div>` : ''}</div>`;
}

/** Una sección de la especificación con todas sus reglas. */
function seccion(s) {
  return `<section class="doc-sec" id="doc-${s.id}" data-fase="${s.fase}" data-limite="${s.limite ? 1 : 0}">
    <header><h3 tabindex="-1">${esc(s.titulo)}</h3>${pill(s.fase)}
      <p>${oficial(s.id, `<span lang="en">${esc(s.id.replaceAll('_', ' '))}</span> en go.dev`)}${s.donde.map(d => `<code>${esc(d)}</code>`).join('')}</p></header>
    ${s.puntos.map((p, i) => punto(s, p, i)).join('')}
    ${s.limite ? `<p class="doc-limite"><b>Límite actual.</b> ${esc(s.limite)}</p>` : ''}
  </section>`;
}

/** Índice lateral con todos los capítulos. */
const indice = () => CAPITULOS.map(c => `<li class="doc-cap"><b>${esc(c.titulo)}</b><ul>${c.secciones.map(s => `<li data-sec="${s.id}"><a href="#documentacion/${s.id}">${esc(s.titulo)}</a></li>`).join('')}</ul></li>`).join('');

/** HTML de la vista. */
export function viewDocumentacion() {
  const secciones = CAPITULOS.flatMap(c => c.secciones);
  const limites = secciones.filter(s => s.limite).length;
  const reglas = secciones.reduce((n, s) => n + s.puntos.filter(p => p.cita).length, 0);
  return `<div class="page doc">
    <div class="intro">${MASCOT}<div><h1>Reglas de Go en GoTutor</h1>
      <p>Las ${secciones.length} secciones de la <a href="${ESPEC.url}" target="_blank" rel="noopener">especificación oficial de Go</a> (${ESPEC.version}, ${ESPEC.fecha}), con ${reglas} citas textuales, lo que comprueba el analizador en cada una y programas para probarlo. ${plural(limites, 'sección tiene', 'secciones tienen')} un límite conocido, indicado al final de la sección.</p></div></div>
    <div class="doc-cols">
      <aside class="doc-indice">
        <form class="doc-filtro" role="search">
          <label for="docq">Buscar una regla</label>
          <input id="docq" type="search" placeholder="canal, iota, nil…" autocomplete="off">
          <label for="docf">Mostrar</label>
          <select id="docf"><option value="">Todas las secciones</option>${Object.entries(FASES).map(([id, f]) => `<option value="${id}">${f.nombre}</option>`).join('')}<option value="limite">Con límites conocidos</option></select>
        </form>
        <nav aria-label="Secciones de la especificación"><ul>${indice()}</ul></nav>
      </aside>
      <div class="doc-cuerpo">
        <p class="doc-vacio" role="status" hidden>Ninguna sección coincide. Prueba con otra palabra o elige «Todas las secciones».</p>
        ${CAPITULOS.map(c => `<div class="doc-capitulo"><h2>${esc(c.titulo)}</h2>${c.secciones.map(seccion).join('')}</div>`).join('')}
        <p class="doc-pie">Las citas provienen de ${oficial('', 'The Go Programming Language Specification')}, © The Go Authors, con licencia <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>. Las explicaciones y los ejemplos son de GoTutor.</p>
      </div>
    </div>
  </div>`;
}

/** Texto en minúsculas y sin tildes, para que "lexico" encuentre "léxico". */
const normalizar = s => s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');

/** Conecta el filtro y, si el hash nombra una sección, la muestra. */
export function bindDocumentacion(id) {
  const secs = [...document.querySelectorAll('.doc-sec')].map(el => ({el, texto:normalizar(el.textContent)}));
  const filtrar = () => {
    const q = normalizar($('#docq').value.trim()), f = $('#docf').value;
    let visibles = 0;
    for (const {el, texto} of secs) {
      const ok = texto.includes(q) && (!f || (f === 'limite' ? el.dataset.limite === '1' : el.dataset.fase === f));
      el.hidden = !ok;
      document.querySelector(`[data-sec="${CSS.escape(el.id.slice(4))}"]`).hidden = !ok;
      visibles += ok;
    }
    document.querySelectorAll('.doc-capitulo').forEach(c => { c.hidden = !c.querySelector('.doc-sec:not([hidden])'); });
    document.querySelectorAll('.doc-cap').forEach(c => { c.hidden = !c.querySelector('li:not([hidden])'); });
    $('.doc-vacio').hidden = visibles > 0;
  };
  $('#docq').addEventListener('input', filtrar);
  $('#docf').addEventListener('change', filtrar);
  $('.doc-filtro').addEventListener('submit', ev => ev.preventDefault());
  irASeccion(id);
}

/** Desplaza la vista a una sección y le da el foco a su título; false si no está o está filtrada. */
export function irASeccion(id) {
  const sec = id && document.getElementById(`doc-${id}`);
  if (!sec || sec.hidden) return false;
  sec.scrollIntoView();
  sec.querySelector('h3').focus({preventScroll:true});
  document.querySelectorAll('.doc-indice [aria-current]').forEach(a => a.removeAttribute('aria-current'));
  document.querySelector(`[data-sec="${CSS.escape(id)}"] a`).setAttribute('aria-current', 'true');
  return true;
}
